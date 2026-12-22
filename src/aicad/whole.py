"""Files several processes write: `replace` writes one whole (a reader sees the old file or the new one, never half),
and `locked` holds a lock file for a read, change and write that no other writer may cut into.

Pure Python: never imports the kernel."""
import contextlib
import os
import secrets
import threading
from pathlib import Path

from aicad.project_state import opener

try:
    import fcntl
except ImportError:  # Windows: this process's own threads alone are held apart
    fcntl = None

_THREADS = threading.Lock()


@contextlib.contextmanager
def locked(path: str | os.PathLike):
    """Hold lock file `path` (made when missing) for the block, against every other process and thread. Not
    re-entrant: a second `locked` of the same path inside the block waits for ever."""
    with open(path, "a", opener=opener) as handle:
        if fcntl is None:
            with _THREADS:
                yield
            return
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def replace(path: str | os.PathLike, data: str | bytes) -> None:
    """Write `data` as `path`, whole: to a temp file of its own beside it, then renamed over it."""
    path = Path(path)
    temp = path.parent / f".{path.name}.{os.getpid()}-{secrets.token_hex(6)}.tmp"
    try:
        with open(temp, "xb") as out:  # not `mkstemp`: the file is as readable as any the caller writes
            out.write(data.encode("utf-8") if isinstance(data, str) else data)
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
