"""`Stack` (L1 spec §2): named levels along an axis, a frozen value of sums done once; `levels.check` keeps a
child and its level one source of truth, its failure naming both ends."""
import pytest

from aicad import Assembly, Box, Length, Part, Stack, build, mm
from aicad.core.stack import StackError
from aicad.core.units import UnitError

PROBE = dict(rail=0.8 * mm, door=1.6 * mm, holder=15 * mm, under_board=0.2 * mm, ledge=1.8 * mm, board=1.6 * mm,
             oled=4 * mm, over_oled=0.6 * mm, lid=1.6 * mm)


def mm_of(q) -> float:
    return round(q.value, 9)


def test_the_probes_levels_sum_to_27_2mm():
    levels = Stack(**PROBE)
    assert mm_of(levels.height) == 27.2  # the probe's hand sum said 27.0
    assert levels.names == tuple(PROBE)
    assert (mm_of(levels.bottom("board")), mm_of(levels.top("board"))) == (19.4, 21.0)
    assert tuple(mm_of(q) for q in levels["holder"]) == (2.4, 17.4)
    assert mm_of(levels.top("lid")) == 27.2 and mm_of(levels.thickness("oled")) == 4.0


def test_between_is_from_the_first_ones_bottom_to_the_second_ones_top():
    levels = Stack(**PROBE)
    assert mm_of(levels.between("door", "lid")) == 26.4
    assert mm_of(levels.between("board", "board")) == 1.6
    with pytest.raises(StackError, match="lid lies above board"):
        levels.between("lid", "board")


def test_start_and_axis():
    row = Stack(start=-31.2 * mm, axis="x", wall=2 * mm, gap=0.2 * mm, holder=58 * mm)
    assert row.axis == "x" and mm_of(row.bottom("holder")) == -29.0 and mm_of(row.top("holder")) == 29.0
    assert mm_of(row.height) == 60.2


def test_with_returns_a_changed_stack_and_the_value_is_frozen():
    levels = Stack(**PROBE)
    taller = levels.with_(oled=5 * mm)
    assert mm_of(taller.height) == 28.2 and mm_of(levels.height) == 27.2
    assert taller.names == levels.names and taller != levels and Stack(**PROBE) == levels
    assert hash(Stack(**PROBE)) == hash(levels)
    with pytest.raises(StackError, match="a Stack is a value"):
        levels.lid = 2 * mm


@pytest.mark.parametrize("make, words", [
    (lambda: Stack(**PROBE).top("bord"), "no layer 'bord' in the stack; did you mean board? its layers: rail, door"),
    (lambda: Stack(**PROBE).with_(roof=1 * mm), "no layer 'roof' in the stack"),
    (lambda: Stack(floor=-1 * mm), "Stack layer floor: a thickness is 0mm or more, got -1mm"),
    (lambda: Stack(axis="w", floor=1 * mm), "Stack axis must be one of x, y, z, got 'w'"),
    (lambda: Stack(), "a Stack needs at least one layer"),
])
def test_misuse_is_bad_stack(make, words):
    with pytest.raises(StackError) as info:
        make()
    assert info.value.code == "bad-stack" and words in str(info.value)


def test_a_thickness_is_a_length():
    with pytest.raises(UnitError, match=r"Stack layer floor: expected a length like 40\*mm, got 2"):
        Stack(floor=2)


def test_explain_is_a_table():
    lines = Stack(floor=2 * mm, board=1.6 * mm).explain().splitlines()
    assert lines[0].split() == ["layer", "thickness", "bottom", "top"]
    assert lines[1].split() == ["floor", "2mm", "0mm", "2mm"]
    assert lines[2].split() == ["board", "1.6mm", "2mm", "3.6mm"]
    assert lines[-1] == "height 3.6mm along z, from 0mm"


LEVELS = Stack(**PROBE)


class Holder(Part):
    process = "none"

    def build(self):
        self.body = Box(58 * mm, 32 * mm, 15 * mm)


class Case(Assembly):
    lift: Length = 0 * mm

    def build(self):
        self.holder = Holder().at(0 * mm, 0 * mm, LEVELS.bottom("holder") + self.lift)

    def checks(self):
        yield LEVELS.check("holder", self.holder)


def test_a_child_on_its_level_passes():
    [c] = build(Case()).checks
    assert c.passed, c.message
    assert c.name == "stack(holder, holder)"
    assert c.message == "holder spans z 2.4..17.4mm, its level"


def test_a_child_off_its_level_names_both_ends():
    [c] = build(Case(lift=0.2 * mm)).checks
    assert not c.passed
    assert c.message == ("holder spans z 2.6..17.6mm, its level is 2.4..17.4mm: 0.2mm above its bottom and "
                         "0.2mm proud of its top")
    assert [round(q.value, 6) for q in c.measured] == [2.6, 17.6]
    assert [round(q.value, 6) for q in c.expected] == [2.4, 17.4]
    assert c.location is not None


def test_within_tol_passes():
    class Close(Case):
        def checks(self):
            yield LEVELS.check("holder", self.holder, tol=0.25 * mm)

    assert build(Close(lift=0.2 * mm)).checks[0].passed


class Shelf(Part):
    levels = Stack(floor=2 * mm, board=1.6 * mm)  # a class attribute: the cache keys it by value

    def build(self):
        self.body = Box(10 * mm, 10 * mm, self.levels.height)


def test_a_stack_as_a_class_attribute_keeps_its_part_cacheable():
    from aicad.cache import plain_key, unkeyable_reason

    assert unkeyable_reason(Shelf()) is None
    assert plain_key(Stack(a=1 * mm), "x") != plain_key(Stack(a=2 * mm), "x")
