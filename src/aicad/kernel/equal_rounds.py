"""Where round bodies of one radius run through each other: points an overlap of the two must hold.

OpenCascade can lose the whole intersection of two cylinders or bends of one radius whose centre lines meet, and
report success with nothing shared (OCCT-1000). Whether it does turns on rounding, so no setting avoids it. The
centre lines themselves say where the two overlap, without a boolean."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.ElCLib import ElCLib
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Torus
from OCP.gp import gp_Ax2, gp_Circ, gp_Lin, gp_Pnt

from aicad.kernel.boxes import bnd_meeting
from aicad.kernel.faces import InSolid, faces_of, solids_of

SAME = 1e-4  # mm: radii this near are one radius
STEPS = (0.25, -0.25, 0.75, -0.75)  # of the radius, along a centre line from where it meets the other. Never the meeting
# itself: two that start at one point meet on their ends' faces, neither inside nor out


def _centre_lines(shape) -> list[tuple[float, object, Bnd_Box]]:
    """`(radius, edge, box)` of each cylinder and torus face of `shape`: its centre line, as long as the face."""
    out = []
    for face in faces_of(shape):
        s = BRepAdaptor_Surface(face)
        if s.GetType() == GeomAbs_Cylinder:
            axis, r = gp_Lin(s.Cylinder().Axis()), s.Cylinder().Radius()
            lo, hi = s.FirstVParameter(), s.LastVParameter()
        elif s.GetType() == GeomAbs_Torus:
            torus = s.Torus()
            at, r = torus.Position(), torus.MinorRadius()
            turn = at.XDirection().Crossed(at.YDirection())  # the way u runs, also round a left-handed torus
            axis = gp_Circ(gp_Ax2(at.Location(), turn, at.XDirection()), torus.MajorRadius())
            lo, hi = s.FirstUParameter(), s.LastUParameter()
        else:
            continue
        edge = BRepBuilderAPI_MakeEdge(axis, lo, hi)
        if edge.IsDone():
            box = Bnd_Box()
            BRepBndLib.Add_s(edge.Edge(), box)
            box.Enlarge(r / 4)
            out.append((r, edge.Edge(), box))
    return out


def _met(ea, eb, r: float) -> list[gp_Pnt]:
    """Points of the centre line `ea` about where it meets `eb`; none where they stay over half its radius apart."""
    near = BRepExtrema_DistShapeShape(ea, eb)
    if not near.IsDone() or near.Value() > r / 2:
        return []
    out = []
    curve = BRepAdaptor_Curve(ea)
    lo, hi = curve.FirstParameter(), curve.LastParameter()
    line = curve.GetType() == GeomAbs_Line
    along = curve.Line() if line else curve.Circle()
    step = r if line else r / along.Radius()  # one radius, in the curve's own parameter
    for i in range(1, near.NbSolution() + 1):
        t = ElCLib.Parameter_s(along, near.PointOnShape1(i))
        if not line:
            t = ElCLib.InPeriod_s(t, lo - 1e-9, lo - 1e-9 + math.tau)
        out += [curve.Value(t + k * step) for k in STEPS if lo <= t + k * step <= hi]
    return out


def shared_points(a, b) -> list[tuple]:
    """Points inside both `a` and `b`, each on a centre line of `a` where one of `b` of the same radius passes within half of it."""
    lines_b = _centre_lines(b)
    lines_a = _centre_lines(a) if lines_b else []
    found = []
    for i, j in bnd_meeting([box for *_, box in lines_a], [box for *_, box in lines_b]):
        (r, ea, _), (q, eb, _) = lines_a[i], lines_b[j]
        if abs(r - q) <= SAME:
            found += _met(ea, eb, r)
    return [p for p in ((p.X(), p.Y(), p.Z()) for p in found) if holds(a, p) and holds(b, p)]


def holds(shape, p) -> bool:
    """Whether a solid of `shape` holds the point `p`."""
    return any(InSolid(s).inside(p) for s in solids_of(shape))
