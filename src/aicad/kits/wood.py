"""The wood kit (spec §6, M2d Task 2): box and carcass joints between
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

Choosing a joint (rules of thumb, from docs/superpowers/research/
2026-10-01-construction-conventions.md, labelled typical):
- a box corner: `finger_joint` (table saw and a jig; the strongest easy
  corner, a large long-grain glue area) or `rebate` (hand tools, or
  plywood); `mitre` when end grain must not show; never a plain glued
  `butt` for a box corner;
- a fixed shelf in a side: `dado` (typical depth a third of the side,
  never more than half);
- a bottom or panel captured in its frame: `groove` (at most half the
  wall's thickness; a solid-wood panel floats in it);
- a back panel: `rebate` on the back edge of the sides;
- a hinged lid: `butt_hinge(back, lid)`: two butt hinges, each leaf in a
  mortise open through the back's outside face, set in one hinge length
  from each end, the knuckle behind the face on the joint line.

aicad checks only the geometry each rule names; glue, grain direction and
fixings are not checked. A rule reads a board's thickness as its smallest
own-box extent (`RegionInfo.a_thickness`) and a joint's depth along that
axis (`RegionInfo.depth`): a piece lower than it is thick (a 9mm rim of
12mm stock) is read across its height, so a rebate, dado or groove in it
can be refused as going through or too deep; cut such a piece with a
`Tool` and `Cut(...)`.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.core.boolean import Cut, Meeting, RegionInfo, odd_count
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Length, Quantity, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of

__all__ = ["ButtHinge", "butt", "butt_hinge", "dado", "dado_depth", "finger_joint", "groove", "groove_depth", "mitre",
           "rebate", "rebate_depth"]

_EPS = 1e-6  # mm: thicknesses and depths closer than this agree


def _q(value: float) -> str:
    """`9mm`, `4.5mm`."""
    return str(round(float(value), 6) * mm)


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

_AXES = "xyz"


def _axis(face: str) -> int:
    return _AXES.index(face[1])


def _opposite(faces) -> bool:
    return any(f"+{ax}" in faces and f"-{ax}" in faces for ax in _AXES)


def _deg(value: float) -> str:
    return f"{round(float(value), 6) + 0.0:g}deg"


def _area(value: float) -> str:
    return f"{round(float(value), 6) + 0.0:g}mm²"


def _square(a: str, b: str, info: RegionInfo) -> str | None:
    """Every joint of the kit is between boards square to each other."""
    if info.square:
        return None
    return (f"{a} and {b} meet at {_deg(info.angle)}; the wood kit's joints need a square corner: turn {b} to a "
            f"multiple of 90deg to {a}, or write the joint out with meeting() and Cut")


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


def _clearance(clearance: Quantity, call: str, source: str | None) -> float:
    value = to_mm(clearance, f"{call} clearance", source)
    if value < 0:
        raise ModelError(f"{call}() clearance={value_text(clearance)} is negative: a clearance is 0mm or more",
                         code="bad-feature-args", source=source)
    return value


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
