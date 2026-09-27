"""The printer profile: nozzle, layers, walls, build volume, fit allowances
and the material's density.

`project.toml` sections: `[printer]` (the printer's own keys), `[fits]`
(the catalog's fit allowances) and `[material]`, whose one key is
`density = "1.24g/cm3"` (g/cm³; `g/cm³` also reads; default PLA's 1.24).
`measure`'s `mass()` multiplies a volume by it.

Pure Python: never imports OCP or `aicad.kernel`. Loaded from an optional
`project.toml` next to the user's part files; missing keys fall back to
defaults that suit a generic 0.4 mm FDM printer. `find_root(start)` finds
the project root (the directory holding `project.toml`); it lives here,
not in `aicad.project`, so the pure client can find it too."""
import math
import os
import re
import tomllib
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, fields
from pathlib import Path

from aicad.core.units import Quantity, cm, deg, inch, mm
from aicad.errors import AicadError

_UNIT = {"mm": mm, "cm": cm, "in": inch, "deg": deg}
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_VALUE = re.compile(rf"({_NUMBER})\s*(mm|cm|in|deg)")
# A number followed only by a (possibly unknown) unit word: its number is
# reused in the "like ..." example. Anything else gets the default example.
_NUMBER_AND_WORD = re.compile(rf"({_NUMBER})\s*[A-Za-z]*")


@dataclass(frozen=True)
class Profile:
    """A printer's physical parameters. Defaults suit a generic 0.4 mm FDM printer."""

    nozzle: Quantity = 0.4 * mm
    layer_height: Quantity = 0.2 * mm
    min_wall: Quantity = 0.8 * mm
    max_overhang: Quantity = 45 * deg
    print_direction: tuple = (0, 0, 1)
    build_volume: tuple = (220 * mm, 220 * mm, 250 * mm)
    fits: dict = field(default_factory=lambda: {"clearance": 0.3 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    density: Quantity = Quantity(1.24, "density")  # g/cm³, `[material] density`; PLA

    def __getattribute__(self, name):
        # Note which field was read, for the build cache (`recording_reads`).
        # Reads that bypass attribute access (`vars(profile)`,
        # `profile.__dict__`, `object.__getattribute__`) are not seen: left
        # as is on purpose, and unsupported in part code.
        if name in _FIELDS:
            reads = _reads.get()
            if reads is not None:
                reads.add(name)
        return object.__getattribute__(self, name)


_FIELDS = frozenset(f.name for f in fields(Profile))

# The profile fields read while a part records (`Part.record()`): its cache
# key holds only these (spec §5.3).
_reads: ContextVar["set[str] | None"] = ContextVar("profile_reads", default=None)


@contextmanager
def recording_reads():
    """Inside the `with` block, collect the name of every `Profile` field
    read (of any profile: `active_profile()`'s, or one passed to a catalog
    helper) into the yielded set. Blocks nest: an inner block collects its
    own reads, which the outer one does not see. `Part.record()` wraps each
    part's `build()` in one, so a part's cache key holds only the fields
    its own recording read."""
    reads: set[str] = set()
    token = _reads.set(reads)
    try:
        yield reads
    finally:
        _reads.reset(token)


_active: ContextVar["Profile | None"] = ContextVar("active_profile", default=None)


def active_profile() -> Profile:
    """The profile of the running `aicad.build()` (set for its whole run:
    recording, evaluation, lints and checks), or `Profile()` outside one.
    Catalog helpers such as `clearance()` and `fit()` default to it."""
    profile = _active.get()
    return profile if profile is not None else Profile()


@contextmanager
def using(profile: Profile):
    """Make `profile` the active profile inside the `with` block."""
    token = _active.set(profile)
    try:
        yield profile
    finally:
        _active.reset(token)


_LENGTH_FIELDS = {"nozzle", "layer_height", "min_wall"}
_ANGLE_FIELDS = {"max_overhang"}
_KNOWN_PRINTER_KEYS = {f.name for f in fields(Profile)} - {"fits", "density"}
_MATERIAL_KEYS = ("density",)
_DENSITY = re.compile(rf"({_NUMBER})\s*g/cm(?:3|³)")


class ProfileError(AicadError):
    """A bad `project.toml`: the file is the error's `source` (`project.toml`,
    or `project.toml:LINE` for a TOML syntax error) and the key its `path`
    (`printer.min_wall`), as in `to_dict()`. `str()` reads
    `"<file>: <key>: <message>"`."""

    code = "bad-profile"

    def __str__(self) -> str:
        return ": ".join(part for part in (self.source, self.path, self.message) if part)


def _bad(filename: str, key: str, message: str) -> ProfileError:
    return ProfileError(message, path=key, source=filename)


def parse_quantity(text: str) -> Quantity | None:
    """A string like `"1.2mm"`, `"1.2 mm"`, `"1e-1cm"` or `"30deg"` as a
    Quantity (units: mm, cm, in, deg), or None if it is not one (a bare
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
    unit_symbol = "mm" if dim == "length" else "deg"
    example = f"1.2{unit_symbol}"
    if isinstance(raw, str):
        loose = _NUMBER_AND_WORD.fullmatch(raw.strip())
        if loose is not None:
            example = f"{loose.group(1)}{unit_symbol}"
    article = "an" if dim[0] in "aeiou" else "a"
    return f"expected {article} {dim} like {example}, got {raw!r}"


def _parse_quantity(raw: object, dim: str, filename: str, key: str) -> Quantity:
    """Parse a TOML string like `"1.2mm"`, `"1.2 mm"` or `"1e-1mm"` into a
    Quantity of the given dim (`"length"` or `"angle"`). Raises `bad-profile`
    naming `filename` and `key` and echoing the whole raw value."""
    quantity = parse_quantity(raw)
    if quantity is not None and quantity.dim == dim:
        return quantity
    raise _bad(filename, key, expected_quantity(raw, dim))


def _parse_lengths(raw: object, count: int, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or len(raw) != count:
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected {count} lengths, got {got}")
    return tuple(_parse_quantity(item, "length", filename, f"{key}[{i}]") for i, item in enumerate(raw))


def _parse_direction(raw: object, filename: str, key: str) -> tuple:
    """Three numbers (not bools), not all zero."""
    if not isinstance(raw, list) or len(raw) != 3:
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected 3 numbers, got {got}")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in raw):
        raise _bad(filename, key, f"expected 3 numbers, got {raw}")
    if not any(raw):
        raise _bad(filename, key, f"expected a non-zero direction like [0, 0, 1], got {raw}")
    return tuple(raw)


def _read_toml(path: Path, filename: str) -> dict:
    """Parse the file; a syntax error is `bad-profile` with the decoder's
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


def load_profile(path: Path | None) -> Profile:
    """Load a `Profile` from a `project.toml`-shaped file. `None` or a missing
    file returns the defaults. Raises `ProfileError` (an `AicadError`, code
    `bad-profile`) on malformed TOML, an unknown section or key (in
    `[printer]`, `[fits]` or `[material]`), a bad unit, a wrong dimension, or a zero
    `print_direction`: the file is its `source`, the key its `path`."""
    if path is None or not Path(path).exists():
        return Profile()

    filename = Path(path).name
    data = _read_toml(Path(path), filename)

    for section in data:
        if section not in ("printer", "fits", "material"):
            raise _bad(filename, section, "unknown section")
        if not isinstance(data[section], dict):
            raise _bad(filename, section, f"expected a table like [{section}], got {data[section]!r}")

    kwargs = {}
    printer = data.get("printer", {})
    for key, raw in printer.items():
        if key not in _KNOWN_PRINTER_KEYS:
            raise _bad(filename, f"printer.{key}", "unknown key")
        if key in _LENGTH_FIELDS:
            kwargs[key] = _parse_quantity(raw, "length", filename, f"printer.{key}")
        elif key in _ANGLE_FIELDS:
            kwargs[key] = _parse_quantity(raw, "angle", filename, f"printer.{key}")
        elif key == "print_direction":
            kwargs[key] = _parse_direction(raw, filename, f"printer.{key}")
        elif key == "build_volume":
            kwargs[key] = _parse_lengths(raw, 3, filename, f"printer.{key}")

    fits_raw = data.get("fits", {})
    if fits_raw:
        defaults = Profile().fits
        fits = dict(defaults)
        for key, raw in fits_raw.items():
            if key not in defaults:
                raise _bad(filename, f"fits.{key}", f"unknown key (keys: {', '.join(sorted(defaults))})")
            fits[key] = _parse_quantity(raw, "length", filename, f"fits.{key}")
        kwargs["fits"] = fits

    for key, raw in data.get("material", {}).items():
        if key not in _MATERIAL_KEYS:
            raise _bad(filename, f"material.{key}", f"unknown key (keys: {', '.join(_MATERIAL_KEYS)})")
        kwargs["density"] = _parse_density(raw, filename, f"material.{key}")

    return Profile(**kwargs)


def _parse_density(raw: object, filename: str, key: str) -> Quantity:
    """`"1.24g/cm3"` (or `g/cm³`) as a density Quantity in g/cm³; > 0."""
    match = _DENSITY.fullmatch(raw.strip()) if isinstance(raw, str) else None
    if match is None:
        raise _bad(filename, key, f"expected a density like 1.24g/cm3, got {raw!r}")
    value = float(match.group(1))
    if not (value > 0 and math.isfinite(value)):
        raise _bad(filename, key, f"must be > 0, got {raw!r}")
    return Quantity(value, "density")


PROJECT_FILE = "project.toml"


def find_root(start: str | os.PathLike) -> Path:
    """The nearest ancestor of `start` (a file or directory; itself
    included) holding a `project.toml`, or `start`'s directory if none does."""
    start = Path(start).resolve()
    first = start if start.is_dir() else start.parent
    for directory in (first, *first.parents):
        if (directory / PROJECT_FILE).is_file():
            return directory
    return first


def find_profile(start: Path) -> Profile:
    """Walk up from `start` looking for `project.toml`, stopping at the
    filesystem root. Returns the defaults if none is found."""
    directory = Path(start).resolve()
    while True:
        candidate = directory / "project.toml"
        if candidate.exists():
            return load_profile(candidate)
        if directory.parent == directory:
            return Profile()
        directory = directory.parent
