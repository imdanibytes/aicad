"""The gdt kit's surfaces read off a built tree: what a tolerance, a datum, a relation or a check names, as a
`zones.Surface`, one object for one place on one part however it was named."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.GCPnts import GCPnts_UniformDeflection
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Pnt, gp_Vec

from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref, walk
from aicad.core.iso286 import limits
from aicad.core.part import Port, port_origin
from aicad.core.part_class import same_target
from aicad.core.part_joints import allow_covers
from aicad.core.relations import end_part
from aicad.kernel.common import xyz_array
from aicad.kernel.faces import edges_of
from aicad.kits.gdt.zones import Surface

SAME = 1e-6  # mm: two planes or axes this close are one
WAYS = 16  # directions a face's outline is read in: fewer points hold a tilt less, so the answer errs wide
OUTLINE = 0.05  # mm: how far a curved edge's points may leave it


def leaves(node) -> dict:
    """Each part of `node`'s tree with a body of its own, by the part's id."""
    return {id(n.part): n for n in walk(node) if n.body is not None}


def _bad(message: str, target) -> ModelError:
    return ModelError(message, path=str(target), code="not-measurable")


def place_of(target):
    """What a target names on its part: a port's face followed down to it, else itself."""
    if isinstance(target, Port):
        target = port_origin(target).ref
    return target


class Surfaces:
    """The surfaces named on `node`'s tree. `of(target)` reads one; the same faces give the same object."""

    def __init__(self, node):
        self.node = node
        self.leaves = leaves(node)
        self._made: dict = {}

    def leaf(self, target):
        part = end_part(target)
        found = self.leaves.get(id(part))
        if found is None:
            raise _bad(f"{target} is on no part with a body below {self.node.part.path}", target)
        return found

    def _faces(self, leaf, target) -> list:
        """`(face, its tags)` for each face `target` names on the placed body."""
        table = leaf.body.table.faces
        if isinstance(target, Ref):
            return [(key.face, table.get(key, ())) for key in leaf.faces(target)]
        return [(key.face, tags) for key, tags in table.items() if any(allow_covers(target, t) for t in tags)]

    def of(self, target) -> Surface:
        target = place_of(target)
        if not isinstance(target, (Feature, FeatureInstance, Ref)):
            raise _bad(f"{target} is a whole part: name the face or round of it that is meant", target)
        leaf = self.leaf(target)
        faces = self._faces(leaf, target)
        if not faces:
            raise _bad(f"{target} has no face left on the finished part", target)
        rounds = [(f, t) for f, t in faces if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
        flats = [(f, t) for f, t in faces if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
        if rounds and not (isinstance(target, Ref) and flats):
            found = self._round(leaf, target, rounds)
        elif flats:
            found = self._flat(leaf, target, flats)
        else:
            raise _bad(f"{target} is neither flat nor a cylinder", target)
        key, surface = found
        return self._made.setdefault(key, surface)

    # --- flats -----------------------------------------------------------------------------------------

    def _flat(self, leaf, target, faces) -> tuple:
        normal, at = _facing(faces[0][0])
        for f, _ in faces[1:]:
            n, p = _facing(f)
            if n @ normal < 1 - 1e-9 or abs((p - at) @ normal) > SAME:
                raise _bad(f"{target} has flat faces in several planes: name one (self.body.top)", target)
        points = outline([f for f, _ in faces], normal)
        key = (id(leaf.part), "plane", *np.round(normal, 6), round(float(at @ normal), 6),
               *np.round(points.mean(axis=0), 4))
        return key, Surface(str(target), "plane", tuple(map(tuple, points)), tuple(normal),
                            part=leaf.part.path)

    # --- rounds ----------------------------------------------------------------------------------------

    def _round(self, leaf, target, faces) -> tuple:
        first = BRepAdaptor_Surface(faces[0][0]).Cylinder()
        axis, at, r = xyz_array(first.Axis().Direction()), xyz_array(first.Axis().Location()), first.Radius()
        if axis[int(np.argmax(np.abs(axis)))] < 0:
            axis = -axis
        spans, inner = [], None
        for f, _ in faces:
            c = BRepAdaptor_Surface(f).Cylinder()
            d, p = xyz_array(c.Axis().Direction()), xyz_array(c.Axis().Location())
            off = p - at
            if abs(d @ axis) < 1 - 1e-9 or np.linalg.norm(off - (off @ axis) * axis) > SAME or abs(c.Radius() - r) > SAME:
                raise _bad(f"{target} has rounds of several sizes or axes: name one (self.holes[0], "
                           f"self.body.side)", target)
            _, _, v0, v1 = BRepTools.UVBounds_s(f)
            spans += [float((p + v * d - at) @ axis) for v in (v0, v1)]
            n, on = _facing(f)
            inner = bool(n @ (on - at - ((on - at) @ axis) * axis) < 0)
        lo, hi = min(spans), max(spans)
        # a round two features share (a turned seat beside a run of one diameter) is each one's own length of it
        tools = self._made_over(leaf, target, axis, at)
        if tools is not None and min(hi, tools[1]) - max(lo, tools[0]) > SAME:
            lo, hi = max(lo, tools[0]), min(hi, tools[1])
        ends = tuple(tuple(map(float, at + v * axis)) for v in (lo, hi))
        key = (id(leaf.part), "cylinder", round(r, 6), *np.round(ends[0], 5), *np.round(ends[1], 5))
        return key, Surface(str(target), "cylinder", ends, tuple(axis), r, self._size(leaf, target, faces, 2 * r, inner),
                            inner, leaf.part.path)

    @staticmethod
    def _made_over(leaf, target, axis, at) -> tuple | None:
        feature = target.node if isinstance(target, Ref) else getattr(target, "feature", target)
        boxes = [b for (f, _), bs in (leaf.tools or {}).items() if f is feature for b in bs]
        along = [float((np.array(leaf.to_world((x, y, z))) - at) @ axis) for b in boxes
                 for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
        return (min(along), max(along)) if along else None

    @staticmethod
    def _size(leaf, target, faces, d: float, inner: bool) -> tuple | None:
        """The diameter's `(upper, lower)` deviations: the fit its part declares on it by name, else the one on a feature
        whose face this is (two steps of one diameter share a face, each with its own fit)."""
        mine = [f for f in leaf.part.declared_fits if f.shaft != inner]
        tags = [t for _, ts in faces for t in ts]
        fit = next((f for f in mine if same_target(f.target, target)), None) or \
            next((f for f in mine if any(allow_covers(f.target, t) for t in tags)), None)
        return None if fit is None else limits(fit.cls, d)


def _facing(face) -> tuple:
    """`(outward normal, point)` at the middle of a face."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
    n = xyz_array(n)
    return n / np.linalg.norm(n), xyz_array(p)


def outline(faces, normal) -> np.ndarray:
    """The outermost points of coplanar `faces`, one for each of `WAYS` directions in their plane."""
    points = []
    for face in faces:
        for edge in edges_of(face):
            curve = BRepAdaptor_Curve(edge)
            walked = GCPnts_UniformDeflection(curve, OUTLINE)
            points += [xyz_array(walked.Value(i + 1)) for i in range(walked.NbPoints())]
    points = np.array(points)
    u = np.cross(normal, np.eye(3)[int(np.argmin(np.abs(normal)))])
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    turns = np.arange(WAYS) * 2 * math.pi / WAYS
    far = (points @ np.array([u, v]).T) @ np.array([np.cos(turns), np.sin(turns)])
    return points[sorted(set(np.argmax(np.round(far, 9), axis=0)))]
