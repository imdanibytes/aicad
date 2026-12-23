"""screw_fits pairs before it counts (W1, relations spec §5.2, #64.5): each through hole pairs with its coaxial into
hole and the into holes with no screw are left, so a bracket screwed to one of a block's four taps passes; a through
hole with no coaxial into hole fails, naming it."""
from aicad import M6, UNC1_4_20, Assembly, Box, Holes, Part, build, fastener, hole, mm, screw_fits, thread, xyz

XS = (-15, -5, 5, 15)


class Block(Part):
    """A 40 x 20 x 20mm steel block, four M6 holes tapped 12mm deep in its top at x = -15, -5, 5, 15."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 20 * mm)
        self.taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=x * mm, y=0 * mm) for x in XS]).through(self.body.top)


def tab(xs):
    class Tab(Part):
        """A 30 x 12 x 6mm plate, an M6 clearance hole at each of `xs`."""

        process = "cnc"
        material = "steel"

        def build(self):
            self.plate = Box(30 * mm, 12 * mm, 6 * mm)
            self.screws = Holes(hole.clearance(M6), at=[xyz(x=x * mm, y=0 * mm) for x in xs]).through(
                self.plate.top)

    return Tab()


def check(xs, at: float):
    class Stack(Assembly):
        def build(self):
            self.block = Block()
            self.tab = tab(xs).at(at * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield screw_fits(M6, 16 * mm, through=self.tab.screws, into=self.block.taps)

    [c] = [c for c in build(Stack()).checks if c.name.startswith("screw_fits")]
    return c


def _joint(screw, tapped, seat=None, seated_for=None):
    class Low(Part):
        process, material = "cnc", "steel"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.taps = Holes(hole.tapped(tapped), 15 * mm).through(self.body.top)

    class Lid(Part):
        process, material = "cnc", "steel"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.screws = Holes(hole.clearance(seated_for or screw, **({"seat": seat} if seat else {}))).through(
                self.plate.top)

    class Joint(Assembly):
        def build(self):
            self.low, self.lid = Low(), Lid().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield screw_fits(screw, 20 * mm, through=self.lid.screws, into=self.low.taps)

    [c] = [c for c in build(Joint()).checks if c.name.startswith("screw_fits") or c.name == "checks"]
    return c


def test_a_head_no_seat_is_made_for_is_a_failed_check_not_a_crash():
    """#124: a button head over a counterbore looked its seat up in a table that has none."""
    c = _joint(fastener.screw("ISO 7380-1 M6"), M6, seat="counterbore", seated_for=M6)
    assert c.status == "fail" and c.code == "bad-check-args"
    assert "its head on the face" in c.message, c.message


def test_an_inch_screw_fits_the_unified_thread_of_its_size_and_no_other_pitch():
    assert _joint(UNC1_4_20, thread.unified("1/4-20")).passed
    c = _joint(UNC1_4_20, thread.unified("1/4-28"))
    assert not c.passed and 'thread.unified("1/4-20")' in c.message, c.message


def test_one_through_hole_into_one_of_four_taps_passes():
    c = check([0], 5)
    assert c.passed, c.message
    assert c.message.startswith("M6x16 engages 10.0mm in the 12mm tapped hole"), c.message


def test_a_through_hole_with_no_coaxial_into_hole_fails_naming_it():
    c = check([-5, 7], 10)  # x 5 over a tap, x 17 over none
    assert not c.passed
    assert c.message.startswith("stack.tab.screws hole 1 at xyz(x=7mm, y=0mm) has no into hole on its axis among the "
                                "4 into holes of stack.block.taps: a screw there has nothing to go into; the nearest, "
                                "stack.block.taps hole 3 at xyz(x=15mm, y=0mm), lies 2.00mm off its axis"), c.message
