"""Unit-carrying quantities. Lengths are stored in millimetres, angles in
degrees, areas in mm², volumes in mm³ and masses in grams (the last three
are measured, never parameters); a material density is in g/cm³ (the
profile's `density`, which `measure`'s `mass()` uses). Bare numbers are
never silently treated as lengths: `40` is an error where a length is
expected, `40*mm` is not. A stress is in MPa (N/mm²) and a force in newtons
(M2e Task 9: a spec card's design values, `timber`'s bending stress and
`wood_screws`' withdrawal load), never parameters either.

Lengths multiply into areas (`mm2`) and volumes (`mm3`), divide back, and take whole powers up to a volume;
`sqrt` and `hypot` give lengths (L1).

Arithmetic errors are aicad errors or Python's own: dividing by zero (a
number or a zero Quantity) raises `UnitError` with code `bad-arithmetic`;
an operand that is not a number or Quantity makes the operator return
`NotImplemented`, so Python raises its own `TypeError` in the caller's frame."""
from dataclasses import dataclass
from numbers import Real

from aicad.errors import AicadError, caller_source


class UnitError(AicadError, TypeError):
    """A value with the wrong dimension (`unit-mismatch`), a size that must
    be positive but is not (`invalid-size`), or a division by zero
    (`bad-arithmetic`)."""

    code = "unit-mismatch"


_SYMBOL = {"length": "mm", "angle": "deg", "area": "mm²", "volume": "mm³", "mass": "g", "density": "g/cm³",
           "stress": "MPa", "force": "N"}
# the unit in structured output (`to_plain()`): ASCII, so a client can match it
_UNIT = {"length": "mm", "angle": "deg", "area": "mm2", "volume": "mm3", "mass": "g", "density": "g/cm3",
         "stress": "MPa", "force": "N"}

# L1 (spec §1): a dimension is a power of length: a length 1, an area 2, a volume 3. `*` adds powers, `/` subtracts
# them, `** n` multiplies them; power 0 is a plain number (as length / length always was). Other dimensions (an
# angle, a mass, a density, a stress, a force) multiply and divide by plain numbers only.
_POWER = {"length": 1, "area": 2, "volume": 3}
_OF_POWER = {power: dim for dim, power in _POWER.items()}
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_HAS = ("aicad has lengths (mm), areas (mm2) and volumes (mm3); keep the power at 3 or less, or divide first "
        "(a plain number divided by a length is not a length)")


def _of_power(value: float, power: int, computed: str) -> "Quantity | float":
    """`value` as the quantity of length power `power`: a plain number at 0, else `unit-mismatch` naming what was
    `computed` (`3mm² * 4mm² is a length⁴`) when aicad has no unit for it."""
    if power == 0:
        return value
    dim = _OF_POWER.get(power)
    if dim is None:
        raise UnitError(f"{computed} is a length{str(power).translate(_SUPERSCRIPT)}; {_HAS}")
    return Quantity(value, dim)


@dataclass(frozen=True)
class Quantity:
    """`str()` reads `3mm`, `1000mm³`, `12.5g`; `to_plain()` gives the
    structured form `{"value": 3.0, "unit": "mm"}` (units `mm`, `deg`,
    `mm2`, `mm3`, `g`, `g/cm3` for a density, `MPa` for a stress and `N` for a
    force)."""

    value: float
    dim: str  # "length" | "angle" | "area" | "volume" | "mass" | "density" | "stress" | "force"

    def _same(self, other: object, op: str) -> "Quantity":
        if not isinstance(other, Quantity) or other.dim != self.dim:
            raise UnitError(f"cannot {op} {self} and {value_text(other)}")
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

    def __abs__(self):
        # `abs(a - b) <= 0.2 * mm` in a check()
        return Quantity(abs(self.value), self.dim)

    def __mul__(self, k):
        if isinstance(k, Quantity):
            a, b = _POWER.get(self.dim), _POWER.get(k.dim)
            if a is None or b is None:
                raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
            return _of_power(self.value * k.value, a + b, f"{self} * {k}")
        if not _number(k):
            return NotImplemented
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            a, b = _POWER.get(self.dim), _POWER.get(k.dim)
            if a is not None and b is not None and a != b:  # L1: area / length is a length
                if k.value == 0:
                    raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
                return _of_power(self.value / k.value, a - b, f"{self} / {k}")
            divisor = self._same(k, "divide").value
        elif _number(k):
            divisor = k
        else:
            return NotImplemented
        if divisor == 0:
            raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
        return self.value / divisor if isinstance(k, Quantity) else Quantity(self.value / divisor, self.dim)

    def __pow__(self, n):
        if not _number(n):
            return NotImplemented
        power = _POWER.get(self.dim)
        if power is None:
            raise UnitError(f"cannot raise {self} to a power (only lengths, areas and volumes)")
        if n != n or n in (float("inf"), float("-inf")) or n != int(n):
            raise UnitError(f"cannot raise {self} to {n:g}: only whole powers; use sqrt() for a square root")
        computed, new = f"{self} ** {int(n)}", power * int(n)
        if new != 0 and new not in _OF_POWER:  # refuse before computing: 0 ** -1 and 2 ** 5000 are not the answer
            _of_power(0.0, new, computed)
        try:
            return _of_power(float(self.value) ** int(n), new, computed)
        except (OverflowError, ZeroDivisionError):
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
        return f"{self.value:g}{_SYMBOL[self.dim]}"

    def to_plain(self) -> dict:
        return {"value": float(self.value), "unit": _UNIT[self.dim]}



def number_text(value: float) -> str:
    """`value` (a float in its unit) to every digit a decimal written in source can carry (15 significant), float
    noise and trailing zeros trimmed and -0 read 0: `123.4567`, `0.3` for 0.1 + 0.2. What a message prints for
    the agent to paste back (L1)."""
    return f"{float(value) + 0.0:.15g}"


def value_text(value: object) -> str:
    """`value` as a message shows it: a Quantity as `1mm` (its `str()`),
    and a tuple or list of values item by item (`(1mm, 2mm)`), never a
    Quantity's repr (`Quantity(value=1.0, dim='length')`); anything else
    by repr."""
    if isinstance(value, Quantity):
        return str(value)
    if isinstance(value, (tuple, list)):
        items = ", ".join(value_text(v) for v in value)
        if isinstance(value, list):
            return f"[{items}]"
        return f"({items},)" if len(value) == 1 else f"({items})"
    return repr(value)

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
inch = 25.4 * mm
deg = Quantity(1.0, "angle")
mm3 = Quantity(1.0, "volume")  # M6a: an overlap volume, no_interference(allow=8*mm3)
mm2 = Quantity(1.0, "area")  # L1: an area, (3*mm) * (4*mm) == 12*mm2


class Length:
    """Annotation marker for a length parameter: `wall: Length = 2*mm`."""

    dim = "length"


class Angle:
    """Annotation marker for an angle parameter: `draft: Angle = 3*deg`."""

    dim = "angle"


def require(value: object, dim: str, what: str, source: str | None = None) -> Quantity:
    """Return `value` if it is a Quantity of `dim`, else raise UnitError.
    `source` is the user's `file.py:LINE` the value came from, if known."""
    if not isinstance(value, Quantity) or value.dim != dim:
        example = {"length": "40*mm", "area": "9*mm2", "volume": "8*mm3"}.get(dim, "30*deg")
        shown = str(value) if isinstance(value, Quantity) else repr(value)
        article = "an" if dim[0] in "aeiou" else "a"
        raise UnitError(f"{what}: expected {article} {dim} like {example}, got {shown}", source=source)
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
    import math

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
    import math

    if not xs:
        raise UnitError("hypot needs at least one value, as hypot(30*mm, 40*mm)", source=caller_source())
    if all(isinstance(x, Quantity) and x.dim == "length" for x in xs):
        return Quantity(math.hypot(*(x.value for x in xs)), "length")
    if all(_number(x) for x in xs):
        return math.hypot(*xs)
    raise UnitError(f"hypot takes lengths (all of them) or plain numbers, got {value_text(tuple(xs))}",
                    source=caller_source())
