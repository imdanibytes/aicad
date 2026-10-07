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
