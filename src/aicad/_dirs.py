"""Directory discovery shared by the design guides (`aicad.guides`, M2c)
and the skills (`aicad.skills`, M2d): where a library's files come from.

A library has a base list (the package's own directory, which tests
replace), an entry-point group (`aicad.guides`, `aicad.skills`), a list of
directories `register_dir` added in this process, and an environment
variable (`AICAD_GUIDE_DIRS`, `AICAD_SKILL_DIRS`) with its `_ONLY` switch.
The order and the faults are the M2c guides' (`aicad.guides`' docstring):
entry points are found with `importlib.metadata` and the import system's
finders, so no add-on code runs.

Each function takes the library's values and its error class, so each
library keeps its own module globals (which its tests replace) and its own
messages.

Pure Python: never imports OCP or `aicad.kernel` (the meta-test checks)."""
import importlib.metadata
import importlib.util
import os
import re
from pathlib import Path

_DOTTED = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*")


def register(path: str | os.PathLike, base: list[Path], registered: list[Path], error: type, what: str) -> None:
    """Add `path` to `registered` once (resolved), unless `base` holds it;
    it must be a directory, else `error("not a directory of <what>")`."""
    directory = Path(path).resolve()
    if not directory.is_dir():
        raise error(f"not a directory of {what}", path=str(directory))
    if directory not in base and directory not in registered:
        registered.append(directory)


def package_dir(value: str) -> Path | str:
    """The directory of the package `value` (dotted), found without
    importing it: the top-level package's search locations, then the
    subdirectories. The fault, as a string, when there is none."""
    if not _DOTTED.fullmatch(value):
        return f"names {value!r}, not a package (a dotted name, no ':')"
    top, *rest = value.split(".")
    try:
        spec = importlib.util.find_spec(top)  # a top-level name: the finders only, nothing is imported
    except Exception as err:  # a finder of any kind may fail in any way
        return f"names {value!r}, which cannot be found: {err}"
    if spec is None or not spec.submodule_search_locations:
        return f"names {value!r}, but {top!r} is not an installed package"
    for location in spec.submodule_search_locations:
        directory = Path(location, *rest)
        if directory.is_dir():
            return directory.resolve()
    return f"names {value!r}, which is not a directory in the installed package"


def entry_point_dirs(group: str, problems: list | None, error: type) -> list[Path]:
    """The directories the `group` entry points name, sorted by entry-point
    name. A fault raises an `error`, or with `problems` is appended to it
    and skipped."""
    out = []
    try:
        eps = sorted(importlib.metadata.entry_points(group=group), key=lambda ep: (ep.name, ep.value))
    except Exception as err:  # a malformed dist-info of any installed distribution
        fault = error(f"the installed distributions' entry points cannot be read: {err}")
        if problems is None:
            raise fault from None
        problems.append(fault)
        return out
    for ep in eps:
        found = package_dir(ep.value)
        if isinstance(found, Path):
            out.append(found)
            continue
        fault = error(f"the {group} entry point {found}", path=f"entry point {ep.name}")
        if problems is None:
            raise fault
        problems.append(fault)
    return out


def env_entries(env: str) -> list[str]:
    """The non-empty entries of the `os.pathsep`-separated variable `env`."""
    return [entry for entry in os.environ.get(env, "").split(os.pathsep) if entry.strip()]


def _not_a_directory(env: str) -> str:
    return f"{env} names it, but it is not a directory (skipped)"


def env_notes(env: str) -> list[str]:
    """A note for each `env` entry that is not a directory (it is skipped)."""
    return [f"{entry}: {_not_a_directory(env)}" for entry in env_entries(env) if not Path(entry).is_dir()]


def dirs(base: list[Path], group: str, registered: list[Path], env: str, env_only: str, problems: list | None,
         error: type) -> list[Path]:
    """The directories a library reads, in order: `base`, the `group` entry
    points', `registered`, then `env`'s; with `<env_only>=1`, only the
    last. A directory already listed and an empty entry are skipped, and so
    is an `env` entry that is not a directory. With `problems`, that entry
    and an entry point that cannot be resolved are appended to it as
    `error`s; without, the entry point raises and the entry is skipped
    silently (`env_notes` names it)."""
    only = os.environ.get(env_only, "") == "1"
    out: list[Path] = []
    candidates = [] if only else [*base, *entry_point_dirs(group, problems, error), *registered]
    for entry in env_entries(env):
        directory = Path(entry).resolve()
        if directory.is_dir():
            candidates.append(directory)
        elif problems is not None:
            problems.append(error(_not_a_directory(env), path=entry))
    for directory in candidates:
        if directory not in out:
            out.append(directory)
    return out
