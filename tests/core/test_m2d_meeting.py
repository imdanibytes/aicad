"""M2d Task 2, recording: `meeting(a, b)` between an assembly's direct
children and its regions (spec M2d §2). Each refusal with its code;
`Assembly.meetings` in recording order; a meeting's regions as `Cut`
tools. Geometry is in tests/kernel/test_m2d_meeting.py."""
import pytest

import aicad
from aicad import Assembly, Box, Part, build, mm
from aicad.core.boolean import Cut, Meeting, RegionPattern, RegionRef, meeting
from aicad.errors import AicadError


class Board(Part):
    def build(self):
        self.base = Box(100 * mm, 9 * mm, 100 * mm)


class Side(Part):
    def build(self):
        self.base = Box(9 * mm, 50 * mm, 100 * mm)


def _refused(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def test_meeting_is_exported():
    assert aicad.meeting is meeting
    assert "meeting" in aicad.__all__


def test_a_meeting_outside_an_assembly_is_refused():
    class Solo(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.m = meeting(self.base, self.base)

    err = _refused(Solo())
    assert err.code == "bad-feature-args"
    assert "meeting() is where two parts of an Assembly meet, so it belongs in an Assembly's build()" in err.message


def test_a_meeting_of_a_grandchild_is_encapsulation():
    class Inner(Assembly):
        def build(self):
            self.board = Board()

    class Outer(Assembly):
        def build(self):
            self.inner = Inner()
            self.side = Side()
            self.m = meeting(self.inner.board, self.side)

    err = _refused(Outer())
    assert err.code == "encapsulation"
    assert err.message == ("meeting takes direct children of outer; inner.board is inside inner: put the meeting in "
                           "inner's build()"), err.message


def test_a_part_cannot_meet_itself():
    class Same(Assembly):
        def build(self):
            self.front = Board()
            self.m = meeting(self.front, self.front)

    err = _refused(Same())
    assert err.code == "bad-feature-args"
    assert err.message == "meeting(front, front): a part cannot meet itself; name two different parts"


def test_a_bad_rule_is_refused():
    class Ruled(Assembly):
        def build(self):
            self.front, self.side = Board(), Side()
            self.m = meeting(self.front, self.side, rule="strict")

    err = _refused(Ruled())
    assert err.code == "bad-feature-args" and "rule= takes a function of a RegionInfo" in err.message


@pytest.mark.parametrize("call, text", [
    (lambda m: m.slabs(0), "slabs(count=0): count must be a whole number of at least 1"),
    (lambda m: m.slabs(2.5), "slabs(count=2.5): count must be a whole number of at least 1"),
    (lambda m: m.slabs(pitch=-1 * mm), "slabs(pitch=-1mm): pitch must be more than 0mm"),
    (lambda m: m.slabs(along="w"), 'slabs(along=\'w\'): along is one of "+x", "-x", "+y", "-y", "+z", "-z" '
                                   "(in front's axes), or \"edge\" (a corner's edge)"),
    (lambda m: m.slabs(4, odd=True), "slabs(4, odd=True): 4 is even; give an odd count, or leave count out for "
                                     "the nearest odd one"),
    (lambda m: m.slabs(3, pitch=9 * mm), "slabs(3, pitch=9mm): give a count or a pitch, not both"),
    (lambda m: m.slabs(5)["a"], "slabs['a']: index the slabs by a whole number ([1]) or a slice ([1::2])"),
])
def test_slab_arguments_are_validated(call, text):
    class Sliced(Assembly):
        def build(self):
            self.front, self.side = Board(), Side()
            self.m = meeting(self.front, self.side)
            call(self.m)

    err = _refused(Sliced())
    assert err.code == "bad-feature-args"
    assert err.message == text, err.message
    assert err.path == "sliced.m"


def test_half_toward_a_part_that_is_not_in_the_meeting_is_refused():
    class Halved(Assembly):
        def build(self):
            self.front, self.side, self.other = Board(), Side(), Side()
            self.m = meeting(self.front, self.side)
            self.c = Cut(self.front, by=self.m.half(toward=self.other))

    err = _refused(Halved())
    assert err.code == "bad-feature-args"
    assert err.message == "half(toward=other): toward is one of the meeting's parts, front or side"


def test_assembly_meetings_in_recording_order_and_regions_as_cut_tools():
    class Joined(Assembly):
        def build(self):
            self.front, self.side, self.back = Board(), Side(), Board()
            self.m2 = meeting(self.front, self.back)
            self.m1 = meeting(self.front, self.side)
            self.c1 = Cut(self.front, by=self.m1.slabs(5)[1::2], clearance=0.1 * mm)
            self.c2 = Cut(self.side, by=self.m1)
            self.c3 = Cut(self.back, by=self.m2.half(toward=self.front))

    asm = Joined()
    assert [m.name for m in asm.meetings] == ["m2", "m1"]
    assert all(isinstance(m, Meeting) for m in asm.meetings)
    c1, c2, c3 = asm.cuts
    (r1,), (r2,), (r3,) = c1.tools, c2.tools, c3.tools
    assert isinstance(r1, RegionRef) and r1.kind == "slabs" and r1.select == slice(1, None, 2)
    assert isinstance(r1.pattern, RegionPattern) and r1.pattern.count == 5 and not r1.pattern.odd
    assert c1.clearance == pytest.approx(0.1)
    assert r2.kind == "whole" and r2.meeting is asm.m1
    assert r3.kind == "half" and r3.toward is asm.front
    assert c1.keys == ["m1.slabs"] and c2.keys == ["m1"] and c3.keys == ["m2.half"]
    assert c1.code() == "self.c1 = Cut(self.front, by=self.m1.slabs(5)[1::2], clearance=0.1 * mm)"
    assert c3.code() == "self.c3 = Cut(self.back, by=self.m2.half(toward=self.front))"
    assert asm.m1.code() == "self.m1 = meeting(self.front, self.side)"


def test_a_clearance_on_a_part_tool_is_still_refused_and_a_negative_one_too():
    class Grown(Assembly):
        def build(self):
            self.front, self.side = Board(), Side()
            self.m = meeting(self.front, self.side)
            self.c = Cut(self.front, by=[self.m, self.side], clearance=0.1 * mm)

    err = _refused(Grown())
    assert err.code == "bad-feature-args" and "grows a region (a meeting or its slabs)" in err.message

    class Shrunk(Assembly):
        def build(self):
            self.front, self.side = Board(), Side()
            self.m = meeting(self.front, self.side)
            self.c = Cut(self.front, by=self.m, clearance=-0.1 * mm)

    err = _refused(Shrunk())
    assert err.code == "bad-feature-args" and "is negative" in err.message


def test_a_meeting_never_assigned_is_the_never_assigned_error():
    class Lost(Assembly):
        def build(self):
            self.front, self.side = Board(), Side()
            self.c = Cut(self.front, by=meeting(self.front, self.side))

    err = _refused(Lost())
    assert err.code == "bad-feature-args" and "a Meeting made here is never assigned" in err.message


def test_meetings_is_a_reserved_name_on_an_assembly():
    class Named(Assembly):
        def build(self):
            self.meetings = Board()

    err = _refused(Named())
    assert err.code == "reserved-name" and "it lists an assembly's meetings" in err.message


class Butted(Assembly):
    """`front` and `side` touch on front's -x end face: a contact."""

    def build(self):
        self.front = Board()
        self.side = Side().at(-54.5 * mm, 20.5 * mm, 0 * mm)
        self.m = meeting(self.front, self.side)
        self.c = Cut(self.front, by=self.m)


def test_a_contact_region_as_by_is_bad_feature_args():
    result = build(Butted())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert [d.code for d in errors] == ["bad-feature-args"], errors
    assert errors[0].path == "butted.c"
    assert errors[0].message == ("meeting(front, side) is where they touch (a face, no overlap): it cannot cut; a "
                                 "joint needs the boards to overlap")


def test_a_contact_cannot_be_sliced_either():
    class Sliced(Butted):
        def build(self):
            self.front = Board()
            self.side = Side().at(-54.5 * mm, 20.5 * mm, 0 * mm)
            self.m = meeting(self.front, self.side)
            self.c = Cut(self.front, by=self.m.slabs(3)[0])

    result = build(Sliced())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert [d.code for d in errors] == ["bad-feature-args"]
    assert "is where they touch (a face, no overlap): it cannot cut" in errors[0].message
