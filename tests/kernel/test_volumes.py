"""Volumes, masses and inertias of freeform shapes: OCCT's adaptive integration is wrong by percents on a plate with a
spline outline (OCCT-781), so aicad integrates them itself (`kernel.integrals`)."""
from collections import Counter

import numpy as np
import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeVertex, BRepBuilderAPI_NurbsConvert
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import (
    BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere, BRepPrimAPI_MakeTorus,
)
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED
from OCP.TopoDS import TopoDS, TopoDS_Face, TopoDS_Wire

from aicad import Extrude, Part, Sketch, mm
from aicad.kernel import integrals
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import (
    exact_volume, faces_of, is_analytic, middle, surface_props, volume_props,
)
from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.kernel.op_guards import box
from aicad.kernel.ops import cut, cylinder
from tests.helpers import counted

OUTLINE = [(40, -30), (90, -62), (150, -66), (190, -35), (196, 5), (175, 38), (120, 44), (60, 26)]


class Paddle(Part):
    def build(self):
        self.plate = Extrude(Sketch.spline([(u * mm, v * mm) for u, v in OUTLINE]), 2.5 * mm)


@pytest.fixture(scope="module")
def paddle():
    return evaluate(Paddle()).body.shape


def test_a_spline_plate_is_its_area_times_its_thickness(paddle):
    top = max(faces_of(paddle), key=lambda f: surface_props(f).Mass())
    truth = surface_props(top).Mass() * 2.5
    assert not is_analytic(paddle)
    assert exact_volume(paddle) == pytest.approx(truth, rel=1e-9)
    props = volume_props(paddle)
    assert props.Mass() == pytest.approx(truth, rel=1e-9)
    at, flat = props.CentreOfMass(), surface_props(top).CentreOfMass()
    assert (at.X(), at.Y(), at.Z()) == pytest.approx((flat.X(), flat.Y(), 1.25), abs=1e-9)


def test_an_inertia_is_a_plates(paddle):
    """About the axis through the plate, twice the thickness gives twice the inertia: it is the outline's own; and
    OCCT's integral of this one was 43% off."""
    class Thick(Part):
        def build(self):
            self.plate = Extrude(Sketch.spline([(u * mm, v * mm) for u, v in OUTLINE]), 5 * mm)
    one, two = (volume_props(s).MatrixOfInertia().Value(3, 3) for s in (paddle, evaluate(Thick()).body.shape))
    assert two == pytest.approx(2 * one, rel=1e-9)


@pytest.mark.parametrize("shape", [
    box("b", 10, 20, 30, at=(5, 7, 0)).shape, cylinder("c", 10, 40, at=(100, 0, 0), axis=(1, 1, 0)).shape,
    cut(cylinder("c", 10, 40), cylinder("d", 6, 60, at=(0, 0, -5)), "e").shape,
    BRepPrimAPI_MakeSphere(gp_Pnt(40, 0, 0), 12).Shape(), BRepPrimAPI_MakeTorus(30, 8).Shape(),
    BRepPrimAPI_MakeCone(20, 5, 30).Shape()])
def test_an_analytic_shape_reads_as_occt_reads_it(shape):
    theirs, ours = GProp_GProps(), integrals.of_volume(shape, middle(shape))
    BRepGProp.VolumeProperties_s(shape, theirs)
    assert ours.Mass() == pytest.approx(theirs.Mass(), rel=1e-12)
    a, b = theirs.CentreOfMass(), ours.CentreOfMass()
    assert a.Distance(b) < 1e-9
    want, got = theirs.MatrixOfInertia(), ours.MatrixOfInertia()
    size = want.Value(1, 1)
    assert all(abs(want.Value(i, j) - got.Value(i, j)) < 1e-10 * size for i in (1, 2, 3) for j in (1, 2, 3))
    BRepGProp.SurfaceProperties_s(shape, theirs, 1e-12)
    assert integrals.of_area(shape, middle(shape)).Mass() == pytest.approx(theirs.Mass(), rel=1e-9)


def test_the_same_cylinder_as_splines_reads_the_same_across_its_seam():
    """A face across a closed spline surface's seam lies past the end of its knots, and still reads right."""
    round_ = BRepBuilderAPI_NurbsConvert(cylinder("c", 10, 40).shape).Shape()
    assert exact_volume(round_) == pytest.approx(np.pi * 4000, rel=1e-10)
    turned = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(-1, 0.3, 0))
    wedge = BRepPrimAPI_MakeCylinder(turned, 30, 40, 2.0).Shape()
    piece = nd_common(round_, wedge).Shape()
    assert exact_volume(piece) == pytest.approx(2.0 / 2 * 100 * 40, rel=1e-7)


def test_shapes_cut_from_one_another_add_up_about_one_point():
    """OCCT meets freeform faces within an edge's tolerance (1.6e-5mm here, 0.07mm on a mouse's shell). What a gap
    leaves out of a volume grows with its distance from the point it is reckoned about, so the parts of a body add up
    about one point: about a middle of its own each, these are 1.2e-5mm3 off."""
    whole, tool = (BRepBuilderAPI_NurbsConvert(s.shape).Shape() for s in (
        cylinder("a", 20, 100), cylinder("b", 19.5, 60, at=(0, 0, 50), axis=(1, 0, 0))))
    left, taken, about = nd_cut(whole, tool).Shape(), nd_common(whole, tool).Shape(), middle(tool)
    assert abs(exact_volume(left, about) + exact_volume(taken, about) - exact_volume(whole, about)) < 1e-8


def test_what_a_boolean_changed_is_read_from_what_it_changed(monkeypatch):
    """A pocket in one corner of a plate of many holes: only the pocket's own edges are integrated, however many the
    rest, and the change is the body's own."""
    plate = box("p", 200, 200, 10)
    for i in range(6):
        for j in range(6):
            plate = cut(plate, cylinder("h", 5, 20, at=(20 + 30 * i, 20 + 30 * j, -5)), f"h{i}{j}")
    tool = box("t", 20, 20, 5, at=(35, 35, 6))
    after = nd_cut(plate.shape, tool.shape).Shape()
    about = middle(tool.shape)
    steps = Counter()
    counted(monkeypatch, steps, integrals, "_along")
    got = integrals.of_change(plate.shape, after, about)
    walked = steps["_along"]
    assert got == pytest.approx(exact_volume(after) - exact_volume(plate.shape), abs=1e-6)
    whole = sum(1 for f in faces_of(after) for _ in integrals._bounding([(f, 1)]))
    assert walked < whole / 5


def test_an_edge_is_cut_at_a_knot_wherever_along_it_the_knot_falls():
    """At a sample point of the edge too: a pump's volute straddles its closed surface's seam evenly, and read 59mm3
    short where its edge was not cut at the very middle."""
    line = Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(0, 1))
    for knot in (0.5, 0.3, 0.123456):
        points = integrals._along(line, 0.0, 1.0, True, np.array([knot]), False, integrals._gauss(integrals.ORDER))
        assert len(points) == 2 * integrals.ORDER
        assert sum(w for _, v, w in points if v < knot) == pytest.approx(knot, rel=1e-12)


@pytest.mark.parametrize("corners", [
    [(0.0, 0.0), (1.0, 0.0), (1.0, 5.0), (0.95, 5.0), (0.0, 5.0)],  # short of the corner along u
    [(0.0, 0.0), (1.0, 0.0), (1.0, 4.9), (1.0, 5.0), (0.0, 5.0)],  # and along v
])
def test_an_outline_with_a_gap_at_a_corner_is_closed_there(corners):
    """OCCT lets a face's curves end short of one another within the corner's tolerance: a mouse's shell, one of whose
    faces was open by 0.07mm, read 1.8mm3 heavy where the outline was not closed. Here the curve from the third corner
    to the fourth is missing."""
    surface = Geom_CylindricalSurface(gp_Ax3(), 10.0)
    builder, wire, face = BRep_Builder(), TopoDS_Wire(), TopoDS_Face()
    builder.MakeWire(wire)
    builder.MakeFace(face, surface, 1e-7)
    vertices = [BRepBuilderAPI_MakeVertex(surface.Value(*c)).Vertex() for c in corners]
    vertices[3] = vertices[2]
    for i in (0, 1, 3, 4):
        (a, b), (c, d) = corners[i], corners[(i + 1) % 5]
        long = np.hypot(c - a, d - b)
        edge = BRepBuilderAPI_MakeEdge(Geom2d_Line(gp_Pnt2d(a, b), gp_Dir2d(c - a, d - b)), surface, 0.0, long).Edge()
        bare = TopoDS.Edge(edge.EmptyCopied())
        builder.Add(bare, vertices[i].Oriented(TopAbs_FORWARD))
        builder.Add(bare, vertices[(i + 1) % 5].Oriented(TopAbs_REVERSED))
        builder.Range(bare, 0.0, long)
        builder.Add(wire, bare)
    builder.Add(face, wire)
    assert integrals.of_area(face, (0.0, 0.0, 0.0)).size == pytest.approx(50.0, rel=1e-12)
