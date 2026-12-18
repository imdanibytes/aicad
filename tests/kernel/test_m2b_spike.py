"""M2b Task 1 spike: tapered prism, revolve, loft, split and draft
histories (spec §3.4, §5.2, §10; the kill criterion and the findings are
in `docs/superpowers/practice/milestone-2b-spike.md`).

Each test pins one finding: an OCCT behaviour the cores rely on or were
designed around, or a core's result against an oracle computed here from
closed forms and vector arithmetic (never from `frames.*`, `sweeps.*` or
`faceops.*`), so a kernel upgrade that changes a finding fails loudly."""
import dataclasses
import math

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Check, BRepAlgoAPI_Section, BRepAlgoAPI_Splitter
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle, BRepOffsetAPI_MakeOffset, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.BRepTools import BRepTools, BRepTools_ReShape
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_C0, GeomAbs_CN, GeomAbs_Intersection
from OCP.gp import gp_Ax1, gp_Dir, gp_Pln, gp_Pnt
from OCP.LocOpe import LocOpe_DPrism
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopoDS import TopoDS

from aicad.kernel import faceops, sweeps
from aicad.kernel.faces import (
    FaceKey, area, bounds, centroid, edges_of, faces_of, is_planar, is_valid, plane_normal, solids_of, vertices_of,
    volume,
)
from aicad.kernel.fingerprint import _face_description, _round, _round_all, _sort_key
from aicad.kernel.frames import WORLD, Frame
from aicad.kernel.history import shapes_of
from aicad.kernel.ops import extrude, fuse
from aicad.kernel.blend_ops import fillet
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
T5 = math.tan(math.radians(5))
T2 = math.tan(math.radians(2))


def neg(a):
    return tuple(-c for c in a)


def add(*vs):
    return tuple(sum(c) for c in zip(*vs))


def scale(k, a):
    return tuple(k * c for c in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def one(ts, feature, role, key=None, source=None):
    return resolve(ts.table, Tag(feature, role, source, key=key)).one().face


def faces(ts, feature, role, key=None, source=None):
    return [k.face for k in resolve(ts.table, Tag(feature, role, source, key=key))]


def surface(face) -> str:
    return BRepAdaptor_Surface(face).GetType().name.removeprefix("GeomAbs_")


def assert_plane(face, normal, point=None):
    """`face` is planar, faces `normal`, and (given `point`) lies on the
    plane through `point`."""
    assert is_planar(face)
    assert plane_normal(face) == pytest.approx(normal, abs=1e-9)
    if point is not None:
        assert dot(tuple(c - p for c, p in zip(centroid(face), point)), normal) == pytest.approx(0, abs=1e-7)


def every_face_tagged_once(ts):
    return all(len(tags) == 1 for tags in ts.table.faces.values()) and len(ts.table.faces) == len(faces_of(ts.shape))


def compound_of(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def simpson(f, a, b, n=200):
    h = (b - a) / n
    return h / 3 * (f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n)))


def hexagon(r=10.0):
    """Counterclockwise corners with edge 0 (corner 0 to 1) facing +u."""
    return [(r * math.cos(math.radians(-30 + 60 * i)), r * math.sin(math.radians(-30 + 60 * i))) for i in range(6)]


L_SHAPE = [(-10, -10), (10, -10), (10, 0), (0, 0), (0, 10), (-10, 10)]
TILTED = Frame((1.0, 2.0, 3.0), Y, Z, X)  # n +x

# --- the five sketch kinds, with the area of the section inset by s (s < 0: outward) --------------

KINDS = {
    "rect": (("rect", {"du": 30, "dv": 20}), lambda s: (30 - 2 * s) * (20 - 2 * s)),
    "circle": (("circle", {"r": 10}), lambda s: math.pi * (10 - s) ** 2),
    "slot": (("slot", {"length": 30, "width": 10}), lambda s: 20 * (10 - 2 * s) + math.pi * (5 - s) ** 2),
    "hexagon": (("polygon", {"points": hexagon()}), lambda s: 2 * math.sqrt(3) * (10 * math.cos(math.pi / 6) - s) ** 2),
    "d_shape": (("d_shape", {"d": 20, "across_flat": 15}), None),
}


def d_shape_area(s, r=10.0, flat=5.0):
    """A D (a disc of radius r cut by the chord at v = flat) inset by s."""
    rho, c = r - s, flat - s
    return math.pi * rho**2 - (rho**2 * math.acos(c / rho) - c * math.sqrt(rho**2 - c**2))


def tapered_volume(kind, depth, taper):
    inset = KINDS[kind][1] or d_shape_area
    t = math.tan(math.radians(taper))
    return simpson(lambda z: inset(z * t), 0, depth)


def sk(kind, frame=WORLD):
    k, dims = KINDS[kind][0]
    return sketch_face(k, dims, frame)


# ============================================================================================
# 1. Tapered prism
# ============================================================================================

# --- the routes that were not chosen, pinned -------------------------------------------------


def test_dprism_height_runs_along_the_slant():
    """`LocOpe_DPrism(face, h, a)` sweeps h along the tapered side, not
    along n: the end lies at h·cos(a). (A depth needs h = depth / cos a.)"""
    op = LocOpe_DPrism(sk("rect").face, 10, math.radians(5))
    assert bounds(op.Shape())[5] == pytest.approx(10 * math.cos(math.radians(5)), abs=1e-6)
    exact = LocOpe_DPrism(sk("rect").face, 10 / math.cos(math.radians(5)), math.radians(5))
    assert volume(exact.Shape()) == pytest.approx(5572.762, abs=1e-3)


def _dprism(kind, taper, height=10.0):
    sf = sk(kind)
    op = LocOpe_DPrism(sf.face, height / math.cos(math.radians(taper)), math.radians(taper))
    solid = {FaceKey(f) for f in faces_of(op.Shape())}
    named = {FaceKey(TopoDS.Face(s)) for e in sf.edges.values() for s in shapes_of(op.Shapes(e))
             if s.ShapeType() == TopAbs_FACE}
    named |= {FaceKey(f) for f in faces_of(op.FirstShape())} | {FaceKey(f) for f in faces_of(op.LastShape())}
    return op, sf, solid, named


def test_dprism_splits_a_tapered_circle_into_three_cones():
    """Fails `side` being one face: the circle's edge sweeps 3 cones."""
    op, sf, solid, named = _dprism("circle", 5)
    cones = [s for s in shapes_of(op.Shapes(sf.edges[None])) if s.ShapeType() == TopAbs_FACE]
    assert len(cones) == 3 and {surface(TopoDS.Face(c)) for c in cones} == {"Cone"}
    assert named == solid


@pytest.mark.parametrize(("kind", "taper", "faces_total"), [
    ("rect", -5, 10), ("hexagon", -5, 14), ("d_shape", -5, 6),
])
def test_dprism_rounds_every_corner_that_moves_outward(kind, taper, faces_total):
    """A widening taper rounds each convex corner with a cone that no
    sketch edge's history names: faces the kill criterion cannot name."""
    op, sf, solid, named = _dprism(kind, taper)
    assert len(solid) == faces_total
    unnamed = solid - named
    assert unnamed and all(surface(k.face) == "Cone" for k in unnamed)
    assert volume(op.Shape()) < tapered_volume(kind, 10, taper) - 1e-3  # the sharp frustum is larger


def test_dprism_rounds_a_reflex_corner_even_when_narrowing():
    op, sf, solid, named = _dprism("hexagon", 5)
    assert named == solid  # convex, narrowing: complete
    l_face = sketch_face("polygon", {"points": L_SHAPE}, WORLD)
    op = LocOpe_DPrism(l_face.face, 10 / math.cos(math.radians(5)), math.radians(5))
    assert len(faces_of(op.Shape())) == 9  # 8 + a cone at the reflex corner


def test_the_ruled_offset_fallback_names_every_face_but_its_flat_sides_are_bsplines():
    """The brief's fallback: a ruled loft from the sketch wire to its
    inward offset (`MakeOffset`, intersection joins, raised by `Alt`),
    named by `GeneratedFace`. History is complete and the volume exact,
    but a tapered flat side is a B-spline, not a plane (a trapezoid's two
    lines differ in length), so it would get no plane frame."""
    sf = sk("rect")
    offset = BRepOffsetAPI_MakeOffset(sf.face, GeomAbs_Intersection)
    offset.Perform(-10 * T5, 10.0)
    op = BRepOffsetAPI_ThruSections(True, True)
    op.CheckCompatibility(False)
    op.AddWire(BRepTools.OuterWire_s(sf.face))
    op.AddWire(TopoDS.Wire(offset.Shape()))
    op.Build()
    assert volume(op.Shape()) == pytest.approx(5572.762, abs=1e-3)
    sides = [TopoDS.Face(op.GeneratedFace(e)) for e in sf.edges.values()]
    assert {FaceKey(f) for f in sides} | {FaceKey(TopoDS.Face(op.FirstShape())), FaceKey(TopoDS.Face(op.LastShape()))} \
        == {FaceKey(f) for f in faces_of(op.Shape())}
    assert {surface(f) for f in sides} == {"BSplineSurface"}


def test_draft_angle_reports_a_drafted_face_as_generated_and_a_cap_as_modified():
    """The chosen route's history: DraftAngle's `Modified` is empty for a
    drafted face; its one image is `Generated`."""
    p = extrude("p", dataclasses.replace(sk("rect"), primitive=None), 10)
    side, end = one(p, "p", "side", "+u"), one(p, "p", "end")
    op = BRepOffsetAPI_DraftAngle(p.shape)
    op.Add(side, gp_Dir(*Z), math.radians(5), gp_Pln(WORLD.ax3()))
    op.Build()
    assert len(shapes_of(op.Modified(side))) == 0 and len(shapes_of(op.Generated(side))) == 1
    assert len(shapes_of(op.Modified(end))) == 1 and not op.IsDeleted(end)


# --- the chosen route: MakePrism + DraftAngle --------------------------------------------------

SWEEPS = {
    "add": dict(frame=WORLD, taper=5, direction=1),
    "turned30": dict(frame=WORLD.turned(30), taper=5, direction=1),
    "tilted": dict(frame=TILTED, taper=5, direction=1),
    "taper+5": dict(frame=WORLD, taper=5, direction=1),
    "taper-5": dict(frame=WORLD, taper=-5, direction=1),
    "cut_tool": dict(frame=WORLD, taper=5, direction=-1),
    "cut_tool_widening": dict(frame=WORLD, taper=-5, direction=-1),
}


@pytest.mark.parametrize("sweep", SWEEPS)
@pytest.mark.parametrize("kind", KINDS)
def test_tapered_prism_names_every_face_from_history(kind, sweep):
    s = SWEEPS[sweep]
    sf = sk(kind, s["frame"])
    p = sweeps.tapered_prism("p", sf, 10, s["taper"], direction=s["direction"])
    assert is_valid(p.shape) and len(solids_of(p.shape)) == 1
    assert every_face_tagged_once(p)
    assert len(faces_of(p.shape)) == len(sf.edges) + 2
    assert volume(p.shape) == pytest.approx(tapered_volume(kind, 10, s["taper"]), rel=1e-9)
    n = scale(s["direction"], s["frame"].n)
    assert_plane(one(p, "p", "start"), neg(n), s["frame"].origin)
    assert_plane(one(p, "p", "end"), n, add(s["frame"].origin, scale(10, n)))


def test_tapered_rect_roles():
    p = sweeps.tapered_prism("p", sk("rect"), 10, 5)
    assert_plane(one(p, "p", "start"), neg(Z), (0, 0, 0))
    end = one(p, "p", "end")
    assert_plane(end, Z, (0, 0, 10))
    assert area(end) == pytest.approx((30 - 20 * T5) * (20 - 20 * T5), rel=1e-9)
    assert (30 - 20 * T5, 20 - 20 * T5) == pytest.approx((28.2502, 18.2502), abs=1e-4)
    c, s = math.cos(math.radians(5)), math.sin(math.radians(5))
    assert_plane(one(p, "p", "side", "+u"), (c, 0, s), (15, 0, 0))
    assert (c, s) == pytest.approx((0.99619, 0.08716), abs=1e-5)
    assert_plane(one(p, "p", "side", "-u"), (-c, 0, s), (-15, 0, 0))
    assert_plane(one(p, "p", "side", "+v"), (0, c, s), (0, 10, 0))
    assert_plane(one(p, "p", "side", "-v"), (0, -c, s), (0, -10, 0))
    frustum = 30 * 20 * 10 - (30 + 20) * T5 * 10**2 + 4 / 3 * T5**2 * 10**3
    assert volume(p.shape) == pytest.approx(frustum, rel=1e-9) and frustum == pytest.approx(5572.762, abs=1e-3)
    widening = sweeps.tapered_prism("p", sk("rect"), 10, -5)
    assert volume(widening.shape) == pytest.approx(30 * 20 * 10 + 50 * T5 * 100 + 4 / 3 * T5**2 * 1000, rel=1e-9)
    assert volume(widening.shape) == pytest.approx(6447.649, abs=1e-3)
    # planar faces get their nominal frames, as an extrude's do
    assert set(p.frames) == {Tag("p", "start"), Tag("p", "end")} | {Tag("p", "side", key=k) for k in ("+u", "-u", "+v", "-v")}


def test_tapered_circle_side_is_one_cone():
    p = sweeps.tapered_prism("c", sk("circle"), 10, 5)
    side = one(p, "c", "side")
    assert surface(side) == "Cone"
    end = one(p, "c", "end")
    r = 10 - 10 * T5
    assert r == pytest.approx(9.12511, abs=1e-5)
    assert area(end) == pytest.approx(math.pi * r * r, rel=1e-9)
    assert volume(p.shape) == pytest.approx(math.pi * 10 / 3 * (100 + 10 * r + r * r), rel=1e-9)
    assert volume(p.shape) == pytest.approx(2874.754, abs=1e-3)


@pytest.mark.parametrize("frame", [WORLD.turned(30), TILTED, TILTED.turned(-40)], ids=["turned", "tilted", "tilted_turned"])
def test_tapered_sides_follow_the_frame(frame):
    """side[+u]'s normal is cos(t)·u + sin(t)·n of the frame, turn included."""
    p = sweeps.tapered_prism("p", sk("rect", frame), 10, 5)
    c, s = math.cos(math.radians(5)), math.sin(math.radians(5))
    for key, (axis, half) in {"+u": (frame.u, 15), "-u": (neg(frame.u), 15), "+v": (frame.v, 10), "-v": (neg(frame.v), 10)}.items():
        assert_plane(one(p, "p", "side", key), add(scale(c, axis), scale(s, frame.n)), add(frame.origin, scale(half, axis)))


def test_a_zero_taper_is_the_straight_prism():
    p = sweeps.tapered_prism("p", sk("hexagon"), 10, 0)
    assert volume(p.shape) == pytest.approx(tapered_volume("hexagon", 10, 0), rel=1e-12)
    assert every_face_tagged_once(p)


def _box():
    return extrude("b", sketch_face("rect", {"du": 30, "dv": 20}, WORLD), 10)


TOP = Frame((0.0, 0.0, 10.0), X, Y, Z)


def test_a_cut_through_a_tapered_tool_carries_its_walls_and_floor():
    """A blind tapered pocket (the tool swept along −n from the top,
    narrowing toward its floor): the walls carry `side[key]`, the floor
    `end`, and the volume removed is the frustum's."""
    tool = sweeps.tapered_prism("pocket", sketch_face("rect", {"du": 10, "dv": 6}, TOP), 4, 5, direction=-1)
    part = cut(_box(), tool, "pocket")
    assert is_valid(part.shape) and all(part.table.faces.values())
    removed = 10 * 6 * 4 - 16 * T5 * 16 + 4 / 3 * T5**2 * 64
    assert 6000 - volume(part.shape) == pytest.approx(removed, rel=1e-9)
    floor = one(part, "pocket", "end")
    assert_plane(floor, Z, (0, 0, 6))
    assert area(floor) == pytest.approx((10 - 8 * T5) * (6 - 8 * T5), rel=1e-9)
    c, s = math.cos(math.radians(5)), math.sin(math.radians(5))
    # the +u wall faces into the pocket (−x), leaning so it faces a little up
    assert_plane(one(part, "pocket", "side", "+u"), (-c, 0, s), (5, 0, 10))
    assert len(faces(part, "pocket", "start")) == 0


def test_a_through_tapered_cut_carries_its_walls_and_drops_its_end():
    tool = sweeps.tapered_prism("slot", sketch_face("rect", {"du": 10, "dv": 6}, TOP), 12, -5, direction=-1)
    part = cut(_box(), tool, "slot")
    assert is_valid(part.shape) and all(part.table.faces.values())
    for key in ("+u", "-u", "+v", "-v"):
        assert len(faces(part, "slot", "side", key)) == 1
    assert len(faces(part, "slot", "end")) == 0
    removed = simpson(lambda z: (10 + 2 * z * T5) * (6 + 2 * z * T5), 0, 10)
    assert 6000 - volume(part.shape) == pytest.approx(removed, rel=1e-9)


# ============================================================================================
# 2. Revolve
# ============================================================================================

F0 = Frame((0.0, 0.0, 0.0), X, Z, neg(Y))  # n −y, u +x, v +z
RECT_ON_AXIS = [(0, 0), (10, 0), (10, 20), (0, 20)]
TUBE = [(5, 0), (10, 0), (10, 20), (5, 20)]
TRIANGLE = [(0, 0), (10, 0), (5, 10)]


def rev(points, angle, frame=F0, axis="v", offset=0.0, feature="r"):
    return sweeps.revolve(feature, sketch_face("polygon", {"points": points}, frame), axis, angle, offset=offset)


def test_make_revol_generated_misses_the_faces_of_edges_perpendicular_to_the_axis_at_360():
    """Pinned OCCT behaviour: at 360deg `MakeRevol.Generated` returns
    nothing for the edges that sweep the two discs (and `IsDeleted` says
    they were deleted), though the discs are faces of the solid; its sweep
    (`Revol().Shape(edge)`) names them. At 90deg `Generated` is complete."""
    sf = sketch_face("polygon", {"points": RECT_ON_AXIS}, F0)
    op = BRepPrimAPI_MakeRevol(sf.face, gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*Z)), 2 * math.pi)
    solid = {FaceKey(f) for f in faces_of(op.Shape())}
    assert [len(shapes_of(op.Generated(sf.edges[k]))) for k in range(4)] == [0, 1, 0, 0]
    assert op.IsDeleted(sf.edges[0]) and op.IsDeleted(sf.edges[2])
    sweep = op.Revol()
    assert all(FaceKey(TopoDS.Face(sweep.Shape(sf.edges[k]))) in solid for k in (0, 1, 2))
    assert sweep.Shape(sf.edges[3]).IsNull()  # on the axis: no face (never ask a null shape its type)
    quarter = BRepPrimAPI_MakeRevol(sf.face, gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*Z)), math.pi / 2)
    assert [len(shapes_of(quarter.Generated(sf.edges[k]))) for k in range(4)] == [1, 1, 1, 0]


def test_revolve_360_of_a_rect_on_its_axis_is_a_cylinder():
    r = rev(RECT_ON_AXIS, 360)
    assert volume(r.shape) == pytest.approx(math.pi * 100 * 20, rel=1e-9)
    assert volume(r.shape) == pytest.approx(6283.185, abs=1e-3)
    assert every_face_tagged_once(r)
    assert_plane(one(r, "r", "side", 0), neg(Z), (0, 0, 0))
    assert_plane(one(r, "r", "side", 2), Z, (0, 0, 20))
    cyl = BRepAdaptor_Surface(one(r, "r", "side", 1))
    assert surface(one(r, "r", "side", 1)) == "Cylinder" and cyl.Cylinder().Radius() == pytest.approx(10)
    assert len(faces(r, "r", "side", 3)) == 0
    assert not r.table.is_known(Tag("r", "start")) and not r.table.is_known(Tag("r", "end"))


def test_revolve_90_has_start_and_end():
    r = rev(RECT_ON_AXIS, 90)
    assert volume(r.shape) == pytest.approx(math.pi * 100 * 20 / 4, rel=1e-9)
    assert volume(r.shape) == pytest.approx(1570.796, abs=1e-3)
    assert every_face_tagged_once(r)
    assert_plane(one(r, "r", "start"), neg(Y), (5, 0, 10))
    assert_plane(one(r, "r", "end"), neg(X), (0, 5, 10))  # turned right-handed about +z: +x toward +y


def test_revolve_a_tube():
    r = rev(TUBE, 360)
    assert volume(r.shape) == pytest.approx(math.pi * (100 - 25) * 20, rel=1e-9)
    assert volume(r.shape) == pytest.approx(4712.389, abs=1e-3)
    assert every_face_tagged_once(r)
    inner = one(r, "r", "side", 3)
    assert surface(inner) == "Cylinder" and BRepAdaptor_Surface(inner).Cylinder().Radius() == pytest.approx(5)


def test_revolve_a_triangle_touching_the_axis():
    r = rev(TRIANGLE, 360)
    # Pappus: area 50, centroid at x = (0 + 10 + 5)/3 = 5
    assert volume(r.shape) == pytest.approx(2 * math.pi * 5 * 50, rel=1e-9)
    assert every_face_tagged_once(r)
    assert surface(one(r, "r", "side", 1)) == "Cone" and surface(one(r, "r", "side", 2)) == "Cone"
    assert_plane(one(r, "r", "side", 0), neg(Z), (0, 0, 0))


def _pappus(points, angle):
    """Area and centroid distance from the v axis (u = 0), by the shoelace."""
    a = cx = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        cross = x0 * y1 - x1 * y0
        a += cross / 2
        cx += (x0 + x1) * cross / 6
    return abs(a) * math.radians(angle) * (cx / a)


@pytest.mark.parametrize("angle", [360, 90])
@pytest.mark.parametrize("profile", ["rect_on_axis", "tube", "triangle"])
@pytest.mark.parametrize("frame", [F0, F0.turned(30), TILTED], ids=["F0", "turned", "tilted"])
def test_revolve_names_every_face_from_its_sweep(frame, profile, angle):
    points = {"rect_on_axis": RECT_ON_AXIS, "tube": TUBE, "triangle": TRIANGLE}[profile]
    r = rev(points, angle, frame)
    assert is_valid(r.shape) and every_face_tagged_once(r)
    assert volume(r.shape) == pytest.approx(_pappus(points, angle), rel=1e-9)
    if angle < 360:
        # turning right-handed about v carries the sketch toward −n (v x u = −n), so the
        # solid lies on the sketch's −n side: `start` faces +n; `end` is the sketch plane
        # turned `angle` (n -> n cos a + (v x n) sin a, v x n = u) and faces back, against it
        assert_plane(one(r, "r", "start"), frame.n, frame.origin)
        a = math.radians(angle)
        turned_n = add(scale(math.cos(a), frame.n), scale(math.sin(a), frame.u))
        assert_plane(one(r, "r", "end"), neg(turned_n), frame.origin)


def test_revolve_about_u_with_an_offset():
    """axis "u", offset 12: the line along u through (0, 12); a 4 x 4 rect
    at the origin is revolved into a ring of centre radius 12."""
    sf = sketch_face("rect", {"du": 4, "dv": 4}, WORLD)
    r = sweeps.revolve("r", sf, "u", 360, offset=12)
    assert volume(r.shape) == pytest.approx(16 * 2 * math.pi * 12, rel=1e-9)
    assert every_face_tagged_once(r)
    assert surface(one(r, "r", "side", "-v")) == "Cylinder"  # the edge at v=-2 sweeps the outer cylinder r=14
    assert BRepAdaptor_Surface(one(r, "r", "side", "-v")).Cylinder().Radius() == pytest.approx(14)


def test_a_cut_through_a_revolved_tool_carries_its_sides():
    """A 360deg ring groove cut into a 30 x 20 x 10 box's top: every face
    the tool leaves is tagged by the tool's `side[key]`."""
    frame = Frame((0.0, 0.0, 10.0), X, Z, neg(Y))  # the sketch in the plane y = 0, v up
    tool = rev([(3, -2), (6, -2), (6, 1), (3, 1)], 360, frame, feature="groove")
    part = cut(_box(), tool, "groove")
    assert is_valid(part.shape) and all(part.table.faces.values())
    assert 6000 - volume(part.shape) == pytest.approx(math.pi * (36 - 9) * 2, rel=1e-9)
    assert_plane(one(part, "groove", "side", 0), Z, (0, 0, 8))  # the groove's floor faces up
    assert BRepAdaptor_Surface(one(part, "groove", "side", 1)).Cylinder().Radius() == pytest.approx(6)
    assert BRepAdaptor_Surface(one(part, "groove", "side", 3)).Cylinder().Radius() == pytest.approx(3)


# ============================================================================================
# 3. Loft
# ============================================================================================


def at(z, turn=0.0):
    return Frame((0.0, 0.0, float(z)), X, Y, Z).turned(turn)


def square(s, z, turn=0.0):
    return sketch_face("rect", {"du": s, "dv": s}, at(z, turn))


def test_loft_rect_to_rect():
    lo = sweeps.loft("l", [square(40, 0), square(20, 30)], ruled=True, keyed=True)
    assert volume(lo.shape) == pytest.approx(30 / 6 * (1600 + 4 * 900 + 400), rel=1e-9)
    assert volume(lo.shape) == pytest.approx(28000)
    assert every_face_tagged_once(lo)
    assert_plane(one(lo, "l", "start"), neg(Z), (0, 0, 0))
    assert_plane(one(lo, "l", "end"), Z, (0, 0, 30))
    side = one(lo, "l", "side", "+u")
    # the side runs from x = 20 at z = 0 to x = 10 at z = 30: normal (30, 0, 10)/|..|
    n = (30 / math.sqrt(1000), 0, 10 / math.sqrt(1000))
    assert n == pytest.approx((0.94868, 0, 0.31623), abs=1e-5)
    assert centroid(side)[0] > 10 and abs(centroid(side)[1]) < 1e-9
    assert_on_plane_by_samples(side, n, (20, 0, 0))


def assert_on_plane_by_samples(face, normal, point):
    """A face (of any surface type) lies on the plane through `point` with
    unit `normal`, and faces it: sampled at its UV centre and corners."""
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.gp import gp_Vec
    props = BRepGProp_Face(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    for u, v in ((u0 + u1) / 2, (v0 + v1) / 2), (u0, v0), (u1, v1), (u0, v1), (u1, v0):
        p, nv = gp_Pnt(), gp_Vec()
        props.Normal(u, v, p, nv)
        nv.Normalize()
        assert (nv.X(), nv.Y(), nv.Z()) == pytest.approx(normal, abs=1e-7)
        assert dot((p.X() - point[0], p.Y() - point[1], p.Z() - point[2]), normal) == pytest.approx(0, abs=1e-7)


def _thru(sections, ruled, compat):
    op = BRepOffsetAPI_ThruSections(True, ruled)
    op.CheckCompatibility(compat)
    for s in sections:
        op.AddWire(BRepTools.OuterWire_s(s.face))
    op.Build()
    return op


@pytest.mark.parametrize("ruled", [True, False])
def test_loft_sides_are_bsplines_ruled_or_not(ruled):
    """Even a 2-section rect -> rect loft's (planar) sides are B-splines
    from OCCT, ruled or smooth, with the same volume. Since M2b Task 4
    `sweeps.loft` rebuilds each planar one as a true plane, with the
    face-frame rule's frame (the controller's decision on this finding)."""
    raw = _thru([square(40, 0), square(20, 30)], ruled, False).Shape()
    assert sorted(surface(f) for f in faces_of(raw)) == ["BSplineSurface"] * 4 + ["Plane"] * 2
    assert volume(raw) == pytest.approx(28000)
    lo = sweeps.loft("l", [square(40, 0), square(20, 30)], ruled=ruled, keyed=True)
    assert {surface(f) for f in faces(lo, "l", "side")} == {"Plane"}
    assert volume(lo.shape) == pytest.approx(28000, rel=1e-12)
    assert {t.key for t in lo.frames if t.role == "side"} == {"+u", "-u", "+v", "-v"}


def test_loft_turned_30_keeps_the_keys():
    """The second section turned 30deg: side[+u] runs from the first
    section's +u edge to the second's +u edge (the twist follows the keys)."""
    lo = sweeps.loft("l", [square(40, 0), square(20, 30, 30)], ruled=True, keyed=True)
    assert every_face_tagged_once(lo)
    side = one(lo, "l", "side", "+u")
    top = at(30, 30)
    top_mid = add(top.origin, scale(10, top.u))  # the +u edge's midpoint at the top
    ok = [e for e in edges_of(side) if centroid_edge(e) == pytest.approx(top_mid, abs=1e-6)]
    assert ok


def centroid_edge(edge):
    vs = vertices_of(edge)
    ps = [BRep_Tool.Pnt_s(v) for v in vs]
    return tuple(sum(getattr(p, c)() for p in ps) / len(ps) for c in ("X", "Y", "Z"))


def test_check_compatibility_re_pairs_a_turned_section_and_check_passes_the_twist():
    """Turned 150deg: keyed (no compatibility check) pairs +u with +u,
    a twisted solid of 13071.797 (every horizontal section is still a
    square, so it does not self-intersect, and `BRepAlgoAPI_Check`
    passes it); with `CheckCompatibility(True)` OCCT shifts the second
    wire's start and re-pairs the edges (the 30deg-equivalent loft,
    26928.203): the keys no longer name the faces they swept."""
    sections = [square(40, 0), square(20, 30, 150)]
    keyed = _thru(sections, True, False)
    shifted = _thru(sections, True, True)
    assert volume(keyed.Shape()) == pytest.approx(13071.797, abs=1e-3)
    assert volume(shifted.Shape()) == pytest.approx(26928.203, abs=1e-3)
    assert BRepAlgoAPI_Check(keyed.Shape()).IsValid()
    lo = sweeps.loft("l", sections, ruled=True, keyed=True)
    assert volume(lo.shape) == pytest.approx(13071.797, abs=1e-3)


def test_a_ruled_loft_through_three_sections_has_one_face_per_segment():
    """`GeneratedFace` of each section's edge but the last: one face per
    segment; `Generated(edge)` of any section's edge is the whole column."""
    sections = [square(40, 0), square(20, 15), square(30, 30)]
    op = _thru(sections, True, False)
    assert [op.GeneratedFace(s.edges["+u"]).IsNull() for s in sections] == [False, False, True]
    assert all(len(shapes_of(op.Generated(s.edges["+u"]))) == 2 for s in sections)
    lo = sweeps.loft("l", sections, ruled=True, keyed=True)
    assert every_face_tagged_once(lo) and len(faces(lo, "l", "side", "+u")) == 2
    frustum = 15 / 3 * (1600 + 400 + 800) + 15 / 3 * (400 + 900 + 600)
    assert volume(lo.shape) == pytest.approx(frustum, rel=1e-9)
    smooth = sweeps.loft("s", sections, ruled=False, keyed=True)
    assert every_face_tagged_once(smooth) and len(faces(smooth, "s", "side", "+u")) == 1


def test_a_rect_to_circle_loft_needs_the_compatibility_check_and_has_plain_sides():
    """Keys differ: without the check OCCT builds an invalid solid; with
    it, 5 sides OCCT matched itself, every one `Generated` from a section
    edge and tagged plain `side`."""
    sections = [square(40, 0), sketch_face("circle", {"r": 10}, at(30))]
    assert not is_valid(_thru(sections, True, False).Shape())
    lo = sweeps.loft("l", sections, ruled=True, keyed=False)
    assert is_valid(lo.shape) and every_face_tagged_once(lo)
    assert len(faces(lo, "l", "side")) == len(faces_of(lo.shape)) - 2
    assert {t.key for t in lo.table.all_tags()} == {None}
    with pytest.raises(KernelOpError, match="same edge keys|edge keys"):
        sweeps.loft("l", sections, ruled=True, keyed=True)


def test_circle_to_circle_and_hexagon_to_hexagon():
    c = sweeps.loft("c", [sketch_face("circle", {"r": 20}, at(0)), sketch_face("circle", {"r": 10}, at(30))], True, keyed=True)
    assert surface(one(c, "c", "side")) == "Cone"
    assert volume(c.shape) == pytest.approx(math.pi * 30 / 3 * (400 + 200 + 100), rel=1e-9)
    h = sweeps.loft("h", [sketch_face("polygon", {"points": hexagon(20)}, at(0)),
                          sketch_face("polygon", {"points": hexagon(10)}, at(30))], True, keyed=True)
    assert every_face_tagged_once(h)
    a1, a2 = 3 * math.sqrt(3) / 2 * 400, 3 * math.sqrt(3) / 2 * 100
    assert volume(h.shape) == pytest.approx(30 / 3 * (a1 + a2 + math.sqrt(a1 * a2)), rel=1e-9)
    for i in range(6):
        side = one(h, "h", "side", i)
        outward = (math.cos(math.radians(60 * i)), math.sin(math.radians(60 * i)))
        assert dot(centroid(side)[:2], outward) > 0.99 * math.hypot(*centroid(side)[:2])


def test_a_cut_through_a_lofted_tool_carries_its_sides_and_end():
    tool = sweeps.loft("pocket", [square(8, 10), square(4, 6)], ruled=True, keyed=True)
    part = cut(_box(), tool, "pocket")
    assert is_valid(part.shape) and all(part.table.faces.values())
    assert 6000 - volume(part.shape) == pytest.approx(4 / 3 * (64 + 16 + 32), rel=1e-9)
    for key in ("+u", "-u", "+v", "-v"):
        assert len(faces(part, "pocket", "side", key)) == 1
    assert_plane(one(part, "pocket", "end"), Z, (0, 0, 6))  # the pocket floor, facing up out of the material
    assert len(faces(part, "pocket", "start")) == 0


# ============================================================================================
# 4. Split
# ============================================================================================


def post():
    return extrude("p", sketch_face("rect", {"du": 40, "dv": 40}, WORLD), 1600)


KNEE = Frame((0.0, 0.0, 150.0), X, Y, Z)


def refs(ts, *tags):
    return [(str(t), resolve(ts.table, t)) for t in tags]


def vertices_z(face):
    return [BRep_Tool.Pnt_s(v).Z() for v in vertices_of(face)]


def test_split_one_side_of_a_box():
    b = _box()
    s = faceops.split_faces(b, refs(b, Tag("b", "side", key="+u")), Frame((0.0, 0.0, 4.0), X, Y, Z), "split")
    assert is_valid(s.shape) and len(solids_of(s.shape)) == 1
    assert volume(s.shape) == pytest.approx(6000, rel=1e-9)
    assert len(faces(s, "b", "side", "+u")) == 2
    below, above = one(s, "split", "below"), one(s, "split", "above")
    assert area(below) == pytest.approx(80) and area(above) == pytest.approx(120)
    assert all(z <= 4 + 1e-9 for z in vertices_z(below)) and all(z >= 4 - 1e-9 for z in vertices_z(above))
    source = Tag("b", "side", key="+u")
    assert one(s, "split", "below", source=source).IsSame(below)
    assert resolve(s.table, Tag("b", "side", key="+u")).cause == "split"
    assert all(s.table.faces.values())
    assert s.frames == b.frames  # the pieces keep their source's nominal frame


def test_split_the_two_adjacent_sides_of_a_post_at_the_knee():
    p = post()
    s = faceops.split_faces(p, refs(p, Tag("p", "side", key="+u"), Tag("p", "side", key="+v")), KNEE, "split")
    assert is_valid(s.shape) and volume(s.shape) == pytest.approx(2560000, rel=1e-9)
    for key in ("+u", "+v"):
        src = Tag("p", "side", key=key)
        below, above = one(s, "split", "below", source=src), one(s, "split", "above", source=src)
        assert area(below) == pytest.approx(40 * 150) and area(above) == pytest.approx(40 * 1450)
    assert len(faces(s, "split", "below")) == 2 and len(faces(s, "split", "above")) == 2


def test_split_a_face_with_a_hole_across_the_hole():
    b = cut(_box(), extrude("hole", sketch_face("circle", {"r": 3}, WORLD), 10), "hole")
    s = faceops.split_faces(b, refs(b, Tag("b", "end")), Frame((0.0, 0.0, 5.0), Y, Z, X), "split")
    assert is_valid(s.shape) and volume(s.shape) == pytest.approx(volume(b.shape), rel=1e-9)
    halves = (600 - math.pi * 9) / 2
    assert area(one(s, "split", "above")) == pytest.approx(halves) and area(one(s, "split", "below")) == pytest.approx(halves)


def test_split_a_non_convex_face_gives_two_pieces_on_one_side():
    """The L's top cut by the plane x + y = 5: both arms' tips lie above it."""
    ell = extrude("l", sketch_face("polygon", {"points": L_SHAPE}, WORLD), 5)
    r2 = math.sqrt(0.5)
    plane = Frame((2.5, 2.5, 2.5), (-r2, r2, 0.0), Z, (r2, r2, 0.0))
    s = faceops.split_faces(ell, refs(ell, Tag("l", "end")), plane, "split")
    assert is_valid(s.shape) and volume(s.shape) == pytest.approx(volume(ell.shape), rel=1e-9)
    above, below = faces(s, "split", "above"), faces(s, "split", "below")
    assert len(above) == 2 and len(below) == 1
    assert sum(area(f) for f in above) == pytest.approx(2 * 12.5) and area(below[0]) == pytest.approx(300 - 25)
    for f in above:
        assert all(dot(add(BRep_Tool.Pnt_s(v).Coord(), neg(plane.origin)), plane.n) >= -1e-9 for v in vertices_of(f))


def test_split_a_cylinder_side_at_mid_height():
    c = extrude("c", sketch_face("circle", {"r": 10}, WORLD), 20)
    s = faceops.split_faces(c, refs(c, Tag("c", "side")), Frame((0.0, 0.0, 10.0), X, Y, Z), "split")
    assert is_valid(s.shape) and volume(s.shape) == pytest.approx(volume(c.shape), rel=1e-9)
    assert len(faces(s, "c", "side")) == 2
    assert area(one(s, "split", "below")) == pytest.approx(2 * math.pi * 100) == area(one(s, "split", "above"))


@pytest.mark.parametrize("plane", [Frame((0.0, 0.0, 40.0), X, Y, Z), Frame((15.0, 0.0, 5.0), Y, Z, X)],
                         ids=["misses", "in_the_face_plane"])
def test_a_plane_that_does_not_cross_a_face_is_no_effect(plane):
    b = _box()
    with pytest.raises(KernelOpError, match=r"misses b\.side\[\+u\]") as err:
        faceops.split_faces(b, refs(b, Tag("b", "side", key="+u")), plane, "split")
    assert err.value.code == "no-effect"


def test_one_builder_equals_one_face_at_a_time():
    p = post()
    both = faceops.split_faces(p, refs(p, Tag("p", "side", key="+u"), Tag("p", "side", key="+v")), KNEE, "split")
    first = faceops.split_faces(p, refs(p, Tag("p", "side", key="+u")), KNEE, "split")
    each = faceops.split_faces(first, refs(first, Tag("p", "side", key="+v")), KNEE, "split")
    assert describe(both) == describe(each)


def test_split_reports_its_neighbours_modified_and_creases_only_its_own_edges():
    """SplitShape rebuilds every face whose edges it split (and reports the
    rest `Modified` into themselves); the edge between two pieces comes
    out smooth (CN), and the core marks it a crease (C0). The input body's
    edges are untouched."""
    p = post()
    side = one(p, "p", "side", "+u")
    section = BRepAlgoAPI_Section(side, gp_Pln(KNEE.ax3()), False)
    section.Build()
    op = BRepFeat_SplitShape(p.shape)
    for e in shapes_of(section.Generated(side)):
        op.Add(TopoDS.Edge(e), side)
    op.Build()
    a, b = [TopoDS.Face(s) for s in shapes_of(op.Modified(side))]
    shared = [e for e in edges_of(a) if any(e.IsSame(x) for x in edges_of(b))]
    assert len(shared) == 1 and BRep_Tool.Continuity_s(shared[0], a, b) == GeomAbs_CN
    neighbour = one(p, "p", "side", "+v")
    assert len(shapes_of(op.Modified(neighbour))) == 1 and not TopoDS.Face(shapes_of(op.Modified(neighbour))[0]).IsSame(neighbour)
    end = one(p, "p", "end")
    assert TopoDS.Face(shapes_of(op.Modified(end))[0]).IsSame(end)  # untouched: Modified into itself
    s = faceops.split_faces(p, refs(p, Tag("p", "side", key="+u")), KNEE, "split")
    lo, up = one(s, "split", "below"), one(s, "split", "above")
    crease = [e for e in edges_of(lo) if any(e.IsSame(x) for x in edges_of(up))]
    assert BRep_Tool.Continuity_s(crease[0], lo, up) == GeomAbs_C0


def _route_b(ts, face, plane):
    """The BOP splitter route: split the face with a large planar face on
    the plane, then rebuild the body with the pieces and the split edges."""
    x0, y0, z0, x1, y1, z1 = bounds(ts.shape)
    big = math.dist((x0, y0, z0), (x1, y1, z1)) + 10
    tool = BRepBuilderAPI_MakeFace(gp_Pln(plane.ax3()), -big, big, -big, big).Face()
    op = BRepAlgoAPI_Splitter()
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(face)
    tools.Append(tool)
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.Build()
    reshape = BRepTools_ReShape()
    _compound = compound_of
    pieces = [s for s in shapes_of(op.Modified(face)) if s.ShapeType() == TopAbs_FACE]
    if pieces:
        reshape.Replace(face, _compound(pieces))
    for e in edges_of(face):
        split = [s for s in shapes_of(op.Modified(e)) if s.ShapeType() == TopAbs_EDGE]
        if split:
            reshape.Replace(e, _compound(split))
    return reshape.Apply(ts.shape), reshape.History()


def test_the_bop_splitter_route_maps_a_face_to_a_compound_and_breaks_on_a_coplanar_plane():
    """Route B, not chosen: it keeps a box one valid solid of the same
    volume, but its history maps the face to one compound (not to its
    pieces, so `propagate` would drop its tags), and a plane in the face's
    own plane leaves an invalid solid that lost volume."""
    b = _box()
    side = one(b, "b", "side", "+u")
    shape, history = _route_b(b, side, Frame((0.0, 0.0, 4.0), X, Y, Z))
    assert is_valid(shape) and volume(shape) == pytest.approx(6000, rel=1e-9)
    images = shapes_of(history.Modified(side))
    assert [s.ShapeType().name for s in images] == ["TopAbs_COMPOUND"] and len(faces_of(images[0])) == 2
    broken, _ = _route_b(b, side, Frame((15.0, 0.0, 5.0), Y, Z, X))
    assert not is_valid(broken) and volume(broken) < 6000 - 1


# ============================================================================================
# 5. Draft
# ============================================================================================


def test_draft_one_side_of_a_box_both_signs():
    """Neutral at the bottom (n +z): +2deg moves side[+u] into the
    material, more with height; −2deg out of it. A face on the n side takes
    the positive OCCT angle with direction n."""
    b = _box()
    bottom = Frame((0.0, 0.0, 0.0), X, Y, Z)
    wedge = 20 * 10**2 / 2 * T2
    for a, vol in ((2, 6000 - wedge), (-2, 6000 + wedge)):
        d = faceops.draft(b, refs(b, Tag("b", "side", key="+u")), a, bottom, "draft")
        assert all(d.table.faces.values())
        assert is_valid(d.shape) and volume(d.shape) == pytest.approx(vol, rel=1e-9)
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        face = one(d, "b", "side", "+u")
        assert face.IsSame(one(d, "draft", "faces"))
        assert_plane(face, (c, 0, s), (15, 0, 0))
    # OCCT's own sign, pinned: direction +z, +2deg on a face above the neutral plane narrows
    op = BRepOffsetAPI_DraftAngle(b.shape)
    op.Add(one(b, "b", "side", "+u"), gp_Dir(*Z), math.radians(2), gp_Pln(bottom.ax3()))
    op.Build()
    assert volume(op.Shape()) == pytest.approx(6000 - wedge, rel=1e-9)


def test_draft_keeps_every_tag_and_drops_the_frame_of_a_fully_tilted_tag():
    b = _box()
    d = faceops.draft(b, refs(b, Tag("b", "side", key="+u")), 3, Frame((0.0, 0.0, 0.0), X, Y, Z), "draft")
    assert all(d.table.faces.values()) and every_face_tagged_once(b)
    assert d.table.faces[FaceKey(one(d, "b", "side", "+u"))] == {Tag("b", "side", key="+u"), Tag("draft", "faces")}
    assert Tag("b", "side", key="+u") not in d.frames and Tag("b", "end") in d.frames


def test_draft_a_face_the_neutral_plane_crosses():
    """Neutral at mid-height: the face has points on both sides. OCCT
    tilts it about its middle, in above and out below (pinned, the volume
    unchanged); since M2b Task 6 the core refuses it (spec §3.4: one face
    cannot narrow away from the plane both ways; split it there first)."""
    b = _box()
    mid = Frame((0.0, 0.0, 5.0), X, Y, Z)
    op = BRepOffsetAPI_DraftAngle(b.shape)
    op.Add(one(b, "b", "side", "+u"), gp_Dir(*Z), math.radians(2), gp_Pln(mid.ax3()))
    op.Build()
    assert is_valid(op.Shape()) and volume(op.Shape()) == pytest.approx(6000, rel=1e-9)
    with pytest.raises(KernelOpError, match=r"crosses b\.side\[\+u\]; a draft narrows away") as err:
        faceops.draft(b, refs(b, Tag("b", "side", key="+u")), 2, mid, "draft")
    assert err.value.code == "feature-failed"


POST_FOOT = 2560000 - (40 * 150**2 * T2 - 150**3 * T2**2 / 3)


def _split_post():
    p = post()
    return faceops.split_faces(p, refs(p, Tag("p", "side", key="+u"), Tag("p", "side", key="+v")), KNEE, "split")


def test_the_post_foot_in_one_draft():
    s = _split_post()
    below = [(f"split.below[p.side[{k}]]", resolve(s.table, Tag("split", "below", Tag("p", "side", key=k))))
             for k in ("+u", "+v")]
    d = faceops.draft(s, below, 2, KNEE, "taper")
    assert all(d.table.faces.values())
    assert is_valid(d.shape) and len(solids_of(d.shape)) == 1
    assert POST_FOOT == pytest.approx(2529943.200, abs=1e-3)
    assert volume(d.shape) == pytest.approx(POST_FOOT, rel=1e-9)
    floor = one(d, "p", "start")
    x0, y0, _, x1, y1, _ = bounds(floor)
    assert (x0, y0) == pytest.approx((-20, -20), abs=1e-6)
    assert (x1, y1) == pytest.approx((20 - 150 * T2,) * 2, abs=1e-6) and x1 == pytest.approx(14.76188, abs=1e-5)
    for key, axis in (("+u", X), ("+v", Y)):
        sides = faces(d, "p", "side", key)
        assert len(sides) == 2
        upper = one(d, "split", "above", source=Tag("p", "side", key=key))
        assert_plane(upper, axis, scale(20, axis))  # still at 20
        lower = one(d, "split", "below", source=Tag("p", "side", key=key))
        c, s_ = math.cos(math.radians(2)), math.sin(math.radians(2))
        assert_plane(lower, add(scale(c, axis), (0, 0, -s_)), add(scale(20, axis), (0, 0, 150)))
        assert any(lower.IsSame(f) for f in faces(d, "taper", "faces"))
    assert len(faces(d, "taper", "faces")) == 2


def test_the_post_foot_one_face_at_a_time():
    s = _split_post()
    first = faceops.draft(s, [("u", resolve(s.table, Tag("split", "below", Tag("p", "side", key="+u"))))], 2, KNEE, "t1")
    assert volume(first.shape) == pytest.approx(2560000 - 40 * 150**2 / 2 * T2, rel=1e-9)
    both = faceops.draft(first, [("v", resolve(first.table, Tag("split", "below", Tag("p", "side", key="+v"))))], 2, KNEE, "t2")
    assert all(both.table.faces.values())
    assert is_valid(both.shape) and volume(both.shape) == pytest.approx(POST_FOOT, rel=1e-9)


def test_without_the_crease_occt_drafts_the_coplanar_sibling_too():
    """Pinned OCCT behaviour: DraftAngle spreads a draft across a smooth
    edge, and SplitShape's split edge is smooth (CN), so drafting the
    below-pieces of a raw split tilts the upper pieces with them: a valid
    solid of the wrong volume (why `split_faces` creases its edges)."""
    p = post()
    sides = [one(p, "p", "side", "+u"), one(p, "p", "side", "+v")]
    section = BRepAlgoAPI_Section(compound_of(sides), gp_Pln(KNEE.ax3()), False)
    section.Build()
    op = BRepFeat_SplitShape(p.shape)
    for f in sides:
        for e in shapes_of(section.Generated(f)):
            op.Add(TopoDS.Edge(e), f)
    op.Build()
    below = [min((TopoDS.Face(x) for x in shapes_of(op.Modified(f))), key=lambda g: centroid(g)[2]) for f in sides]
    draft = BRepOffsetAPI_DraftAngle(op.Shape())
    for f in below:
        draft.Add(f, gp_Dir(*Z), math.radians(-2), gp_Pln(KNEE.ax3()))
    draft.Build()
    assert is_valid(draft.Shape()) and len(shapes_of(draft.ConnectedFaces(below[0]))) == 2
    assert volume(draft.Shape()) == pytest.approx(6706005.473, abs=1e-2)


def test_draft_an_oblique_face_sets_its_angle_from_the_pull_direction():
    """A +5deg tapered prism's side[+u], drafted 2deg (neutral at its
    start): OCCT sets the face's angle to 2deg from n (not 5 + 2), so the
    side stands steeper. Volume: the +u side at 2deg, the others at 5deg."""
    p = sweeps.tapered_prism("p", sk("rect"), 10, 5)
    d = faceops.draft(p, refs(p, Tag("p", "side", key="+u")), 2, Frame((0.0, 0.0, 0.0), X, Y, Z), "draft")
    assert all(d.table.faces.values())
    assert is_valid(d.shape)
    c, s = math.cos(math.radians(2)), math.sin(math.radians(2))
    assert_plane(one(d, "p", "side", "+u"), (c, 0, s), (15, 0, 0))
    expected = simpson(lambda z: (30 - z * (T5 + T2)) * (20 - 2 * z * T5), 0, 10)
    assert volume(d.shape) == pytest.approx(expected, rel=1e-9)


def _filleted_split():
    """The box with the +u|+v edge filleted (r 3), then +u, +v and the
    fillet face split at z = 4: the review's probe 7."""
    b = _box()
    shared = [e for e in edges_of(one(b, "b", "side", "+u")) if any(e.IsSame(x) for x in edges_of(one(b, "b", "side", "+v")))]
    f = fillet(b, shared, 3, "f")
    return faceops.split_faces(f, refs(f, Tag("b", "side", key="+u"), Tag("b", "side", key="+v"), Tag("f", "faces")),
                               Frame((0.0, 0.0, 4.0), X, Y, Z), "s")


def test_draftangle_spreads_across_a_tangent_edge_and_reports_the_face_generated():
    """Pinned OCCT behaviour: drafting the below piece of +u alone also
    tilts the fillet face (tangent to it) and, through it, +v's below piece;
    DraftAngle reports those as `Generated`, which `propagate` never reads."""
    s = _filleted_split()
    piece = one(s, "s", "below", source=Tag("b", "side", key="+u"))
    op = BRepOffsetAPI_DraftAngle(s.shape)
    op.Add(piece, gp_Dir(*Z), math.radians(-2), gp_Pln(Frame((0.0, 0.0, 4.0), X, Y, Z).ax3()))
    op.Build()
    spread = [k for k in s.table.faces if not k.face.IsSame(piece) and shapes_of(op.Generated(k.face))]
    labels = {str(t) for k in spread for t in s.table.faces[k]}
    assert "f.faces" in labels and "b.side[+v]" in labels


def test_draft_refuses_to_tilt_a_face_nobody_named():
    s = _filleted_split()
    with pytest.raises(KernelOpError, match=r"drafting s\.below\[b\.side\[\+u\]\] also tilts .*f\.face\[b\.side\[\+u\], b\.side\[\+v\]\].*"
                                            r"a smooth fillet \(s\.below\[f\.face\[b\.side\[\+u\], b\.side\[\+v\]\]\]\) joins it; drafting it would "
                                            r"also tilt the fillet, which cannot be drafted; remove or split around the fillet "
                                            r"first") as err:
        faceops.draft(s, refs(s, Tag("s", "below", Tag("b", "side", key="+u"))), 2, Frame((0.0, 0.0, 4.0), X, Y, Z), "d")
    assert err.value.code == "feature-failed"


def _split_side_at_3():
    b = _box()
    return faceops.split_faces(b, refs(b, Tag("b", "side", key="+u")), Frame((0.0, 0.0, 3.0), X, Y, Z), "s1")


@pytest.mark.parametrize("pieces", [("below",), ("below", "above")], ids=["one_beside_its_sibling", "both_siblings"])
def test_drafting_pieces_of_one_split_face_about_another_plane_fails(pieces):
    """The review's probe 9: `side[+u]` split at z = 3, drafted about z = 0.
    Its below piece alone would leave the plane it shares with its sibling
    at the crease (an invalid solid); both pieces together OCCT cannot build.
    `feature-failed` either way, never a wrong solid; since M2b Task 6 it
    is refused before building, saying why."""
    s = _split_side_at_3()
    with pytest.raises(KernelOpError, match="lie in one plane and meet along an edge 3mm off the neutral plane") as err:
        faceops.draft(s, refs(s, *(Tag("s1", p) for p in pieces)), 2, Frame((0.0, 0.0, 0.0), X, Y, Z), "d")
    assert err.value.code == "feature-failed"


def test_draft_and_split_refuse_to_leave_a_face_untagged(monkeypatch):
    """The completeness guard: a history that leaves a result face
    untagged, when every input face was tagged, is `feature-failed`."""
    from aicad.refs.tags import TagTable

    def lossy(propagate):
        def run(table, *args, **kwargs):
            out = propagate(table, *args, **kwargs)
            first = next(iter(out.faces))
            return TagTable({**out.faces, first: frozenset()}, out.last_change, out.history)
        return run

    monkeypatch.setattr(faceops, "propagate", lossy(faceops.propagate))
    b = _box()
    with pytest.raises(KernelOpError, match="leaves 1 face untagged") as err:
        faceops.draft(b, refs(b, Tag("b", "side", key="+u")), 2, Frame((0.0, 0.0, 0.0), X, Y, Z), "d")
    assert err.value.code == "feature-failed"
    with pytest.raises(KernelOpError, match="leaves 1 face untagged"):
        faceops.split_faces(b, refs(b, Tag("b", "side", key="+u")), Frame((0.0, 0.0, 4.0), X, Y, Z), "s")


def test_a_face_parallel_to_the_neutral_plane_cannot_be_drafted():
    b = _box()
    with pytest.raises(KernelOpError, match=r"b\.end is parallel to the neutral plane") as err:
        faceops.draft(b, refs(b, Tag("b", "end")), 2, Frame((0.0, 0.0, 0.0), X, Y, Z), "draft")
    assert err.value.code == "feature-failed"
    op = BRepOffsetAPI_DraftAngle(b.shape)  # OCCT's own refusal, pinned
    op.Add(one(b, "b", "end"), gp_Dir(*Z), math.radians(2), gp_Pln(WORLD.ax3()))
    assert not op.AddDone() and op.Status().name == "Draft_FaceRecomputation"


def test_a_curved_face_is_not_planar():
    """A cylinder's side drafts along its axis (freeform round two); pulled across it, it is curved across the pull,
    with no line to tilt about."""
    c = extrude("c", sketch_face("circle", {"r": 10}, WORLD), 20)
    with pytest.raises(KernelOpError, match=r"c\.side is curved across the pull") as err:
        faceops.draft(c, refs(c, Tag("c", "side")), 2, Frame((0.0, 0.0, 0.0), Y, Z, X), "draft")
    assert err.value.code == "not-planar"


def test_steep_drafts():
    """Side[+u] of the 30 x 20 x 10 box, neutral at its top edge: at 60deg
    and 70deg the face reaches x = 15 − 10·tan a = −2.32 and −12.47 at the
    bottom, still inside the body: valid, with the wedge's volume. At 75deg
    it would pass the −u side (x = −22.3 < −15): OCCT's builder is not done
    (`Shape()` raises), and the core says `feature-failed`."""
    b = _box()
    top = Frame((0.0, 0.0, 10.0), X, Y, Z)
    for a in (60, 70):
        d = faceops.draft(b, refs(b, Tag("b", "side", key="+u")), a, top, "draft")
        assert is_valid(d.shape) and volume(d.shape) == pytest.approx(6000 - 20 * 50 * math.tan(math.radians(a)), rel=1e-9)
    steep = BRepOffsetAPI_DraftAngle(b.shape)
    steep.Add(one(b, "b", "side", "+u"), gp_Dir(*Z), math.radians(-75), gp_Pln(top.ax3()))
    steep.Build()
    assert not steep.IsDone()
    with pytest.raises(KernelOpError, match=r"draft 75deg failed: b\.side\[\+u\] cannot tilt 75deg; its neighbour "
                                            r"b\.start would have to shrink past zero") as err:
        faceops.draft(b, refs(b, Tag("b", "side", key="+u")), 75, top, "draft")
    assert err.value.code == "feature-failed"


# ============================================================================================
# 6. MakeBox against MakePrism: split and drafted
# ============================================================================================


def describe(ts):
    fs = [_face_description(k.face, tags) for k, tags in ts.table.faces.items()]
    fs.sort(key=_sort_key)
    return {"volume": _round(volume(ts.shape)), "bounds": _round_all(bounds(ts.shape)), "faces": fs}


def _foot(p):
    s = faceops.split_faces(p, refs(p, Tag("p", "side", key="+u"), Tag("p", "side", key="+v")), KNEE, "split")
    below = [(k, resolve(s.table, Tag("split", "below", Tag("p", "side", key=k)))) for k in ("+u", "+v")]
    return faceops.draft(s, below, 2, KNEE, "taper")


def test_the_box_post_and_the_prism_post_split_and_draft_alike():
    sf = sketch_face("rect", {"du": 40, "dv": 40}, WORLD)
    boxed, prism = extrude("p", sf, 1600), extrude("p", dataclasses.replace(sf, primitive=None), 1600)
    assert describe(boxed) == describe(prism)
    assert describe(_split_post_of(boxed)) == describe(_split_post_of(prism))
    a, b = describe(_foot(boxed)), describe(_foot(prism))
    assert a == b
    assert a["volume"] == pytest.approx(POST_FOOT, abs=1e-6)


def _split_post_of(p):
    return faceops.split_faces(p, refs(p, Tag("p", "side", key="+u"), Tag("p", "side", key="+v")), KNEE, "split")


# ============================================================================================
# 7. A coplanar merge after a split
# ============================================================================================


def test_a_later_fuse_merges_the_split_pieces_back():
    """A boss fused on the post's `end`: UnifySameDomain, as `fuse` ran it
    before M2b Task 5, merges each pair of coplanar split pieces back into
    one face (the split is undone), and the source and piece tags then
    name that one face. (Since Task 5 `fuse` keeps the split edges:
    `tests/kernel/test_split.py`.)"""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from aicad.kernel.history import propagate
    s = _split_post()
    boss = extrude("boss", sketch_face("rect", {"du": 10, "dv": 10}, Frame((0.0, 0.0, 1600.0), X, Y, Z)), 5)
    op = BRepAlgoAPI_Fuse(s.shape, boss.shape)
    table = propagate(s.table.union(boss.table), op, op.Shape(), "boss")
    unify = ShapeUpgrade_UnifySameDomain(op.Shape(), True, True, True)
    unify.Build()
    f = TaggedShape(unify.Shape(), propagate(table, unify.History(), unify.Shape(), "boss"))
    assert len(faces(f, "p", "side", "+u")) == 1
    merged = one(f, "p", "side", "+u")
    assert merged.IsSame(one(f, "split", "below", source=Tag("p", "side", key="+u")))
    assert merged.IsSame(one(f, "split", "above", source=Tag("p", "side", key="+u")))
    assert area(merged) == pytest.approx(40 * 1600)


def test_keep_shape_keeps_the_split_edges_through_unify_same_domain():
    """`ShapeUpgrade_UnifySameDomain.KeepShape(edge)` keeps a split edge:
    with every split edge kept, the pieces survive the merge."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from aicad.kernel.history import propagate
    s = _split_post()
    boss = extrude("boss", sketch_face("rect", {"du": 10, "dv": 10}, Frame((0.0, 0.0, 1600.0), X, Y, Z)), 5)
    op = BRepAlgoAPI_Fuse(s.shape, boss.shape)
    table = propagate(s.table.union(boss.table), op, op.Shape(), "boss")
    unify = ShapeUpgrade_UnifySameDomain(op.Shape(), True, True, True)
    for tag in (Tag("p", "side", key="+u"), Tag("p", "side", key="+v")):
        lo, up = [k.face for k in table.faces_with(Tag("split", "below", tag))][0], \
                 [k.face for k in table.faces_with(Tag("split", "above", tag))][0]
        for e in edges_of(lo):
            if any(e.IsSame(x) for x in edges_of(up)):
                unify.KeepShape(e)
    unify.Build()
    merged = propagate(table, unify.History(), unify.Shape(), "boss")
    assert is_valid(unify.Shape())
    assert len(merged.faces_with(Tag("p", "side", key="+u"))) == 2
    assert len(merged.faces_with(Tag("p", "side", key="+v"))) == 2


# ============================================================================================
# Guards: 40 faces in one split and one draft (M2a review finding 5)
# ============================================================================================


def _forty_gon():
    points = [(20 * math.cos(2 * math.pi * i / 40), 20 * math.sin(2 * math.pi * i / 40)) for i in range(40)]
    return extrude("g", sketch_face("polygon", {"points": points}, WORLD), 30)


def test_split_and_draft_forty_faces_in_time():
    import time
    g = _forty_gon()
    sides = [(f"g.side[{i}]", resolve(g.table, Tag("g", "side", key=i))) for i in range(40)]
    t0 = time.process_time()
    s = faceops.split_faces(g, sides, Frame((0.0, 0.0, 10.0), X, Y, Z), "split")
    t1 = time.process_time()
    below = [(f"split.below[g.side[{i}]]", resolve(s.table, Tag("split", "below", Tag("g", "side", key=i)))) for i in range(40)]
    d = faceops.draft(s, below, 2, Frame((0.0, 0.0, 10.0), X, Y, Z), "taper")
    t2 = time.process_time()
    assert len(faces(s, "split", "below")) == 40 and len(faces(d, "taper", "faces")) == 40
    apothem = 20 * math.cos(math.pi / 40)
    section = lambda s_: 40 * (apothem - s_) ** 2 * math.tan(math.pi / 40)  # noqa: E731
    expected = 20 * section(0) + simpson(lambda z: section((10 - z) * T2), 0, 10)
    assert is_valid(d.shape) and volume(d.shape) == pytest.approx(expected, rel=1e-9)
    assert t1 - t0 < 1.0 and t2 - t1 < 1.0, (t1 - t0, t2 - t1)
