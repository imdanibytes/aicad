"""OCCT-151: `BRepAlgoAPI_Common` of a solid revolved from a many-point interpolated B-spline with a prism whose
section has arc fillets returns nothing: a lateral slot cut into a tire's shoulder had no effect.

What: a tire's casing in section, its outer contour one `GeomAPI_Interpolate` spline through 18 points (the crown's
700mm arc from r 316 at z 0 to z 78, then down the shoulder to r 280 at z 102), closed by lines to r 250, revolved
360deg about z; a shoulder slot, the section in the plane z=115 (r 304.7 to 319, 4mm wide at its floor widening to
9mm at the top: its walls leaning out) extruded 55mm down -z, once with sharp floor corners and once with them
rounded (two three-point arcs).
Expected: the slot's overlap with the casing, about 1060mm3 sharp and a little less filleted.
Actual: 1060mm3 sharp, but 0 filleted: the rounded slot reads as missing the body. The same filleted slot against
the contour drawn as an arc of a circle (a torus crown) or as a three-point spline overlaps (833mm3): the many-knot
spline and the arcs' faces together set it off.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.collections import HArray1_gp_Pnt
from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Vec
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-151"
GUARD = ("examples/tire/parts/tire.py (the casing's outer contour drawn as tangent arcs, not a spline; "
         "tests/examples/test_tire.py)")

R, RC = 316.0, 700.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _crown(z: float) -> float:
    return R - RC + math.sqrt(RC * RC - z * z)


def _p(r, z):
    return gp_Pnt(r, 0, z)


def _segment(a, b):
    return BRepBuilderAPI_MakeEdge(GC_MakeSegment(a, b).Value()).Edge()


def _interpolated(pts):
    arr = HArray1_gp_Pnt(1, len(pts))
    for i, (r, z) in enumerate(pts):
        arr.SetValue(i + 1, _p(r, z))
    op = GeomAPI_Interpolate(arr, False, 1e-7)
    op.Perform()
    return BRepBuilderAPI_MakeEdge(op.Curve()).Edge()


def _casing(outer, end):
    """`outer` (an edge from (R, 0) to `end`) closed by lines in to r 250 and back down to z 0, revolved."""
    wire = BRepBuilderAPI_MakeWire()
    wire.Add(outer)
    for a, b in ((end, (280, 102)), ((280, 102), (250, 102)), ((250, 102), (250, 0)), ((250, 0), (R, 0))):
        if a != b:
            wire.Add(_segment(_p(*a), _p(*b)))
    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2 * math.pi).Shape()


def _slot(fillet: bool):
    rf, rt, a, b = 304.7, 319.0, 2.0, 4.52

    def q(u, v):
        return gp_Pnt(u, v, 115)

    wire = BRepBuilderAPI_MakeWire()
    if not fillet:
        seq = [(rt, -b), (rf, -a), (rf, a), (rt, b), (rt, -b)]
        for p, n in zip(seq, seq[1:]):
            wire.Add(_segment(q(*p), q(*n)))
    else:
        runs = [((rt, -b), (rf + 1.2, -a - 0.2)), ((rf + 1.2, -a - 0.2), (rf + 0.3, -a + 0.4), (rf, -a + 1.0)),
                ((rf, -a + 1.0), (rf, a - 1.0)), ((rf, a - 1.0), (rf + 0.3, a - 0.4), (rf + 1.2, a + 0.2)),
                ((rf + 1.2, a + 0.2), (rt, b)), ((rt, b), (rt, -b))]
        for run in runs:
            if len(run) == 2:
                wire.Add(_segment(q(*run[0]), q(*run[1])))
            else:
                wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(*(q(*p) for p in run)).Value()).Edge())
    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, -55)).Shape()


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, 1e-7)
    return props.Mass()


def _common(a, b) -> float:
    return _volume(BRepAlgoAPI_Common(a, b).Shape())


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


SPLINE_POINTS = [(_crown(z), float(z)) for z in range(0, 79, 6)] + [(309, 86), (303, 93), (294, 99), (280, 102)]


def test_a_filleted_slot_misses_a_many_point_spline_body():
    body = _casing(_interpolated(SPLINE_POINTS), SPLINE_POINTS[-1])
    sharp = _common(body, _slot(False))
    assert 1000 < sharp < 1100
    filleted = _common(body, _slot(True))
    assert filleted == 0.0, _fixed(f"the filleted slot overlaps the spline body by {filleted:.4g}mm3")


def test_the_same_slot_meets_an_arc_or_a_three_point_spline_body():
    top = (_crown(78), 78.0)
    arc = BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(_p(R, 0), _p(_crown(40), 40), _p(*top)).Value()).Edge()
    three = _interpolated([(R, 0), (_crown(40), 40.0), top])
    for outer in (arc, three):
        assert 800 < _common(_casing(outer, top), _slot(True)) < 870
