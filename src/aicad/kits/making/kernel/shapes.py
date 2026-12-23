"""A body's faces as points and as filled cubes, for the height maps of `aicad.kits.making.removal`, and the blank a
route starts from."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_REVERSED
from OCP.gp import gp_Ax2, gp_Pnt, gp_Vec

from aicad.kernel.faces import FaceKey, bounds, faces_of, plane_normal
from aicad.kernel.nondestructive import nd_cut, nd_fuse
from aicad.kernel.triangulate import face_triangles
from aicad.kits.making.removal import Blocks
from aicad.kits.making.route import AsCast

DEFLECTION = 0.05  # mm: a mesh's chord error, well under any spacing the maps are read at
OFFSET = (0.000137, 0.000071)  # mm: the columns stand this far off the lattice, so none runs along a face or an edge


def spread_over(tris, spacing: float) -> tuple:
    """`(points, which)`: points over each triangle no further than `spacing` apart, corners and edges among them, and
    the triangle each lies on."""
    tris = np.asarray(tris, float)
    edges = np.linalg.norm(np.roll(tris, -1, axis=1) - tris, axis=2)
    first = edges.argmax(axis=1)  # rows along the longest edge, from it to the corner opposite: a sliver takes few
    a, b, c = (tris[np.arange(len(tris)), (first + k) % 3] for k in range(3))
    base = edges.max(axis=1)
    height = np.linalg.norm(np.cross(b - a, c - a), axis=1) / np.maximum(base, 1e-300)
    n, m = (np.maximum(np.ceil(v / spacing).astype(int), 1) for v in (base, height))
    kinds, kind = np.unique(np.column_stack([n, m]), axis=0, return_inverse=True)
    order = np.argsort(kind.ravel(), kind="stable")
    points, which = [], []
    for (n1, m1), rows in zip(kinds, np.split(order, np.cumsum(np.bincount(kind.ravel()))[:-1])):
        up = np.arange(m1 + 1) / m1
        along = [np.linspace(0, 1, int(math.ceil(n1 * (1 - w) - 1e-9)) + 1) * (1 - w) for w in up]
        v = np.concatenate(along)
        w = np.repeat(up, [len(x) for x in along])
        points.append((a[rows, None] + v[None, :, None] * (b - a)[rows, None] + w[None, :, None] * (c - a)[rows, None])
                      .reshape(-1, 3))
        which.append(np.repeat(rows, len(v)))
    return np.concatenate(points), np.concatenate(which)


def filled(tris, origin, pitch: float, shape: tuple) -> np.ndarray:
    """Which cubes' middles lie inside the closed surface `tris`: the turns it winds round each, summed up its column."""
    tris = np.asarray(tris, float)
    nx, ny, nz = shape
    p = (tris[:, :, :2] - (np.asarray(origin)[:2] + OFFSET)) / pitch
    lo = np.maximum(np.ceil(p.min(axis=1)).astype(int), 0)
    hi = np.minimum(np.floor(p.max(axis=1)).astype(int), (nx - 1, ny - 1))
    size = np.maximum(hi - lo + 1, 0)
    count = size[:, 0] * size[:, 1]
    turns = np.zeros((nx * ny, nz + 1), np.int16)
    order = np.flatnonzero(count)
    for part in np.array_split(order, max(int(count[order].sum() // 4_000_000) + 1, 1)):
        if not len(part):
            continue
        t = np.repeat(part, count[part])
        k = np.arange(len(t)) - np.repeat(np.cumsum(count[part]) - count[part], count[part])
        i, j = lo[t, 0] + k // size[t, 1], lo[t, 1] + k % size[t, 1]
        a, b, c = p[t, 0], p[t, 1], p[t, 2]
        area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        flat = np.abs(area) < 1e-12
        area = np.where(flat, 1.0, area)
        v = ((i - a[:, 0]) * (c[:, 1] - a[:, 1]) - (j - a[:, 1]) * (c[:, 0] - a[:, 0])) / area
        w = ((b[:, 0] - a[:, 0]) * (j - a[:, 1]) - (b[:, 1] - a[:, 1]) * (i - a[:, 0])) / area
        ok = ~flat & (v >= 0) & (w >= 0) & (v + w <= 1)
        z = tris[t, 0, 2] + v * (tris[t, 1, 2] - tris[t, 0, 2]) + w * (tris[t, 2, 2] - tris[t, 0, 2])
        level = np.clip(np.ceil((z - origin[2]) / pitch).astype(int), 0, nz)
        np.add.at(turns, (i[ok] * ny + j[ok], level[ok]), np.where(area[ok] > 0, -1, 1).astype(np.int16))
    return (np.cumsum(turns[:, :nz], axis=1) > 0).reshape(nx, ny, nz)


def blocks_of(tris, pitch: float, box=None) -> tuple:
    """`(blocks, solid)`: the closed surface `tris` as cubes, over the box `(lo, hi)` (its own when None): every cube
    that may hold material, and those whose middle is in it."""
    lo, hi = box if box is not None else (tris.reshape(-1, 3).min(axis=0), tris.reshape(-1, 3).max(axis=0))
    origin = np.asarray(lo, float) - pitch / 2
    shape = tuple(int(math.ceil(s)) for s in (np.asarray(hi) - origin) / pitch + 1)
    solid = filled(tris, origin, pitch, shape)
    full = solid.copy()
    points, _ = spread_over(tris, pitch / 2)
    at = np.rint((points - origin) / pitch).astype(int)
    at = at[((at >= 0) & (at < shape)).all(axis=1)]
    full[at[:, 0], at[:, 1], at[:, 2]] = True
    return Blocks(origin, pitch, full), solid


def triangles(shape) -> tuple:
    """`(faces, tris, which)`: the body's faces, their triangles as one array, and the face each is on."""
    from aicad.errors import AicadError

    faces = faces_of(shape)
    per = face_triangles(faces, deflection=DEFLECTION)
    if per is None:
        raise AicadError("the part's faces can't be meshed, so its route can't be read", code="kernel-op")
    return faces, np.concatenate(per), np.repeat(np.arange(len(faces)), [len(p) for p in per])


def _tube(axis, start: float, length: float, inner: float, outer: float):
    d, o = axis.Direction(), axis.Location()
    at = gp_Ax2(gp_Pnt(o.X() + start * d.X(), o.Y() + start * d.Y(), o.Z() + start * d.Z()), d)
    solid = BRepPrimAPI_MakeCylinder(at, outer, length).Shape()
    if inner <= 1e-6:
        return solid
    return nd_cut(solid, BRepPrimAPI_MakeCylinder(at, inner, length).Shape()).Shape()


def cast_blank(shape, machined, holes: set, proud: float) -> tuple:
    """`(blank, unread)`: `shape` with each face `machined(face)` marks standing `proud` (planes and cylinders) and
    each face of `holes` filled in; `unread`, the marked faces of other kinds, which it leaves as they are."""
    adds, unread = [], []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind, in_hole = surface.GetType(), FaceKey(face) in holes
        if kind == GeomAbs_Cylinder and (in_hole or machined(face)):
            c = surface.Cylinder()
            _, _, v0, v1 = BRepTools.UVBounds_s(face)
            r = c.Radius()
            hollow = (face.Orientation() == TopAbs_REVERSED) == c.Direct()
            inner, outer = (0.0 if in_hole else max(r - proud, 0.0), r) if hollow else (r, r + proud)
            if outer - inner > 1e-6:
                adds.append(_tube(c.Axis(), v0, v1 - v0, inner, outer))
        elif in_hole or not machined(face):
            continue
        elif kind == GeomAbs_Plane:
            if proud > 1e-6:
                n = plane_normal(face)
                adds.append(BRepPrimAPI_MakePrism(face, gp_Vec(*(proud * v for v in n))).Shape())
        else:
            unread.append(face)
    for add in adds:
        shape = nd_fuse(shape, add).Shape()
    return shape, unread


def blank_of(shape, blank, machined, holes: set) -> tuple:
    """`(blank shape, unread faces, allowance)` of a route's `blank` round the finished `shape`: a casting at its
    thickest."""
    if isinstance(blank, AsCast):
        got, unread = cast_blank(shape, machined, holes, blank.allowance + blank.varies)
        return got, unread
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    (a, b), (c, d), (e, f) = blank.extra
    return BRepPrimAPI_MakeBox(gp_Pnt(x0 - a, y0 - c, z0 - e), gp_Pnt(x1 + b, y1 + d, z1 + f)).Shape(), []
