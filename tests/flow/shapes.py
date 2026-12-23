"""Plain meshes for the flow kit's tests: a block of boxes, and the same cut into tets."""
import numpy as np

from aicad.analysis.field_mesh import FieldMesh


def slab(xs, ys, thickness: float) -> FieldMesh:
    """A sheet one cell thick over the grid `xs` by `ys`: patches left, right, bottom, top and flat (front and back)."""
    nx, ny = len(xs) - 1, len(ys) - 1
    points = np.array([(x, y, z) for z in (0.0, thickness) for y in ys for x in xs])
    n = (nx + 1) * (ny + 1)
    at = np.array([j * (nx + 1) + i for j in range(ny) for i in range(nx)])
    a = np.stack([at, at + 1, at + nx + 2, at + nx + 1], 1)
    b, side, t = np.arange(nx), np.arange(ny) * (nx + 1), ny * (nx + 1)

    def quads(*corners):
        return np.stack(corners, 1)
    return FieldMesh(points, {"hex8": np.hstack([a, a + n])}, {
        "bottom": quads(b, b + 1, b + 1 + n, b + n), "top": quads(b + 1 + t, b + t, b + t + n, b + 1 + t + n),
        "left": quads(side + nx + 1, side, side + n, side + nx + 1 + n),
        "right": quads(side + nx, side + 2 * nx + 1, side + 2 * nx + 1 + n, side + nx + n),
        "flat": np.concatenate([a[:, ::-1], a + n])})


SIX = [(0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)]  # a box as six tets
FACES = {"left": (0, 0), "right": (0, 1), "front": (1, 0), "back": (1, 1), "floor": (2, 0), "lid": (2, 1)}


def block(n: tuple, size: tuple) -> FieldMesh:
    """A box from the origin of `size` mm in `n` steps each way, as tets: a patch for each side (`FACES`)."""
    grids = [np.linspace(0, s, k + 1) for s, k in zip(size, n)]
    points = np.array([(x, y, z) for z in grids[2] for y in grids[1] for x in grids[0]])

    def at(i, j, k):
        return i + (n[0] + 1) * (j + (n[1] + 1) * k)
    boxes = np.array([[at(i, j, k), at(i + 1, j, k), at(i + 1, j + 1, k), at(i, j + 1, k), at(i, j, k + 1),
                       at(i + 1, j, k + 1), at(i + 1, j + 1, k + 1), at(i, j + 1, k + 1)]
                      for k in range(n[2]) for j in range(n[1]) for i in range(n[0])])
    tets = np.concatenate([boxes[:, t] for t in SIX])
    faces = np.concatenate([tets[:, f] for f in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2))])
    _, first, count = np.unique(np.sort(faces, axis=1), axis=0, return_index=True, return_counts=True)
    outer = faces[first[count == 1]]
    p = points[outer]
    return FieldMesh(points, {"tet4": tets}, {
        name: outer[np.abs(p[:, :, axis] - end * size[axis]).max(axis=1) < 1e-9] for name, (axis, end) in FACES.items()})
