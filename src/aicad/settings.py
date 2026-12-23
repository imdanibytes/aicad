"""Settings declared by kits (open core spec §4.4): a kit's `project.toml` section is a `Settings` class of its own,
declared in `Kit(settings=(...,))` and merged by the settings section's handler (`aicad.kit.settings_section`), so the core
reads no kit's section by name and `aicad help project` is written from the declarations.

A settings class is a frozen dataclass, one per section, each field declared with `setting(...)`:

    @dataclass(frozen=True)
    class CutSettings(Settings):
        section: ClassVar[str] = "cut"
        help: ClassVar[str] = "profile cutting from plate, read on cut parts ..."

        method: str = setting("laser", '"laser"', "or \\"waterjet\\" or \\"plasma\\": ...", values=METHODS)
        kerf: Quantity | None = setting(None, '"0.2mm"', "an example (default: the method's) ...", unit="length",
                                        check=_bad_kerf)

- the class: `section` (its `[name]`, lower case), `help` (the help page's header after `[name]  `; a `\\n` breaks
  its line, the next indented two), `unknown_key` (the words an unknown key is refused in, else "unknown key (keys:
  ...)", listing them in their declared order), and `invalid()`, a check across its fields (`(key, problem)` or
  None: the FDM printer's layer height, at most its nozzle).
- each field, `setting(default, shown, help, unit=, check=, read=, values=, checked=)`: its default; `shown`, the
  TOML value its help line shows (the default, or an example the help says is one); `help`, the line's words (a `\\n`
  breaks it, the next indented four); `unit`, the `Quantity` dimension a TOML string is read as ("length", "area", "angle",
  "force"), refused in `expected_quantity`'s words; `read`, a reader of its own (`(raw, filename, key) -> value`,
  refusing with `refused`), in place of the unit's; `check`, why a value is not one (`value -> str | None`), run once
  as the class is made (from a table read or in code); a reader shapes the value and leaves the checking to it; `values`, the values it takes (refused as "expected one of
  ..."), where it has no `check`; `checked` False for a setting only the fab pack and drawings read, never a check,
  a lint or a part's build (left out of the checks' cache keys: `[cnc] tolerance`). `read` and `check` are callables
  or `"module:function"` names, read on first use.

One generic reader, `Settings.read(table, filename)`, turns a TOML table into the class, refusing an unknown key
or a bad value as `bad-profile` (`ProfileError`, its path `section.key`). `Profile.settings("cnc")` returns the
section's object, its defaults where the project has no table (`aicad.profile`). Reading a field records
`"cnc.cutter"` while a part records (`aicad.profile.recording_reads`), as a `Profile` field's name is.

The core's own sections (`CORE`: `[project]`, `[drawing]`, `[fits]`, `[materials]`, `[material]`, `[cache]`,
`[catalog]`, `[tasks]`) are `aicad.profile`'s and refused to a kit. `import_project_kits` imports a project's own kits
(`[project] kits`) before any of its sections is read; `split_override` is the rule an override (`-o`, `[tasks]
overrides`) is held to. Pure Python: never imports OCP or
`aicad.kernel`; the quantity parsing every section shares lives here too."""
import math
import re
import tomllib
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import MISSING, dataclass, field, fields
from pathlib import Path
from typing import ClassVar

from aicad.core.units import MPa, N, Quantity, bar, cm, deg, inch, kN, kPa, m, mm, mm2, psi, um
from aicad.errors import AicadError
from aicad.kit import every_kit, installed, load, ready
from aicad.core.named import Names
from aicad.run_context import profile_reads as _reads

PROJECT_FILE = "project.toml"  # the project's file, at its root (`aicad.profile.find_root`)
# the core's own sections of project.toml (`aicad.profile`), refused to a kit; `[project]` first, the kits' after it
CORE = ("project", "drawing", "fits", "materials", "material", "cache", "catalog", "tasks")

# every length unit the DSL names (the shed: `-o length=3.6m`); simulation mode: a force, pressure or torque param's
# units too (`-o inlet=3bar`, `-o load=0.8kN`, `-o drive=0.4Nm`)
_UNIT = {"mm2": mm2, "cm2": 100 * mm2, "mm": mm, "cm": cm, "m": m, "um": um, "µm": um, "in": inch, "deg": deg, "N": N, "kN": kN, "MPa": MPa,
         "kPa": kPa, "bar": bar, "psi": psi, "Nm": N * m, "N*m": N * m, "N·m": N * m}
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_VALUE = re.compile(rf"({_NUMBER})\s*({'|'.join(re.escape(u) for u in sorted(_UNIT, key=len, reverse=True))})")
# A number followed only by a (possibly unknown) unit word: its number is
# reused in the "like ..." example. Anything else gets the default example.
_NUMBER_AND_WORD = re.compile(rf"({_NUMBER})\s*[A-Za-z]*")
_EXAMPLE_UNIT = {"length": "mm", "area": "mm2", "angle": "deg", "force": "N", "stress": "bar", "torque": "Nm"}


class ProfileError(AicadError):
    """A bad `project.toml`: the file is the error's `source` (`project.toml`,
    or `project.toml:LINE` for a TOML syntax error) and the key its `path`
    (`fdm.min_wall`), as in `to_dict()`. `str()` reads
    `"<file>: <key>: <message>"`."""

    code = "bad-profile"

    def __str__(self) -> str:
        return ": ".join(part for part in (self.source, self.path, self.message) if part)


def refused(filename: str, key: str, message: str) -> ProfileError:
    """The `bad-profile` error refusing `key` (`"cut.kerf"`) of `filename`, in `message`'s words."""
    return ProfileError(message, path=key, source=filename)


def read_toml(path, filename: str) -> dict:
    """Parse the TOML file at `path` (named `filename` in errors); a syntax error is `bad-profile` with the decoder's
    line and column (the line also in `source`, `project.toml:LINE`)."""
    with open(path, "rb") as fh:
        try:
            return tomllib.load(fh)
        except tomllib.TOMLDecodeError as err:
            line, column = getattr(err, "lineno", None), getattr(err, "colno", None)
            reason = getattr(err, "msg", None) or str(err)
            if line is None:  # older Pythons only put "(at line L, column C)" in the text
                found = re.search(r"\(at line (\d+), column (\d+)\)", str(err))
                line, column = (int(found[1]), int(found[2])) if found else (None, None)
                reason = re.sub(r"\s*\(at line \d+, column \d+\)", "", reason)
            where = f" at line {line}, column {column}" if line is not None else ""
            source = f"{filename}:{line}" if line is not None else filename
            raise ProfileError(f"invalid TOML{where}: {reason}", source=source) from None


def import_project_kits(raw, root, filename: str) -> None:
    """`[project] kits = ["noise_kit"]`: the project's own kits (spec §2.8), modules found from the project's
    folder, each registering its `Kit` on import (its requirements loaded with it); imported before the sections are
    read, so their settings sections, material properties and export formats read as the built-in kits' do
    (`aicad.profile.load_profile`, `aicad.tasks.read_tasks`). An installed kit is named by its name (`"wood"`), which
    settles which of two kits that own one name the project means."""
    if raw is None:
        return
    if not isinstance(raw, list) or not all(isinstance(m, str) and m for m in raw):
        raise refused(filename, "project.kits", f'expected a list of module names like kits = ["noise_kit"], got {raw!r}')
    import importlib
    import sys

    where = str(Path(root).resolve())
    added = where not in sys.path
    if added:
        sys.path.insert(0, where)
    try:
        for module in raw:
            try:
                importlib.import_module(module)
            except ModuleNotFoundError as err:
                if err.name == module and module in installed():
                    load(module)
                    continue
                raise refused(filename, "project.kits", f"{module}: {type(err).__name__}: {err} (kits lists the "
                              "project's own kit modules; an installed kit goes by its name: {', '.join(installed())})") from None
            except Exception as err:  # builtin-ok: whatever the kit's module raises is the project's to fix
                raise refused(filename, "project.kits", f"{module}: {type(err).__name__}: {err}") from None
    finally:
        if added:
            sys.path.remove(where)


SEVERAL_OVERRIDES = ("several overrides in one argument, {text!r}: give each as its own word, -o KEY=VALUE -o "
                     "KEY=VALUE (zsh does not split an unquoted $var into words: write ${{=var}}, or keep them in an "
                     "array)")


def split_override(text: str) -> tuple[str, str]:
    """`"wall=3mm"` -> `("wall", "3mm")`, both stripped; the value may hold `=`. The rule an override is held to,
    `-o` (`aicad.cli.parse_override`) and `[tasks] overrides` (`aicad.tasks`) alike: `ValueError` for no `=`, an empty
    key or value, or a value holding another override after a space (`" wall=3mm -o bolt=M4"`, or `"wall=3mm
    bolt=M4"`), its message naming the fix."""
    key, sep, value = text.partition("=")
    key, value = key.strip(), value.strip()
    if not sep or not key or not value:
        raise ValueError(f"expected KEY=VALUE (e.g. wall=3mm), got {text!r}")  # builtin-ok: its callers refuse it
    if any(word in ("-o", "--override") or word.startswith(("-o", "--override=")) or "=" in word
           for word in value.split()[1:]):
        raise ValueError(SEVERAL_OVERRIDES.format(text=text.strip()))  # builtin-ok: its callers refuse it
    return key, value


def parse_quantity(text: str) -> Quantity | None:
    """A string like `"1.2mm"`, `"1.2 mm"`, `"1e-1cm"` or `"30deg"` as a
    Quantity (units: mm, cm, m, um or µm, in, deg; mm2 and cm2, an area; and for simulation mode's load params N, kN, MPa, kPa, bar, psi,
    Nm), or None if it is not one (a bare
    number, an unknown unit, anything else)."""
    match = _VALUE.fullmatch(text.strip()) if isinstance(text, str) else None
    if match is None:
        return None
    number, unit = match.groups()
    return float(number) * _UNIT[unit]


def expected_quantity(raw: object, dim: str) -> str:
    """`"expected a length like 3mm, got '3'"`: the complaint about `raw`
    where a quantity of `dim` was expected. The example reuses `raw`'s
    number when it has one."""
    unit_symbol = _EXAMPLE_UNIT.get(dim, "deg")
    example = f"1.2{unit_symbol}"
    if isinstance(raw, str):
        loose = _NUMBER_AND_WORD.fullmatch(raw.strip())
        if loose is not None:
            example = f"{loose.group(1)}{unit_symbol}"
    word = "pressure" if dim == "stress" else dim
    article = "an" if word[0] in "aeiou" else "a"
    return f"expected {article} {word} like {example}, got {raw!r}"


def read_quantity(raw: object, dim: str, filename: str, key: str) -> Quantity:
    """Parse a TOML string like `"1.2mm"`, `"1.2 mm"` or `"1e-1mm"` into a
    Quantity of the given dim (`"length"`, `"area"`, `"angle"`, `"force"`). Raises `bad-profile`
    naming `filename` and `key` and echoing the whole raw value."""
    quantity = parse_quantity(raw)
    if quantity is not None and quantity.dim == dim:
        return quantity
    raise refused(filename, key, expected_quantity(raw, dim))


def read_lengths(raw: object, count: int, filename: str, key: str) -> tuple:
    """`count` lengths (`["220mm", "220mm", "250mm"]`), each refused at `key[i]`."""
    if not isinstance(raw, list) or len(raw) != count:
        got = len(raw) if isinstance(raw, list) else raw
        raise refused(filename, key, f"expected {count} lengths, got {got}")
    return tuple(read_quantity(item, "length", filename, f"{key}[{i}]") for i, item in enumerate(raw))


def read_direction(raw: object, filename: str, key: str) -> tuple:
    """Three numbers (not bools), not all zero."""
    if not isinstance(raw, list) or len(raw) != 3:
        got = len(raw) if isinstance(raw, list) else raw
        raise refused(filename, key, f"expected 3 numbers, got {got}")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in raw):
        raise refused(filename, key, f"expected 3 numbers, got {raw}")
    if not any(raw):
        raise refused(filename, key, f"expected a non-zero direction like [0, 0, 1], got {raw}")
    return tuple(raw)


def read_number(raw: object, filename: str, key: str) -> object:
    """A number (not a bool) as a float; anything else as given, for the field's check to refuse."""
    return float(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else raw


# --- declaring a section ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Setting:
    """One field's declaration (`setting()`; the module docstring says what each holds)."""

    shown: str
    help: str
    unit: str | None = None
    check: str | Callable | None = None
    read: str | Callable | None = None
    values: tuple = ()
    checked: bool = True


def setting(default, shown: str, help: str, *, unit: str | None = None, check: str | Callable | None = None,
            read: str | Callable | None = None, values: tuple = (), checked: bool = True):
    """A settings field: its `default` and its declaration (the module docstring says what each argument is)."""
    return field(default=default, metadata={"setting": Setting(shown, help, unit, check, read, tuple(values), checked)})


@contextmanager
def unnoted():
    """Inside the block, a field read is not noted (`aicad.profile.recording_reads`): the settings' own reads, made
    while they are made, compared or copied, are no part's."""
    token = _reads.set(None)
    try:
        yield
    finally:
        _reads.reset(token)


def _function(hook):
    if callable(hook):
        return hook
    from aicad.kit import function

    return function(hook)


def declared(cls) -> dict:
    """name -> `Setting`: `cls`'s fields' declarations, in their declared order."""
    got = _DECLARED.get(cls)
    if got is None:
        got = _DECLARED[cls] = {f.name: f.metadata["setting"] for f in fields(cls) if "setting" in f.metadata}
    return got


_DECLARED: dict = {}


def problem(spec: Setting, value) -> str | None:
    """Why `value` is not one for the field `spec` declares, else None."""
    if spec.check is not None:
        return _function(spec.check)(value)
    if spec.values and value not in spec.values:
        return f"expected one of {', '.join(str(v) for v in spec.values)}, got " + \
            (repr(value) if isinstance(value, str) else type(value).__name__)
    return None


@dataclass(frozen=True)
class Settings:
    """A `project.toml` section's settings (the module docstring says how a kit declares one). Made with values
    already read (`CncSettings(shop="self")`), each is checked, refused as `bad-profile` at `section.key`; from a TOML
    table, `read`."""

    section: ClassVar[str] = ""
    help: ClassVar[str] = ""
    unknown_key: ClassVar[str | None] = None

    def __post_init__(self):
        cls = type(self)
        for name, spec in declared(cls).items():
            why = problem(spec, object.__getattribute__(self, name))
            if why is not None:
                raise ProfileError(why, path=f"{cls.section}.{name}")
        with unnoted():  # its own reads, not a part's
            found = self.invalid()
        if found is not None:
            raise ProfileError(found[1], path=f"{cls.section}.{found[0]}")

    def invalid(self) -> tuple | None:
        """`(key, problem)` where the fields together are not settings (each alone is checked already), else None."""
        return None

    def __getattribute__(self, name):
        # A field read while a part records is noted as `section.name`, as a Profile field's read is
        # (`aicad.profile.recording_reads`): the part's cache key holds it.
        if name[0] != "_":
            reads = _reads.get()
            if reads is not None:
                cls = object.__getattribute__(self, "__class__")
                if name in declared(cls):
                    reads.add(f"{cls.section}.{name}")
        return object.__getattribute__(self, name)

    @classmethod
    def read(cls, table: dict, filename: str) -> "Settings":
        """The settings `table` (a `project.toml` section, as TOML read it) gives, the rest at their defaults; an
        unknown key or a bad value refused as `bad-profile`, naming `filename` and `section.key`. Each key is read
        here (its unit, or its own reader) and checked once, as the class is made (`__post_init__`)."""
        specs = declared(cls)
        values = {}
        for key, raw in table.items():
            where = f"{cls.section}.{key}"
            spec = specs.get(key)
            if spec is None:
                raise refused(filename, where, cls.unknown_key if cls.unknown_key is not None
                              else f"unknown key (keys: {', '.join(specs)})")
            if spec.read is not None:
                values[key] = _function(spec.read)(raw, filename, where)
            elif spec.unit is not None:
                values[key] = read_quantity(raw, spec.unit, filename, where)
            else:
                values[key] = raw
        try:
            return cls(**values)
        except ProfileError as err:  # a value, or its fields together: refused in the file
            raise refused(filename, err.path, err.message) from None


def help_lines(cls) -> list:
    """`cls`'s lines on `aicad help project`: its header, then a line per key with its value and help."""
    head, *rest = cls.help.split("\n") if cls.help else [""]
    lines = [f"[{cls.section}]" + (f"  {head}" if head else ""), *(f"  {line}" for line in rest)]
    for key, spec in declared(cls).items():
        first, *more = spec.help.split("\n")
        lines.append(f"  {key} = {spec.shown}" + (f"  {first}" if first else ""))
        lines += [f"    {line}" for line in more]
    return lines


def unchecked(cls) -> frozenset:
    """`cls`'s settings only the fab pack and the drawings read (`checked=False`), as `section.key`."""
    return frozenset(f"{cls.section}.{k}" for k, spec in declared(cls).items() if not spec.checked)


def keys(cls) -> tuple:
    """`cls`'s keys, in their declared order."""
    return tuple(declared(cls))


def defaulted(cls) -> bool:
    """Whether every field of `cls` has a default (a section the project may leave out)."""
    return all(f.default is not MISSING or f.default_factory is not MISSING for f in fields(cls))


# --- the registry ----------------------------------------------------------------------------------------------------

# section -> its Settings class, every registered kit's, in the kits' load order (merged by `aicad.kit.settings_section`);
# read it through `sections()`
SETTINGS: dict = Names("settings section")
_DEFAULTS: dict = {}  # class -> its defaults, made once


def sections() -> dict:
    """section -> its `Settings` class, every loaded kit's in load order; one read by a name it lacks loads the kit that
    has it."""
    ready()
    return SETTINGS


def settings_class(section: str):
    """The `Settings` class of `section` (a kit's), else None."""
    return sections().get(section)


def section_names() -> tuple:
    """The sections project.toml takes: [project], each kit's (`sections()`, in the registry's order), the core's
    others."""
    every_kit()
    return (CORE[0], *sections(), *CORE[1:])


def unknown_section() -> str:
    """The one wording a section project.toml does not take is refused in, wherever it is named (a file's table, a
    `Profile`'s `sections`, `Profile.settings(name)`)."""
    return f"unknown section (sections: {', '.join(section_names())})"


def defaults(section: str) -> Settings:
    """`section`'s settings at their defaults (made once); an unknown section is `bad-profile`."""
    cls = settings_class(section)
    if cls is None:
        raise ProfileError(unknown_section(), path=section)
    got = _DEFAULTS.get(cls)
    if got is None:
        got = _DEFAULTS[cls] = cls()
    return got


# --- checks several sections share (a casting's, a moulding's, sheet metal's and sheet goods' lengths and angles) ----


def bad_length(value, zero: bool = False) -> str | None:
    """Why `value` is not a length more than 0mm (0mm allowed with `zero`), else None."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            value.value < 0 or (value.value == 0 and not zero):
        return f"expected a length {'of 0mm or more' if zero else 'more than 0mm'}, like \"4mm\""
    return None


def bad_length_or_zero(value) -> str | None:
    """Why `value` is not a length of 0mm or more, else None."""
    return bad_length(value, zero=True)


def bad_draft(value) -> str | None:
    """Why `value` is not a draft: an angle from 0 to 30deg."""
    if not isinstance(value, Quantity) or value.dim != "angle" or not math.isfinite(value.value) or \
            not 0 <= value.value <= 30:
        return "expected an angle from 0deg to 30deg, like \"1deg\""
    return None


def bad_shrinkage(value) -> str | None:
    """Why `value` is not a shrinkage: a fraction from 0 to 0.05 (grey iron's is about 0.01)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0 <= value <= 0.05:
        return "expected a fraction from 0 to 0.05, like 0.01 (1%: grey iron's)"
    return None
