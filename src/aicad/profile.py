"""The printer profile: nozzle, layers, walls, build volume and fit allowances.

Pure Python: never imports OCP or `aicad.kernel`. Loaded from an optional
`project.toml` next to the user's part files; missing keys fall back to
defaults that suit a generic 0.4 mm FDM printer."""
import re
import tomllib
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


_LENGTH_FIELDS = {"nozzle", "layer_height", "min_wall"}
_ANGLE_FIELDS = {"max_overhang"}
_KNOWN_PRINTER_KEYS = {f.name for f in fields(Profile)} - {"fits"}


def _bad(filename: str, key: str, message: str) -> AicadError:
    """`str()` reads `"<file>: <key>: <message>"`; the file and key are the
    error's `path`, so `to_dict()` carries the location."""
    return AicadError(message, path=f"{filename}: {key}", code="bad-profile")


def _parse_quantity(raw: object, dim: str, filename: str, key: str) -> Quantity:
    """Parse a TOML string like `"1.2mm"`, `"1.2 mm"` or `"1e-1mm"` into a
    Quantity of the given dim (`"length"` or `"angle"`). Raises `bad-profile`
    naming `filename` and `key` and echoing the whole raw value."""
    unit_symbol = "mm" if dim == "length" else "deg"
    example = f"1.2{unit_symbol}"
    if isinstance(raw, str):
        match = _VALUE.fullmatch(raw.strip())
        if match is not None:
            number, unit = match.groups()
            quantity = float(number) * _UNIT[unit]
            if quantity.dim == dim:
                return quantity
        loose = _NUMBER_AND_WORD.fullmatch(raw.strip())
        if loose is not None:
            example = f"{loose.group(1)}{unit_symbol}"
    article = "an" if dim[0] in "aeiou" else "a"
    raise _bad(filename, key, f"expected {article} {dim} like {example}, got {raw!r}")


def _parse_lengths(raw: object, count: int, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or len(raw) != count:
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected {count} lengths, got {got}")
    return tuple(_parse_quantity(item, "length", filename, f"{key}[{i}]") for i, item in enumerate(raw))


def _parse_numbers(raw: object, count: int, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or len(raw) != count or not all(isinstance(v, (int, float)) for v in raw):
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected {count} numbers, got {got}")
    return tuple(raw)


def load_profile(path: Path | None) -> Profile:
    """Load a `Profile` from a `project.toml`-shaped file. `None` or a missing
    file returns the defaults. Raises `AicadError` (code `bad-profile`) on an
    unknown key, a bad unit, or a wrong dimension, naming the file and key."""
    if path is None or not Path(path).exists():
        return Profile()

    filename = Path(path).name
    with open(path, "rb") as fh:
        data = tomllib.load(fh)

    for section in data:
        if section not in ("printer", "fits"):
            raise _bad(filename, section, "unknown section")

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
            kwargs[key] = _parse_numbers(raw, 3, filename, f"printer.{key}")
        elif key == "build_volume":
            kwargs[key] = _parse_lengths(raw, 3, filename, f"printer.{key}")

    fits_raw = data.get("fits", {})
    if fits_raw:
        defaults = Profile().fits
        fits = dict(defaults)
        for key, raw in fits_raw.items():
            fits[key] = _parse_quantity(raw, "length", filename, f"fits.{key}")
        kwargs["fits"] = fits

    return Profile(**kwargs)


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
