"""M2a Task 1 spike: prism and cut histories carry keyed face tags (spec
§3.4, §5.2, §10 M2a).

Every face here is found through `BRepPrimAPI_MakePrism`'s own history
(`FirstShape`, `LastShape`, `Generated(edge)`), then checked against the
geometry it must be, so a silently misnamed face fails loudly."""
import dataclasses
import math
from collections import Counter

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad.kernel.faces import (
    area, bounds, centroid, edges_of_keys, faces_of, is_planar, is_valid, plane_normal, solids_of, volume,
)
from aicad.kernel import nondestructive
from aicad.kernel.fingerprint import _face_description, _round, _round_all, _sort_key
from aicad.kernel.frames import WORLD, Frame
from aicad.kernel.ops import DERIVED_ROLES, cylinder, extrude, extrude_cut, fuse, holes
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face as _sketch_face
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag, between
from tests.helpers import counted

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def neg(a):
    return tuple(-c for c in a)


def one(ts, feature, role, key=None):
    return _resolve(ts, Tag(feature, role, key=key)).one().face


def _resolve(ts, tag):
    return resolve(ts.table, tag)


def assert_plane(face, normal, point_coord=None, axis=None):
    assert is_planar(face)
    assert plane_normal(face) == pytest.approx(normal, abs=1e-9)
    if point_coord is not None:
        assert centroid(face)[axis] == pytest.approx(point_coord, abs=1e-9)


def cylinder_axis(face):
    surface = BRepAdaptor_Surface(face)
    assert surface.GetType() == GeomAbs_Cylinder
    cyl = surface.Cylinder()
    loc, d = cyl.Location(), cyl.Axis().Direction()
    return (loc.X(), loc.Y(), loc.Z()), (d.X(), d.Y(), d.Z()), cyl.Radius()


def sketch_face(kind, dims, frame):
    """The sketch face with `primitive` cleared, so `extrude` sweeps it with
    `BRepPrimAPI_MakePrism` even for a rect or circle (which the DSL builds
    as the OCCT primitive since M2a Task 4): this spike tests the prism
    history."""
    return dataclasses.replace(_sketch_face(kind, dims, frame), primitive=None)


def rect_prism(feature="p", du=30, dv=20, depth=10, frame=WORLD, index=None):
    return extrude(feature, sketch_face("rect", {"du": du, "dv": dv}, frame), depth, index=index)


# --- add extrude: each sketch kind -------------------------------------------------------------


def test_rect_prism_roles():
    p = rect_prism()
    assert is_valid(p.shape) and volume(p.shape) == pytest.approx(6000)
    assert_plane(one(p, "p", "start"), neg(Z), 0, 2)
    assert_plane(one(p, "p", "end"), Z, 10, 2)
    assert_plane(one(p, "p", "side", "+u"), X, 15, 0)
    assert_plane(one(p, "p", "side", "-u"), neg(X), -15, 0)
    assert_plane(one(p, "p", "side", "+v"), Y, 10, 1)
    assert_plane(one(p, "p", "side", "-v"), neg(Y), -10, 1)
    # the 6 role faces cover the solid, each face with exactly one tag
    assert len(faces_of(p.shape)) == 6
    assert all(len(tags) == 1 for tags in p.table.faces.values())
    assert p.table.count(Tag("p", "side")) == 4


def test_circle_prism_roles():
    c = extrude("c", sketch_face("circle", {"r": 5}, WORLD), 10)
    assert volume(c.shape) == pytest.approx(math.pi * 25 * 10)
    assert_plane(one(c, "c", "start"), neg(Z), 0, 2)
    assert_plane(one(c, "c", "end"), Z, 10, 2)
    side = one(c, "c", "side")
    origin, axis, r = cylinder_axis(side)
    assert r == pytest.approx(5) and origin[:2] == pytest.approx((0, 0))
    assert Tag("c", "side") in c.table.all_tags()  # a circle's one side has no key
    assert len(faces_of(c.shape)) == 3


def test_slot_prism_roles():
    s = extrude("s", sketch_face("slot", {"length": 40, "width": 10}, WORLD), 10)
    assert volume(s.shape) == pytest.approx((30 * 10 + math.pi * 25) * 10)
    for key, u in (("+u", 15), ("-u", -15)):
        face = one(s, "s", "side", key)
        origin, axis, r = cylinder_axis(face)
        assert r == pytest.approx(5)
        assert origin[:2] == pytest.approx((u, 0), abs=1e-9)
        assert math.copysign(1, centroid(face)[0]) == math.copysign(1, u) and abs(centroid(face)[0]) > 15
    assert_plane(one(s, "s", "side", "+v"), Y, 5, 1)
    assert_plane(one(s, "s", "side", "-v"), neg(Y), -5, 1)
    assert len(faces_of(s.shape)) == 6


def hexagon(r=10.0):
    """Counterclockwise corners with edge 0 (corner 0 to 1) facing +u."""
    return [(r * math.cos(math.radians(-30 + 60 * i)), r * math.sin(math.radians(-30 + 60 * i))) for i in range(6)]


def test_polygon_prism_sides_face_their_edge_normals():
    h = extrude("h", sketch_face("polygon", {"points": hexagon()}, WORLD), 10)
    assert len(faces_of(h.shape)) == 8
    for i in range(6):
        angle = math.radians(60 * i)
        assert_plane(one(h, "h", "side", i), (math.cos(angle), math.sin(angle), 0.0))
    assert_plane(one(h, "h", "side", 0), X, 10 * math.cos(math.radians(30)), 0)


def test_d_shape_prism_roles():
    d = extrude("d", sketch_face("d_shape", {"d": 10, "across_flat": 8}, WORLD), 10)
    assert_plane(one(d, "d", "side", "flat"), Y, 3, 1)
    origin, axis, r = cylinder_axis(one(d, "d", "side", "arc"))
    assert r == pytest.approx(5) and origin[:2] == pytest.approx((0, 0), abs=1e-9)
    assert len(faces_of(d.shape)) == 4


def turned(deg, origin=(0.0, 0.0, 0.0)):
    a = math.radians(deg)
    return Frame(origin, (math.cos(a), math.sin(a), 0.0), (-math.sin(a), math.cos(a), 0.0), Z)


def test_turned_frame_turns_the_keyed_sides():
    p = rect_prism(frame=turned(30))
    a = math.radians(30)
    assert plane_normal(one(p, "p", "side", "+u")) == pytest.approx((math.cos(a), math.sin(a), 0), abs=1e-9)
    assert plane_normal(one(p, "p", "side", "+v")) == pytest.approx((-math.sin(a), math.cos(a), 0), abs=1e-9)


def test_a_sketch_on_a_tilted_frame_sweeps_along_its_n():
    frame = Frame((5.0, 0.0, 0.0), Y, Z, X)  # the plane x=5, n +x
    p = rect_prism(frame=frame, depth=4)
    assert_plane(one(p, "p", "start"), neg(X), 5, 0)
    assert_plane(one(p, "p", "end"), X, 9, 0)
    assert_plane(one(p, "p", "side", "+u"), Y, 15, 1)


# spec §5.2, "Frames of the M2 roles": (n, u, v) of each face's nominal frame
RECT_FRAMES = {
    ("start", None): (neg(Z), neg(X), Y),
    ("end", None): (Z, X, Y),
    ("side", "+u"): (X, Y, Z),
    ("side", "-u"): (neg(X), neg(Y), Z),
    ("side", "+v"): (Y, neg(X), Z),
    ("side", "-v"): (neg(Y), X, Z),
}


def test_add_face_frames_match_the_spec_table():
    p = rect_prism()
    for (role, key), (n, u, v) in RECT_FRAMES.items():
        frame = p.frames[Tag("p", role, key=key)]
        assert frame.n + frame.u + frame.v == pytest.approx(n + u + v, abs=1e-9), (role, key)
        assert frame.origin == pytest.approx(centroid(one(p, "p", role, key)), abs=1e-9)
    c = extrude("c", sketch_face("circle", {"r": 5}, WORLD), 10)
    assert c.frames[Tag("c", "start")].n == pytest.approx(neg(Z)) and c.frames[Tag("c", "start")].u == pytest.approx(neg(X))
    assert c.frames[Tag("c", "end")].n == pytest.approx(Z) and c.frames[Tag("c", "end")].u == pytest.approx(X)
    assert Tag("c", "side") not in c.frames  # curved: no frame


def test_extrude_carries_an_index_on_every_tag():
    p = rect_prism(index=2)
    assert all(t.index == 2 for t in p.table.all_tags())
    assert str(Tag("p", "side", key="+u", index=2)) in {str(t) for t in p.table.all_tags()}
    assert p.table.count(Tag("p", "end")) == 1  # a query without an index matches instance 2


def test_extrude_rejects_a_non_positive_depth():
    with pytest.raises(KernelOpError, match="depth=0mm") as exc:
        rect_prism(depth=0)
    assert exc.value.code == "feature-failed"


def test_extrude_roles_are_primitive_and_cut_roles_derived():
    assert "extrude" not in DERIVED_ROLES
    # start: a pocket's or hole's ceiling under an overhang (M2 decision, 2026-09-28)
    assert DERIVED_ROLES["extrude_cut"] == frozenset({"side", "end", "start"})
    assert DERIVED_ROLES["holes"] == frozenset({"wall", "bottom", "start", "seat", "pocket", "slot", "clamp", "teeth"})  # seat: a seated spec hole's (M6a); pocket, slot: a nut trap's (D1); clamp, teeth: a belt clamp's (G2b)


# --- cut extrude ------------------------------------------------------------------------------


def base_box():
    """30 x 20 x 10, centred on x and y: its top frame's origin is (0, 0, 10)."""
    return box("base", 30, 20, 10, at=(-15, -10, 0))


def top_frame(b, du=0.0, dv=0.0):
    f = b.frames[Tag("base", "top")]
    return Frame(f.point(du, dv), f.u, f.v, f.n)


def pocket(b, feature="pocket", depth=4, du=10, dv=6, at=(0.0, 0.0)):
    return extrude_cut(b, sketch_face("rect", {"du": du, "dv": dv}, top_frame(b, *at)), depth, feature)


def test_blind_cut_tags_walls_and_floor_from_the_tool():
    b = base_box()
    p = pocket(b)
    assert is_valid(p.shape) and len(solids_of(p.shape)) == 1
    assert volume(p.shape) == pytest.approx(6000 - 240)
    assert_plane(one(p, "pocket", "side", "+u"), neg(X), 5, 0)  # the wall faces into the pocket
    assert_plane(one(p, "pocket", "side", "-u"), X, -5, 0)
    assert_plane(one(p, "pocket", "side", "+v"), neg(Y), 3, 1)
    assert_plane(one(p, "pocket", "side", "-v"), Y, -3, 1)
    floor = one(p, "pocket", "end")
    assert_plane(floor, Z, 6, 2)
    assert area(floor) == pytest.approx(60)
    frame = p.frames[Tag("pocket", "end")]
    assert frame.origin == pytest.approx((0, 0, 6)) and frame.n + frame.u + frame.v == pytest.approx(Z + X + Y)
    assert not any(t.feature == "pocket" and t.role == "start" for t in p.table.all_tags())
    assert not any(t.feature == "pocket" and t.role == "side" for t in p.frames)  # walls: no nominal frame
    assert all(tags for tags in p.table.faces.values())
    assert_plane(one(p, "base", "top"), Z, 10, 2)
    assert area(one(p, "base", "top")) == pytest.approx(600 - 60)


def test_through_cut_has_walls_but_no_floor():
    b = base_box()
    p = extrude_cut(b, sketch_face("rect", {"du": 10, "dv": 6}, top_frame(b)), None, "slot")
    assert volume(p.shape) == pytest.approx(6000 - 600)
    assert p.table.is_known(Tag("slot", "end")) and p.table.count(Tag("slot", "end")) == 0
    assert p.table.count(Tag("slot", "side")) == 4
    assert_plane(one(p, "slot", "side", "+u"), neg(X), 5, 0)
    assert Tag("slot", "end") not in p.frames  # a through cut has no floor, so no floor frame
    assert not any(t.feature == "slot" and t.role == "start" for t in p.table.all_tags())


def test_cut_carries_the_index():
    b = base_box()
    p = extrude_cut(b, sketch_face("circle", {"r": 2}, top_frame(b)), 3, "pk", index=1)
    assert {t.index for t in p.table.all_tags() if t.feature == "pk"} == {1}
    assert p.frames[Tag("pk", "end", index=1)].origin == pytest.approx((0, 0, 7))


def test_floor_frame_survives_an_unrelated_pocket():
    b = base_box()
    first = pocket(b)
    frame = first.frames[Tag("pocket", "end")]
    second = pocket(first, "other", depth=2, du=4, dv=4, at=(10.0, 0.0))
    assert second.frames[Tag("pocket", "end")] == frame
    assert_plane(one(second, "pocket", "end"), Z, 6, 2)
    in_floor = Frame(frame.point(4.0, 0.0), frame.u, frame.v, frame.n)  # a pocket in the floor itself
    third = extrude_cut(second, sketch_face("rect", {"du": 2, "dv": 2}, in_floor), 1, "inside")
    assert third.frames[Tag("pocket", "end")] == frame
    assert area(one(third, "pocket", "end")) == pytest.approx(60 - 4)


def test_a_cut_that_misses_is_no_effect():
    b = base_box()
    far = Frame((100.0, 0.0, 10.0), X, Y, Z)
    with pytest.raises(KernelOpError) as exc:
        extrude_cut(b, sketch_face("rect", {"du": 2, "dv": 2}, far), 2, "miss")
    assert exc.value.code == "no-effect"


# --- fused hole tools ------------------------------------------------------------------------


def _lens(r, d):
    return 2 * r * r * math.acos(d / (2 * r)) - (d / 2) * math.sqrt(4 * r * r - d * d)


def test_overlapping_holes_fuse_into_one_tool():
    b = base_box()
    h = holes(b, top_frame(b), 3, [(0, 0), (4, 0)], "holes")
    assert is_valid(h.shape) and len(solids_of(h.shape)) == 1
    union = 2 * math.pi * 9 - _lens(3, 4)
    assert volume(h.shape) == pytest.approx(6000 - union * 10, rel=1e-6)
    base_faces = {k for tag in h.table.all_tags() if tag.feature == "base" for k in h.table.faces_with(tag)}
    walls = [k for k in h.table.faces if k not in base_faces]
    assert walls and all(Tag("holes", "wall") in h.table.faces[k] for k in walls)
    assert all(not is_planar(k.face) for k in walls)


def test_overlapping_blind_holes_share_a_tagged_bottom():
    b = base_box()
    h = holes(b, top_frame(b), 3, [(0, 0), (4, 0)], "holes", depth=4)
    assert is_valid(h.shape) and len(solids_of(h.shape)) == 1
    union = 2 * math.pi * 9 - _lens(3, 4)
    assert volume(h.shape) == pytest.approx(6000 - union * 4, rel=1e-6)
    bottoms = h.ref("holes", "bottom")
    assert len(bottoms) >= 1 and sum(area(k.face) for k in bottoms) == pytest.approx(union, rel=1e-6)


def test_separate_holes_are_unchanged_by_fusing():
    b = base_box()
    h = holes(b, top_frame(b), 1.5, [(-8, 0), (8, 0)], "holes")
    assert len(h.ref("holes", "wall")) == 2
    assert volume(h.shape) == pytest.approx(6000 - 2 * math.pi * 2.25 * 10, rel=1e-9)


# --- MakePrism rect vs MakeBox box: the same solid, faces and tags (roles renamed) ------------

BOX_TO_PRISM = {
    "top": ("end", None), "bottom": ("start", None), "right": ("side", "+u"), "left": ("side", "-u"),
    "back": ("side", "+v"), "front": ("side", "-v"),
}
BODIES = ("p", "q")


def _mapped(tag):
    """A box tag in prism terms: body roles renamed, sources mapped, and a
    pair source re-sorted, since `between` orders by the (new) strings."""
    source = tag.source
    if isinstance(source, tuple):
        source = tuple(_mapped(s) for s in source)
        source = between(*source) if len(source) == 2 else source
    elif source is not None:
        source = _mapped(source)
    role, key = tag.role, tag.key
    if tag.feature in BODIES and role in BOX_TO_PRISM:
        role, key = BOX_TO_PRISM[role]
    return Tag(tag.feature, role, source, key=key, index=tag.index)


def describe(ts, rename=False):
    faces = [
        _face_description(k.face, [_mapped(t) for t in tags] if rename else tags)
        for k, tags in ts.table.faces.items()
    ]
    faces.sort(key=_sort_key)
    return {"volume": _round(volume(ts.shape)), "bounds": _round_all(bounds(ts.shape)), "faces": faces}


def as_box(feature="p", x=0.0):
    return box(feature, 30, 20, 10, at=(x - 15, -10, 0))


def as_prism(feature="p", x=0.0):
    return rect_prism(feature, frame=Frame((x, 0.0, 0.0), X, Y, Z))


def _top(ts, feature="p"):
    """The top face's tag in either vocabulary."""
    return Tag(feature, "top") if Tag(feature, "top") in ts.table.all_tags() else Tag(feature, "end")


M0_OPS = {
    "none": lambda ts, make: ts,
    "hole": lambda ts, make: cut(ts, cylinder("hole", 3, 12, at=(0, 0, -1)), "hole"),
    "slot_across_end": lambda ts, make: cut(ts, box("slot_tool", 32, 4, 10, at=(-16, -2, 5)), "slot"),
    "merge": lambda ts, make: fuse(ts, make("q", 30.0), "join"),
    "delete": lambda ts, make: cut(ts, box("slab_tool", 32, 22, 10, at=(-16, -11, 5)), "slab"),
    "fillet_end": lambda ts, make: fillet(ts, edges_of_keys(_resolve(ts, _top(ts))), 2, "round"),
    "shell_open_at_end": lambda ts, make: shell(ts, _resolve(ts, _top(ts)), 2, "shell"),
}


@pytest.mark.parametrize("op", M0_OPS)
def test_rect_prism_describes_as_the_box(op):
    boxed = M0_OPS[op](as_box(), as_box)
    prism = M0_OPS[op](as_prism(), as_prism)
    assert describe(boxed, rename=True) == describe(prism)


def test_the_comparison_sees_a_renamed_role():
    """The describe comparison is not vacuous: unmapped names differ."""
    assert describe(as_box()) != describe(as_prism())


def test_a_cut_start_is_never_produced():
    """The opening was never a face of the body: `start` is not a known tag
    (unlike a through cut's `end`, which the cut dropped)."""
    b = base_box()
    p = pocket(b)
    assert not p.table.is_known(Tag("pocket", "start"))


# --- no lift: cut tools sweep from the sketch plane itself (fix: cut lift) ---------------------


def _with_boss(b, at=(3.0, 0.0), du=6.0, dv=4.0, h=2.0):
    """`b` with a boss standing on its top, its footprint centred at `at`."""
    boss = extrude("boss", sketch_face("rect", {"du": du, "dv": dv}, top_frame(b, *at)), h)
    return fuse(b, boss, "boss")


def test_pocket_under_a_boss_leaves_the_boss_whole():
    """The pocket's sketch reaches under a boss standing on the same face
    (x 0..2). The cut goes only into the material below the sketch plane:
    it removes exactly the pocket (4 x 4 x 3), and the boss keeps its
    volume (with the old 1mm lift it also lost a 2 x 4 x 1 slab)."""
    b = _with_boss(base_box())
    p = pocket(b, depth=3, du=4, dv=4)
    assert is_valid(p.shape) and len(solids_of(p.shape)) == 1
    assert all(tags for tags in p.table.faces.values())
    assert volume(b.shape) - volume(p.shape) == pytest.approx(4 * 4 * 3, rel=1e-9)
    assert_plane(one(p, "boss", "end"), Z, 12, 2)
    assert area(one(p, "boss", "end")) == pytest.approx(24)
    # The boss stands over x 0..2 of the opening: that part of the opening is
    # a real face, the boss's underside over the pocket. History names it the
    # tool's `start`, on the sketch plane and facing -z; nothing else is.
    start = one(p, "pocket", "start")
    assert_plane(start, neg(Z), 10, 2)
    assert area(start) == pytest.approx(2 * 4)


def _assert_hole_ceiling(h):
    """Every face is tagged; the part of the hole's opening the boss stands
    over (the half x > 0 of the r=2 disc) is the holes' `start`: a ceiling on the
    face's plane, facing -z, with the drilling frame flipped as its nominal
    frame (M2 decision, 2026-09-28)."""
    assert all(tags for tags in h.table.faces.values())
    ceiling = one(h, "holes", "start")
    assert_plane(ceiling, neg(Z), 10, 2)
    assert area(ceiling) == pytest.approx(math.pi * 4 / 2, rel=1e-6)  # the boss covers x 0..6
    frame = h.frames[Tag("holes", "start")]
    assert frame.origin == pytest.approx((0, 0, 10))
    assert frame.n + frame.u + frame.v == pytest.approx(neg(Z) + neg(X) + Y)


def test_holes_beside_a_boss_leave_the_boss_whole():
    b = _with_boss(base_box(), at=(3.0, 0.0))
    h = holes(b, top_frame(b), 2, [(0.0, 0.0)], "holes")
    assert is_valid(h.shape) and len(solids_of(h.shape)) == 1
    assert volume(b.shape) - volume(h.shape) == pytest.approx(math.pi * 4 * 10, rel=1e-9)
    assert area(one(h, "boss", "end")) == pytest.approx(24)
    _assert_hole_ceiling(h)


def test_blind_holes_beside_a_boss_leave_the_boss_whole():
    b = _with_boss(base_box(), at=(3.0, 0.0))
    h = holes(b, top_frame(b), 2, [(0.0, 0.0)], "holes", depth=4)
    assert volume(b.shape) - volume(h.shape) == pytest.approx(math.pi * 4 * 4, rel=1e-9)
    assert_plane(one(h, "holes", "bottom"), Z, 6, 2)
    _assert_hole_ceiling(h)


def test_a_cut_tool_flush_with_the_face_leaves_no_skin():
    """The tool's start face lies exactly on the face it cuts: the cut must
    open the face cleanly (no zero-thickness skin, one valid solid, no
    `start`), for every sketch kind, blind and through."""
    for kind, dims in [("rect", {"du": 10, "dv": 6}), ("circle", {"r": 3}), ("slot", {"length": 10, "width": 4}),
                       ("polygon", {"points": hexagon(4)}), ("d_shape", {"d": 8, "across_flat": 6})]:
        for depth in (4, None):
            b = base_box()
            sf = sketch_face(kind, dims, top_frame(b))
            p = extrude_cut(b, sf, depth, "pk")
            assert is_valid(p.shape) and len(solids_of(p.shape)) == 1, (kind, depth)
            opening = area(sf.face)
            assert volume(p.shape) == pytest.approx(6000 - opening * (depth or 10), rel=1e-9), (kind, depth)
            assert area(one(p, "base", "top")) == pytest.approx(600 - opening, rel=1e-9), (kind, depth)
            assert not p.table.is_known(Tag("pk", "start")), (kind, depth)


def test_an_overhang_ceiling_has_a_nominal_frame_and_takes_a_placement():
    """A cut's `start` under an overhang (M2 decision, 2026-09-28) is a
    registered role with a nominal frame: the sketch frame, facing -n
    (flipped: v kept, u and n reversed). A feature placed on it builds from
    that frame, with no `missing-frame`."""
    b = _with_boss(base_box())
    p = pocket(b, depth=3, du=4, dv=4)
    frame = p.frames[Tag("pocket", "start")]
    assert frame.origin == pytest.approx((0, 0, 10))
    assert frame.n + frame.u + frame.v == pytest.approx(neg(Z) + neg(X) + Y)
    ceiling = one(p, "pocket", "start")
    assert plane_normal(ceiling) == pytest.approx(frame.n, abs=1e-9)
    # a 1 x 1 x 1 stub hanging from the ceiling into the pocket, at (1, 0) in world
    stub = extrude("stub", sketch_face("rect", {"du": 1, "dv": 1}, Frame(frame.point(-1.0, 0.0), frame.u, frame.v, frame.n)), 1)
    placed = fuse(p, stub, "stub")
    assert is_valid(placed.shape) and volume(placed.shape) == pytest.approx(volume(p.shape) + 1)
    assert_plane(one(placed, "stub", "end"), neg(Z), 9, 2)
    assert placed.frames[Tag("pocket", "start")] == frame


def test_placing_on_an_overhang_ceiling_through_evaluate_has_no_missing_frame():
    """The evaluator's anchor lookup (`_flat_frame`) takes the ceiling's
    nominal frame; it never raises `missing-frame` for it."""
    from aicad.kernel.feature_apply import _flat_frame
    from aicad.refs.faceset import resolve as resolve_ref

    class Ref:
        def __init__(self, tag):
            self.tag = tag

        def __str__(self):
            return str(self.tag)

    b = _with_boss(base_box())
    p = pocket(b, depth=3, du=4, dv=4)
    tag = Tag("pocket", "start")
    frame = _flat_frame(p, resolve_ref(p.table, tag), Ref(tag), "stub")
    assert frame == p.frames[tag]


def test_a_clear_pocket_has_no_start_frame():
    p = pocket(base_box())
    assert Tag("pocket", "start") not in p.frames


def test_clear_holes_have_no_start():
    """With nothing standing over them, holes never produce `start`: the
    tag is not even known, and there is no ceiling frame."""
    b = base_box()
    for depth in (None, 4):
        h = holes(b, top_frame(b), 2, [(0.0, 0.0), (8.0, 0.0)], "holes", depth=depth)
        assert not h.table.is_known(Tag("holes", "start"))
        assert Tag("holes", "start") not in h.frames


# --- many holes: tools fused only where they overlap ----------------------------------------------


def _grid(nu, nv, pitch):
    return [(-12 + pitch * i, -7 + pitch * j) for i in range(nu) for j in range(nv)]


@pytest.mark.parametrize("depth", [None, 4])
def test_45_separate_holes_stay_fast_and_exact(depth, monkeypatch):
    """45 disjoint holes are cut at once from one compound of tools, none
    fused to another (pairwise fusing took 50 times as long)."""
    b, steps = base_box(), Counter()
    counted(monkeypatch, steps, nondestructive, "_run")
    holes(b, top_frame(b), 1, _grid(9, 5, 3)[:2], "h", depth=depth)
    two = steps.pop("_run")
    h = holes(b, top_frame(b), 1, _grid(9, 5, 3), "h", depth=depth)
    assert steps["_run"] == two, "as many booleans as two holes take"
    assert volume(h.shape) == pytest.approx(6000 - 45 * math.pi * (depth or 10), rel=1e-9)
    assert len(h.ref("h", "wall")) == 45


def test_overlapping_hole_groups_fuse_per_group():
    """Two chains of overlapping holes and one lone hole: each chain merges
    into one opening, the lone hole stays its own, and every wall stays
    tagged."""
    b = base_box()
    chain = [(-10 + 1.5 * i, 4.0) for i in range(5)] + [(-10 + 1.5 * i, -4.0) for i in range(5)]
    h = holes(b, top_frame(b), 1, chain + [(10.0, 0.0)], "h")
    assert is_valid(h.shape) and len(solids_of(h.shape)) == 1
    assert all(tags for tags in h.table.faces.values())
    walls = h.ref("h", "wall")
    assert all(not is_planar(k.face) for k in walls)
    top = one(h, "base", "top")
    # the top has 3 openings: 3 inner wires plus the outer one
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer

    explorer, wires = TopExp_Explorer(top, TopAbs_WIRE), 0
    while explorer.More():
        wires, _ = wires + 1, explorer.Next()
    assert wires == 4
