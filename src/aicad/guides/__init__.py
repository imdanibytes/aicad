"""The design guides (spec §6, M2c): Markdown files, each with TOML front
matter naming the processes and materials it covers.

A guide file is `<name>.md` in one of `guide_dirs()`:

    +++
    name = "woodwork-casework"          # the file's stem, a slug [a-z0-9][a-z0-9-]*
    title = "Woodwork: casework"
    summary = "One sentence."
    processes = ["none", "cnc"]         # process kinds; [] is a topic guide
    materials = ["pine", "oak"]         # [] is any material
    +++
    # Woodwork: casework
    ...

The front matter has exactly those keys; the body starts with `# <title>`.
A process kind is not checked here: a process add-on may ship a guide for
its own kind, from its own directory.

**Where guides come from** (`guide_dirs()`), in this order; on a duplicate
name the first directory wins:
1. `GUIDE_DIRS`: the package's own directory (tests replace it);
2. the `aicad.guides` entry points of the installed distributions, sorted by
   name, each naming a package whose directory holds guides
   (`aicad_sla = "aicad_sla.guides"`); found with `importlib.metadata` and
   the import system's finders, so no add-on code runs and every process
   (the CLI, the MCP server, the build worker) sees the same guides;
3. `register_dir(path)`: this process only;
4. each directory in the environment variable `AICAD_GUIDE_DIRS`
   (`os.pathsep`-separated), which the build worker inherits. With
   `AICAD_GUIDE_DIRS_ONLY=1` (for tests) these are the only directories.

**Tolerant readers, one strict check.** A pointer must always resolve: every
guide that `matching(tree)` can name is served by `guide(name)`. So the
readers (`load_guides()`, `guide(name)`, `index_text()`, `guide_text(name)`,
`matching`, `pointers`: `aicad guide`, the MCP resources, every build reply)
all load the same way. A guide that does not load is skipped and reported as
a problem (a build shows a `bad-guide` warning; the index ends with a
`skipped: <path>: <fault>` line); on a duplicate name the first directory's
guide wins and the later one is skipped the same way; front-matter keys the
core does not know are ignored, so an add-on's newer guide still loads in an
older core. `guide(name)` of a name that did not load raises (`GuideError`
for a guide that failed, `UnknownGuideError` for none). The strict check is
`load_guides(strict=True)` (and `check_guides()`): any fault, an unknown key
and a duplicate included, is a `GuideError`. The tests of the shipped guides
use it; no reply does.

- `code_blocks(markdown)`, `project_blocks(markdown)`: the fenced blocks of
  a guide or the README, which the tests build.

Pure Python: never imports OCP or `aicad.kernel` (the meta-test checks)."""
import importlib.metadata
import importlib.util
import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from aicad.errors import AicadError

PACKAGE_DIR = Path(__file__).resolve().parent

# The core's own guides: the package directory (a test replaces it with its fixtures).
GUIDE_DIRS: list[Path] = [PACKAGE_DIR]
# The directories `register_dir` added, in order (this process only).
REGISTERED: list[Path] = []

GROUP = "aicad.guides"  # the entry-point group a process add-on's guides are found by
ENV = "AICAD_GUIDE_DIRS"
ENV_ONLY = "AICAD_GUIDE_DIRS_ONLY"  # "1": the directories in ENV are the only ones (for tests)
URI = "aicad://guides"
KEYS = ("name", "title", "summary", "processes", "materials")
FENCE = "+++"
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
_DOTTED = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*")


class GuideError(AicadError):
    """A guide file that does not read or parse, two guides of one name, an
    add-on's guide directory that cannot be found, or a guide asked for by a
    name no guide has (`UnknownGuideError`)."""

    code = "bad-request"


class UnknownGuideError(GuideError):
    """`guide(name)` of a name no guide has (`aicad guide` exits 2: bad usage)."""


@dataclass(frozen=True)
class Guide:
    name: str
    title: str
    summary: str
    processes: tuple[str, ...]
    materials: tuple[str, ...]
    body: str
    path: Path

    @property
    def uri(self) -> str:
        return f"{URI}/{self.name}"


# --- directories ------------------------------------------------------------------------------------


def register_dir(path: str | os.PathLike) -> None:
    """Add a directory of guides for this process, after the package's and
    the entry points' (once: registering it again does nothing). It must
    exist. A build runs in the worker, so an add-on whose guides builds must
    point to is found by its `aicad.guides` entry point instead."""
    directory = Path(path).resolve()
    if not directory.is_dir():
        raise GuideError("not a directory of guides", path=str(directory))
    if directory not in GUIDE_DIRS and directory not in REGISTERED:
        REGISTERED.append(directory)


def _package_dir(value: str) -> Path | str:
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


def _entry_point_dirs(problems: list | None) -> list[Path]:
    """The directories the `aicad.guides` entry points name, sorted by
    entry-point name. A fault raises a `GuideError`, or with `problems` is
    appended to it and skipped."""
    out = []
    try:
        eps = sorted(importlib.metadata.entry_points(group=GROUP), key=lambda ep: (ep.name, ep.value))
    except Exception as err:  # a malformed dist-info of any installed distribution
        fault = GuideError(f"the installed distributions' entry points cannot be read: {err}")
        if problems is None:
            raise fault from None
        problems.append(fault)
        return out
    for ep in eps:
        found = _package_dir(ep.value)
        if isinstance(found, Path):
            out.append(found)
            continue
        fault = GuideError(f"the {GROUP} entry point {found}", path=f"entry point {ep.name}")
        if problems is None:
            raise fault
        problems.append(fault)
    return out


def _env_entries() -> list[str]:
    return [entry for entry in os.environ.get(ENV, "").split(os.pathsep) if entry.strip()]


def env_notes() -> list[str]:
    """A note for each `AICAD_GUIDE_DIRS` entry that is not a directory
    (it is skipped): `aicad guide` prints them to stderr."""
    return [f"{entry}: AICAD_GUIDE_DIRS names it, but it is not a directory (skipped)"
            for entry in _env_entries() if not Path(entry).is_dir()]


def guide_dirs(problems: list | None = None) -> list[Path]:
    """The directories guides are read from, in order (the module docstring):
    `GUIDE_DIRS`, the entry points', `REGISTERED`, then `AICAD_GUIDE_DIRS`;
    with `AICAD_GUIDE_DIRS_ONLY=1`, only the last. A directory already listed
    and an empty entry are skipped, and so is an `AICAD_GUIDE_DIRS` entry
    that is not a directory. With `problems` (the matching path), that entry
    and an entry point that cannot be resolved are appended to it as
    `GuideError`s; without, the entry point raises and the entry is skipped
    silently (`env_notes()` names it)."""
    only = os.environ.get(ENV_ONLY, "") == "1"
    out: list[Path] = []
    candidates = [] if only else [*GUIDE_DIRS, *_entry_point_dirs(problems), *REGISTERED]
    for entry in _env_entries():
        directory = Path(entry).resolve()
        if directory.is_dir():
            candidates.append(directory)
        elif problems is not None:
            problems.append(GuideError("AICAD_GUIDE_DIRS names it, but it is not a directory (skipped)",
                                       path=entry))
    for directory in candidates:
        if directory not in out:
            out.append(directory)
    return out


# --- parsing ----------------------------------------------------------------------------------------


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)


def _parse(text: str, path: Path) -> tuple[Guide, list[str]]:
    """The guide in `text` and the front-matter keys it does not know (the
    strict path refuses them, the matching path ignores them)."""

    def fault(message: str) -> GuideError:
        return GuideError(message, path=str(path))

    lines = text.split("\n")
    if lines[0].rstrip() != FENCE:
        raise fault(f"a guide starts with front matter: a first line {FENCE}, TOML, then a line {FENCE}")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].rstrip() == FENCE)
    except StopIteration:
        raise fault(f"the front matter is not closed: no second line {FENCE}") from None
    try:
        meta = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as err:
        raise fault(f"the front matter is not valid TOML: {err}") from None
    missing = [k for k in KEYS if k not in meta]
    if missing:
        raise fault(f"the front matter is missing {', '.join(missing)} (keys: {', '.join(KEYS)})")
    for key in ("name", "title", "summary"):
        if not isinstance(meta[key], str) or not meta[key].strip():
            raise fault(f"{key} must be a non-empty string, got {meta[key]!r}")
    if not NAME.fullmatch(meta["name"]):
        raise fault(f"name {meta['name']!r} must be a slug: lowercase letters, digits and '-', "
                    "starting with a letter or digit")
    if meta["name"] != path.stem:
        raise fault(f"name {meta['name']!r} is not the file's stem {path.stem!r}")
    for key in ("processes", "materials"):
        if not _strings(meta[key]):
            raise fault(f"{key} must be a list of non-empty strings, got {meta[key]!r}")
    body = "\n".join(lines[end + 1:])
    heading = f"# {meta['title']}"
    if body.split("\n", 1)[0].rstrip() != heading:
        raise fault(f"the body must start with the title line {heading!r}")
    guide_ = Guide(meta["name"], meta["title"], meta["summary"], tuple(meta["processes"]), tuple(meta["materials"]),
                   body, path)
    return guide_, [k for k in meta if k not in KEYS]


def _unknown_keys(path: Path, extra: list[str]) -> GuideError:
    return GuideError(f"the front matter has unknown key {', '.join(extra)} (keys: {', '.join(KEYS)})",
                      path=str(path))


def parse_guide(text: str, path: Path) -> Guide:
    """The guide in `text`, read from `path` (whose stem must be its name).
    Any fault, an unknown front-matter key included, is a `GuideError`
    naming the file."""
    path = Path(path)
    guide_, extra = _parse(text, path)
    if extra:
        raise _unknown_keys(path, extra)
    return guide_


def read_guide(path: Path) -> Guide:
    """`parse_guide` of the file `path`, read as UTF-8 (a byte-order mark is
    fine); a file that cannot be read or is not UTF-8 is a `GuideError`
    naming it."""
    guide_, extra = _read(Path(path))
    if extra:
        raise _unknown_keys(Path(path), extra)
    return guide_


def _read(path: Path) -> tuple[Guide, list[str]]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as err:
        raise GuideError(f"is not UTF-8 text ({err.reason} at byte {err.start})", path=str(path)) from None
    except OSError as err:
        raise GuideError(f"cannot be read: {err.strerror or err}", path=str(path)) from None
    return _parse(text, path)


# --- loading ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Entry:
    """One `*.md` file: its guide and unknown keys, or the fault reading it."""

    path: Path
    guide: Guide | None
    extra: tuple[str, ...]
    fault: GuideError | None


# The parsed files, keyed on the directories and each file's path, mtime, ctime and size.
_CACHE: dict[tuple, tuple[_Entry, ...]] = {}
_CACHE_SIZE = 8


def _files(directory: Path) -> list[Path]:
    try:
        return sorted(p for p in directory.glob("*.md") if p.is_file())
    except OSError:
        return []


def _entries(dirs: list[Path]) -> tuple[_Entry, ...]:
    """Every guide file of `dirs`, in order (each directory's sorted by
    name), parsed; cached while no file changes."""
    files = [path for directory in dirs for path in _files(directory)]
    stamps = []
    for path in files:
        try:
            st = path.stat()
            stamps.append((str(path), st.st_mtime_ns, st.st_ctime_ns, st.st_size))
        except OSError:
            stamps.append((str(path), None, None, None))
    key = (tuple(dirs), tuple(stamps))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    entries = []
    for path in files:
        try:
            guide_, extra = _read(path)
            entries.append(_Entry(path, guide_, tuple(extra), None))
        except GuideError as err:
            entries.append(_Entry(path, None, (), err))
    out = tuple(entries)
    if all(entry.fault is None for entry in out):  # a faulty file is re-read, so a fix (a chmod) is seen
        if len(_CACHE) >= _CACHE_SIZE:
            _CACHE.clear()
        _CACHE[key] = out
    return out


def _duplicate(name: str, first: Path, later: Path) -> GuideError:
    return GuideError(f"two guides named {name!r}: {first} and {later}", path=str(later))


def _fresh(err: GuideError) -> GuideError:
    """A new error like `err` (a cached one would grow its traceback on each raise)."""
    return type(err)(err.message, path=err.path)


def load_guides(*, strict: bool = False) -> dict[str, Guide]:
    """Every `*.md` file in `guide_dirs()`, by name, sorted by name.
    Tolerant (the default, what every reader uses): see `_lenient`. With
    `strict=True` any fault (a file that does not read or parse, an unknown
    key, two guides of one name, an entry point that names no directory or
    cannot be read) is a `GuideError`; two guides of one name name both files."""
    if not strict:
        return _lenient()[0]
    found: dict[str, Guide] = {}
    for entry in _entries(guide_dirs()):
        if entry.fault is not None:
            raise _fresh(entry.fault)
        if entry.extra:
            raise _unknown_keys(entry.path, list(entry.extra))
        g = entry.guide
        if g.name in found:
            raise _duplicate(g.name, found[g.name].path, entry.path)
        found[g.name] = g
    return dict(sorted(found.items()))


def check_guides() -> dict[str, Guide]:
    """`load_guides(strict=True)`: the guides, or the first fault as a `GuideError`."""
    return load_guides(strict=True)


def _lenient() -> tuple[dict[str, Guide], list[GuideError]]:
    """The load every reader shares: never raises. Each fault is skipped and
    returned as a problem; on a duplicate name the first directory's guide
    wins; unknown front-matter keys are ignored."""
    problems: list[GuideError] = []
    found: dict[str, Guide] = {}
    for entry in _entries(guide_dirs(problems)):
        if entry.fault is not None:
            problems.append(_fresh(entry.fault))
        elif entry.guide.name in found:
            problems.append(_duplicate(entry.guide.name, found[entry.guide.name].path, entry.path))
        else:
            found[entry.guide.name] = entry.guide
    return dict(sorted(found.items())), problems


def guide(name: str) -> Guide:
    """The guide `name`, loaded as matching loads it (the first directory
    wins on a duplicate, unknown keys are ignored), so it serves every guide a
    pointer names, whatever is broken elsewhere. A name that did not load
    raises: the file's own fault (`GuideError`), or, if no file has it, an
    `UnknownGuideError` listing the guides."""
    loaded, _ = _lenient()
    if name in loaded:
        return loaded[name]
    for entry in _entries(guide_dirs([])):
        if entry.path.stem == name and entry.fault is not None:
            raise _fresh(entry.fault)
    raise UnknownGuideError(f"no guide named {name!r} (guides: {', '.join(loaded) or 'none'})")


# --- text -------------------------------------------------------------------------------------------


def index_text() -> str:
    """The index (`aicad guide`, `aicad://guides`): a three-line entry per
    guide, sorted by name; no trailing newline. Tolerant, like `guide`: a
    guide that did not load is left out, and each problem ends the text as a
    line `skipped: <path>: <fault>`."""
    loaded, problems = _lenient()
    lines = [f"aicad design guides: aicad guide NAME prints one (MCP: {URI}/NAME)", ""]
    if not loaded:
        lines.append("no guides installed")
    width = max((len(name) for name in loaded), default=0)
    for g in loaded.values():
        processes = ", ".join(g.processes) or "none listed: a topic guide"
        materials = ", ".join(g.materials) or "any"
        lines += [f"{g.name.ljust(width)}  {g.title}", f"  processes {processes}  materials {materials}",
                  f"  {g.summary}"]
    if problems:
        lines.append("")
        lines += [f"skipped: {_one_line(p)}" for p in problems]
    return "\n".join(lines)


def _one_line(problem: GuideError) -> str:
    return " ".join(str(problem).split())


def guide_text(name: str) -> str:
    """A guide's body, trailing whitespace stripped (`aicad guide NAME`,
    `aicad://guides/<name>`); raises as `guide(name)` does."""
    return guide(name).body.rstrip()


# --- matching ---------------------------------------------------------------------------------------


def _parts(node: dict):
    if node.get("kind") == "part":
        yield node
    for child in node.get("children", ()):
        yield from _parts(child)


def _value(node: dict, key: str):
    resolved = node.get(key)
    return resolved.get("value") if isinstance(resolved, dict) else None


def pointers(tree: dict | None) -> tuple[list[str], list[GuideError]]:
    """`matching(tree)` and the problems met on the way (the matching path:
    never raises; a build reports each as a `bad-guide` warning). A `None`
    tree reads no guide: `([], [])`."""
    if tree is None:
        return [], []
    loaded, problems = _lenient()
    # a list, not a set: a part's value may be any type here (an `unknown-process` build's)
    kinds = [(_value(node, "process"), _value(node, "material")) for node in _parts(tree)]
    uris = [g.uri for g in loaded.values()
            if any(p in g.processes and (not g.materials or m in g.materials) for p, m in kinds)]
    return uris, problems


def matching(tree: dict | None) -> list[str]:
    """The URIs of the guides `tree` (a `part_tree`, partial or None) points
    to, sorted by name: a guide matches when a node of kind `"part"` has an
    effective process in its `processes` and, unless its `materials` is
    empty, an effective material in them. Assemblies never match; a topic
    guide (no processes) never does. A guide that does not load is skipped
    (`pointers` returns the problems too)."""
    return pointers(tree)[0]


# --- code blocks ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CodeBlock:
    """A fenced block: `lang` the info string's first word, `info` the rest,
    `code` its lines (each ending in a newline), `line` the 1-based line of
    its opening fence."""

    lang: str
    info: str
    code: str
    line: int


# An opening fence (CommonMark): up to three spaces, then three or more backticks with an info string that
# has no backtick, or three or more tildes with any info string.
_OPEN = re.compile(r"( {0,3})(`{3,}(?=[^`]*$)|~{3,})(.*)")


def code_blocks(markdown: str, path: str | os.PathLike | None = None) -> list[CodeBlock]:
    """Every fenced block of `markdown`, in order: a line starting (after at
    most three spaces) with three or more backticks or tildes, then an
    info string or nothing. It closes on a line of at least as many of the
    same character and nothing else; its lines lose the opening fence's
    indent. An unclosed fence is a `GuideError` (naming `path` when given)."""
    out, lines, i = [], markdown.split("\n"), 0
    while i < len(lines):
        opened = _OPEN.fullmatch(lines[i])
        if opened is None:
            i += 1
            continue
        indent, fence = len(opened.group(1)), opened.group(2)
        words = opened.group(3).strip().split(None, 1)
        lang, info = (words + [""])[:2] if words else ("", "")
        start, body = i, []
        i += 1
        while i < len(lines):
            close = lines[i]
            stripped = close.lstrip(" ")
            if (len(close) - len(stripped) <= 3 and stripped.startswith(fence)
                    and not stripped.rstrip().strip(fence[0])):
                break
            body.append(close[indent:] if not close[:indent].strip() else close.lstrip())
            i += 1
        else:
            raise GuideError(f"unclosed code fence at line {start + 1}", path=None if path is None else str(path))
        out.append(CodeBlock(lang, info.strip(), "".join(f"{line}\n" for line in body), start + 1))
        i += 1
    return out


def project_blocks(markdown: str, path: str | os.PathLike | None = None) -> list[tuple[CodeBlock, str | None]]:
    """Each `python` block that must build (not `python fragment`), with the
    text of the `toml project.toml` block before it (the latest), or None."""
    out, project = [], None
    for block in code_blocks(markdown, path):
        if block.lang == "toml" and block.info == "project.toml":
            project = block.code
        elif block.lang == "python" and block.info != "fragment":
            out.append((block, project))
    return out
