"""Tires (the tire example): a tire's size code read as the sizes and ratings it names, and cord-reinforced rubber
plies (a belt, a carcass ply, a bead bundle) as parts whose density follows from their cords.

- `tire_size("205/55 R16 91H")` reads an ISO metric size (section width mm / aspect ratio %, construction, rim
  diameter in inches, load index, speed symbol) as a `TireSize`: its section height, the theoretical overall diameter
  `2·w·a/100 + 25.4·rim` (the tire code's own formula: a maker's table gives the real one), the nominal rim
  diameter in mm, and the load and speed the index and symbol stand for (`LOAD_INDEX`, `SPEED_SYMBOL`).
- `CordPly(name, cord, cord_area, ends, gauge, matrix, rows=1)`: a layer of `ends` cords a decimetre across (each
  `cord_area` mm² of material `cord`) in rubber `matrix`, `gauge` thick, `rows` layers of cords deep (a bead bundle's
  wires): `fraction` is the cords' share of its volume, `density` the mix's and `cord_mass_fraction` the cords' share
  of its mass. A part with `ply = CordPly(...)` and `PlyPart` among its bases carries that density for the material
  the ply names (`own_density`), so `mass()` weighs it as built, and `cord_mass(part, mass)` splits its mass.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.units import Quantity, mm
from aicad.errors import AicadError
from aicad.core.part_fields import optional

TIRE_CODE = Source("Wikipedia, Tire code", "ISO metric sizing: the load index table (60 to 110: 250 to 1060kg), the "
                   "speed symbols (L 120 to Y 300km/h, H 210km/h) and the overall diameter 2·T·A/100 + 25.4·W mm",
                   "public", url="https://en.wikipedia.org/wiki/Tire_code",
                   note="ETRTO's and TRA's own tables are not open; the page notes theirs differ slightly")

# load index -> the most load (kg) at its pressure (TIRE_CODE's table, 60 to 110)
LOAD_INDEX = {60: 250, 61: 257, 62: 265, 63: 272, 64: 280, 65: 290, 66: 300, 67: 307, 68: 315, 69: 325, 70: 335,
              71: 345, 72: 355, 73: 365, 74: 375, 75: 387, 76: 400, 77: 412, 78: 425, 79: 437, 80: 450, 81: 462,
              82: 475, 83: 487, 84: 500, 85: 515, 86: 530, 87: 545, 88: 560, 89: 580, 90: 600, 91: 615, 92: 630,
              93: 650, 94: 670, 95: 690, 96: 710, 97: 730, 98: 750, 99: 775, 100: 800, 101: 825, 102: 850, 103: 875,
              104: 900, 105: 925, 106: 950, 107: 975, 108: 1000, 109: 1030, 110: 1060}
# speed symbol -> the most speed (km/h) (TIRE_CODE's table)
SPEED_SYMBOL = {"L": 120, "M": 130, "N": 140, "P": 150, "Q": 160, "R": 170, "S": 180, "T": 190, "U": 200, "H": 210,
                "V": 240, "W": 270, "Y": 300}

_CODE = re.compile(r"^\s*(?:P\s*)?(\d{3})\s*/\s*(\d{2})\s*([RBD])\s*(\d{2}(?:\.\d)?)\s*(?:(\d{2,3})\s*([A-Z]))?\s*$")


class TireError(AicadError):
    """A tire size code aicad cannot read, or a cord ply that is not one."""

    code = "bad-feature-args"


@dataclass(frozen=True)
class TireSize:
    """A tire's size code, read (`tire_size`): `width` (mm, the section width), `aspect` (%), `construction` ("R"
    radial, "B" bias belted, "D" diagonal), `rim_in` (inches), `load_index` and `speed` (or None)."""

    code: str
    width: Quantity
    aspect: int
    construction: str
    rim_in: float
    load_index: int | None = None
    speed: str | None = None

    @property
    def section_height(self) -> Quantity:
        """The sidewall's height, width x aspect."""
        return self.width * (self.aspect / 100)

    @property
    def rim_d(self) -> Quantity:
        """The rim's nominal diameter, 25.4mm an inch (a bead seat's specified diameter is a little less: ETRTO's,
        not read here)."""
        return self.rim_in * 25.4 * mm

    @property
    def overall_d(self) -> Quantity:
        """The theoretical overall diameter (`TIRE_CODE`): the rim's and two section heights. A maker's table gives
        the tire's own, a few mm off it."""
        return self.rim_d + 2 * self.section_height

    @property
    def max_load(self) -> Quantity | None:
        """The load index's load (kg), None without an index."""
        if self.load_index is None:
            return None
        return Quantity(float(LOAD_INDEX[self.load_index]) * 1000, "mass")

    @property
    def max_speed_kmh(self) -> int | None:
        return None if self.speed is None else SPEED_SYMBOL[self.speed]


def tire_size(code: str) -> TireSize:
    """`code` (`"205/55 R16 91H"`, `"P215/65R15"`) read as a `TireSize`; a code it cannot read, or a load index or speed
    symbol off its tables, is `bad-feature-args` naming why."""
    if not isinstance(code, str):
        raise TireError(f"tire_size reads a size code like \"205/55 R16 91H\", got a {type(code).__name__}")
    m = _CODE.match(code.upper())
    if m is None:
        raise TireError(f"tire_size cannot read {code!r}: an ISO metric size is width/aspect, construction, rim and "
                        f"optionally load index and speed symbol, like \"205/55 R16 91H\"")
    width, aspect, construction, rim, index, speed = m.groups()
    load = int(index) if index else None
    if load is not None and load not in LOAD_INDEX:
        raise TireError(f"tire_size {code!r}: load index {load} is off aicad's table ({min(LOAD_INDEX)} to "
                        f"{max(LOAD_INDEX)}, {TIRE_CODE.title})")
    if speed is not None and speed not in SPEED_SYMBOL:
        raise TireError(f"tire_size {code!r}: speed symbol {speed} is not one of {', '.join(SPEED_SYMBOL)}")
    return TireSize(code.strip(), float(width) * mm, int(aspect), construction, float(rim), load, speed)


@dataclass(frozen=True)
class CordPly:
    """A cord-reinforced rubber layer (the module's docstring). `cord` and `matrix` are material names (built in, or
    the project's); `cord_area` mm² of cord material per cord; `ends` cords per decimetre across the layer; `gauge`
    the layer's thickness, mm; `rows` how many layers of cords it holds through its thickness."""

    name: str
    cord: str
    cord_area: float
    ends: float
    gauge: float
    matrix: str
    rows: int = 1

    def __post_init__(self):
        for what in ("cord_area", "ends", "gauge"):
            v = getattr(self, what)
            if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0):
                raise TireError(f"CordPly {self.name!r}: {what} must be a number more than 0, got {v!r}")
        if isinstance(self.rows, bool) or not isinstance(self.rows, int) or self.rows < 1:
            raise TireError(f"CordPly {self.name!r}: rows must be a whole number 1 or more, got {self.rows!r}")
        if self.fraction >= 1:
            raise TireError(f"CordPly {self.name!r}: its cords fill {self.fraction:.0%} of it: more cord than fits "
                            f"in {self.gauge:g}mm")

    @property
    def fraction(self) -> float:
        """The cords' share of the layer's volume: area x ends per mm x rows / gauge."""
        return self.cord_area * (self.ends / 100) * self.rows / self.gauge

    def _densities(self) -> tuple[float, float]:
        from aicad.materials import density, names

        for name in (self.cord, self.matrix):
            if density(name) is None:
                raise TireError(f"CordPly {self.name!r}: material {name!r} is not built in (materials: "
                                f"{', '.join(sorted(names()))})")
        return density(self.cord), density(self.matrix)

    @property
    def density(self) -> Quantity:
        """The mix's density, g/cm³."""
        c, m = self._densities()
        return Quantity(self.fraction * c + (1 - self.fraction) * m, "density")

    @property
    def cord_mass_fraction(self) -> float:
        """The cords' share of the layer's mass."""
        c, _ = self._densities()
        return self.fraction * c / self.density.value


class PlyPart:
    """A base for a `Part` holding a cord ply: set `ply = CordPly(...)` on the class (with `PlyPart` before `Part` in
    its bases); its material is the ply's name and weighs the ply's density."""

    ply: CordPly

    @property
    def material(self) -> str:
        return self.ply.name

    def own_density(self, name: str):
        return self.ply.density if name == self.ply.name else None


def cord_mass(part, mass: Quantity) -> Quantity:
    """The cords' share of `mass` (a `PlyPart`'s own, from `aicad.mass`); 0 for any other part."""
    ply = getattr(part, "ply", None)  # a PlyPart's own field (the example's, not a core optional field)
    if not isinstance(ply, CordPly):
        return mass * 0
    return mass * ply.cord_mass_fraction
