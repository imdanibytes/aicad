import pytest

from aicad.kernel.faces import area, centroid, is_planar, is_valid, plane_normal
from aicad.kernel.ops import cylinder
from aicad.kernel.op_guards import box

BOX_ROLES = {
    "top": (0, 0, 1), "bottom": (0, 0, -1),
    "front": (0, -1, 0), "back": (0, 1, 0),
    "left": (-1, 0, 0), "right": (1, 0, 0),
}


@pytest.mark.parametrize("role,normal", BOX_ROLES.items())
def test_box_roles_follow_outward_normals(role, normal):
    b = box("base", 10, 20, 30, at=(1, 2, 3))
    face = b.ref("base", role).one().face
    assert plane_normal(face) == pytest.approx(normal)


def test_box_is_valid_with_six_tagged_faces():
    b = box("base", 10, 20, 30)
    assert is_valid(b.shape)
    assert len(b.table.all_tags()) == 6


def test_cylinder_roles():
    c = cylinder("hole", r=2, h=10, at=(5, 5, 0))
    side = c.ref("hole", "side").one().face
    top = c.ref("hole", "top").one().face
    bottom = c.ref("hole", "bottom").one().face
    assert not is_planar(side)
    assert centroid(top)[2] == pytest.approx(10)
    assert centroid(bottom)[2] == pytest.approx(0)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert area(side) == pytest.approx(2 * 3.141592653589793 * 2 * 10, rel=1e-6)
