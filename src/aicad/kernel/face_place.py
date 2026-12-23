"""Where a face is: the surface it is on, told from others, and how far it reaches."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.GCPnts import GCPnts_UniformDeflection
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.gp import gp_Pnt, gp_Vec

from aicad.kernel.common import xyz_array
from aicad.kernel.faces import area, bore_of, centroid, edges_of

WAYS = 16  # directions a face's outline is read in: fewer points hold a tilt less, so the answer errs wide
TURNED = 0.37  # of a step, the first direction's turn: square to no edge of a face along the axes, whose ends would tie
WALKED = 0.05  # mm: how far the points a curved edge's crest is looked for from may leave it
STEPS = 8  # of Newton's: from so near, each doubles the figures that are right


def facing(face) -> tuple:
    """`(outward normal, point)` at the middle of a face."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
    n = xyz_array(n)
    return n / np.linalg.norm(n), xyz_array(p)


def face_place(face) -> tuple:
    """`(kind, what tells its surface from others, its outermost points)` of a face: a plane by its normal and offset, a
    round by its axis, radius and side; any other by its middle and size."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() == GeomAbs_Plane:
        normal, at = facing(face)
        return "plane", (*normal, float(at @ normal)), outline([face], normal)
    if surface.GetType() == GeomAbs_Cylinder:
        c = surface.Cylinder()
        axis, at = xyz_array(c.Axis().Direction()), xyz_array(c.Axis().Location())
        axis = axis if axis[int(np.argmax(np.abs(axis)))] > 0 else -axis
        ends = [at + ((p - at) @ axis) * axis for p in _outermost([face], np.array([-axis, axis]))]
        return "bore" if bore_of(face) else "round", (*axis, *(at - (at @ axis) * axis), c.Radius()), np.array(ends)
    return "other", (*centroid(face), area(face)), np.array([centroid(face)])  # one shape can be written two ways


def reach(place, by=None) -> np.ndarray:
    """How far a face goes (`face_place`), one figure for each way it is read in: `by`'s ways, to compare it with that
    one. Two faces that go as far have the same figures, whichever of several outermost points each was read at."""
    kind, where, points = by or place
    if kind == "other":
        return place[2][0]
    ways = _ways(np.array(where[:3])) if kind == "plane" else np.array([where[:3], where[:3]]) * [[-1], [1]]
    return (place[2] @ ways.T).max(axis=0)


def outline(faces, normal) -> np.ndarray:
    """The outermost points of coplanar `faces`, one for each of `WAYS` directions in their plane."""
    return _outermost(faces, _ways(normal))


def _ways(normal) -> np.ndarray:
    u = np.cross(normal, np.eye(3)[int(np.argmin(np.abs(normal)))])
    u /= np.linalg.norm(u)
    turns = (np.arange(WAYS) + TURNED) * 2 * math.pi / WAYS
    return np.outer(np.cos(turns), u) + np.outer(np.sin(turns), np.cross(normal, u))


def _outermost(faces, ways) -> np.ndarray:
    """The point of `faces` farthest along each of `ways`: the shape's own, however its edges are split or run, so a face
    read back from a file has the same."""
    at = []  # (curve, parameter, whether each neighbour is on the same edge)
    for curve in (BRepAdaptor_Curve(edge) for face in faces for edge in edges_of(face)):
        walked = GCPnts_UniformDeflection(curve, WALKED)
        n = walked.NbPoints()
        at += [(curve, walked.Parameter(i + 1), i > 0, i < n - 1) for i in range(n)]
    before, after = (np.array([row[k] for row in at]) for k in (2, 3))
    high = np.array([xyz_array(c.Value(t)) for c, t, _, _ in at]) @ ways.T
    out = []
    for h, way in zip(high.T, ways, strict=True):
        crest = (h >= np.where(before, np.roll(h, 1), -np.inf)) & (h >= np.where(after, np.roll(h, -1), -np.inf))
        near = np.flatnonzero(crest & (h >= h.max() - WALKED))  # any of these may rise over the rest between its points
        out.append(max((_crest(*at[k][:2], way) for k in near), key=lambda p: p @ way))
    return np.array(out)


def _crest(curve, t: float, way) -> np.ndarray:
    """The point of `curve` farthest along `way`, from its parameter `t` near there: Newton's steps, kept on the edge."""
    if curve.GetType() != GeomAbs_Line:
        p, d1, d2 = gp_Pnt(), gp_Vec(), gp_Vec()
        for _ in range(STEPS):
            curve.D2(t, p, d1, d2)
            slope, bend = xyz_array(d1) @ way, xyz_array(d2) @ way
            if bend >= 0:  # no crest here: an end of the edge is farthest
                break
            t = min(max(t - slope / bend, curve.FirstParameter()), curve.LastParameter())
    return xyz_array(curve.Value(t))
