"""The checks a spec-made `Holes` brings (M6a spec §4), and the screw stack's numbers (`screw_fits`).
Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.catalog import Bolt
from aicad.core.sources import Factor, Source
from aicad.core.units import Quantity, mm
from aicad.fastener.screw_specs import ScrewForm, size_name as fastener_size
from aicad.fastener.thread_sizes import coarse_pitch

NORD_LOCK = Source("Nord-Lock, thread engagement in a tapped hole", "about 1·d in steel, 2·d in aluminium", "public",
                   url="https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-"
                       "hole/", note="the repo's screw_fits asks 1·d: the steel figure, a floor in aluminium")
ENGAGE_ALU = Factor(2.0, NORD_LOCK)  # x d in aluminium
FDM_BRIDGE = Source("aicad's fdm guide: bridge (a flat roof)", "up to about 10mm with ordinary settings, longer with "
                    "good cooling", "typical", note="designing-for-fdm skill, resources/numbers.md; the figure the lints "
                    "leave a teardrop's clip and a clip's mount roof by (`BRIDGE_SPAN`)")
BRIDGE_SPAN = Factor(10.0, FDM_BRIDGE)  # mm: a printed roof this wide or under is a bridge the lints leave alone


def auto_checks(part) -> list:
    """A `HoleCheck` per `CheckSpec` of each spec-made `Holes` among `part`'s own features, in timeline order,
    each sourced at its feature's line: what `kernel.measure` appends to the part's own `checks()`."""
    from aicad.checks import HoleCheck
    from aicad.core.features import Holes

    return [HoleCheck(holes=f, kind=c.kind, source=f._source) for f in part.features
            if isinstance(f, Holes) and f.spec is not None for c in f.spec.checks]


def nut_geometry(spec) -> tuple[float, float, float, float]:
    """A nut trap's `(inset, pocket depth, nut height, pitch)` in mm (D1): where its pocket lies along the hole from
    its mouth, and the nut it holds (its screw's ISO 4032 nut; a screw with no pitch reaches past by 0)."""
    pocket = next(s for s in spec.segments if s.shape == "hex")
    inset = spec.inset.value if spec.inset is not None else 0.0
    pitch = spec.item.pitch.value if spec.item.pitch is not None else 0.0
    return inset, pocket.length.value, spec.item.nut_h.value, pitch

# a screw's length tolerance, +/- half of ISO 286's IT15 for its nominal length (js15: ISO 4762's
# l min / l max columns, an M4x10's 9.71 to 10.29); typical: the table's grades from memory, not fetched this batch
IT15 = ((3, 0.40), (6, 0.48), (10, 0.58), (18, 0.70), (30, 0.84), (50, 1.00), (80, 1.20), (120, 1.40))  # (to mm, IT)
LENGTH_TOL = ("typical: a screw's length tolerance +/- half ISO 286's IT15 (js15), as ISO 4762 tabulates l min and l "
              "max (an M4x10's 9.71 to 10.29mm); not fetched, from the IT table")


def length_tolerance(length: float) -> float:
    """How far (mm) a screw of nominal `length` (mm) may run over it: half of IT15 for its size range (`IT15`)."""
    for top, it in IT15:
        if length <= top + 1e-9:
            return it / 2
    return IT15[-1][1] / 2


# The stock lengths of a metric screw of your own (a `Bolt` with no `lengths`): ISO 4762's preferred lengths to 50mm,
# mm (typical stock); a standard screw's are its standard's range (`aicad.fastener`, `Bolt.lengths`).
STOCK_MM = (4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50)
# hardware spec §3: a wood screw's stock lengths, inch (1/2 to 3in), in mm; typical: the stockists' usual steps
# (Bolt Depot's and the makers' length charts list these), from memory
WOOD_STOCK_IN = (0.5, 0.625, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)
WOOD_STOCK_MM = tuple(round(v * 25.4, 3) for v in WOOD_STOCK_IN)
WOOD_STOCK_WHY = "typical: a wood screw's stock lengths 1/2 to 3in, the stockists' usual steps (from memory)"
# the least thread a wood screw engages in the piece holding its point, x d: typical, the woodworker's rule for a
# screw in withdrawal (a button's, a cleat's); the Wood Handbook's 7·d (the wood_screws card's `embedment`) is for a
# joint's full lateral load, which a 25mm top cannot give a #8
WOOD_ENGAGE = 3
WOOD_ENGAGE_WHY = ("typical: a wood screw's thread 3·d into the piece holding its point (a woodworker's rule for a "
                   "screw in withdrawal; the Wood Handbook's 7·d is a joint's full lateral load)")


def stock_lengths(screw) -> tuple:
    """The stock lengths (mm) rule C picks from for `screw`: its own `lengths` (a thread-forming screw's, hardware spec
    §5), a wood screw's (`WOOD_STOCK_MM`, §3), `STOCK_MM` for a metric screw; none for an inch machine screw."""
    own = getattr(screw, "lengths", None)
    if own:
        return tuple(own)
    if getattr(screw, "kind", None) == "wood_screw":
        return WOOD_STOCK_MM
    metric = screw.metric if isinstance(screw, Bolt) else screw.name.upper().startswith("M")
    return STOCK_MM if metric else ()


def size_name(bolt) -> str:
    """`M3` for a metric screw, whatever its head or standard (`M3_FLAT`, `ISO 7380-1 M3`; `M8x1` a fine pitch); a
    wood screw's gauge (`#8`); an inch screw's size and thread (`6-32`, `1/4-20`)."""
    if getattr(bolt, "kind", None) == "wood_screw":
        return f"#{bolt.gauge}"

    form = bolt.form if isinstance(bolt, Bolt) else None
    if isinstance(form, ScrewForm):
        name = fastener_size(form.size, bolt.pitch.value, coarse_pitch(form.size))
        return bolt.name if bolt.name == name.lstrip("#") else name  # the catalog's 6-32 as it is named
    return f"M{bolt.d.value:g}" if bolt.name.upper().startswith("M") else bolt.name


def bearing_depth(spec, screw=None) -> float:
    """How far below a clearance hole's mouth (mm) a screw's length is counted from (Decision 16): a flat head's top
    sits `recess` below the surface (ISO 10642's length is overall); a socket head bears on its counterbore's
    floor, or on the surface; a flat head with no countersink rests on the surface, its top taken a full head
    height above it (in fact its cone sits a little lower, on the bore's edge: the grip errs long). `screw` is the
    one passing (default the spec's own): with no seat, its own head decides; `screw_fits` refuses a seat for
    another head."""
    bolt = spec.item if screw is None or spec.seat is not None else screw
    if bolt.head in ("flat", "oval", "countersunk"):  # a wood screw's countersunk head (hardware spec §3) as a flat head
        return spec.recess.value if spec.seat == "countersink" else -bolt.head_h.value
    return spec.seat_length.value if spec.seat == "counterbore" else 0.0


def min_engagement(spec) -> tuple[Quantity, str]:
    """The least thread a screw must engage in an `into` hole, and why (M6a spec §4)."""
    if spec.purpose == "insert":
        return spec.item.depth - 1 * mm, "the insert's length less 1mm, aicad's judgment: its thread runs its " \
                                         "whole length"
    if spec.purpose == "pilot" and getattr(spec.item, "kind", None) == "wood_screw":
        return spec.item.d * WOOD_ENGAGE, WOOD_ENGAGE_WHY
    if spec.purpose == "clinch_thread":  # hardware spec §5: a PEM nut's whole thread, a standoff's 1·d
        return spec.engagement, spec.item.engagement()[2]
    if spec.purpose == "pilot":
        if getattr(spec, "engagement", None) is not None:  # hardware spec §5: EJOT PT's, by the plastic
            return spec.engagement, f"EJOT PT: {spec.engagement.value / spec.item.d.value:g}·d in {spec.plastic}"
        return spec.item.d * 2, "EJOT: 2·d in plastic"
    return spec.item.d * 1, "Nord-Lock: 1·d in steel"


def nearest_lengths(low: float, high: float, lo: float, hi: float | None,
                    lengths: tuple = STOCK_MM) -> tuple[float | None, float | None]:
    """When no stock length of a metric screw fits (the pairs' grips span `low` to `high`; `lo` to `hi` engaged):
    the longest stock length too short for the worst pair and the shortest too long for the shallowest (None when
    the stock list has none on that side, or `hi` is None)."""
    short = [float(n) for n in lengths if n - high < lo - 1e-9]
    long = [float(n) for n in lengths if hi is not None and n - low > hi + 1e-9]
    return (short[-1] if short else None), (long[0] if long else None)


def fitting_length(screw, grip: float, lo: float, hi: float | None) -> float | None:
    """The shortest stock length (mm) of `screw` (`stock_lengths`: its own, a wood or a metric screw's) that engages
    `lo` to `hi` (None: no limit) past `grip`; None for an inch machine screw, or when none does."""
    for length in stock_lengths(screw):
        engaged = length - grip
        if engaged >= lo - 1e-9 and (hi is None or engaged <= hi + 1e-9):
            return float(length)
    return None


def derived_length(screw, grip: float, target: float, least: float, cap: float | None) -> tuple[float | None, bool]:
    """F1 rule C (spec §1.3, the feasibility study §4): `(length, short)`. The shortest stock length engaging `target`
    past `grip` within `cap` (a blind floor, a through tap's part; None: no limit); else the longest within `cap` that
    engages `least` (`min_engagement`), short; else `(None, True)`: nothing fits (an inch screw has no metric
    length). A `target` under `least` is `least`: no length engages less than `min_engagement`."""
    target = max(target, least)
    n = fitting_length(screw, grip, target, cap)
    if n is not None:
        return n, False
    lengths = stock_lengths(screw)
    if not lengths:
        return None, True
    fits = [float(L) for L in lengths if L - grip >= least - 1e-9 and (cap is None or L - grip <= cap + 1e-9)]
    return (fits[-1], True) if fits else (None, True)
