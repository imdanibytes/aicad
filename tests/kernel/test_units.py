"""Units at any depth (A1 spec §3, §9.1): a part found by its path below the checking node, an export at any
depth measured where it is placed, an unexported one refused naming both exports to add, and a motion of a turned
sub-assembly moved along its own axis."""
import pytest

from aicad import Assembly, Box, Part, build, deg, mm, no_interference
from aicad.checks import Composed, Moved, Shift, combine
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import motion_trsf
from aicad.kernel.units import frame_of, rel, resolve, units
from aicad.profile import Profile
from tests.core.test_exports import Gantry

PETG = Profile(process="fdm", material="petg")


class Bed(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 4 * mm).at(0 * mm, 0 * mm, 23 * mm)  # z 23 to 27: under the pen's 20 to 30


class Machine(Assembly):
    """The gantry turned 90deg at x 100: its head's pen (z 20 to 30) in a bed's slab (z 23 to 27) at x 100."""

    def build(self):
        self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.bed = Bed().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.gantry.pen, self.bed)
        yield no_interference(self.gantry.head.frame, self.bed)


class _Decl:
    label, source = "test", None


@pytest.fixture(scope="module")
def result():
    return build(Machine(), PETG)


def test_a_part_is_found_by_its_path():
    m = Machine().record()
    node = evaluate(m)
    pen = m.gantry.head.pen
    assert rel(node, pen) == "gantry.head.pen" and rel(node, m.bed) == "bed"
    assert resolve(node, pen, _Decl).part is pen
    assert resolve(node, pen, _Decl).placement is not None  # composed to the root: its own world placement
    assert list(units(node)) == ["gantry.head.pen", "gantry.head.frame", "bed"]


def test_an_export_two_levels_down_is_checked_where_it_is_placed(result):
    [c] = [c for c in result.checks if c.name == "no_interference(gantry.head.pen, bed)"]
    assert c.status == "fail", c.message
    assert c.message.startswith("machine.gantry.head.pen and machine.bed overlap by 400mm³ in x 95..105, y -5..5, "
                                "z 23..27mm"), c.message


def test_an_unexported_part_is_refused_naming_each_export_to_add(result):
    [c] = [c for c in result.checks if c.name == "no_interference(gantry.head.frame, bed)"]
    assert c.status == "fail" and c.code == "encapsulation"
    assert c.message == ('machine.gantry.head.frame is inside gantry.head, which does not export it: add '
                         'self.port("frame", self.frame) in Head.build(), and self.port("frame", self.head.frame) in '
                         'Gantry.build() (aicad help addressing)'), c.message


def test_a_shift_moves_along_its_own_assemblys_axes():
    m = Machine().record()
    node = evaluate(m)
    assert frame_of(node, Shift((1.0, 0.0, 0.0))) is node
    assert frame_of(node, Shift((1.0, 0.0, 0.0), frame=m.gantry)).part is m.gantry
    along = motion_trsf(node, Shift((1.0, 0.0, 0.0), frame=m.gantry)).TranslationPart()
    assert (along.X(), along.Y(), along.Z()) == pytest.approx((0.0, 1.0, 0.0), abs=1e-12)  # the gantry's +x: world +y
    along = motion_trsf(node, m.gantry.lift.shift(3.0)).TranslationPart()  # its head's lift, +z, in its own axes
    assert (along.X(), along.Y(), along.Z()) == pytest.approx((0.0, 0.0, 3.0), abs=1e-12)


def test_combine_sums_shifts_of_one_frame_and_composes_two():
    m = Machine().record()
    pen = m.gantry.head.pen
    one = combine([Moved("a", ((pen, Shift((1.0, 0.0, 0.0), frame=m.gantry)),)),
                   Moved("b", ((pen, Shift((0.0, 2.0, 0.0), frame=m.gantry)),))])
    assert one.moves[0][1] == Shift((1.0, 2.0, 0.0)) and one.moves[0][1].frame is m.gantry
    two = combine([Moved("a", ((pen, Shift((1.0, 0.0, 0.0), frame=m.gantry)),)),
                   Moved("b", ((pen, Shift((0.0, 2.0, 0.0))),))])
    assert isinstance(two.moves[0][1], Composed) and len(two.moves[0][1].motions) == 2


NESTED = '''
from aicad import Assembly, Box, Part, mm, no_interference


class Block(Part):
    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Head(Assembly):
    def build(self):
        self.pen = Block().at(PEN_X * mm, 0 * mm, 0 * mm)
        self.port("pen", self.pen)


class Machine(Assembly):
    def build(self):
        self.head = Head()
        self.bed = Block().at(20 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.head.pen, self.bed)


__main_part__ = Machine
'''


def test_a_change_inside_a_sub_assembly_is_checked_again(tmp_path):
    """Spec §3: the verdict cache's key covers the whole tree: a replayed check through an export is checked again
    once the sub-assembly changes."""
    from aicad.cache import BuildCache
    from aicad.project import build_file

    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("")
    source = tmp_path / "parts" / "machine.py"
    cache = BuildCache(None)
    source.write_text(NESTED.replace("PEN_X", "0"))
    first = build_file("parts/machine.py", root=tmp_path, cache=cache)
    again = build_file("parts/machine.py", root=tmp_path, cache=cache)
    source.write_text(NESTED.replace("PEN_X", "15"))  # the pen moved inside the head, into the bed
    moved = build_file("parts/machine.py", root=tmp_path, cache=cache)
    status = [[c.status for c in r.checks if c.name.startswith("no_interference")] for r in (first, again, moved)]
    assert status == [["pass"], ["pass"], ["fail"]]


# --- the A1 batch's F2 (the Task 7 review's minors 2 and 3): a view's tree as evaluated stays its own ---------------


def test_a_moved_view_finds_its_parts_moved_and_a_view_of_a_view_keeps_the_tree():
    from OCP.gp import gp_Trsf, gp_Vec

    from aicad.kernel.connections import box_of
    from aicad.kernel.units import node_below, view

    m = Machine().record()
    node = evaluate(m)
    flat = view(node)
    assert view(flat).whole is node  # by names through the tree as evaluated, not through the view's paths
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(0.0, 0.0, 50.0))
    moved = flat.moved(shift)
    pen = m.gantry.head.pen
    z = [box_of(b.shape, 0.0).CornerMin().Z() for b in (node_below(flat, pen), node_below(moved, pen), moved.children[
        "gantry.head.pen"])]
    assert z[1] == pytest.approx(z[0] + 50.0) and z[2] == pytest.approx(z[1])


def test_a_carried_unit_outside_the_checking_node_is_refused_not_left_still():
    """A1 final fixes (carry-over 6): a step's unit carried in its carrier's frame (`Spin.carrier`) is resolved too, so
    one not below the checking node is refused, never keyed by its full path and silently left where it is built."""
    from aicad.checks import Spin
    from aicad.core.graph import EncapsulationError
    from aicad.kernel.measure import step_moves

    m = Machine().record()
    gantry = evaluate(m).children["gantry"]
    pen = m.gantry.head.pen
    moves = step_moves(gantry, _Decl, ((pen, Spin(turn=5.0)), (m.gantry.head.frame, Spin(turn=5.0, carrier=pen))))
    assert set(moves) == {"head.pen", "head.frame"}
    with pytest.raises(EncapsulationError) as exc:
        step_moves(gantry, _Decl, ((pen, Spin(turn=5.0)), (m.bed, Spin(turn=5.0, carrier=pen))))
    assert exc.value.message.startswith("machine.bed is not a part of machine.gantry"), exc.value.message
