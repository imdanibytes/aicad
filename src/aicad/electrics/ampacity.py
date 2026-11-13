"""A conductor's rated current (W3 Decisions 6 and 7): the maker's own table for the cable family at its base
temperature, else VDE 0298-4 group 2 (multicore cable, at or under 30°C) at the core's section, derated by ambient
(Kollmorgen's PVC factors, base 40°C), by loaded cores (VDE 0298-4 Table 26 via Bayka) and by grouping in a duct
(Kollmorgen), the three multiplied. `rated_amps` returns the rating with the source it came from and the arithmetic
that gave it, or None where no rating can be stated (no table for the section, or an ambient past Kollmorgen's).

Every figure below is read from the research (docs/superpowers/research/reports/Power and wiring ratings.md,
retrieved 2026-10-23) with its URL. No source gives a factor specific to a drag chain: igus folds the chain into its
own table, so its figure takes the ambient and core-count factors and nothing more (inference).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from itertools import pairwise

from aicad.cards._core import Source
from aicad.parts.data import PartError

KOLLMORGEN = Source("Kollmorgen, Strombelastbarkeit (IEC 60204-1 current-carrying capacity)", "ambient factors for "
                    "PVC insulation, base 40°C: 30°C 1.15, 35°C 1.08, 40°C 1.00, 45°C 0.91, 50°C 0.82, 55°C 0.71, "
                    "60°C 0.58; two similar loaded cables in a duct 0.8", "maker",
                    url="https://www.kollmorgen.com/content/strombelastbarkeit-0",
                    note="retrieved 2026-10-23 (the research). Kollmorgen gives two cables in a duct; for three or "
                         "more the research has nothing, so 0.8 is applied (two given; more not sourced)")
BAYKA = Source("Bayka, current carrying capacity of flexible copper cables and wires (VDE 0298-4 Table 26)",
               "factors by loaded cores in one cable, up to 10mm²: 5: 0.75, 7: 0.65, 10: 0.55, 14: 0.50, 19: 0.45, "
               "24: 0.40, 40: 0.35, 61: 0.30", "public",
               url="https://www.bayka.de/wp-content/uploads/2022/11/current-carrying-capacity-flexible-copper-cables-"
                   "and-wires.pdf",
               note="up to 4 loaded cores the factor is 1, the tables' own basis (inferred, labelled); a count between "
                    "two listed ones takes the factor of the listed count below it (inferred)")
VDE_0298 = Source("VDE 0298-4 group 2 (multicore cable, at or under 30°C), DESY mirror of a German catalogue page",
                  "0.14mm² 2A, 0.25mm² 4.5A, 0.34mm² 6A, 0.5mm² 9A, 0.75mm² 12A, 1.0mm² 15A, 1.5mm² 18A, 2.5mm² 26A",
                  "public",
                  url="https://www.zeuthen.desy.de/~sulanke/Projects/CTA/Dig_trigger/NectarCam/connectors/"
                      "max_current_vs_mm2.pdf",
                  note="undated page; igus' CF5 matches group 2 exactly (the research). A section between two rows "
                       "takes the row below it (the lower amps)")

AMBIENT_FACTORS = {30: 1.15, 35: 1.08, 40: 1.00, 45: 0.91, 50: 0.82, 55: 0.71, 60: 0.58}  # KOLLMORGEN, base 40°C
CORE_FACTORS = {5: 0.75, 7: 0.65, 10: 0.55, 14: 0.50, 19: 0.45, 24: 0.40, 40: 0.35, 61: 0.30}  # BAYKA, loaded cores
GROUPED_TWO = 0.8  # KOLLMORGEN: two similar loaded cables in a duct (a chain shared by two cables that carry current)
VDE_GROUP2 = {0.14: 2.0, 0.25: 4.5, 0.34: 6.0, 0.5: 9.0, 0.75: 12.0, 1.0: 15.0, 1.5: 18.0, 2.5: 26.0}  # VDE_0298, 30°C


@dataclass(frozen=True)
class AmpacityRating:
    """A conductor's rating at its conditions: `amps` after derating, `base` the table's °C, `source` the table's
    Source, `basis` the arithmetic in words."""

    amps: float
    base: int
    source: Source
    basis: str


def ambient_factor(celsius: float) -> float | None:
    """Kollmorgen's factor at `celsius`, linear between its points; the 30°C figure below 30 (no credit is taken for
    a cooler room); None past 60°C (not rated: past Kollmorgen's table)."""
    if celsius > 60 + 1e-9:
        return None
    if celsius <= 30:
        return AMBIENT_FACTORS[30]
    pts = sorted(AMBIENT_FACTORS.items())
    for (t0, f0), (t1, f1) in pairwise(pts):
        if t0 <= celsius <= t1:
            return f0 + (f1 - f0) * (celsius - t0) / (t1 - t0)
    return None  # unreachable


def core_factor(loaded: int) -> float:
    """VDE 0298-4 Table 26's factor for `loaded` cores: 1 up to 4, then the step at or below the count."""
    got = [f for n, f in sorted(CORE_FACTORS.items()) if n <= loaded]
    return got[-1] if got else 1.0


def vde_group2(mm2: float | None) -> float | None:
    """VDE 0298-4 group 2's amps at the largest listed section not over `mm2` (None: below 0.14mm² or unpublished)."""
    if mm2 is None:
        return None
    got = [a for s, a in sorted(VDE_GROUP2.items()) if s <= mm2 + 1e-9]
    return got[-1] if got else None


def _conditions(ambient: object, loaded: object, grouped: object) -> None:
    """The conditions are numbers a rating can be read at, else a `PartError` naming the argument and an example."""
    def number(v) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    if not number(ambient):
        raise PartError(f"rated_amps ambient is the room's temperature in °C, a number (ambient=40), got {ambient!r}")
    if loaded is not None and (isinstance(loaded, bool) or not isinstance(loaded, int) or loaded < 1):
        raise PartError(f"rated_amps loaded is how many cores carry current, a whole number over 0 (loaded=3), or "
                        f"None: the cable's own; got {loaded!r}")
    if not number(grouped) or not 0 < grouped <= 1:
        raise PartError(f"rated_amps grouped is the grouping factor, a number over 0 and at most 1 "
                        f"(grouped=GROUPED_TWO, or 1.0 alone); got {grouped!r}")


def rated_amps(spec, *, ambient: float = 40, loaded: int | None = None, grouped: float = 1.0) -> AmpacityRating | None:
    """`spec`'s (a `CableSpec`) rated amps at `ambient` °C with `loaded` cores carrying current (default: its
    `loaded_cores()`) and `grouped` (1.0, or `GROUPED_TWO`), or None: no table for its section, or `ambient` past
    60°C. The maker's own `amps` at its `amps_base` first, else VDE 0298-4 group 2 at 30°C (Decision 6)."""
    _conditions(ambient, loaded, grouped)
    f_amb = ambient_factor(ambient)
    if f_amb is None:
        return None
    if spec.amps is not None:
        amps, base, source = spec.amps, spec.amps_base, spec.amps_source
        table = f"{source.title} {amps:g}A at {base}°C"
    else:
        amps = vde_group2(None if spec.mm2 is None else spec.mm2.value)
        if amps is None:
            return None
        base, source = 30, VDE_0298
        table = f"VDE 0298-4 group 2 {amps:g}A at 30°C for {spec.mm2.value:g}mm²"
    f_base = ambient_factor(base)
    n = spec.loaded_cores() if loaded is None else loaded
    cores = core_factor(n)
    rated = amps * f_amb / f_base * cores * grouped
    basis = (f"{table} x {f_amb:.2f}/{f_base:.2f} (Kollmorgen, 40°C base) x cores {cores:g} ({n} loaded) x grouped "
             f"{grouped:g}")
    return AmpacityRating(rated, base, source, basis)
