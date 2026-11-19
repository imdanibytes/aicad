import pytest

from aicad.errors import AicadError
from aicad.kernel.faces import plane_normal
from aicad.kernel.frames import face_frame
from aicad.kernel.ops import cylinder
from aicad.kernel.op_guards import box

EXPECTED = {  # role: (u, v, n)
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "bottom": ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
    "front": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "right": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
}


@pytest.mark.parametrize("role", EXPECTED)
def test_face_frame_axes(role):
    frame = face_frame(box("b", 10, 20, 30).ref("b", role).one().face)
    for got, want in zip((frame.u, frame.v, frame.n), EXPECTED[role]):
        assert got == pytest.approx(want, abs=1e-12)


def test_face_frame_origin_is_face_centre():
    frame = face_frame(box("b", 10, 20, 30).ref("b", "top").one().face)
    assert frame.origin == pytest.approx((5, 10, 30))


@pytest.mark.parametrize("query", [face_frame, plane_normal], ids=["face_frame", "plane_normal"])
def test_curved_face_is_a_not_planar_error(query):
    side = cylinder("c", 5, 10).ref("c", "side").one().face
    with pytest.raises(AicadError) as exc:
        query(side)
    assert exc.value.code == "not-planar"
