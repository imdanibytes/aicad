"""The wood kit (spec §6): box and carcass joints between
boards, each recorded as core nodes only, a `meeting` and the `Cut`s it
makes (and, for `butt_hinge`, the `ButtHinge` parts it places on the
meeting's `edge_frame` and cuts with), plus a rule that refuses a joint a
woodworker would not cut (`bad-joinery`, with the fix).

Assign a call in an Assembly's `build()`:

    self.fl = wood.finger_joint(self.front, self.left, reason="strong corner")

registers `fl_meeting`, `fl_front` and `fl_left`, as if written out.

Cuts cannot add material, so a joint is as deep as the boards overlap:
size the boards so they overlap by the joint's depth. `rebate_depth`,
`dado_depth` and `groove_depth` give the typical depths to size them with.

Choosing a joint (rules of thumb, from docs/sources/
2026-10-01-construction-conventions.md, labelled typical):
- a box corner: `finger_joint` (table saw and a jig; the strongest easy
  corner, a large long-grain glue area) or `rebate` (hand tools, or
  plywood); `mitre` when end grain must not show; `dovetail(tails, pins)`
  for a drawer or an heirloom box (the tails on the sides, half-blind at a
  drawer's front); never a plain glued `butt` for a box corner;
- a fixed shelf in a side: `dado` (typical depth a third of the side,
  never more than half);
- a bottom or panel captured in its frame: `groove` (at most half the
  wall's thickness; a solid-wood panel floats in it);
- a back panel: `rebate` on the back edge of the sides;
- a hinged lid: `butt_hinge(back, lid)`: two butt hinges, each leaf in a
  mortise open through the back's outside face, set in one hinge length
  from each end, the knuckle behind the face on the joint line;
- a rail into a leg (a table's apron, a frame's rail): `mortise_tenon(leg,
  rail)`: the tenon modelled on the rail's end, a third of its thickness,
  reaching into the leg; the leg's mortise is cut by it, 2mm deeper;
  `routed=True` for a router's round-ended mortise, `drawbore=` for a peg
  that pulls the shoulder tight, `through=True, wedged=True` for a wedged
  through tenon; `tenons_meet(j1, j2)` where two tenons meet in one leg.

Round two's joints (dovetails, a routed or drawbored mortise, wedges,
tenons that meet) are shapes sized from where the boards meet, which only
the kernel knows: the kit gives the meeting a maker (`Meeting.made`,
`Meeting.frame_at`), a plain function of the evaluated meeting's box that
returns the solids or a frame as tuples, and the kernel builds them. Each
maker reads the layout its joint's rule checked.

**Grain and movement** (the table example; `aicad.kits.wood.wood_rules`): a `wood`
part's grain runs along its `grain` axis (else its longest), sawn `sawn`;
`wood.seasonal(material, size)` is how far a size across the grain shrinks
and swells over the project's `[wood]` year, to size a slot or a gap with.
In `checks()`, `yield from wood.checks(self)` checks each glued joint for
glue across the grain (a glue line more than 100mm across one part's grain
and along the other's fails: the wood splits or the joint lets go) and each
tenon's grain (it must run along the tenon) and how far a glued tenon moves
across its glue line (over 1mm warns `wood-tenon-width`: twin tenons); and
`wood.movement_ok(top, held_by=[...], moves_with=[...])` moves the board
through its year, across its width and in its thickness, against every part
that holds it, each solid-wood holder moving too about its own fixed line
(`aicad.kits.wood.kernel.wood_checks`): a slot, a groove or a button's gap too short
fails, and so does a button whose tongue leaves its groove. A flatsawn board
cups (`wood-cup` over 1mm, unless a `wood.movement_ok` names it: held flat).

Each rule reads only the geometry it names; glue strength and fixings'
screws are not checked. A rule reads a board's thickness as its smallest
own-box extent (`RegionInfo.a_thickness`) and a joint's depth along that
axis (`RegionInfo.depth`): a piece lower than it is thick (a 9mm rim of
12mm stock) is read across its height, so a rebate, dado or groove in it
can be refused as going through or too deep; cut such a piece with a
`Tool` and `Cut(...)`.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

import dataclasses

from aicad.catalog import WoodScrew
from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Meeting, RegionInfo, odd_count
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.relations import RelationKind
from aicad.core.units import Length, Quantity, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits import Join, KitJoint, check_call, role_of
from aicad.core.boolean import opposite_faces as _opposite

__all__ = ["Button", "ButtHinge", "Movement", "Peg", "Wedge", "butt", "butt_hinge", "checks", "dado", "dado_depth",
           "dovetail", "finger_joint", "groove", "groove_depth", "mitre", "mortise_tenon", "movement_ok", "rebate",
           "rebate_depth", "seasonal", "tenons_meet"]


def _thickness(t: Quantity, what: str) -> Quantity:
    source = caller_source()
    value = to_mm(t, f"{what} thickness", source)
    if not value > 0:
        raise ModelError(f"{what}({value_text(t)}): a board's thickness is more than 0mm", code="bad-feature-args",
                         source=source)
    return require(t, "length", f"{what} thickness", source)


def rebate_depth(t: Quantity) -> Quantity:
    """The typical rebate depth in a board `t` thick: half of it (rules of
    thumb give a half to two thirds). Overlap the boards by this much."""
    return _thickness(t, "rebate_depth") / 2


def dado_depth(t: Quantity) -> Quantity:
    """The typical dado depth in a side `t` thick: a third (6mm in 18mm),
    never more than half."""
    return _thickness(t, "dado_depth") / 3


def groove_depth(t: Quantity) -> Quantity:
    """The typical groove depth in a wall `t` thick: a third, never more
    than half (a box bottom's groove)."""
    return _thickness(t, "groove_depth") / 3


# --- the rules (each returns the refusal, or None) ----------------------------------------------------


def _area(value: float) -> str:
    return f"{round(float(value), 6) + 0.0:g}mm²"


def _normal_axis(info: RegionInfo) -> int:
    """A contact's plane lies across this axis (its region's thinnest)."""
    return min(range(3), key=lambda i: info.extents[i])


def _corner_contact(joint: str, a: str, b: str, info: RegionInfo) -> str:
    """The refusal of a corner joint (finger joint, mitre) between boards
    that only touch: which board's end sits on the other's face, and how
    far to lengthen it (the other board's extent across the contact)."""
    lead = f"{a} and {b} only touch: a {joint} needs the boards to overlap at the corner by each other's thickness"
    a_end, b_end = not info.a_rest, not info.b_rest
    if a_end and b_end:
        return (f"{a} and {b} only touch, end to end: a {joint} joins two boards at a corner; turn {b} 90deg to "
                f"{a}, so one board's end overlaps the other by its thickness")
    if not a_end and not b_end:
        return f"{lead}; move them so one board's end overlaps the other by its thickness"
    end, face, face_rest = (a, b, info.b_rest) if a_end else (b, a, info.a_rest)
    if _opposite(face_rest):
        return (f"{end}'s end sits in the middle of {face}'s face (a tee): a {joint} joins two boards at a corner; "
                f"move {end} to {face}'s end, or use wood.dado")
    amount = (info.b_extents if a_end else info.a_extents)[_normal_axis(info)]
    return f"{lead}; lengthen {end} by {_q(amount)}"


def _not_a_corner(joint: str, a: str, b: str, info: RegionInfo) -> str | None:
    """None for an overlap at a corner (each board's rest beyond one face of
    the overlap, the two faces adjacent); else what is wrong, and the fix."""
    if info.corner:
        return None
    head = f"meeting({a}, {b}) is not a corner"
    ra, rb = info.a_rest, info.b_rest
    if _opposite(ra) or _opposite(rb):
        inside, through = (b, a) if _opposite(ra) else (a, b)
        return (f"{head}: {a} and {b} meet in a tee; a {joint} joins two boards at a corner: move {inside} to "
                f"{through}'s end, or use wood.dado")
    if not ra or not rb:
        inside, other = (a, b) if not ra else (b, a)
        return (f"{head}: {inside} does not run past the overlap (it lies within {other}); move {inside} so its "
                f"end overlaps {other}'s end by {other}'s thickness")
    if len(ra) == 1 and len(rb) == 1 and ra[0][1] == rb[0][1]:
        how = "lie in line (a splice)" if ra[0] != rb[0] else "lie side by side"
        return f"{head}: {a} and {b} {how}; a {joint} joins two boards at a corner: turn {b} 90deg to {a}"
    for fa in ra:
        for fb in rb:
            if fa[1] == fb[1] and fa[0] != fb[0]:
                i = _axis(fa)
                short, over, full = (a, b, info.a_extents[i]) if len(ra) > 1 else (b, a, info.b_extents[i])
                return (f"{head}: {over} overlaps only {_q(info.extents[i])} of {short}'s {_q(full)} across the "
                        f"corner (a partial overlap); a {joint} needs the boards to overlap by each other's full "
                        f"thickness: move {over} so it covers all {_q(full)} of {short}")
    return (f"{head}: {a} runs past the overlap at {', '.join(ra)} and {b} at {', '.join(rb)} (in {a}'s axes), so "
            f"their heights or ends differ; a {joint} needs both boards to end level along the corner: make them the "
            f"same height and line up their ends")


def _edge_axis(info: RegionInfo) -> int:
    """A corner's edge: the axis neither rest's face lies across."""
    return 3 - _axis(info.a_rest[0]) - _axis(info.b_rest[0])


def _finger_rule(a: str, b: str, fingers: int | None):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "contact":
            return _corner_contact("finger joint", a, b, info)
        refused = _not_a_corner("finger joint", a, b, info)
        if refused:
            return refused
        if fingers is not None:
            if fingers < 3:
                return f"fingers={fingers} is fewer than 3: a finger joint needs at least 3; use wood.rebate"
            return None
        width, pitch = info.extents[_edge_axis(info)], min(info.extents)
        n = odd_count(width, pitch)  # the cut's count, before its floor of 3
        if n < 3:
            return f"a {_q(width)}-wide joint at {_q(pitch)} fingers gives {n}: use wood.rebate"
        return None
    return rule


def _side_faces(info: RegionInfo) -> list[str]:
    """The faces of `a`'s box the region lies on, leaving out the two the
    region runs between (those across `along`)."""
    axis = info.along[1]
    return [f for f in info.a_faces if f[1] != axis]


def _rebate_rule(a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "contact":
            return (f"{a} and {b} only touch: a rebate needs {b} to overlap {a} by the rebate's depth; overlap them "
                    f"by wood.rebate_depth({_q(info.a_thickness)}) = {_q(info.a_thickness / 2)}")
        t, d = info.a_thickness, info.depth
        if d >= t - _EPS:
            return (f"{b} goes through {a}'s {_q(t)} thickness: a rebate leaves material behind it; overlap by "
                    f"wood.rebate_depth({_q(t)}) = {_q(t / 2)}, or use wood.finger_joint")
        if d > 2 * t / 3 + _EPS:
            return (f"a rebate deeper than 2/3 of {a}'s thickness weakens it ({_q(d)} in {_q(t)}); typical is "
                    f"half, {_q(t / 2)} (wood.rebate_depth)")
        sides = _side_faces(info)
        if len(sides) == 1:
            return f"this is a housing in the face of {a}: use wood.dado"
        if len(sides) != 2 or sides[0][1] == sides[1][1]:
            return (f"the overlap is not along one edge of {a} (it lies on its faces {', '.join(info.a_faces)}): "
                    f"a rebate is a step on one edge; move {b} so it overlaps one edge of {a} only")
        return None
    return rule


def _housing_rule(kind: str, a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        t, d = info.a_thickness, info.depth
        if info.kind == "contact":
            return (f"{a} and {b} only touch: a {kind} needs {b} to sit in {a} by the {kind}'s depth; overlap them "
                    f"by wood.{kind}_depth({_q(t)}) = {_q(t / 3)}")
        if d > t / 2 + _EPS:
            return (f"a {kind} deeper than half the {a} weakens it ({_q(d)} in {_q(t)}); typical is a third, "
                    f"{_q(t / 3)} in {_q(t)}")
        sides = _side_faces(info)
        if kind == "dado" and len(sides) == 2 and sides[0][1] != sides[1][1]:
            return (f"{b} sits at the end of {a} (the overlap lies on its faces {', '.join(sides)}), not in its "
                    f"face: a housing at the end is a rebate; use wood.rebate, or move {b} in from {a}'s end")
        return None
    return rule


def _mitre_rule(a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "contact":
            return _corner_contact("mitre", a, b, info)
        refused = _not_a_corner("mitre", a, b, info)
        if refused:
            return refused
        # The cross-section across the corner edge: along b's rest it spans a's width, along a's rest b's.
        wa, wb = info.extents[_axis(info.b_rest[0])], info.extents[_axis(info.a_rest[0])]
        if abs(wa - wb) > _EPS:
            word = "thickness" if (abs(wa - info.a_thickness) <= _EPS and abs(wb - info.b_thickness) <= _EPS) \
                else "width"
            return (f"a mitre of {a} {_q(wa)} and {b} {_q(wb)} across the corner is not at 45deg: make both "
                    f"members the same {word}, or use a different joint (wood.rebate)")
        return None
    return rule


_BUTT_SHARE = 0.5  # typical: an end bears on the other board over at least half its area


def _butt_rule(a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "overlap":
            shorter = _shortening(info, a, b)
            fix = (f"shorten {shorter[0]} by {_q(shorter[1])}" if shorter is not None
                   else "move them apart until they only touch")
            return f"{a} and {b} overlap: a butt joint has them touch; {fix}, or use rebate or finger_joint"
        n = _normal_axis(info)
        a_face = math.prod(e for i, e in enumerate(info.a_extents) if i != n)
        b_face = math.prod(e for i, e in enumerate(info.b_extents) if i != n)
        end, other, face = (a, b, a_face) if a_face <= b_face else (b, a, b_face)
        if info.area < _BUTT_SHARE * face - _EPS:
            return (f"{a} and {b} touch over {_area(info.area)}, {round(100 * info.area / face):g}% of {end}'s end "
                    f"({_area(face)}): a butt joint needs the end to bear on the other board over at least half its "
                    f"area (typical); move {end} so its end sits on {other}")
        return None
    return rule


def _shortening(info: RegionInfo, a: str, b: str) -> tuple[str, float] | None:
    """`(board, by)`: shortening which board by how much makes the two only
    touch. A board whose rest runs past the overlap on one side only has its
    end in it: shorten it by the overlap's extent along that side's axis
    (`a` first). None when neither does."""
    for name, rest in ((a, info.a_rest), (b, info.b_rest)):
        if len(rest) == 1:
            return name, info.extents[_axis(rest[0])]
    return None


# --- the joints ------------------------------------------------------------------------------------------


def finger_joint(a: Part, b: Part, *, fingers: int | None = None, clearance: Quantity = 0 * mm,
                 reason: str | None = None) -> KitJoint:
    """A finger (box) joint at the corner where `a` and `b` overlap: the
    overlap cut into an odd number of slabs along the corner's edge
    (`slabs(along="edge")`), about as wide as the thinner board is thick
    (`fingers=` overrides the count); `a` keeps the even slabs (both ends),
    `b` the odd ones.

    `clearance` is the gap on each flank, between a finger and the side of
    its socket: each board's cut grows its slabs by half of it on every
    face, so the two halves add up to `clearance` per flank (and leave
    half of it at the bottom of each socket). A positive clearance only
    (cuts cannot add material).

    When: a box corner cut on a table saw with a jig, the strongest easy
    corner (a large long-grain glue area); typical in solid wood and
    plywood. Size the boards so they overlap at the corner by each other's
    thickness.

    Refused (`bad-joinery`): boards not square to each other; boards that
    only touch (lengthen the board whose end is at the corner by the
    other's thickness); an overlap that is not a corner (a tee, a splice,
    a partial overlap, heights that differ); fewer than 3 fingers along
    the corner's edge (the nearest odd count, as the cut counts them; use
    `rebate`)."""
    source = caller_source()
    check_call("wood.finger_joint", a, b, reason, source)
    if fingers is not None and (isinstance(fingers, bool) or not isinstance(fingers, int) or fingers < 1):
        raise ModelError(f"wood.finger_joint() fingers={value_text(fingers)}: a whole number of at least 3",
                         code="bad-feature-args", source=source)
    gap = _clearance(clearance, "wood.finger_joint", source)
    m = Meeting(a, b, rule=_finger_rule(a.name, b.name, fingers))
    slabs = m.slabs(fingers, along="edge", odd=fingers is None)
    cut_a = Cut(a, by=slabs[1::2], clearance=gap / 2 * mm)  # each flank of a finger and its socket: gap/2 + gap/2
    cut_b = Cut(b, by=slabs[0::2], clearance=gap / 2 * mm)
    return KitJoint("wood.finger_joint", reason, {"meeting": m, role_of(a): cut_a, role_of(b): cut_b}, source,
                    {"a": a.name, "b": b.name, "fingers": fingers, "clearance": gap * mm})


def rebate(a: Part, b: Part, *, reason: str | None = None) -> KitJoint:
    """A rebate (rabbet): a step along one edge of `a` that `b` sits in,
    cut where they overlap. Its depth across `a` is how far `b` reaches into
    it: size `b` with `wood.rebate_depth(t)` (half of `a`'s thickness;
    typical half to two thirds).

    Which board is which: `a` gets the step and keeps its length; `b` sits
    in it and is the one shortened, its end reaching `rebate_depth(t)` into
    `a`. In a rebated box of `t`-thick walls, the walls that are `a` run the
    full outside size and the others are shorter than it by
    `2 * (t - rebate_depth(t))` (by `t` at half depth). A carcass back is
    `wood.rebate(side, back)`: the side is stepped, the back reaches in.

    When: a box corner made with hand tools or in plywood (glued, plus pins);
    the back panel of a carcass, in a rebate on the sides' back edges.

    Refused (`bad-joinery`): boards not square to each other; boards that
    only touch; a rebate deeper than 2/3 of `a`'s thickness, or through
    it; an overlap that is not on two adjacent faces of `a` (a housing in
    its face is `wood.dado`)."""
    source = caller_source()
    check_call("wood.rebate", a, b, reason, source)
    m = Meeting(a, b, rule=_rebate_rule(a.name, b.name))
    return KitJoint("wood.rebate", reason, {"meeting": m, role_of(a): Cut(a, by=m)}, source,
                    {"a": a.name, "b": b.name})


def dado(a: Part, b: Part, *, reason: str | None = None) -> KitJoint:
    """A dado (housing): a channel across the face of `a` (a side) that `b`
    (a shelf) sits in, cut where they overlap. Size the shelf to reach
    `wood.dado_depth(t)` into the side (a third of its thickness, 6mm in
    18mm).

    When: a fixed shelf in a bookcase or cabinet side, the default; a
    plain butt with nails is not enough for a loaded shelf.

    Refused (`bad-joinery`): boards not square to each other; boards that
    only touch; a dado deeper than half of `a`'s thickness; a housing at
    `a`'s end (the overlap on two adjacent faces of `a`: a rebate)."""
    source = caller_source()
    check_call("wood.dado", a, b, reason, source)
    m = Meeting(a, b, rule=_housing_rule("dado", a.name, b.name))
    return KitJoint("wood.dado", reason, {"meeting": m, role_of(a): Cut(a, by=m)}, source,
                    {"a": a.name, "b": b.name})


def groove(a: Part, b: Part, *, clearance: Quantity = 0 * mm, reason: str | None = None) -> KitJoint:
    """A groove in `a` (a wall) that `b` (a bottom, a panel, a sliding
    lid's tongue) sits in, cut where they overlap, grown by `clearance` on
    every face: `clearance` is the gap on each face of the tongue, since
    only `a` is cut (a sliding lid: 0.1 to 0.25mm, so it does not jam). Size `b`
    to reach `wood.groove_depth(t)` into the wall (a third of it).

    When: a box bottom (6mm plywood, about 6mm up from the bottom edge, in
    all four walls, unglued); a sliding lid; a panel in a frame.

    Refused (`bad-joinery`): boards not square to each other; boards that
    only touch; a groove deeper than half of `a`'s thickness."""
    source = caller_source()
    check_call("wood.groove", a, b, reason, source)
    gap = _clearance(clearance, "wood.groove", source)
    m = Meeting(a, b, rule=_housing_rule("groove", a.name, b.name))
    return KitJoint("wood.groove", reason, {"meeting": m, role_of(a): Cut(a, by=m, clearance=gap * mm)}, source,
                    {"a": a.name, "b": b.name, "clearance": gap * mm})


def mitre(a: Part, b: Part, *, reason: str | None = None) -> KitJoint:
    """A mitre at the corner where `a` and `b` overlap: the overlap split on
    its diagonal, each board keeping the half next to itself, so each end
    is a 45deg face. Size the boards to overlap by each other's thickness.

    When: a show piece where end grain must not show, or a picture frame;
    plain, it is weak (end grain to end grain): add splines or keys. In
    veneered plywood a slightly-off mitre shows the core.

    Refused (`bad-joinery`): boards not square to each other; boards that
    only touch; an overlap that is not a corner; members unequal across
    the corner, measured on the cross-section square to the corner's edge
    (the boards' thicknesses in a box corner, the members' widths in a
    flat picture frame): not 45deg, use `rebate` or make them equal."""
    source = caller_source()
    check_call("wood.mitre", a, b, reason, source)
    m = Meeting(a, b, rule=_mitre_rule(a.name, b.name))
    return KitJoint("wood.mitre", reason, {"meeting": m, role_of(a): Cut(a, by=m.half(toward=b)),
                                           role_of(b): Cut(b, by=m.half(toward=a))}, source,
                    {"a": a.name, "b": b.name})


def butt(a: Part, b: Part, *, reason: str | None = None) -> KitJoint:
    """A butt joint: `a` and `b` touch, nothing is cut. It records the
    choice, so the tree and inspect name it (a meeting only).

    When: a frame with dowels or screws, or where the joint is hidden and
    unloaded; never a plain glued butt for a box corner (end grain does not
    glue) or a loaded shelf.

    Refused (`bad-joinery`): boards not square to each other; boards that
    overlap (shorten the board whose end is in the overlap); a contact
    over less than half of the smaller face on the contact plane (the
    end's; typical: an end bears on the other board over at least half
    its area)."""
    source = caller_source()
    check_call("wood.butt", a, b, reason, source)
    m = Meeting(a, b, rule=_butt_rule(a.name, b.name))
    return KitJoint("wood.butt", reason, {"meeting": m}, source, {"a": a.name, "b": b.name})


# --- hinges (round 2 revisions) ---------------------------------------------------------------------------


class ButtHinge(Part):
    """A butt hinge, closed, as a simple envelope: its two leaves (one box,
    `thickness` each side of the joint line) and its knuckle (a cylinder of
    diameter `knuckle`, the pin inside it). Bought in: `process = "none"`,
    steel. In its own axes: +x along the knuckle, +y from the back's leaf
    toward the lid's, +z out of the back's outside face; the origin on the
    joint line, at that face. Each leaf runs from the knuckle's centre (z =
    r) in to z = r - `leaf`, so `leaf` is its width from the knuckle's
    centre and its mortise runs `leaf - r` into the edge; the knuckle's axis
    lies r behind the face (y 0, z r), so the knuckle touches the face and
    the lid turns clear of the back. `wood.butt_hinge` places it."""

    process = "none"
    material = "steel"
    length: Length = 50 * mm
    leaf: Length = 12 * mm  # each leaf's width, from the knuckle's centre
    thickness: Length = 1.5 * mm  # each leaf's thickness: its mortise's depth
    knuckle: Length = 4 * mm  # the knuckle's diameter

    def build(self):
        r = self.knuckle / 2
        self.leaves = Box(self.length, 2 * self.thickness, self.leaf).on(self.origin, lift=r - self.leaf)
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, r), normal="+x")
        self.barrel = Cylinder(r, self.length).on(self.axis)


def _hinge_rule(back: str, lid: str, leaf: float):
    def rule(info: RegionInfo) -> str | None:
        refused = _square(back, lid, info)
        if refused:
            return refused
        if info.kind == "overlap":
            n = _normal_axis(info)
            return (f"{lid} overlaps {back} by {_q(info.extents[n])}: a hinged lid rests on the back's top edge; "
                    f"move {lid} so its underside sits on {back}'s top edge")
        n = _normal_axis(info)
        t = min(range(3), key=lambda i: (info.a_extents[i], i))
        faces = [f for f in info.a_faces if f[1] == _AXES[n]]
        if n == t or len(faces) != 1:
            return (f"{lid} rests on {back}'s face, not its top edge: a butt hinge's leaves go in the back's top "
                    f"edge and the lid's underside; stand {back} up and rest {lid} on its top edge")
        if faces[0] != info.up:
            where = f"its {faces[0]} edge" if not info.up else f"its {faces[0]} edge, not its top ({info.up})"
            return (f"{lid} is not on {back}'s top edge ({lid} meets {where}): a hinged lid rests on the back's "
                    f"top edge; put {lid} on top of {back}")
        width = info.a_extents[t]
        if leaf > width + _EPS:
            return (f"a {_q(leaf)} leaf is wider than {back}'s {_q(width)} edge: its mortise would run through "
                    f"the edge; use a narrower hinge (leaf={_q(width)} or less), or a thicker back")
        out = [s for s in "+-" if f"{s}{_AXES[t]}" not in info.b_rest]
        if len(out) != 1 or abs(info.extents[t] - width) > _EPS:
            return (f"{lid} is not flush with {back}'s outside face: a butt hinge's knuckle sits just behind "
                    f"that face on the joint line, and {lid}'s back edge must end there; move {lid} so its back "
                    f"edge is flush with {back}'s outside face and it covers the whole {_q(width)} edge")
        return None
    return rule


def butt_hinge(back: Part, lid: Part, *, length: Quantity = 50 * mm, leaf: Quantity = 12 * mm,
               thickness: Quantity = 1.5 * mm, knuckle: Quantity = 4 * mm, count: int = 2,
               inset: Quantity | None = None, reason: str | None = None) -> KitJoint:
    """Butt hinges between `back` (a box's back wall) and `lid` (resting on
    the back's top edge, its back edge flush with the back's outside face):
    `count` (2, or 3 with one in the middle) `ButtHinge`s placed on the
    meeting's edge frames (`meeting.edge_frame`), each set in `inset`
    (default: one hinge `length`) from its end of the edge, and both boards
    cut by them: each leaf in a mortise as deep as the leaf is `thickness`,
    in the back's top edge and the lid's underside, open through the back's
    outside face (on the knuckle's side), `leaf - knuckle / 2` deep into the
    edge; the knuckle's axis lies its radius behind the back's outside face
    on the joint line, so the lid turns clear of the back. Typical: a 50mm
    hinge with 12mm leaves (from the knuckle's centre), 1.5mm thick, a 4mm
    knuckle (a narrow butt hinge for a 12mm edge or more).

    Assigned (`self.h = wood.butt_hinge(self.back, self.lid)`), it registers
    `h_meeting`, `h_hinge_0` and `h_hinge_1` (the hinges, ordinary parts:
    `no_interference` and `aicad measure` see them), `h_back` and `h_lid`
    (the cuts, `Cut(self.back, by=[self.h_hinge_0, self.h_hinge_1])`).
    Measure a mortise: `aicad measure FILE "bbox(box.h_back.cut_by[h_hinge_0])"`
    reaches the back's outside face. Name the hinges, their screws and a
    lid stay in the bill of materials.

    Refused (`bad-joinery`): boards not square to each other; a lid that
    overlaps the back; a lid not on the back's top edge (on its face, or on
    another edge); a leaf wider than the back's edge; a lid not flush with
    the back's outside face (overhanging it, or short of it). Refused
    (`bad-feature-args`): a size that is not more than 0, a leaf no wider
    than the knuckle's radius, a count other than 2 or 3, a negative inset."""
    source = caller_source()
    check_call("wood.butt_hinge", back, lid, reason, source)
    sizes = {}
    for name, value in (("length", length), ("leaf", leaf), ("thickness", thickness), ("knuckle", knuckle)):
        sizes[name] = to_mm(value, f"wood.butt_hinge {name}", source)
        if not sizes[name] > 0:
            raise ModelError(f"wood.butt_hinge() {name}={value_text(value)}: a hinge's {name} is more than 0mm",
                             code="bad-feature-args", source=source)
    if sizes["leaf"] <= sizes["knuckle"] / 2:
        raise ModelError(f"wood.butt_hinge() leaf={value_text(leaf)} is no wider than the knuckle's radius "
                         f"({_q(sizes['knuckle'] / 2)}): a leaf runs from the knuckle's centre into its mortise; "
                         f"give a wider leaf", code="bad-feature-args", source=source)
    if isinstance(count, bool) or count not in (2, 3):
        raise ModelError(f"wood.butt_hinge() count={value_text(count)}: 2 hinges, or 3 (a tall door: one in the "
                         f"middle)", code="bad-feature-args", source=source)
    set_in = sizes["length"] if inset is None else to_mm(inset, "wood.butt_hinge inset", source)
    if set_in < 0:
        raise ModelError(f"wood.butt_hinge() inset={value_text(inset)} is negative: how far each hinge is set in "
                         f"from its end, 0mm or more", code="bad-feature-args", source=source)
    m = Meeting(back, lid, rule=_hinge_rule(back.name, lid.name, sizes["leaf"]))
    centre = (set_in + sizes["length"] / 2) * mm
    ends = (-1, 1) if count == 2 else (-1, 0, 1)
    hinges = [ButtHinge(**{k: v * mm for k, v in sizes.items()}).on(m.edge_frame(end, centre)) for end in ends]
    for hinge in hinges:  # recorded here, so its features point at this call's line
        hinge.record()
    nodes = {"meeting": m, **{f"hinge_{i}": h for i, h in enumerate(hinges)},
             role_of(back): lambda: Cut(back, by=hinges), role_of(lid): lambda: Cut(lid, by=hinges)}
    return KitJoint("wood.butt_hinge", reason, nodes, source,
                    {"a": back.name, "b": lid.name, **{k: v * mm for k, v in sizes.items()}, "count": count,
                     "inset": set_in * mm})


# --- the geometry a joint's made regions and frames read (round two) ----------------------------------------------
#
# A dovetail's tails, a routed mortise, a drawbore's holes: shapes sized from where the boards meet, which only the
# kernel knows. The kit hands the meeting a maker (`Meeting.made`, `Meeting.frame_at`): a plain function of the
# evaluated meeting's `RegionGeometry` (its box, in `a`'s own axes) that returns plain tuples, which the kernel
# builds. Each maker re-reads the layout its joint's rule checked, so the two never disagree.


def _boxed(info: RegionInfo) -> bool:
    """The region fills its box (both boards are boxes where they meet, square to each other)."""
    whole = math.prod(info.extents)
    return abs(info.volume - whole) <= 1e-6 * max(1.0, whole)


def _material(part: Part) -> str | None:
    """`part`'s material name under the active profile (its class's, else the project's), or None."""
    from aicad.process import material_of
    from aicad.profile import active_profile

    profile = active_profile()
    value = getattr(type(part), "material", None) if profile is None else material_of(part, profile,
                                                                                         strict=False).value
    return value if isinstance(value, str) else None


# --- dovetails (round two: table finding 2) ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class _Tails:
    """A dovetail's layout, in the tails board's own axes (mm): `ia` the axis the tails board runs along past the
    joint (`sa` the side it runs on), `ib` the pins board's, `k` the corner's edge; `run` the slope (1:run); `lap`
    what the pins board keeps over the tails' ends (0 through); `depth` the tails' length and `lean` how far each
    flank leans over it; `n` tails at `pitch`, each pin `pin` wide at its narrow end, half pins at both edges."""

    ia: int
    sa: float
    ib: int
    sb: float
    k: int
    run: float
    lap: float
    depth: float
    lean: float
    n: int
    pitch: float
    pin: float

    @property
    def tail(self) -> float:
        """A tail's widest, at the tails board's end."""
        return self.pitch - self.pin


def _dovetail_layout(info: RegionInfo, tails: Part, pins: str, count: int | None, run: float, half_blind: bool,
                     lap: float | None) -> "_Tails | str":
    """The layout of a dovetail at the corner `info` describes (the tails board `a`), or why it is refused."""
    from aicad.kits.wood import wood_rules as rules

    a = tails.name
    ia, ib = _axis(info.a_rest[0]), _axis(info.b_rest[0])
    k = 3 - ia - ib
    grain = _grain(tails, info.a_extents)
    if grain != ia:
        return (f"{a}'s grain runs along its {_AXES[grain]}, not toward the corner (its {_AXES[ia]}): its tails would "
                f"be short grain and break off; turn {a}'s grain toward the joint (grain = \"{_AXES[ia]}\"), or make "
                f"the other board the tails (wood.dovetail(tails, pins))")
    slow, shigh = rules.DOVETAIL_SLOPES
    if not slow - _EPS <= run <= shigh + _EPS:
        return (f"a dovetail slope of 1:{run:g} is outside 1:{slow:g} to 1:{shigh:g}: steeper, the tails' corners are "
                f"short grain and break off; shallower, the tails pull out like a finger joint's (typical 1:8 in a "
                f"hardwood, 1:6 in a softwood)")
    thick = info.extents[ia]  # the pins board's thickness: the tails' full length
    taken = 0.0
    if half_blind:
        taken = thick * rules.DOVETAIL_LAP if lap is None else lap
        most = rules.DOVETAIL_LAP_MAX * thick
        if taken < rules.DOVETAIL_LAP_MIN - _EPS or taken > most + _EPS:
            return (f"a {_q(taken)} lap on {pins}'s {_q(thick)}: a half-blind dovetail's lap is "
                    f"{_q(rules.DOVETAIL_LAP_MIN)} or more (thinner, it splits off) and at most half the pins board "
                    f"({_q(most)}, or the sockets are too shallow to hold); typical a quarter, {_q(thick / 4)}")
    depth = thick - taken
    lean = depth / run
    width, ratio = info.extents[k], rules.DOVETAIL_RATIO
    least = (1 + ratio) * rules.DOVETAIL_PIN_MIN + 2 * ratio * lean  # the narrowest pitch that leaves a pin its 3mm
    most_tails = int(math.floor(width / least + 1e-9))
    if most_tails < 1:
        return (f"a {_q(width)}-wide corner is too narrow for one tail between pins {_q(rules.DOVETAIL_PIN_MIN)} wide "
                f"at their narrow end (it needs {_q(least)}): use wood.finger_joint or wood.rebate")
    if count is None:
        n = max(1, min(most_tails, int(math.floor(width / (rules.DOVETAIL_PITCH * thick) + 0.5))))
    else:
        n = count
        if n > most_tails:
            pin = (width / n - 2 * ratio * lean) / (1 + ratio)
            return (f"{n} tails across {_q(width)} leave each pin {_q(max(pin, 0.0))} at its narrow end, under "
                    f"{_q(rules.DOVETAIL_PIN_MIN)} (no chisel cleans out a narrower socket): {most_tails} tails at "
                    f"most here, or leave count out")
    pitch = width / n
    pin = (pitch - 2 * ratio * lean) / (1 + ratio)
    return _Tails(ia, _sign(info.a_rest[0]), ib, _sign(info.b_rest[0]), k, run, taken, depth, lean, n, pitch, pin)


def _dovetail_rule(tails: Part, pins: Part, count: int | None, run: float, half_blind: bool, lap: float | None):
    a, b = tails.name, pins.name

    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "contact":
            return _corner_contact("dovetail", a, b, info)
        refused = _not_a_corner("dovetail", a, b, info)
        if refused:
            return refused
        if not _boxed(info):
            return (f"{a} and {b} are not boxes where they meet: wood.dovetail lays out square boards; write the "
                    f"joint out with meeting() and Cut")
        layout = _dovetail_layout(info, tails, b, count, run, half_blind, lap)
        return layout if isinstance(layout, str) else None
    return rule


def _ends(t: _Tails, lo, hi) -> tuple[float, float, float]:
    """`(end, start, base)` along `ia`: the tails board's end (the pins board's outer face), where the tails start
    (past the lap) and their baseline (the pins board's inner face)."""
    end = lo[t.ia] if t.sa > 0 else hi[t.ia]
    base = hi[t.ia] if t.sa > 0 else lo[t.ia]
    return end, end + t.sa * t.lap, base


def _tails_solids(t: _Tails, box, gap: float) -> list:
    """The tails (what the pins board loses): a trapezoid each in the tails board's face, widest at its end, through
    the tails board's thickness; each flank grown by half the clearance. A through dovetail's tails run on 1mm
    past both faces of the pins board (air), and past the pins board's end grain; a half-blind's start at its lap."""
    lo, hi = box
    end, start, base = _ends(t, lo, hi)
    out_ = end - t.sa if t.lap <= 0 else start  # a through tail runs on into the air past the pins board's face
    past = base + t.sa  # and past its inner face
    b0 = lo[t.ib] - 1.0 if t.sb > 0 else lo[t.ib]  # past the pins board's end grain, not into its length
    b1 = hi[t.ib] if t.sb > 0 else hi[t.ib] + 1.0
    out = []
    for i in range(t.n):
        c = lo[t.k] + (i + 0.5) * t.pitch
        h0 = t.tail / 2 + gap / 2  # at its start
        h1 = h0 - t.lean  # at its baseline
        pts = [(out_, c - h0), (out_, c + h0), (start, c + h0), (base, c + h1), (past, c + h1), (past, c - h1),
               (base, c - h1), (start, c - h0)]
        pts = [_p({t.ia: x, t.k: y, t.ib: b0}) for x, y in _dedupe(pts)]
        out.append(("prism", pts, _p({t.ia: 0.0, t.k: 0.0, t.ib: b1 - b0})))
    return out


def _pins_solids(t: _Tails, box, gap: float) -> list:
    """What the tails board loses: the pins (narrow at its end, half pins at the edges, each flank grown by half the
    clearance), run on 1mm past its end, its faces and its edges (air); and on a half-blind dovetail the lap, so the
    tails stop short of the pins board's face."""
    lo, hi = box
    end, start, base = _ends(t, lo, hi)
    out_ = end - t.sa
    b0, b1 = lo[t.ib] - 1.0, hi[t.ib] + 1.0
    out = []
    for j in range(t.n + 1):
        c = lo[t.k] + j * t.pitch
        h0 = t.pin / 2 + gap / 2
        h1 = h0 + t.lean
        pts = [(out_, c - h0), (out_, c + h0), (start, c + h0), (base, c + h1), (base, c - h1), (start, c - h0)]
        pts = [_p({t.ia: x, t.k: y, t.ib: b0}) for x, y in _dedupe(pts)]
        out.append(("prism", pts, _p({t.ia: 0.0, t.k: 0.0, t.ib: b1 - b0})))
    if t.lap > 0:
        a, b = sorted((out_, start))
        out.append(("box", _p({t.ia: a, t.k: lo[t.k] - 1.0, t.ib: b0}), _p({t.ia: b, t.k: hi[t.k] + 1.0, t.ib: b1})))
    return out


def _slope_run(slope, source: str | None) -> float | None:
    """A dovetail's `slope` as its run per unit rise: `8` (1:8), `"1:8"`, or `(1, 8)`; None for the default."""
    if slope is None:
        return None
    run = None
    if isinstance(slope, (int, float)) and not isinstance(slope, bool):
        run = float(slope)
    elif isinstance(slope, str) and slope.count(":") == 1:
        try:
            rise, over = (float(x) for x in slope.split(":"))
            run = over / rise if rise > 0 else None
        except ValueError:
            run = None
    elif isinstance(slope, (tuple, list)) and len(slope) == 2 and all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in slope) and slope[0] > 0:
        run = float(slope[1]) / float(slope[0])
    if run is None or not run > 0:
        raise ModelError(f"wood.dovetail() slope={value_text(slope)}: the tails' slope as rise:run, 8 or \"1:8\" or "
                         f"(1, 8) (typical 1:8 in a hardwood, 1:6 in a softwood)", code="bad-feature-args",
                         source=source)
    return run


def dovetail(tails: Part, pins: Part, *, count: int | None = None, slope=None, half_blind: bool = False,
             lap: Quantity | None = None, clearance: Quantity = 0 * mm, reason: str | None = None) -> KitJoint:
    """Dovetails at the corner where `tails` (a drawer's side) and `pins` (its front or back) overlap, like
    `finger_joint`: size the boards to overlap at the corner by each other's thickness. The tails are trapezoids in
    the tails board's face, widest at its end, through its thickness; the pins board is cut by the tails (its
    sockets) and the tails board by the pins between them, half pins at both edges, so the two fill the overlap.

    `slope`: the tails' flanks as rise:run (`8`, `"1:8"` or `(1, 8)`), default by the tails board's wood (1:8 in a
    hardwood, 1:6 in a softwood: `wood_rules.DOVETAIL_SLOPE`, typical). `count`: the tails, default from the width
    (about one per twice the pins board's thickness, as many as leave each pin 3mm at its narrow end); each tail is
    twice a pin's widest (`wood_rules.DOVETAIL_RATIO`; typical 1.5 to 2.5). `half_blind=True`: the pins board keeps
    a `lap` over the tails' ends (default a quarter of its thickness, typical), so they do not show on its face (a
    drawer front); the tails board is shortened by the lap. `clearance`: the gap on each flank, half cut from each
    board (cuts cannot add material).

    Assigned (`self.dt = wood.dovetail(self.side, self.front)`), it registers `dt_meeting`, `dt_side` (the tails
    board, cut by `dt_meeting.pins`) and `dt_front` (the pins board, cut by `dt_meeting.tails`). `wood.checks(self)`
    reads it as glued (long grain on the tails' cheeks).

    When: a drawer's corners (half-blind at its front, through at its back), a chest or a carcass corner in solid
    wood: the tails lock the front against the pull of the drawer.

    Refused (`bad-joinery`): boards not square to each other, only touching, or not at a corner (as `finger_joint`);
    a slope outside 1:5 to 1:9; a pin narrower than 3mm at its narrow end (too many tails, or a corner too narrow
    for one); a tails board whose grain does not run toward the joint (its tails would be short grain); a lap under
    3mm or over half the pins board. Refused (`bad-feature-args`): a count under 1, a slope that is not a ratio, a
    lap without `half_blind`, a negative clearance."""
    from aicad.kits.wood import wood_rules as rules

    source = caller_source()
    check_call("wood.dovetail", tails, pins, reason, source)
    if count is not None and (isinstance(count, bool) or not isinstance(count, int) or count < 1):
        raise ModelError(f"wood.dovetail() count={value_text(count)}: the number of tails, a whole number of at "
                         f"least 1", code="bad-feature-args", source=source)
    run = _slope_run(slope, source)
    if not isinstance(half_blind, bool):
        raise ModelError(f"wood.dovetail() half_blind={value_text(half_blind)}: True or False",
                         code="bad-feature-args", source=source)
    taken = None
    if lap is not None:
        if not half_blind:
            raise ModelError(f"wood.dovetail() lap={value_text(lap)}: a lap is what the pins board keeps over a "
                             f"half-blind dovetail's tails; pass half_blind=True, or leave lap out",
                             code="bad-feature-args", source=source)
        taken = to_mm(lap, "wood.dovetail lap", source)
    gap = _clearance(clearance, "wood.dovetail", source)
    if run is None:  # the default, by the tails board's wood, read now so the cut's key holds it
        run = rules.dovetail_slope(_material(tails))
    m = Meeting(tails, pins, rule=_dovetail_rule(tails, pins, count, run, half_blind, taken))
    key = f"count={count}, slope=1:{run:g}, half_blind={half_blind}, lap={taken}, clearance={gap:g}"

    def layout(g):
        return _dovetail_layout(g.info, tails, pins.name, count, run, half_blind, taken)

    def tails_of(g):
        t = layout(g)
        return t if isinstance(t, str) else _tails_solids(t, g.box, gap)

    def pins_of(g):
        t = layout(g)
        return t if isinstance(t, str) else _pins_solids(t, g.box, gap)

    nodes = {"meeting": m, role_of(tails): Cut(tails, by=m.made(pins_of, "pins", key)),
             role_of(pins): Cut(pins, by=m.made(tails_of, "tails", key))}
    return KitJoint("wood.dovetail", reason, nodes, source,
                    {"a": tails.name, "b": pins.name, "count": count, "slope": f"1:{run:g}", "half_blind": half_blind,
                     "lap": None if taken is None else taken * mm, "clearance": gap * mm})


# --- mortise and tenon (the table; round two: its depth, routed ends, drawbores, wedges) -----------------------------


# --- tenons that meet in one leg (round two: table finding 4) --------------------------------------------------------


# --- seasonal movement --------------------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Movement:
    """How far a size across the grain moves over the year (`seasonal`): `shrink` (from the moisture content it is
    made at to the driest season's) and `swell` (to the dampest's), each 0mm or more; `total` is both."""

    shrink: Quantity
    swell: Quantity

    @property
    def total(self) -> Quantity:
        return self.shrink + self.swell


def seasonal(material: str, size: Quantity, *, sawn: str = "flat", across: str = "width") -> Movement:
    """How far `size` (a width, or a distance from a board's fixed line) of `material`, sawn `sawn` ("flat",
    "quarter", "rift"), across its `"width"` or its `"thickness"`, shrinks and swells over the project's `[wood]` year
    (`aicad.kits.wood.wood_rules`: the Wood Handbook's coefficients and its sorption model). Size a slot, a groove or a gap with
    it in `build()`; `wood.movement_ok` checks the result as modelled.

        grow = wood.seasonal("white_oak", 330 * mm, sawn="quarter")   # a breadboard peg 330mm from the middle
        self.slot = Extrude(Sketch.slot(peg + grow.total, peg, along="v").on(...), cut=True)"""
    from aicad.kits.wood import wood_rules as rules
    from aicad.profile import active_profile

    source = caller_source()
    sp = rules.species(material) if isinstance(material, str) else None
    if sp is None:
        raise ModelError(f"wood.seasonal({value_text(material)}): no movement data for it; a wood of "
                         f"{', '.join(n for n in rules.species_names() if not rules.species(n).stable)}", code="bad-feature-args",
                         source=source)
    if sawn not in rules.SAWN or across not in ("width", "thickness"):
        raise ModelError(f"wood.seasonal() sawn={value_text(sawn)}, across={value_text(across)}: sawn is one of "
                         f"{', '.join(rules.SAWN)}, across \"width\" or \"thickness\"", code="bad-feature-args",
                         source=source)
    value = abs(to_mm(size, "wood.seasonal size", source))
    shrink, swell = rules.season(active_profile()).strains(rules.coefficient(sp, sawn, across))
    return Movement(value * shrink * mm, value * swell * mm)


# --- a tabletop button ---------------------------------------------------------------------------------------------


class Button(Part):
    """A tabletop button: a small block screwed to the top's underside, its tongue in a groove in the apron's inside
    face, so the top is held down but free to move across its grain. In its own axes: +x toward the apron (the
    tongue), the top's underside at z = 0, the body below it from x = 0 to `length` and z = -`height` to 0; the
    tongue runs `tongue` on past the body, `tongue_t` thick, its underside level with the body's. Set the groove's
    top a little above the tongue's (`height - tongue_t` below the top's underside, less a millimetre or two), so the
    screw pulls the top down onto the apron. Grain along x, through the tongue (`grain = "x"`). Wood
    (`process = "wood"`). Hardware spec §3: with a `screw` (a `WoodScrew`: `WOOD_8_PAN`) its shank hole runs up
    through the body's middle (x = `length` / 2, y = 0; `screw_at` gives it placed), the head on the body's underside
    (`screw_hole`); the
    top takes a pilot on that axis (`hole.pilot(screw, "hardwood")`), and the fab pack finds the screw, its length by
    rule C. The screw holds the button to the top; the tongue stays free in its groove."""

    process = "wood"
    grain = "x"
    length: Length = 30 * mm  # the body, along x
    width: Length = 30 * mm
    height: Length = 19 * mm  # the body's depth below the top's underside
    tongue: Length = 12 * mm  # past the body, along x
    tongue_t: Length = 5 * mm
    screw: WoodScrew = None  # its screw (hardware spec §3), or None: no screw hole

    def build(self):
        self.body = Box(self.length, self.width, self.height).at(self.length / 2, 0 * mm, -self.height)
        self.lip = Box(self.tongue, self.width, self.tongue_t).at(self.length + self.tongue / 2, 0 * mm, -self.height)
        if self.screw is not None:
            from aicad.core.features import Holes
            from aicad.core.xyz import xyz
            from aicad.hole import clearance

            self.screw_hole = Holes(clearance(self.screw), at=[xyz(x=self.length / 2, y=0 * mm)]
                                    ).through(self.body.bottom)

    @staticmethod
    def screw_at(pose, length: Quantity = 30 * mm) -> tuple[Quantity, Quantity]:
        """Where a button placed at `pose` (a `Pose`: x, y, turn) has its screw, in its assembly's x and y: its body's
        middle, `length` / 2 along its own x (the pilot's place in the part it is screwed to)."""
        u, v, _, turn = pose.mm()
        a = math.radians(turn)
        half = length.value / 2
        return (u + half * math.cos(a)) * mm, (v + half * math.sin(a)) * mm


# --- the checks ----------------------------------------------------------------------------------------------------

_GLUED = ("wood.finger_joint", "wood.rebate", "wood.dado", "wood.mitre", "wood.mortise_tenon", "wood.dovetail")


@dataclasses.dataclass(frozen=True)
class WoodJoint(Declaration):
    """One glued wood kit joint of the checking assembly (`aicad.kits.wood.kernel.wood_checks.run_joint`): its `call` name,
    `kind` (`"wood.mortise_tenon"` ...), its parts `a` and `b`, and its `meeting` node."""

    measured_by = Measured("aicad.kits.wood.kernel.wood_checks:run_joint")
    scope = "joint"

    call: str = ""
    kind: str = ""
    a: object = None
    b: object = None
    meeting: object = dataclasses.field(default=None, compare=False)
    # a mortise and tenon's: `(call name, rail, meeting)` of each other mortise and tenon into the same leg its check
    # reads its tenon against (the earlier ones, and any later one left unglued, so each pair is read once), and
    # whether `wood.tenons_meet` cut its tenon back (its length is then read from the rail as cut)
    others: tuple = dataclasses.field(default=(), compare=False)
    cut_back: bool = False
    args: dict = dataclasses.field(default_factory=dict, compare=False)  # the kit call's arguments

    def default_name(self) -> str:
        return f"wood {self.call}: {self.kind.split('.')[1].replace('_', ' ')} {self.a.name} / {self.b.name}"


@dataclasses.dataclass(frozen=True)
class WoodMovement(Declaration):
    """`wood.movement_ok` (`aicad.kits.wood.kernel.wood_checks.run_movement`): `board` moved through its year against `held_by`,
    `moves_with` carried with it; `fixed_at` the part on its fixed line across its width (None: its middle); `bite`
    (mm). Naming a board here holds it flat: its `wood-cup` warning is dropped."""

    measured_by = Measured("aicad.kits.wood.kernel.wood_checks:run_movement")
    scope = "joint"

    board: object = None
    held_by: tuple = ()
    moves_with: tuple = ()
    fixed_at: object = None
    bite: float = 3.0

    def default_name(self) -> str:
        return f"wood movement: {self.board.name}"

    def held_flat(self) -> tuple:
        """The board, held flat by what holds it (`Declaration.held_flat`)."""
        return (self.board,) if self.held_by else ()


def joints_of(assembly: Assembly) -> list:
    """`(call name, kind, a, b, meeting, glued)` of each glued wood kit call `assembly` recorded, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if call.call not in _GLUED or not call.args.get("glued", True):
            continue
        out.append((call.name, call.call, getattr(assembly, call.args["a"]), getattr(assembly, call.args["b"]),
                    getattr(assembly, f"{call.name}_meeting")))
    return out


def joins(assembly: Assembly) -> list:
    """Each glued joint's two parts (`Kit(joins=...)`)."""
    return [Join(a, b, "glued", for_good=True) for _, _, a, b, _ in joints_of(assembly)]


@declares(many=True)
def checks(assembly: Assembly) -> tuple:
    """A `WoodJoint` check for each glued wood kit joint `assembly` made (`finger_joint`, `rebate`, `dado`, `mitre`,
    `dovetail`, and `mortise_tenon` unless `glued=False`): no glue line wider than 100mm across one part's grain and
    along the other's (`aicad.kits.wood.wood_rules.CROSS_GRAIN`); a tenon's grain along the tenon, its length (read as cut where
    `wood.tenons_meet` cut it), and no other tenon in the same leg colliding with it or within 0.5mm of it
    (`wood_rules.TENON_GAP`: the fix is `wood.tenons_meet`); a dovetail's layout, named. In the assembly's `checks()`:
    `yield from wood.checks(self)`. An assembly with no glued wood joint (a hinged box) declares none."""
    source = caller_source()
    if not isinstance(assembly, Assembly) or isinstance(assembly, PartPattern):
        raise ModelError(f"wood.checks takes the assembly whose build() made the joints (self), got "
                         f"{value_text(assembly)}", code="bad-check-args", source=source)
    found = joints_of(assembly)
    if not found:  # a box of wooden parts held by hinges and screws: no glue line to check, none declared
        return ()
    calls = assembly.__dict__.get("_kit_calls", ())
    cut_back = set()
    for call in calls:
        if call.call == "wood.tenons_meet":
            cut_back |= {call.args["second"], call.args["first"]} if call.args["how"] == "mitre" else \
                {call.args["second"]}
    tenons = [(i, call) for i, call in enumerate(calls) if call.call == "wood.mortise_tenon"]
    out = []
    for name, kind, a, b, m in found:
        args = next(dict(c.args) for c in calls if c.name == name)
        others = ()
        if kind == "wood.mortise_tenon":
            mine = next(i for i, c in tenons if c.name == name)
            others = tuple((c.name, getattr(assembly, c.args["b"]), getattr(assembly, f"{c.name}_meeting"))
                           for i, c in tenons if c.args["a"] == a.name and c.name != name
                           and (i < mine or not c.args.get("glued", True)))
        out.append(WoodJoint(name, kind, a, b, m, others=others, cut_back=name in cut_back, args=args,
                             source=source))
    return tuple(out)


@declares
def movement_ok(board: Part, *, held_by, moves_with=(), fixed_at: Part | None = None, bite: Quantity = 3 * mm,
             name: str | None = None) -> WoodMovement:
    """A check that solid-wood `board` (a table top) can move through its year (`aicad.kits.wood.wood_rules`: the `[wood]`
    humidity range, its species and how it was sawn) against every part that holds it, `held_by` (the aprons, the
    breadboard ends, the pegs through its tongue), carrying `moves_with` (the buttons screwed to it):

    - across its width, about its fixed line (the middle of its width, or `fixed_at`'s middle: a centre peg), each
      slice of it (and each part carried, at its own place) is moved out by how far it swells there and in by how
      far it shrinks;
    - in its thickness (its thickness coefficient: a quartersawn board's tangential), from the face it rests on (a
      top on its aprons: lifted and dropped with them), else about its middle; a holder level with it (a breadboard
      on its tongue) rides on it there;
    - every holder and carried part that is solid wood (`process = "wood"`) moves too, the same season, across its
      own grain about its own fixed line: the middle of its glued wood kit joints (an apron: its tenons' middle),
      else of the other holders pinning it (a breadboard: its pegs), else its middle. A bought dowel holds its size.

    Nothing may run into a holder (a tongue in its groove, a top over a button's tongue); a carried part reaching
    into a holder (a button's tongue in its groove) must keep `bite` in it, where it enters, through the year. Each
    fixing that blocks it fails, with how far it must move and how far it can
    (`aicad.kits.wood.kernel.wood_checks.run_movement`). Naming the board here holds it flat: its `wood-cup` warning is
    dropped."""
    source = caller_source()
    if not isinstance(board, Part) or isinstance(board, PartPattern):
        raise ModelError(f"wood.movement_ok() board must be a part like self.top, got {value_text(board)}",
                         code="bad-check-args", source=source)
    held = tuple(held_by) if isinstance(held_by, (list, tuple)) else (held_by,)
    carried = tuple(moves_with) if isinstance(moves_with, (list, tuple)) else (moves_with,)
    for what, group in (("held_by", held), ("moves_with", carried)):
        for p in group:
            if not isinstance(p, (Part, PartPattern)) or p is board:
                raise ModelError(f"wood.movement_ok() {what} takes parts (or patterns) other than the board, got "
                                 f"{value_text(p)}", code="bad-check-args", source=source)
    if not held:
        raise ModelError("wood.movement_ok() held_by names no part: name what holds the board (its frame, its pegs)",
                         code="bad-check-args", source=source)
    if fixed_at is not None and not isinstance(fixed_at, Part):
        raise ModelError(f"wood.movement_ok() fixed_at is a part on the board's fixed line (a centre peg), got "
                         f"{value_text(fixed_at)}", code="bad-check-args", source=source)
    b = to_mm(bite, "wood.movement_ok bite", source)
    if b < 0:
        raise ModelError(f"wood.movement_ok() bite={value_text(bite)} is negative", code="bad-check-args", source=source)
    return WoodMovement(board, held, carried, fixed_at, b, name=name, source=source)


from .wood_common import _AXES, _EPS, _axis, _clearance, _dedupe, _grain, _p, _q, _sign, _square
from .wood_tenons import Peg, Wedge, mortise_tenon, tenons_meet  # noqa: F401  (the kit's names, kept in its modules)

from aicad.kits.wood.wood_process import PROCESSES  # noqa: E402 (its processes, declared beside it)
from aicad.kits.wood.wood_settings import SETTINGS  # noqa: E402 (its settings, declared beside it)
from aicad.kits.wood import wood_materials  # noqa: E402 (its materials, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/wood.kit`
KIT = register(Kit(
    name="wood", module=__name__, joins=("aicad.kits.wood:joins",),
    summary="solid-wood joinery: box and carcass joints, tenons, dovetails, grain and seasonal movement",
    processes=PROCESSES, settings=SETTINGS,
    # its checks' warnings (`kernel.wood_checks`): a tenon shorter than 5 times its thickness, a glued tenon moving
    # more than `wood_rules.GLUE_MOVE` across its glue line over the year
    warnings=("wood-tenon", "wood-tenon-width"),
    properties=wood_materials.PROPERTIES, materials=wood_materials.MATERIALS,
    # W1: what `mortise_tenon` relates its peg and wedges to the tenon as: each overlaps it by design, wholly
    # (`kernel.overlaps`: a kind with no zone of its own explains the whole of a pair's overlap)
    relation_kinds=(
        RelationKind("drawbored", "none", True, True, False,
                     "a drawbore peg driven through its tenon's offset hole: it pulls the tenon home, overlapping "
                     "it by the offset by design; joined, driven in", ("driven through", "pegged with")),
        RelationKind("wedged", "none", True, True, False,
                     "a wedge driven into its tenon's kerf: it spreads the tenon, overlapping it by design; joined, "
                     "driven in", ("driven into", "wedged with")))))
