"""Extrude(..., twist=) (G2a Task 1, spec §1.1): exact helicoid sides by MakePipeShell with a straight spine and a
helical auxiliary spine, Extrude's roles, the end frame turned by the twist, a herringbone as one sweep (twist over
the first half, back over the second; fix round 1), the roles through later features, and the refusals."""
import math
from collections import Counter

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

from aicad import Box, Extrude, Part, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel import nondestructive, sweeps
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_planar, is_valid, solids_of, volume
from aicad.tree import feature_args
from aicad.kernel.frames import Frame
from aicad.kernel.sketch import sketch_face
from aicad.kits import mech
from aicad.refs.tags import Tag
from tests.helpers import counted
from tests.helix.parts import SPEC, ChamferedTwistedRect, Herringbone, Twisted, TwistedHub, TwistedRect
from tests.kernel.invariants import assert_all_faces_tagged

WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _area() -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    sk = mech.gear_sketch(SPEC)
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sketch_face(sk.kind, sk.dims, WORLD).face, props)
    return props.Mass()


def test_a_twisted_gear_is_one_valid_solid_of_the_sections_volume():
    built = evaluate(Twisted())
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    assert volume(built.body.shape) == pytest.approx(_area() * 8, rel=1e-4)
    assert_all_faces_tagged(built.body)


def test_its_faces_keep_extrudes_roles():
    p = Twisted()
    built = evaluate(p)
    assert len(built.faces(p.teeth.start)) == 1 and len(built.faces(p.teeth.end)) == 1
    assert len(built.faces(p.teeth.side["flank_0_cw"])) == 1
    assert len(built.faces(p.teeth.side)) == len(faces_of(built.body.shape)) - 2


def _worst_flank(built, sides, angle) -> tuple[float, int]:
    """The farthest that sampled points on every 9th face of `sides`, turned back by `angle(z)` (radians) about z,
    lie from the untwisted section, and how many were sampled."""
    sk = mech.gear_sketch(SPEC)
    wire = BRepTools.OuterWire_s(sketch_face(sk.kind, sk.dims, WORLD).face)
    worst, seen = 0.0, 0
    for key in list(built.faces(sides))[::9]:
        surface = BRepAdaptor_Surface(key.face)
        u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
        v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
        for a in (0.2, 0.5, 0.8):
            for b in (0.2, 0.5, 0.8):
                q = surface.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
                back = gp_Trsf()
                back.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), -angle(q.Z()))
                q = q.Transformed(back)
                d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(q.X(), q.Y(), 0.0)).Vertex(), wire)
                worst, seen = max(worst, d.Value()), seen + 1
    return worst, seen


@pytest.mark.parametrize("twist", [10 * deg, -10 * deg])
def test_the_flanks_are_the_section_turned_uniformly(twist):
    """Spec §7.2: every sampled side point, turned back by twist·z/depth, lies on the section within 0.005mm."""
    p = Twisted(twist=twist)
    rate = math.radians(twist.value) / 8.0
    worst, seen = _worst_flank(evaluate(p), p.teeth.side, lambda z: rate * z)
    assert seen > 100 and worst < 0.005, worst


def test_the_end_frame_is_turned_by_the_twist():
    p = Twisted(twist=30 * deg)
    frame = evaluate(p).body.frames[Tag(p.teeth, "end")]
    assert frame.u == pytest.approx((math.cos(math.radians(30)), math.sin(math.radians(30)), 0.0), abs=1e-9)
    assert frame.n == pytest.approx((0.0, 0.0, 1.0), abs=1e-12)


def test_a_herringbone_is_one_sweep_with_no_face_at_its_middle(monkeypatch):
    """Fix round 1: one MakePipeShell with a two-edge spine and auxiliary helix, no boolean: fast and seamless."""
    steps = Counter()
    counted(monkeypatch, steps, sweeps, "BRepOffsetAPI_MakePipeShell")
    counted(monkeypatch, steps, nondestructive, "_run")
    p = Herringbone()
    built = evaluate(p)
    assert steps == {"BRepOffsetAPI_MakePipeShell": 1}
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(_area() * 8, rel=1e-4)
    assert_all_faces_tagged(built.body)
    heights = sorted({round(BRepAdaptor_Surface(f).Plane().Location().Z(), 6) for f in faces_of(shape) if is_planar(f)})
    assert heights == [0.0, 8.0]


@pytest.mark.parametrize("twist", [5 * deg, -5 * deg])
def test_a_herringbones_flanks_turn_out_and_back(twist):
    """Both halves exact: turned back by twist·z/(w/2) below the middle and twist·(w − z)/(w/2) above it."""
    p = Herringbone(twist=twist)
    rate = math.radians(twist.value) / 4.0
    worst, seen = _worst_flank(evaluate(p), p.teeth.side, lambda z: rate * min(z, 8.0 - z))
    assert seen > 100 and worst < 0.005, worst


def test_a_herringbones_roles_cover_both_halves():
    p = Herringbone()
    built = evaluate(p)
    assert len(built.faces(p.teeth.start)) == 1 and len(built.faces(p.teeth.end)) == 1
    assert len(built.faces(p.teeth.side["flank_0_cw"])) == 2
    assert len(built.faces(p.teeth.side)) == len(faces_of(built.body.shape)) - 2


def test_a_herringbones_end_frame_is_unturned():
    p = Herringbone(twist=30 * deg)
    frame = evaluate(p).body.frames[Tag(p.teeth, "end")]
    assert frame.u == pytest.approx((1.0, 0.0, 0.0), abs=1e-12)
    assert frame.origin == pytest.approx((0.0, 0.0, 8.0), abs=1e-12)


def test_twisted_roles_carry_through_a_hub_and_a_bore():
    p = TwistedHub()
    built = evaluate(p)
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(built.body)
    assert len(built.faces(p.teeth.start)) == 1 and len(built.faces(p.teeth.side["flank_0_cw"])) == 1
    assert len(built.faces(p.teeth.end)) == 1  # the ring of the end face around the hub
    assert len(built.faces(p.hub.side)) == 1 and len(built.faces(p.bore.wall)) == 1


def test_twisted_roles_carry_through_a_chamfer():
    p = ChamferedTwistedRect()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    for key in ("+u", "-u", "+v", "-v"):
        assert len(built.faces(p.bar.side[key])) == 1
    assert len(built.faces(p.bar.end)) == 1


def test_a_twisted_rect_names_its_four_sides():
    p = TwistedRect()
    built = evaluate(p)
    for key in ("+u", "-u", "+v", "-v"):
        assert len(built.faces(p.bar.side[key])) == 1
    assert volume(built.body.shape) == pytest.approx(10 * 4 * 20, rel=1e-6)


def test_the_tree_records_the_twist():
    result = build(Twisted())
    [teeth] = result.tree["features"]
    assert teeth["twist"] == {"value": 10.0, "unit": "deg"} and teeth["kit"] == "mech"
    assert "herringbone" not in teeth


def test_the_tree_records_a_herringbone():
    [teeth] = build(Herringbone()).tree["features"]
    assert teeth["twist"] == {"value": 5.0, "unit": "deg"} and teeth["herringbone"] is True


def test_an_untwisted_extrudes_args_have_no_twist():
    args = feature_args(Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm))
    assert "twist" not in args and "herringbone" not in args


@pytest.mark.parametrize("kwargs, words", [
    (dict(twist=361 * deg), "a twist of at most 360deg over the depth"),
    (dict(twist=10 * deg, taper=2 * deg), "twist and taper together"),
    (dict(herringbone=True), "herringbone=True needs a twist"),
    (dict(twist=10 * deg, herringbone=True, cut=True), "a herringbone cut"),
    (dict(twist=10 * deg, herringbone=True, taper=2 * deg), "herringbone and taper together"),
    (dict(twist=10 * deg, herringbone=1), "herringbone= must be True or False"),
])
def test_the_refusals_are_bad_feature_args(kwargs, words):
    with pytest.raises(ModelError) as exc:
        Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, **kwargs)
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message


def test_twist_zero_is_todays_extrude():
    e = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm)
    assert e.twist == 0.0 and e.herringbone is False


class TwistedSlot(Part):
    """A 30 x 30 x 10 block (z 0 to 10) with a 4 x 12 slot cut 6mm down from its top, turning `twist` as it goes (a
    tire's slanted tread slot)."""

    twist = 30.0

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 10 * mm)
        self.slot = Extrude(Sketch.rect(4 * mm, 12 * mm).at(0 * mm, 0 * mm, 10 * mm), 6 * mm, cut=True,
                            twist=self.twist * deg)


def _void(shape, p) -> bool:
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_OUT

    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*p), 1e-7).State() == TopAbs_OUT


@pytest.mark.parametrize("twist", [30.0, -30.0])
def test_a_twisted_cut_removes_the_section_turned_down_its_depth(twist):
    p = type("T", (TwistedSlot,), {"twist": twist})()
    shape = evaluate(p).body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(30 * 30 * 10 - 4 * 12 * 6, rel=1e-5)
    assert _void(shape, (0, 5.5, 9.9))  # at the top, the section as drawn
    a = math.radians(twist)  # at the floor it has turned `twist` about the top face's normal (+z)
    assert _void(shape, (-5.5 * math.sin(a), 5.5 * math.cos(a), 4.1))
    assert not _void(shape, (0, 5.5, 4.1))


def test_a_twisted_cut_s_floor_frame_is_turned():
    p = TwistedSlot()
    frame = evaluate(p).body.frames[Tag(p.slot, "end")]
    assert frame.origin == pytest.approx((0.0, 0.0, 4.0), abs=1e-9)
    assert frame.u == pytest.approx((math.cos(math.radians(30)), math.sin(math.radians(30)), 0.0), abs=1e-9)
    assert build(p).ok
