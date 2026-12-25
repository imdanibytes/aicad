"""Unit-carrying quantities. Lengths are stored in millimetres, angles in
degrees, areas in mm², volumes in mm³ and masses in grams; a material density is in g/cm³ (the
profile's `density`, which `measure`'s `mass()` uses). Bare numbers are
never silently treated as lengths: `40` is an error where a length is
expected, `40*mm` is not. A stress is in MPa (N/mm²) and a force in newtons
(a spec card's design values, `timber`'s bending stress and
`wood_screws`' withdrawal load).

Lengths multiply into areas (`mm2`) and volumes (`mm3`), divide back, and take whole powers up to a volume;
`sqrt` and `hypot` give lengths (L1).

G2b (spec §3): a dimension is an exponent vector over length, mass and time (base units mm, g and s), with angle
kept apart: `g` and `kg`, `s`, `N` (kg·m/s²), `N*m` (a torque), `mm/s` and `mm/s**2`, `rpm`; and
current, in amps (`A`, a cable's: `Cable(current=2.8*A)`), a fifth exponent; W3: and voltage, in volts (`V`, a port's:
`Power.out(48*V, 7.3*A)`), so `48*V * (7.3*A)` is a power and `350*W / (48*V)` a current. Each named dimension
keeps its value in its own unit (a force in N, a torque in N·m, a density in g/cm³), so `str()`, `to_plain()` and
every message read as before; arithmetic goes through the base units (N = 1e6 g·mm/s²) and a result whose exponents
have a name takes it: `0.4*N*m / (6.37*mm)` is 62.8N, `1.2*kg * 2000*mm/s**2` is 2.4N. A product with no name is
kept as a compound (`g·mm⁴/s²`), except a pure length, whose powers stay 1 to 3 (L1's refusal), and an angle, which
divides by a time (`rpm`) and otherwise multiplies and divides by plain numbers only, as before.

Arithmetic errors are aicad errors or Python's own: dividing by zero (a
number or a zero Quantity) raises `UnitError` with code `bad-arithmetic`;
an operand that is not a number or Quantity makes the operator return
`NotImplemented`, so Python raises its own `TypeError` in the caller's frame."""
import math
import re
from dataclasses import dataclass
from numbers import Real

from aicad.errors import AicadError, caller_source


class UnitError(AicadError, TypeError):
    """A value with the wrong dimension (`unit-mismatch`), a size that must
    be positive but is not or a value that is not finite (`invalid-size`), or a division by zero
    (`bad-arithmetic`)."""

    code = "unit-mismatch"


# name -> (exponents (length, mass, time, angle), scale: one of this unit in base units mm, g, s, deg; symbol; the
# ASCII unit of `to_plain()`); a fifth exponent, current (A), appended below
_DIMS = {
    "length": ((1, 0, 0, 0), 1.0, "mm", "mm"),
    "area": ((2, 0, 0, 0), 1.0, "mm²", "mm2"),
    "volume": ((3, 0, 0, 0), 1.0, "mm³", "mm3"),
    "angle": ((0, 0, 0, 1), 1.0, "deg", "deg"),
    "mass": ((0, 1, 0, 0), 1.0, "g", "g"),
    "density": ((-3, 1, 0, 0), 1e-3, "g/cm³", "g/cm3"),       # g/cm³ = 1e-3 g/mm³
    "stress": ((-1, 1, -2, 0), 1e6, "MPa", "MPa"),           # N/mm²
    "force": ((1, 1, -2, 0), 1e6, "N", "N"),                 # 1 N = 1e6 g·mm/s²
    "time": ((0, 0, 1, 0), 1.0, "s", "s"),
    "speed": ((1, 0, -1, 0), 1.0, "mm/s", "mm/s"),
    "acceleration": ((1, 0, -2, 0), 1.0, "mm/s²", "mm/s2"),
    "torque": ((2, 1, -2, 0), 1e9, "N·m", "N*m"),            # 1 N·m = 1e9 g·mm²/s²
    "inertia": ((2, 1, 0, 0), 100.0, "g·cm²", "g*cm2"),      # a rotor's, as datasheets give it
    "stiffness": ((0, 1, -2, 0), 1e6, "N/mm", "N/mm"),
    "linear density": ((-1, 1, 0, 0), 1e-3, "g/m", "g/m"),  # a belt's mass per metre
    "frequency": ((0, 0, -1, 0), 1.0, "Hz", "Hz"),
    "angular speed": ((0, 0, -1, 1), 6.0, "rpm", "rpm"),     # 1 rpm = 360deg / 60s = 6 deg/s
    "power": ((2, 1, -3, 0), 1e9, "W", "W"),                 # R1: 1 W = 1 N·m/s = 1e9 g·mm²/s³ (a spindle's)
}
_DIMS = {name: ((*exps, 0), *rest) for name, (exps, *rest) in _DIMS.items()}
_DIMS["current"] = ((0, 0, 0, 0, 1), 1.0, "A", "A")  # a cable's current (`Cable(current=2.8*A)`)
_DIMS["voltage"] = ((2, 1, -3, 0, -1), 1e9, "V", "V")  # W3: a supply's or a load's volts; 1 V = 1 W/A = 1e9 g·mm²/(s³·A)
_NAMED = {exps: name for name, (exps, *_) in _DIMS.items()}
# each named dimension's symbol and ASCII unit (kept for `kernel.cards` and `replies`, which read them)
_SYMBOL = {name: d[2] for name, d in _DIMS.items()}
_UNIT = {name: d[3] for name, d in _DIMS.items()}
_COMPOUND = re.compile(r"L(-?\d+) M(-?\d+) T(-?\d+) A(-?\d+)(?: I(-?\d+))?")  # A the angle's, I a current's
_BASE = (("g", 1), ("mm", 0), ("s", 2), ("deg", 3), ("A", 4))  # a compound's units, in this order
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_HAS = ("aicad has lengths (mm), areas (mm2) and volumes (mm3); keep the power at 3 or less, or divide first "
        "(a plain number divided by a length is not a length)")


def _exps(dim: str) -> tuple[int, int, int, int, int]:
    """A dimension's exponents (length, mass, time, angle, current): a named one's, or a compound's from its name."""
    named = _DIMS.get(dim)
    if named is not None:
        return named[0]
    m_ = _COMPOUND.fullmatch(dim)
    if m_ is None:
        raise UnitError(f"unknown dimension '{dim}'")
    return tuple(int(x) if x is not None else 0 for x in m_.groups())


def _scale(dim: str) -> float:
    named = _DIMS.get(dim)
    return 1.0 if named is None else named[1]


def _symbol(dim: str, ascii_: bool = False) -> str:
    """A dimension's unit: a named one's (`N·m`), else its base units (`g·mm⁴/s²`; ASCII `g*mm4/s2`)."""
    named = _DIMS.get(dim)
    if named is not None:
        return named[3] if ascii_ else named[2]
    exps = _exps(dim)
    power = (lambda n: str(n)) if ascii_ else (lambda n: str(n).translate(_SUPERSCRIPT))
    dot = "*" if ascii_ else "·"
    top = [u + (power(exps[i]) if exps[i] != 1 else "") for u, i in _BASE if exps[i] > 0]
    bottom = [u + (power(-exps[i]) if exps[i] != -1 else "") for u, i in _BASE if exps[i] < 0]
    under = dot.join(bottom)
    return (dot.join(top) or "1") + (f"/({under})" if len(bottom) > 1 else f"/{under}" if bottom else "")


def _of_exps(base_value: float, exps: tuple, computed: str) -> "Quantity | float":
    """`base_value` (base units) as the quantity of dimension `exps`: a plain number when dimensionless; a pure length
    only as a length, an area or a volume (else `unit-mismatch` naming what was `computed`: `3mm² * 4mm² is a
    length⁴`); a named dimension in its own unit; any other a compound."""
    if exps == (0, 0, 0, 0, 0):
        return base_value
    if exps[1:] == (0, 0, 0, 0) and exps[0] not in (1, 2, 3):
        raise UnitError(f"{computed} is a length{str(exps[0]).translate(_SUPERSCRIPT)}; {_HAS}")
    name = _NAMED.get(exps)
    if name is not None:
        return Quantity(base_value / _DIMS[name][1], name)
    return Quantity(base_value, "L{} M{} T{} A{}".format(*exps[:4]) + (f" I{exps[4]}" if exps[4] else ""))


# the units a facet's value may be in (`in_unit`): one of each in base units (mm, g, s, deg, A), with its exponents
_WRITTEN = {**{d[3]: (d[1], d[0]) for d in _DIMS.values()}, **{d[2]: (d[1], d[0]) for d in _DIMS.values()},
            "kg": (1e3, _exps("mass")), "um": (1e-3, _exps("length")), "µm": (1e-3, _exps("length")),
            "cm": (10.0, _exps("length")), "mA": (1e-3, _exps("current")), "mV": (1e6, _exps("voltage")),
            "m": (1e3, _exps("length")), "m²": (1e6, _exps("area")),
            "m³": (1e9, _exps("volume")), "min": (60.0, _exps("time")), "h": (3600.0, _exps("time")),
            "Pa": (1.0, _exps("stress")), "kPa": (1e3, _exps("stress")), "bar": (1e5, _exps("stress")),
            "kW": (1e12, _exps("power")), "J": (1e9, _exps("torque")), "kJ": (1e12, _exps("torque")),
            "kN": (1e9, _exps("force")), "s²": (1.0, (0, 0, 2, 0, 0))}


def in_unit(value: "Quantity", unit: str) -> float:
    """`value` as a number of `unit`, as a facet writes it: `kg/s`, `kJ/kg`, `MPa`, `m³/h`. `unit-mismatch` where it is of
    another dimension, or `unit` is none aicad writes (a temperature is a plain number of °C)."""
    scale, exps = 1.0, (0, 0, 0, 0, 0)
    for k, part in enumerate([unit] if unit in _WRITTEN else unit.split("/")):
        sign = -1 if k else 1
        for word in [part] if part in _WRITTEN else part.strip("()").split("·"):
            if word not in _WRITTEN:
                raise UnitError(f"{value_text(value)} for a value in {unit}: give a plain number of {unit}")
            factor, of = _WRITTEN[word]
            scale *= factor ** sign
            exps = tuple(a + sign * b for a, b in zip(exps, of))
    if exps != _exps(value.dim):
        raise UnitError(f"{value_text(value)} is no value in {unit}")
    return value.value * _scale(value.dim) / scale


def to_unit(number: float, was: str, unit: str) -> float:
    """`number` of the unit `was` as a number of `unit` (`412 um` as 0.412 mm); `unit-mismatch` as `in_unit`'s."""
    if was not in _WRITTEN:
        raise UnitError(f"{number:g} {was}: expected a value in {unit}")
    scale, exps = _WRITTEN[was]
    value = _of_exps(number * scale, exps, f"{number:g} {was}")
    return in_unit(value, unit)


def unit_of(dim: str) -> str:
    """The unit a quantity of dimension `dim` is written in: `mm`, `N·m`."""
    return _symbol(dim)


def _angled(a: tuple, b: tuple, exps: tuple) -> bool:
    """Whether two dimensions may not combine into `exps` (angle kept apart): an angle never meets a length or a mass,
    and with a time it makes an angle (`rpm * s`), an angular speed (`deg / s`, `deg * Hz`) or a time (`deg / rpm`),
    never an angle squared or an angle·time. Otherwise it multiplies and divides by plain numbers only."""
    if a[3] == 0 and b[3] == 0:
        return False
    if any(x[i] != 0 for x in (a, b) for i in (0, 1, 4)):
        return True
    return exps[3] not in (0, 1) or (exps[3] == 1 and exps[2] > 0)


@dataclass(frozen=True)
class Quantity:
    """`str()` reads `3mm`, `1000mm³`, `12.5g`, `2.4N`, `0.4N·m`; `to_plain()` gives the
    structured form `{"value": 3.0, "unit": "mm"}` (units `mm`, `deg`,
    `mm2`, `mm3`, `g`, `g/cm3` for a density, `MPa` for a stress, `N` for a
    force, `N*m`, `s`, `mm/s`, `mm/s2`, `rpm`, `g*cm2`, `N/mm`, `g/m`, `Hz`, or a compound's base units)."""

    value: float
    dim: str  # a name in `_DIMS` ("length", "force", "torque", ...) or a compound "L4 M1 T-2 A0"

    def _same(self, other: object, op: str) -> "Quantity":
        if not isinstance(other, Quantity) or other.dim != self.dim:
            raise _mismatch(self, other, op)
        return other

    def __add__(self, other):
        return Quantity(self.value + self._same(other, "add").value, self.dim)

    def __sub__(self, other):
        return Quantity(self.value - self._same(other, "subtract").value, self.dim)

    def __radd__(self, other):
        # `3 + 2*mm` must raise UnitError, not Python's generic TypeError.
        # Summing quantities needs an explicit start: sum(widths, 0 * mm).
        return Quantity(self._same(other, "add").value + self.value, self.dim)

    def __rsub__(self, other):
        return Quantity(self._same(other, "subtract").value - self.value, self.dim)

    def __neg__(self):
        return Quantity(-self.value, self.dim)

    def __pos__(self):
        return self

    def __abs__(self):
        # `abs(a - b) <= 0.2 * mm` in a check()
        return Quantity(abs(self.value), self.dim)

    def __mul__(self, k):
        if isinstance(k, Quantity):
            a, b = _exps(self.dim), _exps(k.dim)
            exps = tuple(x + y for x, y in zip(a, b))
            if _angled(a, b, exps):
                raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
            return _of_exps(self.value * _scale(self.dim) * k.value * _scale(k.dim), exps, f"{self} * {k}")
        if not _number(k):
            return NotImplemented
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            if k.dim == self.dim:  # like over like: a plain number (as length / length always was)
                if k.value == 0:
                    raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
                return self.value / k.value
            a, b = _exps(self.dim), _exps(k.dim)
            exps = tuple(x - y for x, y in zip(a, b))
            if _angled(a, b, exps):
                self._same(k, "divide")  # today's message: "cannot divide 30deg and 3mm"
            if k.value == 0:
                raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
            return _of_exps(self.value * _scale(self.dim) / (k.value * _scale(k.dim)), exps, f"{self} / {k}")
        if not _number(k):
            return NotImplemented
        if k == 0:
            raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
        return Quantity(self.value / k, self.dim)

    def __rtruediv__(self, k):
        if not _number(k):
            return NotImplemented
        exps = _exps(self.dim)
        if exps[3] != 0:  # an angle divides by plain numbers only, as `_angled`
            raise UnitError(f"cannot divide {k:g} by {self} (an angle divides by plain numbers only)")
        if self.value == 0:
            raise UnitError(f"cannot divide {k:g} by {self}", code="bad-arithmetic")
        return _of_exps(k / (self.value * _scale(self.dim)), tuple(-e for e in exps), f"{k:g} / {self}")

    def __pow__(self, n):
        if not _number(n):
            return NotImplemented
        exps = _exps(self.dim)
        if exps[3] != 0:
            raise UnitError(f"cannot raise {self} to a power (an angle takes none; lengths, masses, times and their products do)")
        if n != n or n in (float("inf"), float("-inf")) or n != int(n):
            raise UnitError(f"cannot raise {self} to {n:g}: only whole powers; use sqrt() for a square root")
        computed, new = f"{self} ** {int(n)}", tuple(e * int(n) for e in exps)
        if new[1:] == (0, 0, 0, 0) and new[0] not in (0, 1, 2, 3):  # refuse before computing: 0 ** -1, 2 ** 5000
            _of_exps(0.0, new, computed)
        try:
            return _of_exps(float(self.value * _scale(self.dim)) ** int(n), new, computed)
        except ZeroDivisionError:
            raise UnitError(f"{computed}: cannot divide by zero", code="bad-arithmetic") from None
        except OverflowError:
            raise UnitError(f"{computed} is too large to represent", code="bad-arithmetic") from None

    def __lt__(self, other):
        return self.value < self._same(other, "compare").value

    def __le__(self, other):
        return self.value <= self._same(other, "compare").value

    def __gt__(self, other):
        return self.value > self._same(other, "compare").value

    def __ge__(self, other):
        return self.value >= self._same(other, "compare").value

    def __str__(self) -> str:
        unit = _symbol(self.dim)
        return f"{self.value:g}{unit[1:] if unit.startswith('1/') else unit}"  # `2/s`, not `21/s`

    def __format__(self, spec: str) -> str:
        """`f"{force:.0f}"` reads `6317N`: the spec formats the value in its base unit, then the unit (the caliper
        probe's f-string on `thread.clamp_force` raised); `f"{force}"` is `str()`."""
        if not spec:
            return str(self)
        unit = _symbol(self.dim)
        return f"{format(self.value, spec)}{unit[1:] if unit.startswith('1/') else unit}"

    def to_plain(self) -> dict:
        return {"value": float(self.value), "unit": _symbol(self.dim, ascii_=True)}

    def to(self, unit: "Quantity") -> float:
        """This quantity as a number of `unit`s (G2b): `(55 * N * mm).to(N * m)` is 0.055; `unit` of the same
        dimension, else `unit-mismatch`."""
        if isinstance(unit, str):  # the probes' `.to('mm')`: the unit, not its name
            named = globals().get(unit)
            value = (f": ({self}).to({unit}) is {number_text(self.to(named))}"
                     if isinstance(named, Quantity) and _exps(named.dim) == _exps(self.dim) and named.value else "")
            raise UnitError(f"to() takes a unit: pass {unit}, not the string \"{unit}\"{value}", source=caller_source())
        if not isinstance(unit, Quantity) or _exps(unit.dim) != _exps(self.dim):
            raise UnitError(f"cannot express {self} in {value_text(unit)}")
        if unit.value == 0:
            raise UnitError(f"cannot express {self} in {unit}", code="bad-arithmetic")
        return self.value * _scale(self.dim) / (unit.value * _scale(unit.dim))


def _mismatch(q: Quantity, other: object, op: str) -> UnitError:
    """`cannot add 0mm and the plain number 2.9e-16 in "x * mm + p.x": give it a unit (2.9e-16 * mm), ...`: the
    operands, the user's line as written (probe FINDINGS quick fix 4: the CoreXY's message named no expression), and
    what to give; its source that line."""
    source = caller_source()
    line = ""
    if source is not None:
        import linecache

        file, _, number = source.rpartition(":")
        text = linecache.getline(file, int(number)).strip() if number.isdigit() else ""
        if text:
            line = f" in \"{text if len(text) <= 80 else text[:77] + '...'}\""
    unit = _symbol(q.dim, ascii_=True)
    if _number(other):
        shown = f"{other:g}"
        return UnitError(f"cannot {op} {q} and the plain number {shown}{line}: give it a unit ({shown} * {unit}), or "
                         f"take the {_dim_name(q.dim)}'s number in {unit} (.to({unit}))", source=source)
    if isinstance(other, Quantity):
        a, b = _dim_name(q.dim), _dim_name(other.dim)
        return UnitError(f"cannot {op} {q} and {other}{line}: {_an(a)} {a} and {_an(b)} {b} do not {op}",
                         source=source)
    return UnitError(f"cannot {op} {q} and {_an(type(other).__name__)} {type(other).__name__}{line}: give "
                     f"{_an(_dim_name(q.dim))} {_dim_name(q.dim)}, like 2 * {unit}", source=source)


def _an(word: str) -> str:
    return "an" if word[:1] in "aeiou" else "a"


def _dim_name(dim: str) -> str:
    """A dimension as a message names it: `length`, `angle`, or a compound by its units (`quantity in g·mm⁴/s²`)."""
    return dim if dim in _DIMS else f"quantity in {_symbol(dim)}"


def number_text(value: float) -> str:
    """`value` (a float in its unit) to every digit a decimal written in source can carry (15 significant), float
    noise and trailing zeros trimmed and -0 read 0: `123.4567`, `0.3` for 0.1 + 0.2. What a message prints for
    the agent to paste back (L1)."""
    return f"{float(value) + 0.0:.15g}"


def force_text(q: "Quantity") -> str:
    """A force as a check's record prints it (G2b): three significant figures, `44.5N`; from 1000N in kN, `16.9kN`."""
    v = float(f"{float(q.value):.3g}") + 0.0  # rounded first: 999.7N reads 1kN, never 1e+03N
    return f"{v / 1000:.3g}kN" if abs(v) >= 1000 else f"{v:g}N"


def record_text(q: "Quantity") -> str:
    """A quantity as an engineering check's record prints it (G2b, `aicad.checks.Input`): three significant figures
    (`0.0121mm`, `9.34N`), never dropping a whole digit (`1164mm`); a force by `force_text`. The JSON keeps every
    digit."""
    if q.dim == "force":
        return force_text(q)
    v = float(q.value)
    v = 0.0 if abs(v) < 1e-9 else v  # float noise reads 0
    shown = Quantity(round(v) if abs(v) >= 1000 else float(f"{v:.3g}") + 0.0, q.dim)
    return str(shown)


def value_text(value: object) -> str:
    """`value` as a message shows it: a Quantity as `1mm` (its `str()`),
    and a tuple or list of values item by item (`(1mm, 2mm)`), never a
    Quantity's repr (`Quantity(value=1.0, dim='length')`); a model's
    face or feature by its path (`named_by_path`); anything else by repr."""
    if isinstance(value, Quantity):
        return str(value)
    if isinstance(value, (tuple, list)):
        items = ", ".join(value_text(v) for v in value)
        if isinstance(value, list):
            return f"[{items}]"
        return f"({items},)" if len(value) == 1 else f"({items})"
    return str(value) if hasattr(type(value), "named_by_path") else repr(value)

OPS = ("<", "<=", ">", ">=", "==")


@dataclass(frozen=True)
class Bound:
    """An expected value that is a limit: `Bound(">=", 4*mm)` reads
    `>= 4mm` and is `{"op": ">=", "value": {"value": 4.0, "unit": "mm"}}`
    in structured output. `value` is a Quantity, a number, or a tuple of
    Quantities (a size, read `220mm x 220mm x 250mm`)."""

    op: str
    value: object

    def __post_init__(self):
        if self.op not in OPS:
            raise AicadError(f"a bound's op must be one of {', '.join(OPS)}, got {self.op!r}", code="bad-diagnostic")

    def __str__(self) -> str:
        value = " x ".join(map(str, self.value)) if isinstance(self.value, tuple) else str(self.value)
        return f"{self.op} {value}"

    def to_plain(self) -> dict:
        return {"op": self.op, "value": self.value}  # `_plain` renders the value


def _number(k: object) -> bool:
    """A plain real number (not a bool, not a Quantity)."""
    return isinstance(k, Real) and not isinstance(k, bool)


mm = Quantity(1.0, "length")
cm = 10 * mm
m = 1000 * mm  # G2b: for N*m
inch = 25.4 * mm
um = mm / 1000  # R2: a micrometre, for stiffness in N/µm (`Spindle(..., stiffness=2*N/um)`) and tip deflections
deg = Quantity(1.0, "angle")
mm3 = Quantity(1.0, "volume")  # M6a: an overlap volume, no_interference(allow=8*mm3)
mm2 = Quantity(1.0, "area")  # L1: an area, (3*mm) * (4*mm) == 12*mm2
g = Quantity(1.0, "mass")  # G2b
kg = 1000 * g
s = Quantity(1.0, "time")
minute = 60 * s
hour = 60 * minute
N = Quantity(1.0, "force")
kN = 1000 * N  # the shed: building loads
kPa = Quantity(0.001, "stress")  # a building's area load (snow 0.6*kPa), 1kN/m²
MPa = Quantity(1.0, "stress")
bar = Quantity(0.1, "stress")  # simulation mode: a pressure param's (`inlet: Pressure = 3*bar`)
psi = Quantity(0.00689475729, "stress")
rpm = Quantity(1.0, "angular speed")
Hz = Quantity(1.0, "frequency")
W = Quantity(1.0, "power")  # R1
A = Quantity(1.0, "current")  # a cable's current, Cable(current=2.8*A)
V = Quantity(1.0, "voltage")  # W3: volts, Power.out(48*V, 7.3*A); 48*V * 7.3*A is a power


class Temperature:
    """A temperature's scale: `110 * degF` is the plain °C number every temperature in aicad is. It has a zero of its
    own, so it is no `Quantity`: a factor and an offset."""

    def __init__(self, name: str, factor: float, zero: float):
        self.name, self.factor, self.zero = name, factor, zero

    def __rmul__(self, value) -> float:
        if not is_number(value):
            raise UnitError(f"a temperature is a number of {self.name}, got {value_text(value)}")
        return (float(value) - self.zero) * self.factor

    def __repr__(self) -> str:
        return self.name


degC = Temperature("degC", 1.0, 0.0)
degF = Temperature("degF", 5 / 9, 32.0)


class Length:
    """Annotation marker for a length parameter: `wall: Length = 2*mm`, more than 0 (`SignedLength`: any)."""

    dim = "length"


class SignedLength(Length):
    """Annotation marker for a length parameter that may be 0 or negative, a position or an offset: `x_pos:
    SignedLength = 40*mm`. A `Length` takes only more than 0, unless its own default is 0 or less, which says as
    much."""


class Angle:
    """Annotation marker for an angle parameter: `draft: Angle = 3*deg`."""

    dim = "angle"


# simulation mode: the loads a sweep varies (`aicad sim --sweep inlet=3bar..8bar`) are params too, each its marker
class Force:
    """Annotation marker for a force parameter: `load: Force = 600*N` (an override `-o load=0.8kN`)."""

    dim = "force"


class Pressure:
    """Annotation marker for a pressure (or a stress) parameter: `inlet: Pressure = 3*bar` (an override
    `-o inlet=45psi`, `0.3MPa`, `300kPa`)."""

    dim = "stress"


class Torque:
    """Annotation marker for a torque parameter: `drive: Torque = 0.4*N*m` (an override `-o drive=0.4Nm`)."""

    dim = "torque"


QUANTITY_PARAMS = (Length, SignedLength, Angle, Force, Pressure, Torque)  # the annotation markers of a quantity param
PARAM_NAMES = {"length": "Length", "angle": "Angle", "force": "Force", "stress": "Pressure", "torque": "Torque"}


_EXAMPLE = {"length": "40*mm", "area": "9*mm2", "volume": "8*mm3", "angle": "30*deg", "mass": "1.2*kg",
            "time": "0.5*s", "force": "10*N", "torque": "0.4*N*m", "speed": "200*mm/s",
            "acceleration": "2000*mm/s**2", "angular speed": "300*rpm", "inertia": "54*g*cm**2",
            "stiffness": "80*N/mm", "linear density": "11*g/m", "frequency": "110*Hz", "density": "1.27*g/cm**3",
            "stress": "50*N/mm**2", "power": "500*W", "current": "2.8*A", "voltage": "48*V"}


def require(value: object, dim: str, what: str, source: str | None = None) -> Quantity:
    """Return `value` if it is a finite Quantity of `dim`, else raise UnitError: the one entrance every quantity a
    model gives comes through, so no NaN or infinity reaches the geometry or a check's comparison.
    `source` is the user's `file.py:LINE` the value came from, if known."""
    if not isinstance(value, Quantity) or value.dim != dim:
        example = _EXAMPLE.get(dim, "30*deg")
        shown = str(value) if isinstance(value, Quantity) else repr(value)
        article = "an" if dim[0] in "aeiou" else "a"
        raise UnitError(f"{what}: expected {article} {dim} like {example}, got {shown}", source=source)
    if not math.isfinite(value.value):
        raise UnitError(f"{what}: must be a finite {_dim_name(dim)}, got {value}", code="invalid-size", source=source)
    return value


def to_mm(value: object, what: str, source: str | None = None) -> float:
    return require(value, "length", what, source).value


def positive(value: object, what: str, source: str | None = None) -> float:
    """A length in mm that must be > 0 (a size: width, radius, thickness)."""
    mm_value = to_mm(value, what, source)
    if not mm_value > 0:
        raise UnitError(
            f"{what}: must be > 0, got {value}", code="invalid-size", source=source, measured=value,
            expected=Bound(">", 0),
        )
    return mm_value


def sqrt(x: object) -> "Quantity | float":
    """The square root of an area (`sqrt(9*mm2) == 3*mm`) or of a plain number (L1 spec §1)."""
    if isinstance(x, Quantity):
        if x.dim != "area":
            raise UnitError(f"sqrt takes an area like 9*mm2 or a plain number, got {x}", source=caller_source())
        if x.value < 0:
            raise UnitError(f"cannot take the square root of {x}", code="bad-arithmetic", source=caller_source())
        return Quantity(math.sqrt(x.value), "length")
    if not _number(x):
        raise UnitError(f"sqrt takes an area like 9*mm2 or a plain number, got {value_text(x)}",
                        source=caller_source())
    if x < 0:
        raise UnitError(f"cannot take the square root of {x:g}", code="bad-arithmetic", source=caller_source())
    return math.sqrt(x)


def hypot(*xs: object) -> "Quantity | float":
    """The length of the diagonal of lengths (`hypot(30*mm, 40*mm) == 50*mm`), or of plain numbers (L1 spec §1)."""
    if not xs:
        raise UnitError("hypot needs at least one value, as hypot(30*mm, 40*mm)", source=caller_source())
    if all(isinstance(x, Quantity) and x.dim == "length" for x in xs):
        return Quantity(math.hypot(*(x.value for x in xs)), "length")
    if all(_number(x) for x in xs):
        return math.hypot(*xs)
    raise UnitError(f"hypot takes lengths (all of them) or plain numbers, got {value_text(tuple(xs))}",
                    source=caller_source())


def as_mm(x) -> float:
    """A length as mm: a `Quantity`'s value or a plain number (no check of its kind)."""
    return float(getattr(x, "value", x))


def is_number(v) -> bool:
    """A finite int or float, not a bool."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def is_quantity(v, dim: str) -> bool:
    """A finite `Quantity` of `dim`: `require`'s test, for a reader that words its own refusal."""
    return isinstance(v, Quantity) and v.dim == dim and math.isfinite(v.value)


def newtons_record(newtons: float) -> str:
    """A force (N) as a record shows it (`record_text`)."""
    return record_text(Quantity(newtons, "force"))


def newtons_text(newtons: float) -> str:
    """A force (N) in a message: three figures, kN from 1000N (`force_text`)."""
    return force_text(Quantity(newtons, "force"))


def mm_record(v: float) -> str:
    """A length (mm) as a record shows it (`record_text`)."""
    return record_text(Quantity(v, "length"))
