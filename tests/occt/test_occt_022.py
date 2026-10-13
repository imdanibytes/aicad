"""OCCT-022: drafted cone narrows badly; right-volume solid with a cone face failing `BRepCheck`.

`BRepOffsetAPI_DraftAngle` tilting the curved side of a straight prism
(`BRepPrimAPI_MakePrism`), neutral plane z = 0 (the prism's base), pull +Z:

1. A circle r = 10 drafted 10deg to a height where the top radius is r/25:
   expected a valid cone frustum of volume pi*h/3*(R^2 + R*r2 + r2^2);
   actual `IsDone()` with an invalid solid (the cone face and a cap fail
   `BRepCheck`) whose volume is off. At r/19 the same call is exact.
2. A D shape (an arc of r = 3 closed by a chord 1mm above its centre)
   widened 6deg over 32mm: the volume is the closed form, but the drafted
   cone face fails `BRepCheck_Analyzer` on its own. Over 16mm and 64mm
   the same section drafts to a valid solid.

Pure OCP; aicad builds a tapered circle with `BRepPrimAPI_MakeCone` instead
and repairs case 2 with `ShapeFix_Shape` only when the volume and faces
survive.
"""
import math

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-022 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_repaired (and ops.py:_primitive_cone for circles) and the catalog entry")
Z = gp_Dir(0, 0, 1)


def faces(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        out.append(TopoDS.Face(ex.Current()))
        ex.Next()
    return out


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def surface_type(face):
    return BRepAdaptor_Surface(face).GetType().name


def drafted(face, height, degrees):
    """`face` (in z = 0) swept `height` along +Z, every curved side drafted `degrees` about z = 0."""
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height)).Shape()
    op = BRepOffsetAPI_DraftAngle(prism)
    for f in faces(prism):
        if surface_type(f) != "GeomAbs_Plane" or abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().Z()) < 0.5:
            op.Add(f, Z, math.radians(degrees), gp_Pln(gp_Pnt(0, 0, 0), Z))
            assert op.AddDone()
    op.Build()
    assert op.IsDone()
    return op.Shape()


def circle(r):
    edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), Z), r)).Edge()
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(edge).Wire()).Face()


def frustum(r, ratio, degrees):
    """(height, exact volume) of a cone from radius r narrowing to r * ratio at `degrees`."""
    h = r * (1 - ratio) / math.tan(math.radians(degrees))
    r2 = r * ratio
    return h, math.pi * h / 3 * (r * r + r * r2 + r2 * r2)


def test_a_drafted_cone_narrowed_to_r_over_25_is_an_invalid_solid():
    h, exact = frustum(10.0, 1 / 25, 10.0)
    shape = drafted(circle(10.0), h, 10.0)
    failing = sorted(surface_type(f) for f in faces(shape) if not BRepCheck_Analyzer(f).IsValid())
    broken = not BRepCheck_Analyzer(shape).IsValid() and "GeomAbs_Cone" in failing \
        and abs(volume(shape) - exact) > 1e-3 * exact
    assert broken, FIXED


def test_a_drafted_cone_narrowed_to_r_over_19_is_exact():
    """Control: the same call a little less narrow is a valid, exact frustum."""
    h, exact = frustum(10.0, 1 / 19, 10.0)
    shape = drafted(circle(10.0), h, 10.0)
    assert BRepCheck_Analyzer(shape).IsValid() and volume(shape) == pytest.approx(exact, rel=1e-9)


def d_shape(r=3.0, chord=1.0):
    half = math.sqrt(r * r - chord * chord)
    arc = GC_MakeArcOfCircle(gp_Pnt(-half, chord, 0), gp_Pnt(0, -r, 0), gp_Pnt(half, chord, 0)).Value()
    wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(arc).Edge(),
                                   BRepBuilderAPI_MakeEdge(gp_Pnt(half, chord, 0), gp_Pnt(-half, chord, 0)).Edge())
    return BRepBuilderAPI_MakeFace(wire.Wire()).Face()


def d_volume(height, degrees=6.0, r=3.0, chord=1.0, n=400):
    """The widened D's exact volume: Simpson over its section (a circle less the segment past the chord)."""
    t = math.tan(math.radians(degrees))

    def area(z):
        big, c = r + z * t, chord + z * t
        return math.pi * big * big - (big * big * math.acos(c / big) - c * math.sqrt(big * big - c * c))

    step = height / n
    return step / 3 * (area(0) + area(height) + sum((4 if i % 2 else 2) * area(i * step) for i in range(1, n)))


def test_a_d_shape_widened_6deg_over_32mm_has_the_right_volume_but_its_cone_fails_brepcheck():
    shape = drafted(d_shape(), 32.0, -6.0)
    assert volume(shape) == pytest.approx(d_volume(32.0), rel=1e-7)
    failing = [surface_type(f) for f in faces(shape) if not BRepCheck_Analyzer(f).IsValid()]
    assert failing == ["GeomAbs_Cone"], FIXED


@pytest.mark.parametrize("height", [16.0, 64.0])
def test_the_same_d_shape_over_16_and_64mm_is_valid(height):
    shape = drafted(d_shape(), height, -6.0)
    assert BRepCheck_Analyzer(shape).IsValid() and volume(shape) == pytest.approx(d_volume(height), rel=1e-7)
