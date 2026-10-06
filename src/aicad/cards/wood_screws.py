"""The `wood_screws` card: a wood screw joining a carried piece to the piece that holds its point, US gauges #6 to
#12 (ASME B18.6.1), or the same screw by its diameter (ISO 1478's ST3.5 to ST5.5 are those gauges' threads; a 4mm
screw is a #8's). One spec constructor, `screw(size, length, head)`:

- `size`: the gauge, 6, 8, 10 or 12, or the screw's diameter, `4 * mm` (any within the gauge's major diameter);
- `length`: the screw's length, a countersunk head's overall, a pan head's under the head (`1.25 * inch`);
- `head`: `"countersunk"` (a flat head) or `"pan"`.

    from aicad.cards import wood_screws
    spec = wood_screws.screw(8, 2 * inch)
    self.post = Post()                                # 38mm, holds the points: pilots 32mm deep
    self.side = Side().at(0 * mm, 0 * mm, 38 * mm)    # 19mm on it: clearance holes, countersunk
    self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                 holding_piece=self.post, seat=self.side.ports["top"])

The `clearance_hole`s pass the screw through the carried piece (`Holes(clearance(spec.screw), at=...)`); the
`pilot_hole`s, under them in the `holding_piece`, take its thread (`Holes(spec.pilot("softwood"), depth)`); the
optional `seat` is the carried piece's face the head bears on. Two parts, so an assembly follows the spec, binding the
children's ports and the holding piece itself.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/wood_screws.md`. ASME B18.6.1 is sold, not read: the screws' sizes come from AFT
Fasteners' and Engineers Edge's tables of it (the catalog's `WOOD_8` and the rest), the holes from the makers' drill
charts (Blacksmith Bolt's, Bolt Depot's), the embedment and the withdrawal load from the USDA Wood Handbook.

How the rules measure: the clearance and pilot holes' diameters are their walls' (`Measure.diameter`); each pilot
must lie on a clearance hole's axis (`Measure.points`, compared square to the pilots' axis). The embedment runs along
the pilots' axis (`Measure.axis`), turned to point from the carried piece into the holding piece: the pilot's depth in
the holding piece is the overlap of the pilots' and the holding piece's spans along it (`Measure.span`), the carried
piece's thickness from where the heads sit (a countersink's mouth, else the clearance holes' top: a counterbore's
floor) to where the holding piece starts, and the screw's reach into the holding piece its length less that thickness.
The countersinks are the cones the clearance holes open into
(`Measure.countersinks`), their mouths on the seat.
The allowance added to the clearance holes is the build's own (`[fits] clearance`, as `clearance()`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import plain
from aicad.cards._geometry import dot, in_plane_distance, mm_text, scale, sub, xyz
from aicad.catalog import (WOOD_6, WOOD_6_PAN, WOOD_8, WOOD_8_PAN, WOOD_10, WOOD_10_PAN, WOOD_12, WOOD_12_PAN,
                           WoodScrew)
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, inch, mm
from aicad.profile import active_profile

register_card(Card(
    name="wood_screws",
    title="Wood screws (US gauges #6 to #12, ASME B18.6.1; ISO 1478's ST3.5 to ST5.5 threads): holes and embedment",
    summary="A wood screw through a carried piece into the piece that holds its point: the shank (clearance) hole, "
            "the pilot for softwood and hardwood, the 82deg countersink for a flat head, at least 7 shank diameters "
            "into the holding piece (the Wood Handbook) with the tip inside it, and the withdrawal load; countersunk "
            "flush on a carried object, a pilot in every hole near an end, nothing pulled from end grain.",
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
             "sharp) and H; pan head B and K; basic diameter", "maker",
             url="https://www.aftfasteners.com/wood-screws-dimensions-mechanical-specs/", note=_B1861)
ASPEN = Source("Aspen Fasteners, #8 flat Phillips wood screw (ASME B18.6.1)", "82 degree countersink", "maker",
               url="https://www.aspenfasteners.com/8-x-1-1-8-wood-screws-flat-phillips-drive-steel-zinc-plated/")
FULLER_DIN = Source("Fuller Fasteners, DIN 7983 countersunk head tapping screws", "the 90deg countersunk head, ST3.5 "
                    "to ST5.5", "maker",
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
               note="Engineering ToolBox, WorkshopCalc and Popular Woodworking's charts all give the same holes")
DRILL_STEP = Source("the woodworker's drill set", "fractional drills in 1/64in steps", "typical",
                    note="a shank hole one drill size over the charts' still holds the head; past it the screw "
                         "wanders and a pan head's bearing shrinks")
_HANDBOOK_NOTE = ("the chapter's PDF could not be read here: its text through Engineers Edge's quotation and search "
                  "excerpts of the 2010 and 2021 editions (the 1999 edition's chapter 7 says the same); 1e's tool "
                  "tote reference takes 7 diameters from it too")
HANDBOOK_LATERAL = Source("USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-190), chapter 8, Fastenings",
                          "wood screws: lateral resistance (penetration into the member holding the point)", "standard",
                          url="https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr190/chapter_08.pdf",
                          note=_HANDBOOK_NOTE)
HANDBOOK_WITHDRAWAL = Source("USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-190), chapter 8, Fastenings",
                             "wood screws: withdrawal resistance, equation 8-10 (p = 108.25 G^2 D L, N and mm); end "
                             "grain about 75% of side grain", "standard",
                             url="https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr190/chapter_08.pdf",
                             note=_HANDBOOK_NOTE)
TIP = Source("the screw inside its holding piece", "a tip through the far face splits it and catches hands", "typical",
             note="1e's tool tote and sawhorse references: a #8 about 29mm into the second piece, a 50mm screw through "
                  "a 19mm side; the makers' length charts pick the length so")
FLUSH = Source("woodworkers' guides on countersinking", "Woodcraft (Sam Allen), Guide to Sizes of Screws; Popular "
               "Woodworking (Shanesy, 2013), pilot holes, clearance holes and countersinks", "typical",
               note="evals/tasks/fresh/tool_tote/reference.md: lead hole and countersink at each screw of a carried "
                    "tote")
ENDS = Source("NDS commentary C12.1.6.6 and This Old House, Drilling Pilot Holes", "prebored end distances for "
              "small screws as nails' (10D in tension, 5D in compression); pilots matter most near ends and edges",
              "typical", note="the NDS sets no end distance for screws under 1/4in; search excerpts of its commentary")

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
METRIC_ANGLE = sourced(90 * deg, FULLER_DIN)     # a metric countersunk head's
CLEAR_MARGIN = sourced(inch / 64, DRILL_STEP, typical=True)  # a shank hole may be one drill size over the charts'
EMBED_DIAMETERS = 7  # the Wood Handbook's penetration into the member holding the point, in shank diameters
WITHDRAWAL = sourced(Quantity(108.25, "stress"), HANDBOOK_WITHDRAWAL)  # p = 108.25 G^2 D L (15,700 G^2 D L in lb, in)

_ON_AXIS = 0.05  # mm: a pilot this close to a clearance hole's axis lies on it (holes drawn from one list of points)
_FLUSH = 0.01  # mm: a countersink's mouth this close to the seat's plane opens on it
_ANGLE = 1e-6  # deg: a cone's angle this close to a head's is it


def _allowance() -> Quantity:
    """The build's own clearance allowance (`[fits] clearance`), as `clearance()` adds it."""
    return active_profile().fits["clearance"]


def _q(x: float) -> Quantity:
    return Quantity(round(x, 6) + 0.0, "length")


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
    """`(axis, top, p, h)`: the pilots' axis turned to run from the clearance holes into the holding piece; where the
    screws' heads start along it (the clearance holes' top, or a countersink's mouth above it); the pilots' and the
    holding piece's spans along it, each `(lo, hi)` in mm. Or why there is none (a string)."""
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
    return a, min([c[0], *mouths]), p, h


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("clearance", "the clearance holes pass the screw's shank: at least the makers' charts' shank hole for its "
      f"gauge, at most that plus the project's clearance allowance and {CLEAR_MARGIN}", source=SHANK,
      needs=("clearance_hole",))
def clearance_rule(m, spec):
    lo = spec.shank.value
    hi = lo + _allowance().value + spec.clear_margin.value
    want = f"{mm_text(lo)} to {mm_text(hi)} (the #{spec.gauge}'s {mm_text(lo)} shank hole, {_allowance()} allowance)"
    d = _diameter(m, "clearance_hole")
    if isinstance(d, str):
        return Outcome(False, d, want)
    measured = mm_text(d)
    if d < spec.d.value - 1e-9:
        measured += f": under the screw's {mm_text(spec.d.value)}, the thread bites the carried piece and the joint " \
                    "never pulls tight"
    return Outcome(lo - 1e-9 <= d <= hi + 1e-9, measured, want)


@rule("pilot", "the pilot holes are the makers' charts' pilot for the gauge, from the softwood's to the hardwood's, "
      "each on a clearance hole's axis", source=BLACKSMITH, needs=("pilot_hole", "clearance_hole"))
def pilot_rule(m, spec):
    lo, hi = spec.pilot_softwood.value, spec.pilot_hardwood.value
    want = (f"{mm_text(lo)} (softwood) to {mm_text(hi)} (hardwood) across, each under a clearance hole (within "
            f"{mm_text(_ON_AXIS)} of its axis)")
    d = _diameter(m, "pilot_hole")
    if isinstance(d, str):
        return Outcome(False, d, want)
    measured = f"{mm_text(d)} across"
    if not lo - 1e-9 <= d <= hi + 1e-9:
        if d > spec.root_d.value + 1e-9:
            measured += f": over the thread's {mm_text(spec.root_d.value)} root, the thread barely bites"
        return Outcome(False, measured, want)
    try:
        a = m.axis("pilot_hole")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return Outcome(False, f"{measured}, but the pilots have no one axis: {err.message}", want)
    holes = [xyz(p) for p in m.points("clearance_hole")]
    for i, p in enumerate((xyz(p) for p in m.points("pilot_hole")), start=1):
        off = min((in_plane_distance(p, c, a) for c in holes), default=math.inf)
        if off > _ON_AXIS + 1e-9:
            where = "no clearance hole" if off == math.inf else f"{mm_text(off)} off the nearest clearance hole's axis"
            return Outcome(False, f"{measured}, but pilot {i} is {where}: the screw cannot pass both", want)
    return Outcome(True, measured, want)


@rule("embedment", f"the pilots reach at least {EMBED_DIAMETERS} shank diameters into the holding piece, and the "
      "screw, its length less the carried piece's thickness, reaches as far, its tip still inside the holding piece",
      source=HANDBOOK_LATERAL, needs=("clearance_hole", "pilot_hole", "holding_piece"))
def embedment(m, spec):
    """Along the pilots' axis, from the carried piece into the holding piece (`_axis_of`): where the holding piece
    starts under the clearance holes, the pilots' depth in it, the carried piece's thickness under the heads (from the
    clearance holes' top, or a countersink's mouth, to there) and the screw's reach (its length less that). The
    cause first: a pilot outside the holding piece, then too shallow a pilot, a screw too short, a screw through the
    far face."""
    need = spec.embed_min.value
    want = (f"at least {mm_text(need)} ({EMBED_DIAMETERS} x the #{spec.gauge}'s {mm_text(spec.d.value)}) into the "
            f"holding piece, for the pilots and the {spec.length} screw, its tip inside")
    found = _axis_of(m)
    if isinstance(found, str):
        return Outcome(False, found, want)
    _, top, p, h = found
    entry = max(p[0], h[0])
    depth = min(p[1], h[1]) - entry
    if depth <= 1e-9:
        return Outcome(False, "the pilot holes are not in the holding piece", want)
    thickness = entry - top
    reach = spec.length.value - thickness
    room = h[1] - entry
    measured = (f"pilots {mm_text(depth)} deep, the screw reaching {mm_text(reach)} into the holding piece (through "
                f"{mm_text(thickness)} of the carried piece)")
    if depth < need - 1e-9:
        return Outcome(False, f"{measured}: the pilots stop short", want)
    if reach < need - 1e-9:
        return Outcome(False, f"{measured}: the screw is too short, at least {mm_text(thickness + need)} long",
                       want)
    if reach > room + 1e-9:
        return Outcome(False, f"{measured}: its tip comes {mm_text(reach - room)} out of the holding piece's far side "
                       f"({mm_text(room)} deep there)", want)
    return Outcome(True, measured, want)


@rule("countersink", f"a countersunk head's clearance holes are countersunk from the seat: a cone of {HEAD_ANGLE} (a "
      f"US flat head's) or {METRIC_ANGLE} (a metric head's), at least the head across, so the head sits flush; a pan "
      "head's seat is flat, with no cone", source=AFT, needs=("clearance_hole", "seat"))
def countersink(m, spec):
    seats = m.countersinks("clearance_hole")
    if spec.head == "pan":
        want = "no cone: the pan head's flat underside bears on the flat seat"
        coned = [i for i, s in enumerate(seats, start=1) if s is not None]
        if coned:
            return Outcome(False, f"hole {coned[0]} is countersunk: the pan head bears on the cone's edge alone", want)
        return Outcome(True, "a flat seat round each hole", want)
    want = (f"a {spec.head_angle} or {spec.metric_angle} cone at each hole, opening on the seat, at least "
            f"{mm_text(spec.head_d.value)} across")
    if not seats:
        return Outcome(False, "no clearance holes", want)
    n, on = m.normal("seat"), xyz(m.center("seat"))
    found = []
    for i, seat in enumerate(seats, start=1):
        if seat is None:
            return Outcome(False, f"hole {i} has no cone: the head stands proud of the seat", want)
        angle, across = seat["angle"].value, seat["diameter"].value
        found.append(f"{angle:g}deg, {mm_text(across)} across")
        if not any(abs(angle - a.value) <= _ANGLE for a in (spec.head_angle, spec.metric_angle)):
            return Outcome(False, f"hole {i}: a {angle:g}deg cone (cut it with spec.countersink_taper)", want)
        behind = abs(dot(sub(xyz(seat["mouth"]), on), n))
        if behind > _FLUSH:
            return Outcome(False, f"hole {i}: its cone opens {mm_text(behind)} off the seat (countersunk from the "
                           "other face?)", want)
        if across < spec.head_d.value - 1e-6:
            return Outcome(False, f"hole {i}: the cone is {mm_text(across)} across, the head sits proud", want)
    return Outcome(True, "; ".join(found), want)


# --- conventions ---------------------------------------------------------------------------------------------------

FLUSH_HEADS = Convention("flush", "On a carried or handled object every head is countersunk flush or a little below "
                         "the face (or a pan head kept off where hands slide), so nothing snags a hand or a load.",
                         FLUSH)
PILOT_ENDS = Convention("pilot-ends", "Every hole near an end or an edge is piloted (and in hardwood every hole): "
                        "within about 10 shank diameters of an end the wood splits without one; keep screws at least "
                        "that far from an end in tension.", ENDS)
END_GRAIN = Convention("end-grain", "No screw holds by withdrawal from end grain alone: it holds about 75% of side "
                       "grain, erratically; let the load bear on wood, or put the screws in shear, into side grain.",
                       HANDBOOK_WITHDRAWAL)
NAMED = Convention("named", "The screws are named in the bill of materials (gauge, length, head, count) with the "
                   "pilot for the species, and their pull-out under the load is worked out where they hold in "
                   f"withdrawal: spec.withdrawal(G), the Wood Handbook's {WITHDRAWAL.value:g}G^2 D L newtons.",
                   HANDBOOK_WITHDRAWAL)


# --- the spec ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Screw(Spec):
    """A `gauge` wood screw (`d_given`: its diameter, when made from one), `length` long, its `head` countersunk
    (`head_angle`, `head_d` across) or pan: `d` its major diameter and `root_d` its thread's root; the clearance hole
    `shank` (up to `clear_margin` over, with the allowance), the pilot `pilot_softwood` to `pilot_hardwood`, at least
    `embed_min` into the holding piece; withdrawal `withdrawal_coef` G^2 D L."""

    card: ClassVar[str] = "wood_screws"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("clearance_hole", "pattern", "the holes through the carried piece the screws pass"),
        Role("pilot_hole", "pattern", "the pilot holes in the holding piece, under the clearance holes"),
        Role("holding_piece", "part", "the piece that holds the screws' points (an assembly's child)"),
        Role("seat", "face", "the carried piece's face the heads bear on", optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (clearance_rule, pilot_rule, embedment, countersink)
    conventions: ClassVar[tuple[Convention, ...]] = (FLUSH_HEADS, PILOT_ENDS, END_GRAIN, NAMED)

    gauge: int
    head: str
    length: Quantity
    iso: str
    d: Sourced
    d_given: Sourced | None
    root_d: Sourced
    head_d: Sourced
    head_h: Sourced
    head_angle: Sourced | None
    metric_angle: Sourced | None
    shank: Sourced
    clear_margin: Sourced
    pilot_softwood: Sourced
    pilot_hardwood: Sourced
    embed_min: Sourced
    withdrawal_coef: Sourced

    @property
    def screw(self) -> WoodScrew:
        """The catalog screw (`WOOD_8`, `WOOD_8_PAN`, ...): `clearance(spec.screw)` is the clearance hole."""
        return CATALOG[(self.gauge, self.head)]

    def pilot(self, species: str = "softwood") -> Quantity:
        """The pilot hole for `species`, `"softwood"` or `"hardwood"` (the makers' straight-bit charts)."""
        if species not in ("softwood", "hardwood"):
            raise CardError(f"pilot({species!r}): the species is \"softwood\" or \"hardwood\"", code="unknown-spec")
        return plain(self.pilot_softwood if species == "softwood" else self.pilot_hardwood)

    def min_length(self, thickness: Quantity) -> Quantity:
        """The shortest screw through a carried piece `thickness` thick that still reaches `embed_min` into the
        holding piece."""
        return thickness + plain(self.embed_min)

    def withdrawal(self, specific_gravity: float, penetration: Quantity | None = None) -> Quantity:
        """The Wood Handbook's withdrawal load from side grain, `withdrawal_coef` G^2 D L (newtons): G the holding
        wood's specific gravity (ovendry, at 12% moisture: the Handbook's table 5-3), L the thread's penetration
        (default `embed_min`). An ultimate load, before any factor of safety."""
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
        clearance`): cut it `countersink_depth()` deep with `taper=spec.countersink_taper`."""
        self._countersunk()
        a = _allowance() if allowance is None else allowance
        return Sketch.circle((plain(self.head_d) + a) / 2)

    def countersink_depth(self, allowance: Quantity | None = None) -> Quantity:
        """How deep the countersink cut goes: until its cone narrows to the screw's diameter, inside the clearance
        hole, so the cone meets the hole's wall."""
        a = _allowance() if allowance is None else allowance
        across = plain(self.head_d) + a - plain(self.d)
        return across / 2 / math.tan(math.radians(self.countersink_taper.value))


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


def screw(size: int | Quantity = 8, length: Quantity = 1.25 * inch, head: str = "countersunk") -> Screw:
    """A wood screw: `size` the gauge (6, 8, 10 or 12) or its diameter (`4 * mm`: within #6's 3.33 to 3.61mm, #8's
    3.99 to 4.27, #10's 4.65 to 4.93 or #12's 5.31 to 5.59mm, ISO 1478's ST3.5 to ST5.5 among them); `length` its
    length (a flat head's overall, a pan head's under the head); `head` "countersunk" or "pan"."""
    gauge, given = _gauge(size)
    if gauge is None:
        raise CardError(f"wood_screws.screw({size!r}): a gauge, 6, 8, 10 or 12 (#8 is 8), or a diameter within one's "
                        "major diameter: 3.33 to 3.61mm (#6, ST3.5), 3.99 to 4.27mm (#8, ST4.2, a 4mm screw), 4.65 "
                        "to 4.93mm (#10, ST4.8), 5.31 to 5.59mm (#12, ST5.5)", code="unknown-spec")
    if head not in ("countersunk", "pan"):
        raise CardError(f"wood_screws.screw: head is \"countersunk\" (a flat head) or \"pan\", got {head!r}",
                        code="unknown-spec")
    if not isinstance(length, Quantity) or length.dim != "length" or isinstance(length, bool) or length.value <= 0:
        raise CardError(f"wood_screws.screw({size!r}, {length!r}): the length is a positive length, 1.25 * inch or "
                        "32 * mm", code="unknown-spec")
    item = CATALOG[(gauge, head)]
    src_d = sourced(item.d, AFT)
    flat = head == "countersunk"
    name = f"#{gauge}" if given is None else f"{mm_text(given.value)} (#{gauge})"
    return Screw(f"{name} x {mm_text(length.value)} {head}", gauge=gauge, head=head,
                 length=Quantity(length.value, "length"), iso=ST[gauge], d=src_d, d_given=given,
                 root_d=sourced(item.root_d, ROOT), head_d=sourced(item.head_d, AFT),
                 head_h=sourced(item.head_h, AFT), head_angle=HEAD_ANGLE if flat else None,
                 metric_angle=METRIC_ANGLE if flat else None, shank=sourced(item.clearances["normal"], SHANK),
                 clear_margin=CLEAR_MARGIN, pilot_softwood=sourced(item.pilot_softwood, BLACKSMITH),
                 pilot_hardwood=sourced(item.pilot_hardwood, BLACKSMITH),
                 embed_min=sourced(EMBED_DIAMETERS * src_d, HANDBOOK_LATERAL), withdrawal_coef=WITHDRAWAL)


EXAMPLES = (screw(6, 1 * inch), screw(8, 1.25 * inch), screw(10, 2 * inch), screw(12, 2.5 * inch),
            screw(8, 1.25 * inch, "pan"), screw(4 * mm, 40 * mm))
