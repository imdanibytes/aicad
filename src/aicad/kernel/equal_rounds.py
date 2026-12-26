"""Where round bodies of one radius run through each other: points whose place in a boolean of the two is known.

OpenCascade can lose the whole intersection of two cylinders or bends of one radius whose centre lines meet, and
report success as if they were apart (OCCT-1110). Whether it does turns on rounding, so no setting avoids it. The
centre lines themselves say where the two bodies are, without a boolean."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.ElCLib import ElCLib
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Torus
from OCP.gp import gp_Ax2, gp_Circ, gp_Lin, gp_Pnt, gp_Vec

from aicad.kernel.boxes import bnd_meeting
from aicad.kernel.faces import InSolid, faces_of, solids_of

SAME = 1e-4  # mm: radii this near are one radius
STEPS = (0.25, 0.75, 2.0)  # of the radius, along a centre line each way from where it meets the other, and the first
# from its ends. Never the meeting itself: two that start at one point meet on their ends' faces, neither in nor out
OFF = 0.9  # of the radius: how far off a centre line, from the other, a point is taken
ALONG = 0.4  # of the stretch two parallel lines share: not halfway, where a part's own faces often lie
ANGLE = 1e-9  # rad: lines this near one direction are parallel
CLEAR = 1e-2  # mm: a point nearer than this to a body's skin says nothing


def _rounds(shapes) -> list[tuple]:
    """`(radius, surface)` of each cylinder and torus face of `shapes`."""
    out = []
    for shape in shapes:
        for face in faces_of(shape):
            s = BRepAdaptor_Surface(face)
            if s.GetType() == GeomAbs_Cylinder:
                out.append((s.Cylinder().Radius(), s))
            elif s.GetType() == GeomAbs_Torus:
                out.append((s.Torus().MinorRadius(), s))
    return out


def _centre_lines(rounds, others) -> list[tuple]:
    """`(radius, edge, box)` of each centre line of those of `rounds` with one of `others` of their radius, as long as
    they are. Faces of one round body (a gear's tooth lands, a slotted shaft's) share one, given once."""
    radii = {r for r, _ in others}
    out = {}
    for r, s in rounds:
        if not any(abs(r - q) <= SAME for q in radii):
            continue
        if s.GetType() == GeomAbs_Cylinder:
            axis, lo, hi = gp_Lin(s.Cylinder().Axis()), s.FirstVParameter(), s.LastVParameter()
        else:
            torus = s.Torus()
            at = torus.Position()
            turn = at.XDirection().Crossed(at.YDirection())  # the way u runs, also round a left-handed torus
            axis = gp_Circ(gp_Ax2(at.Location(), turn, at.XDirection()), torus.MajorRadius())
            lo, hi = s.FirstUParameter(), s.LastUParameter()
        edge = BRepBuilderAPI_MakeEdge(axis, lo, hi)
        if edge.IsDone():
            curve = BRepAdaptor_Curve(edge.Edge())
            start, middle, end = (tuple(round(c / SAME) for c in (p.X(), p.Y(), p.Z()))
                                  for p in map(curve.Value, (lo, (lo + hi) / 2, hi)))
            key = (round(r / SAME), min(start, end), middle, max(start, end))
            if key not in out:
                box = Bnd_Box()
                BRepBndLib.Add_s(edge.Edge(), box)
                box.Enlarge(r / 4)
                out[key] = (r, edge.Edge(), box)
    return list(out.values())


def _along(edge):
    """`(curve, its whole line or circle, one mm in its own parameter)` of a centre line."""
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() == GeomAbs_Line:
        return curve, curve.Line(), 1.0
    return curve, curve.Circle(), 1 / curve.Circle().Radius()


def _shared(edge, other) -> list[tuple] | None:
    """Of two straight parallel centre lines (a hole and its own drill's), a point on the first where they run side by
    side, if they do: they meet at no one place, so one point tells whether a boolean kept the two. None: not such."""
    (curve, a, _), (across, b, _) = _along(edge), _along(other)
    if not (isinstance(a, gp_Lin) and isinstance(b, gp_Lin) and a.Direction().IsParallel(b.Direction(), ANGLE)):
        return None
    ends = sorted(ElCLib.Parameter_s(a, across.Value(u)) for u in (across.FirstParameter(), across.LastParameter()))
    lo, hi = max(ends[0], curve.FirstParameter()), min(ends[1], curve.LastParameter())
    p = curve.Value(lo + ALONG * (hi - lo))
    return [(p.X(), p.Y(), p.Z())] if hi > lo else []


def _beside(edge, other, met: list, r: float) -> list[tuple]:
    """Points each side of the points `met` on the centre line `edge`, and by its ends: on the line, and as far off it
    from the centre line `other` as its body reaches."""
    curve, line, mm = _along(edge)
    _, across, _ = _along(other)
    lo, hi = curve.FirstParameter(), curve.LastParameter()
    at = [lo + STEPS[0] * r * mm, hi - STEPS[0] * r * mm]
    for point in met:
        t = ElCLib.Parameter_s(line, point)
        if curve.GetType() != GeomAbs_Line:
            t = ElCLib.InPeriod_s(t, lo - 1e-9, lo - 1e-9 + math.tau)
        at += [u for k in STEPS for u in (t - k * r * mm, t + k * r * mm)]
    out = []
    for p in (curve.Value(u) for u in at if lo <= u <= hi):
        out.append((p.X(), p.Y(), p.Z()))
        away = gp_Vec(ElCLib.Value_s(ElCLib.Parameter_s(across, p), across), p)
        if away.Magnitude() > SAME:
            q = p.Translated(away.Normalized().Multiplied(OFF * r))
            out.append((q.X(), q.Y(), q.Z()))
    return out


def crossings(ones, others) -> list[tuple]:
    """Points in the rounds of the shapes `ones` and `others`, about each place where two of one radius pass
    within half of it, and by their ends."""
    rounds_a, rounds_b = _rounds(ones), _rounds(others)
    lines_a, lines_b = _centre_lines(rounds_a, rounds_b), _centre_lines(rounds_b, rounds_a)
    found = []
    for i, j in bnd_meeting([box for *_, box in lines_a], [box for *_, box in lines_b]):
        (r, ea, _), (q, eb, _) = lines_a[i], lines_b[j]
        near = BRepExtrema_DistShapeShape(ea, eb) if abs(r - q) <= SAME else None
        if near is not None and near.IsDone() and near.Value() <= r / 2:
            beside = _shared(ea, eb)
            if beside is not None:
                found += beside
                continue
            each = range(1, near.NbSolution() + 1)
            found += _beside(ea, eb, [near.PointOnShape1(k) for k in each], r)
            found += _beside(eb, ea, [near.PointOnShape2(k) for k in each], r)
    return found


def held(shapes, points) -> list[bool]:
    """Whether a solid of `shapes` holds each of `points`."""
    solids = [InSolid(s) for shape in shapes for s in solids_of(shape)]
    out = [False] * len(points)
    for i, j in bnd_meeting([Bnd_Box(gp_Pnt(*p), gp_Pnt(*p)) for p in points], [s.box for s in solids]):
        out[i] = out[i] or solids[j].inside(points[i])
    return out


def clear_of(shapes, p) -> bool:
    """Whether `p` is off every skin of `shapes`, so that a body it is in, or out of, is sure."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex()
    return all(BRepExtrema_DistShapeShape(vertex, f).Value() > CLEAR for shape in shapes for f in faces_of(shape))
