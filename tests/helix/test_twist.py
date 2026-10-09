"""Extrude(..., twist=) (G2a Task 1, spec §1.1): exact helicoid sides by MakePipeShell with a straight spine and a
helical auxiliary spine, Extrude's roles, the end frame turned by the twist (a herringbone's second half continues
the first), and the refusals."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

from aicad import Extrude, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_planar, is_valid, solids_of, volume
from aicad.kernel.frames import Frame
from aicad.kernel.sketch import sketch_face
from aicad.kits import mech
from aicad.refs.tags import Tag
from tests.helix.parts import SPEC, Herringbone, Twisted, TwistedRect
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


@pytest.mark.parametrize("twist", [10 * deg, -10 * deg])
def test_the_flanks_are_the_section_turned_uniformly(twist):
    """Spec §7.2: every sampled side point, turned back by twist·z/depth, lies on the section within 0.005mm."""
    p = Twisted(twist=twist)
    built = evaluate(p)
    sk = mech.gear_sketch(SPEC)
    wire = BRepTools.OuterWire_s(sketch_face(sk.kind, sk.dims, WORLD).face)
    rate = math.radians(twist.value) / 8.0
    worst, seen = 0.0, 0
    for key in list(built.faces(p.teeth.side))[::9]:
        surface = BRepAdaptor_Surface(key.face)
        u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
        v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
        for a in (0.2, 0.5, 0.8):
            for b in (0.2, 0.5, 0.8):
                q = surface.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
                back = gp_Trsf()
                back.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), -rate * q.Z())
                q = q.Transformed(back)
                d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(q.X(), q.Y(), 0.0)).Vertex(), wire)
                worst, seen = max(worst, d.Value()), seen + 1
    assert seen > 100 and worst < 0.005, worst


def test_the_end_frame_is_turned_by_the_twist():
    p = Twisted(twist=30 * deg)
    frame = evaluate(p).body.frames[Tag(p.teeth, "end")]
    assert frame.u == pytest.approx((math.cos(math.radians(30)), math.sin(math.radians(30)), 0.0), abs=1e-9)
    assert frame.n == pytest.approx((0.0, 0.0, 1.0), abs=1e-12)


def test_a_herringbone_joins_with_no_face_at_its_middle():
    built = evaluate(Herringbone())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(_area() * 8, rel=1e-4)
    heights = sorted({round(BRepAdaptor_Surface(f).Plane().Location().Z(), 6) for f in faces_of(shape) if is_planar(f)})
    assert heights == [0.0, 8.0]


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


@pytest.mark.parametrize("kwargs, words", [
    (dict(twist=361 * deg), "a twist of at most 360deg over the depth"),
    (dict(twist=10 * deg, taper=2 * deg), "twist and taper together"),
    (dict(twist=10 * deg, cut=True), "a twisted cut"),
])
def test_the_refusals_are_bad_feature_args(kwargs, words):
    with pytest.raises(ModelError) as exc:
        Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, **kwargs)
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message


def test_twist_zero_is_todays_extrude():
    e = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm)
    assert e.twist == 0.0
