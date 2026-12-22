"""OCCT-150: `BRepGProp::VolumeProperties` at its default accuracy reads a solid revolved from a thin band between
two interpolated B-splines as negative: the volume aicad's checks read sign the solid inside out.

What: a tire's body ply in section, a 1mm band along a line from one turn-up end round under the bead, up the
sidewall, over the crown and down to the other (45 points, r 204 to 316mm), each edge a `GeomAPI_Interpolate` spline
through the line's points offset 0.5mm to each side, closed by two short segments, revolved 360deg about z.
Expected: about 7.35e5mm3, positive (the band's area, 448.5mm2, times its centroid's circumference), as
`VolumeProperties(shape, props, eps)` reads at eps 1e-6 and `BRepCheck_Analyzer` finds it valid.
Actual: -3.2e5mm3 at the default accuracy (no eps); the same band without the turn-ups (33 points, down to the
bead only) reads 6.38e5 against 6.08e5 (5% high), and the crown's run alone (15 points) is right. More points on
the same line (a denser spline) read -1.1e5 (185 points) and -5.7e4 (369 points): never right.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.collections import HArray1_gp_Pnt
from OCP.GC import GC_MakeSegment
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-150"
GUARD = "kernel/faces.py `signed_volume` (rereads exactly; tests/kernel/test_layup_kernel.py)"

R_OD, RC = 316.0, 700.0


def _crown(z: float) -> float:
    c = R_OD - RC
    return c + math.sqrt((300.0 - c) ** 2 - z ** 2)


# the ply's centre line, one side (r, z): crown, sidewall, under the bead and the turn-up (examples/tire's PLY_HALF)
HALF = [(_crown(z), float(z)) for z in range(0, 71, 10)] + [
    (292, 83), (281, 91.5), (264, 96.5), (248, 93.2), (236, 86), (226, 77), (218, 70.2), (212, 67), (207, 66.0),
    (204.6, 68.3), (204.3, 72.5), (206.5, 76.4), (212, 77.6), (219, 79.2), (226, 82.3), (234, 87.0)]
UNDER_BEAD = 15


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _line(half):
    return [(r, -z) for r, z in reversed(half[1:])] + half


def _offset(pts, d):
    out = []
    for i, (u, v) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        du, dv = b[0] - a[0], b[1] - a[1]
        n = math.hypot(du, dv)
        out.append((u - d * dv / n, v + d * du / n))
    return out


def _spline(pts):
    arr = HArray1_gp_Pnt(1, len(pts))
    for i, (r, z) in enumerate(pts):
        arr.SetValue(i + 1, gp_Pnt(r, 0, z))
    op = GeomAPI_Interpolate(arr, False, 1e-7)
    op.Perform()
    return BRepBuilderAPI_MakeEdge(op.Curve()).Edge()


def _segment(a, b):
    return BRepBuilderAPI_MakeEdge(GC_MakeSegment(gp_Pnt(a[0], 0, a[1]), gp_Pnt(b[0], 0, b[1])).Value()).Edge()


def _band(half):
    line = _line(half)
    left, right = _offset(line, 0.5), list(reversed(_offset(line, -0.5)))
    wire = BRepBuilderAPI_MakeWire()
    for edge in (_spline(left), _segment(left[-1], right[0]), _spline(right), _segment(right[-1], left[0])):
        wire.Add(edge)
    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2 * math.pi).Shape()


def _volume(shape, eps=None) -> float:
    props = GProp_GProps()
    if eps is None:
        BRepGProp.VolumeProperties_s(shape, props)
    else:
        BRepGProp.VolumeProperties_s(shape, props, eps)
    return props.Mass()


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def test_the_default_volume_of_a_revolved_spline_band_is_negative():
    ply = _band(HALF)
    assert BRepCheck_Analyzer(ply).IsValid()
    exact = _volume(ply, 1e-6)
    assert 7.3e5 < exact < 7.4e5
    assert _volume(ply) < 0, _fixed(f"the ply band's default volume reads {_volume(ply):.4g}mm3, positive")


def test_without_the_turn_ups_it_reads_high_and_the_crown_alone_right():
    down_to_bead = _band(HALF[:UNDER_BEAD + 1])
    exact = _volume(down_to_bead, 1e-6)
    assert _volume(down_to_bead) > exact * 1.01, _fixed("the band down to the bead reads within 1%")
    crown = _band(HALF[:8])
    assert math.isclose(_volume(crown), _volume(crown, 1e-6), rel_tol=1e-4)
