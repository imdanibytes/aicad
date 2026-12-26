"""What passes between two meshes of one surface keeps its sum, its moment and its work; a fluid's mesh that follows its
parts, and thin cells along its walls, leave no cell inside out."""
import numpy as np
import pytest

from aicad.analysis.facets import AnalysisError
from aicad.kits.flow.mesh_geometry import cell_shapes, face_centres, face_vectors, moved
from aicad.kits.flow.layers import layered
from aicad.kits.flow.transfer import MeshFollower, attach, attach_faces
from tests.flow.shapes import FACES, block

FINE, COARSE = block((7, 5, 3), (10, 10, 4)), block((3, 4, 2), (10, 10, 4))


def _met():
    skin = np.concatenate(list(COARSE.patches.values()))
    nodes = np.unique(FINE.patches["lid"])
    return (nodes, attach(FINE.points[nodes], COARSE.points, skin, within=1e-6),
            attach_faces(FINE, "lid", COARSE.points, skin, within=1e-6))


def test_a_uniform_or_linear_value_arrives_as_it_was():
    nodes, points, faces = _met()
    way = COARSE.points @ [0.3, -0.2, 0.1] + 5
    assert np.allclose(points.out(way), FINE.points[nodes] @ [0.3, -0.2, 0.1] + 5)
    assert np.allclose(faces.out(way), face_centres(FINE, "lid") @ [0.3, -0.2, 0.1] + 5)


def test_a_load_keeps_its_sum_its_moment_and_its_work():
    _, _, faces = _met()
    push = face_vectors(FINE, "lid") * (1 + face_centres(FINE, "lid")[:, :1])
    there = faces.back(push)
    assert np.allclose(there.sum(axis=0), push.sum(axis=0))
    assert np.allclose(np.cross(COARSE.points, there).sum(axis=0), np.cross(face_centres(FINE, "lid"), push).sum(axis=0))
    move = np.random.default_rng(1).normal(size=COARSE.points.shape)
    assert (there * move).sum() == pytest.approx((push * faces.out(move)).sum())
    assert faces.by_face(np.ones(len(push))).sum() == pytest.approx(len(push))


def test_a_face_as_large_as_the_parts_own_is_spread_over_all_it_covers():
    _, _, faces = _met()
    lid = np.unique(COARSE.patches["lid"])
    assert (faces.back(np.linalg.norm(face_vectors(FINE, "lid"), axis=1))[lid] > 0).all()


def test_two_surfaces_that_are_not_one_are_refused():
    with pytest.raises(AnalysisError, match="not of one surface"):
        attach(FINE.points + [0, 0, 1.0], COARSE.points, COARSE.patches["lid"], within=0.05)


def test_the_mesh_follows_its_boundary_and_no_cell_turns_over():
    sides = tuple(n for n in FACES if n not in ("lid", "floor"))
    moves = np.zeros_like(FINE.points)
    lid = np.unique(FINE.patches["lid"])
    moves[lid, 2] = -1.5 * np.sin(np.pi * FINE.points[lid, 0] / 10)
    got = MeshFollower(FINE, flat=sides).follow(moves)
    assert np.allclose(got[lid], moves[lid]) and cell_shapes(moved(FINE, got))[0].min() > 0


def test_layers_fill_a_corner_between_two_walls_and_leave_the_walls_where_they_were():
    walls = ("floor", "front", "back", "lid")
    got = layered(FINE, walls, first=0.05, count=5)
    volumes = cell_shapes(got)[0]
    assert volumes.min() > 0 and volumes.sum() == pytest.approx(400.0)
    for n in FACES:
        assert np.allclose(face_vectors(got, n).sum(axis=0), face_vectors(FINE, n).sum(axis=0))
    assert len(got.cells["wedge6"]) == 5 * sum(len(FINE.patches[n]) for n in walls)


def test_layers_with_no_room_are_thinner_there():
    thick = layered(FINE, ("floor", "lid"), first=0.6, count=4)  # 3.5mm from each side of a gap of 4
    assert cell_shapes(thick)[0].min() > 0


def test_a_place_is_put_on_the_triangle_that_covers_it_however_long_that_is():
    """A long triangle beside many small ones: most places on it are nearer to the small ones' middles."""
    small = np.array([[x, y, 0.0] for x in np.linspace(0, 20, 41) for y in (-0.5, 0.0)])
    strips = [t for i in range(40) for t in ((2 * i, 2 * i + 2, 2 * i + 1), (2 * i + 1, 2 * i + 2, 2 * i + 3))]
    points = np.vstack([small, [[0, 0, 0], [20, 0, 0], [0, 6, 0]]])
    triangles = np.array([*strips, (82, 83, 84)])
    places = np.array([[x, y, 0.0] for x in np.linspace(0.1, 19, 60) for y in (0.05, 0.2) if y < 6 * (1 - x / 20)])
    got = attach(places, points, triangles, within=1e-9)
    assert np.allclose(got.out(points), places)


def test_layers_thin_where_cells_far_wider_than_they_are_high_leave_no_room():
    """The ground under a car: the points to give way are a wide cell's own corners, however far from its middle."""
    low = block((2, 2, 1), (200, 200, 12))
    got = layered(low, ("floor",), first=1.0, count=7)
    assert cell_shapes(got)[0].min() > 0 and cell_shapes(got)[0].sum() == pytest.approx(200 * 200 * 12)
