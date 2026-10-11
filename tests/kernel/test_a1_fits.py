"""Interference and fit through exports (A1 spec §4): screw_fits on an exported part's holes, gap on its ports,
threads_mate on its thread and tapped hole, each measured where the sub-assembly places it (turned too), and
reading as the same check inside the sub-assembly does."""
from aicad import M3_FLAT, Assembly, Box, Part, build, deg, fits, gap, mm, no_interference, screw_fits, threads_mate
from aicad.profile import Profile
from tests.holes.test_screw_fits import stack
from tests.threads.test_mate import Clamp


STACK = type(stack(M3_FLAT, 8 * mm))  # the M3x8 flat head in its insert, as tests/holes/test_screw_fits.py builds it


def _exporting(cls, *names):
    """An assembly of class `cls` that exports its children `names`."""
    class Exporting(cls):
        def build(self):
            super().build()
            for name in names:
                self.port(name, getattr(self, name))

    return Exporting()


def test_screw_fits_through_an_exported_lid_reads_as_inside_its_stack():
    class Outer(Assembly):
        def build(self):
            self.inner = _exporting(STACK, "lid", "base").at(50 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lid.screws, into=self.inner.base.inserts)

    checks = build(Outer()).checks
    [mine] = [c for c in checks if c.path == "outer" and c.name.startswith("screw_fits")]
    [theirs] = [c for c in checks if c.path == "outer.inner" and c.name.startswith("screw_fits")]
    assert mine.passed and mine.message == theirs.message, mine.message
    assert mine.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


class Slab(Part):
    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4 * mm)
        self.port("top", self.plate.top)
        self.port("bottom", self.plate.bottom)


class Shelf(Assembly):
    """Two slabs 6mm apart (z 0 to 4, 10 to 14), both exported."""

    def build(self):
        self.low = Slab()
        self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)
        self.port("low", self.low)
        self.port("high", self.high)


def test_gap_between_an_exported_parts_ports():
    class Outer(Assembly):
        def build(self):
            self.shelf = Shelf().at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)

        def checks(self):
            yield gap(self.shelf.low.top, self.shelf.high.bottom, at_least=5 * mm, at_most=7 * mm)

    [c] = [c for c in build(Outer()).checks if c.name.startswith("gap")]
    assert c.passed and c.measured.value == 6.0 and c.name == "gap(shelf.low.top, shelf.high.bottom)", c.name


def test_threads_mate_through_an_exported_screw_and_nut():
    class Outer(Assembly):
        def build(self):
            self.clamp = _exporting(Clamp, "screw", "nut").at(20 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield threads_mate(self.clamp.screw.thread, self.clamp.nut.tapped)

    [c] = [c for c in build(Outer(), Profile(process="fdm")).checks
           if c.path == "outer" and c.name.startswith("threads_mate")]
    assert c.status == "pass" and c.name == "threads_mate(clamp.screw.thread, clamp.nut.tapped)", c.message
    assert "M10x1.5: coaxial within 0.00mm, engaged 8.4mm" in c.message


class Case(Part):
    """A part with a child board, checking the board against itself."""

    def build(self):
        self.shell = Box(40 * mm, 40 * mm, 10 * mm)
        self.board = Slab().at(0 * mm, 0 * mm, 20 * mm)

    def checks(self):
        yield no_interference(self.board, self)
        yield fits(self.board, self)


def test_a_part_naming_itself_in_a_check_reads_its_own_name_below_the_root():
    """A1 batch (T2-I1): a non-root part's self-reference keeps its name, as at the root."""

    class Shelf2(Assembly):
        def build(self):
            self.case = Case()

    for top, path in ((Case(), "case"), (Shelf2(), "shelf2.case")):
        names = sorted(c.name for c in build(top).checks if c.path == path)
        assert names == ["fits(board, case)", "no_interference(board, case)"], names
