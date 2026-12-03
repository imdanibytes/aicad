"""screw_fits (M6a Task 6, spec §4, §9 criterion 3): the through and into holes coaxial within 0.2mm, the screw
engaging at least the minimum and not bottoming out, a failure naming the stock length that fits; the grip read
from the build (Decision 16), the holes paired nearest first (Decision 17)."""
import pytest

from aicad import (M3, M3_FLAT, M3_HEATSET, M4, UNC6_32, Assembly, Box, Holes, Part, Pose, build, hole, inch, joint,
                   mm, screw_fits)

POINTS = [(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]


class Base(Part):
    """A 40 x 20 x 20mm block with two M3 insert holes in its top (4.2 x 6.7mm printed)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=POINTS).through(self.block.top)


def stack(screw, length, spec=None, thickness=3, shift=0 * mm, points=POINTS, swap=False):
    """The base with a `thickness` lid on it, `spec` through the lid's top at `points`, the lid moved `shift`
    along x."""
    spec = spec or hole.clearance(M3_FLAT, seat="countersink")

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, thickness * mm)
            self.screws = Holes(spec, at=points).through(self.plate.top)

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid().at(shift, 0 * mm, 20 * mm)

        def checks(self):
            through, into = (self.base.inserts, self.lid.screws) if swap else (self.lid.screws, self.base.inserts)
            yield screw_fits(screw, length, through=through, into=into)

    return Stack()


def result_of(assembly):
    result = build(assembly)
    [c] = [c for c in result.checks if c.name.startswith("screw_fits") or c.name == "checks"]
    return c


def test_an_m3x8_flat_head_engages_5_2mm_of_the_6_7mm_insert_hole():
    c = result_of(stack(M3_FLAT, 8 * mm))
    assert c.passed, c.message
    assert c.name == "screw_fits(M3x8)" and c.measured.value == pytest.approx(5.2)
    assert c.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


def test_too_short_a_screw_fails_naming_the_stock_length_that_fits():
    c = result_of(stack(M3_FLAT, 6 * mm))
    assert not c.passed
    assert c.message == ("M3x6 engages only 3.2mm < 4.7mm (the insert's length less 1mm, aicad's judgment: its "
                         "thread runs its whole length); M3x8 engages 5.2mm in the 6.7mm insert hole")


def test_too_long_a_screw_bottoms_out():
    c = result_of(stack(M3_FLAT, 10 * mm))
    assert not c.passed
    assert c.message == ("M3x10 engages 7.2mm, deeper than the 6.7mm insert hole: it bottoms out; M3x8 engages "
                         "5.2mm in the 6.7mm insert hole")


def test_a_socket_head_bears_on_its_counterbore_floor():
    c = result_of(stack(M3, 6 * mm, hole.clearance(M3, seat="counterbore"), thickness=5))
    assert not c.passed and c.measured.value == pytest.approx(6 - (5 - 3.2))
    assert c.message.endswith("; M3x8 engages 6.2mm in the 6.7mm insert hole")


def test_holes_off_axis_fail():
    c = result_of(stack(M3_FLAT, 8 * mm, shift=0.5 * mm))
    assert not c.passed and "0.50mm off-axis" in c.message and "at most 0.2mm" in c.message


def test_an_into_hole_with_no_screw_is_left():
    # #64.5: one lid hole over the first of the base's two inserts pairs with it; the other insert has no screw
    c = result_of(stack(M3_FLAT, 8 * mm, points=POINTS[:1]))
    assert c.passed, c.message


def test_a_through_hole_that_is_no_clearance_hole_is_bad_check_args():
    c = result_of(stack(M3_FLAT, 8 * mm, swap=True))
    # R1 batch 9: refused at its line inside checks(), it is screw_fits' own failure (it was the whole "checks")
    assert c.name == "screw_fits" and c.code == "bad-check-args" and "through= takes a Holes made from " \
        "hole.clearance" in c.message


def test_a_screw_of_another_thread_is_bad_check_args():
    c = result_of(stack(M4, 8 * mm))
    assert c.code == "bad-check-args" and "the through hole is for M3_FLAT, not M4" in c.message


def test_an_off_axis_failure_names_the_hole_that_is_off_and_how_to_move_its_part():
    c = result_of(stack(M3_FLAT, 8 * mm, shift=0.5 * mm))
    assert c.message == ("stack.lid.screws hole 0 at (-10mm, 0mm) is 0.50mm off-axis from stack.base.inserts hole 0 at "
                         "(-10mm, 0mm) (at most 0.2mm); move stack.lid by (-0.5, 0, 0)mm to line them up")
    assert c.location == pytest.approx((-10, 0, 20))


def flat_lid(face: str):
    """A 3mm lid with two M3 flat-head countersunk holes drilled through its `face`."""

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 3 * mm)
            self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=POINTS).through(
                getattr(self.plate, face))

    return Lid


def placed(lid, z):
    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = lid().at(0 * mm, 0 * mm, z)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.base.inserts)

    return Stack()


def test_a_lid_whose_holes_face_away_from_the_base_fails():
    c = result_of(placed(flat_lid("bottom"), 20 * mm))
    assert not c.passed and "face opposite ways" in c.message and "hole 0 at (-10mm, 0mm)" in c.message


def test_an_into_hole_before_the_through_hole_fails():
    c = result_of(placed(flat_lid("top"), -3 * mm))
    assert not c.passed and "before the through hole" in c.message


def test_holes_of_a_grandchild_are_encapsulation():
    class Outer(Assembly):
        def build(self):
            self.inner = stack(M3_FLAT, 8 * mm)
            self.base = Base()

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lid.screws, into=self.base.inserts)

    c = next(c for c in build(Outer()).checks if c.name == "screw_fits(M3x8)" and c.path == "outer")
    assert not c.passed and c.code == "encapsulation"  # A1: the refusal names the export to add
    assert 'outer.inner.lid is inside inner, which does not export it: add self.port("lid", self.lid)' in c.message
    assert c.message.count("screw_fits(M3x8)") == 1 and c.message.endswith("(aicad help addressing)")


# --- fix round 1 ---------------------------------------------------------------------------------------------------


def test_a_socket_head_through_a_countersink_is_refused():
    c = result_of(stack(M3, 8 * mm))
    assert c.name == "screw_fits" and c.code == "bad-check-args"  # R1 batch 9: its own failure, was "checks"
    assert ("M3 is a socket head but stack.lid.screws is countersunk for M3_FLAT: use M3_FLAT, or "
            "hole.clearance(M3, seat='counterbore')") in c.message


def test_a_flat_head_through_a_counterbore_is_refused():
    c = result_of(stack(M3_FLAT, 8 * mm, hole.clearance(M3, seat="counterbore"), thickness=5))
    assert c.code == "bad-check-args"
    assert ("M3_FLAT is a flat head but stack.lid.screws is counterbored for M3: use M3, or "
            "hole.clearance(M3_FLAT, seat='countersink')") in c.message


def test_through_a_seatless_hole_the_screws_own_head_counts():
    """A plain clearance hole has no seat to disagree with: a flat head rests on the surface, its top a head
    height (1.86mm) above it."""
    c = result_of(stack(M3_FLAT, 8 * mm, hole.clearance(M3)))
    assert not c.passed and c.measured.value == pytest.approx(8 - 3 - 1.86)
    assert c.message.endswith("; M3x10 engages 5.1mm in the 6.7mm insert hole")


def screwed(screw, length, into, lid_spec, process="fdm"):
    """A 3mm lid with `lid_spec` holes on a 20mm base with `into` holes through its top, both of `process`."""

    class Block(Part):
        def build(self):
            self.block = Box(40 * mm, 20 * mm, 20 * mm)
            self.holes = Holes(into, at=POINTS).through(self.block.top)

    class Lid(Part):
        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 3 * mm)
            self.screws = Holes(lid_spec, at=POINTS).through(self.plate.top)

    Block.process = Lid.process = process

    class Stack(Assembly):
        def build(self):
            self.base = Block()
            self.lid = Lid().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield screw_fits(screw, length, through=self.lid.screws, into=self.base.holes)

    return result_of(Stack())


COUNTERSUNK = hole.clearance(M3_FLAT, seat="countersink")


def test_a_pilot_needs_two_diameters_and_a_through_pilot_never_bottoms_out():
    c = screwed(M3_FLAT, 8 * mm, hole.pilot(M3, kind="machine"), COUNTERSUNK)
    assert c.message == "M3x8 engages only 5.2mm < 6mm (EJOT: 2·d in plastic); M3x10 engages 7.2mm in the pilot hole"
    assert str(c.expected) == ">= 6mm"
    c = screwed(M3_FLAT, 20 * mm, hole.pilot(M3, kind="machine"), COUNTERSUNK)
    assert c.passed and c.message == "M3x20 engages 17.2mm in the pilot hole (needs 6mm), coaxial within 0.00mm"


def test_a_tapped_hole_needs_one_diameter():
    c = screwed(M3_FLAT, 5 * mm, hole.tapped(M3), COUNTERSUNK, process="none")
    # ISO 10642's M3 comes 8 to 30mm long (its own range): 8mm is the shortest that engages one d
    assert c.message == ("M3x5 engages only 2.2mm < 3mm (Nord-Lock: 1·d in steel); M3x8 engages 5.2mm in the tapped "
                         "hole")
    assert screwed(M3_FLAT, 6 * mm, hole.tapped(M3), COUNTERSUNK, process="none").passed


def test_an_inch_screw_names_the_length_range_not_a_metric_stock_length():
    c = screwed(UNC6_32, 0.375 * inch, hole.pilot(UNC6_32, kind="forming"), hole.clearance(UNC6_32))
    assert c.name == "screw_fits(6-32x9.525)" and not c.passed
    assert c.message.endswith("; a length from 12.1mm fits")  # an oval head's length is overall: its 2.1mm head too


def test_a_lid_turned_over_by_a_joint_pairs_its_mirrored_holes():
    """The lid's holes are drilled from its bottom; turned over onto the base, they face it, their `at` order
    mirrored: each pairs with its nearest insert."""
    class Deck(Base):
        def build(self):
            super().build()
            self.port("deck", self.block.top)

    class Lid(flat_lid("bottom")):
        def build(self):
            super().build()
            self.port("face", self.plate.top)

    class Flipped(Assembly):
        def build(self):
            self.base = Deck()
            self.lid = Lid()
            joint(self.base.deck, self.lid.face)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.base.inserts)

    c = result_of(Flipped())
    assert c.passed and c.measured.value == pytest.approx(5.2)


def uneven(pads, length=8 * mm):
    """A lid whose two holes are drilled through pads `pads` (mm) tall on its top: the grips differ."""

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 3 * mm)
            self.a = Box(10 * mm, 10 * mm, pads[0] * mm).on(self.plate.top, offset=POINTS[0])
            self.b = Box(10 * mm, 10 * mm, pads[1] * mm).on(self.plate.top, offset=POINTS[1])
            self.screws = Holes(COUNTERSUNK).through([self.a.top, self.b.top])

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield screw_fits(M3_FLAT, length, through=self.lid.screws, into=self.base.inserts)

    return result_of(Stack())


def test_an_uneven_stack_names_its_worst_pair_and_a_length_that_fits_every_pair():
    c = uneven((1, 2))
    assert c.message == ("M3x8 engages only 3.2mm < 4.7mm (the insert's length less 1mm, aicad's judgment: its thread "
                         "runs its whole length); M3x10 engages 5.2mm to 6.2mm in the 6.7mm insert hole (worst: "
                         "stack.lid.screws[1] into stack.base.inserts hole 1 at (10mm, 0mm))")


def test_a_stack_too_uneven_for_one_length_says_so():
    c = uneven((1, 4))
    assert ("no one length fits every pair, since their grips differ by 3.0mm, more than the 2mm the hole allows; make "
            "the stacks even (worst: ") in c.message


def test_pattern_instances_holes_are_a_direct_childs():
    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 3 * mm)
            self.screws = Holes(COUNTERSUNK, at=POINTS).through(self.plate.top)

    class Row(Assembly):
        def build(self):
            self.bases = Base().at_each([Pose(0 * mm, 0 * mm, 0 * mm), Pose(100 * mm, 0 * mm, 0 * mm)])
            self.lids = Lid().at_each([Pose(0 * mm, 0 * mm, 20 * mm), Pose(100 * mm, 0 * mm, 20 * mm)])

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.lids[1].screws, into=self.bases[1].inserts)
            yield screw_fits(M3_FLAT, 8 * mm, through=self.lids.prototype.screws, into=self.bases[0].inserts)

    first, second = [c for c in build(Row()).checks if c.name.startswith("screw_fits")]
    assert first.passed
    assert second.code == "encapsulation" and second.message == (
        "screw_fits(M3x8): the through hole lid.screws is row.lids's prototype's, which is never placed: pass a "
        "placed instance's holes, as self.lids[0].screws (one screw_fits per instance) (aicad help addressing)")


# --- L1 final fixes: no stock length in the fitting range names the nearest stock lengths (after-probe point 10) ---


def board_on_posts(length, pilot_depth=4.2 * mm, at=((-10 * mm, 0 * mm),)):
    """A 1.6mm board with M2 clearance holes on a base with M2 pilots `pilot_depth` deep: an M2 needs 4mm to
    4.2mm past the board, so 5.6mm to 5.8mm long, and no stock length is."""
    from aicad import M2

    class Base(Part):
        process = "fdm"

        def build(self):
            self.block = Box(40 * mm, 20 * mm, 10 * mm)
            self.pilots = Holes(hole.pilot(M2, kind="forming"), pilot_depth, at=list(at)).through(self.block.top)

    class Board(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 1.6 * mm)
            self.screws = Holes(hole.clearance(M2), at=list(at)).through(self.plate.top)

    class Gadget(Assembly):
        def build(self):
            self.base = Base()
            self.board = Board().at(0 * mm, 0 * mm, 10 * mm)

        def checks(self):
            yield screw_fits(M2, length, through=self.board.screws, into=self.base.pilots)

    return result_of(Gadget())


def test_no_stock_length_in_the_range_names_the_nearest_two_and_what_each_lacks_or_exceeds():
    c = board_on_posts(5 * mm)
    assert not c.passed
    assert c.message == ("M2x5 engages only 3.4mm < 4mm (EJOT: 2·d in plastic); no stock length fits: M2x5 engages "
                         "3.4mm < 4mm; M2x6 bottoms out 0.2mm in gadget.base.pilots — deepen the pilot 0.2mm or "
                         "raise the post")
    c = board_on_posts(6 * mm)
    assert c.message == ("M2x6 engages 4.4mm, deeper than the 4.2mm pilot hole: it bottoms out; no stock length "
                         "fits: M2x5 engages 3.4mm < 4mm; M2x6 bottoms out 0.2mm in gadget.base.pilots — deepen the "
                         "pilot 0.2mm or raise the post")


def test_a_range_holding_a_stock_length_still_names_it():
    c = board_on_posts(5 * mm, pilot_depth=5 * mm)
    assert c.message.endswith("; M2x6 engages 4.4mm in the 5mm pilot hole")


def test_a_screw_engaging_exactly_its_minimum_passes_saying_it_has_no_margin():
    # E1 Fix C1: the 3.5mm lid takes 0.5mm more of the M3x8: it engages 4.7mm, the insert's minimum to float noise
    c = result_of(stack(M3_FLAT, 8 * mm, thickness=3.5))
    assert c.passed and "engages 4.7mm in the 6.7mm insert hole (needs 4.7mm: exactly that, no margin)" in c.message
