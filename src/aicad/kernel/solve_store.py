"""The solve store (R3 plan Decision 2): a persistent cache of the kernel's costly solves, shared across builds and
projects. A section's warping solve (`aicad.kernel.warping`, spec §2) and a plate's condensed stiffness (spec §1)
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
skipped. The store only saves time; it never decides a result and never fails a build."""
import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

from aicad.errors import AicadError

KINDS = ("sections", "plates")
_KEY = re.compile(r"[0-9a-f]{64}")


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
    return store_dir() / kind / f"{key}.npz"


def get(kind: str, key: str) -> dict | None:
    """The value stored under `kind` and `key`, else None: a missing, corrupt or unreadable entry is a miss. A 0-d
    array comes back as its Python number or string, any other as the array."""
    path = _path(kind, key)
    try:
        with np.load(path, allow_pickle=False) as data:
            return {k: (data[k].item() if data[k].ndim == 0 else data[k]) for k in data.files}
    except Exception:  # noqa: BLE001: whatever a damaged file raises (OSError, ValueError, zipfile's BadZipFile, ...)
        return None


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
        os.replace(tmp, path)
        tmp = None
    except OSError:
        pass
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
