"""What every fastener of a size shares, read from the thread and hole standards: its diameter and pitches (ISO 261,
ASME B1.1), its clearance holes (ISO 273, ASME B18.2.8), its counterbore (DIN 974-1) and its stock lengths (each
standard's range on its preferred series). Sizes are the tables' keys: "M8" (metric, mm), "1/4" and "#10" (inch).
Pure Python."""
import re

from aicad.fastener import inch as _inch
from aicad.fastener import metric as _metric
from aicad.fastener.table import INCH, FastenerError

METRIC_SIZE = re.compile(r"M(\d+(?:\.\d+)?)")


def is_metric(size: str) -> bool:
    return METRIC_SIZE.fullmatch(size) is not None


def metric_size(d: float) -> str:
    return f"M{d:g}"


def d_of(size: str) -> float:
    """The nominal (basic major) diameter of `size`, mm."""
    if is_metric(size):
        return float(METRIC_SIZE.fullmatch(size).group(1))
    return _inch.UNIFIED.row(size)["d"]


def unified_size(text: str) -> str:
    """The ASME B1.1 size `text` writes: as given where the table lists it ("1/4", "1" one inch, "#1" the gauge), else
    the gauge it is without its mark ("10" is "#10"). A size the table lacks comes back as given, for `pitches` to
    refuse."""
    text = text.strip()
    return f"#{text}" if not _inch.UNIFIED.has(text) and _inch.UNIFIED.has(f"#{text}") else text


def unified_of(d: float, pitch: float) -> tuple[str, int] | None:
    """`(size, threads per inch)` of the unified thread `d` across at `pitch` (mm), or None: ASME B1.1 lists none."""
    for size in _inch.UNIFIED.sizes:
        if abs(d_of(size) - d) < 1e-6:
            coarse, fines = pitches(size)
            return next(((size, round(n)) for n in (coarse, *fines) if n and abs(INCH / n - pitch) < 1e-6), None)
    return None


def metric_sizes() -> tuple:
    """The metric sizes ISO 261 lists, M1 to M64."""
    return _metric.ISO_261.sizes


def pitches(size: str) -> tuple[float, tuple]:
    """`(coarse, fines)`: a metric size's ISO 261 pitches (mm), an inch size's UNC and UNF (threads per inch; None
    where it has none)."""
    if is_metric(size):
        if not _metric.ISO_261.has(size):
            raise FastenerError(f"ISO 261 lists {', '.join(_metric.ISO_261.sizes)}, not {size}")
        coarse, fine = _metric.ISO_261.rows[size]
        return coarse, tuple(fine or ())
    row = _inch.UNIFIED.rows.get(size)
    if row is None:
        raise FastenerError(f"ASME B1.1 lists {', '.join(_inch.UNIFIED.sizes)}, not {size}")
    _, unc, unf = row
    return unc, ((unf,) if unf else ())


def coarse_pitch(size: str) -> float:
    """The coarse pitch in mm (an inch size's UNC; its UNF where it has no UNC, #0-80)."""
    coarse, fines = pitches(size)
    if is_metric(size):
        return coarse
    tpi = coarse or fines[0]
    return INCH / tpi


def clearances(size: str) -> dict | None:
    """{"close", "normal", "loose": mm} for `size` (ISO 273's fine, medium, coarse; ASME B18.2.8's close, normal,
    loose), or None where the table has none."""
    table = _metric.ISO_273 if is_metric(size) else _inch.CLEARANCE
    if not table.has(size):
        return None
    row = table.row(size)
    keys = ("fine", "medium", "coarse") if is_metric(size) else ("close", "normal", "loose")
    return {fit: row[k] for fit, k in zip(("close", "normal", "loose"), keys) if row[k] is not None}


def counterbore(size: str) -> float | None:
    """DIN 974-1's counterbore diameter for a socket head cap screw of `size`, mm (None for an inch size, or one the
    table lacks)."""
    if not is_metric(size) or not _metric.DIN_974_1.has(size):
        return None
    return _metric.DIN_974_1.row(size)["d1"]


def stock_lengths(table, size: str) -> tuple:
    """The nominal lengths (mm) a screw of `size` comes in by `table` (its standard): its range on the standard's
    preferred series (ISO 4762's for metric, the inch series for inch). Empty when the table gives no range."""
    rng = table.length_range(size)
    if rng is None:
        return ()
    lo, hi = rng
    series = _inch.LENGTHS_MM if table.inch else _metric.LENGTHS
    return tuple(float(v) for v in series if lo - 1e-6 <= v <= hi + 1e-6)


def longer_lengths(table, size: str, upto: float = 500.0) -> tuple:
    """The nominal lengths (mm) past `size`'s range on `table`'s preferred series (to `upto`): a standard's table gives
    its commercial range, and suppliers sell the series' longer lengths of most sizes beyond it (an M8x130 hex bolt, an
    M3x50 cap screw), so a part may name one, or one a supplier's list the table carries gives (`stocked`); rule C still picks from the range (`stock_lengths`)."""
    rng = table.length_range(size)
    if rng is None:
        return ()
    series = _inch.LENGTHS_MM if table.inch else _metric.LENGTHS
    stocked = table.stocked.get(size, ((), None))[0]  # a supplier's stock list (Westfield's ISO 4014 M8 to 200mm)
    return tuple(sorted({float(v) for v in (*series, *stocked) if rng[1] + 1e-6 < v <= upto + 1e-6}))

