"""`gap(a, b, at_least=, at_most=)` (M2b Task 8 fix round 1): a part test on
the placed distance between two faces, each a face port of a direct child
(or, for a part, a face of its own). It passes when the smallest distance
lies within the bounds; it reports the distance as measured, the bounds as
expected, and the midpoint of the closest pair as its location. Naming a
child's face other than through a port is `encapsulation`, as for every
check."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, gap, joint, mm
from aicad.core.graph import ModelError


class Block(Part):
    def build(self):
        self.box = Box(10 * mm, 10 * mm, 10 * mm)  # x, y in [-5, 5], z in [0, 10]
        self.port("right", self.box.right)
        self.port("left", self.box.left)
        self.port("base", self.box.bottom)
        self.axis = Datum.frame(normal="+x")
        self.port("mark", self.axis)


def Pair(at_least=None, at_most=None, spacing=14 * mm, via_face=False):
    """Two blocks side by side along x, `spacing` apart centre to centre,
    and a gap check between a's right face and b's left."""

    class Pair(Assembly):
        def build(self):
            self.a = Block().at(0 * mm, 0 * mm)
            self.b = Block().at(spacing, 0 * mm)

        def checks(self):
            b = self.b.box.left if via_face else self.b.left
            yield gap(self.a.right, b, at_least=at_least, at_most=at_most)

    return Pair()


def only_check(result):
    [c] = result.checks
    return c


def test_a_gap_within_its_bounds_passes_and_measures_the_distance():
    c = only_check(build(Pair(at_least=2 * mm, at_most=5 * mm)))
    assert c.passed, c.message
    assert c.name == "gap(a.right, b.left)"
    assert c.measured.value == pytest.approx(4.0)  # 14mm apart, 5mm each side of each centre
    assert c.location[0] == pytest.approx(7.0)


@pytest.mark.parametrize(("bounds", "spacing", "words"), [
    ((6 * mm, None), 14 * mm, "is 4mm, expected >= 6mm"),
    ((None, 3 * mm), 14 * mm, "is 4mm, expected <= 3mm"),
    ((1 * mm, 3 * mm), 10 * mm, "is 0mm, expected >= 1mm"),
])
def test_a_gap_outside_its_bounds_fails_saying_so(bounds, spacing, words):
    c = only_check(build(Pair(*bounds, spacing=spacing)))
    assert not c.passed
    assert words in c.message, c.message


def test_a_childs_face_other_than_through_a_port_is_encapsulation():
    c = only_check(build(Pair(at_least=1 * mm, via_face=True)))
    assert not c.passed
    assert c.code == "encapsulation", c.message


def test_a_part_may_measure_between_its_own_faces():
    class Plate(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 4 * mm)
            self.lug = Box(2 * mm, 2 * mm, 3 * mm).on(self.base.top, offset=(6 * mm, 0 * mm))

        def checks(self):
            yield gap(self.lug.top, self.base.bottom, at_least=7 * mm, at_most=7 * mm)

    c = only_check(build(Plate()))
    assert c.passed, c.message
    assert c.measured.value == pytest.approx(7.0)


def test_gap_needs_a_bound():
    with pytest.raises(ModelError, match="at_least or at_most") as err:
        gap(Block().right, Block().left)
    assert err.value.code == "bad-check-args"


def test_gap_needs_faces():
    with pytest.raises(ModelError, match="a face") as err:  # L1: a frame port (Block().mark) is a plane now
        gap(Block().box, Block().left, at_least=1 * mm)
    assert err.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="a face") as err:
        gap(Block(), Block().left, at_least=1 * mm)
    assert err.value.code == "bad-check-args"


def test_gap_bounds_are_lengths():
    with pytest.raises(Exception) as err:
        gap(Block().right, Block().left, at_least=1 * deg)
    assert getattr(err.value, "code", None) == "unit-mismatch"


def test_the_ports_a_gap_measures_from_count_as_used():
    result = build(Pair(at_least=1 * mm))
    unused = sorted(d.path for d in result.diagnostics if d.code == "unused-port")
    assert unused == ["pair.a.base", "pair.a.left", "pair.a.mark", "pair.b.base", "pair.b.mark", "pair.b.right"]
