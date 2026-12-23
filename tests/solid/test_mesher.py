"""The mesher's word on a skin that cannot be filled: where it cuts through itself, and which faces do."""
import math

import numpy as np
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel.faces import faces_of, is_planar, plane_normal
from aicad.kits.solid.elements import NotSolved
from aicad.kits.solid.kernel.mesher import Sizing, _crossed, _straightened, mesh_bodies
from tests.solid.shapes import box, meshed, solid


def test_a_sound_skin_does_not_cross_itself():
    mesh = meshed(box((0, 0, 0), (20, 20, 20)), size=6)
    assert _crossed(mesh.points, mesh.tris[:, :3], mesh.tri_face) == []


def test_two_faces_that_cut_through_each_other_are_named_where_they_do():
    flat = [(0, 0, 0), (10, 0, 0), (0, 10, 0)]
    upright = [(2, 2, -1), (4, 2, -1), (3, 2, 5)]
    points = np.array(flat + upright, float)
    crossed = _crossed(points, np.array([[0, 1, 2], [3, 4, 5]]), np.array([7, 3]))
    assert {tuple(sorted(c[1:])) for c in crossed} == {(3, 7)}
    assert all(abs(c[0][2]) < 1e-12 and c[0][1] == 2 for c in crossed)


def test_a_tet_bent_inside_out_is_straightened_and_its_neighbours_keep_their_curve():
    mesh = meshed(box((0, 0, 0), (20, 20, 20)), size=9)
    bent = mesh.points.copy()
    a, b, middle = mesh.tets[0, [0, 1, 4]]
    bent[middle] += 0.9 * (bent[b] - bent[a])
    assert _straightened(bent, mesh.tets) == pytest.approx(mesh.points)
    slight = mesh.points.copy()
    slight[middle] += 0.02 * (slight[b] - slight[a])
    assert (_straightened(slight, mesh.tets) == slight).all()


def test_a_drawn_skin_meshes_to_the_same_body_and_its_triangles_find_their_faces():
    drum = solid(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 15.0, 10.0).Shape())
    mesh = mesh_bodies([drum], [Sizing(5.0, drawn=True)])
    assert mesh.volume() == pytest.approx(math.pi * 15**2 * 10, rel=0.02)
    for face, name in enumerate(faces_of(drum)):
        on = mesh.points[mesh.tris[mesh.on(0, (face,)), :3]].mean(axis=1)
        flat = plane_normal(name)[2] if is_planar(name) else None
        if flat is None:
            assert np.hypot(on[:, 0], on[:, 1]).min() > 14
        else:
            assert np.abs(on[:, 2] - (10 if flat > 0 else 0)).max() < 1e-3


def test_a_face_with_no_triangle_of_its_own_carries_no_load():
    mesh = meshed(box((0, 0, 0), (20, 20, 20)), size=9)
    with pytest.raises(NotSolved, match="smaller than the elements"):
        mesh.on(0, (99,))
