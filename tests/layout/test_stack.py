"""`Stack` (L1 spec §2): named levels along an axis, a frozen value of sums done once; `levels.check` keeps a
child and its level one source of truth, its failure naming both ends."""
import pytest

from aicad import Assembly, Box, Length, Part, Stack, build, deg, mm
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
                         "0.2mm proud of its top; move holder by -0.2mm along z")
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


def test_a_small_miss_is_printed_as_it_is_not_rounded_to_zero():
    class Tight(Case):
        def checks(self):
            yield LEVELS.check("holder", self.holder, tol=0 * mm)

    [c] = build(Tight(lift=0.004 * mm)).checks
    assert not c.passed
    assert "0.004mm above its bottom and 0.004mm proud of its top; move holder by -0.004mm along z" in c.message
    assert "0mm above" not in c.message


def test_a_part_of_the_wrong_thickness_is_told_to_change_the_level_or_the_part():
    class Fat(Assembly):
        def build(self):
            self.slab = Slab().at(0 * mm, 0 * mm, 2.4 * mm)

        def checks(self):
            yield LEVELS.check("holder", self.slab)

    [c] = build(Fat()).checks
    assert not c.passed
    assert c.message == ("slab spans z 2.4..17.6mm, its level is 2.4..17.4mm: 0.2mm proud of its top; "
                         "its thickness is 15.2mm, the level's 15mm: change the level "
                         "(levels.with_(holder=15.2*mm)) or the part")


class Slab(Part):
    process = "none"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 15.2 * mm)


def test_with_a_new_layer_says_a_new_stack_is_needed():
    with pytest.raises(StackError) as info:
        Stack(**PROBE).with_(roof=1 * mm)
    assert "no layer 'roof' in the stack" in str(info.value)
    assert "to add a layer make a new Stack(..., roof=...)" in str(info.value)


# the check on other axes, turned children, a placed checking part and a part pattern

ROW = Stack(start=-31.2 * mm, axis="x", wall=2 * mm, gap=0.2 * mm, holder=32 * mm)  # holder -29..3
COLUMN = Stack(start=-20 * mm, axis="y", a=4 * mm, holder=58 * mm)  # holder -16..42


class Turned(Assembly):
    """The holder turned 90deg: 32mm along x centred on its origin, 58mm along y."""

    def build(self):
        self.holder = Holder().at(-13 * mm, 13 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield ROW.check("holder", self.holder)
        yield COLUMN.check("holder", self.holder, name="column")
        yield ROW.check("wall", self.holder, name="wrong-level")


def test_the_check_reads_x_and_y_stacks_with_a_turned_child():
    by_name = {c.name: c for c in build(Turned()).checks}
    assert by_name["stack(holder, holder)"].passed, by_name["stack(holder, holder)"].message
    assert by_name["stack(holder, holder)"].message == "holder spans x -29..3mm, its level"
    assert by_name["column"].passed, by_name["column"].message
    assert by_name["column"].message == "holder spans y -16..42mm, its level"
    bad = by_name["wrong-level"]
    assert not bad.passed and bad.message.startswith("holder spans x -29..3mm, its level is -31.2..-29.2mm: ")


class Outer(Assembly):
    """The checking assembly itself placed and turned inside another: its levels are in its own frame."""

    def build(self):
        self.inner = Turned().at(100 * mm, 50 * mm, 7 * mm, turn=30 * deg)


def test_a_nested_placed_checking_assembly_reads_in_its_own_frame():
    results = [c for c in build(Outer()).checks if c.path == "outer.inner"]
    passed = {c.name: c.passed for c in results}
    assert passed == {"stack(holder, holder)": True, "column": True, "wrong-level": False}


POSTS = Stack(floor=2 * mm, post=10 * mm)


class Post(Part):
    process = "none"

    def build(self):
        self.body = Box(4 * mm, 4 * mm, 10 * mm)


class Posts(Assembly):
    def build(self):
        self.posts = Post().at_each([(0 * mm, 0 * mm, 2 * mm), (10 * mm, 0 * mm, 2 * mm)])

    def checks(self):
        yield POSTS.check("post", self.posts)
        yield POSTS.check("floor", self.posts, name="wrong-level")


def test_a_part_pattern_is_checked_instance_by_instance():
    by_name = {c.name: c for c in build(Posts()).checks}
    assert by_name["stack(post, posts)"].passed, by_name["stack(post, posts)"].message
    bad = by_name["wrong-level"]
    assert not bad.passed
    assert bad.message.startswith("posts[0] spans z 2..12mm, its level is 0..2mm: 2mm above its bottom and "
                                  "10mm proud of its top")


# --- L1 final fixes: within=True, for a part shorter than its level (buttons beside a taller OLED) --------------

class Button(Part):
    process = "none"

    def build(self):
        self.body = Box(6 * mm, 6 * mm, 5 * mm)


class Panel(Assembly):
    lift: Length = 0 * mm

    def build(self):
        self.button = Button().at(0 * mm, 0 * mm, LEVELS.bottom("oled") + self.lift)  # oled: 21..25mm

    def checks(self):
        yield LEVELS.check("oled", self.button, within=True)


def test_within_passes_a_part_inside_its_level_that_exact_fails():
    class Low(Button):  # 3mm, in the 4mm oled level
        def build(self):
            self.body = Box(6 * mm, 6 * mm, 3 * mm)

    class Inside(Panel):
        def build(self):
            self.button = Low().at(0 * mm, 0 * mm, LEVELS.bottom("oled") + 0.5 * mm)

        def checks(self):
            yield LEVELS.check("oled", self.button, within=True)
            yield LEVELS.check("oled", self.button, name="exact")

    within, exact = build(Inside()).checks
    assert within.passed, within.message
    assert within.name == "stack(oled, button)"
    assert within.message == "button spans z 21.5..24.5mm, within its level 21..25mm"
    assert not exact.passed and exact.message.startswith("button spans z 21.5..24.5mm, its level is 21..25mm:")


def test_within_fails_naming_both_ends_and_the_move_or_the_thickness():
    class Low(Button):
        def build(self):
            self.body = Box(6 * mm, 6 * mm, 3 * mm)

    class Proud(Panel):
        def build(self):
            self.button = Low().at(0 * mm, 0 * mm, LEVELS.bottom("oled") + 1.5 * mm)

    [c] = build(Proud()).checks
    assert not c.passed
    assert c.message == ("button spans z 22.5..25.5mm, its level is 21..25mm, and it must lie within it: "
                         "0.5mm proud of its top; move button by -0.5mm along z")
    assert [round(q.value, 6) for q in c.measured] == [22.5, 25.5]
    assert [round(q.value, 6) for q in c.expected] == [21, 25]
    [tall] = build(Panel()).checks  # 5mm in a 4mm level: no move fits it
    assert not tall.passed
    assert tall.message == ("button spans z 21..26mm, its level is 21..25mm, and it must lie within it: "
                            "1mm proud of its top; its thickness is 5mm, more than the level's 4mm: change the "
                            "level (levels.with_(oled=5*mm)) or the part")
