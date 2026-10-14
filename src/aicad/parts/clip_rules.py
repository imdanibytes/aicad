"""The numbers a clip's mount and its checks rest on (W2 spec §3, §5 to §7), each with its source: the feature a host's
process makes of a clip's mount window (a hole at the window's middle, a back pocket leaving the panel's thickest web,
an insert, a tap, a nut behind sheet, a T-nut, a printed tie slot), the screw a clip's hole takes. Pure Python:
arithmetic only; the kernel draws the feature (`aicad.kernel.clips`)."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.parts.drive_data import Factor

AICAD_MIDDLE = Source("aicad's own mount sizing", "a push mount's hole at its window's middle (a nominal where only "
                      "one is published), the web at the panel's maximum where the wall is thicker", "typical",
                      note="the middle leaves the most margin both ways in a window 0.3-0.9mm wide; the thickest web "
                           "the anchor takes makes the strongest printed host (W2 spec, Decisions)")
AICAD_SHEET = Source("aicad's reading of sheet", "a CNC part whose wall at the mount is 3mm or thinner is sheet: a "
                     "nut behind, not a thread (1-3mm holds 2 to 6 turns of M3, only 3mm reaches 1·d)", "typical",
                     note="aicad has no sheet process (W2 spec §3); the turns are derived at ISO coarse pitch")
NORD_LOCK = Source("Nord-Lock, thread engagement in a tapped hole", "about 1·d in steel, 2·d in aluminium", "public",
                   url="https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-"
                       "hole/", note="the repo's screw_fits asks 1·d: the steel figure, a floor in aluminium")
PRUSAMENT_PETG = Source("Prusament PETG TDS (2021-10)", "interlayer adhesion 18 ± 4 MPa, in the layer plane 47 MPa",
                        "maker", url="https://prusament.com/wp-content/uploads/2022/10/"
                                     "PETG_Prusament_TDS_2021_10_EN.pdf")
AICAD_LEG = Source("aicad's own tie-slot factor", "a printed tie slot's bridge holds 4 x its tie's loop strength",
                   "typical", note="assumed: no pull-out test of a printed tie slot is published (the research)")
AICAD_BRIDGE = Source("aicad's own bridge floor", "a printed tie slot's bridge at least 2mm thick", "typical",
                      note="assumed: five 0.4mm perimeters; thicker where its legs need it")

SHEET_MAX = Factor(3.0, AICAD_SHEET)  # mm: a CNC wall this thin or under is sheet
NELCO_SLOT = Source("Nelco cable tie mounts, with aicad's allowance", "a moulded slot the tie plus 0.2mm wide and 0.3mm "
                    "high (Nelco's 4.8 x 1.5 for a standard tie), plus `[fits] hole` 0.2mm each way", "maker",
                    url="https://www.nelcoproducts.com/product/cable-tie-mounts-8-screw/",
                    note="derived: Nelco's margin plus aicad's printed-hole allowance (W2 spec §3)")

SLOT_WIDE = Factor(0.4, NELCO_SLOT)  # mm: a printed tie slot is the tie's width plus this ...
SLOT_HIGH = Factor(0.5, NELCO_SLOT)  # ... and its thickness plus this
LEG_FACTOR = Factor(4.0, AICAD_LEG)
ACROSS_LAYERS = Factor(18.0, PRUSAMENT_PETG)  # MPa: a bridge pulled along the print's Z
IN_PLANE = Factor(47.0, PRUSAMENT_PETG)  # MPa: pulled in the layer plane
BRIDGE_MIN = Factor(2.0, AICAD_BRIDGE)  # mm
SCREW_SIZES = ("M2", "M2_5", "M3", "M4", "M5", "M6", "M8")  # the catalogue's metric screws, smallest first
GLENAIR = Source("Glenair wire bundle diameter calculator", "N equal wires make d·f(N): f 2.0 for 2, 2.2 for 3, 2.4 for "
                 "4, 3.0 for 7, 4.0 for 10; mixed sizes the count-weighted mean diameter times f(N)", "maker",
                 url="https://www.glenair.com/circular-connector-backshells-and-accessories/"
                     "wire-bundle-diameter-calculator/")
BUNDLE_FIT = Source("the research's fit to Glenair's table", "D = 1.25·√(Σd²): within 1.6% under and 10% over the "
                    "table for N ≥ 3, the conservative one when sizes differ widely", "typical",
                    note="derived (the research); for 3 to 10 cables the larger of it and the table is taken")
GLENAIR_F = {1: 1.0, 2: 2.0, 3: 2.2, 4: 2.4, 7: 3.0, 10: 4.0}
CLOSED = Factor(1.25, BUNDLE_FIT)


def _bundle_of(ods: list) -> float:
    """Glenair's form for exactly these cables: one its own d; two side by side d̄·2.0; 3 to 10 the larger of f(N)·d̄
    (where the table gives N) and 1.25·√(Σd²); over 10 the closed form."""
    n = len(ods)
    mean = sum(ods) / n
    closed = CLOSED.value * math.sqrt(sum(d * d for d in ods))
    if n <= 2:
        return GLENAIR_F[n] * mean
    table = GLENAIR_F.get(n) if n <= 10 else None
    return max(table * mean, closed) if table is not None else closed


def bundle_d(ods) -> float:
    """mm: the diameter of cables of `ods` (mm) tied together (W2 spec §5, Glenair): `_bundle_of` the thickest m of them
    at its largest over m, so a bundle is never thinner than part of it (the fuzz profile: Glenair's mean form makes
    3 + 3 + 2mm 5.87mm, under the 6.0mm of its two 3mm cables). 9.0 + 7.0 + 7.0mm make 16.9mm; 9.0 + 7.0 16.0mm."""
    ods = sorted((float(d) for d in ods), reverse=True)
    return max((_bundle_of(ods[:m]) for m in range(1, len(ods) + 1)), default=0.0)


@dataclass(frozen=True)
class Cyl:
    """A cylinder in the clip's frame (its origin on the host's face, +z out of it): `d` across, from `top` down to
    `bottom` (z, mm), along z."""

    d: float
    top: float
    bottom: float


@dataclass(frozen=True)
class Block:
    """A box in the clip's frame: `centre` (x, y, z) and `size` (along x, y, z), mm."""

    centre: tuple
    size: tuple


@dataclass(frozen=True)
class Mount:
    """A clip's mount in its host (W2 spec §3): `shapes` to cut (`Cyl`s and `Block`s; none: no feature), `words` what it
    is ("a 6.6mm hole and a 10.9mm pocket from the back leaving a 3.5mm web"), `buy` ((item, count), ...) the screws,
    nuts and inserts it needs, `web` the panel it leaves (push: the wall at the hole), `engagement` a screw's thread
    (mm) and `screw` its name, `refused` why the host can't take it (a `bad-clip` message), `warn` a warning's code
    and words, `leg` a tie slot's (section mm², need mm²)."""

    shapes: tuple = ()
    words: str = ""
    buy: tuple = ()
    web: float | None = None
    hole: float | None = None
    engagement: float | None = None
    screw: str | None = None
    refused: str | None = None
    warn: tuple | None = None
    leg: tuple | None = None
    extra: dict = field(default_factory=dict)


def screw_for(spec) -> str | None:
    """The screw a clip's fixing hole takes: the maker's (`spec.screw`), else the largest catalogue metric screw whose
    ISO 273 close clearance fits in the hole (MB4A's 4.0mm takes M3; Richco N-6's 4.37mm an M4); None: no hole."""
    if spec.screw:
        return spec.screw
    if spec.fixing is None:
        return None
    from aicad.catalog.data import CLEARANCE

    fits = [n for n in SCREW_SIZES if CLEARANCE[n]["close"].value <= spec.fixing.value + 1e-9]
    return fits[-1] if fits else None


def tie_slot(width: float, thickness: float) -> tuple[float, float]:
    """A printed tie slot's drawn size (along the cable, across it), mm: the tie plus Nelco's margin and `[fits] hole`
    (+0.4mm wide, +0.5mm high): 2.9 x 1.5 for a 2.5 x 1.0 tie, 5.0 x 1.7 for the T50R's 4.6 x 1.2."""
    return round(width + SLOT_WIDE.value, 6), round(thickness + SLOT_HIGH.value, 6)


def leg_need(loop: float, across_layers: bool) -> float:
    """mm²: the section each leg of a printed tie slot's bridge needs, 4 x the tie's loop strength over PETG's strength
    (18 MPa across layers, 47 in the layer plane): 50 and 19.1mm² for the T50R's 225N."""
    sigma = (ACROSS_LAYERS if across_layers else IN_PLANE).value
    return LEG_FACTOR.value * loop / sigma


def mount_plan(spec, fix: str | None, tie, process: str, wall: float, *, slot: float | None = None,
               allowance: float = 0.0, across_layers: bool = True, bundle: float = 0.0) -> Mount:
    """The feature a clip of `spec` (fixed by `fix`, with `tie`, a `TieSpec` or None) makes in a host of `process`
    ("fdm", "cnc", "sls", "none") whose wall under the clip is `wall` mm (along −n); `slot` the host's slot width when
    it is a T-slot extrusion (else None); `allowance` the printed-hole allowance (`[fits] hole`); `across_layers`
    whether the face prints up (a tie slot's bridge is pulled across its layers); `bundle` the bundle's D (a tie slot's
    two slots sit that far apart). W2 spec §3's table, a row per family, a column per process."""
    from aicad.catalog import data as cat
    from aicad import hole

    family = spec.family
    fdm = process in ("fdm", "sls")
    sheet = process not in ("fdm", "sls") and slot is None and wall <= SHEET_MAX.value + 1e-9
    where = ("a T-slot extrusion" if slot is not None else "a printed part" if fdm else
             f"sheet ({wall:g}mm: 3mm or under)" if sheet else f"a {process} part")
    screwed = family in ("screw_base", "p_clip") or fix in ("screw", "both")
    if family == "push":
        if slot is not None:
            return Mount(refused=f"{spec.name} is a push mount, and {where} takes none: an MISUMI_HFCN5 or HFCN6 "
                                 f"(the extrusion's slot), or an adhesive base")
        lo, hi = spec.panel
        if lo is not None and wall < lo.value - 1e-9:
            return Mount(refused=f"the wall under {spec.name} is {wall:g}mm, under its {lo.value:g}mm panel minimum "
                                 f"({lo.source.title}): a thicker boss there, a push mount with a lower window "
                                 f"(HT_157_04130: 0.7mm), or an adhesive clip (HT_RB5)")
        h0, h1 = spec.hole
        middle = h1.value if h0 is None else (h0.value + h1.value) / 2
        d = middle + (allowance if fdm else 0.0)
        web = min(wall, hi.value)
        shapes = [Cyl(d, 0.0, -wall)]
        words = f"a {d:g}mm hole ({middle:g}, its window's middle{f', + {allowance:g}mm [fits] hole' if fdm else ''})"
        if wall > hi.value + 1e-9:
            across = spec.behind[0].value
            shapes.append(Cyl(across, -hi.value, -wall))
            words += (f" and a {across:g}mm pocket {'printed into' if fdm else 'counterbored up from'} the back face, "
                      f"{wall - hi.value:g}mm deep, leaving a {web:g}mm web (its panel's maximum)")
        else:
            words += f" through the {wall:g}mm wall"
        return Mount(tuple(shapes), words, web=web, hole=d)
    if family == "tie_slot":
        if not fdm:
            return Mount(refused=f"a TIE_SLOT is printed: {where} takes a bought clip (HT_MB4A screwed, "
                                 f"fix=\"screw\")")
        sw, st = tie_slot(tie.width.value, tie.thickness.value)
        need = leg_need(tie.loop.value, across_layers) if tie.loop is not None else None
        gap = bundle + sw  # the two slots' centres, across the cable: a bundle's width apart, edge to edge
        span = gap - st  # the bridge across, between the slots: held along its two sides by the host (its legs)
        bridge = max(BRIDGE_MIN.value, (need / span) if need is not None else 0.0)
        room = wall - st - 1.0
        if room < BRIDGE_MIN.value - 1e-9:
            return Mount(refused=f"the wall under the tie slot is {wall:g}mm: its {BRIDGE_MIN.value:g}mm bridge, "
                                 f"{st:g}mm channel and 1mm under it need {BRIDGE_MIN.value + st + 1:g}mm: a boss "
                                 f"there, or an adhesive clip (HT_RB5)")
        bridge = min(bridge, room)
        y = gap / 2
        shapes = (Block((0.0, -y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, 0.0, -(bridge + st / 2)), (sw, gap + st, st)))
        section = bridge * span
        warn = None
        if need is not None and section < need - 1e-9:
            warn = ("clip-printed", f"its bridge's legs are {section:.3g}mm² each, under the {need:.3g}mm² 4 x "
                                    f"{tie.loop.value:g}N needs ({LEG_FACTOR.source.title}): a thicker host there")
        words = (f"two {sw:g} x {st:g}mm slots {gap:g}mm apart, a {bridge:.3g}mm bridge over a {st:g}mm channel")
        return Mount(shapes, words, leg=(section, need), warn=warn, extra={"slot": (sw, st), "bridge": bridge})
    if family == "t_slot":
        if slot is None:
            return Mount(refused=f"{spec.name} pushes into a T-slot extrusion's slot: {where} takes an adhesive base "
                                 f"(HT_MB4A) or a screwed one")
        return Mount((), f"pushed into the {slot:g}mm slot, no feature")
    if family == "edge":
        if slot is not None:
            return Mount(refused=f"{spec.name} grips a sheet's edge: {where} takes a T-slot clip (MISUMI_HFCN5)")
        warn = ("clip-printed", "an edge clip on a printed flange: its retention is untested (the research)") \
            if fdm else None
        return Mount((), "on the edge, no feature", warn=warn)
    if screwed:
        name = screw_for(spec)
        if name is None:
            return Mount(refused=f"{spec.name} has no fixing hole to screw through: fix=\"adhesive\", or a screw "
                                 f"base (HT_MB4)")
        bolt = getattr(cat, name)
        d, pitch = bolt.d.value, bolt.pitch.value
        if slot is not None:
            nut = next((n for n, t in _tnuts().items() if t.slot.value == slot and t.screw.name == name), None)
            if nut is None:
                return Mount(refused=f"no catalogue T-nut takes an {name} in a {slot:g}mm slot: a screw base whose "
                                     f"hole takes M5 (HT_MB2's 5.0mm), or a T-slot clip (MISUMI_HFCN5)")
            return Mount((), f"an {name} into a {nut} T-nut in the {slot:g}mm slot", buy=((name, 1), (nut, 1)),
                         screw=name, engagement=None)
        if fdm:
            insert = getattr(cat, f"{name}_HEATSET", None)
            if insert is None:
                return Mount(refused=f"FDM refuses threads under M5 and aicad has no {name} heat-set insert: a "
                                     f"screw base whose hole takes M3 or M4 (HT_MB4)")
            r = hole.insert(insert).resolve(process).segments[0]
            depth = min(r.length, wall)
            return Mount((Cyl(r.d, 0.0, -depth),), f"an {name} heat-set insert's {r.d:g}mm hole, {depth:g}mm deep",
                         buy=((name, 1), (insert.name, 1)), screw=name, engagement=insert.depth.value,
                         extra={"insert": insert, "insert_depth": r.length})
        if sheet:
            clear = hole.clearance(bolt).resolve(process).segments[0].d
            return Mount((Cyl(clear, 0.0, -wall),), f"an {clear:g}mm clearance hole for an {name}, a nut behind "
                                                    f"({AICAD_SHEET.title})", buy=((name, 1), (f"{name} nut", 1)),
                         screw=name, engagement=None)
        drill = d - pitch
        depth = min(2 * d, wall)
        return Mount((Cyl(drill, 0.0, -depth),), f"tapped {name} (a {drill:g}mm drill, d - P), {depth:g}mm of thread",
                     buy=((name, 1),), screw=name, engagement=depth)
    return Mount((), "adhesive, no feature")  # an adhesive base or clip


def _tnuts() -> dict:
    from aicad.parts.frame_data import TNUTS

    return TNUTS
