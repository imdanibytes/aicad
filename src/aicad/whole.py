"""Files several processes write: `replace` writes one whole (a reader sees the old file or the new one, never half),
and `locked` holds a lock file for a read, change and write that no other writer may cut into.

Pure Python: never imports the kernel."""
import contextlib
import os
import secrets
import threading
from pathlib import Path

from aicad.project_state import opener, own

try:
    import fcntl
except ImportError:  # Windows: this process's own threads alone are held apart
    fcntl = None

_THREADS = threading.Lock()


@contextlib.contextmanager
def locked(path: str | os.PathLike):
    """Hold lock file `path` (made when missing) for the block, against every other process and thread. Not
    re-entrant: a second `locked` of the same path inside the block waits for ever. Gives the open lock file."""
    with open(path, "a", opener=opener) as handle:
        if fcntl is None:
            with _THREADS:
                yield handle
            return
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield handle
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


@contextlib.contextmanager
def alone(path: str | os.PathLike):
    """`locked`, of a lock file that is gone once no one holds it, for a name used once. Where there are no such
    locks (Windows) or the folder can't be written, the block runs unheld: it is for saving work, not for keeping files whole."""
    path = Path(path)
    while fcntl is not None:
        with contextlib.ExitStack() as held:
            try:
                own(path).parent.mkdir(parents=True, exist_ok=True)
                handle = held.enter_context(locked(path))
            except OSError:
                yield
                return
            try:
                same = os.fstat(handle.fileno()).st_ino == path.stat().st_ino
            except FileNotFoundError:
                same = False
            if not same:  # its last holder took it away as this one waited
                continue
            try:
                yield
            finally:
                path.unlink(missing_ok=True)
            return
    yield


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
