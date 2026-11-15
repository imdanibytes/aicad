"""The `.npz` entry format aicad's disk stores share (the solve store, `aicad.kernel.solve_store`, and the facet store,
`aicad.analysis.store`): a value is plain data, a dict of numbers, strings and numpy arrays, written as one `.npz`
and read with `allow_pickle=False` (a store file is never code). A write is atomic, a temp file beside the entry
renamed over it (two processes writing one key each land whole); a read is lenient: a missing, corrupt, truncated
or unreadable entry is a miss, and a store that cannot be written is skipped. A hit touches the entry's mtime (at
most once a minute per entry, `store_gc.TOUCH_AFTER`), which the stores' LRU (`aicad.store_gc`) reads.

Pure Python and numpy: never imports OCP or the kernel."""
import os
import tempfile
import time
from pathlib import Path

import numpy as np

from aicad import store_gc
from aicad.errors import AicadError

SUFFIX = ".npz"
_touched: dict[Path, float] = {}  # when this process last knew each entry's mtime fresh


class StoreValueType(AicadError, TypeError):
    """A value the store can't keep (it keeps numbers, strings and arrays): a caller's bug (a `TypeError` too)."""


def load(path: Path, touched: dict | None = None) -> dict | None:
    """The value stored at `path`, else None: a missing, corrupt or unreadable entry is a miss. A 0-d array comes back
    as its Python number or string, any other as the array. `touched`: when each entry's mtime was last known fresh
    (the store's own, else this module's)."""
    touched = _touched if touched is None else touched
    try:
        with np.load(path, allow_pickle=False) as data:
            value = {k: (data[k].item() if data[k].ndim == 0 else data[k]) for k in data.files}
    except Exception:  # noqa: BLE001: whatever a damaged file raises (OSError, ValueError, zipfile's BadZipFile, ...)
        return None
    now = time.time()
    if now - touched.get(path, -float("inf")) > store_gc.TOUCH_AFTER:
        store_gc.touch(path, now=now)
        touched[path] = now
    return value


def arrays(value: dict, what: str = "a store value") -> dict:
    """`value`'s entries as numpy arrays of numbers or strings; `StoreValueType` for anything else."""
    out = {}
    for k, v in value.items():
        a = np.asarray(v)
        if a.dtype.kind not in "biufcU":
            raise StoreValueType(f"{what} is numbers, strings and arrays; {k} is a {type(v).__name__}")
        out[k] = a
    return out


def save(path: Path, value: dict, tracker: "store_gc.Tracker", what: str = "a store value",
         touched: dict | None = None) -> None:
    """Store `value` (a dict of numbers, strings and arrays: `StoreValueType` for anything else) at `path`,
    atomically, adding its size to `tracker`; a store that cannot be written (read-only, full, a file in its place)
    is skipped."""
    data = arrays(value, what)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=f".{path.stem[:16]}.", suffix=".tmp", dir=path.parent)
        with os.fdopen(fd, "wb") as f:
            np.savez(f, **data)
            size = f.tell()
        os.replace(tmp, path)
        tmp = None
        (_touched if touched is None else touched)[path] = time.time()
        tracker.stored(path, size)
    except OSError:
        pass
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
