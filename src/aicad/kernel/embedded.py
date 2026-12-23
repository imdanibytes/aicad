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


def _meshed(shape, error: float):
    tris = face_triangles(faces_of(shape), MOST, error)
    return None if tris is None else np.concatenate(tris)


def _error(shape) -> float:
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    return FINE * max(x1 - x0, y1 - y0, z1 - z0)


def _beneath(tris, depth: float):
    """`POINTS` places spread over the area of `tris`, the same ones every time, each `depth` under them."""
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(normals, axis=1)
    held = np.flatnonzero(size > 1e-12)
    along = np.cumsum(size[held])
    places = held[np.searchsorted(along, (np.arange(POINTS) + 0.5) / POINTS * along[-1])]
    return tris[places].mean(axis=1) - normals[places] / size[places, None] * depth


def _times(point, tris) -> float:
    """How many times `tris` close round `point`."""
    a, b, c = (tris[:, i] - point for i in range(3))
    la, lb, lc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
    turns = 2 * np.arctan2(np.einsum("ij,ij->i", a, np.cross(b, c)),
                           la * lb * lc + np.einsum("ij,ij->i", a, b) * lc + np.einsum("ij,ij->i", b, c) * la
                           + np.einsum("ij,ij->i", c, a) * lb)
    return turns.sum() / (4 * np.pi)


def _enclosed(points, tris, times: float) -> tuple[float, float, float] | None:
    """The first of `points` that `tris` close round more than `times` times."""
    return next((tuple(map(float, p)) for p in points if _times(p, tris) > times), None)


def twice(shape) -> tuple[float, float, float] | None:
    """A point `shape` encloses more than once; None when there is none (or it does not mesh)."""
    error = _error(shape)
    tris = _meshed(shape, error)
    return None if tris is None else _enclosed(_beneath(tris, 4 * error), tris, 1.5)


def clear_of(solid, body) -> bool:
    """Whether `solid` holds none of `body`'s material, though they may touch; False where they do not mesh."""
    error = _error(body)
    tris, own = _meshed(body, error), _meshed(solid, min(error, _error(solid)))
    if tris is None or own is None:
        return False
    return _enclosed(_beneath(own, 4 * error), tris, 0.5) is None and _enclosed(_beneath(tris, 4 * error), own, 0.5) is None


def held(piece, body) -> set:
    """Whether points of the solids `piece` lie in `body`: `{True}`, `{False}`, or both; empty where none can be told,
    `piece` being too thin or not meshing."""
    error = _error(body)
    tris, own = _meshed(body, error), _meshed(piece, min(error, _error(piece)))
    if tris is None or own is None:
        return set()
    return {_times(p, tris) > 0.5 for p in _beneath(own, 4 * error) if _times(p, own) > 0.5}


def require_apart(shape, feature: Hashable, head: str) -> None:
    """`feature-failed` where `shape` runs through itself."""
    at = twice(shape)
    if at is not None:
        near = ", ".join(f"{x:.3g}" for x in at)
        raise KernelOpError(feature, f"{head}: it runs through itself near ({near})mm, which is no solid: make it of two "
                                     "features that overlap, one up to there and one from there")
