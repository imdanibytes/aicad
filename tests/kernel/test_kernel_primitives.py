"""The kernel's shared primitives, each on the smallest model that shows what it is for: a boolean that did not finish
fails what reads it, one solid-acceptance rule, a try's tools dropped with it, a body asked for before it is made."""
import gzip
import math
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeTorus
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax2, gp_Ax3, gp_Cone, gp_Cylinder, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopoDS import TopoDS_Compound
from shapely.geometry import box as rect

from aicad import (
    Assembly, Box, Cylinder, Datum, Extrude, Fillet, Holes, Part, Sketch, Spine, Split, Sweep,
    Thread, WrenchFlats, build, drill, hole, mm, rests, thread,
)
from aicad.catalog import M5
from aicad.core.graph import AicadError, ModelError
from aicad.kernel import boolean, equal_rounds, feature_apply, nondestructive, op_guards, ops
from aicad.kits.mech.kernel import split_bores
from aicad.kernel.envelope import _envelope
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import InSolid, bounds, bounds_in, faces_of, solids_of, sound_solid, volume
from aicad.kernel.fillet_heal import extended
from aicad.kernel.frames import face_frame
from aicad.kits.sheet.kernel.nest import NestItem, nest
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import TagTable
from tests.helpers import counted


def near(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b, strict=True))


# --- booleans (#204, #156) ----------------------------------------------------------------------------------------


def _pair():
    return (BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape(),
            BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(5, 5, -1), gp_Dir(0, 0, 1)), 2.0, 12.0).Shape())


@pytest.mark.parametrize("op", ["nd_common", "nd_cut", "nd_fuse", "nd_split"])
def test_a_boolean_that_does_not_finish_is_never_an_empty_result(op, monkeypatch):
    class NotDone:
        def __getattr__(self, name):
            return lambda *args: False

    for kind in ("Common", "Cut", "Fuse", "Splitter"):
        monkeypatch.setattr(nondestructive, f"BRepAlgoAPI_{kind}", NotDone)
    with pytest.raises(nondestructive.BooleanFailed) as err:
        getattr(nondestructive, op)(*_pair())
    assert err.value.code == "feature-failed"


def test_what_two_shapes_share_leaves_them_as_they_were(tmp_path):
    def written(shape):
        path = tmp_path / "shape.brep"
        BRepTools.Write_s(shape, str(path))
        return path.read_bytes()

    a, b = _pair()
    before = written(a), written(b)
    assert nondestructive.shared_volume(a, b) == pytest.approx(math.pi * 4 * 10, rel=1e-9)
    for op in (nondestructive.nd_cut, nondestructive.nd_fuse, nondestructive.nd_split):
        op(a, b)
    assert (written(a), written(b)) == before


def _bends(turn: float, shift: float):
    """Two bends of a 2.9mm rod from nearly one disc, 100 and 70 degrees long, the shorter turned and shifted."""
    def bend(angle, turned=0.0, y=0.0):
        t = math.radians(turned)
        axes = gp_Ax2(gp_Pnt(13.05 * (1 - math.cos(t)), y - 13.05 * math.sin(t), 0), gp_Dir(0, 0, 1),
                      gp_Dir(math.cos(t), math.sin(t), 0))
        return BRepPrimAPI_MakeTorus(axes, 13.05, 1.45, math.radians(angle)).Shape()

    return bend(100), bend(70, turn, shift)


def _rods(angle: float, off: float):
    """Two 4mm rods 60mm long that cross at their middles, `off` apart."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return tuple(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(-30 * x, -30 * y, z), gp_Dir(x, y, 0)), 2, 60).Shape()
                 for x, y, z in ((1, 0, 0), (c, s, off)))


@pytest.mark.parametrize("pair, shared", [
    *(((_bends, 5, shift), 79.0) for shift in (0.0005, 0.005, 0.0155, 0.0165)),
    *(((_rods, angle, off), 16 / 3 * 2 ** 3 / math.sin(math.radians(angle))) for angle, off in
      ((90, 0), (30, 1e-13), (12, -1e-14), (9, 1e-12)))])
def test_round_bodies_of_one_radius_share_what_they_share(pair, shared):
    """OCCT-1110: the overlap of two such, their centre lines meeting, came back empty or whole. The rods' is
    Steinmetz's, 16/3 r3 over the sine of their angle; the bends' that of the shifts where OCCT finds it."""
    make, *how = pair
    a, b = make(*how)
    assert volume(nondestructive.nd_common(a, b).Shape()) == pytest.approx(shared, rel=0.01)
    assert volume(nondestructive.nd_cut(a, b).Shape()) == pytest.approx(volume(a) - shared, rel=0.01)
    assert volume(nondestructive.nd_fuse(a, b).Shape()) == pytest.approx(volume(a) + volume(b) - shared, rel=0.01)


def test_a_lost_overlap_no_nudge_finds_is_a_failure(monkeypatch):
    a, b = _rods(30, 0)
    apart = nondestructive.nd_common(a, BRepPrimAPI_MakeBox(gp_Pnt(50, 0, 0), gp_Pnt(60, 1, 1)).Shape())
    monkeypatch.setattr(nondestructive, "_made", lambda *_, **__: apart)
    with pytest.raises(nondestructive.BooleanFailed):
        nondestructive.nd_common(a, b)


def test_opencascades_own_exceptions_are_the_features_failure_and_a_bug_is_not():
    with pytest.raises(KernelOpError) as err, op_guards.kernel_faults_of("part.f"):
        gp_Dir(0, 0, 0)
    assert err.value.path == "part.f" and "OpenCascade failed" in err.value.message
    with pytest.raises(ZeroDivisionError), op_guards.kernel_faults_of("part.f"):
        1 / 0


# --- one valid solid (#162) ---------------------------------------------------------------------------------------


def test_a_sound_solid_is_one_and_the_right_way_out():
    cube = BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape()
    two, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(two)
    builder.Add(two, cube)
    builder.Add(two, BRepPrimAPI_MakeBox(gp_Pnt(20, 0, 0), 1.0, 1.0, 1.0).Shape())
    assert sound_solid(cube)
    assert not sound_solid(cube.Reversed()) and not sound_solid(two) and not sound_solid(faces_of(cube)[0])


# --- a sweep's caps (#154) ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("spine, stations", [
    ([(0, 0, 0), (0, 0, 50)], ()),
    ([(0, 0, 0), (0, 0, 50), (40, 0, 50)], ()),
    ([(0, 0, 0), (0, 0, 50)], (30,)),
], ids=["straight", "bent", "last section short of the end"])
def test_a_sweeps_end_has_the_frame_of_the_face_there(spine, stations):
    class Rod(Part):
        def build(self):
            path = Spine.lines([tuple(c * mm for c in p) for p in spine], bend=15 * mm)
            first = Sketch.rect(10 * mm, 6 * mm)
            more = {"sections": [(at * mm, Sketch.rect(8 * mm, 5 * mm)) for at in stations]} if stations else {}
            self.s = Sweep(first, path, **more)

    body = evaluate(Rod()).body
    for role in ("start", "end"):
        [(tag, frame)] = [(t, f) for t, f in body.frames.items() if t.role == role]
        [face] = [k.face for k, tags in body.table.faces.items() if tag in tags]
        real = face_frame(face)
        assert near(frame.origin, real.origin, 1e-5) and near(frame.n, real.n, 1e-9), role


# --- drilling away from the origin (#155) --------------------------------------------------------------------------


class Channel(Part):
    """A C: a floor and a roof, its mouth on +x, its middle where the mate stands."""

    def build(self):
        self.bot = Box(50 * mm, 40 * mm, 10 * mm)
        self.back = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.bot.top, offset=(-20 * mm, 0 * mm)), 40 * mm)
        self.up = Datum.offset(self.bot.bottom, -40 * mm)
        self.top = Extrude(Sketch.rect(50 * mm, 40 * mm).on(self.up), 10 * mm)


class Mate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 6 * mm)
        self.h = Holes(hole.clearance(M5), at=[(0 * mm, 0 * mm)]).through(self.body.top)


@pytest.mark.parametrize("z", [0, 1000, -1000])
def test_a_drill_starts_on_the_same_wall_wherever_the_assembly_stands(z):
    class Rig(Assembly):
        def build(self):
            self.target = Channel().at(0 * mm, 0 * mm, z * mm)
            self.mate = Mate().at(10 * mm, 0 * mm, (12 + z) * mm)
            drill(self.target, "taps", hole.tapped(M5), depth=8 * mm, under=self.mate.h)

    [frame] = evaluate(Rig()).children["target"].drilled.values()
    assert near(frame.origin, (0, 0, 30)) and near(frame.n, (0, 0, -1))


# --- split bores (#164), cones (#165), nesting (#166) ---------------------------------------------------------------


def _built(shape):
    body = TaggedShape(shape, TagTable({}), {})
    return SimpleNamespace(body=body, local_body=body)


def test_a_shaft_is_no_half_bore():
    shaft = BRepPrimAPI_MakeCylinder(5.0, 20.0).Shape()
    assert split_bores.stretches(_built(shaft), (0, 0, 0), (0, 0, 1), 5.0) == []


def test_a_short_face_inside_a_long_one_does_not_end_the_stretch():
    faces, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(faces)
    for z0, z1, u0, u1 in ((0, 30, 0, 1), (5, 10, 1, 1.5), (20, 25, 1.5, 2)):
        builder.Add(faces, BRepBuilderAPI_MakeFace(gp_Cylinder(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 5.0),
                                                   u0 * math.pi, u1 * math.pi, z0, z1).Face().Reversed())
    [half] = split_bores.stretches(_built(faces), (0, 0, 0), (0, 0, 1), 5.0)
    assert (half.t0, half.t1, half.faces) == (0, 30, 3) and half.turn == pytest.approx(2 * math.pi)


@pytest.mark.parametrize("semi", [30, -30])
@pytest.mark.parametrize("side", [1, -1])
def test_a_cone_grows_to_its_apex_and_no_further(semi, side):
    a = math.radians(semi)
    cone = gp_Cone(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), a, 5.0)
    apex = -5.0 / math.sin(a)
    face = BRepBuilderAPI_MakeFace(cone, 0.0, 2 * math.pi, *sorted((apex + side, apex + 5 * side))).Face()
    grown = extended(face, [(x, y, z) for x in (-10, 10) for y in (-10, 10) for z in (-20, 20)])
    _, _, v0, v1 = BRepTools.UVBounds_s(grown)
    assert (v0 if side > 0 else v1) == pytest.approx(apex) and v0 < v1
    assert abs(BRepAdaptor_Surface(grown).Value(0.0, v1 if side > 0 else v0).Z()) > 20  # past the box


@pytest.mark.parametrize("gap", [0.0, 1e-7, 3.0])
def test_nested_parts_never_lie_over_each_other(gap):
    got = nest([NestItem(id=f"P{k}", polygon=rect(0, 0, 20, 10)) for k in range(4)], (50, 30), gap)
    placed = [p.polygon for s in got.sheets for p in s.placed]
    assert len(placed) == 4 and len(got.sheets) == 1
    for i, a in enumerate(placed):
        for b in placed[:i]:
            assert a.intersection(b).area < 1e-3 and a.distance(b) >= gap - 1e-5


def test_a_negative_gap_is_refused():
    with pytest.raises(AicadError):
        nest([], (50, 30), -1.0)


# --- every hole of a Holes (#67) -----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [4 * mm, hole.clearance(M5)], ids=["diameter", "spec"])
@pytest.mark.parametrize("at, missed", [([(0, 0), (50, 0)], 1), ([(50, 0), (0, 0)], 0)])
def test_a_hole_that_misses_the_part_is_named_though_another_cuts(spec, at, missed):
    class Plate(Part):
        def build(self):
            self.base = Box(42 * mm, 42 * mm, 3 * mm)
            self.h = Holes(spec, at=[(u * mm, v * mm) for u, v in at]).through(self.base.top)

    [error] = [d for d in build(Plate()).diagnostics if d.level == "error"]
    assert error.code == "no-effect" and f"hole {missed} at (50, 0)mm" in error.message
    assert "does not reach the body" in error.message


def test_holes_that_merge_are_each_drilled():
    class Plate(Part):
        def build(self):
            self.base = Box(42 * mm, 42 * mm, 3 * mm)
            self.h = Holes(4 * mm).through([self.base.top, self.base.bottom])

    assert volume(evaluate(Plate()).body.shape) == pytest.approx(42 * 42 * 3 - math.pi * 4 * 3)


# --- a body asked for before it is made (#157) ---------------------------------------------------------------------


def _on(datum):
    return Sketch.rect(4 * mm, 4 * mm).on(datum)


@pytest.mark.parametrize("make", [
    lambda d: Holes(hole.clearance(M5), at=[(0 * mm, 0 * mm)]).through(d),
    lambda d: Holes(4 * mm, at=[(0 * mm, 0 * mm)]).through(d),
    lambda d: Extrude(_on(d), 5 * mm, cut=True),
    lambda d: WrenchFlats(8 * mm, 5 * mm).on(d),
], ids=["spec holes", "holes", "cut", "flats"])
def test_a_feature_that_works_on_a_body_needs_one(make):
    class Bodyless(Part):
        def build(self):
            self.d = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
            self.f = make(self.d)

    with pytest.raises(ModelError) as err:
        evaluate(Bodyless())
    assert (err.value.code, err.value.path) == ("needs-body", "bodyless.f")


# --- smooth edges (#167) -------------------------------------------------------------------------------------------


def test_edges_between_leaves_out_the_smooth_ones(monkeypatch):
    class Block(Part):
        def build(self):
            self.b = Box(20 * mm, 20 * mm, 10 * mm)
            self.mid = Datum.offset(self.b.bottom, -5 * mm)
            self.s = Split(self.b.right, at=self.mid)
            self.f = Fillet(edges_between=(self.s.above, self.b.side), r=1 * mm)

    given = []
    real = feature_apply.fillet
    monkeypatch.setattr(feature_apply, "fillet", lambda body, edges, *a, **k: given.append(
        [bool(feature_apply.smooth_edges(body.shape, edges).Contains(e)) for e in edges]) or real(body, edges, *a, **k))
    evaluate(Block())
    assert given and not any(given[0])


# --- a taper's envelope (#168), local bounds (#172), a cut's key (#170) ----------------------------------------------


def test_a_tapered_threads_envelope_is_its_cone():
    spec = thread.npt("3/4")

    class Nipple(Part):
        def build(self):
            self.cyl = Cylinder(spec.major_d / 2, 20 * mm)
            self.th = Thread(spec, length=15 * mm).on(self.cyl.top)

    built = evaluate(Nipple())
    assert volume(_envelope(built, built.body.shape)) == pytest.approx(volume(built.body.shape), rel=1e-6)


def test_bounds_in_reads_a_placed_shape_without_moving_it():
    cube = BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape()
    got = bounds_in(cube, gp_Ax3(gp_Pnt(10, 20, 30), gp_Dir(1, 0, 0), gp_Dir(0, 1, 0)))
    assert near(got, (-20, -30, -10, 0, 0, 0)) and near(bounds(cube), (0, 0, 0, 10, 20, 30), 1e-3)


def test_a_placement_reads_the_same_in_a_key_whatever_its_float_noise():
    def moved(y):
        t = gp_Trsf()
        t.SetTranslation(gp_Vec(1.0, y, 2.0))
        return str(boolean._matrix(t))

    assert moved(-0.0) == moved(0.0) == moved(1e-12) != moved(1e-6)


# --- tries that are thrown away (#169) -----------------------------------------------------------------------------


@pytest.mark.parametrize("cut", [False, True])
def test_a_pattern_applied_again_one_at_a_time_notes_each_tool_once(cut, monkeypatch):
    class Studs(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.boss = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top)
                                .at_each([(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]), 5 * mm, cut=cut)

    real = feature_apply._apply_batch

    def fails(*args):
        real(*args)
        raise KernelOpError("f", "made to fail")

    monkeypatch.setattr(feature_apply, "_apply_batch", fails)
    token = op_guards.tool_boxes.set({})
    try:
        part = Studs()
        part.record()
        body = None
        for feature in part.features:
            body = feature_apply._apply(feature, body, {}, {})
        boxes = op_guards.tool_boxes.get()
    finally:
        op_guards.tool_boxes.reset(token)
    assert [len(v) for (f, _), v in boxes.items() if f is part.boss] == [1, 1]


# --- resting on a feature (#174) -----------------------------------------------------------------------------------


def test_a_part_rests_on_one_feature_of_another():
    class Base(Part):
        def build(self):
            self.plate = Box(40 * mm, 40 * mm, 5 * mm)
            self.pad = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.plate.top), 3 * mm)

    class Block(Part):
        def build(self):
            self.b = Box(10 * mm, 10 * mm, 10 * mm)

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block().at(0 * mm, 0 * mm, 20 * mm)
            rests(self.block, on=[self.base.pad])

    assert bounds(evaluate(Stack()).children["block"].body.shape)[2] == pytest.approx(8, abs=1e-3)


def test_a_line_through_a_solid_crosses_where_material_begins_and_ends():
    """#187, #207: raw hits were counted for in and out, and a graze of a cylinder's side (one hit) or a face boundary
    met twice made air read as material and material as a gap."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Pnt

    from aicad.kernel.faces import InSolid

    halves = [BRepPrimAPI_MakeBox(gp_Pnt(x, -5, 0), gp_Pnt(x + 5, 5, 10)).Shape() for x in (-10, -5)]
    seamed = InSolid(BRepAlgoAPI_Fuse(*halves).Shape())
    assert seamed.crossings((-5.0, 0.0, 12.0), (0.0, 0.0, -1.0)) == pytest.approx([2.0, 12.0])  # down the seam
    assert seamed.crossings((-20.0, 0.0, 5.0), (1.0, 0.0, 0.0)) == pytest.approx([10.0, 20.0])
    rod = InSolid(BRepPrimAPI_MakeCylinder(5.0, 10.0).Shape())
    assert rod.crossings((-20.0, 5.0, 5.0), (1.0, 0.0, 0.0)) == []  # along its side
    assert rod.hits((-20.0, 5.0, 5.0), (1.0, 0.0, 0.0)) == pytest.approx([20.0], abs=1e-3)
    assert rod.crossings((-20.0, 0.0, 5.0), (1.0, 0.0, 0.0)) == pytest.approx([15.0, 25.0])


def test_a_join_whose_merged_faces_cannot_be_checked_keeps_them_apart():
    """OCCT-1111: the check of a join is a boolean too. One OpenCascade can't make refuses the result it was to check,
    as a wrong one does, and the join falls back to its faces unmerged; it isn't the join that failed."""
    ones, checked = [op_guards.box(name, 10.0, 10.0, 10.0, at=(x, 0, 0)) for name, x in (("a", 0), ("b", 10))], []

    def sound(before, tool, after, feature, what):
        checked.append(len(faces_of(after)))
        if len(checked) == 1:
            raise nondestructive.BooleanFailed("cut one shape by another")

    joined = ops.fuse(*ones, "b", sound=sound)
    assert checked == [6, 10] and len(faces_of(joined.shape)) == 10


def test_a_point_is_placed_by_the_lines_that_meet_no_edge(tmp_path):
    """OCCT-1112: a line that meets an edge says nothing, so another is taken; OCCT's classifier, asked instead, calls
    this point 4mm deep in a tray's boss outside it. Its line in round numbers meets the boss's rim."""
    data = Path(__file__).parents[1] / "occt" / "data" / "occt_1112_tray.brep.gz"
    file = tmp_path / "tray.brep"
    file.write_bytes(gzip.decompress(data.read_bytes()))
    tray = TopoDS_Compound()
    assert BRepTools.Read_s(tray, str(file), BRep_Builder())
    held = InSolid(solids_of(tray)[0])
    assert all(held.inside((x, y, z)) for x in (-26.5, 26.5) for y in (-24, 24) for z in (3, 5, 7))
    assert not held.inside((26.5, -24, 9)) and not held.inside((0, 0, 5))


def test_a_drilled_plate_is_checked_against_its_drills_once_a_hole(monkeypatch):
    """OCCT-1110's check, on a plate less its own drills: a hole and its drill share one centre line, so one point
    each says whether the boolean kept them, and only the drill whose box holds it is asked. Points about every place
    and every drill asked of each made 2,500 holes take over ten minutes."""
    plate = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 60, 60, 2).Shape()
    drills = [BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(5 + 10 * i, 5 + 10 * j, -1), gp_Dir(0, 0, 1)), 1.5, 4).Shape()
              for i in range(6) for j in range(6)]
    drilled = nondestructive.nd_cut(plate, *drills).Shape()
    steps = Counter()
    counted(monkeypatch, steps, equal_rounds.InSolid, "inside")
    assert volume(nondestructive.nd_common(drilled, *drills).Shape()) == pytest.approx(0, abs=1e-6)
    assert steps["inside"] == 2 * 36  # the plate and the one drill, a hole; nothing left to ask in the empty result


def test_the_lands_of_one_shaft_are_one_round(monkeypatch):
    """#387: a slotted shaft's lands lie on one cylinder, and so share its centre line: one point says whether a boolean
    kept them. Each land paired with every other asked 2,700 points of a 36-tooth ring gear, 19,800 of a 99-tooth one."""
    shaft = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10, 8).Shape()
    slots = [BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(10 * math.cos(a), 10 * math.sin(a), -1), gp_Dir(0, 0, 1)), 1, 10).Shape()
             for a in (math.tau * k / 12 for k in range(12))]
    slotted = nondestructive.nd_cut(shaft, *slots).Shape()
    steps = Counter()
    counted(monkeypatch, steps, equal_rounds.InSolid, "inside")
    assert volume(nondestructive.nd_common(slotted, shaft).Shape()) == pytest.approx(volume(slotted), rel=1e-6)
    assert steps["inside"] == 3  # the slotted shaft, the whole one, and what they share
