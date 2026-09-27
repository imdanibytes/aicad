"""The build cache (spec §5.3).

Each part's **local body** (its own features, before any mate moved it) is
cached under the part's key. Children come from their own entries, and
mates are re-applied on every build, which is cheap. Entries are
`aicad.kernel.serialize` bytes (JSON plus BRep; never pickles).

`part_key(part, profile)` is a sha256 over `key_material()`:

- `class`: the part class's qualname;
- `module`: its module file (relative to the project root when under it);
- `sources`: `[path, sha256]` of the module file and of every file under
  the project root it imports, transitively (an AST scan of `import` and
  `from` statements, wherever they appear in the file);
- `params`: the resolved params, `[name, repr(value)]` sorted by name
  (`repr`, not `str`: `str(1.6000001 * mm)` is `"1.6mm"`);
- `profile`: a canonical dump of the profile's fields;
- `versions`: aicad, build123d and OCP, a digest of the catalog data, and
  the entry format;
- `children`: `[name, key]` of each child part, sorted by name.

A part whose class has no source file (defined by `exec`, or at a REPL) has
no key (`None`) and is never cached, nor is any ancestor of it.

`BuildCache(dir)` holds entries in memory and, with a `dir`, on disk as
`<dir>/<key>.aicb`, written atomically. `BuildCache.for_root(root)` uses
`<root>/.aicad/cache`. A corrupt or unreadable entry is deleted and is a
miss; the cache never raises."""
import ast
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import fields
from functools import lru_cache
from importlib import metadata
from pathlib import Path

from aicad.core.part import Part
from aicad.kernel.serialize import FORMAT, dump_tagged, graph_paths, load_tagged
from aicad.kernel.tagged import TaggedShape
from aicad.profile import Profile
from aicad.project import find_root

SUFFIX = ".aicb"


# --- versions ------------------------------------------------------------------------------------


def _version(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "unknown"


@lru_cache(maxsize=1)
def _versions() -> dict[str, object]:
    import OCP

    from aicad.catalog.data import ITEMS

    return {
        "aicad": _version("aicad"),
        "build123d": _version("build123d"),
        "OCP": getattr(OCP, "__version__", "unknown"),
        "catalog": hashlib.sha256(repr(ITEMS).encode()).hexdigest(),
        "format": FORMAT,
    }


# --- source files --------------------------------------------------------------------------------


def _class_file(cls: type) -> Path | None:
    """The file `cls` was defined in, or None if it has no real one."""
    module = sys.modules.get(cls.__module__)
    file = getattr(module, "__file__", None)
    if not file:
        source = vars(cls).get("_source")
        file = source.rpartition(":")[0] if isinstance(source, str) else None
    if not file or not os.path.isfile(file):
        return None
    return Path(file).resolve()


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _module_files(names: list[str], base: Path) -> list[Path]:
    """Files importing the dotted `names` from directory `base` runs: each
    package's `__init__.py` along the way, and the module file itself."""
    out, directory = [], base
    for i, name in enumerate(names):
        package = directory / name
        if (package / "__init__.py").is_file():
            out.append(package / "__init__.py")
        if i == len(names) - 1 and (directory / f"{name}.py").is_file():
            out.append(directory / f"{name}.py")
        directory = package
    return out


def _imported_files(file: Path, text: bytes, root: Path) -> list[Path]:
    """The files under `root` that `file`'s import statements can load."""
    try:
        tree = ast.parse(text, filename=str(file))
    except (SyntaxError, ValueError):
        return []  # it cannot have been imported either; its bytes are still hashed
    found: list[Path] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found += _module_files(alias.name.split("."), root)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = file.parent
                for _ in range(node.level - 1):
                    base = base.parent
            else:
                base = root
            module = node.module.split(".") if node.module else []
            if module:
                found += _module_files(module, base)
            for alias in node.names:
                if alias.name != "*":
                    found += _module_files(module + [alias.name], base)
    return [f.resolve() for f in found if _within(f.resolve(), root)]


_scans: dict[tuple[str, str], tuple[Path, ...]] = {}


def _sources(file: Path, root: Path) -> list[list[str]] | None:
    """`[path, sha256]` for `file` and every project file it imports,
    transitively, sorted by path. None if one cannot be read."""
    digests: dict[Path, str] = {}
    todo = [file]
    while todo:
        current = todo.pop()
        if current in digests:
            continue
        try:
            text = current.read_bytes()
        except OSError:
            return None
        digest = hashlib.sha256(text).hexdigest()
        digests[current] = digest
        scan = _scans.get((str(current), digest))
        if scan is None:
            scan = _scans[(str(current), digest)] = tuple(_imported_files(current, text, root))
        todo += [f for f in scan if f not in digests]
    return sorted([_display(f, root), d] for f, d in digests.items())


def _display(file: Path, root: Path) -> str:
    return file.relative_to(root).as_posix() if _within(file, root) else file.as_posix()


# --- the key -------------------------------------------------------------------------------------


def _canonical(value) -> object:
    if isinstance(value, dict):
        return sorted([repr(k), _canonical(v)] for k, v in value.items())
    return repr(value)


def _profile_dump(profile: Profile) -> list[list[object]]:
    return [[f.name, _canonical(getattr(profile, f.name))] for f in sorted(fields(profile), key=lambda f: f.name)]


def key_material(part: Part, profile: Profile, memo: dict | None = None) -> dict | None:
    """Everything `part_key()` hashes, JSON-ready (see the module
    docstring), or None if `part` or a descendant has no source file."""
    memo = {} if memo is None else memo
    cls = type(part)
    file = _class_file(cls)
    if file is None:
        return None
    root = find_root(file)
    sources = _sources(file, root)
    if sources is None:
        return None
    children = []
    for name, child in sorted(part.children.items()):
        key = part_key(child, profile, memo)
        if key is None:
            return None
        children.append([name, key])
    return {
        "class": cls.__qualname__,
        "module": _display(file, root),
        "sources": sources,
        "params": sorted([name, repr(value)] for name, value in part.params().items()),
        "profile": _profile_dump(profile),
        "versions": _versions(),
        "children": children,
    }


def part_key(part: Part, profile: Profile, memo: dict | None = None) -> str | None:
    """`part`'s cache key under `profile`: a sha256 hex digest of
    `key_material()`, or None if it cannot be cached. `memo` (a dict kept
    for one build) saves recomputing the keys of shared subtrees."""
    memo = {} if memo is None else memo
    if id(part) in memo:
        return memo[id(part)][1]
    material = key_material(part, profile, memo)
    key = None
    if material is not None:
        key = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    memo[id(part)] = (part, key)  # the part is kept so its id is not reused during the build
    return key


# --- the cache -----------------------------------------------------------------------------------


class BuildCache:
    """Cached local bodies by part key: in memory, and on disk under `dir`
    when one is given (`None`: memory only)."""

    def __init__(self, dir: str | os.PathLike | None = None):
        self.dir = Path(dir) if dir is not None else None
        self._memory: dict[str, bytes] = {}

    @classmethod
    def for_root(cls, root: str | os.PathLike) -> "BuildCache":
        """A cache on disk at `<root>/.aicad/cache`."""
        return cls(Path(root) / ".aicad" / "cache")

    def key(self, part: Part, profile: Profile, memo: dict | None = None) -> str | None:
        return part_key(part, profile, memo)

    def _file(self, key: str) -> Path:
        return self.dir / f"{key}{SUFFIX}"

    def get(self, key: str) -> bytes | None:
        """The entry's bytes, from memory or else from disk; None if absent
        or unreadable (an unreadable file is deleted)."""
        data = self._memory.get(key)
        if data is not None or self.dir is None:
            return data
        try:
            data = self._file(key).read_bytes()
        except FileNotFoundError:
            return None
        except OSError:
            self.discard(key)
            return None
        self._memory[key] = data
        return data

    def put(self, key: str, data: bytes) -> None:
        """Keep `data` in memory and, with a `dir`, write it atomically (a
        temp file, then `os.replace`). A failed write is ignored."""
        self._memory[key] = data
        if self.dir is None:
            return
        temp = None
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(dir=self.dir, prefix=f".{key}.", suffix=".tmp")
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            os.replace(temp, self._file(key))
            temp = None
        except OSError:
            pass
        finally:
            if temp is not None:
                try:
                    os.unlink(temp)
                except OSError:
                    pass

    def discard(self, key: str) -> None:
        """Forget the entry, in memory and on disk."""
        self._memory.pop(key, None)
        if self.dir is not None:
            try:
                self._file(key).unlink()
            except OSError:
                pass

    def load(self, part: Part, key: str) -> tuple[bool, TaggedShape | None]:
        """`(hit, local body)` for `part` (recorded) under `key`. A corrupt
        entry, or one whose tags the fresh graph lacks, is discarded: a miss."""
        data = self.get(key)
        if data is None:
            return False, None
        try:
            return True, load_tagged(data, graph_paths(part)[1])
        except Exception:
            self.discard(key)
            return False, None

    def store(self, part: Part, key: str, body: TaggedShape | None) -> None:
        """Cache `part`'s local body; one that cannot be serialized is skipped."""
        try:
            data = dump_tagged(body, graph_paths(part)[0])
        except Exception:
            return
        self.put(key, data)
