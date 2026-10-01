"""The design guides (spec §6, M2c): Markdown files, each with TOML front
matter naming the processes and materials it covers.

A guide file is `<name>.md` in one of `guide_dirs()`:

    +++
    name = "woodwork-casework"          # the file's stem
    title = "Woodwork: casework"
    summary = "One sentence."
    processes = ["none", "cnc"]         # process kinds; [] is a topic guide
    materials = ["pine", "oak"]         # [] is any material
    +++
    # Woodwork: casework
    ...

The front matter has exactly those keys; the body starts with `# <title>`.
A process kind is not checked here: a process add-on may ship a guide for
its own kind, from its own directory (`register_dir`, or the environment
variable `AICAD_GUIDE_DIRS`, which the build worker inherits).

- `load_guides()`, `guide(name)`: the guides by name;
- `index_text()`, `guide_text(name)`: what `aicad guide` and the MCP
  resources `aicad://guides`, `aicad://guides/<name>` show;
- `matching(tree)`: the URIs of the guides a build's part tree points to
  (`BuildResult.to_dict()["guides"]`);
- `code_blocks(markdown)`, `project_blocks(markdown)`: the fenced blocks of
  a guide or the README, which the tests build.

Pure Python: never imports OCP or `aicad.kernel` (the meta-test checks)."""
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from aicad.errors import AicadError

PACKAGE_DIR = Path(__file__).resolve().parent

# Where guides are read from, in order; a process add-on appends its own with `register_dir`.
GUIDE_DIRS: list[Path] = [PACKAGE_DIR]

ENV = "AICAD_GUIDE_DIRS"
URI = "aicad://guides"
KEYS = ("name", "title", "summary", "processes", "materials")
FENCE = "+++"


class GuideError(AicadError):
    """A guide file that does not parse, two guides of one name, or a guide
    asked for by a name no guide has."""

    code = "bad-request"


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
    """Add a directory of guides after those already in `GUIDE_DIRS` (once:
    registering it again does nothing). It must exist."""
    directory = Path(path).resolve()
    if not directory.is_dir():
        raise GuideError("not a directory of guides", path=str(directory))
    if directory not in GUIDE_DIRS:
        GUIDE_DIRS.append(directory)


def guide_dirs() -> list[Path]:
    """`GUIDE_DIRS`, then each directory in `AICAD_GUIDE_DIRS`
    (`os.pathsep`-separated) not already listed. An empty entry, or one that
    is not a directory, is skipped."""
    out = list(GUIDE_DIRS)
    for entry in os.environ.get(ENV, "").split(os.pathsep):
        if not entry.strip():
            continue
        directory = Path(entry).resolve()
        if directory.is_dir() and directory not in out:
            out.append(directory)
    return out


# --- parsing ----------------------------------------------------------------------------------------


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def parse_guide(text: str, path: Path) -> Guide:
    """The guide in `text`, read from `path` (whose stem must be its name).
    Any fault is a `GuideError` naming the file."""
    path = Path(path)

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
    extra = [k for k in meta if k not in KEYS]
    if extra:
        raise fault(f"the front matter has unknown key {', '.join(extra)} (keys: {', '.join(KEYS)})")
    for key in ("name", "title", "summary"):
        if not isinstance(meta[key], str) or not meta[key].strip():
            raise fault(f"{key} must be a non-empty string, got {meta[key]!r}")
    if meta["name"] != path.stem:
        raise fault(f"name {meta['name']!r} is not the file's stem {path.stem!r}")
    for key in ("processes", "materials"):
        if not _strings(meta[key]):
            raise fault(f"{key} must be a list of strings, got {meta[key]!r}")
    body = "\n".join(lines[end + 1:])
    heading = f"# {meta['title']}"
    if body.split("\n", 1)[0].rstrip() != heading:
        raise fault(f"the body must start with the title line {heading!r}")
    return Guide(meta["name"], meta["title"], meta["summary"], tuple(meta["processes"]), tuple(meta["materials"]),
                 body, path)


def load_guides() -> dict[str, Guide]:
    """Every `*.md` in `guide_dirs()`, by name, sorted by name. Two guides
    of one name are a `GuideError` naming both files."""
    found: dict[str, Guide] = {}
    for directory in guide_dirs():
        for path in sorted(directory.glob("*.md")):
            g = parse_guide(path.read_text(encoding="utf-8"), path)
            if g.name in found:
                raise GuideError(f"two guides named {g.name!r}: {found[g.name].path} and {path}", path=str(path))
            found[g.name] = g
    return dict(sorted(found.items()))


def guide(name: str) -> Guide:
    """The guide `name`; an unknown name is a `GuideError` listing the guides."""
    loaded = load_guides()
    if name not in loaded:
        raise GuideError(f"no guide named {name!r} (guides: {', '.join(loaded) or 'none'})")
    return loaded[name]


# --- text -------------------------------------------------------------------------------------------


def index_text() -> str:
    """The index (`aicad guide`, `aicad://guides`): a three-line entry per
    guide, sorted by name; no trailing newline."""
    loaded = load_guides()
    lines = [f"aicad design guides: aicad guide NAME prints one (MCP: {URI}/NAME)", ""]
    if not loaded:
        return "\n".join([*lines, "no guides installed"])
    width = max(len(name) for name in loaded)
    for g in loaded.values():
        processes = ", ".join(g.processes) or "none listed: a topic guide"
        materials = ", ".join(g.materials) or "any"
        lines += [f"{g.name.ljust(width)}  {g.title}", f"  processes {processes}  materials {materials}",
                  f"  {g.summary}"]
    return "\n".join(lines)


def guide_text(name: str) -> str:
    """A guide's body, trailing whitespace stripped (`aicad guide NAME`,
    `aicad://guides/<name>`)."""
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


def matching(tree: dict | None) -> list[str]:
    """The URIs of the guides `tree` (a `part_tree`, partial or None) points
    to, sorted by name: a guide matches when a node of kind `"part"` has an
    effective process in its `processes` and, unless its `materials` is
    empty, an effective material in them. Assemblies never match; a topic
    guide (no processes) never does."""
    if tree is None:
        return []
    kinds = {(_value(node, "process"), _value(node, "material")) for node in _parts(tree)}
    return [g.uri for g in load_guides().values()
            if any(p in g.processes and (not g.materials or m in g.materials) for p, m in kinds)]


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


def code_blocks(markdown: str) -> list[CodeBlock]:
    """Every backtick-fenced block of `markdown`, in order. A fence closes on
    a line of at least as many backticks; an unclosed fence is a
    `GuideError`."""
    out, lines, i = [], markdown.split("\n"), 0
    while i < len(lines):
        stripped = lines[i].lstrip()
        if not stripped.startswith("```"):
            i += 1
            continue
        indent = len(lines[i]) - len(stripped)
        ticks = len(stripped) - len(stripped.lstrip("`"))
        words = stripped[ticks:].strip().split(None, 1)
        lang, info = (words + ["", ""])[:2] if words else ("", "")
        start, body = i, []
        i += 1
        while i < len(lines):
            close = lines[i].strip()
            if close.startswith("`" * ticks) and not close.strip("`"):
                break
            body.append(lines[i][indent:] if not lines[i][:indent].strip() else lines[i].lstrip())
            i += 1
        else:
            raise GuideError(f"unclosed code fence at line {start + 1}")
        out.append(CodeBlock(lang, info.strip(), "".join(f"{line}\n" for line in body), start + 1))
        i += 1
    return out


def project_blocks(markdown: str) -> list[tuple[CodeBlock, str | None]]:
    """Each `python` block that must build (not `python fragment`), with the
    text of the `toml project.toml` block before it (the latest), or None."""
    out, project = [], None
    for block in code_blocks(markdown):
        if block.lang == "toml" and block.info == "project.toml":
            project = block.code
        elif block.lang == "python" and block.info != "fragment":
            out.append((block, project))
    return out
