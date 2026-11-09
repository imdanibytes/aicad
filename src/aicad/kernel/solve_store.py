"""The solve store (R3 plan Decision 2): a persistent cache of the kernel's costly solves, shared across builds and
projects. A section's warping solve (`aicad.structure.kernel.warping`, spec §2) and a plate's condensed stiffness (spec §1)
depend only on their geometry and the solver, not on any design state, so they live beside the user's other caches,
not in a project's `.aicad` (spec Decisions: "cold build" keeps meaning "this project's checks re-run", not "every
section on this machine re-solved").

One directory: `$AICAD_CACHE_DIR` when set (the test suite sets it, tests/conftest.py), else the platform's user cache
(`~/Library/Caches/aicad` on macOS, `$XDG_CACHE_HOME/aicad` or `~/.cache/aicad` elsewhere), with a folder per kind
(`sections/`, `plates/`) and one file per key. A key is a sha256 hex digest (`digest`) of the normalised input and
the solver's version string, so a new solver or mesh rule never reads an old answer. A value is plain data, a dict of
numbers, strings and numpy arrays, stored as an `.npz` and read with `allow_pickle=False` (a store file is never
code). It is written atomically, a temp file beside it renamed over it (two builds writing one key each land whole),
and read leniently: a missing, corrupt, truncated or unreadable entry is a miss, and a store that cannot be written is
skipped. The store only saves time; it never decides a result and never fails a build.

M6c (spec §8, `aicad.store_gc`): the store has a size cap, `$AICAD_CACHE_MAX`, else 2 GB, and the same LRU as a
project's build cache. A hit touches the entry's mtime (at most once a minute per entry); `after_build()`, which
`aicad.build()` calls, collects the least recently used entries of every kind down to 80% of the cap once the
store's estimated size passes it, never the entry stored last. `info`, `collect` and `clear` serve `aicad cache`."""
import hashlib
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from aicad import store_gc
from aicad.errors import AicadError

KINDS = ("sections", "plates")
_KEY = re.compile(r"[0-9a-f]{64}")
SUFFIX = ".npz"
_stores = store_gc.Tracker()  # this process's writes since the last after_build()
_touched: dict[Path, float] = {}  # when this process last knew each entry's mtime fresh


class StoreArgs(AicadError, ValueError):
    """A kind or key the store doesn't take: a caller's bug (a `ValueError` too)."""


class StoreValueType(AicadError, TypeError):
    """A value the store can't keep (it keeps numbers, strings and arrays): a caller's bug (a `TypeError` too)."""


def store_dir() -> Path:
    """The store's directory: `$AICAD_CACHE_DIR` (an empty setting is unset), else the platform's user cache."""
    given = os.environ.get("AICAD_CACHE_DIR")
    if given:
        return Path(given)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "aicad"
    xdg = os.environ.get("XDG_CACHE_HOME")
    return (Path(xdg) if xdg else Path.home() / ".cache") / "aicad"


def digest(*parts: str | bytes) -> str:
    """A key: the sha256 hex digest of `parts` (str as UTF-8), each length-prefixed so ("ab", "c") ≠ ("a", "bc")."""
    h = hashlib.sha256()
    for p in parts:
        b = p.encode("utf-8") if isinstance(p, str) else bytes(p)
        h.update(len(b).to_bytes(8, "little"))
        h.update(b)
    return h.hexdigest()


def _path(kind: str, key: str) -> Path:
    if kind not in KINDS:
        raise StoreArgs(f"the solve store has no kind {kind}; its kinds are {', '.join(KINDS)}")
    if not isinstance(key, str) or not _KEY.fullmatch(key):
        raise StoreArgs("a solve store key is a sha256 hex digest (solve_store.digest)")
    return store_dir() / kind / f"{key}{SUFFIX}"


def get(kind: str, key: str) -> dict | None:
    """The value stored under `kind` and `key`, else None: a missing, corrupt or unreadable entry is a miss. A 0-d
    array comes back as its Python number or string, any other as the array."""
    path = _path(kind, key)
    try:
        with np.load(path, allow_pickle=False) as data:
            value = {k: (data[k].item() if data[k].ndim == 0 else data[k]) for k in data.files}
    except Exception:  # noqa: BLE001: whatever a damaged file raises (OSError, ValueError, zipfile's BadZipFile, ...)
        return None
    now = time.time()
    if now - _touched.get(path, -float("inf")) > store_gc.TOUCH_AFTER:
        store_gc.touch(path, now=now)
        _touched[path] = now
    return value


def put(kind: str, key: str, value: dict) -> None:
    """Store `value` (a dict of numbers, strings and arrays: TypeError for anything else) under `kind` and `key`,
    atomically; a store that cannot be written (read-only, full, a file in its place) is skipped."""
    path = _path(kind, key)
    arrays = {}
    for k, v in value.items():
        a = np.asarray(v)
        if a.dtype.kind not in "biufcU":
            raise StoreValueType(f"a solve store value is numbers, strings and arrays; {k} is a {type(v).__name__}")
        arrays[k] = a
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=f".{key[:16]}.", suffix=".tmp", dir=path.parent)
        with os.fdopen(fd, "wb") as f:
            np.savez(f, **arrays)
            size = f.tell()
        os.replace(tmp, path)
        tmp = None
        _touched[path] = time.time()
        _stores.stored(path, size)
    except OSError:
        pass
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _dirs() -> list[Path]:
    base = store_dir()
    return [base / kind for kind in KINDS]


def cap() -> int:
    """The store's size cap in bytes: `$AICAD_CACHE_MAX`, else 2 GB (`aicad.store_gc.cap_or_default`)."""
    return store_gc.cap_or_default(None)


def after_build() -> "store_gc.Collected | None":
    """Once a build is done: when this process stored anything since the last call, collect the store if its
    estimated size is over the cap, never the entry stored last (`aicad.store_gc.Tracker`)."""
    return _stores.after_stores(store_dir() / store_gc.SENTINEL, _dirs(), SUFFIX, cap())


def info() -> "store_gc.Scan":
    """One scan of the store: its entries and their total bytes."""
    return store_gc.scan(_dirs(), SUFFIX)


def collect(limit: int | None = None) -> "store_gc.Collected":
    """Collect the store now, down to 80% of `limit` (default: `cap()`) when over it, never the entry stored last."""
    done = store_gc.collect(_dirs(), SUFFIX, cap() if limit is None else limit, [_stores.last] if _stores.last else [])
    if store_dir().is_dir():
        store_gc.write_sentinel(store_dir() / store_gc.SENTINEL,
                                {"bytes": done.bytes, "entries": done.entries, "scanned": time.time()})
    return done


def clear() -> "store_gc.Collected":
    """Delete every entry of every kind."""
    global _stores
    _stores = store_gc.Tracker()
    _touched.clear()
    done = store_gc.clear(_dirs(), SUFFIX)
    store_gc._unlink(store_dir() / store_gc.SENTINEL)
    return done
