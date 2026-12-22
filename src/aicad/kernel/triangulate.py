"""Faces triangulated for numpy (the mesh tier of a pair's distance, `kernel.measure.triangles`, and the casts of
`kernel.rests`): `face_triangles(faces)`, each face's triangles as a `(m, 3, 3)` array of world points, wound so its
normal is the face's outward one (a reversed face's triangles turned over). The faces are meshed on a copy (new faces
on the same surfaces), so the model's own shapes carry no triangulation of ours, at `DEFLECTION` of chord and
`ANGLE` of turn: each where its shape was made, then its triangles placed, as OCCT triangulates a placed face otherwise
than an unplaced one (OCCT-080), so a part's triangles are the same wherever it stands. Each reader refines the triangles its own way."""
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.kernel.common import compound
from aicad.kernel.faces import FaceKey

DEFLECTION = 0.02  # mm: a triangle's chord error asked of OCCT
ANGLE = 0.35  # rad: the most a curve turns between two of its mesh points


def face_triangles(faces: list, most: int | None = None, deflection: float = DEFLECTION) -> list | None:
    """Each of `faces`' triangles (a list of `(m, 3, 3)` arrays, in `faces`' order); None where OCCT cannot mesh
    them, a face has no triangle, or (with `most`) they come to more than `most` triangles. `deflection`: the chord
    error asked."""
    if not faces:
        return None
    try:
        bare = [FaceKey(TopoDS.Face(face.Located(TopLoc_Location()))) for face in faces]
        copier = BRepBuilderAPI_Copy(compound([key.face for key in dict.fromkeys(bare)]), False, False)
        BRepMesh_IncrementalMesh(copier.Shape(), deflection, False, ANGLE, False)
        meshes = {key: BRep_Tool.Triangulation_s(TopoDS.Face(copier.ModifiedShape(key.face)), TopLoc_Location())
                  for key in dict.fromkeys(bare)}
    except Exception:  # builtin-ok: OCCT could not mesh them; the reader goes on without a mesh
        return None
    out, total = [], 0
    for face, key in zip(faces, bare):
        poly = meshes[key]
        if poly is None or poly.NbTriangles() < 1:
            return None
        trsf = face.Location().Transformation()
        nodes = np.array([(p.X(), p.Y(), p.Z()) for p in (poly.Node(k).Transformed(trsf)
                                                           for k in range(1, poly.NbNodes() + 1))])
        corners = np.array([poly.Triangle(k).Get() for k in range(1, poly.NbTriangles() + 1)], dtype=np.int64) - 1
        total += len(corners)
        if most is not None and total > most:
            return None
        out.append(nodes[corners[:, ::-1] if face.Orientation() == TopAbs_REVERSED else corners])
    return out


__all__ = ["ANGLE", "DEFLECTION", "face_triangles"]
