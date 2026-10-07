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
