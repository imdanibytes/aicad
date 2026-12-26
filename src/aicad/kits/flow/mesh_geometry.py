"""What a solver and a check read of a mesh's shape: its faces' areas and centres, its cells' volumes and centres, a
field's total, mean and largest value (`aicad.analysis.field_mesh` has the mesh and the field themselves).

A patch's faces are its rows: three corners a triangle, four a quad (a triangle among quads names its last corner
twice), six a second-order triangle (its corners first). They go round anticlockwise seen from outside, so
`face_vectors` point out of the body the cells fill.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import Field, FieldMesh, Reading

# cell type -> its faces' corners, each anticlockwise seen from outside the cell
SIDES = {
    "tet4": ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)),
    "tet10": ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)),
    "pyramid5": ((0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)),
    "wedge6": ((0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)),
    "hex8": ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)),
}


def corners(faces: np.ndarray) -> np.ndarray:
    """A patch's faces by their corners alone (a second-order triangle's middles left out)."""
    return faces[:, :3] if faces.shape[1] in (3, 6) else faces


def _patch(mesh: FieldMesh, name: str) -> np.ndarray:
    mesh.size(name)  # refuses a name it does not have
    return corners(mesh.patches[name])


def face_vectors(mesh: FieldMesh, name: str) -> np.ndarray:
    """Each face of patch `name`: its area times its outward normal (n, 3), mm² (a warped quad's: its two triangles')."""
    p = mesh.points[_patch(mesh, name)]
    out = np.zeros((len(p), 3))
    for i in range(1, p.shape[1] - 1):
        out += np.cross(p[:, i] - p[:, 0], p[:, i + 1] - p[:, 0]) / 2
    return out


def face_centres(mesh: FieldMesh, name: str) -> np.ndarray:
    """Each face's centre of area, mm."""
    p = mesh.points[_patch(mesh, name)]
    centre, area = np.zeros((len(p), 3)), np.zeros(len(p))
    for i in range(1, p.shape[1] - 1):
        a = np.linalg.norm(np.cross(p[:, i] - p[:, 0], p[:, i + 1] - p[:, 0]), axis=1) / 2
        centre += a[:, None] * (p[:, 0] + p[:, i] + p[:, i + 1]) / 3
        area += a
    return centre / area[:, None]


def cell_shapes(mesh: FieldMesh) -> tuple:
    """`(volumes, centres)` of its cells, mm³ and mm: each cut into tets from its middle to its faces' triangles."""
    volumes, centres = [np.zeros(0)], [np.zeros((0, 3))]
    for kind, nodes in mesh.cells.items():
        if kind not in SIDES:
            raise AnalysisError(f"a {kind} cell's volume is not known here ({', '.join(SIDES)})")
        ends = nodes[:, :max(max(s) for s in SIDES[kind]) + 1]
        middle = mesh.points[ends].mean(axis=1)
        volume, moment = np.zeros(len(nodes)), np.zeros((len(nodes), 3))
        for side in SIDES[kind]:
            p = mesh.points[ends[:, side]] - middle[:, None]
            c = p.mean(axis=1)
            for i in range(len(side)):
                q, r = p[:, i], p[:, (i + 1) % len(side)]
                v = np.einsum("ij,ij->i", c, np.cross(q, r)) / 6
                volume += v
                moment += v[:, None] * (c + q + r) / 4
        volumes.append(volume)
        centres.append(middle + moment / volume[:, None])
    return np.concatenate(volumes), np.concatenate(centres)


def places(field: Field) -> np.ndarray:
    """Where each of its values is, mm."""
    mesh = field.mesh
    return (mesh.points if field.on == "points" else cell_shapes(mesh)[1] if field.on == "cells"
            else face_centres(mesh, field.on))


def total(field: Field) -> np.ndarray:
    """Its integral over the cells (value · mm³) or its patch's faces (value · mm²)."""
    if field.on == "points":
        raise AnalysisError("a field on points has no sizes to weigh by: total one on cells or on a patch's faces")
    size = (cell_shapes(field.mesh)[0] if field.on == "cells"
            else np.linalg.norm(face_vectors(field.mesh, field.on), axis=1))
    return np.tensordot(size, field.values, axes=1)


def sharp_edges(points: np.ndarray, triangles: np.ndarray, face: np.ndarray, turns: float) -> np.ndarray:
    """The edges (n, 2) of a closed skin (`triangles`, wound outward) where two of its faces (`face`, a number a triangle)
    meet at an outside corner that turns by over `turns` degrees."""
    p = points[triangles]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    ends = np.concatenate([triangles[:, [i, (i + 1) % 3]] for i in range(3)])
    order = np.lexsort(np.sort(ends, axis=1).T)  # an edge's two triangles come one after the other
    one, two = (order[i::2] % len(triangles) for i in (0, 1))
    turned = np.einsum("ij,ij->i", normal[one], normal[two]) < np.cos(np.radians(turns))
    outside = np.einsum("ij,ij->i", p[two].mean(axis=1) - p[one].mean(axis=1), normal[one]) < 0
    return ends[order[::2]][(face[one] != face[two]) & turned & outside]


def rubbed(mesh: FieldMesh, name: str, flow) -> np.ndarray:
    """What of `flow`'s traction on the wall `name` lies along it (N/mm²): the fluid's rub. The rest is its pressure."""
    normal = face_vectors(mesh, name)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    push = flow.traction[name].values
    return push - np.einsum("ij,ij->i", push, normal)[:, None] * normal


def pushes(mesh: FieldMesh, name: str, flow) -> tuple:
    """`(all of it, the rub's part)`: the force of `flow` on the wall `name`, N."""
    area = np.linalg.norm(face_vectors(mesh, name), axis=1)
    return area @ flow.traction[name].values, area @ rubbed(mesh, name, flow)


def most(field: Field) -> Reading:
    """Its largest value (a vector's by its length) and where it is."""
    size = field.values if field.values.ndim == 1 else np.linalg.norm(field.values, axis=1)
    i = int(np.argmax(size))
    return Reading(float(size[i]), field.unit, tuple(float(x) for x in places(field)[i]))


def moved(mesh: FieldMesh, displacement: np.ndarray) -> FieldMesh:
    """`mesh` with each point moved by its row of `displacement`, mm."""
    return FieldMesh(mesh.points + displacement, mesh.cells, mesh.patches)
