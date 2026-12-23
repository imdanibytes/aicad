"""`kernel.triangulate`: a face's triangles are its own, wherever its part stands (#163, OCCT-080)."""
import numpy as np
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.faces import faces_of, plane_normal
from aicad.kernel.triangulate import body_mesh, face_triangles


def _placement(angle: float) -> gp_Trsf:
    turn, shift = gp_Trsf(), gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 2, 3)), angle)
    shift.SetTranslation(gp_Vec(900.0, 400.0, -300.0))
    return shift.Multiplied(turn)


def _placed(triangles, trsf: gp_Trsf):
    m = np.array([[trsf.Value(r, c) for c in (1, 2, 3, 4)] for r in (1, 2, 3)])
    return triangles @ m[:, :3].T + m[:, 3]


@pytest.mark.parametrize("angle", [0.0, 0.7])
def test_a_placed_part_s_triangles_are_its_own_placed(angle):
    cylinder = BRepPrimAPI_MakeCylinder(10.0, 25.0).Shape()
    trsf = _placement(angle)
    moved = cylinder.Moved(TopLoc_Location(trsf))
    here, there = face_triangles(faces_of(cylinder)), face_triangles(faces_of(moved))
    for a, b in zip(here, there, strict=True):
        np.testing.assert_allclose(b, _placed(a, trsf), rtol=0, atol=1e-9)


def test_a_whole_body_s_mesh_moves_with_it():
    cylinder = BRepPrimAPI_MakeCylinder(10.0, 25.0).Shape()
    trsf = _placement(0.7)
    here, there = (body_mesh(shape, 0.1, 0.5) for shape in (cylinder, cylinder.Moved(TopLoc_Location(trsf))))
    assert here[2] and there[2] and len(here[1]) > 12
    np.testing.assert_array_equal(here[1], there[1])
    np.testing.assert_allclose(there[0], _placed(here[0], trsf), rtol=0, atol=1e-9)


def test_two_copies_of_one_part_are_each_read_where_they_stand():
    cylinder = BRepPrimAPI_MakeCylinder(10.0, 25.0).Shape()
    trsf = _placement(0.0)
    faces = faces_of(cylinder) + faces_of(cylinder.Moved(TopLoc_Location(trsf)))
    read = face_triangles(faces)
    n = len(read) // 2
    for a, b in zip(read[:n], read[n:], strict=True):
        np.testing.assert_allclose(b, _placed(a, trsf), rtol=0, atol=1e-9)
    for face, triangles in zip(faces, read, strict=True):  # each wound outward
        if triangles[..., 2].max() - triangles[..., 2].min() < 1e-9:
            normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            assert (normals @ np.array(plane_normal(face)) > 0).all()
