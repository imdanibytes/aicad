"""The project's state folder, `<root>/.aicad` (caches, jobs, feedback drafts, installed catalog packages), reached
only as the folder it is. A link in it (committed with a project, say) would send a clean-up, a job's cancel or a log
read to files outside the project, so:

- `link_in(path)`: the first link among `path`'s folders from `.aicad` down (`.aicad` itself and `path` included), or
  None; a path with no `.aicad` in it (the solve store's, which the person places) has none.
- `own(path)`: `path`, or `LinkedStateError` (an `OSError` too, so a store that skips what it cannot write skips it).
- `opener`: `open(path, mode, opener=opener)` opens a file of the state folder, never through a link.

Pure Python: never imports the kernel."""
import os
from pathlib import Path

from aicad.errors import AicadError

NAME = ".aicad"
_NOFOLLOW = os.O_NOFOLLOW if hasattr(os, "O_NOFOLLOW") else 0  # none on Windows: `own` alone stands there


class LinkedStateError(AicadError, OSError):
    """Part of the project's `.aicad` is a link: nothing is read, written or deleted through it."""

    code = "bad-request"


def link_in(path: str | os.PathLike) -> Path | None:
    parts = Path(path).parts
    if NAME not in parts:
        return None
    first = len(parts) - parts[::-1].index(NAME)
    folders = (Path(*parts[:n]) for n in range(first, len(parts) + 1))
    return next((f for f in folders if f.is_symlink() or f.is_junction()), None)


def own(path: str | os.PathLike) -> Path:
    link = link_in(path)
    if link is not None:
        raise LinkedStateError(f"{link} is a link: aicad keeps a project's state in real folders under the project, and "
                               "reads and deletes nothing through a link; remove it (the folder is made again)")
    return Path(path)


def opener(path: str, flags: int) -> int:
    own(path)
    return os.open(path, flags | _NOFOLLOW, 0o666)
