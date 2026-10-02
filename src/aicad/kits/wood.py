"""The wood kit (spec §6, M2d Task 2): box and carcass joints between
boards, each recorded as core nodes only, a `meeting` and the `Cut`s it
makes, plus a rule that refuses a joint a woodworker would not cut
(`bad-joinery`, with the fix).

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
- a back panel: `rebate` on the back edge of the sides.

aicad checks only the geometry each rule names; glue, grain direction and
fixings are not checked.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.boolean import Cut, Meeting, RegionInfo, slab_count
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Quantity, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of

__all__ = ["butt", "dado", "dado_depth", "finger_joint", "groove", "groove_depth", "mitre", "rebate",
           "rebate_depth"]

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


def _not_a_corner(a: str, b: str, info: RegionInfo) -> str | None:
    if info.corner:
        return None
    how = "meet in a tee" if info.meet == "tee" else "do not meet at a corner (each board's rest on one side of " \
                                                       "the overlap, the two sides adjacent)"
    return f"meeting({a}, {b}) is not a corner: {a} and {b} {how}"


def _finger_rule(a: str, b: str, fingers: int | None):
    def rule(info: RegionInfo) -> str | None:
        if info.kind == "contact":
            return (f"{a} and {b} only touch: a finger joint needs the boards to overlap at the corner by each "
                    f"other's thickness; lengthen {a} by {_q(info.b_thickness)}")
        refused = _not_a_corner(a, b, info)
        if refused:
            return refused
        width, pitch = max(info.extents), min(info.extents)
        n = fingers if fingers is not None else slab_count(width, pitch, None, False)
        if n < 3:
            if fingers is not None:
                return f"fingers={fingers} is fewer than 3: a finger joint needs at least 3; use wood.rebate"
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
                    f"a rebate is a step on one edge")
        return None
    return rule


def _housing_rule(kind: str, a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        t, d = info.a_thickness, info.depth
        if info.kind == "contact":
            return (f"{a} and {b} only touch: a {kind} needs {b} to sit in {a} by the {kind}'s depth; overlap them "
                    f"by wood.{kind}_depth({_q(t)}) = {_q(t / 3)}")
        if d > t / 2 + _EPS:
            return (f"a {kind} deeper than half the {a} weakens it ({_q(d)} in {_q(t)}); typical is a third, "
                    f"{_q(t / 3)} in {_q(t)}")
        return None
    return rule


def _mitre_rule(a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        if info.kind == "contact":
            return (f"{a} and {b} only touch: a mitre needs the boards to overlap at the corner by each other's "
                    f"thickness; lengthen {a} by {_q(info.b_thickness)}")
        refused = _not_a_corner(a, b, info)
        if refused:
            return refused
        if abs(info.a_thickness - info.b_thickness) > _EPS:
            return (f"a mitre of {_q(info.a_thickness)} and {_q(info.b_thickness)} boards is not at 45deg: "
                    f"use wood.rebate")
        return None
    return rule


def _butt_rule(a: str, b: str):
    def rule(info: RegionInfo) -> str | None:
        if info.kind != "overlap":
            return None
        return (f"{a} and {b} overlap: a butt joint has them touch; shorten {a} by {_q(_shortening(info))}, or use "
                f"rebate or finger_joint")
    return rule


def _shortening(info: RegionInfo) -> float:
    """How far `a` reaches into `b`: the region's extent along an axis of
    `a` on which it lies at one end only (not across `along`, preferring
    one that is not `a`'s thickness); else its depth."""
    axes = "xyz"
    ends = [ax for ax in axes if ax != info.along[1]
            and (f"+{ax}" in info.a_faces) != (f"-{ax}" in info.a_faces)]
    if not ends:
        return info.depth
    best = [ax for ax in ends if abs(info.extents[axes.index(ax)] - info.depth) > _EPS] or ends
    return info.extents[axes.index(best[0])]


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
    overlap cut into an odd number of slabs along its length, about as wide
    as the thinner board is thick (`fingers=` overrides the count); `a`
    keeps the even slabs (both ends), `b` the odd ones. `clearance` grows
    every slab by that much on each face.

    When: a box corner cut on a table saw with a jig, the strongest easy
    corner (a large long-grain glue area); typical in solid wood and
    plywood. Size the boards so they overlap at the corner by each other's
    thickness.

    Refused (`bad-joinery`): boards that only touch; an overlap that is not
    a corner (a tee); fewer than 3 fingers (use `rebate`)."""
    source = caller_source()
    check_call("wood.finger_joint", a, b, reason, source)
    if fingers is not None and (isinstance(fingers, bool) or not isinstance(fingers, int) or fingers < 1):
        raise ModelError(f"wood.finger_joint() fingers={value_text(fingers)}: a whole number of at least 3",
                         code="bad-feature-args", source=source)
    gap = _clearance(clearance, "wood.finger_joint", source)
    m = Meeting(a, b, rule=_finger_rule(a.name, b.name, fingers))
    slabs = m.slabs(fingers, odd=fingers is None)
    cut_a = Cut(a, by=slabs[1::2], clearance=gap * mm)
    cut_b = Cut(b, by=slabs[0::2], clearance=gap * mm)
    return KitJoint("wood.finger_joint", reason, {"meeting": m, role_of(a): cut_a, role_of(b): cut_b}, source,
                    {"a": a.name, "b": b.name, "fingers": fingers, "clearance": gap * mm})


def rebate(a: Part, b: Part, *, reason: str | None = None) -> KitJoint:
    """A rebate (rabbet): a step along one edge of `a` that `b` sits in,
    cut where they overlap. Its depth across `a` is how far `b` reaches into
    it: size `b` with `wood.rebate_depth(t)` (half of `a`'s thickness;
    typical half to two thirds).

    When: a box corner made with hand tools or in plywood (glued, plus pins);
    the back panel of a carcass, in a rebate on the sides' back edges.

    Refused (`bad-joinery`): boards that only touch; a rebate deeper than
    2/3 of `a`'s thickness, or through it; an overlap that is not on two
    adjacent faces of `a` (a housing in its face is `wood.dado`)."""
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

    Refused (`bad-joinery`): boards that only touch; a dado deeper than half
    of `a`'s thickness."""
    source = caller_source()
    check_call("wood.dado", a, b, reason, source)
    m = Meeting(a, b, rule=_housing_rule("dado", a.name, b.name))
    return KitJoint("wood.dado", reason, {"meeting": m, role_of(a): Cut(a, by=m)}, source,
                    {"a": a.name, "b": b.name})


def groove(a: Part, b: Part, *, clearance: Quantity = 0 * mm, reason: str | None = None) -> KitJoint:
    """A groove in `a` (a wall) that `b` (a bottom, a panel, a sliding
    lid's tongue) sits in, cut where they overlap, grown by `clearance` on
    every face (a sliding lid: 0.1 to 0.25mm, so it does not jam). Size `b`
    to reach `wood.groove_depth(t)` into the wall (a third of it).

    When: a box bottom (6mm plywood, about 6mm up from the bottom edge, in
    all four walls, unglued); a sliding lid; a panel in a frame.

    Refused (`bad-joinery`): boards that only touch; a groove deeper than
    half of `a`'s thickness."""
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

    Refused (`bad-joinery`): boards that only touch; an overlap that is not
    a corner; boards of unequal thickness (not 45deg: use `rebate`)."""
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

    Refused (`bad-joinery`): boards that overlap."""
    source = caller_source()
    check_call("wood.butt", a, b, reason, source)
    m = Meeting(a, b, rule=_butt_rule(a.name, b.name))
    return KitJoint("wood.butt", reason, {"meeting": m}, source, {"a": a.name, "b": b.name})
