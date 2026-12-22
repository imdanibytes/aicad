"""Shapes triangulated for numpy, the one place a check gets its triangles: `face_triangles(faces)`, each face's as a
`(m, 3, 3)` array of world points (the mesh tier of a pair's distance, `kernel.measure.triangles`, and the casts of
`kernel.rests`); `body_mesh(shape)`, a whole body's nodes and triangles (its spin envelope, a plate's section); both
on `face_meshes`. A triangle is wound so its normal is the face's outward one (a reversed face's turned over). The
faces are meshed on a copy (new faces on the same surfaces), so the model's own shapes carry no triangulation of ours,
to the chord error and turn asked (`DEFLECTION`, `ANGLE`): each where its shape was made, then its triangles placed, as
OCCT triangulates a placed face otherwise than an unplaced one (OCCT-080), so a part's triangles are the same wherever
it stands. Each reader refines the triangles its own way."""
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.kernel.common import compound
from aicad.kernel.faces import FaceKey, faces_of

DEFLECTION = 0.02  # mm: a triangle's chord error asked of OCCT
ANGLE = 0.35  # rad: the most a curve turns between two of its mesh points


def face_meshes(faces: list, deflection: float = DEFLECTION, angle: float = ANGLE):
    """Each of `faces`' mesh in turn, `(nodes (n, 3), corners (m, 3))`: its nodes where the face is placed and its
    triangles as indices into them; None for a face OCCT gives no triangle. `deflection`: the chord error asked;
    `angle`: the most a curve turns between two mesh points."""
    if not faces:
        return
    bare = [FaceKey(TopoDS.Face(face.Located(TopLoc_Location()))) for face in faces]
    copier = BRepBuilderAPI_Copy(compound([key.face for key in dict.fromkeys(bare)]), False, False)
    BRepMesh_IncrementalMesh(copier.Shape(), deflection, False, angle, False)
    for face, key in zip(faces, bare):
        poly = BRep_Tool.Triangulation_s(TopoDS.Face(copier.ModifiedShape(key.face)), TopLoc_Location())
        if poly is None or poly.NbTriangles() < 1:
            yield None
            continue
        trsf = face.Location().Transformation()
        nodes = np.array([(p.X(), p.Y(), p.Z()) for p in (poly.Node(k).Transformed(trsf)
                                                           for k in range(1, poly.NbNodes() + 1))])
        corners = np.array([poly.Triangle(k).Get() for k in range(1, poly.NbTriangles() + 1)], dtype=np.int64) - 1
        yield nodes, corners[:, ::-1] if face.Orientation() == TopAbs_REVERSED else corners


def face_triangles(faces: list, most: int | None = None, deflection: float = DEFLECTION) -> list | None:
    """Each of `faces`' triangles (a list of `(m, 3, 3)` arrays, in `faces`' order); None where OCCT cannot mesh
    them, a face has no triangle, or (with `most`) they come to more than `most` triangles."""
    out, total = [], 0
    try:
        for mesh in face_meshes(faces, deflection):
            total += 0 if mesh is None else len(mesh[1])
            if mesh is None or most is not None and total > most:
                return None
            out.append(mesh[0][mesh[1]])
    except Exception:  # builtin-ok: OCCT could not mesh them; the reader goes on without a mesh
        return None
    return out or None


def body_mesh(shape, deflection: float, angle: float) -> tuple[np.ndarray, np.ndarray, bool]:
    """`shape`'s whole boundary as one mesh, `(nodes (n, 3), corners (m, 3), whole)`: every face's nodes one after
    another. `whole` is False when OCCT left a face without triangles, which is then missing from it."""
    nodes, corners, n, whole = [np.zeros((0, 3))], [np.zeros((0, 3), dtype=np.int64)], 0, True
    for mesh in face_meshes(faces_of(shape), deflection, angle):
        if mesh is None:
            whole = False
            continue
        nodes.append(mesh[0])
        corners.append(mesh[1] + n)
        n += len(mesh[0])
    return np.concatenate(nodes), np.concatenate(corners), whole and n > 0


__all__ = ["ANGLE", "DEFLECTION", "body_mesh", "face_meshes", "face_triangles"]
