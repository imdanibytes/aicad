"""`Part.at(pose)` (G1 Task 4): one Pose places a child as .at(u, v, n, turn=) does."""
import pytest

from aicad import Assembly, Box, Part, Pose, build, deg, mm
from aicad.core.graph import ModelError


class Peg(Part):
    def build(self):
        self.body = Box(10 * mm, 4 * mm, 2 * mm)


class ByPose(Assembly):
    def build(self):
        self.peg = Peg().at(Pose(20 * mm, 5 * mm, 3 * mm, 90 * deg))


class ByNumbers(Assembly):
    def build(self):
        self.peg = Peg().at(20 * mm, 5 * mm, 3 * mm, turn=90 * deg)


def test_at_takes_one_pose():
    a, b = build(ByPose()), build(ByNumbers())
    assert a.ok and b.ok
    pa, pb = a.tree["children"][0]["placement"], b.tree["children"][0]["placement"]
    assert pa["at"] == pb["at"] and pa["turn"] == pb["turn"]


@pytest.mark.parametrize("call, words", [
    (lambda: Peg().at(Pose(1 * mm, 2 * mm), 3 * mm), "one Pose"),
    (lambda: Peg().at(20 * mm), "x and y"),
])
def test_a_pose_with_more_or_x_alone_is_bad_feature_args(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert exc.value.code == "bad-feature-args" and words in exc.value.message


# --- G1 final fix M1: .at(pose) for sketches and features too (main spec §3.3) ------------------------------------

from aicad import Extrude, Sketch  # noqa: E402


def test_a_sketch_and_a_feature_take_one_pose_as_their_numbers():
    pose = Pose(20 * mm, 5 * mm, 3 * mm, 90 * deg)

    def where(placed):
        p = placed.placement
        return p.ref, p.offset, p.lift, p.turn

    numbers = where(Sketch.circle(1 * mm).at(20 * mm, 5 * mm, 3 * mm, turn=90 * deg))
    assert where(Sketch.circle(1 * mm).at(pose)) == numbers == (None, (20.0, 5.0), 3.0, 90.0)
    assert where(Box(2 * mm, 2 * mm, 2 * mm).at(pose)) == numbers

    class Both(Part):
        def build(self):
            self.a = Extrude(Sketch.rect(4 * mm, 2 * mm).at(pose), 2 * mm)
            self.b = Box(4 * mm, 2 * mm, 2 * mm).at(Pose(20 * mm, 6 * mm, 3 * mm))

    result = build(Both())
    assert result.ok, str(result)


@pytest.mark.parametrize("call, words", [
    (lambda: Sketch.circle(1 * mm).at(Pose(1 * mm, 2 * mm), 3 * mm), "one Pose"),
    (lambda: Sketch.circle(1 * mm).at(20 * mm), "x and y"),
    (lambda: Box(1 * mm, 1 * mm, 1 * mm).at(20 * mm), "x and y"),
])
def test_a_sketch_pose_with_more_or_x_alone_is_bad_feature_args(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert exc.value.code == "bad-feature-args" and words in exc.value.message
    assert exc.value.source.startswith(__file__)
