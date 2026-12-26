"""Loading part files and building them with overrides (spec §5.1, §6).

- `find_root(start)`: the project root, the nearest ancestor holding a
  `project.toml`.
- `load_part_class("parts/enclosure.py[:Enclosure]")`: import the file fresh
  (edits to it and to the project modules it imports are picked up within
  one process) and pick its part class.
- `build_file(target, overrides=...)`: find the profile, load under it
  (module-level code, a solver's call or `fit()`, reads the project's
  profile), apply the overrides and `aicad.build()`. Never raises for an `AicadError`: a loading
  error is the single error diagnostic of the result.

Import isolation: the target file is imported under a name of its own
(`aicad_project_<hash>.parts.enclosure`); project modules it imports keep
their natural names (`parts.pcb`, with the root on `sys.path` while loading
and building). Before each load, every module loaded from a project root is
dropped from `sys.modules`, and project files are always compiled from
source (never from a possibly stale `__pycache__`, which is not written
either).

Relative imports inside the target file (`from . import pcb`) are not
supported: its synthetic parent package is never registered. Import other
project modules absolutely, from the root (`from parts.pcb import Pcb`).

Each module this loader executes carries `__aicad_sha256__` (the sha256
of the exact bytes it ran) and `__aicad_root__` (the load root), which the
build cache keys on (`aicad.cache`).

`read_project_file(path)`: read a data file of the project, recorded as a
dependency of the part recording (or, at import time, of the module
reading it), so the build cache sees it change (spec §5.4).

Overrides: keys are dotted parameter paths from the root part,
`enclosure.lid.thickness`, or a bare name for a root parameter (`wall`).
Values are strings: a quantity (`"3mm"`, `"30deg"`) or a catalog item name
(`"M4"`)."""
import difflib
import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import os
import re
import site
import sys
import sysconfig
from contextlib import contextmanager, nullcontext
from pathlib import Path

from aicad import kit
from aicad._build import BuildResult, _classify, _exception_text, build, detail_of, exit_text
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, ParamError, Part, _recording, param_value
from aicad.core.part_class import _snake
from aicad.core.units import UnitError
from aicad.diagnostics import ERROR, INFO, Diagnostic
from aicad.errors import _PACKAGE, AicadError, _text, caller_source, frame_kind
from aicad.profile import (Profile, active_profile, find_profile, find_root, read_value, split_overrides,
                           recording_reads, using)
from aicad.settings import expected_quantity, parse_quantity
from aicad.timing import span
from aicad.verdicts import _reads as _verdict_reads
from aicad.run_context import profile_reads, project_root as _project_root


class ProjectError(AicadError):
    """A target that cannot be loaded: `bad-target` (no such file or
    class), `ambiguous-part`, `no-part`, or `import-error`."""

    code = "bad-target"


class OverrideError(AicadError):
    """An override value that is not a quantity or a catalog item of the
    parameter's kind."""

    code = "bad-override"


# --- loading -------------------------------------------------------------------------------------


def _split(target: str) -> tuple[str, str | None]:
    """`"parts/a.py:Cls"` -> `("parts/a.py", "Cls")`."""
    file, sep, name = target.rpartition(":")
    if sep and name.isidentifier():
        return file, name
    return target, None


def _resolve(target: str, root: str | os.PathLike | None) -> tuple[str, str | None, Path, Path]:
    """`(file as given, class name, absolute file, root)`. A relative file is
    relative to `root` when one is given, else to the working directory;
    with a `root` holding no such file, a file relative to the working
    directory that exists is taken (R1: `aicad build
    docs/p/parts/a.py --root docs/p`)."""
    file, name = _split(target)
    path = Path(file)
    if not path.is_absolute():
        if root is not None and not (Path(root) / path).is_file() and path.is_file():
            path = Path.cwd() / path
        else:
            path = (Path(root) if root is not None else Path.cwd()) / path
    path = path.resolve()
    return file, name, path, (Path(root).resolve() if root is not None else find_root(path))


def resolve_target(target: str, root: str | os.PathLike | None) -> tuple[str, Path]:
    """`(target, root)` for a front end to pass to `build_file(target,
    root=root)`: the root found as `build_file` would find it, and the
    target made relative to that root (kept absolute when the file lies
    outside it), `:Class` kept. A relative `target` is relative to `root`
    when one is given, else to the working directory, so a target given
    from a directory above or below the root still names the same file,
    and a load error still shows a root-relative path."""
    _, name, path, root = _resolve(target, root)
    try:
        file = path.relative_to(root).as_posix()
    except ValueError:
        file = str(path)
    return file + (f":{name}" if name else ""), root


def _protected() -> tuple[str, ...]:
    """Directories whose modules are never purged or served fresh: aicad
    itself, the standard library and installed packages (also a `.venv`
    inside the project, and the user site-packages)."""
    paths = sysconfig.get_paths()
    dirs = {paths[k] for k in ("stdlib", "platstdlib", "purelib", "platlib") if paths.get(k)}
    user_site = site.getusersitepackages()
    if isinstance(user_site, str):
        dirs.add(user_site)
    return tuple(os.path.join(os.path.realpath(d), "") for d in dirs) + (_PACKAGE,)


def _under(path: str | None, roots) -> bool:
    if not path:
        return False
    real = os.path.join(os.path.realpath(path), "")
    return any(real.startswith(os.path.join(str(r), "")) for r in roots)


def _module_files(module) -> list[str]:
    files = [getattr(module, "__file__", None), *list(getattr(module, "__path__", None) or [])]
    return [f for f in files if f]


# Names of the modules this loader imported (target files, and the project
# modules they imported through `_ProjectFinder`), in any project: only
# these are ever purged, so a module imported some other way is never
# dropped, even if its file lies under a project root. Purging all of them,
# not just the current root's, keeps two projects that both have
# `parts/pcb.py` apart.
_loaded: set[str] = set()


def _purge() -> None:
    """Drop every module this loader imported from `sys.modules`, and the kits they registered: a project's own kit
    is that project's, and its solvers would run in the next design with no module behind them."""
    protected = _protected()
    dropped = {name for name in _loaded if (module := sys.modules.get(name)) is not None
               and not any(_under(f, protected) for f in _module_files(module))}
    for name in dropped:
        del sys.modules[name]
    kit.restore({name: k for name, k in kit.KITS.items() if k.module not in dropped})
    _loaded.clear()
    _file_data.clear()
    _import_reads.clear()


class _FreshLoader(importlib.machinery.SourceFileLoader):
    """Compiles from source every time: no bytecode cache read or written,
    so an edit is seen even within the same second and at the same size.
    The module gets `__aicad_sha256__` (of the bytes it executed) and
    `__aicad_root__` (the load root) before it runs."""

    root: Path | None = None

    def get_code(self, fullname):
        return compile(self.get_data(self.path), self.path, "exec", dont_inherit=True)

    def exec_module(self, module):
        data = self.get_data(self.path)
        module.__aicad_sha256__ = hashlib.sha256(data).hexdigest()
        if self.root is not None:
            module.__aicad_root__ = str(self.root)
        # the profile fields its top level reads (a solver's call, fit(), clearance()) and the values it saw, for
        # the build cache: keyed at those values, not the build's (a build under another profile must not reuse it)
        seen = active_profile()
        with recording_reads() as reads:
            exec(compile(data, self.path, "exec", dont_inherit=True), module.__dict__)  # noqa: S102 - the user's module
        # read_value: not a read of an enclosing import's recording
        _import_reads[os.path.realpath(self.path)] = {name: read_value(seen, name) for name in reads}


def _fresh_loader(name: str, path: str, root: Path) -> _FreshLoader:
    loader = _FreshLoader(name, path)
    loader.root = root
    return loader


def _is_library(fullname: str) -> bool:
    """Whether the module is aicad's or an installed kit's."""
    return fullname.partition(".")[0] in {"aicad", *(module.partition(".")[0] for module in kit.installed().values())}


def _aside(spec):
    """`spec`, its module run outside the recording of the project file that imports it: the first file of a process to name
    a kit would else note the profile fields the kit's own top level reads as its own, and its parts would have other keys
    there than in a process that has the kit already (a check worker), which solves and stores them again."""
    if spec is not None and spec.loader is not None:
        run = spec.loader.exec_module

        def exec_module(module):
            token = profile_reads.set(None)
            try:
                run(module)
            finally:
                profile_reads.reset(token)
        spec.loader.exec_module = exec_module
    return spec


class _ProjectFinder(importlib.abc.MetaPathFinder):
    """Finds modules under `root` (with `_FreshLoader`) ahead of the
    standard path finder, so project imports are always fresh, and records
    their names for the next purge."""

    def __init__(self, root: Path):
        self.root = root
        self.protected = _protected()

    def find_spec(self, fullname, path=None, target=None):
        search = list(path) if path is not None else [str(self.root)]
        if not any(_under(p, [self.root]) for p in search):
            return _aside(importlib.machinery.PathFinder.find_spec(fullname, path)) if _is_library(fullname) else None
        spec = importlib.machinery.PathFinder.find_spec(fullname, search)
        if spec is None:
            return None
        locations = [spec.origin] if spec.has_location else list(spec.submodule_search_locations or [])
        if any(_under(p, self.protected) for p in locations):
            return None
        if isinstance(spec.loader, importlib.machinery.SourceFileLoader):
            spec.loader = _fresh_loader(spec.loader.name, spec.loader.path, self.root)
        _loaded.add(fullname)
        return spec


def _top_names(root: Path) -> set[str]:
    """The names `root` serves at its top level: its `*.py` modules and its folders (packages, namespace ones too)."""
    try:
        entries = list(os.scandir(root))
    except OSError:
        return set()
    names = set()
    for entry in entries:
        if entry.name.startswith((".", "__")):
            continue
        if entry.is_dir() and entry.name.isidentifier():
            names.add(entry.name)
        elif entry.name.endswith(".py") and entry.name[:-3].isidentifier():
            names.add(entry.name[:-3])
    return names


def _evict_shadows(root: Path) -> None:
    """Drop from `sys.modules` each module named as one of `root`'s top-level names (`parts`, `lib.stage`) that this
    loader did not import: one imported some other way (a script's `sys.path.insert` and `import lib.x`, another
    copy of the project) would otherwise answer `from lib.stage import ...` in place of `root`'s own file, unhashed,
    so the build's source paths and its cache keys would depend on what the process imported before it. aicad, the
    standard library and installed packages are kept, as `_purge` keeps them; but not an installed folder with no
    `__init__.py`, which any `import lib` finds once a package leaves a folder `lib` beside it (Netgen's wheel does):
    Python itself puts such a folder behind every other module of its name."""
    tops = _top_names(root)
    if not tops:
        return
    protected = _protected()
    for name in [n for n in sys.modules if n.partition(".")[0] in tops]:
        module = sys.modules.get(name)
        if module is None or hasattr(module, "__aicad_sha256__"):
            continue
        files = _module_files(module)
        bare_folder = files and not vars(module).get("__file__")
        if files and (bare_folder or not any(_under(f, protected) for f in files)):
            del sys.modules[name]


@contextmanager
def _outer_kept():
    """A load inside another one's (a project file that builds another, a sweep in a helper): what the outer load
    has imported, noted and registered is put back on exit, so its classes stay their modules' own and what it imports
    next is what it would have been. Of the inner load only its target modules stay (`_module_name`: no import names
    them), so the classes it returns are live, as a load's are."""
    modules, loaded, registry = dict(sys.modules), set(_loaded), dict(kit.KITS)
    data, reads = dict(_file_data), dict(_import_reads)
    try:
        yield
    finally:
        targets = {n: sys.modules[n] for n in _loaded if n.startswith(_TARGETS) and n in sys.modules}
        files = {os.path.realpath(m.__file__) for m in targets.values()}
        data = {**{f: d for f, d in _file_data.items() if f in files}, **data}
        reads = {**{f: r for f, r in _import_reads.items() if f in files}, **reads}
        _purge()
        for name, module in {**targets, **modules}.items():
            sys.modules.setdefault(name, module)
        _loaded.update(loaded, targets)
        _file_data.update(data)
        _import_reads.update(reads)
        kit.restore(registry)


@contextmanager
def _project_imports(root: Path):
    """While active, `root` is importable (first on `sys.path`) and its
    modules are loaded fresh. On entry, every module an earlier load
    imported is purged, and so is any module that would shadow one of
    `root`'s (`_evict_shadows`); a load inside another one's puts them back
    (`_outer_kept`)."""
    with nullcontext() if _project_root.get() is None else _outer_kept():
        with _fresh_imports(root):
            yield


@contextmanager
def _fresh_imports(root: Path):
    _purge()
    _evict_shadows(root)
    importlib.invalidate_caches()
    finder = _ProjectFinder(root)
    sys.path.insert(0, str(root))
    sys.meta_path.insert(0, finder)
    token = _project_root.set(root)
    try:
        yield
    finally:
        _project_root.reset(token)
        if finder in sys.meta_path:
            sys.meta_path.remove(finder)
        if str(root) in sys.path:
            sys.path.remove(str(root))


_TARGETS = "aicad_project_"  # a target file's module: named by its root and path


def _module_name(path: Path, root: Path) -> str:
    try:
        rel = path.relative_to(root).with_suffix("")
    except ValueError:
        rel = Path(path.stem)
    digest = hashlib.sha1(str(root).encode()).hexdigest()[:10]
    return f"{_TARGETS}{digest}." + ".".join(rel.parts)


def _import_error(err: BaseException, file: str, root: Path | None = None) -> ProjectError:
    """`import-error` at the user's line: a SyntaxError's own file and line,
    else the innermost user frame of the traceback. A module not found that
    is a project file under another path (`from pcb import X` for
    parts/pcb.py) names the import that works."""
    if isinstance(err, SyntaxError):
        source = f"{err.filename}:{err.lineno}" if err.filename and err.lineno else None
        return ProjectError(f"{type(err).__name__}: {err.msg}", path=file, code="import-error", source=source)
    _, user_source, _ = _classify(err)
    text = _exception_text(err)
    dotted = _project_module(err.name, root) if isinstance(err, ModuleNotFoundError) and err.name else None
    if dotted is not None:
        text += f": a project module imports by its path from the project root: from {dotted} import ..."
    elif isinstance(err, ImportError) and getattr(err, "name_from", None) and str(err.name).partition(".")[0] == "aicad":
        text += "".join(f": it is the {kit.name} kit's: from {kit.module} import {err.name_from}"
                        for kit in _kits_with(err.name_from))
    elif isinstance(err, ModuleNotFoundError) and (kit := _kit_at(err.name)) is not None:
        text += f": it is a kit: from {kit.module} import ..."
    return ProjectError(text, path=file, code="import-error", source=user_source)


def _kit_at(name: str | None):
    """The installed kit a module path in aicad ends in the name of (`aicad.<kit>`), else None."""
    from aicad.kit import every_kit

    parent, _, last = (name or "").rpartition(".")
    return next((k for k in every_kit() if k.name == last), None) if parent == "aicad" else None


def _kits_with(name: str) -> list:
    """The installed kits whose package exports `name`."""
    from aicad.kit import every_kit

    return [k for k in every_kit() if name in getattr(sys.modules[k.module], "__all__", ())]


def _project_module(name: str, root: Path | None) -> str | None:
    """The dotted path from `root` of a project module whose last part is `name`'s (`parts.pcb` for `pcb`), when
    it is not `name` itself; None when the project has none (hidden folders, out/ and caches skipped)."""
    if root is None or "." in name:
        return None
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "__")) and d != "out")
        here = Path(dirpath).relative_to(root)
        if f"{name}.py" in filenames or (name in dirnames and (Path(dirpath) / name / "__init__.py").is_file()):
            found.append(".".join((*here.parts, name)))
    found = [f for f in found if f != name]
    return min(found, key=lambda f: (f.count("."), f)) if found else None


def _import(path: Path, root: Path, file: str):
    name = _module_name(path, root)
    loader = _fresh_loader(name, str(path), root)
    spec = importlib.util.spec_from_file_location(name, path, loader=loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    _loaded.add(name)
    try:
        loader.exec_module(module)
    except (SyntaxError, ImportError) as err:
        sys.modules.pop(name, None)
        raise _import_error(err, file, root) from err
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def _defined_parts(module) -> list[type[Part]]:
    seen, out = set(), []
    for value in vars(module).values():
        if (isinstance(value, type) and issubclass(value, Part) and value not in (Part, Assembly)
                and value.__module__ == module.__name__ and value not in seen):
            seen.add(value)
            out.append(value)
    return out


def _pick(module, file: str, name: str | None) -> type[Part]:
    candidates = _defined_parts(module)
    if name is not None:
        target = f"{file}:{name}"
        if not hasattr(module, name):
            listed = ", ".join(c.__name__ for c in candidates) or "none"
            raise ProjectError(f"no such class (parts: {listed})", path=target)
        cls = getattr(module, name)
        if not (isinstance(cls, type) and issubclass(cls, Part)):
            raise ProjectError("not a Part subclass", path=target)
        return cls
    if "__main_part__" in vars(module):
        cls = module.__main_part__
        if cls is None:  # a helper module (shared part classes): no main part, so `aicad test` skips it
            listed = ", ".join(c.__name__ for c in candidates) or "none"
            raise ProjectError(f"__main_part__ = None: a helper module, no main part to build (parts: {listed}); "
                               f"name one, e.g. {file}:{candidates[0].__name__ if candidates else 'Name'}",
                               path=file, code="no-part")
        if not (isinstance(cls, type) and issubclass(cls, Part) and cls not in (Part, Assembly)):
            raise ProjectError(f"__main_part__ must be a Part subclass, got {cls!r}", path=file)
        return cls
    if len(candidates) > 1:
        names = ", ".join(c.__name__ for c in candidates)
        first = candidates[0].__name__
        raise ProjectError(  # probe FINDINGS #the fixes first, then the parts (a long list cut them off)
            f"several parts: name one ({file}:{first}), set __main_part__ = {first}, or mark a helper module "
            f"__main_part__ = None (aicad test skips it); its parts: {names}",
            path=file, code="ambiguous-part",
        )
    if not candidates:
        raise ProjectError("no Part subclass defined here; define one or set __main_part__", path=file, code="no-part")
    return candidates[0]


def _load(file: str, name: str | None, path: Path, root: Path) -> type[Part]:
    if not path.is_file():  # probe FINDINGS quick fix 4: where it looked, so the next path is right
        try:
            shown = root.relative_to(Path.cwd()).as_posix() or "."
        except ValueError:
            shown = str(root)
        raise ProjectError(f"no such file: paths are relative to --root {shown}, else to the working directory",
                           path=file)
    return _pick(_import(path, root, file), file, name)


def load_part_class(target: str, root: str | os.PathLike | None = None) -> type[Part]:
    """The part class `target` names: `"parts/enclosure.py:Enclosure"`, or
    `"parts/enclosure.py"` for its `__main_part__`, else the one `Part`
    subclass defined in that file. The file (and the project modules it
    imports) is imported afresh on every call, under the project's profile
    (`find_profile(root)`), so module-level code reads it as the build
    does; `root` (default: `find_root()` of the file) is on `sys.path`
    meanwhile.

    Raises `ProjectError`: `bad-target`, `ambiguous-part`, `no-part`, or
    `import-error` (a SyntaxError or ImportError, at the user's line); a
    bad `project.toml` is `bad-profile`."""
    file, name, path, root = _resolve(target, root)
    with _project_imports(root), using(find_profile(root)):
        return _load(file, name, path, root)


# --- project data files --------------------------------------------------------------------------


# Data files read at import time: `module file -> {path: sha256}`, for the
# build cache to key on alongside that module's source. Cleared by `_purge()`.
_file_data: dict[str, dict[str, str]] = {}

# The profile fields a module's top level read while it was imported (under
# the project's profile: `build_file`, `load_part_class`) and the values it
# saw: `module file -> {field: value}`, keyed by the build cache at those
# values, so a changed project.toml misses and a build under another profile
# never stores a body under values its module did not see. Cleared by
# `_purge()`.
_import_reads: dict[str, dict[str, object]] = {}


class ProjectPathError(AicadError):
    """`read_project_file()` of a path outside the project root, or of a
    file that cannot be read."""

    code = "bad-project-path"


def _reading_root(caller_globals: dict, caller_file: str | None) -> Path:
    """The project root for a read: that of the module reading (as loaded),
    else of the running load, else `find_root()` of the reading file."""
    root = caller_globals.get("__aicad_root__")
    if root:
        return Path(root).resolve()
    root = _project_root.get()
    if root is not None:
        return Path(root).resolve()
    return find_root(caller_file if caller_file and not caller_file.startswith("<") else Path.cwd())


def _read(path: str | os.PathLike, caller) -> tuple[Path, bytes, str, str]:
    """`(file, bytes, sha256, source)` of the project file `path`, read by the frame `caller` and recorded as a
    dependency (`read_project_file`)."""
    caller_file = caller.f_code.co_filename
    source = f"{caller_file}:{caller.f_lineno}"
    root = _reading_root(caller.f_globals, caller_file)
    given = root / path
    full = given.resolve()
    # a build's lints and checks running (`aicad.verdicts`): the path as given, so a re-read follows links as this one
    reads = _verdict_reads.get()
    try:
        rel = full.relative_to(root).as_posix()
    except ValueError:
        if reads is not None:
            reads.append([str(root), str(given), None])
        raise ProjectPathError(f"is outside the project root {root}", path=str(path), source=source) from None
    try:
        data = full.read_bytes()
    except OSError as err:
        if reads is not None:
            reads.append([str(root), str(given), None])
        raise ProjectPathError(f"cannot read it ({err.strerror or type(err).__name__})", path=str(path),
                               source=source) from None
    digest = hashlib.sha256(data).hexdigest()
    if reads is not None:
        reads.append([str(root), str(given), digest])
    part = _recording.get()
    if part is not None:
        part._data_deps.append((rel, digest))
    elif caller_file and not caller_file.startswith("<"):
        _file_data.setdefault(os.path.realpath(caller_file), {})[rel] = digest
    return full, data, digest, source


def read_project_file(path: str | os.PathLike, mode: str = "text") -> str | bytes:
    """The contents of the project file `path` (relative to the project
    root), as text (`mode="text"`, UTF-8) or bytes (`mode="bytes"`).

    The read is a dependency of the part whose `build()` is running (or,
    outside one, of the module reading it), so the build cache rebuilds
    when the file changes. Read project data only this way: a plain
    `open()` is invisible to the cache (spec §5.4). A path outside the
    root, or an unreadable file, is a `bad-project-path` error."""
    caller = sys._getframe(1)
    if mode not in ("text", "bytes"):
        raise ProjectPathError(f"mode must be 'text' or 'bytes', got {mode!r}", path=str(path),
                               source=f"{caller.f_code.co_filename}:{caller.f_lineno}")
    _, data, _, source = _read(path, caller)
    if mode == "bytes":
        return data
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ProjectPathError("is not UTF-8 text; use mode='bytes'", path=str(path), source=source) from None


def project_file(path: str) -> tuple[str, str]:
    """`(file, sha256)` of the project file `path`, for a feature that names one (`StepFile`): found, confined and
    recorded as `read_project_file` does for the innermost caller outside aicad."""
    caller = sys._getframe(1)
    while caller.f_back is not None and frame_kind(caller.f_code.co_filename) != "user":
        caller = caller.f_back
    full, _, digest, _ = _read(path, caller)
    return str(full), digest


# --- overrides -----------------------------------------------------------------------------------


def _parse_value(key: str, text: object, spec: tuple[str, object, object]):
    kind, meta, _ = spec
    if kind == "option":
        value = meta.read(text)
        if value is None:
            raise OverrideError(f"expected {meta.what}, got {text!r}", path=key)
        return value
    if kind == "quantity":
        quantity = parse_quantity(text) if isinstance(text, str) else None
        if quantity is not None and quantity.dim == meta:
            return quantity
        stripped = text.strip() if isinstance(text, str) else ""
        wrong_dim = quantity is not None or _is_number(stripped)
        error = UnitError if wrong_dim else OverrideError
        raise error(expected_quantity(text, meta), path=key)
    from aicad.library.catalogue_search import all_items, import_name  # the bought parts' specs too (-o end_mill=C3D_102)

    items = [item for item in all_items() if isinstance(item, meta)]
    for item in items:
        if isinstance(text, str) and text.strip().lower() in (item.name.lower(), (import_name(item) or "").lower()):
            return item
    listed = ", ".join(item.name for item in items) or "none in the catalog"
    raise OverrideError(f"expected a {meta.__name__} ({listed}), got {text!r}", path=key)


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


class Overrides:
    """Parameter overrides for one build: `{"enclosure.lid.thickness": "3mm"}`.
    The root's are applied when `construct()` makes it; a child's when it is
    registered on its parent (`Part.__setattr__` calls `apply()`, via the
    ContextVar `aicad.build()` sets); `check_unused()` then reports the keys
    that matched no parameter."""

    def __init__(self, raw: dict[str, str] | None, root_path: str):
        self.raw = dict(raw or {})
        self.root_path = root_path
        self.used: set[str] = set()
        # Info `override-kept` and `override-overwritten` diagnostics of the
        # running build (`keep()`, `overwritten()`).
        self.kept: list[Diagnostic] = []
        # `(part path, param) -> (index in kept, override value)` of each
        # `override-overwritten` row, so a param set again rewrites its row.
        self._overwritten: dict[tuple[str, str], tuple[int, object]] = {}

    def _full(self, key: str) -> str:
        return key if "." in key else f"{self.root_path}.{key}"

    def _matches(self, part_path: str, cls: type[Part], listed: tuple[bool, ...] = ()) -> list[tuple[str, str, object]]:
        """`(param, key, value)` for each override of the part at `part_path`.
        An instance of a part pattern (`bookshelf.posts[2]`, or a part inside
        one) takes the keys of the pattern (`bookshelf.posts.height`): its
        instances share one set of params (spec §3.5). A key naming one
        instance (`bookshelf.posts[0].height`) is `bad-override`. An item of a
        list of parts (`listed`: per segment of `part_path`, whether that node
        is a list's item; step-by-step spec §2 C) takes both the list's key
        (`shed.studs.height`) and its own (`shed.studs[2].height`), at any
        level of nested lists (`shed.walls[1].studs.height`); the more indexes
        a key names, the later it applies."""
        mine = part_path.split(".")
        flags = listed if len(listed) == len(mine) else (False,) * len(mine)
        out = []
        for key, text in self.raw.items():
            full = self._full(key)
            owner, _, param = full.rpartition(".")
            if param not in cls._param_specs:
                continue
            got = _segments_match(owner.split("."), mine, flags)
            if got is None:
                continue
            if got == "instance":
                self.used.add(key)
                raise OverrideError(
                    f"a pattern's instances share their params; override {_unindexed(part_path)}.{param}, or give "
                    "this part its own attribute",
                    path=full,
                )
            value = _parse_value(key, text, cls._param_specs[param])
            out.append((param, key, param_value(cls, param, value, cls._source, path=key)))
            self.used.add(key)
        return out

    def construct(self, cls: type[Part]) -> Part:
        matches = self._matches(self.root_path, cls)
        part = cls(**{param: value for param, _, value in matches})
        for param, key, _ in matches:
            part._overridden[param] = key
        return part

    def apply(self, child: Part) -> None:
        """Set `child`'s overridden params, and note them on it
        (`_overridden`, param -> key): a later `setattr` of one from outside
        its `build()` keeps the override (`keep()`). A child already recorded
        (used before it was assigned to its parent) cannot take an override:
        that is a `frozen-part` error."""
        chain, node = [], child
        while node is not None:
            chain.append(bool(node.__dict__.get("_listed", False)))
            node = node._owner
        matches = self._matches(child.path, type(child), listed=tuple(reversed(chain)))
        matches.sort(key=lambda m: _INSTANCE.findall(self._full(m[1]).rpartition(".")[0]).__len__())  # own keys last
        if not matches:
            return
        if child._recorded:
            raise _used_before_assigned(child, matches[0][1])
        for param, key, value in matches:
            object.__setattr__(child, param, value)
            child._overridden[param] = key

    def keep(self, child: Part, param: str, value, source: str | None) -> None:
        """`child.param = value` from outside its `build()`, for an
        overridden param: the override stays, and an info `override-kept`
        at `source` says so."""
        self.kept.append(Diagnostic(
            INFO, "override-kept", child.path,
            f"{child.path}.{param}: kept override {_text(getattr(child, param))}; build() set {_text(value)}",
            source=source,
        ))

    def overwritten(self, part: Part, param: str, value, source: str | None) -> None:
        """`self.param = value` in `part`'s own `build()`, for an overridden
        param: the new value applies (clamping is legitimate), and an info
        `override-overwritten` at `source` names both values. Setting the
        value it already has says nothing; setting it again rewrites the row."""
        where = (part.path, param)
        index, override = self._overwritten.get(where, (None, getattr(part, param)))
        if index is None and value == override:
            return
        row = Diagnostic(
            INFO, "override-overwritten", part.path,
            f"{part.path}.{param}: override {_text(override)} replaced by build() ({_text(value)})",
            source=source,
        )
        if index is None:
            self._overwritten[where] = (len(self.kept), override)
            self.kept.append(row)
        else:
            self.kept[index] = row

    def check_unused(self, root: Part) -> None:
        unused = [key for key in self.raw if key not in self.used]
        if not unused:
            return
        valid = sorted(_param_paths(root))
        key = unused[0]
        # Compared below the root, since every full path shares its prefix.
        prefix = f"{self.root_path}."
        relative = {path.removeprefix(prefix): path for path in valid}
        wanted = self._full(key).removeprefix(prefix)
        close = [relative[r] for r in difflib.get_close_matches(wanted, list(relative), n=3, cutoff=0.75)]
        if close:
            message = f"unknown parameter; did you mean {' or '.join(close)}?"
        else:
            message = f"unknown parameter (parameters: {', '.join(valid) or 'none'})"
        raise ParamError(message, path=key)


def _used_before_assigned(child: Part, key: str) -> ModelError:
    used_at = child.__dict__.get("_recorded_at")
    used = f"was used at {used_at}" if used_at else "was used"
    name, cls = child._name, type(child).__name__
    return ModelError(
        f"{child.path}: {used} before being assigned to self.{name}, so the override {key} can't apply; "
        f"assign it first (self.{name} = {cls}(...)) and use it afterwards",
        path=child.path, code="frozen-part", source=used_at or caller_source(),
    )


# A part pattern's (or a list's) index ending a segment of a part path (`posts[2]`); one inside a name, a kit node of
# a list of kit calls (`tenons[0]_meeting`), is part of that name.
_INSTANCE = re.compile(r"\[\d+\](?=\.|$)")


def _segments_match(key: list[str], part: list[str], listed: tuple[bool, ...]) -> str | None:
    """Whether an override key's owner path (`key`, by segment) names the part at `part`: "ok", "instance" (it names
    one instance of a part pattern by its index: refused) or None (another part). Each segment is the part's own, or
    the part's without its index (the pattern's, or the list's)."""
    if len(key) != len(part):
        return None
    instance = False
    for k, p, item in zip(key, part, listed):
        if k == p:
            instance |= bool(_INSTANCE.search(p)) and not item
        elif _INSTANCE.sub("", p) != k:
            return None
    return "instance" if instance else "ok"


def _unindexed(path: str) -> str:
    """`path` with every part pattern index removed: `bookshelf.posts[2].foot`
    -> `bookshelf.posts.foot`, the path an override of it names."""
    return _INSTANCE.sub("", path)


def _param_paths(part: Part) -> list[str]:
    """Every param's override path, a part pattern's once (by the pattern)."""
    paths = [_unindexed(f"{part.path}.{name}") for name in part._param_specs]
    for child in part.children.values():
        paths += _param_paths(child)
    return list(dict.fromkeys(paths))


# --- build_file ----------------------------------------------------------------------------------


def _load_error(err: BaseException, file: str, debug: bool = False) -> Diagnostic | None:
    """The single error diagnostic for a failure before building, or None
    for an aicad bug. With `debug` it carries `detail` (`detail_of`)."""
    detail = detail_of(err, debug)
    if isinstance(err, SystemExit):  # sys.exit() while the part file was imported or its part constructed
        _, user_source, _ = _classify(err)
        return Diagnostic(ERROR, "user-code-error", file, exit_text(err, "a part file"), source=user_source,
                          detail=detail)
    if isinstance(err, AicadError):
        return Diagnostic(ERROR, err.code, err.path or file, err.message, source=err.source,
                          cause=getattr(err, "cause", None), detail=detail)
    is_user, user_source, _ = _classify(err)
    if not is_user:
        return None
    return Diagnostic(ERROR, "user-code-error", file, _exception_text(err), source=user_source, detail=detail)


def _construct(plan: "Overrides", cls: type[Part], call_source: str | None) -> Part:
    try:
        return plan.construct(cls)
    except AicadError as err:
        # A bad root override: there is no line of the user's that made it,
        # but the call passing the overrides may be theirs.
        if err.source is None:
            err.source = call_source
        raise


def build_file(
    target: str,
    *,
    overrides: dict[str, str] | None = None,
    profile: Profile | None = None,
    root: str | os.PathLike | None = None,
    cache=None,
    debug: bool = False,
    checks: bool = True,
    only=None,
    skip=None,
    refuse_unknown: bool = True,
    level="fast",
    spread: bool = False,
    fail_fast: bool = False,
    on=None,
) -> BuildResult:
    """Load `target` (see `load_part_class`), construct its part with the
    root's `overrides`, and `aicad.build()` it under `profile` (default:
    `find_profile(root)`), children picking up their overrides as they are
    registered. Never raises for an `AicadError`: loading errors, a bad
    `project.toml` or a bad override are error diagnostics in the result,
    and so is user code calling `sys.exit()` (`user-code-error`).
    `cache` (an `aicad.cache.BuildCache`), `debug` (error diagnostics
    carry `detail`, the formatted exception chain), `checks` (False: the
    checks do not run) and `only`, `skip` and `refuse_unknown` (the checks
    to run, by name: `aicad build --only`, `--skip`) are passed on to
    `aicad.build()`; with `debug` a loading error carries a `detail` too, and
    with `checks=False` its result's `checked` is False. `level` (check
    levels: fast, medium or heavy) and `on` (`--on PATH,...`) likewise.
    `fail_fast` (`--fail-fast`): the checks cheapest first, to the first failure.
    `spread` (the CLI's, track C): the checks may spread over check workers
    (`kernel.check_pool`), each building this target again from `cache`'s
    directory; never for a build inside another's checks.
    The result's `root` is the project root, so its text form (`str()`)
    shows sources relative to it."""
    from aicad.kernel import check_pool, part_pool

    caller = sys._getframe(1)
    call_source = (
        f"{caller.f_code.co_filename}:{caller.f_lineno}" if frame_kind(caller.f_code.co_filename) == "user" else None
    )
    order = check_pool.ORDER.get()  # a check worker's build: its tasks, taken here alone (spec §2.1)
    if order is not None:
        check_pool.ORDER.set(None)
    bodies = part_pool.ORDER.get()  # a part worker's build: its bodies, taken here alone
    if bodies is not None:
        part_pool.ORDER.set(None)
        order = bodies if order is None else order
    given_root = root
    file, name, path, root = _resolve(target, root)
    with _project_imports(root):
        try:
            # the profile first: module-level code (a solver's call, fit(), clearance()) and the constructor run
            # under it, as the build does
            profile, params = split_overrides(profile if profile is not None else find_profile(root), overrides)
            with using(profile), span("build.load"):
                cls = _load(file, name, path, root)
                plan = Overrides(params, _snake(cls.__name__))
                part = _construct(plan, cls, call_source)
                if order is not None:  # a check worker: the root made where the parent's was (keyed)
                    object.__setattr__(part, "_call_source", order[2])
        except (Exception, SystemExit) as err:  # not KeyboardInterrupt: Ctrl-C still stops it
            diagnostic = _load_error(err, file, debug)
            if diagnostic is None:
                raise
            return BuildResult(None, [diagnostic], [], {"hits": [], "misses": []} if cache is not None else None,
                               root=root, checked=checks)
        from aicad.check_run import current

        # track C: how a check worker builds this tree again, from the build cache's directory (none without one)
        directory = getattr(cache, "dir", None)
        recipe = None if not spread or directory is None or not checks or current() is not None or \
            check_pool.wanted() < 2 else check_pool.Recipe(
                target, None if given_root is None else str(given_root), os.getcwd(), overrides, profile,
                str(directory), getattr(cache, "max_size", None), str(level), str(root), only, skip, refuse_unknown,
                part.__dict__.get("_call_source"), on)
        token = check_pool.RECIPE.set(recipe)
        work = check_pool.WORK.set(None if order is None or bodies is not None else order[:2])
        parts = part_pool.WORK.set(None if bodies is None else bodies[:2])
        try:
            result = build(part, profile, overrides=plan, cache=cache, debug=debug, checks=checks, only=only,
                           skip=skip, refuse_unknown=refuse_unknown, level=level, fail_fast=fail_fast, on=on)
        finally:
            part_pool.WORK.reset(parts)
            check_pool.WORK.reset(work)
            check_pool.RECIPE.reset(token)
        result.root = root
        result.target, result.overrides = _built_target(path, name, root), dict(overrides) if overrides else None
        return result


def _built_target(path: Path, name: str | None, root: Path) -> str:
    """The target a build built, as `BuildResult.target` names it: relative to `root` (absolute outside it), `:Class`
    kept when one was named."""
    try:
        file = path.relative_to(root).as_posix()
    except ValueError:
        file = str(path)
    return file + (f":{name}" if name else "")


@contextmanager
def recorded(target: str, *, overrides: dict[str, str] | None = None, root: str | os.PathLike | None = None):
    """`target`'s part recorded (its `build()` run, no geometry: well under a second for the router) with `overrides`,
    under its project's profile and imports, as `build_file` would load and construct it: for reading a design's
    params and recorded tree without building it (a machine's capability, `aicad.supply`). Children record lazily, so
    read them inside the `with`, where their overrides still apply. Raises an `AicadError` where `build_file` reports
    one."""
    from aicad.core.part import _overrides

    file, name, path, root = _resolve(target, root)
    with _project_imports(root):
        profile, params = split_overrides(find_profile(root), overrides)
        with using(profile):
            cls = _load(file, name, path, root)
            plan = Overrides(params, _snake(cls.__name__))
            part = plan.construct(cls)
            token = _overrides.set(plan)
            try:
                part.record()
                yield part
            finally:
                _overrides.reset(token)
