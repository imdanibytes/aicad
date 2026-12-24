"""Kit help (kit help spec, 2026-11-17): each kit ships its own help beside its code, as data, and `aicad help`,
`aicad help <name>`, `aicad help --find` and the MCP resources read it. A kit added later is in every one of them
with no edit to the core.

The format: one TOML file per kit, `help.toml` in a kit package (`aicad/kits/rf/help.toml`) or `<module>.help.toml`
beside a one-file kit (a project's `my_kit.py` and `my_kit.help.toml`):

    format = 1                                # this format's version
    prefix = "rf"                             # how a part file writes its names: rf.PatchArray (default: the
                                              # module's last part)
    imports = "from aicad.kits import rf"     # the import that gives the prefix (default: from <parent> import <last>)

    [[topic]]                                 # none or several: `aicad help <name>`, aicad://reference/<name>
    name = "rf"
    page = "aicad.kits.rf.help:rf_text"       # "module:function" printing the page, inside the kit
    summary = "antennas: rf.PatchArray, ..."  # its line in `aicad help`
    resource = "antennas: ..."                # the MCP resource's description (default: the summary)

    [hint]                                    # none or one: an info where a design's files name one of `words` in
    code = "gears-available"                  # prose (a docstring, a comment, a text) and none imports the kit
    words = ["gears", "planetary"]
    says = "aicad has involute gears (...)"   # what the kit would give it

Every name in the kit module's `__all__` is then a name page (`aicad help rf.PatchArray`) and searched by `--find`;
the topics follow the core's in `aicad help`'s index, grouped under their kit. The kits are found, not listed: every kit
under `aicad/kits/` with a help file (by file name, never importing the kit), then every registered kit's
module (`aicad.kit`, a project's own kit too) that has one. A file with a key this format does not have,
a core prefix, a topic or prefix a kit before it took, or (by `aicad.help.pages.TOPICS`) a kit topic the core has, is
refused: `KitHelpError` for a built-in kit; a project's kit's help is left out and `aicad help` names it (`gathered`),
so one bad file never takes the help of every kit down.

Pure Python: reads files; imports a kit only when its page or names are asked for."""
import tomllib
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from aicad.errors import AicadError
from aicad.kit import every_kit, per_registry

FORMAT = 1
FILE = "help.toml"  # in a kit package
SUFFIX = ".help.toml"  # beside a one-file kit: my_kit.py, my_kit.help.toml
KITS = Path(__file__).parents[1] / "kits"  # the built-in kits
_KEYS = {"format", "prefix", "imports", "topic", "hint"}
_HINT_KEYS = {"code", "words", "says"}
_TOPIC_KEYS = {"name", "page", "summary", "resource"}


class KitHelpError(AicadError):
    """A kit's help file that does not read (a key this format lacks, a page that is no "module:function"), or two
    kits taking one topic or prefix."""


@dataclass(frozen=True)
class KitTopic:
    """One topic a kit ships: `name` (`aicad help <name>`), `page` ("module:function"), `summary` (its index line),
    `resource` (the MCP resource's description), `kit` (the kit's module)."""

    name: str
    page: str
    summary: str
    resource: str
    kit: str


@dataclass(frozen=True)
class KitHint:
    """What a build says where a design's files name one of `words` in prose and none imports the kit: `says`, an info
    under `code`."""

    code: str
    words: tuple
    says: str


@dataclass(frozen=True)
class KitHelp:
    """A kit's help file read: `module` (the kit: "aicad.kits.rf"), `prefix` ("rf"), `imports` (the import line),
    `topics`, `path` (the file) and `hint` (`KitHint`, None: none)."""

    module: str
    prefix: str
    imports: str
    topics: tuple
    path: Path
    hint: KitHint | None = None


def _text(value, what: str, path: Path) -> str:
    if not isinstance(value, str) or not value.strip():
        raise KitHelpError(f"{path}: {what} is non-empty text, got {value!r}")
    return value.strip()


def parse(text: str, module: str, path: Path = Path("help.toml")) -> KitHelp:
    """A help file's text, for the kit `module`; raises `KitHelpError` naming what is wrong."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise KitHelpError(f"{path}: not TOML ({e})") from None
    unknown = sorted(set(data) - _KEYS)
    if unknown:
        raise KitHelpError(f"{path}: {unknown[0]!r} is no kit help key (the keys: {', '.join(sorted(_KEYS))})")
    if data.get("format", FORMAT) != FORMAT:
        raise KitHelpError(f"{path}: format {data.get('format')!r}; this aicad reads format {FORMAT}")
    package, _, last = module.rpartition(".")
    prefix = _text(data.get("prefix", last), "prefix", path)
    if not prefix.isidentifier():
        raise KitHelpError(f"{path}: prefix is a Python name (rf), got {prefix!r}")
    imports = _text(data.get("imports", f"from {package} import {last}" if package else f"import {last}"),
                    "imports", path)
    raw = data.get("topic", [])
    if not isinstance(raw, list) or not all(isinstance(t, dict) for t in raw):
        raise KitHelpError(f"{path}: topic is a table array ([[topic]] name, page, summary)")
    topics = []
    for t in raw:
        unknown = sorted(set(t) - _TOPIC_KEYS)
        if unknown:
            raise KitHelpError(f"{path}: {unknown[0]!r} is no topic key (the keys: {', '.join(sorted(_TOPIC_KEYS))})")
        name = _text(t.get("name"), "a topic's name", path)
        page = _text(t.get("page"), f"topic {name!r}'s page", path)
        where, colon, function = page.partition(":")
        if not colon or not function.isidentifier() or not all(p.isidentifier() for p in where.split(".")):
            raise KitHelpError(f"{path}: topic {name!r}'s page is \"module:function\" (\"aicad.kits.rf.help:rf_text\"), "
                               f"got {page!r}")
        summary = _text(t.get("summary"), f"topic {name!r}'s summary", path)
        resource = _text(t.get("resource", summary), f"topic {name!r}'s resource", path)
        topics.append(KitTopic(name, page, summary, resource, module))
    names = [t.name for t in topics]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise KitHelpError(f"{path}: two topics are named {twice[0]!r}")
    return KitHelp(module, prefix, imports, tuple(topics), path, _hint(data.get("hint"), path))


def _hint(raw, path: Path) -> KitHint | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != _HINT_KEYS:
        raise KitHelpError(f"{path}: hint is a table of {', '.join(sorted(_HINT_KEYS))}, got {raw!r}")
    words = raw["words"]
    if not isinstance(words, list) or not words:
        raise KitHelpError(f"{path}: hint's words is a list of words, got {words!r}")
    return KitHint(_text(raw["code"], "hint's code", path), tuple(_text(w, "a hint's word", path) for w in words),
                   _text(raw["says"], "hint's says", path))


def help_file(module: str) -> Path | None:
    """Where `module`'s help file is (`help.toml` in its package, `<name>.help.toml` beside a one-file module), or
    None when it has none or is not found."""
    try:
        spec = find_spec(module)
    except (ImportError, ValueError):
        return None
    if spec is None:
        return None
    if spec.submodule_search_locations:
        for folder in spec.submodule_search_locations:
            path = Path(folder) / FILE
            if path.is_file():
                return path
        return None
    if spec.origin is None or not spec.has_location:
        return None
    path = Path(spec.origin)
    path = path.with_name(path.name.removesuffix(path.suffix) + SUFFIX)
    return path if path.is_file() else None


@per_registry
def _read(path: Path, module: str) -> KitHelp:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise KitHelpError(f"{path} does not read as UTF-8 text: {err}") from None
    return parse(text, module, path)


def read(module: str) -> KitHelp | None:
    """`module`'s help (None when it ships none)."""
    path = help_file(module)
    return _read(path, module) if path is not None else None


def builtin_modules() -> tuple:
    """The built-in kits that ship help, by name: each `aicad/kits/<name>/help.toml` and `<name>.help.toml`."""
    found = {}
    for path in KITS.iterdir():
        if path.is_dir() and (path / FILE).is_file() and (path / "__init__.py").is_file():
            found[path.name] = f"aicad.kits.{path.name}"
        elif path.name.endswith(SUFFIX) and (KITS / (path.name.removesuffix(SUFFIX) + ".py")).is_file():
            found[path.name.removesuffix(SUFFIX)] = f"aicad.kits.{path.name.removesuffix(SUFFIX)}"
    return tuple(found[name] for name in sorted(found))


RESERVED = ("parts", "hole", "thread", "structure", "cards")  # the core's prefixes (`help_names.NAMESPACES`)


def builtin(module: str) -> bool:
    return module.startswith("aicad.kits.")


def refuse(refused: dict, module: str, why: str) -> None:
    """A built-in kit's bad help raises `KitHelpError` (a test catches it before a merge); a project's kit's is left
    out, its reason put in `refused`, so one bad file never takes `aicad help` down."""
    if builtin(module):
        raise KitHelpError(why)
    refused[module] = why


def kits() -> tuple:
    """Every kit's help that reads (`gathered`)."""
    return gathered()[0]


def gathered() -> tuple:
    """`(helps, refused)`: every kit's help, the built-in kits by name, then each registered kit (a project's) not
    among them; and each project's kit left out -> why (`aicad help` says so).
    A help file that does not read, or a kit taking a core prefix, or a prefix or topic a kit before it took, raises
    `KitHelpError` for a built-in kit; a project's kit is left out instead. A core topic: see
    `aicad.help.pages.TOPICS`."""
    modules = list(builtin_modules())
    modules += [k.module for k in every_kit() if k.module not in modules]
    out, refused, prefixes, topics = [], {}, {}, {}
    for module in modules:
        try:
            h = read(module)
        except KitHelpError as e:
            refuse(refused, module, str(e))
            continue
        if h is None:
            continue
        why = (f"{h.path}: prefix {h.prefix!r} is the core's ({h.prefix}.<name>)" if h.prefix in RESERVED else
               f"{h.path}: prefix {h.prefix!r} is {prefixes[h.prefix]}'s too" if h.prefix in prefixes else
               next((f"{h.path}: topic {t.name!r} is {topics[t.name]}'s too" for t in h.topics if t.name in topics),
                    None))
        if why is not None:
            refuse(refused, module, why)
            continue
        prefixes[h.prefix] = module
        topics.update({t.name: module for t in h.topics})
        out.append(h)
    return tuple(out), refused


def topics() -> tuple:
    """Every kit's topics, kit by kit (`kits()` order), each in its file's order."""
    return tuple(t for h in kits() for t in h.topics)


def of(module: str) -> KitHelp | None:
    """The help of the kit `module` (or of the kit a module is part of: "aicad.kits.rf.patch"), else None."""
    return next((h for h in kits() if module == h.module or module.startswith(h.module + ".")), None)
