"""The mesher's word on a skin that cannot be filled: where it cuts through itself, and which faces do."""
import numpy as np

from aicad.kits.solid.kernel.mesher import _crossed
from tests.solid.shapes import box, meshed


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
