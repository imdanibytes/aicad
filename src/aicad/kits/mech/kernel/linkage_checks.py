"""The kernel's half of `mech.folds_ok` (`aicad.kits.mech.holding`): how flat a linkage folds. Every body of the
checking assembly is meshed as placed (a copy: the placed shapes are shared), the units a pose moves moved there
(`kernel.measure._step_moves`, as a sweep's step), and its nodes seen in the linkage's plane: the least width of their
outline in the plane (the convex hull's, by rotating calipers) is the bundle's thickness, the extent square to it its
length, the extent along the normal its width. The built pose is measured beside it, for the message."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.checks import FAIL, PASS, RigidSweep
from aicad.kernel.measure import _result, _step_moves
from aicad.kernel.units import rel

DEFLECTION = 0.5  # mm: the mesh's chord sag (a tube's outline read within it)
ANGULAR = 0.5  # rad


def _nodes(shape) -> np.ndarray:
    """A copy of `shape` meshed, its nodes (n, 3) where it is placed."""
    copied = BRepBuilderAPI_Copy(shape, True, False).Shape()
    BRepMesh_IncrementalMesh(copied, DEFLECTION, False, ANGULAR, False)
    out = []
    exp = TopExp_Explorer(copied, TopAbs_FACE)
    while exp.More():
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(TopoDS.Face(exp.Current()), loc)
        if tri is not None:
            t = loc.Transformation()
            m = np.array([[t.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
            pts = np.array([(p.X(), p.Y(), p.Z()) for p in (tri.Node(i) for i in range(1, tri.NbNodes() + 1))])
            out.append(pts @ m[:, :3].T + m[:, 3])
        exp.Next()
    return np.concatenate(out) if out else np.zeros((0, 3))


def _matrix(trsf) -> np.ndarray:
    return np.array([[trsf.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])


def _hull(pts: np.ndarray) -> np.ndarray:
    """The convex hull of 2D points, counter-clockwise (Andrew's monotone chain)."""
    p = np.unique(np.round(pts, 6), axis=0)
    if len(p) < 3:
        return p
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(points):
        out = []
        for q in points:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (q[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(tuple(q))
        return out

    lower, upper = half(p), half(p[::-1])
    return np.array(lower[:-1] + upper[:-1])


def outline_size(pts: np.ndarray) -> tuple:
    """`(thickness, length, angle deg)`: the least width of the points' outline (rotating calipers over the hull's
    edges), the extent square to it, and the direction of that length in the plane."""
    hull = _hull(pts)
    if len(hull) < 3:
        span = np.ptp(pts, axis=0) if len(pts) else np.zeros(2)
        return 0.0, float(np.hypot(*span)), math.degrees(math.atan2(span[1], span[0])) if len(pts) else 0.0
    best = None
    for k in range(len(hull)):
        e = hull[(k + 1) % len(hull)] - hull[k]
        n = math.hypot(*e)
        if n < 1e-12:
            continue
        d = e / n
        across = np.array([-d[1], d[0]])
        w = float(np.ptp(hull @ across))
        if best is None or w < best[0]:
            best = (w, float(np.ptp(hull @ d)), math.degrees(math.atan2(d[1], d[0])))
    return best


def _size(node, decl, moves: dict) -> tuple:
    """`(thickness, length, width, angle)` of every body of `node` with `moves` applied, in the linkage's plane."""
    origin = np.array(decl.origin)
    u, v, n = (np.array(a) for a in decl.axes)
    inv = None if node.placement is None else _matrix(node.placement.Inverted())
    cache = node.__dict__.setdefault("_fold_nodes", {})
    plane, along = [], []
    for child, body in node.bodies():
        key = rel(node, child.part)
        pts = cache.get(id(body))
        if pts is None:
            pts = cache[id(body)] = _nodes(body.shape)
        trsf, k = moves.get(key), key
        while trsf is None and "." in k:  # a body below a moved unit moves with it
            k = k.rsplit(".", 1)[0]
            trsf = moves.get(k)
        if trsf is not None:
            m = _matrix(trsf)
            pts = pts @ m[:, :3].T + m[:, 3]
        if inv is not None:
            pts = pts @ inv[:, :3].T + inv[:, 3]
        d = pts - origin
        plane.append(np.column_stack([d @ u, d @ v]))
        along.append(d @ n)
    if not plane:
        return None
    t, length, angle = outline_size(np.concatenate(plane))
    w = np.concatenate(along)
    return t, length, float(np.ptp(w)), angle


def run_folds(node, decl, call):
    stub = RigidSweep(name=decl.label, source=decl.source)
    moves = _step_moves(node, stub, decl.moves)
    folded = _size(node, decl, moves)
    if folded is None:
        return _result(node, decl, FAIL, f"{decl.label}: nothing to measure: no part of it has a body")
    built = _size(node, decl, {})
    t, length, width, _ = folded
    text = f"{t:.4g} thick x {length:.4g} long, {width:.4g}mm wide"
    shown = f"{text} at {decl.pose}"
    was = f"{built[0]:.4g} x {built[1]:.4g} x {built[2]:.4g}mm as built"
    over = [f"{what} {got:.4g}mm over {lim:g}mm" for what, got, lim in
            (("thickness", t, decl.thickness), ("length", length, decl.length), ("width", width, decl.width))
            if lim is not None and got > lim + 1e-6]
    expected = ", ".join(f"{what} <= {lim:g}mm" for what, lim in
                         (("thickness", decl.thickness), ("length", decl.length), ("width", decl.width))
                         if lim is not None)
    if over:
        return _result(node, decl, FAIL, f"{decl.label}: {shown}: {'; '.join(over)} ({was}); fold it flatter: bring "
                                         f"the links' layers closer, or end the range where they lie closest",
                       shown, expected)
    return _result(node, decl, PASS, f"{decl.label}: {shown} ({was})", shown, expected)
