"""`gap(a, b, at_least=, at_most=)` (M2b Task 8 fix round 1): a part test on
the placed distance between two faces, each a face port of a direct child
(or, for a part, a face of its own). It passes when the smallest distance is
`at_least`'s and the widest, where the faces face each other, `at_most`'s
(#50); it reports the distance as measured, the bounds as expected, and the
midpoint of the pair it is read at as its location. Naming a
child's face other than through a port is `encapsulation`, as for every
check."""
import pytest

from aicad import Assembly, Box, Datum, Extrude, Part, Sketch, build, deg, gap, mm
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


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 2 * mm)
        self.port("top", self.body.top)
        self.port("bottom", self.body.bottom)


def lid(at, **bounds):
    """A plate at `at` (mm) over another whose top is at z 2, `gap` between their faces."""

    class Seat(Assembly):
        def build(self):
            self.seat = Plate()
            self.lid = Plate().at(*(c * mm for c in at))

        def checks(self):
            yield gap(self.seat.top, self.lid.bottom, **bounds)

    return only_check(build(Seat()))


@pytest.mark.parametrize("at, bounds, passed, words", [
    ((0, 0, 3), {"at_least": 1 * mm, "at_most": 1 * mm}, True, "is 1mm"),
    ((4, 0, 3), {"at_most": 1 * mm}, True, "is 1mm"),  # past the seat's edge at one end: 1mm where it lies over it
    ((19, 0, 3), {"at_most": 1 * mm}, False, "% of either lies across from the other"),
    ((19, 0, 3), {"at_most": 1 * mm, "nearest": True}, True, "is 1mm"),
])
def test_at_most_holds_over_the_width_two_faces_face_each_other_over(at, bounds, passed, words):
    c = lid(at, **bounds)
    assert c.passed is passed and words in c.message, c.message


def test_at_most_reads_a_tilted_lids_far_edge():
    """#50: a lid 1mm up at one edge and 3mm at the other passed `at_most=2mm` on its near edge."""

    class Wedge(Part):
        def build(self):
            outline = (Sketch.path(start=(-10 * mm, 1 * mm)).line_to((10 * mm, 3 * mm), key="under")
                       .line_to((10 * mm, 5 * mm)).line_to((-10 * mm, 5 * mm)).close())
            self.plane = Datum.frame(at=(0 * mm, 10 * mm, 0 * mm), normal="-y")
            self.body = Extrude(outline.on(self.plane), 20 * mm)
            self.port("under", self.body.side["under"])

    class Lidded(Assembly):
        def build(self):
            self.seat = Plate().at(0 * mm, 0 * mm, -2 * mm)
            self.lid = Wedge()

        def checks(self):
            for most in (2 * mm, 3 * mm):
                yield gap(self.seat.top, self.lid.under, at_least=1 * mm, at_most=most)

    tight, loose = build(Lidded()).checks
    assert not tight.passed and "1mm at its nearest" in tight.message, tight.message
    assert tight.measured.value == pytest.approx(3.0, abs=0.05)
    assert loose.passed, loose.message


def Slid(at, at_least=None, at_most=None, export=True):
    """A block that slides along x toward a stop, 24mm apart centre to centre as built (a 14mm gap), its slide on a
    sub-assembly; the gap is read at `at(slide)`."""
    from aicad.kits import mech

    class Axis(Assembly):
        def build(self):
            self.block = Block().at(0 * mm, 0 * mm)
            self.slide = mech.Slide(self.block, along="+x", range=(-20 * mm, 12 * mm), at=0 * mm)
            self.port("right", self.block.right)
            if export:
                self.port("travel", self.slide)

    class Slid(Assembly):
        def build(self):
            self.axis = Axis()
            self.stop = Block().at(24 * mm, 0 * mm)

        def checks(self):
            yield gap(self.axis.right, self.stop.left, at_least=at_least, at_most=at_most,
                      at=at(self.axis.slide))

    return Slid()


def test_a_gap_is_read_at_a_position_of_a_motion():
    """#9: the motion moves its parts there, and nothing is rebuilt; as built the same gap is 14mm."""
    near = only_check(build(Slid(lambda s: s.to(10 * mm), at_least=5 * mm)))
    assert not near.passed and "is 4mm, expected >= 5mm" in near.message, near.message
    assert near.name == "gap(axis.right, stop.left) at axis.block at 10mm"
    assert near.location[0] == pytest.approx(17.0)
    assert only_check(build(Slid(lambda s: None, at_least=5 * mm))).passed


def test_a_gap_is_read_at_a_mechanisms_pose():
    from aicad.mechanism import Mech

    c = only_check(build(Slid(lambda s: next(p for p in Mech(None, [s]).poses() if p.q == (12.0,)), at_most=2 * mm)))
    assert c.passed and c.measured.value == pytest.approx(2.0), c.message  # its range's end


def test_a_gap_at_a_motion_no_port_exports_names_the_port():
    c = only_check(build(Slid(lambda s: s.to(10 * mm), at_least=5 * mm, export=False)))
    assert c.code == "encapsulation" and "self.port(" in c.message, c.message


def test_a_gap_at_something_that_is_no_position_is_refused():
    c = only_check(build(Slid(lambda s: 10 * mm, at_least=5 * mm)))
    assert c.code == "bad-check-args" and "gap at= takes a position, slide.to(70*mm)" in c.message, c.message
