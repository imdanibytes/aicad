"""A path with a spline, evaluated (G1 Task 1, spec §1): one smooth face per
spline named by its key, the curve through its points, the volume, a pocket
cut by it, STEP export, min_wall and rendering. The oracle is a quarter disc:
its arc as a spline through 17 points of the circle, with its end tangents."""
import math
from pathlib import Path

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader

from aicad import Box, Extrude, Part, Sketch, build, min_wall, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.export import export
from aicad.kernel.faces import edges_of, faces_of, is_valid, volume
from aicad.kernel.render import render
from tests.kernel.invariants import assert_all_faces_tagged

R, N = 20.0, 17
QUARTER = math.pi * R * R / 4


def quarter():
    pts = [(R * math.cos(math.pi / 2 * i / (N - 1)) * mm, R * math.sin(math.pi / 2 * i / (N - 1)) * mm)
           for i in range(1, N)]
    return (Sketch.path(start=(0 * mm, 0 * mm)).line_to((R * mm, 0 * mm), key="x_edge")
            .spline_through(pts, start_tangent=(0, 1), end_tangent=(-1, 0), key="arc").close(key="y_edge"))


class Quarter(Part):
    def build(self):
        self.body = Extrude(quarter(), 10 * mm)

    def checks(self):
        yield min_wall(1 * mm)


class Pocketed(Part):
    def build(self):
        self.block = Box(50 * mm, 50 * mm, 20 * mm)
        self.pocket = Extrude(quarter().on(self.block.top, offset=(-10 * mm, -10 * mm)), 5 * mm, cut=True)


def test_a_spline_sweeps_one_smooth_face_named_by_its_key():
    p = Quarter()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    face = built.faces(p.body.side["arc"]).one().face
    assert BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane
    assert len(faces_of(built.body.shape)) == 5  # start, end, the two flat sides, the spline


def test_the_spline_follows_its_circle():
    p = Quarter()
    face = evaluate(p).faces(p.body.side["arc"]).one().face
    worst, seen = 0.0, 0
    for edge in edges_of(face):
        c = BRepAdaptor_Curve(edge)
        if c.GetType() != GeomAbs_BSplineCurve:
            continue
        seen += 1
        for k in range(201):
            q = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * k / 200)
            worst = max(worst, abs(math.hypot(q.X(), q.Y()) - R))
    assert seen == 2 and worst < 1e-4


def test_the_volume_is_the_quarter_discs():
    assert volume(evaluate(Quarter()).body.shape) == pytest.approx(QUARTER * 10, rel=1e-5)


def test_a_spline_pocket_cuts_its_area_and_names_its_wall():
    p = Pocketed()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(50 * 50 * 20 - QUARTER * 5, rel=1e-6)
    assert built.faces(p.pocket.side["arc"]).one()


def _step_volume(path: Path) -> float:
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


def test_export_min_wall_and_render_work_on_a_spline_face(tmp_path):
    result = build(Quarter())
    assert result.ok, str(result)
    reply = export(result, "step", out_dir=tmp_path)
    assert "error" not in reply, reply
    assert _step_volume(Path(reply["files"][0]["path"])) == pytest.approx(QUARTER * 10, rel=1e-4)
    (view,) = render(result, views=("top",), size=(160, 120))
    assert view.png


# --- the minors round: one end tangent, smooth joins, the kernel's own refusal ---------------------------


def _worst_radial_error(face) -> float:
    worst = 0.0
    for edge in edges_of(face):
        c = BRepAdaptor_Curve(edge)
        if c.GetType() != GeomAbs_BSplineCurve:
            continue
        for k in range(201):
            q = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * k / 200)
            worst = max(worst, abs(math.hypot(q.X(), q.Y()) - R))
    return worst


@pytest.mark.parametrize("tangents", [{"start_tangent": (0, 1)}, {"end_tangent": (-1, 0)}])
def test_one_end_tangent_alone_follows_the_circle(tangents):
    """The per-point `Load` form: one end tangent given, the other free."""
    pts = [(R * math.cos(math.pi / 2 * i / (N - 1)) * mm, R * math.sin(math.pi / 2 * i / (N - 1)) * mm)
           for i in range(1, N)]

    class OneTangent(Part):
        def build(self):
            self.body = Extrude(Sketch.path(start=(0 * mm, 0 * mm)).line_to((R * mm, 0 * mm))
                                .spline_through(pts, key="arc", **tangents).close(), 10 * mm)

    p = OneTangent()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert _worst_radial_error(built.faces(p.body.side["arc"]).one().face) < 2e-4
    assert volume(built.body.shape) == pytest.approx(QUARTER * 10, rel=1e-5)


class Smooth(Part):
    """An arc into a spline into an arc, tangent at both joins."""

    def build(self):
        P = lambda u, v: (u * mm, v * mm)  # noqa: E731
        self.body = Extrude(
            Sketch.path(start=P(0, 0)).line_to(P(20, 0), key="base")
            .arc_to(P(30, 10), center=P(20, 10), key="heel")  # leaves (30, 10) heading +v
            .spline_through([P(28, 17), P(15, 20)], start_tangent=(0, 1), end_tangent=(-1, 0), key="crest")
            .tangent_arc_to(P(5, 10), key="nose")  # about (15, 10)
            .close(key="back"), 6 * mm)


def test_an_arc_spline_arc_outline_builds_valid():
    p = Smooth()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    assert len(faces_of(built.body.shape)) == 7  # start, end, base, heel, crest, nose, back
    for key in ("heel", "crest", "nose"):
        assert BRepAdaptor_Surface(built.faces(p.body.side[key]).one().face).GetType() != GeomAbs_Plane


def test_points_the_kernel_cannot_interpolate_are_a_named_feature_failed():
    """A hand-made entry with two points within the kernel's tolerance (the
    DSL refuses them first): `feature-failed` naming the side, not OCCT's
    bare `Standard_Failure`."""
    from aicad.errors import AicadError
    from aicad.kernel.frames import WORLD
    from aicad.kernel.sketch import sketch_face

    dims = {"segments": (("base", "line", ((0.0, 0.0), (30.0, 0.0))),
                         ("crest", "spline", ((30.0, 0.0), (20.0, 12.0), (20.0, 12.0 + 5e-8), (0.0, 0.0)), None, None))}
    with pytest.raises(AicadError) as exc:
        sketch_face("path", dims, WORLD, owner="plate.rail")
    assert exc.value.code == "feature-failed"
    assert "plate.rail.side[crest]: the kernel could not interpolate this spline" in str(exc.value), str(exc.value)
