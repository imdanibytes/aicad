"""M2d Task 2, recording: `aicad.kits.wood` records each joint as core
nodes only, a `meeting` and its `Cut`s, named after the call's attribute
and the parts' (spec M2d §2). The tree records the call once under
`"kit_calls"`, with its reason. Geometry and refusals are in
tests/test_m2d_wood_kit.py."""
import pytest

from aicad import Assembly, Box, Part, mm
from aicad.core.boolean import Cut, KitCall, Meeting, RegionRef
from aicad.errors import AicadError
from aicad.kits import KitJoint, wood
from aicad.tree import part_tree


class Board(Part):
    def build(self):
        self.base = Box(100 * mm, 9 * mm, 100 * mm)


def _joined(make):
    class Joined(Assembly):
        def build(self):
            self.front, self.left = Board(), Board()
            self.j = make(self.front, self.left)

    asm = Joined()
    asm.record()
    return asm


def _cut_parts(cut: Cut) -> tuple:
    (tool,) = cut.tools
    return cut.target.name, tool


def test_finger_joint_records_a_meeting_and_two_slab_cuts():
    asm = _joined(lambda a, b: wood.finger_joint(a, b, reason="strong corner"))
    assert isinstance(asm.j, KitJoint) and asm.j.call == "wood.finger_joint" and asm.j.reason == "strong corner"
    assert list(asm.j.nodes) == ["meeting", "front", "left"]
    assert isinstance(asm.j_meeting, Meeting) and asm.j_meeting.a is asm.front and asm.j_meeting.b is asm.left
    assert [f.name for f in asm.features] == ["j_meeting", "j_front", "j_left"]
    target, tool = _cut_parts(asm.j_front)
    assert target == "front" and isinstance(tool, RegionRef) and tool.meeting is asm.j_meeting
    assert tool.kind == "slabs" and tool.select == slice(1, None, 2)
    assert tool.pattern.count is None and tool.pattern.odd is True and tool.pattern.along == "edge"
    target, tool = _cut_parts(asm.j_left)
    assert target == "left" and tool.select == slice(0, None, 2)
    assert asm.j_front.clearance == 0 and asm.j_left.clearance == 0
    assert asm.j_front.code() == ("self.j_front = Cut(self.front, by=self.j_meeting.slabs(along=\"edge\", "
                                  "odd=True)[1::2])")


def test_fingers_and_clearance_pass_through():
    asm = _joined(lambda a, b: wood.finger_joint(a, b, fingers=5, clearance=0.1 * mm))
    _, tool = _cut_parts(asm.j_front)
    assert tool.pattern.count == 5 and tool.pattern.odd is False
    # clearance is the gap per flank: each board's cut grows its slabs by half of it
    assert asm.j_front.clearance == pytest.approx(0.05) and asm.j_left.clearance == pytest.approx(0.05)
    assert asm.j_left.code() == ("self.j_left = Cut(self.left, by=self.j_meeting.slabs(5, along=\"edge\")[0::2], "
                                 "clearance=0.05 * mm)")


@pytest.mark.parametrize("kind", ["rebate", "dado"])
def test_rebate_and_dado_cut_a_by_the_whole_meeting(kind):
    asm = _joined(lambda a, b: getattr(wood, kind)(a, b))
    assert list(asm.j.nodes) == ["meeting", "front"]
    target, tool = _cut_parts(asm.j_front)
    assert target == "front" and tool.kind == "whole" and tool.meeting is asm.j_meeting
    assert asm.j_front.clearance == 0


def test_groove_takes_a_clearance():
    asm = _joined(lambda a, b: wood.groove(a, b, clearance=0.15 * mm))
    target, tool = _cut_parts(asm.j_front)
    assert target == "front" and tool.kind == "whole"
    assert asm.j_front.clearance == pytest.approx(0.15)
    assert asm.j_front.code() == "self.j_front = Cut(self.front, by=self.j_meeting, clearance=0.15 * mm)"


def test_mitre_cuts_each_board_by_the_half_toward_the_other():
    asm = _joined(lambda a, b: wood.mitre(a, b))
    _, to_left = _cut_parts(asm.j_front)
    _, to_front = _cut_parts(asm.j_left)
    assert to_left.kind == "half" and to_left.toward is asm.left
    assert to_front.kind == "half" and to_front.toward is asm.front


def test_butt_records_only_the_meeting():
    asm = _joined(lambda a, b: wood.butt(a, b, reason="hidden"))
    assert list(asm.j.nodes) == ["meeting"]
    assert [f.name for f in asm.features] == ["j_meeting"]
    assert asm.cuts == []


def test_every_made_node_carries_the_kit_call():
    asm = _joined(lambda a, b: wood.finger_joint(a, b, reason="strong corner"))
    call = asm.j.kit
    assert isinstance(call, KitCall)
    assert (call.name, call.path, call.call, call.reason) == ("j", "joined.j", "wood.finger_joint", "strong corner")
    assert call.made == ["j_meeting", "j_front", "j_left"]
    assert all(node._kit is call for node in asm.j.nodes.values())


def test_the_tree_records_the_call_once_with_its_reason():
    asm = _joined(lambda a, b: wood.finger_joint(a, b, reason="strong corner"))  # the call
    tree = part_tree(asm)
    (call,) = tree["kit_calls"]
    assert call["name"] == "j" and call["call"] == "wood.finger_joint" and call["reason"] == "strong corner"
    assert call["args"] == {"a": "front", "b": "left", "fingers": None, "clearance": {"value": 0.0, "unit": "mm"}}
    assert call["made"] == ["j_meeting", "j_front", "j_left"]
    assert call["source"].endswith(f"test_m2d_wood_kit.py:{_line('# the call')}")
    assert [c["kit"] for c in tree["cuts"]] == ["j", "j"]
    (m,) = tree["meetings"]
    assert m["name"] == "j_meeting" and m["a"] == "front" and m["b"] == "left" and m["kit"] == "j"
    assert all(f["name"] not in ("j_meeting", "j_front", "j_left") for f in tree["features"])


def _line(marker: str) -> int:
    with open(__file__) as f:
        for number, text in enumerate(f, start=1):
            if marker in text and "_line(" not in text:
                return number
    raise LookupError(marker)


def test_the_helpers_give_the_typical_depths():
    assert wood.rebate_depth(18 * mm) == 9 * mm
    assert wood.dado_depth(18 * mm) == 6 * mm
    assert wood.groove_depth(9 * mm) == 3 * mm
    with pytest.raises(AicadError) as info:
        wood.dado_depth(0 * mm)
    assert info.value.code == "bad-feature-args"


def test_a_kit_call_outside_an_assembly_is_refused():
    class Solo(Part):
        def build(self):
            self.a = Box(10 * mm, 10 * mm, 10 * mm)
            self.j = wood.butt(self, self)

    with pytest.raises(AicadError) as info:
        Solo().record()
    assert info.value.code == "bad-feature-args"
    assert info.value.message == "wood.butt joins parts, so it belongs in an Assembly's build()"


def test_a_kit_call_never_assigned_is_refused_at_its_line():
    class Lost(Assembly):
        def build(self):
            self.front, self.left = Board(), Board()
            wood.rebate(self.front, self.left)  # never assigned

    with pytest.raises(AicadError) as info:
        Lost().record()
    err = info.value
    assert err.code == "bad-feature-args"
    assert err.message.startswith("wood.rebate(...) made here is never assigned to self.<name>")
    assert err.source.endswith(f":{_line('# never assigned')}")


def test_a_kit_name_that_collides_is_refused():
    class Twice(Assembly):
        def build(self):
            self.front, self.left = Board(), Board()
            self.j_meeting = Board()
            self.j = wood.butt(self.front, self.left)

    with pytest.raises(AicadError) as info:
        Twice().record()
    assert info.value.code == "duplicate-name" or "already" in info.value.message


def test_bad_kit_arguments_are_refused():
    class Bad(Assembly):
        def build(self):
            self.front, self.left = Board(), Board()
            self.j = wood.finger_joint(self.front, self.left, fingers=0)

    with pytest.raises(AicadError) as info:
        Bad().record()
    assert info.value.code == "bad-feature-args" and "fingers=0" in info.value.message

    class Reason(Assembly):
        def build(self):
            self.front, self.left = Board(), Board()
            self.j = wood.rebate(self.front, self.left, reason=3)

    with pytest.raises(AicadError) as info:
        Reason().record()
    assert info.value.code == "bad-feature-args" and "reason=" in info.value.message


def test_no_kit_name_uses_the_word_joint():
    assert not [name for name in wood.__all__ if "joint" in name and name != "finger_joint"]
    assert "joint" not in wood.__all__
