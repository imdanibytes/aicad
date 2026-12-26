"""A matrix factored whole, and a body meshed on a regular grid: against dense algebra and the body's own volume."""
import math

import numpy as np
import pytest
import scipy.sparse as sp
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.analysis import elements as el
from aicad.analysis.kernel.gridded import gridded
from aicad.analysis.kernel.mesher import MeshRefused, _uncovered, mesh_body, wall
from aicad.analysis.elements import Sizing
from aicad.kernel.faces import volume
from aicad.kits.solid.factored import Factored, NotStiff, CutOrder
from tests.solid.shapes import box, model, on, pulled, solid


def cylinder(r, long, at=(0, 0, 0)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, at)), gp_Dir(0, 0, 1)), r, long).Shape()


def cut(a, b):
    return solid(BRepAlgoAPI_Cut(a, b).Shape())


PLATE = box((0, 0, 0), (100, 60, 3))
TUBE = cut(cylinder(50, 200), cylinder(48, 200))
RIBBED = solid(BRepAlgoAPI_Fuse(PLATE, box((0, 20, 2), (100, 22, 15))).Shape())


def as_mesh(got):
    return el.TetMesh(got["points"], got["tets"], got["tris"], got["tri_face"], np.zeros(len(got["tets"]), int),
                      np.zeros(len(got["tris"]), int))


@pytest.mark.parametrize("body", [PLATE, RIBBED, TUBE, cut(TUBE, box((-60, -60, -1), (60, 0, 201)))],
                         ids=["plate", "ribbed", "tube", "half tube"])
def test_a_body_that_follows_its_axes_is_meshed_whole_on_a_grid(body):
    got = gridded(body, 5, wall(body))
    points, normals, areas = el.surface(as_mesh(got), got["tris"])
    assert as_mesh(got).volume() == pytest.approx(volume(body), rel=1e-3)
    assert ((points * normals).sum(axis=-1) * areas).sum() / 3 == pytest.approx(volume(body), rel=1e-3)  # closed, and looks out
    assert _uncovered(body, got["points"], got["tris"], got["tri_face"]) == []


@pytest.mark.parametrize("body", [cylinder(10, 50), cut(PLATE, cylinder(5, 10, (30, 30, -1))),
                                  cut(TUBE, box((40, -10, 50), (60, 10, 80)))], ids=["rod", "holed plate", "slotted tube"])
def test_a_body_that_does_not_is_left_to_the_free_mesher(body):
    body = solid(body)
    assert gridded(body, 5, wall(body)) is None


def test_a_free_mesh_too_large_to_make_is_refused_with_its_size():
    foil = cut(box((0, 0, 0), (3000, 3000, 1)), cylinder(100, 10, (500, 500, -1)))
    with pytest.raises(MeshRefused, match="million"):
        mesh_body(foil, Sizing(walls=1.0))


@pytest.fixture(scope="module")
def ribbed():
    mesh = as_mesh(gridded(RIBBED, 10, wall(RIBBED)))
    held = np.zeros((len(mesh.points), 3), bool)
    held[mesh.points[:, 0] < 1e-6] = True
    return model(mesh, held)


def test_a_factored_solve_is_the_dense_one(ribbed):
    k = ribbed.alone.k
    f = np.random.default_rng(1).standard_normal((k.shape[0], 2))
    got = Factored(CutOrder(ribbed.mesh.points, k), k) @ f
    assert np.abs(k @ got - f).max() < 1e-8


def test_a_matrix_that_gives_way_is_not_factored(ribbed):
    k = ribbed.alone.k
    least = float(np.linalg.eigvalsh(k.toarray())[0])
    plan = CutOrder(ribbed.mesh.points, k)
    for off, stands in ((0.999, True), (1.001, False)):
        shifted = (k - off * least * sp.eye_array(k.shape[0])).tobsr((3, 3)).sorted_indices()
        if stands:
            Factored(plan, shifted)
        else:
            with pytest.raises(NotStiff):
                Factored(plan, shifted)


def test_the_lowest_of_two_ways_a_strut_may_buckle_is_found_whichever_is_tried_first():
    """Half a strut, its middle on a side support: alike across the middle it is clamped there, opposite it is hinged."""
    bar = box((0, 0, 0), (200, 12, 8))
    mesh = as_mesh(mesh_body(bar, Sizing(walls=1.0)))
    root, tip = (mesh.points[:, 0] < 1e-6), (mesh.points[:, 0] > 200 - 1e-6)
    alike, opposite = np.zeros((len(root), 3), bool), np.zeros((len(root), 3), bool)
    alike[root], opposite[root] = True, (False, True, True)
    alike[tip] = opposite[tip] = (False, True, True)
    m = model(mesh, alike)
    m.direct = True
    state = m.settle(pulled(mesh, on(mesh, lambda p: p[:, 0] > 200 - 1e-6), (-1.0, 0, 0)))
    hinged = math.pi ** 2 * 210000 * 12 * 8 ** 3 / 12 / 200 ** 2 / 96  # Euler's, for 1MPa: held sideways at both ends
    for ways, number in (([alike, opposite], 1), ([opposite, alike], 0)):
        factor, _, which = m.first_to_buckle(state, None, ways)
        assert which == number and factor == pytest.approx(hinged, rel=0.02)
