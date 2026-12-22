"""Garbage collection for aicad's disk stores (M6c spec §8): the build cache (`aicad.cache.BuildCache`,
`<root>/.aicad/cache/*.aicb`: part bodies, cut bodies, check entries, verdicts and the CNC lints' findings alike) and
the solve store (`aicad.kernel.solve_store`, `<store>/{sections,plates}/*.npz`).

Each store has a size cap: `[cache] max_size` in `project.toml` (the build cache only), else `$AICAD_CACHE_MAX`
(it wins over the file when set: a machine's own bound), else `DEFAULT_MAX` (2 GB). A size is a number and a unit,
`"2GB"`, `"500 MB"`, `"1.5GiB"`, `"0"` (decimal units are powers of 1000, `KiB`/`MiB`/`GiB`/`TiB` of 1024; a bare
number is bytes; `parse_size`).

Least recently used goes first. A hit touches the entry's mtime (`touch`), but only when it is over `TOUCH_AFTER`
(a minute) old, so a warm build's thousands of hits cost a few syscalls, not one each. A collection (`collect`) is
one `os.scandir` per directory: when the entries' total is over the cap it deletes the oldest by mtime (the name
breaking a tie) until the total is at most `LOW_WATER` (80%) of the cap, never one of the `keep` paths (the entry
just stored). A file another process already deleted is skipped; deletion is an unlink, so a reader holding the file
open still reads it whole, and a read that finds it gone is a miss. Leftover `*.tmp` files (a write that died between
`mkstemp` and `os.replace`) older than `STALE_TMP` (an hour) are deleted too.

When to collect (`Tracker.after_stores`): only after something was stored, and only a scan when the store may be
over its cap. Each store keeps a sentinel (JSON: the bytes and entries its last scan counted and when; the build
cache's beside its directory, `<root>/.aicad/cache.gc`, so the directory holds only entries, and the solve store's
`<store>/.gc`; the facet store, `<root>/.aicad/facets`, counts against the build cache's cap and sentinel: one
collection covers both directories, least recently used first across them), which every process adds the bytes it stored to; a build's stores add to that estimate and the store is
scanned when the estimate passes the cap, when the sentinel is missing or unreadable, or when its last scan is over
`RESCAN_AFTER` (an hour) old (two processes adding at once may lose an addition; the hourly scan bounds that drift,
and an overwrite counts twice, which only scans sooner). So a build that stores nothing costs nothing, and one that
does costs a small read and write of the sentinel.

Pure Python (os, json, time): the CLI and both stores import it. Never raises for an I/O error: the stores only save
time."""
import json
import math
import os
import re
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from aicad.project_state import link_in

ENV = "AICAD_CACHE_MAX"
DEFAULT_MAX = 2 * 1000**3
LOW_WATER = 0.8
TOUCH_AFTER = 60.0
STALE_TMP = 3600.0
RESCAN_AFTER = 3600.0
SENTINEL = ".gc"


def sentinel_of(directory: str | os.PathLike) -> Path:
    """A store directory's sentinel: `<parent>/<name>.gc`, beside it."""
    directory = Path(directory)
    return directory.with_name(directory.name + SENTINEL)

_UNITS = {"": 1, "b": 1, "kb": 1000, "mb": 1000**2, "gb": 1000**3, "tb": 1000**4,
          "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4}
_SIZE = re.compile(r"\s*(\d+(?:\.\d*)?|\.\d+)\s*([a-zA-Z]*)\s*")


class SizeError(ValueError):
    """A size `parse_size` doesn't read."""


def parse_size(text: object) -> int:
    """`"2GB"` as 2,000,000,000 bytes: a number (not negative) and a unit, B, KB, MB, GB, TB (powers of 1000) or KiB,
    MiB, GiB, TiB (of 1024), any case; a bare number (or an int) is bytes. SizeError for anything else."""
    if isinstance(text, bool):
        raise SizeError(f"expected a size like \"2GB\" or \"500MB\", got {text!r}")
    if isinstance(text, int):
        if text < 0:
            raise SizeError(f"a size is not negative, got {text}")
        return text
    found = _SIZE.fullmatch(text) if isinstance(text, str) else None
    unit = found and _UNITS.get(found[2].lower())
    if not unit:
        raise SizeError(f"expected a size like \"2GB\" or \"500MB\" (units B, KB, MB, GB, TB, KiB, MiB, GiB, TiB), "
                        f"got {text!r}")
    value = float(found[1]) * unit
    if not math.isfinite(value):
        raise SizeError(f"a size too large to read, {text!r}")
    return int(value)


def format_size(n: int) -> str:
    """`312 MB`, `2 GB`, `1.5 GB`, `840 B`: decimal units, three significant figures at most."""
    for unit, scale in (("TB", 1000**4), ("GB", 1000**3), ("MB", 1000**2), ("KB", 1000)):
        if n >= scale:
            return f"{float(f'{n / scale:.3g}'):g} {unit}"
    return f"{n} B"


def env_cap() -> int | None:
    """`$AICAD_CACHE_MAX` in bytes, or None when unset or empty. SizeError for a bad setting."""
    given = os.environ.get(ENV)
    return parse_size(given) if given else None


def cap_or_default(cap: int | None = None) -> int:
    """`$AICAD_CACHE_MAX` when set and readable, else `cap` (the project's), else `DEFAULT_MAX`: a build never fails
    on a bad setting (`aicad cache` reports one)."""
    try:
        given = env_cap()
    except SizeError:
        given = None
    if given is not None:
        return given
    return DEFAULT_MAX if cap is None else cap


def touch(path: str | os.PathLike, mtime: float | None = None, now: float | None = None, fd: int | None = None) -> None:
    """Mark the entry at `path` used: set its mtime to now when it is over `TOUCH_AFTER` old (`mtime`, when the
    caller already has it, saves the stat; `fd`, an open descriptor of it, touches through it). A vanished or
    read-only file is left alone."""
    now = time.time() if now is None else now
    try:
        if mtime is None:
            mtime = os.fstat(fd).st_mtime if fd is not None else os.stat(path).st_mtime
        if now - mtime > TOUCH_AFTER:
            os.utime(fd if fd is not None and os.utime in os.supports_fd else path, (now, now))
    except OSError:
        pass


@dataclass
class Scan:
    """What one scan of a store found: its entries `(mtime, name, size, path)`, oldest first, and their totals."""
    entries: list = field(default_factory=list)
    bytes: int = 0
    stale_tmp: list = field(default_factory=list)


def scan(dirs, suffix: str | tuple, now: float | None = None) -> Scan:
    """One `os.scandir` of each of `dirs` (a missing one is empty): the entries ending in `suffix` (or one of a
    tuple of them: stores that share one cap), oldest first, and the `*.tmp` files over `STALE_TMP` old. A project
    store that is a link, or under one (`aicad.project_state`), is empty: nothing outside the project is collected."""
    now = time.time() if now is None else now
    out = Scan()
    ends = (*((suffix,) if isinstance(suffix, str) else suffix), ".tmp")
    for directory in dirs:
        if link_in(directory):
            continue
        try:
            with os.scandir(directory) as it:
                for item in it:
                    name = item.name
                    if not name.endswith(ends):
                        continue
                    try:
                        st = item.stat(follow_symlinks=False)
                    except OSError:  # deleted under us
                        continue
                    if name.endswith(".tmp"):
                        if now - st.st_mtime > STALE_TMP:
                            out.stale_tmp.append(item.path)
                    elif item.is_file(follow_symlinks=False):
                        out.entries.append((st.st_mtime, name, st.st_size, item.path))
                        out.bytes += st.st_size
        except OSError:
            continue
    out.entries.sort()
    return out


@dataclass
class Collected:
    """A collection's account: the entries and bytes before and after, and what it deleted."""
    entries_before: int
    bytes_before: int
    entries: int
    bytes: int
    removed: int
    removed_bytes: int
    tmp_removed: int


def _unlink(path) -> bool:
    try:
        os.unlink(path)
        return True
    except FileNotFoundError:  # another process got there first
        return False
    except OSError:
        return False


def collect(dirs, suffix: str, cap: int, keep=(), now: float | None = None, found: Scan | None = None) -> Collected:
    """Scan `dirs` (or take `found`, a scan of them) and, when the entries' total is over `cap`, delete the least
    recently used (oldest mtime) until it is at most `LOW_WATER` x `cap`, never a path in `keep`. Stale `*.tmp`
    files go too."""
    found = scan(dirs, suffix, now) if found is None else found
    keep = {os.fspath(p) for p in keep}
    tmp_removed = sum(_unlink(p) for p in found.stale_tmp)
    total, count = found.bytes, len(found.entries)
    removed = removed_bytes = 0
    if total > cap:
        target = int(cap * LOW_WATER)
        for _, _, size, path in found.entries:
            if total <= target:
                break
            if path in keep:
                continue
            gone = _unlink(path)
            removed += gone
            removed_bytes += size if gone else 0
            total -= size  # gone, or another process deleted it
            count -= 1
    return Collected(len(found.entries), found.bytes, count, total, removed, removed_bytes, tmp_removed)


def clear(dirs, suffix: str) -> Collected:
    """Delete every entry and every `*.tmp` file of `dirs`, and the sentinel beside them."""
    found = scan(dirs, suffix, now=math.inf)  # every tmp file counts as stale
    removed = sum(_unlink(p) for _, _, _, p in found.entries)
    tmp_removed = sum(_unlink(p) for p in found.stale_tmp)
    return Collected(len(found.entries), found.bytes, 0, 0, removed, found.bytes, tmp_removed)


def read_sentinel(path: Path) -> dict | None:
    """The sentinel's `{"bytes", "entries", "scanned"}`, or None when missing or unreadable."""
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if not (isinstance(data, dict) and all(isinstance(data.get(k), (int, float)) and not isinstance(data.get(k), bool)
                                           for k in ("bytes", "entries", "scanned"))):
        return None
    return data


def write_sentinel(path: Path, data: dict) -> None:
    """Write the sentinel atomically; a store that cannot be written is skipped."""
    temp = None
    try:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        with os.fdopen(fd, "w") as out:
            json.dump(data, out)
        os.replace(temp, path)
        temp = None
    except OSError:
        pass
    finally:
        if temp is not None:
            _unlink(temp)


class Tracker:
    """When one process's stores to a store call for a collection (see the module docstring): `stored(path, n)`
    after each write, `after_stores(...)` once a build is done."""

    def __init__(self):
        self.pending = 0
        self.last: str | None = None

    def stored(self, path, size: int) -> None:
        self.pending += size
        self.last = os.fspath(path)

    def after_stores(self, sentinel: Path, dirs, suffix: str, cap: int, now: float | None = None) -> Collected | None:
        """With anything stored since the last call: add it to the `sentinel` file, and collect (never the
        entry stored last) when the estimate is over `cap`, the sentinel is missing or unreadable, or its scan is
        over `RESCAN_AFTER` old. The collection, or None when there was none."""
        if self.last is None:  # nothing stored (an empty entry is a store too)
            return None
        now = time.time() if now is None else now
        pending, keep = self.pending, [self.last] if self.last else []
        self.pending, self.last = 0, None
        seen = read_sentinel(sentinel)
        if seen is not None and seen["bytes"] + pending <= cap and 0 <= now - seen["scanned"] <= RESCAN_AFTER:
            write_sentinel(sentinel, {**seen, "bytes": int(seen["bytes"] + pending)})
            return None
        done = collect(dirs, suffix, cap, keep, now)
        write_sentinel(sentinel, {"bytes": done.bytes, "entries": done.entries, "scanned": now})
        return done
