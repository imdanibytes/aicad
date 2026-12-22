"""General tolerances, ISO fits and their text (M9 spec §11), from the catalog's tables (`aicad.core.iso286_tables`).

- `general(cls, size)`: ISO 2768-1's ± for a linear dimension (`"ISO 2768-m"` or `"m"`), None where the standard
  has no value; `general_angle(cls, leg)` the angular ± in degrees by the shorter leg.
- `limits(fit, d)`: an ISO 286 class's `(upper, lower)` deviations in mm (`"H7"`, `"g6"`, `"JS7"`, `"js6"`, `"zc01"`:
  every class of ISO 286-1, made by its rules from Tables 1 and 2 to 3150mm, `deviations_um`), or a `Tolerance`'s;
  a class the standard gives no value for (`"t6"` at 20mm, `"N9"` at 600) raises `ToleranceError`
  (`fit-not-in-table`, naming why), which a drawing records as a gap and draws as the plain fit name
  (`fit_text(..., strict=False)`); a text that is no class at all (`"H7x"`) is `bad-fit`, which no drawing prints.
- The text: `fit_text(8, "H7")` reads `⌀8 H7 (+0.015/0)`; `tol_text(40, 0.05)` `40 ±0.05`, `tol_text(40, (0.1, 0))`
  `40 +0.1/0` (ISO 129-1 §8's limits; a writer stacks them). Numbers in mm, trailing zeros trimmed, ASCII `-` (the
  PDF's WinAnsi has no minus sign); `⌀` is the diameter symbol, which writers draw as a path (`drawing.symbols`).
- **The drawn size and its limits** (`bounds`): a toleranced dimension's nominal is the `nominal` it is given (a
  diameter's `Dim.diameter(nominal=8*mm)`, the intended size), else its measured value as printed, to 0.001mm,
  with `tol=` and with a fit alike (M9: a bore modelled at 6.35 drawn H7 reads `⌀6.35 H7`, never a
  rounded `⌀6.4`); its limits are the nominal plus each deviation. A measured value outside them (by over `SLACK`:
  8.05 with `nominal=8*mm` and H7) is spec §11's `drawing-tolerance` warning (`drawing.lint.out_of_tolerance`),
  never moved to fit.

Lengths are plain mm or length Quantities. Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from bisect import bisect_left
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext

from aicad.core import iso286_tables as tab
from aicad.core.units import Quantity, value_text
from aicad.errors import AicadError

SLACK = 1e-6  # mm: measure's own noise, inside the limits
_EPS = 1e-9  # a size exactly on a range's bound (30.0000000001 from geometry) belongs to the lower range
_FIT = re.compile(r"(cd|ef|fg|js|za|zb|zc|CD|EF|FG|JS|ZA|ZB|ZC|[a-hjkmnpr-vx-z]|[A-HJKMNPR-VX-Z])"
                  r"(01|0|1[0-8]|[1-9])")
_CLASS = re.compile(r"(?:ISO\s*2768-?1?\s*-?\s*)?([fmcv])[HKL]?", re.IGNORECASE)


class ToleranceError(AicadError):
    """An ISO 286 class or size the tables lack (`fit-not-in-table`), a fit that is no ISO 286 class (`bad-fit`), or
    an ISO 2768 class that is none of f/m/c/v (`unknown-tolerance-class`)."""

    code = "fit-not-in-table"


def _mm(x) -> float:
    """`x` in mm: a length Quantity's value, or a plain number taken as mm."""
    if isinstance(x, Quantity):
        if x.dim != "length":
            raise ToleranceError(f"expected a length, got {x}", code="unit-mismatch")
        return float(x.value)
    return float(x)


def num(x: float, places: int = 4) -> str:
    """`x` to `places` decimals, halves rounded away from zero (`8.5` to 0 places is `9`), trailing zeros of the
    decimals trimmed: `0.015`, `40`, `710`, `0.0105`; never `-0`."""
    if not math.isfinite(float(x)):
        return f"{float(x)}"
    with localcontext() as ctx:
        ctx.prec = 400  # any float's digits: a huge number never overflows the quantize
        q = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    text = f"{q:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def signed(x: float, places: int = 4) -> str:
    """A deviation with its sign: `+0.015`, `-0.005`, and `0` bare."""
    text = num(x, places)
    return text if text == "0" or text.startswith("-") else "+" + text


def tolerance_class(cls: str) -> str:
    """ISO 2768-1's class letter of `cls` (`"ISO 2768-m"`, `"ISO 2768-mK"`, `"m"`)."""
    match = _CLASS.fullmatch(cls.strip()) if isinstance(cls, str) else None
    if match is None:
        raise ToleranceError(f"not an ISO 2768-1 class: {value_text(cls)} (f, m, c or v, as \"ISO 2768-m\")",
                             code="unknown-tolerance-class")
    return match.group(1).lower()


def general(cls: str, size_mm) -> float | None:
    """ISO 2768-1 Table 1's ± mm for a linear size in class `cls`; None below 0.5mm, above 4000mm, or where the
    class has no value (f over 2000, v up to 3)."""
    values, size = tab.LINEAR[tolerance_class(cls)], abs(_mm(size_mm))
    if size < tab.LINEAR_RANGES[0][0] - _EPS:
        return None
    for (lo, hi), tol in zip(tab.LINEAR_RANGES, values):
        if size <= hi + _EPS:
            return tol
    return None


def general_angle(cls: str, leg_mm) -> float:
    """ISO 2768-1 Table 3's ± degrees for an angle in class `cls` whose shorter leg is `leg_mm` long."""
    values, leg = tab.ANGULAR[tolerance_class(cls)], abs(_mm(leg_mm))
    for (lo, hi), tol in zip(tab.ANGULAR_RANGES[:-1], values):
        if leg <= hi + _EPS:
            return tol
    return values[-1]  # over 400


GRADES = ("01", "0") + tuple(str(n) for n in range(1, 19))  # ISO 286-1's standard tolerance grades, finest first
SHAFT_LETTERS = ("a", "b", "c", "cd", "d", "e", "ef", "f", "fg", "g", "h", "j", "js", "k", "m", "n", "p", "r", "s",
                 "t", "u", "v", "x", "y", "z", "za", "zb", "zc")
_ABOVE = SHAFT_LETTERS[:SHAFT_LETTERS.index("h") + 1]  # a to h: the fundamental deviation is the upper one (es)
_SPECIAL = ("p", "r", "s", "t", "u", "v", "x", "y", "z", "za", "zb", "zc")  # Δ added up to IT7 (K, M, N: IT8)
_HIGHEST = 3150.0


def grade_rank(grade: str) -> int:
    """A grade name's place in ISO 286-1's series: IT01 is -1, IT0 0, IT7 7."""
    return GRADES.index(grade) - 1


def parse_fit(fit: str) -> tuple[str, str]:
    """`(letter, grade)` of an ISO 286 class: `"H7"` is `("H", "7")`, `"js6"` `("js", "6")`, `"zc01"`
    `("zc", "01")`. The letter is a shaft's (lower case) or a hole's (upper), the grade IT01 to IT18."""
    match = _FIT.fullmatch(fit.strip()) if isinstance(fit, str) else None
    if match is None:
        raise ToleranceError(f"not an ISO 286 tolerance class: {value_text(fit)} (a letter and a grade, as H7, g6, "
                             f"js5 or zc01; letters a to zc, grades 01, 0, 1 to 18)", code="bad-fit")
    return match.group(1), match.group(2)


def _gap(fit, d, why: str) -> ToleranceError:
    return ToleranceError(f"fit not in the table: {fit} at ⌀{num(d, 3)}: {why}", measured=d, expected=fit)


def _main(d: float) -> int:
    """The index of the main size step holding `d` (in (0, 3150], checked by the caller)."""
    return min(bisect_left([hi + _EPS for _, hi in tab.STEPS], d), len(tab.STEPS) - 1)


def _row(rows, d: float):
    """The value of the `(over, up to, value)` row holding `d`, None where no row does (a size step the standard
    leaves blank). A size on a step's bound belongs to the lower step; the first step includes its lower end."""
    for over, up_to, value in rows:
        if d <= up_to + _EPS:
            return value if d > over + _EPS or over == 0 else None
    return None


def _extent(rows) -> str:
    over, up_to = rows[0][0], rows[-1][1]
    return f"up to {num(up_to)}mm" if over == 0 else f"over {num(over)} up to {num(up_to)}mm"


def _fundamental(fit: str, letter: str, d: float) -> float:
    """Table 2's fundamental deviation of shaft letter `letter` at `d`, µm (k's at IT4 to IT7)."""
    rows = tab.SHAFT[letter]
    value = _row(rows, d)
    if value is None:
        raise _gap(fit, d, f"ISO 286-1 gives {letter} {_extent(rows)} only")
    return value


def deviations_um(fit: str, d_mm) -> tuple[float, float]:
    """`(upper, lower)` deviations in µm of class `fit` at nominal size `d_mm`, made by ISO 286-1's rules from its
    tables: the standard tolerance IT (Table 1), the shaft's fundamental deviation (Table 2: es for a to h, ei for k
    to zc, the other limit by IT; js ±IT/2; j tabulated), a hole's by the general rule (the shaft's reflected:
    EI = -es, ES = -ei) and the special rule (K, M, N to IT8 and P to ZC to IT7: ES = -ei + Δ, Δ = IT(n) - IT(n-1)
    over 3 up to 500mm), with Table 3's exceptions (J tabulated, M6 at 250 to 315mm, N above IT8). A class the
    standard gives no value for raises `fit-not-in-table`, naming why."""
    d = _mm(d_mm)
    letter, grade = parse_fit(fit)
    n, lower = grade_rank(grade), letter.lower()
    if not 0 < d <= _HIGHEST + _EPS:
        raise _gap(fit, d, "ISO 286 covers sizes over 0 up to 3150mm")
    i, its = _main(d), tab.IT[grade]
    if i >= len(its):
        raise _gap(fit, d, f"IT{grade} goes up to 500mm only")
    if n >= 14 and d <= 1 + _EPS:
        raise _gap(fit, d, "IT14 to IT18 are not used up to 1mm")
    if lower in ("a", "b") and d <= 1 + _EPS:
        raise _gap(fit, d, f"{letter} is not used up to 1mm")
    it = its[i]
    if lower == "js":
        return it / 2, -it / 2
    if letter in ("j", "J"):
        table, side = (tab.J_EI, "ei") if letter == "j" else (tab.J_ES, "ES")
        if n not in table:
            raise _gap(fit, d, f"{letter} is tabulated at IT{min(table)} to IT{max(table)} only (else {letter}s)")
        value = _row(table[n], d)
        if value is None:
            raise _gap(fit, d, f"{letter}{grade} is tabulated {_extent(table[n])} only")
        return (value + it, value) if side == "ei" else (value, value - it)
    if letter.islower():
        if lower == "k" and not 4 <= n <= 7:
            _fundamental(fit, "k", d)  # the size is in Table 2
            return it, 0  # k's second column: 0 at IT3 and finer and above IT7
        dev = _fundamental(fit, lower, d)
        return (dev, dev - it) if lower in _ABOVE else (dev + it, dev)
    dev = _fundamental(fit, lower, d)
    if lower in _ABOVE:  # the general rule: EI = -es
        return -dev + it, -dev
    if letter in ("K", "M", "N") and n > 8:
        if d > 500 + _EPS:
            raise _gap(fit, d, f"ISO 286-1 gives {letter} above IT8 up to 500mm only")
        if letter == "K" and d > 3 + _EPS:
            raise _gap(fit, d, "ISO 286-1 gives K above IT8 up to 3mm only")
        es = 0 if letter == "K" else -4 if letter == "N" and d <= 3 + _EPS else 0 if letter == "N" else -dev
    elif letter in ("K", "M", "N") or lower in _SPECIAL and n <= 7:  # the special rule: ES = -ei + Δ
        if letter == "M" and n == 6 and tab.STEPS[i] == (250, 315):
            es = tab.M6_250_315_ES
        elif 3 + _EPS < d <= 500 + _EPS:
            if n < 3:
                raise _gap(fit, d, f"ISO 286-1 gives no Δ finer than IT3 for {letter} (its special rule)")
            es = -dev + it - tab.IT[GRADES[n]][i]  # Δ = IT(n) - IT(n-1)
        else:  # Δ is 0 up to 3mm and above 500mm
            es = -dev
    else:  # the general rule: ES = -ei
        es = -dev
    return es, es - it


@dataclass(frozen=True, init=False)
class Tolerance:
    """A size's two limit deviations as a value, mm, upper first: `Tolerance(0.1*mm, 0*mm)` (a thickness's, a
    length's), `Tolerance.shaft(0*mm, -0.007*mm)` or `Tolerance.hole(0.008*mm, 0*mm)` on a fit's side (`side`:
    "shaft", "hole" or None). Wherever an ISO 286 class is read (`Part.fit`, `limits`, `fit_text`, the drawing,
    `fits_ok`, `mech.PlainBearing`), a Tolerance is read the same way. `str` reads `+0.008/0`."""

    upper: float
    lower: float
    side: str | None

    def __init__(self, upper, lower, side: str | None = None):
        if side not in (None, "shaft", "hole"):
            raise ToleranceError(f"a Tolerance's side is \"shaft\", \"hole\" or None, got {value_text(side)}",
                                 code="bad-tolerance")
        for v, what in ((upper, "upper"), (lower, "lower")):
            if not isinstance(v, (Quantity, int, float)) or isinstance(v, bool):
                raise ToleranceError(f"a Tolerance's {what} deviation is a length (0.01*mm), got {value_text(v)}",
                                     code="bad-tolerance")
        up, lo = _mm(upper), _mm(lower)
        if not (math.isfinite(up) and math.isfinite(lo)):
            raise ToleranceError(f"a Tolerance's deviations are finite lengths, got ({upper}, {lower})",
                                 code="bad-tolerance")
        if up < lo:
            raise ToleranceError(f"Tolerance ({signed(up)}, {signed(lo)})mm: the upper deviation comes first and is "
                                 f"not below the lower", code="bad-tolerance")
        object.__setattr__(self, "upper", round(up, 9))
        object.__setattr__(self, "lower", round(lo, 9))
        object.__setattr__(self, "side", side)

    @classmethod
    def shaft(cls, upper, lower) -> "Tolerance":
        """A shaft's (an outside diameter's) limit deviations."""
        return cls(upper, lower, "shaft")

    @classmethod
    def hole(cls, upper, lower) -> "Tolerance":
        """A hole's (a bore's) limit deviations."""
        return cls(upper, lower, "hole")

    @property
    def width(self) -> float:
        """The band's width, mm."""
        return round(self.upper - self.lower, 9)

    def __str__(self) -> str:
        return limits_text(self.upper, self.lower)


def is_fit(fit) -> bool:
    """Whether `fit` is a fit's tolerance: an ISO 286 class text or a `Tolerance`."""
    return isinstance(fit, (str, Tolerance))


def is_shaft(fit) -> bool:
    """Whether `fit` is a shaft's: a lower-case class (`"g6"`) or a `Tolerance.shaft`."""
    if isinstance(fit, Tolerance):
        return fit.side == "shaft"
    return fit.strip()[:1].islower()


def fit_name(fit) -> str:
    """`fit` as a drawing and a message name it: the class (`"H7"`), or a Tolerance's deviations (`"+0.008/0"`)."""
    return str(fit) if isinstance(fit, Tolerance) else fit.strip()


def limits(fit, d_mm) -> tuple[float, float]:
    """`(upper, lower)` deviations in mm of ISO 286 class `fit` at nominal size `d_mm`: `limits("H7", 8)` is
    `(0.015, 0.0)`; a `Tolerance`'s own at any size. Raises `ToleranceError` (`fit-not-in-table`) outside the
    tables."""
    if isinstance(fit, Tolerance):
        return fit.upper, fit.lower
    upper, lower = deviations_um(fit, d_mm)
    return round(upper / 1000, 6), round(lower / 1000, 6)


def grade_limits(fit, d_mm, grades: int) -> list[tuple[float, float]]:
    """The `(upper, lower)` mm of each of `grades` equal grades of `fit`'s band at `d_mm`, grade 1 (the smallest
    sizes) first: what a size made by selection (a graded fit) is sorted into."""
    upper, lower = limits(fit, d_mm)
    w = (upper - lower) / grades
    return [(round(lower + (k + 1) * w, 6), round(lower + k * w, 6)) for k in range(grades)]


def grades_text(fit, d_mm, grades: int) -> str:
    """`1 -0.0047/-0.007, 2 -0.0023/-0.0047, 3 0/-0.0023`: each grade's limits."""
    return ", ".join(f"{k + 1} {limits_text(u, lo)}" for k, (u, lo) in enumerate(grade_limits(fit, d_mm, grades)))


def limits_text(upper: float, lower: float) -> str:
    """Two limit deviations as one text: `+0.015/0`, `-0.005/-0.014`."""
    return f"{signed(upper)}/{signed(lower)}"


def fit_text(d_mm, fit, strict: bool = True, grades: int | None = None) -> str:
    """`⌀8 H7 (+0.015/0)`; a `Tolerance` `⌀50 0/-0.007`; `grades` adds ` 3 GRADES` (a graded fit). A class or size
    outside the tables raises (`strict`), or reads `⌀8 H7` (not strict)."""
    d = _mm(d_mm)
    tail = f" {grades} GRADES" if grades else ""
    if isinstance(fit, Tolerance):
        return f"⌀{num(d, 3)} {fit}{tail}"
    try:
        upper, lower = limits(fit, d)
    except ToleranceError as err:
        if strict or err.code != "fit-not-in-table":
            raise
        return f"⌀{num(d, 3)} {fit}{tail}"
    return f"⌀{num(d, 3)} {fit} ({limits_text(upper, lower)}){tail}"


def tol_text(value_mm, tol) -> str:
    """A toleranced size: `tol` a ± (`40 ±0.05`) or `(upper, lower)` deviations (`40 +0.1/0`; equal and opposite
    ones read ±)."""
    value = num(_mm(value_mm), 3)
    if isinstance(tol, Tolerance):
        tol = (tol.upper, tol.lower)
    if isinstance(tol, (tuple, list)):
        upper, lower = (_mm(t) for t in tol)
        if upper < lower:
            raise ToleranceError(f"tolerance ({num(upper)}, {num(lower)}): the upper deviation is below the lower",
                                 code="bad-tolerance")
        if num(upper) == num(-lower) and num(upper) != "0":
            return f"{value} ±{num(upper)}"
        return f"{value} {limits_text(upper, lower)}"
    return f"{value} ±{num(abs(_mm(tol)))}"


def drawn_nominal(value_mm, nominal=None) -> float:
    """The size a toleranced dimension is drawn on: `nominal` where given (mm or a length), else the measured
    `value_mm` to 0.001mm, as printed (the module docstring)."""
    return float(num(_mm(nominal if nominal is not None else value_mm), 3))


def bounds(value_mm, tol=None, fit: str | None = None, nominal=None) -> tuple[float, float, float] | None:
    """`(nominal, low, high)` mm of a dimension measuring `value_mm` drawn with `tol` or `fit` on `nominal`
    (`drawn_nominal`; the module docstring); None when it has neither, or its fit is outside the tables (a gap,
    drawn as the plain name). Both together are refused: each gives the limits."""
    if fit is None and tol is None:
        return None
    if fit is not None and tol is not None:
        raise ToleranceError(f"a dimension takes fit= or tol=, not both: got fit {fit} and tol {tol}",
                             code="bad-tolerance")
    nominal = drawn_nominal(value_mm, nominal)
    if fit is not None:
        try:
            upper, lower = limits(fit, nominal)
        except ToleranceError:
            return None
    elif isinstance(tol, Tolerance):
        upper, lower = tol.upper, tol.lower
    else:
        upper, lower = (tuple(_mm(t) for t in tol) if isinstance(tol, (tuple, list))
                        else (abs(_mm(tol)), -abs(_mm(tol))))
    return nominal, round(nominal + lower, 9), round(nominal + upper, 9)


def outside(value_mm, low: float, high: float) -> bool:
    """Whether `value_mm` lies outside `[low, high]` by over `SLACK`."""
    value = _mm(value_mm)
    return value < low - SLACK or value > high + SLACK
