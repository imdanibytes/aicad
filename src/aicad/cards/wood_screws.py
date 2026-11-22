"""The `wood_screws` card: a wood screw joining a carried piece to the piece that holds its point, US gauges #6 to
#12 (ASME B18.6.1), or the same screw by its diameter (ISO 1478's ST3.5 to ST5.5 are those gauges' threads; a 4mm
screw is a #8's). One spec constructor, `screw(size, length, head)`:

- `size`: the gauge, 6, 8, 10 or 12, or the screw's diameter, `4 * mm` (any within the gauge's major diameter), or a
  `WoodScrew` of your own with its maker's numbers (its head is its own);
- `length`: the screw's length, a countersunk head's overall, a pan head's under the head (`1.25 * inch`);
- `head`: `"countersunk"` (a flat head) or `"pan"`.

    from aicad.cards import wood_screws
    spec = wood_screws.screw(8, 2 * inch)
    self.post = Post()                                # 38mm, holds the points: pilots 32mm deep
    self.side = Side().at(0 * mm, 0 * mm, 38 * mm)    # 19mm on it: clearance holes, countersunk
    self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                 holding_piece=self.post, seat=self.side.ports["top"])

The holes, with the spec's hole helpers (`AT` the screws' places, the same list for both pieces):

    # Side (the carried piece, 19mm): the clearance holes, countersunk for a flat head
    self.holes = Holes(spec.clearance_hole(), at=AT).through(self.side.end)
    self.csk = spec.countersink(self.side.end, at=AT)
    # Post (the holding piece): the pilots, as deep as the screw reaches through the 19mm side
    self.leads = Holes(*spec.pilot_hole(19 * mm, "softwood"), at=AT).through(self.post.end)

The `clearance_hole`s pass the screw through the carried piece; the `pilot_hole`s, under them in the `holding_piece`,
take its thread; the optional `seat` is the carried piece's face the head bears on. Two parts, so an assembly follows
the spec, binding the children's ports and the holding piece itself.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/wood_screws.md`. ASME B18.6.1 is sold, not read: the screws' sizes come from AFT
Fasteners' and Engineers Edge's tables of it (the catalog's `WOOD_8` and the rest), the holes from the makers' drill
charts (Blacksmith Bolt's, Bolt Depot's), the shank diameters, the embedment and the withdrawal load from the USDA
Wood Handbook (FPL-GTR-282, chapter 8).

How the rules measure: the clearance and pilot holes' diameters are their walls' (`Measure.diameter`); pilots and
clearance holes pair one to one, each pilot on its clearance hole's axis (`Measure.points`, compared square to the
pilots' axis). The embedment runs along the pilots' axis (`Measure.axis`), turned to point from the carried piece into
the holding piece, with `Measure.span`: the holding piece's face under the screws is where the pilots enter it (so a
piece seated in a notch, rebate or housing measures true); the clearance holes must run through the carried piece to
that face; the pilots' depth is their run into the holding piece, the carried piece's thickness the clearance holes'
run from where the heads sit (a countersink's mouth, else the holes' top: a counterbore's floor), and the screw's
reach its length less the run from there to the holding piece. The countersinks are the cones the clearance holes
open into (`Measure.countersinks`), their mouths on the seat, no wider than the head plus the allowance and a little,
each cone's included angle in the screw's own head's band (80 to 82deg for a US flat head, a screw by its gauge;
89 to 91deg for a metric one, a screw by its diameter, its head DIN 7983's; a `WoodScrew` of your own, its `head_angle`
within 1deg): an equal-distance `Chamfer` is a 90deg cone.
The allowance added to the clearance holes is the build's own (`[fits] clearance`, as `clearance()`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import countersink_depth, countersink_mouth, plain, project_allowance
from aicad.cards._geometry import countersink_fault, countersinks_text, dot, in_plane_distance, mm_text, scale, xyz
from aicad.catalog import (WOOD_6, WOOD_6_PAN, WOOD_8, WOOD_8_PAN, WOOD_10, WOOD_10_PAN, WOOD_12, WOOD_12_PAN,
                           WoodScrew)
from aicad.core.features import Extrude
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, inch, mm

register_card(Card(
    name="wood_screws",
    title="Wood screws (US gauges #6 to #12, ASME B18.6.1; ISO 1478's ST3.5 to ST5.5 threads): holes and embedment",
    summary="A wood screw through a carried piece into the piece that holds its point: the shank (clearance) hole, "
            "the pilot for softwood and hardwood, the countersink at the head's angle (82deg US, 90deg metric), at "
            "least 7 shank diameters into the holding piece (the Wood Handbook) with the tip inside it, and the "
            "withdrawal load; countersunk flush on a carried object, a pilot in every hole near an end, nothing "
            "pulled from end grain.",
    keywords=("wood screw", "wood screws", "woodscrew", "woodscrews", "#6 screw", "#8 screw", "#10 screw",
              "#12 screw", "No. 8 screw", "No. 10 screw", "pilot hole", "lead hole", "countersunk screw",
              "chipboard screw", "ASME B18.6.1", "ST4.2"),
    specs=("screw",),
    module="aicad.cards.wood_screws",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a motor plate's pilot, a machine
# screw's countersink)
WEAK_KEYWORDS = ("pilot hole", "lead hole", "countersunk screw", "ST4.2")

# --- sources (docs/superpowers/research/cards/wood_screws.md, read 2026-10-06) -------------------------------------

_B1861 = "ASME B18.6.1 is sold, not read: a fastener supplier's table of it (Engineers Edge's the same)"
AFT = Source("AFT Fasteners, Wood Screw Sizes, Dimensions & Specifications (ASME B18.6.1)", "flat head A (max, edge "
             "sharp) and H; pan head B and K; thread major diameter, min and max", "maker",
             url="https://www.aftfasteners.com/wood-screws-dimensions-mechanical-specs/", note=_B1861)
ASPEN = Source("Aspen Fasteners, #8 flat Phillips wood screw (ASME B18.6.1)", "82 degree countersink", "maker",
               url="https://www.aspenfasteners.com/8-x-1-1-8-wood-screws-flat-phillips-drive-steel-zinc-plated/")
FULLER_DIN = Source("Fuller Fasteners, DIN 7983 countersunk head tapping screws", "the 90deg countersunk head, ST3.5 "
                    "to ST5.5: dk 6.8, 8.1, 9.5 and 10.8mm; k 2.1, 2.5, 3.0 and 3.4mm", "maker",
                    url="https://fullerfasteners.com/tech/din-7983-specifications-countersunk-head-tapping-screws/",
                    note="metric countersunk wood and tapping screws (DIN 7997, ISO 7050) take a 90deg cone")
ISO_1478 = Source("fasteners.eu, ISO 1478 tapping screws thread", "ST3.5 to ST5.5: d1 and the matching gauge", "public",
                  url="https://www.fasteners.eu/tech-info/ISO/1478/",
                  note="ISO 1478 is sold, not read: a distributor's table of it (SSBolts' the same)")
BLACKSMITH = Source("Blacksmith Bolt & Rivet, Pilot Hole Chart for Wood Screws", "straight bit, softwood and hardwood",
                    "maker", url="https://blacksmithbolt.com/pages/pilot-hole-chart-for-wood-screws",
                    note="Bolt Depot's chart gives the same pilots; WorkshopCalc's agrees but for #6 (5/64 and 3/32in)")
ROOT = Source("Ray Girling, Wood Screw Size Chart (Bolt Depot's chart)", "root diameter: 0.092, 0.112, 0.130 and "
              "0.148in", "public", url="https://www.raygirling.com/screwmes.htm",
              note="Bolt Depot's own page refused to load; NDS table L3's roots (search excerpts) run about 0.02in "
                   "larger; the drill charts' softwood pilots follow these")
SHANK = Source("the makers' drill charts", "the shank (clearance) hole: 9/64, 11/64, 3/16 and 7/32in", "typical",
               note="Engineering ToolBox, WorkshopCalc and Popular Woodworking's charts all give the same holes; the "
                    "Wood Handbook (8-11) sizes the shank's lead hole as the shank or a little under")
DRILL_STEP = Source("the woodworker's drill set", "fractional drills in 1/64in steps", "typical",
                    note="a shank hole one drill size over the charts' still holds the head; past it the screw "
                         "wanders and a pan head's bearing shrinks")
_HANDBOOK = "USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-282, 2021), chapter 8, Fastenings"
_HANDBOOK_URL = "https://research.fs.usda.gov/download/treesearch/62253.pdf"
HANDBOOK_SHANK = Source(_HANDBOOK, "table 8-9, screw shank diameters for various screw gauges", "standard",
                        url=_HANDBOOK_URL)
HANDBOOK_LATERAL = Source(_HANDBOOK, "wood screws, lateral resistance, pre-1991 (p. 8-11): penetration into the "
                          "member holding the point, end and edge distances", "standard", url=_HANDBOOK_URL)
HANDBOOK_WITHDRAWAL = Source(_HANDBOOK, "wood screws, withdrawal resistance (p. 8-10): equation 8-10a/b, lead holes, "
                             "table 8-8 (sizes the equation fits), end grain", "standard", url=_HANDBOOK_URL)
TIP = Source("the screw inside its holding piece", "a tip through the far face splits it and catches hands", "typical",
             note="1e's tool tote and sawhorse references: a #8 about 29mm into the second piece, a 50mm screw through "
                  "a 19mm side; the makers' length charts pick the length so")
B1863 = Source("Global Fastener, ASME B18.6.3 (T1) 2013, 82deg flat countersunk head machine screws", "table 1, "
               "head angle 80deg min, 82deg max", "maker",
               url="https://www.globalfastener.com/standards/detail_4972.html",
               note="ASME B18.6.3 is sold, not read: a distributor's table of it; ASME B18.6.1's wood screws give "
                    "82deg as the maximum (Imperial Supplies' listings), the same head")
ISO_15065 = Source("ISO 15065:2005, Countersinks for countersunk head screws with head configuration in accordance "
                   "with ISO 7721", "figure 1, the countersink 90deg +/-1deg; table 1, Dc max 8.4, 9.6, 10.65 and "
                   "11.75mm for ST3.5 to ST5.5, ST2.2 to ST9.5 in all (ISO 7050 "
                   "tapping screws among them)", "standard", url="https://www.iso.org/standard/37365.html",
                   note="read from the standard's public preview (standards.iteh.ai): the figure and table only")
CSK_RULE = Source("ASME B18.6.3 (Global Fastener's table 1) and ISO 15065:2005 (figure 1, table 1); AFT Fasteners' "
                  "and Fuller Fasteners' head tables", "the countersink's angle, 80 to 82deg under a US flat head and "
                  "90deg +/-1deg under a metric one, and its width; the head's width (ASME B18.6.1's flat head, DIN "
                  "7983's)", "maker", url="https://www.globalfastener.com/standards/detail_4972.html",
                  note="the countersink rule's sources together: B1863 and ISO_15065 for the angle bands (and ISO "
                       "15065's Dc max), AFT and FULLER_DIN for the heads' widths")
FLUSH = Source("woodworkers' guides on countersinking", "Woodcraft (Sam Allen), Guide to Sizes of Screws; Popular "
               "Woodworking (Shanesy, 2013), pilot holes, clearance holes and countersinks", "typical",
               note="flush or a little below: a cone 1mm over the head sinks an 82deg head 0.58mm, a 90deg one 0.5mm; "
                    "evals/tasks/fresh/tool_tote/reference.md: a lead hole and countersink at each screw of a tote")

# the values whose only source is a public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({"d_given", "root_d"})

# --- values, one per line ----------------------------------------------------------------------------------------

CATALOG = {  # (gauge, head): the catalog's screw, its values from AFT's table and the drill charts
    (6, "countersunk"): WOOD_6, (8, "countersunk"): WOOD_8, (10, "countersunk"): WOOD_10,
    (12, "countersunk"): WOOD_12, (6, "pan"): WOOD_6_PAN, (8, "pan"): WOOD_8_PAN, (10, "pan"): WOOD_10_PAN,
    (12, "pan"): WOOD_12_PAN,
}
GAUGES = (6, 8, 10, 12)
# each gauge's major diameter, least and most (AFT's thread major, min/max), for a screw given by its diameter
MAJOR = {6: (sourced(0.131 * inch, AFT), sourced(0.142 * inch, AFT)),
         8: (sourced(0.157 * inch, AFT), sourced(0.168 * inch, AFT)),
         10: (sourced(0.183 * inch, AFT), sourced(0.194 * inch, AFT)),
         12: (sourced(0.209 * inch, AFT), sourced(0.220 * inch, AFT))}
ST = {6: "ST3.5", 8: "ST4.2", 10: "ST4.8", 12: "ST5.5"}  # ISO 1478's thread of each gauge (`ISO_1478`)
HEAD_ANGLE = sourced(82 * deg, ASPEN)            # a US flat head's cone
METRIC_ANGLE = sourced(90 * deg, FULLER_DIN)     # a metric countersunk head's (a screw given by its diameter)
US_ANGLE_MIN = sourced(80 * deg, B1863)          # a US flat head's angle band: 80 ...
US_ANGLE_MAX = sourced(82 * deg, B1863)          # ... to 82deg, its cone within it
METRIC_ANGLE_MIN = sourced(89 * deg, ISO_15065)  # a metric head's countersink: 90deg +/-1deg
METRIC_ANGLE_MAX = sourced(91 * deg, ISO_15065)
CUTTER_TOL = sourced(1 * deg, ISO_15065, typical=True)  # a WoodScrew of your own: its head's angle +/- this
# DIN 7983's head diameter dk by gauge (ISO 1478's thread): a countersunk screw given by its diameter has a metric head
METRIC_HEAD_H = {6: sourced(2.1 * mm, FULLER_DIN), 8: sourced(2.5 * mm, FULLER_DIN), 10: sourced(3 * mm, FULLER_DIN),
                 12: sourced(3.4 * mm, FULLER_DIN)}  # ... and its height k
# ISO 15065's countersink for a metric head, Dc max by thread: a metric screw's countersink may be as wide
METRIC_CSK_MAX = {6: sourced(8.4 * mm, ISO_15065), 8: sourced(9.6 * mm, ISO_15065),
                  10: sourced(10.65 * mm, ISO_15065), 12: sourced(11.75 * mm, ISO_15065)}
METRIC_HEAD = {6: sourced(6.8 * mm, FULLER_DIN), 8: sourced(8.1 * mm, FULLER_DIN), 10: sourced(9.5 * mm, FULLER_DIN),
               12: sourced(10.8 * mm, FULLER_DIN)}
CLEAR_MARGIN = sourced(inch / 64, DRILL_STEP, typical=True)  # a shank hole may be one drill size over the charts'
CSK_MARGIN = sourced(1 * mm, FLUSH, typical=True)  # a countersink may be this much wider than the head and allowance
EMBED_DIAMETERS = 7  # the Wood Handbook's penetration into the member holding the point, in shank diameters (8-11)
END_SIDES = 1  # a screw's end distance, at least this many side-member thicknesses (`HANDBOOK_LATERAL`, 8-11) ...
EDGE_SIDES = 0.5  # ... and its edge distance at least this many
END_GRAIN_SHARE = 0.75  # end grain's withdrawal load, a share of side grain's (`HANDBOOK_WITHDRAWAL`, 8-10)
LEAD_SOFT, LEAD_HARD = 0.7, 0.9  # the lead hole for withdrawal, a share of the root (softwood, hardwood; 8-10)
WITHDRAWAL = sourced(Quantity(108.25, "stress"), HANDBOOK_WITHDRAWAL)  # p = 108.25 G^2 D L (15,700 G^2 D L in lb, in)
# table 8-8: the gauges equation 8-10 fits, by screw length (in)
TABLE_8_8 = {0.5: (1, 6), 0.75: (2, 11), 1: (3, 12), 1.5: (5, 14), 2: (7, 16), 2.5: (9, 18), 3: (12, 20)}

_ON_AXIS = 0.05  # mm: a pilot this close to a clearance hole's axis lies on it (holes drawn from one list of points)
_TOUCH = 0.05  # mm: a clearance hole ending, or a pilot starting, this close to the holding piece's face is at it
_FLUSH = 0.01  # mm: a countersink's mouth this close to the seat's plane opens on it


# --- measuring -----------------------------------------------------------------------------------------------------

def _diameter(m, role: str):
    """A hole pattern's diameter (mm), or why it has none (a string: holes of two sizes, no round wall)."""
    try:
        return m.diameter(role).value
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return f"no one diameter: {err.message}"


def _axis_of(m):
    """`(axis, top, c, p, h)`: the pilots' axis turned to run from the clearance holes into the holding piece; where
    the screws' heads sit along it (a countersink's mouth, else the clearance holes' top); the clearance holes' span
    (to a cone's mouth past their walls' end: a countersink cut from the far face), the pilots' and the holding
    piece's along it, each `(lo, hi)` in mm. Or why there is none (a string)."""
    try:
        a = m.axis("pilot_hole")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return f"the pilot holes have no one axis: {err.message}"
    c = [q.value for q in m.span("clearance_hole", a)]
    p = [q.value for q in m.span("pilot_hole", a)]
    if p[0] + p[1] < c[0] + c[1]:  # the pilots lie the other way: turn the axis round
        a, c, p = scale(a, -1.0), [-c[1], -c[0]], [-p[1], -p[0]]
    mouths = [dot(xyz(s["mouth"]), a) for s in m.countersinks("clearance_hole") if s is not None]
    h = [q.value for q in m.span("holding_piece", a)]
    return a, min([c[0], *mouths]), [c[0], max([c[1], *mouths])], p, h


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("clearance", "the clearance holes pass the screw's shank: at least the makers' charts' shank hole for its "
      f"gauge, at most that plus the project's clearance allowance and {CLEAR_MARGIN}", source=SHANK,
      needs=("clearance_hole",))
def clearance_rule(m, spec):
    lo = spec.shank.value
    hi = lo + project_allowance().value + spec.clear_margin.value
    want = (f"{mm_text(lo)} to {mm_text(hi)} (the {spec.name}'s {mm_text(lo)} shank hole, {project_allowance()} "
            "allowance)")
    d = _diameter(m, "clearance_hole")
    if isinstance(d, str):
        return Outcome(False, d, want)
    measured = mm_text(d)
    if d < spec.d.value - 1e-9:
        measured += (f": under the screw's {mm_text(spec.d.value)}, the thread bites the carried piece and the joint "
                     "never pulls tight")
    return Outcome(lo - 1e-9 <= d <= hi + 1e-9, measured, want)


@rule("pilot", "the pilot holes are the makers' charts' pilot for the gauge, from the softwood's to the hardwood's, "
      "one under each clearance hole, on its axis", source=BLACKSMITH, needs=("pilot_hole", "clearance_hole"))
def pilot_rule(m, spec):
    lo, hi = spec.pilot_softwood.value, spec.pilot_hardwood.value
    want = (f"{mm_text(lo)} (softwood) to {mm_text(hi)} (hardwood) across, one under each clearance hole (within "
            f"{mm_text(_ON_AXIS)} of its axis)")
    d = _diameter(m, "pilot_hole")
    if isinstance(d, str):
        return Outcome(False, d, want)
    measured = f"{mm_text(d)} across"
    if d > hi + 1e-9:
        return Outcome(False, f"{measured}: over the hardwood's pilot, the thread bites too little", want)
    if d < lo - 1e-9:
        return Outcome(False, f"{measured}: under the softwood's pilot, the screw splits the wood", want)
    try:
        a = m.axis("pilot_hole")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return Outcome(False, f"{measured}, but the pilots have no one axis: {err.message}", want)
    holes = [xyz(p) for p in m.points("clearance_hole")]
    pilots = [xyz(p) for p in m.points("pilot_hole")]
    if len(pilots) != len(holes):
        return Outcome(False, f"{measured}, but {len(pilots)} pilots for {len(holes)} clearance holes: a screw with no "
                       "pilot, or a pilot with no screw", want)
    free = list(range(len(holes)))
    for i, p in enumerate(pilots, start=1):
        near = sorted(free, key=lambda k: in_plane_distance(p, holes[k], a))
        off = in_plane_distance(p, holes[near[0]], a)
        if off > _ON_AXIS + 1e-9:
            return Outcome(False, f"{measured}, but pilot {i} is {mm_text(off)} off the nearest free clearance hole's "
                           "axis: the screw cannot pass both", want)
        free.remove(near[0])
    return Outcome(True, measured, want)


@rule("embedment", "the clearance holes run through the carried piece to the holding piece, where the pilots start; "
      f"the pilots reach at least {EMBED_DIAMETERS} shank diameters into the holding piece, and the screw, its length "
      "less its run to the holding piece, reaches as far, its tip still inside", source=HANDBOOK_LATERAL,
      needs=("clearance_hole", "pilot_hole", "holding_piece"))
def embedment(m, spec):
    """Along the pilots' axis, from the carried piece into the holding piece (`_axis_of`). The holding piece's face
    under the screws is where the pilots enter it, so a carried piece set in a notch, rebate or housing (the holding
    piece's material standing beside it) measures true. The cause first: pilots outside the holding piece; clearance
    holes that end before the pilots begin (a blind hole, a gap between the pieces, or pilots drilled from the far
    face) or run on past where they begin; then too shallow a pilot, a screw too short, a screw through the far
    face."""
    need = spec.embed_min.value
    want = (f"at least {mm_text(need)} ({EMBED_DIAMETERS} x the {spec.name}'s {mm_text(spec.d.value)}) into the "
            f"holding piece, for the pilots and the {spec.length} screw, its tip inside")
    found = _axis_of(m)
    if isinstance(found, str):
        return Outcome(False, found, want)
    _, top, c, p, h = found
    if min(p[1], h[1]) - max(p[0], h[0]) <= 1e-9:
        return Outcome(False, "the pilot holes are not in the holding piece", want)
    face = max(p[0], h[0])
    if c[1] < face - _TOUCH:
        return Outcome(False, f"the clearance holes end {mm_text(face - c[1])} before the pilots begin: a blind "
                       "clearance hole or a gap between the pieces (the shank threads the carried piece, or the "
                       "joint never closes), or pilots drilled from the holding piece's far face", want)
    if c[1] > face + _TOUCH:
        return Outcome(False, f"the clearance holes run {mm_text(c[1] - face)} on past where the pilots begin: the "
                       "thread has nothing to bite there", want)
    depth = min(p[1], h[1]) - face
    reach = spec.length.value - (face - top)
    room = h[1] - face
    measured = (f"pilots {mm_text(depth)} deep, the screw reaching {mm_text(reach)} into the holding piece (through "
                f"{mm_text(c[1] - top)} of the carried piece)")
    if depth < need - 1e-9:
        return Outcome(False, f"{measured}: the pilots stop short", want)
    if reach < need - 1e-9:
        return Outcome(False, f"{measured}: the screw is too short, at least {mm_text(face - top + need)} long", want)
    if reach > room + 1e-9:
        return Outcome(False, f"{measured}: its tip comes {mm_text(reach - room)} out of the holding piece's far side "
                       f"({mm_text(room)} deep there)", want)
    return Outcome(True, measured, want)


@rule("countersink", "a countersunk head's clearance holes are countersunk from the seat: a cone in the head's own "
      f"band, {US_ANGLE_MIN.value:g} to {US_ANGLE_MAX} for a US flat head (a screw by its gauge, ASME B18.6.3's head), "
      f"{METRIC_ANGLE_MIN.value:g} to {METRIC_ANGLE_MAX} for a metric one (a screw by its diameter, ISO 15065's "
      "countersink), from the head's width to it plus the project's clearance allowance and "
      f"{CSK_MARGIN} (a metric head's up to ISO 15065's countersink, if wider), so the head sits flush; a pan head's "
      "seat is flat, with no cone", source=CSK_RULE,
      needs=("clearance_hole", "seat"))
def countersink_rule(m, spec):
    seats = m.countersinks("clearance_hole")
    if spec.head == "pan":
        want = "no cone: the pan head's flat underside bears on the flat seat"
        coned = [i for i, s in enumerate(seats, start=1) if s is not None]
        if coned:
            return Outcome(False, f"hole {coned[0]} is countersunk: the pan head bears on the cone's edge alone", want)
        return Outcome(True, "a flat seat round each hole", want)
    lo = spec.head_d.value
    hi = lo + project_allowance().value + spec.csk_margin.value
    if spec.csk_max is not None:  # a metric head: up to ISO 15065's own countersink, where that is wider
        hi = max(hi, spec.csk_max.value)
    head, a_lo, a_hi = spec.head_angle.value, spec.angle_min.value, spec.angle_max.value
    want = (f"a {a_lo:g} to {spec.angle_max} cone at each hole, opening on the seat, {mm_text(lo)} to {mm_text(hi)} "
            "across")
    if not seats:
        return Outcome(False, "no clearance holes", want)
    n, on = m.normal("seat"), xyz(m.center("seat"))
    fault = countersink_fault(seats, n, on, (a_lo, a_hi), (lo, hi), _FLUSH)
    if fault is None:
        return Outcome(True, countersinks_text(seats), want)
    i, why, angle, x = fault
    if why == "none":
        return Outcome(False, f"hole {i} has no cone: the head stands proud of the seat", want)
    if why == "angle":
        hint = ""
        if spec.d_given is None and spec.item in CATALOG.values() and abs(angle - METRIC_ANGLE.value) <= 1 + 1e-6:
            hint = f"; a metric screw? give its diameter: screw({ST[spec.gauge].removeprefix('ST')} * mm, ...)"
        return Outcome(False, f"hole {i}: a {angle:g}deg cone under the {head:g}deg head (cut it with "
                       f"spec.countersink()){hint}", want)
    if why == "off":
        return Outcome(False, f"hole {i}: its cone opens {mm_text(x)} off the seat (countersunk from the other "
                       "face?)", want)
    if why == "narrow":
        return Outcome(False, f"hole {i}: the cone is {mm_text(x)} across, the head sits proud", want)
    sunk = (x - lo) / 2 / math.tan(math.radians(angle / 2))
    return Outcome(False, f"hole {i}: the cone is {mm_text(x)} across, the head sinks {mm_text(sunk)} below the "
                   "seat", want)


# --- conventions ---------------------------------------------------------------------------------------------------

FLUSH_HEADS = Convention("flush", "On a carried or handled object every head is countersunk flush or a little below "
                         "the face (or a pan head kept off where hands slide), so nothing snags a hand or a load.",
                         FLUSH)
PILOT_ENDS = Convention("pilot-ends", "Every screw is turned into a lead hole, and every hole near an end or an edge "
                        f"is piloted: keep each screw at least {END_SIDES:g} x the carried piece's thickness from an "
                        f"end and {EDGE_SIDES:g} x it from an edge, or the wood splits.", HANDBOOK_LATERAL)
END_GRAIN = Convention("end-grain", "No screw holds by withdrawal from end grain alone: it holds about "
                       f"{END_GRAIN_SHARE:.0%} of side grain, erratically; let the load bear on wood, or put the "
                       "screws in shear, into side grain.", HANDBOOK_WITHDRAWAL)
NAMED = Convention("named", "The screws are named in the bill of materials (gauge, length, head, count) with the "
                   "pilot for the species, and their pull-out under the load is worked out where they hold in "
                   f"withdrawal: spec.withdrawal(G), the Wood Handbook's {WITHDRAWAL.value:g}G^2 D L newtons, with "
                   f"lead holes about {LEAD_SOFT:.0%} of the root in softwood, {LEAD_HARD:.0%} in hardwood.",
                   HANDBOOK_WITHDRAWAL)


# --- the spec ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class WoodScrewSpec(Spec):
    """A wood screw `name` (`#8`, or yours), gauge `gauge` (`d_given`: its diameter, when made from one), `length`
    long, its `head` countersunk (`head_angle`, its countersink's cone `angle_min` to `angle_max`; `head_d` across; a
    metric head's countersink up to `csk_max`) or pan:
    `d` its major diameter and `root_d` its thread's root; the clearance hole `shank` (up to `clear_margin` over, with
    the allowance), the countersink up to `csk_margin` over the head, the pilot `pilot_softwood` to `pilot_hardwood`,
    at least `embed_min` into the holding piece; withdrawal `withdrawal_coef` G^2 D L."""

    card: ClassVar[str] = "wood_screws"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("clearance_hole", "pattern", "the holes through the carried piece the screws pass"),
        Role("pilot_hole", "pattern", "the pilot holes in the holding piece, one under each clearance hole"),
        Role("holding_piece", "part", "the piece that holds the screws' points (an assembly's child)"),
        Role("seat", "face", "the carried piece's face the heads bear on", optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (clearance_rule, pilot_rule, embedment, countersink_rule)
    conventions: ClassVar[tuple[Convention, ...]] = (FLUSH_HEADS, PILOT_ENDS, END_GRAIN, NAMED)

    name: str
    gauge: int
    head: str
    length: Quantity
    iso: str | None
    item: WoodScrew
    d: Sourced
    d_given: Sourced | None
    root_d: Sourced
    head_d: Sourced
    head_h: Sourced
    head_angle: Sourced | None
    angle_min: Sourced | None
    angle_max: Sourced | None
    csk_max: Sourced | None
    shank: Sourced
    clear_margin: Sourced
    csk_margin: Sourced
    pilot_softwood: Sourced
    pilot_hardwood: Sourced
    embed_min: Sourced
    withdrawal_coef: Sourced

    @property
    def screw(self) -> WoodScrew:
        """The screw (`WOOD_8`, `WOOD_8_PAN`, ..., or yours): `clearance(spec.screw)` is the clearance hole."""
        return self.item

    def pilot(self, species: str = "softwood") -> Quantity:
        """The pilot hole for `species`, `"softwood"` or `"hardwood"` (the makers' straight-bit charts)."""
        if species not in ("softwood", "hardwood"):
            raise CardError(f"pilot({species!r}): the species is \"softwood\" or \"hardwood\"", code="unknown-spec")
        return plain(self.pilot_softwood if species == "softwood" else self.pilot_hardwood)

    def clearance_hole(self, allowance: Quantity | None = None) -> Quantity:
        """The clearance hole through the carried piece: `Holes(spec.clearance_hole(), at=...)`."""
        # the shank hole plus `allowance`, by default the build's `[fits] clearance` (as `clearance(spec.screw)`)
        return plain(self.shank) + (project_allowance() if allowance is None else allowance)

    def pilot_hole(self, carried: Quantity, species: str = "softwood") -> tuple[Quantity, Quantity]:
        """The pilot `(diameter, depth)` for a carried piece `carried` thick: `Holes(*spec.pilot_hole(t), at=...)`."""
        # the depth is how far the screw reaches into the holding piece: its length less the carried piece's
        # thickness (a flat head's length is overall, sunk flush; a pan head's under the head, on the seat); the
        # `embedment` rule checks it against `embed_min` and the holding piece's far face
        d = self.pilot(species)
        if not isinstance(carried, Quantity) or carried.dim != "length" or not (
                0 < carried.value < self.length.value):
            raise CardError(f"{self}.pilot_hole({carried!r}): the carried piece's thickness, a length more than 0 and "
                            f"no longer than the screw ({self.length})", code="unknown-spec")
        return d, Quantity(round(self.length.value - carried.value, 9), "length")

    def countersink(self, face, at: list | None = None, allowance: Quantity | None = None) -> Extrude:
        """The countersinks' cut into `face` (the seat) at each of `at`: `self.csk = spec.countersink(face, at=...)`."""
        # a cone of the head's own angle (`countersink_taper`), its mouth the head plus `allowance` (default the
        # build's `[fits] clearance`), down to the screw's diameter inside the clearance hole: the `countersink` rule's
        self._countersunk()
        places = at if at is not None else [(0 * mm, 0 * mm)]
        return Extrude(self.countersink_sketch(allowance).on(face).at_each(places), self.countersink_depth(allowance),
                       taper=self.countersink_taper, cut=True)

    def min_length(self, thickness: Quantity) -> Quantity:
        """The shortest screw through a carried piece `thickness` thick that still reaches `embed_min` into the
        holding piece."""
        return thickness + plain(self.embed_min)

    def withdrawal(self, specific_gravity: float, penetration: Quantity | None = None) -> Quantity:
        """The Wood Handbook's withdrawal load from side grain (equation 8-10a), `withdrawal_coef` G^2 D L newtons:
        G the holding wood's specific gravity (ovendry, at 12% moisture: the Handbook's table 5-3), L the thread's
        penetration (default `embed_min`). An ultimate load, before any factor of safety, for lead holes about 70% of
        the root in softwood and 90% in hardwood. The equation fits the gauges table 8-8 lists by length (1/2in: #1
        to #6, 3/4in: #2 to #11, 1in: #3 to #12, 1-1/2in: #5 to #14, 2in: #7 to #16, 2-1/2in: #9 to #18, 3in: #12 to
        #20); outside them the load is likely less."""
        if isinstance(specific_gravity, bool) or not isinstance(specific_gravity, (int, float)) or not (
                0 < specific_gravity < 1.5):
            raise CardError(f"withdrawal({specific_gravity!r}): the wood's specific gravity, a number like 0.42",
                            code="unknown-spec")
        length = plain(self.embed_min) if penetration is None else penetration
        p = self.withdrawal_coef.value * specific_gravity ** 2 * self.d.value * length.value
        return Quantity(round(p, 3), "force")

    def _countersunk(self) -> None:
        if self.head_angle is None:
            raise CardError(f"{self}: a pan head takes no countersink; its flat underside bears on a flat seat",
                            code="unknown-spec")

    @property
    def countersink_taper(self) -> Quantity:
        """The countersink cut's taper: half the head's angle (41deg for 82deg)."""
        self._countersunk()
        return plain(self.head_angle) / 2

    def countersink_sketch(self, allowance: Quantity | None = None) -> Sketch:
        """The countersink's mouth on the seat, the head's `head_d` plus `allowance` (default: the build's `[fits]
        clearance`): cut it `countersink_depth()` deep with `taper=spec.countersink_taper`. The `countersink` rule
        allows up to `csk_margin` over the head and the project's allowance."""
        self._countersunk()
        return countersink_mouth(self.head_d, project_allowance() if allowance is None else allowance)

    def countersink_depth(self, allowance: Quantity | None = None) -> Quantity:
        """How deep the countersink cut goes: until its cone narrows to the screw's diameter, inside the clearance
        hole, so the cone meets the hole's wall."""
        return countersink_depth(self.head_d, project_allowance() if allowance is None else allowance, self.d,
                                 self.countersink_taper)


def _gauge(size) -> tuple[int, Sourced | None]:
    """`(the gauge, the diameter given)` for `size`: a gauge, or a length within a gauge's major diameter."""
    if isinstance(size, Quantity) and size.dim == "length":
        for g in GAUGES:
            lo, hi = MAJOR[g]
            if lo.value - 1e-9 <= size.value <= hi.value + 1e-9:
                return g, sourced(Quantity(size.value, "length"), ISO_1478)
        return None, None
    if isinstance(size, bool):
        return None, None
    if isinstance(size, float) and size.is_integer():
        size = int(size)
    return (size, None) if isinstance(size, int) and size in GAUGES else (None, None)


def _own(item: WoodScrew, length: Quantity) -> WoodScrewSpec:
    """The spec of a `WoodScrew` of the author's own: its values as given, sourced to its `source`."""
    own = Source(item.source, item.name, "typical", url=item.url,
                 note=f"{item.name} is a WoodScrew of the author's own: its values as given, not the catalog's")
    flat = item.head == "countersunk"
    return WoodScrewSpec(f"{item.name} x {mm_text(length.value)}", name=item.name, gauge=item.gauge, head=item.head,
                 length=Quantity(length.value, "length"), iso=ST.get(item.gauge), item=item,
                 d=sourced(item.d, own), d_given=None, root_d=sourced(item.root_d, own),
                 head_d=sourced(item.head_d, own), head_h=sourced(item.head_h, own),
                 head_angle=sourced(item.head_angle, own) if flat else None,
                 angle_min=sourced(item.head_angle - CUTTER_TOL, CUTTER_TOL.source, typical=True) if flat else None,
                 angle_max=sourced(item.head_angle + CUTTER_TOL, CUTTER_TOL.source, typical=True) if flat else None,
                 csk_max=None, shank=sourced(item.clearances["normal"], own),
                 clear_margin=CLEAR_MARGIN, csk_margin=CSK_MARGIN, pilot_softwood=sourced(item.pilot_softwood, own),
                 pilot_hardwood=sourced(item.pilot_hardwood, own),
                 embed_min=sourced(EMBED_DIAMETERS * item.d, HANDBOOK_LATERAL), withdrawal_coef=WITHDRAWAL)


def screw(size: int | Quantity | WoodScrew = 8, length: Quantity = 1.25 * inch, head: str = "countersunk") -> WoodScrewSpec:
    """A wood screw: `size` the gauge (6, 8, 10 or 12) or its diameter (`4 * mm`: within #6's 3.33 to 3.61mm, #8's
    3.99 to 4.27, #10's 4.65 to 4.93 or #12's 5.31 to 5.59mm, ISO 1478's ST3.5 to ST5.5 among them), or a `WoodScrew`
    of your own (its head its own); `length` its length (a flat head's overall, a pan head's under the head); `head`
    "countersunk" or "pan"."""
    if not isinstance(length, Quantity) or length.dim != "length" or length.value <= 0:
        raise CardError(f"wood_screws.screw({size!r}, {length!r}): the length is a positive length, 1.25 * inch or "
                        "32 * mm", code="unknown-spec")
    if isinstance(size, WoodScrew) and size not in CATALOG.values():
        return _own(size, length)
    if isinstance(size, WoodScrew):  # a catalog screw: its gauge and head
        size, head = size.gauge, size.head
    gauge, given = _gauge(size)
    if gauge is None:
        raise CardError(f"wood_screws.screw({size!r}): a gauge, 6, 8, 10 or 12 (#8 is 8), a diameter within one's "
                        "major diameter: 3.33 to 3.61mm (#6, ST3.5), 3.99 to 4.27mm (#8, ST4.2, a 4mm screw), 4.65 "
                        "to 4.93mm (#10, ST4.8), 5.31 to 5.59mm (#12, ST5.5), or a WoodScrew of your own",
                        code="unknown-spec")
    if head not in ("countersunk", "pan"):
        raise CardError(f"wood_screws.screw: head is \"countersunk\" (a flat head) or \"pan\", got {head!r}",
                        code="unknown-spec")
    item = CATALOG[(gauge, head)]
    flat, metric = head == "countersunk", given is not None
    name = f"#{gauge}" if given is None else f"{mm_text(given.value)} (#{gauge})"
    d = sourced(item.d, HANDBOOK_SHANK)
    return WoodScrewSpec(f"{name} x {mm_text(length.value)} {head}", name=f"#{gauge}", gauge=gauge, head=head,
                 length=Quantity(length.value, "length"), iso=ST[gauge], item=item, d=d, d_given=given,
                 root_d=sourced(item.root_d, ROOT),
                 head_d=METRIC_HEAD[gauge] if flat and metric else sourced(item.head_d, AFT),
                 head_h=METRIC_HEAD_H[gauge] if flat and metric else sourced(item.head_h, AFT),
                 csk_max=METRIC_CSK_MAX[gauge] if flat and metric else None,
                 head_angle=(METRIC_ANGLE if metric else HEAD_ANGLE) if flat else None,
                 angle_min=(METRIC_ANGLE_MIN if metric else US_ANGLE_MIN) if flat else None,
                 angle_max=(METRIC_ANGLE_MAX if metric else US_ANGLE_MAX) if flat else None,
                 shank=sourced(item.clearances["normal"], SHANK, typical=True),
                 clear_margin=CLEAR_MARGIN, csk_margin=CSK_MARGIN,
                 pilot_softwood=sourced(item.pilot_softwood, BLACKSMITH),
                 pilot_hardwood=sourced(item.pilot_hardwood, BLACKSMITH),
                 embed_min=sourced(EMBED_DIAMETERS * d, HANDBOOK_LATERAL), withdrawal_coef=WITHDRAWAL)


EXAMPLES = (screw(6, 1 * inch), screw(8, 1.25 * inch), screw(10, 2 * inch), screw(12, 2.5 * inch),
            screw(8, 1.25 * inch, "pan"), screw(4 * mm, 40 * mm))
