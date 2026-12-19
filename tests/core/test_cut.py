"""M2d Task 1, recording: `Cut(target, by=...)` between an assembly's direct
children, and `Tool` parts (spec §3.1 as amended, M2d §1). Every refusal
with its code and message; the never-assigned rule; `Assembly.cuts` in
recording order; the features reference. Geometry is in
tests/kernel/test_cut_assembly_child.py."""
import pytest

import aicad
from aicad import Assembly, Box, Part, mm
from aicad.cli import main
from aicad.core.boolean import Cut, Tool
from aicad.core.graph import ModelError
from aicad.errors import AicadError


class Board(Part):
    def build(self):
        self.base = Box(100 * mm, 50 * mm, 20 * mm)


class Block(Part):
    def build(self):
        self.base = Box(30 * mm, 30 * mm, 30 * mm)


class Plug(Tool):
    approach = "+x"

    def build(self):
        self.body = Box(10 * mm, 8 * mm, 4 * mm)


def _refused(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def test_cut_and_tool_are_exported():
    assert aicad.Cut is Cut and aicad.Tool is Tool
    assert "Cut" in aicad.__all__ and "Tool" in aicad.__all__


def test_a_tool_is_a_part_of_kind_tool():
    assert issubclass(Tool, Part)
    assert Plug().kind == "tool"
    assert Tool.approach is None and Plug.approach == "+x"


def test_a_cut_in_a_part_is_refused():
    class Solo(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.c1 = Cut(self.base, by=self.base)

    err = _refused(Solo())
    assert err.code == "bad-feature-args"
    assert err.message.endswith("Cut joins parts, so it belongs in an Assembly's build(); inside a part, cut with "
                                "Extrude(cut=True)"), err.message


def test_a_tool_target_is_refused():
    class Box1(Assembly):
        def build(self):
            self.side = Board()
            self.plug = Plug()
            self.c1 = Cut(self.plug, by=self.side)

    err = _refused(Box1())
    assert err.code == "bad-feature-args"
    assert "a Tool only cuts; it cannot be cut" in err.message


def test_a_whole_pattern_target_is_refused_naming_the_instances():
    class Rack(Assembly):
        def build(self):
            self.posts = Board().at_each([(0 * mm, 0 * mm), (0 * mm, 60 * mm)])
            self.block = Block()
            self.c1 = Cut(self.posts, by=self.block)

    err = _refused(Rack())
    assert err.code == "bad-feature-args"
    assert "rack.posts is a pattern of 2 instances (posts[0], posts[1])" in err.message, err.message
    assert "cut each instance: Cut(self.posts[0], by=...)" in err.message


def test_a_grandchild_target_is_encapsulation():
    class Case(Assembly):
        def build(self):
            self.lid = Board()

    class Box2(Assembly):
        def build(self):
            self.case = Case()
            self.block = Block()
            self.c1 = Cut(self.case.lid, by=self.block)

    err = _refused(Box2())
    assert err.code == "encapsulation"
    assert err.message == ("Cut takes direct children of box2; case.lid is inside case: put the Cut in case's "
                           "build()"), err.message


def test_the_target_among_its_tools_is_refused():
    class Box3(Assembly):
        def build(self):
            self.side = Board()
            self.front = Block()
            self.c1 = Cut(self.side, by=[self.front, self.side])

    err = _refused(Box3())
    assert err.code == "bad-feature-args"
    assert "box3.side cannot cut itself" in err.message, err.message


def test_a_clearance_with_a_part_tool_is_refused():
    class Box4(Assembly):
        def build(self):
            self.side = Board()
            self.front = Block()
            self.c1 = Cut(self.side, by=self.front, clearance=0.2 * mm)

    err = _refused(Box4())
    assert err.code == "bad-feature-args"
    assert "clearance" in err.message and "region" in err.message, err.message


def test_a_bad_by_is_refused():
    class Box5(Assembly):
        def build(self):
            self.side = Board()
            self.c1 = Cut(self.side, by=3 * mm)

    err = _refused(Box5())
    assert err.code == "bad-feature-args"
    assert "by=" in err.message


def test_process_on_a_tool_is_refused_at_the_class_line():
    class Fdm(Tool):
        process = "fdm"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Box6(Assembly):
        def build(self):
            self.plug = Fdm()

    err = _refused(Box6())
    assert err.code == "bad-feature-args"
    assert "a Tool carries no material" in err.message and "process" in err.message, err.message
    assert err.source is not None and err.source.endswith(f":{Fdm.__firstlineno__}")


def test_material_on_a_tool_is_refused():
    class Pla(Tool):
        material = "pla"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    err = _refused(Pla())
    assert err.code == "bad-feature-args" and "material" in err.message


@pytest.mark.parametrize("approach", ["up-ish", (0, 0, 0), 5])
def test_a_bad_approach_is_refused(approach):
    class Odd(Tool):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    Odd.approach = approach
    err = _refused(Odd())
    assert err.code == "bad-feature-args"
    assert "approach" in err.message


def test_a_cut_never_assigned_is_the_never_assigned_error():
    class Box7(Assembly):
        def build(self):
            self.side = Board()
            self.front = Block()
            Cut(self.side, by=self.front)

    err = _refused(Box7())
    assert isinstance(err, ModelError) and err.code == "bad-feature-args"
    assert err.message.startswith("a Cut made here is never assigned to self.<name>"), err.message


def test_assembly_cuts_lists_cuts_in_recording_order():
    class Box8(Assembly):
        def build(self):
            self.side = Board()
            self.front = Block().at(55 * mm, 30 * mm)
            self.back = Block().at(-55 * mm, 30 * mm)
            self.plug = Plug()
            self.c2 = Cut(self.side, by=self.front)
            self.c1 = Cut(self.side, by=[self.back, self.plug])

    box = Box8()
    assert [c.name for c in box.cuts] == ["c2", "c1"]
    c1 = box.cuts[1]
    assert c1.target is box.side and c1.tools == (box.back, box.plug) and c1.clearance == 0.0
    assert c1._kit is None
    assert str(c1.faces) == "box8.c1.faces"


def test_a_part_pattern_tool_is_each_instance_in_index_order():
    class Rack(Assembly):
        def build(self):
            self.side = Board()
            self.posts = Block().at_each([(0 * mm, 0 * mm), (10 * mm, 0 * mm), (20 * mm, 0 * mm)])
            self.c1 = Cut(self.side, by=self.posts)

    rack = Rack()
    assert [t.name for t in rack.cuts[0].tools] == ["posts[0]", "posts[1]", "posts[2]"]


def test_a_part_cannot_hold_a_tool_child_and_an_assembly_can():
    class Holder(Assembly):
        def build(self):
            self.side = Board()
            self.plug = Plug().at(10 * mm, 0 * mm)

    assert Holder().children["plug"].kind == "tool"

    class OldStyle(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.plug = Plug()

    err = _refused(OldStyle())
    assert err.code == "bad-feature-args"
    assert "a Tool only cuts, so it belongs in an Assembly" in err.message, err.message


def test_help_features_lists_cut_and_tool(capsys):
    assert main(["help", "features"]) == 0
    text = capsys.readouterr().out
    assert "  Cut(target, *, by, clearance=0*mm)" in text
    assert "  Tool" in text


# --- fix round 1 ----------------------------------------------------------------------------------------


class Pair(Assembly):
    def build(self):
        self.left = Board()


def test_a_sub_assembly_target_or_tool_is_refused():
    class AsTarget(Assembly):
        def build(self):
            self.sub = Pair()
            self.block = Block()
            self.c1 = Cut(self.sub, by=self.block)

    class AsTool(Assembly):
        def build(self):
            self.side = Board()
            self.sub = Pair()
            self.c1 = Cut(self.side, by=self.sub)

    err = _refused(AsTarget())
    assert err.code == "bad-feature-args"
    assert ("Cut target as_target.sub is an Assembly, which has no body to cut; cut one of its parts in sub's "
            "build()") in err.message, err.message
    err = _refused(AsTool())
    assert err.code == "bad-feature-args"
    assert ("Cut tool as_tool.sub is an Assembly, which has no body to cut with; cut with a part or a Tool that "
            "is a direct child of as_tool") in err.message, err.message


def test_cuts_is_a_reserved_name_on_an_assembly():
    class Named(Assembly):
        def build(self):
            self.side = Board()
            self.cuts = Block()

    err = _refused(Named())
    assert err.code == "reserved-name"
    assert err.message.startswith("'cuts' is reserved by aicad (it lists an assembly's Cut nodes, as in box.cuts); "
                                  "use a different attribute, e.g. 'my_cuts'"), err.message


def test_a_part_may_still_name_a_feature_cuts():
    class Slotted(Part):
        def build(self):
            self.cuts = Box(10 * mm, 10 * mm, 10 * mm)

    part = Slotted()
    part.record()
    assert part.cuts.name == "cuts"
