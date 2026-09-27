"""Unit-carrying quantities. Lengths are stored in millimetres, angles in
degrees. Bare numbers are never silently treated as lengths: `40` is an
error where a length is expected, `40*mm` is not.

Arithmetic errors are aicad errors or Python's own: dividing by zero (a
number or a zero Quantity) raises `UnitError` with code `bad-arithmetic`;
an operand that is not a number or Quantity makes the operator return
`NotImplemented`, so Python raises its own `TypeError` in the caller's frame."""
from dataclasses import dataclass
from numbers import Real

from aicad.errors import AicadError


class UnitError(AicadError, TypeError):
    """A value with the wrong dimension (`unit-mismatch`), a size that must
    be positive but is not (`invalid-size`), or a division by zero
    (`bad-arithmetic`)."""

    code = "unit-mismatch"


_SYMBOL = {"length": "mm", "angle": "deg"}


@dataclass(frozen=True)
class Quantity:
    value: float
    dim: str  # "length" | "angle"

    def _same(self, other: object, op: str) -> "Quantity":
        if not isinstance(other, Quantity) or other.dim != self.dim:
            raise UnitError(f"cannot {op} {self} and {other!r}")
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

    def __mul__(self, k):
        if isinstance(k, Quantity):
            raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
        if not _number(k):
            return NotImplemented
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            divisor = self._same(k, "divide").value
        elif _number(k):
            divisor = k
        else:
            return NotImplemented
        if divisor == 0:
            raise UnitError(f"cannot divide {self} by {k}", code="bad-arithmetic")
        return self.value / divisor if isinstance(k, Quantity) else Quantity(self.value / divisor, self.dim)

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


def _number(k: object) -> bool:
    """A plain real number (not a bool, not a Quantity)."""
    return isinstance(k, Real) and not isinstance(k, bool)


mm = Quantity(1.0, "length")
cm = 10 * mm
inch = 25.4 * mm
deg = Quantity(1.0, "angle")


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
        example = "40*mm" if dim == "length" else "30*deg"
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
            f"{what}: must be > 0, got {value}", code="invalid-size", source=source, measured=value, expected="> 0"
        )
    return mm_value
