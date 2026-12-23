"""Whether a swept body runs through itself: a volute's end through its start, a coil tighter than its wire.

OCCT makes such a solid and calls it valid, since each face is sound alone. A boolean then takes it for what it is not
and may return anything: a union that lost the other body (OCCT-1030). It is read here from the body's own mesh, by
winding numbers: just inside its skin a point is enclosed once; where the body runs through itself, twice."""
from collections.abc import Hashable

import numpy as np

from aicad.kernel.faces import bounds, faces_of
from aicad.kernel.tagged import KernelOpError
from aicad.kernel.triangulate import face_triangles

MOST = 60_000  # triangles read
POINTS = 200  # places just inside the skin
FINE = 1 / 1000  # the mesh's chord error, of the body's extent: enough to tell inside from out


def twice(shape) -> tuple[float, float, float] | None:
    """A point `shape` encloses more than once; None when there is none (or it does not mesh)."""
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    error = FINE * max(x1 - x0, y1 - y0, z1 - z0)
    tris = face_triangles(faces_of(shape), MOST, error)
    if tris is None:
        return None
    tris = np.concatenate(tris)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(normals, axis=1)
    held = np.flatnonzero(size > 1e-12)
    # places spread over the area, the same ones every time
    along = np.cumsum(size[held])
    places = held[np.searchsorted(along, (np.arange(POINTS) + 0.5) / POINTS * along[-1])]
    points = tris[places].mean(axis=1) - normals[places] / size[places, None] * 4 * error
    for point in points:
        a, b, c = (tris[:, i] - point for i in range(3))
        la, lb, lc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
        turns = 2 * np.arctan2(np.einsum("ij,ij->i", a, np.cross(b, c)),
                               la * lb * lc + np.einsum("ij,ij->i", a, b) * lc + np.einsum("ij,ij->i", b, c) * la
                               + np.einsum("ij,ij->i", c, a) * lb)
        if turns.sum() / (4 * np.pi) > 1.5:
            return tuple(float(x) for x in point)
    return None


def require_apart(shape, feature: Hashable, head: str) -> None:
    """`feature-failed` where `shape` runs through itself."""
    at = twice(shape)
    if at is not None:
        near = ", ".join(f"{x:.3g}" for x in at)
        raise KernelOpError(feature, f"{head}: it runs through itself near ({near})mm, which is no solid: make it of two "
                                     "features that overlap, one up to there and one from there")
