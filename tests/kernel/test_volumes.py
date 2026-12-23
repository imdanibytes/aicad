"""Volumes, masses and inertias of freeform shapes: OCCT's adaptive integration is wrong by percents on a plate with a
spline outline (OCCT-781), so aicad integrates them itself (`kernel.integrals`)."""
import numpy as np
import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import (
    BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere, BRepPrimAPI_MakeTorus,
)
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

from aicad import Extrude, Part, Sketch, mm
from aicad.kernel import integrals
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import (
    exact_volume, faces_of, is_analytic, middle, surface_props, volume_props,
)
from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.kernel.op_guards import box
from aicad.kernel.ops import cut, cylinder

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
