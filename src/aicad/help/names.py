"""`aicad help <Name>` (probe FINDINGS quick fix 6): the page of one exported name, so an agent reads a signature,
a docstring or a dataclass's fields without Python's `inspect` (four probe runs did).

A name is looked up as written in a part file: `Swing` or `mech.Swing` (`from aicad.kits import mech`),
`BallBearingSpec` or `parts.BallBearingSpec`, `aicad.kits.mech.Swing`, a member by its dotted path
(`mech.Swing.to`, `mech.NEMA17.torque`), or a namespace itself (`mech`). A bare name is looked for in `aicad`'s
own names, then in each namespace of `namespaces()` (every kit's from its help file, `aicad.help.kit_files`); a name spelt so once in any case is that one (`swing`); a name
two namespaces export for different things (`hex_key`) prints both pages. A name nothing exports raises
`UnknownNameError`, naming the close names.

The page: a header line with the import that gives the name, then a class's or function's signature (without
annotations; on lines under 120 characters), its docstring, a dataclass's fields (each with its type and default:
the constructor's keywords), a class's own methods and properties (each with its docstring's first line); a
dataclass value's fields with their values (a nested one by its path, `torque.holding`); a module's docstring and
names. `exported()` lists every exported name, for `aicad help --find` and the close names.

Pure Python: importing it, and every page of a name in a pure module, never loads OCP or the kernel (the names of
`aicad._build`, `aicad.variants`, `aicad.project` and `aicad.kernel` do, when asked for: `exported(pure=True)` leaves them out)."""
import dataclasses
import difflib
import inspect
import re
import textwrap
from importlib import import_module
from typing import NamedTuple

from aicad.errors import AicadError
from aicad.help.kit_files import kits as kit_helps

# The core's namespaces: (the prefix, the module, how a part file imports it), in the order a bare name is looked for
# (the kits' after them, so a core part, `Foot`, is never read as a kit's): a namespace with an import line is
# written by its prefix (`mech.Swing`, after `from aicad.kits import mech`); one without, by the name alone
# (`from aicad.parts import Foot`); "" is aicad's own names (`from aicad import reach`). Every kit's namespace comes
# from its help file (`aicad.help.kit_files`): `namespaces()`.
NAMESPACES = (
    ("", "aicad", None),
    ("parts", "aicad.parts", None),
    ("hole", "aicad.hole", "from aicad import hole"),
    ("thread", "aicad.thread", "from aicad import thread"),
    ("structure", "aicad.structure", None),
    ("cards", "aicad.cards", None),
)
# aicad's own names from modules that load the kernel when imported
_KERNEL_MODULES = ("aicad._build", "aicad.variants", "aicad.project", "aicad.kernel")
WIDTH = 118  # a signature wraps under this many characters
MEMBER_WIDTH = 150  # a member's or a value's line is cut at this many


class UnknownNameError(AicadError):
    """A name no namespace exports (`aicad help` exits 2 with it)."""


class HelpEntry(NamedTuple):
    alias: str  # the namespace's prefix: "mech", "parts"; "" for aicad's own names
    module: str  # the namespace's module: "aicad.kits.mech"
    name: str  # the name in that namespace: "Swing"
    imports: str | None  # the namespace's import line, when a part file writes its prefix

    @property
    def shown(self) -> str:
        """As a part file writes it: `mech.Swing`, `BallBearingSpec`, `reach`."""
        return f"{self.alias}.{self.name}" if self.imports else self.name

    @property
    def qualified(self) -> str:
        """With its namespace's prefix whatever the style (`parts.hex_key`): to tell two of one name apart."""
        return f"{self.alias}.{self.name}" if self.alias else self.name

    @property
    def importing(self) -> str:
        """`from aicad.kits import mech`, `from aicad.parts import BallBearingSpec`, `from aicad import reach`."""
        return self.imports or f"from {self.module} import {self.name}"


def namespaces() -> tuple:
    """Every namespace a name is looked for in, in order: the core's (`NAMESPACES`), then each kit's
    (`aicad.help.kit_files.kits`: its prefix, its module, its import line)."""
    return (*NAMESPACES, *((h.prefix, h.module, h.imports) for h in kit_helps()))


def _names(module) -> list[str]:
    """A namespace's exported names: its `__all__`, else its public names defined in it."""
    names = getattr(module, "__all__", None)
    if names is not None:
        return list(names)
    return [n for n, v in vars(module).items() if not n.startswith("_") and getattr(v, "__module__", "") ==
            module.__name__]


def _top_module(name: str) -> str:
    """The module aicad's own name comes from, without importing it (`aicad._LAZY`)."""
    import aicad

    return aicad._LAZY.get(name, f"aicad.{name}")


def exported(*, pure: bool = False) -> list[HelpEntry]:
    """Every exported name, each namespace in `namespaces()` order, sorted within it. `pure`: without aicad's own
    names whose modules load the kernel (`build`, `evaluate`, `Built`, ...)."""
    out = []
    for alias, module_name, imports in namespaces():
        module = import_module(module_name)
        for name in sorted(_names(module), key=str.lower):
            if pure and not alias and _top_module(name).startswith(_KERNEL_MODULES):
                continue
            out.append(HelpEntry(alias, module_name, name, imports))
    return out


def value_of(entry: HelpEntry):
    """The object an entry names (importing its namespace)."""
    return getattr(import_module(entry.module), entry.name)


def _member(obj, path: list[str]):
    """The member at `path` below `obj` (`["to"]` of `Swing`), or None."""
    for part in path:
        try:
            obj = inspect.getattr_static(obj, part) if inspect.isclass(obj) else getattr(obj, part)
        except AttributeError:
            return None
        if isinstance(obj, (staticmethod, classmethod)):
            obj = obj.__func__
    return obj


def resolve(name: str) -> list[tuple[str, str, object]]:
    """`(shown, import line, object)` for each thing `name` names (several for a name two namespaces export for
    different things), else raises `UnknownNameError`."""
    wanted = name.strip().removeprefix("aicad.")
    for alias, module_name, imports in namespaces()[1:]:  # a namespace's prefix, as written or by its module's path
        for prefix in dict.fromkeys((alias, module_name.removeprefix("aicad."))):
            if wanted == prefix:
                package, _, last = module_name.rpartition(".")
                return [(alias, imports or f"from {package} import {last}", import_module(module_name))]
            if wanted.startswith(prefix + "."):
                head, *rest = wanted[len(prefix) + 1:].split(".")
                if head in _names(import_module(module_name)):
                    entry = HelpEntry(alias, module_name, head, imports)
                    obj = _member(value_of(entry), rest)
                    if obj is not None:
                        return [(f"{alias}.{head}" + "".join(f".{r}" for r in rest), entry.importing, obj)]
    head, *rest = wanted.split(".")
    entries = exported()
    matches = [e for e in entries if e.name == head] or [e for e in entries if e.name.lower() == head.lower()]
    found, seen = [], set()
    for entry in matches:
        obj = _member(value_of(entry), rest)
        if obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            found.append((entry, obj))
    tail = "".join(f".{r}" for r in rest)
    if len(found) == 1:
        entry, obj = found[0]
        return [(entry.shown + tail, entry.importing, obj)]
    if found:  # one name, several things: each by its namespace's prefix
        return [(entry.qualified + tail, entry.importing, obj) for entry, obj in found]
    raise UnknownNameError(_unknown(name, entries))


def _unknown(name: str, entries: list[HelpEntry]) -> str:
    from aicad.help.pages import TOPICS

    last = name.strip().split(".")[-1].lower()
    by_name: dict[str, list[str]] = {}
    for e in entries:
        by_name.setdefault(e.name.lower(), []).append(e.shown)
    close = [shown for n in difflib.get_close_matches(last, list(by_name), n=4, cutoff=0.6) for shown in by_name[n]]
    guess = f"; did you mean {', '.join(close[:5])}?" if close else "."
    return (f"{name} is no help topic and no exported name{guess} Search every page: aicad help --find {name}. "
            f"The topics: {', '.join(t for t, _, _ in TOPICS)}; aicad help api lists every name.")


# --- the page ----------------------------------------------------------------------------------------------------


def _annotation(tp) -> str:
    """A field's type as written, without module paths: `Quantity | None`, `str`, `tuple[Quantity, Quantity]`."""
    text = tp.__name__ if isinstance(tp, type) else str(tp)
    return re.sub(r"\b(?:[A-Za-z_]\w*\.)+([A-Za-z_]\w*)", r"\1", text).replace("typing.", "")


def _parameters(sig: inspect.Signature) -> list[str]:
    """Each parameter as written (`at=None`, `*args`), the bare `*` and `/` markers in place, no annotations."""
    out, star_done = [], False
    params = list(sig.parameters.values())
    for i, p in enumerate(params):
        if p.kind is p.VAR_POSITIONAL:
            out.append(f"*{p.name}")
            star_done = True
            continue
        if p.kind is p.KEYWORD_ONLY and not star_done:
            out.append("*")
            star_done = True
        text = f"**{p.name}" if p.kind is p.VAR_KEYWORD else p.name
        if p.default is not p.empty:
            text += f"={p.default}" if hasattr(p.default, "dim") else f"={repr(p.default)}"
        out.append(text)
        if p.kind is p.POSITIONAL_ONLY and (i + 1 == len(params) or params[i + 1].kind is not p.POSITIONAL_ONLY):
            out.append("/")
    return out


def signature_lines(keyword: str, name: str, obj) -> list[str]:
    """`class Swing(part, about, ...)` or `def reach(...)`, wrapped under `WIDTH` characters; [] without one."""
    try:
        sig = inspect.signature(obj)
    except (TypeError, ValueError):  # a builtin or a class without a Python __init__
        return []
    params = _parameters(sig)
    line = f"{keyword} {name}({', '.join(params)})"
    if len(line) <= WIDTH:
        return [line]
    lines, current = [], f"{keyword} {name}("
    for i, p in enumerate(params):
        piece = p + (", " if i + 1 < len(params) else ")")
        if len(current) + len(piece.rstrip()) > WIDTH:
            lines.append(current.rstrip())
            current = "    "
        current += piece
    return [*lines, current]


def _doc(obj) -> list[str]:
    doc = obj.__doc__ if isinstance(getattr(obj, "__doc__", None), str) else None
    if not doc:
        return ["(no docstring)"]
    lines = inspect.cleandoc(doc).splitlines()
    module = inspect.getmodule(obj)
    module_doc = module.__doc__ if module is not None else None
    if "the module docstring" in doc and isinstance(module_doc, str) and module_doc.strip():
        # a docstring that points at its module's (mech.Linkage): help shows that too (the depth probes' lamp)
        lines += ["", f"the module docstring ({module.__name__}):", *inspect.cleandoc(module_doc).splitlines()]
    return lines


def _first_line(obj) -> str:
    doc = getattr(obj, "__doc__", None)
    if not isinstance(doc, str) or not doc.strip():
        return ""
    return inspect.cleandoc(doc).split("\n\n")[0].replace("\n", " ")


def _cut(line: str, width: int = MEMBER_WIDTH) -> str:
    return line if len(line) <= width else line[:width - 3].rstrip() + "..."


def _fields(cls) -> list[str]:
    out = ["fields:"]
    for f in dataclasses.fields(cls):
        if not f.init:
            continue
        if f.default is not dataclasses.MISSING:
            default = f" = {f.default}" if hasattr(f.default, "dim") else f" = {repr(f.default)}"
        elif f.default_factory is not dataclasses.MISSING:
            default = f" = {f.default_factory.__name__}()"
        else:
            default = " (required)"
        out.append(f"  {f.name}: {_annotation(f.type)}{default}")
    return out


def _members(cls) -> list[str]:
    """A class's own public methods and properties, each with its docstring's first line."""
    fields = {f.name for f in dataclasses.fields(cls)} if dataclasses.is_dataclass(cls) else set()
    out = []
    for name, value in vars(cls).items():
        if name.startswith("_") or name in fields:
            continue
        if isinstance(value, (staticmethod, classmethod)):
            value = value.__func__
        if isinstance(value, property):
            head, doc = f"{name} (property)", _first_line(value)
        elif inspect.isfunction(value):
            params = _parameters(inspect.signature(value))
            head, doc = f"{name}({', '.join(p for p in params if p not in ('self', 'cls'))})", _first_line(value)
        else:
            continue
        out.append(_cut(f"  {head}: {doc}" if doc else f"  {head}"))
    if not out:
        return []
    cut = [line for line in out if line.endswith("...")]
    tail = ([f"  (a line cut at ... is whole on its own page: aicad help {cls.__name__}."
             f"{cut[0].split('(')[0].strip()})"] if cut else [])
    return ["methods and properties:", *out, *tail]


def _bases(cls) -> list[str]:
    bases = [b for b in cls.__bases__ if b is not object]
    return [f"based on: {', '.join(f'{b.__name__} ({b.__module__})' for b in bases)}"] if bases else []


def _quantity(value) -> str:
    text = str(value)
    tol = getattr(value, "tolerance", None)
    if tol:
        text += f" ({tol[0].value:g} to {tol[1]})"
    if getattr(value, "typical", False):
        text += " typical"
    return text


def _plain(value) -> str:
    if hasattr(value, "dim"):
        return _quantity(value)
    if isinstance(value, (tuple, list)) and value and all(hasattr(v, "dim") for v in value):
        return ", ".join(_quantity(v) for v in value)
    if isinstance(value, str):
        return value
    text = str(value)
    return text if not text.startswith("<") else repr(value)


def _values(obj, prefix: str = "", depth: int = 0) -> list[str]:
    out = []
    for f in dataclasses.fields(obj):
        value = getattr(obj, f.name)
        if dataclasses.is_dataclass(value) and type(value).__str__ is object.__str__ and depth < 1:
            out += _values(value, f"{prefix}{f.name}.", depth + 1)
        else:
            out.append(_cut(f"  {prefix}{f.name} = {_plain(value)}"))
    return out


def page(shown: str, importing: str, obj) -> list[str]:
    """The lines of one name's page."""
    head = f"{shown}  ({importing})"
    if inspect.ismodule(obj):
        doc = _doc(obj)
        names = textwrap.wrap(", ".join(sorted(_names(obj), key=str.lower)), WIDTH, initial_indent="names: ",
                              subsequent_indent="  ", break_on_hyphens=False)
        return [head, f"module {obj.__name__}", "", *doc, "", *names]
    if inspect.isclass(obj):
        lines = [head, *signature_lines("class", obj.__name__, obj), "", *_doc(obj)]
        if dataclasses.is_dataclass(obj):
            lines += ["", *_fields(obj)]
        members = _members(obj)
        lines += ["", *members] if members else []
        bases = _bases(obj)
        return lines + (["", *bases] if bases else [])
    if callable(obj) and (inspect.isfunction(obj) or inspect.ismethod(obj) or hasattr(obj, "__wrapped__")):
        return [head, *signature_lines("def", obj.__name__, obj), "", *_doc(obj)]
    cls = type(obj)
    if dataclasses.is_dataclass(obj) and not hasattr(obj, "dim"):  # a Quantity is a value: mm = 1mm
        named = _shown_of(cls)
        what = f"a {cls.__name__} (aicad help {named}: what each field means)" if named else f"a {cls.__name__}"
        return [head, what, *_values(obj)]
    return [head, _cut(f"{shown.split('.')[-1]} = {_plain(obj)}  (a {cls.__name__})")]


def _shown_of(cls) -> str | None:
    """How a part file writes an exported class (`NemaSpec`), or None when nothing exports it."""
    return next((e.shown for e in exported(pure=True) if e.name == cls.__name__ and value_of(e) is cls), None)


def name_text(name: str) -> str:
    """The text of `aicad help <name>` (no trailing newline); raises `UnknownNameError`."""
    found = resolve(name)
    if len(found) == 1:
        return "\n".join(page(*found[0]))
    lines = [f"{name} names {len(found)} things: "
             + ", ".join(f"{shown} ({importing})" for shown, importing, _ in found)]
    for item in found:
        lines += ["", *page(*item)]
    return "\n".join(lines)
