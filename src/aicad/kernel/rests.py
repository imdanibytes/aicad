"""`rests()` solved (W1, relations spec §5.6, #81): a part's pose from contact, when its assembly is evaluated.

`rest_step(built, rest)` runs as one step of the assembly's placement order (`evaluate._placement_order`), after the
part's own `.at()` start and after every child holding a support is placed (or rested: rests on rests run in
dependency order). The part (its subtree's solids, as placed at its start) moves along `along` until it touches the
support faces:

1. **The mesh tier.** Both sides are triangulated (a copy meshed at the mesh tier's chord error, as
   `measure.triangles` does, its long triangles quartered), and the least travel `t` at which they meet is found by casting each vertex of each mesh along
   ±`along` onto the other's triangles, every vertex against every triangle in its shadow at once (numpy: the
   triangles projected on the plane across `along`, a vertex's barycentric weights read there). Casting misses an
   edge crossing an edge between vertices; the exact tier catches it.
2. **The exact tier.** From `BACK` short of the mesh's travel (backing off further while the exact distance reads
   overlap), Newton-like steps on OCCT's exact distance (`BRepExtrema_DistShapeShape`): each moves by the remaining
   gap over its direction's share of `along`, aiming at a gap of `GAP`; a step that lands in overlap is halved back
   (bisection between the last clear travel and the first overlapping one), until the gap is under `TOUCH` (1e-4mm).
   It never stops in overlap: a common volume is never left.
3. **A rocker** (`tilt=`, two groups of supports): the turn θ about the tilt axis (through the part's origin at its
   start) at which both groups' travels are equal, by the secant method, first on the mesh's travels and then on the
   exact ones; the part then moves by the lesser, so it touches one group and lies within `TOUCH` of the other.

Nothing touched within `travel` is `rests-no-contact`, a part overlapping its supports at its start `bad-relation`,
each at the `rests()` line. The settled pose replaces the start (`Built.placed_by`: `{"by": "rests", ...}`); each
support part's contact points (on the support, in the assembly's own frame) are kept in the assembly's
`Built.rested` by its relation, read placed by `Related.contacts` (`kernel.related`) and `aicad.checks.rest_points`.
A support touched only at a face's edge (every contact point and their centroid within `EDGE` of an edge of its
faces that is a real edge: not a seam, not between two of its faces meeting smooth) is the `rests-on-edge` warning
(`lint`)."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp_Face
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref, walk
from aicad.core.part import Part
from aicad.core.relations import end_part
from aicad.diagnostics import WARNING, Diagnostic
from aicad.kernel.common import compound, edge_faces
from aicad.kernel.faces import faces_of
from aicad.kernel.triangulate import face_triangles
from aicad.tree import _q

GAP = 1e-5  # mm: the gap the exact steps aim at (under TOUCH, never overlap)
TOUCH = 1e-4  # mm: a gap this small is contact
OVERLAP = 1e-9  # mm: an exact distance this small reads as overlap (or touching exactly): stepped back from
BACK = 0.25  # mm: the exact tier starts this far short of the mesh's travel (its error, `triangles.SLACK`, and more)
EDGE = 0.05  # mm: a contact this near a face's edge is at the edge
SMOOTH = 0.9998  # two faces' normals' cosine at their shared edge, at least, for the edge not to count (~1deg)
CHUNK = 2_000_000  # vertex-triangle pairs a cast reads at once
LONGEST = 4.0  # mm: a mesh triangle's longest edge, at most, after quartering
MOST = 400_000  # triangles: a side with more is solved on the exact tier alone
NO_CONTACT = "rests-no-contact"
ON_EDGE = "rests-on-edge"


@dataclass(frozen=True)
class Contacts:
    """One `rests` relation's contacts, solved: `points` on the support (the assembly's own frame), and `edge`, the
    same points when the support is touched only at a face's edge (else empty)."""

    points: tuple
    edge: tuple = ()


def rest_step(built, rest) -> None:
    """Solve `rest` (a `core.part_joints.Rest`) in the assembly node `built`: move its part's node to the settled pose,
    record it in `placed_by`, keep each relation's contacts in `built.rested`."""
    part = rest.part
    node = built.children[part.name]
    shapes = [s.shape for s in node.solids()]
    if not shapes:
        raise ModelError(f"rests() moves {part.path} until it touches; it has no body to touch with", path=part.path,
                         code="bad-relation", source=rest._source)
    groups = [_group_faces(built, rest, g) for g in rest.groups]
    origin = np.array(node.to_world((0.0, 0.0, 0.0)))
    axis = None
    if rest.tilt is not None:
        axis = np.array(_placed(node, rest.tilt))
    solve = _Solve(compound(shapes), groups, np.array(rest.along), origin, axis, rest.travel, rest, part)
    theta, t = solve.solve()
    trsf = solve.trsf(theta, t)
    moved = node.moved(trsf)
    built.children[part.name] = moved
    start = built.placed_by.get(part.name)
    built.placed_by[part.name] = {
        "by": "rests", "on": [[str(e) for e in g] for g in rest.groups], "along": [_r(c) for c in rest.along],
        "travel": _q(t), "turn": _q(math.degrees(theta), "deg"),
        "tilt": None if rest.tilt is None else [_r(c) for c in rest.tilt], "start": start, "source": rest._source}
    placed = compound([s.shape for s in moved.solids()])
    for rel in rest.relations:
        faces = [f for g in rest.groups for e in g if end_part(e) is rel.b for f in _end_faces(built, e, rest)]
        built.rested[rel] = _contacts(placed, faces)


def _r(c: float) -> float:
    return round(float(c), 12) + 0.0


def _placed(node, v) -> tuple:
    """A direction in `node`'s own axes, as placed."""
    if node.placement is None:
        return tuple(v)
    d = gp_Dir(*v).Transformed(node.placement)
    return d.X(), d.Y(), d.Z()


# --- the supports' faces --------------------------------------------------------------------------------------------


def _node(built, part):
    for n in walk(built):
        if n.part is part:
            return n
    return None


def _end_faces(built, end, rest) -> list:
    """The faces (as placed in `built`) of one support end: a face ref's, a feature's (one instance's), a part's
    (its subtree's solids')."""
    if isinstance(end, Ref):
        return [k.face for k in built.faces(end)]
    part = end_part(end)
    node = _node(built, part)
    if node is None:
        raise ModelError(f"rests() support {end} is not in {built.part.path}'s build", path=rest.part.path,
                         code="bad-relation", source=rest._source)
    if isinstance(end, Part):
        return [f for s in node.solids() for f in faces_of(s.shape)]
    feature, index = (end.feature, end.index) if isinstance(end, FeatureInstance) else (end, None)
    if not isinstance(feature, Feature) or node.body is None:
        return []
    return [key.face for key, tags in node.body.table.faces.items()
            if any(t.feature is feature and (index is None or t.index == index) for t in tags)]


@dataclass
class _Group:
    """One group of supports: its faces, their compound, their mesh (`tris` (m, 3, 3), `verts` (k, 3); None for no
    mesh)."""

    faces: list
    shape: object
    tris: np.ndarray | None
    verts: np.ndarray | None


def _group_faces(built, rest, group) -> _Group:
    faces = [f for e in group for f in _end_faces(built, e, rest)]
    if not faces:
        names = ", ".join(str(e) for e in group)
        raise ModelError(f"rests() supports {names} have no faces in the build", path=rest.part.path,
                         code="bad-relation", source=rest._source)
    tris, verts = _mesh(faces)
    return _Group(faces, compound(faces), tris, verts)


def _mesh(faces) -> tuple:
    """`(triangles (m, 3, 3), vertices (k, 3))` of `faces`, meshed on a copy (the model's shapes carry no
    triangulation of ours) to `kernel.triangulate.DEFLECTION`, each triangle longer than `LONGEST` quartered until none is (a flat face's
    two triangles give a vertex every few mm to cast); `(None, None)` where OCCT cannot mesh one, or past `MOST`."""
    out = face_triangles(faces, MOST)  # `kernel.triangulate`: each face's triangles, outward
    if out is None:
        return None, None
    tris = np.concatenate(out)
    for _ in range(12):
        long = np.linalg.norm(np.roll(tris, -1, axis=1) - tris, axis=2).max(axis=1) > LONGEST
        if not long.any() or len(tris) + 3 * long.sum() > MOST:
            break
        a, b, c = tris[long, 0], tris[long, 1], tris[long, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tris = np.concatenate([tris[~long], np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1),
                               np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    if len(tris) > MOST:
        return None, None
    return tris, np.unique(tris.reshape(-1, 3), axis=0)


# --- the solve ------------------------------------------------------------------------------------------------------


def _rotation(axis: np.ndarray, theta: float) -> np.ndarray:
    k = axis / np.linalg.norm(axis)
    kx = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(theta) * kx + (1.0 - math.cos(theta)) * (kx @ kx)


class _Solve:
    def __init__(self, shape, groups, along, origin, axis, travel, rest, part):
        self.shape, self.groups, self.d = shape, groups, along / np.linalg.norm(along)
        self.origin, self.axis, self.travel, self.rest, self.part = origin, axis, travel, rest, part
        self.tris, self.verts = _mesh(faces_of(shape))
        self.exact_calls = 0
        self.touch, self.gap = TOUCH, GAP  # the exact tier's contact and aim (a rocker's finer, `solve`)

    # poses ---------------------------------------------------------------------------------------------------------

    def trsf(self, theta: float, t: float) -> gp_Trsf:
        """The move from the start: turned `theta` about the tilt axis through the origin, then `t` along."""
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*(float(c) for c in t * self.d)))
        if self.axis is None or theta == 0.0:
            return move
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(*map(float, self.origin)), gp_Dir(*map(float, self.axis))), theta)
        return move.Multiplied(turn)

    def _posed(self, theta: float) -> tuple:
        if self.tris is None or self.axis is None or theta == 0.0:
            return self.tris, self.verts
        r = _rotation(self.axis, theta)
        o = self.origin
        return (self.tris - o) @ r.T + o, (self.verts - o) @ r.T + o

    # the mesh tier -------------------------------------------------------------------------------------------------

    def mesh_travel(self, theta: float, g: _Group) -> float | None:
        """The least travel at which the part's mesh (turned `theta`) meets `g`'s, None without meshes; inf for
        none ahead within `travel`."""
        if self.tris is None or g.tris is None:
            return None
        tris, verts = self._posed(theta)
        lo, hi = -BACK, self.travel + BACK
        return min(_cast(verts, self.d, g.tris, lo, hi), _cast(g.verts, -self.d, tris, lo, hi))

    # the exact tier ------------------------------------------------------------------------------------------------

    def exact(self, theta: float, t: float, g: _Group) -> tuple:
        """`(distance, the largest share of along among its nearest pairs' directions)` at `(theta, t)`."""
        self.exact_calls += 1
        moved = self.shape.Moved(TopLoc_Location(self.trsf(theta, t)))
        ext = BRepExtrema_DistShapeShape(moved, g.shape)
        if not ext.IsDone():
            raise ModelError(f"rests(): OCCT could not measure {self.part.path} against its supports",
                             path=self.part.path, code="feature-failed", source=self.rest._source)
        d = ext.Value()
        cos = -1.0
        if d > OVERLAP:
            for i in range(1, ext.NbSolution() + 1):
                p, q = ext.PointOnShape1(i), ext.PointOnShape2(i)
                w = np.array([q.X() - p.X(), q.Y() - p.Y(), q.Z() - p.Z()])
                n = np.linalg.norm(w)
                if n > 0:
                    cos = max(cos, float(w @ self.d) / n)
        return d, cos

    def refine(self, theta: float, g: _Group, start: float | None) -> float | None:
        """The travel at `theta` where the part touches `g` (gap under `self.touch`, never overlapping), from `start`
        (the mesh's travel; None: no mesh, or none it found, from the start pose), else None (nothing touched within
        `travel`)."""
        t = (start - BACK) if start is not None else 0.0
        cap = (start + BACK) if start is not None else math.inf
        d, cos = self.exact(theta, t, g)
        back = BACK
        while d <= OVERLAP:  # overlapping (an edge the mesh missed, or a start inside): back off
            back *= 4
            if back > 4 * (self.travel + BACK) + 100:
                raise ModelError(f"rests(): {self.part.path} overlaps its supports at its start; start it clear of "
                                 f"them, before them along {_dir_text(self.d)}", path=self.part.path,
                                 code="bad-relation", source=self.rest._source)
            t = (start if start is not None else 0.0) - back
            d, cos = self.exact(theta, t, g)
        hi = cap
        for _ in range(200):
            if d <= self.touch:
                return t
            if t > self.travel + TOUCH:
                return None
            step = (d - self.gap) / max(cos, 0.02)
            if start is None:  # no mesh to bound it: never past a thin support in one step
                step = min(step, max(4 * d, 1.0))
            nt = t + step
            if nt >= hi:
                nt = (t + hi) / 2
            nd, ncos = self.exact(theta, nt, g)
            if nd <= OVERLAP:
                hi = nt
                if hi - t < 1e-9:
                    return t
            else:
                t, d, cos = nt, nd, ncos
                if hi - t < 1e-6 and hi == cap:  # the mesh's bound reached clear (a thin support passed): go on
                    hi = cap = math.inf
        return t if d <= self.touch else None

    def travel_at(self, theta: float, g: _Group, exact: bool) -> float | None:
        """`g`'s travel at `theta`: the mesh's, or refined exactly; where the mesh's cast finds nothing ahead (an edge
        crossing an edge between its vertices), the exact tier's alone, from the start pose, before none is said."""
        m = self.mesh_travel(theta, g)
        if m is not None and math.isinf(m):
            return self.refine(theta, g, None)
        if not exact:
            return m
        return self.refine(theta, g, m)

    # solving -------------------------------------------------------------------------------------------------------

    def _none(self) -> ModelError:
        on = "; ".join(", ".join(str(e) for e in g) for g in self.rest.groups)
        return ModelError(f"rests(): {self.part.path} touches nothing of {on} within {self.travel:g}mm along "
                          f"{_dir_text(self.d)} of its start: start it nearer, over its supports, or give a longer "
                          f"travel=", path=self.part.path, code="rests-no-contact", source=self.rest._source)

    def solve(self) -> tuple:
        """`(theta, t)`: the settled turn (rad) and travel (mm)."""
        if self.axis is None:
            t = self.travel_at(0.0, self.groups[0], True)
            if t is None or t > self.travel + TOUCH:
                raise self._none()
            return 0.0, self._started_clear(t)
        theta = 0.0
        if self.tris is not None and all(g.tris is not None for g in self.groups):
            theta = self._secant(theta, False, 1e-6)
        # the exact travels to a twentieth of TOUCH, so both groups' can be brought within TOUCH of each other: the
        # part moved by the lesser touches one group and lies within TOUCH of the other, each with its contacts
        self.touch, self.gap = TOUCH / 20, GAP / 20
        theta = self._secant(theta, True, TOUCH / 4)
        t1, t2 = (self.travel_at(theta, g, True) for g in self.groups)
        self.touch, self.gap = TOUCH, GAP
        if t1 is None or t2 is None or min(t1, t2) > self.travel + TOUCH:
            raise self._none()
        if abs(t1 - t2) > TOUCH / 2:  # turning about tilt never brings both groups to touch
            first, second = (self.rest.groups[k] for k in ((0, 1) if t1 < t2 else (1, 0)))
            raise ModelError(f"rests(): {self.part.path} turned about its tilt axis touches "
                             f"{', '.join(str(e) for e in first)} but never {', '.join(str(e) for e in second)} "
                             f"too ({abs(t1 - t2):.4f}mm apart at best): a rocker's tilt axis lies across the line "
                             f"between its two supports", path=self.part.path, code="rests-no-contact",
                             source=self.rest._source)
        return theta, self._started_clear(min(t1, t2))

    def _started_clear(self, t: float) -> float:
        """`t`, refused where it is back against `along` (the part started inside its supports)."""
        if t < -0.01:
            raise ModelError(f"rests(): {self.part.path} overlaps its supports at its start (it would settle "
                             f"{-t:.3f}mm back against along {_dir_text(self.d)}); start it clear of them",
                             path=self.part.path, code="bad-relation", source=self.rest._source)
        return t

    def _secant(self, theta: float, exact: bool, tol: float) -> float:
        """The turn at which the two groups' travels are equal, by the secant method from `theta`, kept inside a
        bracket once two turns straddle the root (a step leaving it, or a flat one, bisects it)."""
        def f(th):
            a, b = (self.travel_at(th, g, exact) for g in self.groups)
            if a is None or b is None:
                raise self._none()
            return a - b

        x0, f0 = theta, f(theta)
        if abs(f0) <= tol:
            return x0
        x1 = theta + (1e-3 if exact else 1e-2)
        f1 = f(x1)
        below = above = None  # the nearest turns read with f < 0 and f > 0: a bracket once both are
        for x, fx in ((x0, f0), (x1, f1)):
            below, above = _bracket(below, above, x, fx)
        for _ in range(60):
            if abs(f1) <= tol:
                break
            x2 = None
            if f1 != f0:
                x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
                x2 = max(min(x2, x1 + 0.5), x1 - 0.5)  # a step of at most ~30deg
                x2 = max(min(x2, 1.5), -1.5)
            if below is not None and above is not None:
                lo, hi = sorted((below[0], above[0]))
                if hi - lo < 1e-12:
                    break
                if x2 is None or not lo < x2 < hi:
                    x2 = (lo + hi) / 2
            elif x2 is None:
                break
            x0, f0 = x1, f1
            x1, f1 = x2, f(x2)
            below, above = _bracket(below, above, x1, f1)
        best = min((p for p in ((x0, f0), (x1, f1), below, above) if p is not None), key=lambda p: abs(p[1]))
        return best[0]


def _bracket(below, above, x: float, fx: float) -> tuple:
    """`(below, above)` with `(x, fx)` taken in: the turns read with f < 0 and f > 0 whose f is nearest 0."""
    if fx < 0 and (below is None or fx > below[1]):
        below = (x, fx)
    elif fx > 0 and (above is None or fx < above[1]):
        above = (x, fx)
    return below, above


def _dir_text(d) -> str:
    return "(" + ", ".join(f"{_r(round(c, 6)):g}" for c in d) + ")"


# --- casting --------------------------------------------------------------------------------------------------------


def _basis(d: np.ndarray) -> tuple:
    a = np.array([1.0, 0.0, 0.0]) if abs(d[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(d, a)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(d, e1)


def _cast(points: np.ndarray, d: np.ndarray, tris: np.ndarray, lo: float, hi: float) -> float:
    """The least `s` in [`lo`, `hi`] at which a point of `points` moved `s` along `d` lies on a triangle of `tris`;
    inf for none. Vectorised: each chunk of triangles (sorted across `d`, so a chunk lies together) against the points
    in its shadow."""
    if not len(points) or not len(tris):
        return math.inf
    e1, e2 = _basis(d)
    px, py, ph = points @ e1, points @ e2, points @ d
    tx, ty, th = tris @ e1, tris @ e2, tris @ d  # (m, 3) each
    eps = 1e-9
    det = (tx[:, 1] - tx[:, 0]) * (ty[:, 2] - ty[:, 0]) - (tx[:, 2] - tx[:, 0]) * (ty[:, 1] - ty[:, 0])
    keep = ((th.max(1) >= ph.min() + lo - eps) & (th.min(1) <= ph.max() + hi + eps)
            & (tx.max(1) >= px.min() - eps) & (tx.min(1) <= px.max() + eps)
            & (ty.max(1) >= py.min() - eps) & (ty.min(1) <= py.max() + eps) & (np.abs(det) > 1e-14))
    if not keep.any():
        return math.inf
    tx, ty, th, det = tx[keep], ty[keep], th[keep], det[keep]
    order = np.argsort(tx.mean(1))
    tx, ty, th, det = tx[order], ty[order], th[order], det[order]
    best = math.inf
    size = max(1, min(len(tx), CHUNK // max(1, len(px))))
    for i in range(0, len(tx), size):
        cx, cy, ch, cd = tx[i:i + size], ty[i:i + size], th[i:i + size], det[i:i + size]
        mask = ((px >= cx.min() - eps) & (px <= cx.max() + eps) & (py >= cy.min() - eps) & (py <= cy.max() + eps))
        if not mask.any():
            continue
        qx, qy, qh = px[mask][:, None], py[mask][:, None], ph[mask][:, None]
        x0, y0 = cx[:, 0], cy[:, 0]
        l1 = ((qx - x0) * (cy[:, 2] - y0) - (cx[:, 2] - x0) * (qy - y0)) / cd
        l2 = ((cx[:, 1] - x0) * (qy - y0) - (qx - x0) * (cy[:, 1] - y0)) / cd
        l0 = 1.0 - l1 - l2
        tol = -1e-9
        inside = (l0 >= tol) & (l1 >= tol) & (l2 >= tol)
        s = l0 * ch[:, 0] + l1 * ch[:, 1] + l2 * ch[:, 2] - qh
        s = np.where(inside & (s >= lo) & (s <= hi), s, np.inf)
        best = min(best, float(s.min()))
    return best


# --- contacts -------------------------------------------------------------------------------------------------------


def _contacts(placed, faces) -> Contacts:
    """The contact points of the settled part `placed` on `faces` (none where it does not touch them), and whether it
    touches them only at an edge."""
    if not faces:
        return Contacts(())
    support = compound(faces)
    ext = BRepExtrema_DistShapeShape(placed, support)
    if not ext.IsDone() or ext.Value() > 2 * TOUCH:
        return Contacts(())
    least = ext.Value()
    points = []
    for i in range(1, ext.NbSolution() + 1):
        q = ext.PointOnShape2(i)
        if ext.PointOnShape1(i).Distance(q) > least + 2e-5:  # a solution farther than the least: not in contact
            continue
        p = (q.X(), q.Y(), q.Z())
        if all(max(abs(a - b) for a, b in zip(p, o)) > 1e-3 for o in points):
            points.append(p)
    edges = _Edges(support, faces)
    centre = tuple(sum(c) / len(points) for c in zip(*points))
    near = all(edges.near(p) for p in points) and edges.near(centre)
    return Contacts(tuple(points), tuple(points) if near else ())


class _Edges:
    """The real edges of a support's faces: not degenerate, not a seam, not shared by two of its faces meeting smooth;
    `near(point)` whether one lies within `EDGE`."""

    def __init__(self, support, faces):
        self.ancestors = edge_faces(support)
        self.edges = []
        for i in range(1, self.ancestors.Extent() + 1):
            edge = TopoDS.Edge(self.ancestors.FindKey(i))
            if BRep_Tool.Degenerated_s(edge):
                continue
            around = [TopoDS.Face(f) for f in self.ancestors.FindFromIndex(i)]
            if any(BRep_Tool.IsClosed_s(edge, f) for f in around):
                continue  # a seam
            self.edges.append((edge, around))
        self.smooth: dict = {}

    def near(self, point) -> bool:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        for k, (edge, around) in enumerate(self.edges):
            ext = BRepExtrema_DistShapeShape(vertex, edge)
            if not ext.IsDone() or ext.Value() > EDGE:
                continue
            if k not in self.smooth:
                self.smooth[k] = len(around) >= 2 and _smooth(around[0], around[1], ext.PointOnShape2(1))
            if not self.smooth[k]:
                return True
        return False


def _normal(face, p: gp_Pnt) -> np.ndarray:
    uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(face)).ValueOfUV(p, 1e-7)
    at, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(uv.X(), uv.Y(), at, n)
    length = n.Magnitude()
    return np.array([n.X(), n.Y(), n.Z()]) / length if length > 0 else np.zeros(3)


def _smooth(f1, f2, p: gp_Pnt) -> bool:
    """Whether faces `f1` and `f2` meet smooth at `p` (their outward normals within ~1deg)."""
    return float(_normal(f1, p) @ _normal(f2, p)) >= SMOOTH


# --- reading --------------------------------------------------------------------------------------------------------


def contacts_of(node, relation) -> tuple:
    """`relation`'s contact points, world, from the node of the assembly that solved it (empty where none)."""
    got = node.rested.get(relation)
    return () if got is None else tuple(node.to_world(p) for p in got.points)


def lint(built) -> list[Diagnostic]:
    """`rests-on-edge`: each `rests()` support touched only at an edge of its faces, at its assembly, naming the
    point, flagging the part and the support's part."""
    out = []
    for node in walk(built):
        for rel, got in node.rested.items():
            if not got.edge:
                continue
            points = [node.to_world(p) for p in got.edge]
            at = ", ".join("(" + ", ".join(f"{c:.3f}" for c in p) + ")" for p in points[:3])
            out.append(Diagnostic(
                WARNING, ON_EDGE, node.part.path,
                f"{rel.a.path} rests on {rel.b.path} only at the edge of its faces, at {at}mm (within {EDGE}mm): a "
                f"knife edge, which wears and slips off under play; rest it on the face (move its start across "
                f"along {_dir_text(rel.along)}, or widen the support), or allow('{ON_EDGE}', on=self.x, "
                f"reason=...) where it is meant", source=rel._source, location=points[0],
                flags=frozenset({rel.a, rel.b})))
    return out


__all__ = ["EDGE", "NO_CONTACT", "ON_EDGE", "TOUCH", "Contacts", "contacts_of", "lint", "rest_step"]
