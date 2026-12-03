"""The last-result index (check levels spec §5): what each check's form last gave, so a build can say what a heavier
level would still check ("heavy: 3 out of date (turns: last passed 2h ago)").

One JSON file inside the check cache's own directory, `.aicad/cache/checks-last.json` (a name the cache's collector,
`aicad cache` and `store_gc`, skips: it counts only its entries' suffixes), so a `BuildCache(dir)` writes nothing
outside `dir`: `{"<root>": {"<checking part's path>": {"<check's label>": {"<form>": {"key", "status", "seconds",
"at"}}}}}`, the root the root part's class (its file and name), `at` the Unix time it was measured. Written
atomically after a run that measured a form (a failed write leaves no temp file); read when the build reports its
`above`; a file that does not read (corrupt, another shape) is taken as empty.

A courtesy record, never a result: the last writer wins (two builds at once: one's entries may be lost), it is never
pruned (a check renamed or removed keeps its entry), and it is not keyed by overrides or the profile (an entry may
be another variant's last result: its `key` says which). It only says what was last seen; the check cache's entry
stands in for a result.

Pure Python: never imports OCP or the kernel."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from aicad.profile import find_root

FILE = "checks-last.json"


def index_path(cache) -> Path | None:
    """The index of the project whose build cache is `cache` (`<cache dir>/checks-last.json`), or None for a cache
    with no directory (memory only: nothing to keep between processes)."""
    directory = getattr(cache, "dir", None)
    return None if directory is None else Path(directory) / FILE


def root_of(part) -> str:
    """The index's key for a build's root: its class's file and qualified name."""
    klass = type(part)
    module = sys.modules.get(klass.__module__)
    file = getattr(module, "__file__", None) or klass.__module__
    return f"{file}:{klass.__qualname__}"


def read(path: Path | None) -> dict:
    """The index at `path` as a dict, or `{}` (none, unreadable, or not the index's shape)."""
    if path is None:
        return {}
    try:
        got = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def entry(index: dict, root: str, path: str, label: str, form: str) -> dict | None:
    """The index's record of a form of a check, `{"key", "status", "seconds", "at"}`, or None (or a malformed one)."""
    try:
        got = index[root][path][label][form]
    except (KeyError, TypeError):
        return None
    if not isinstance(got, dict) or not isinstance(got.get("status"), str) \
            or not isinstance(got.get("at"), (int, float)) or isinstance(got.get("at"), bool):
        return None
    return got


def write(path: Path | None, root: str, measured: list) -> None:
    """`measured` (`(path, label, form, key, status, seconds)` each) laid over the index at `path`, written atomically;
    a failed write is ignored (the index is a courtesy, never a result)."""
    if path is None or not measured:
        return
    index = read(path)
    now = round(time.time(), 3)
    mine = index.get(root)
    if not isinstance(mine, dict):
        mine = index[root] = {}
    for where, label, form, key, status, seconds in measured:
        part = mine.get(where)
        if not isinstance(part, dict):
            part = mine[where] = {}
        check = part.get(label)
        if not isinstance(check, dict):
            check = part[label] = {}
        check[str(form)] = {"key": key, "status": status,
                            "seconds": None if seconds is None else round(float(seconds), 3), "at": now}
    temp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{FILE}.", suffix=".tmp")
        with os.fdopen(fd, "w") as out:
            json.dump(index, out, sort_keys=True)
        os.replace(temp, path)
    except OSError:
        if temp is not None:
            try:
                os.unlink(temp)
            except OSError:
                pass


def checks_seconds(path: Path | None, file: str | os.PathLike) -> float:
    """The seconds the checks of the roots defined in `file` last took, from the index at `path`: each check's slowest
    form summed, 0 for none (#66: `aicad build`'s default time limit scales with it,
    `aicad.supervise.resolve_timeout`)."""
    prefix = f"{os.path.realpath(file)}:"
    total = 0.0
    for root, parts in read(path).items():
        if not (isinstance(root, str) and os.path.realpath(root.rpartition(":")[0]) + ":" == prefix
                and isinstance(parts, dict)):
            continue
        for checks in parts.values():
            for forms in (checks.values() if isinstance(checks, dict) else ()):
                seconds = [f.get("seconds") for f in (forms.values() if isinstance(forms, dict) else ())
                           if isinstance(f, dict)]
                total += max((s for s in seconds if isinstance(s, (int, float)) and not isinstance(s, bool)),
                             default=0.0)
    return total


def target_seconds(target: str | None, root=None) -> float:
    """`checks_seconds` of the file `aicad build TARGET` builds (`file.py` or `file.py:Class`), from the index of its
    project (`root`, else the project above it); 0 for none known."""
    if not target:
        return 0.0
    file, sep, name = target.rpartition(":")
    path = Path(file if sep and name.isidentifier() else target)
    if not path.is_file():
        return 0.0
    project = Path(root) if root is not None else find_root(path.resolve())
    return checks_seconds(project / ".aicad" / "cache" / FILE, path)


def ago(at: float, now: float | None = None) -> str:
    """`2h ago`, `5 min ago`, `just now`, `3 days ago`: how long since `at` (Unix time)."""
    seconds = max(0.0, (time.time() if now is None else now) - float(at))
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)}h ago"
    days = int(seconds // 86400)
    return f"{days} day{'s' if days != 1 else ''} ago"


__all__ = ["ago", "entry", "index_path", "read", "root_of", "write"]
