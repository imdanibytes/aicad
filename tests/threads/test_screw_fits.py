"""screw_fits into a modelled tapped hole made from a ThreadSpec (G2a Task 5, from Task 4's review): the hole's item is
the `ThreadSpec`, not a catalog `Bolt`. One of the screw's thread is read as a tapped hole always was; one of another
pitch, a left hand or a trapezoidal thread is refused at the line (`bad-check-args`): the screw would not go in."""
from aicad import M6_FLAT, Assembly, Box, Holes, Part, build, hole, mm, screw_fits, thread


def stack(t, length=12 * mm):
    """A printed block tapped `t` through its 12mm, under a 5mm lid countersunk for an M6 flat head."""

    class Block(Part):
        process = "fdm"

        def build(self):
            self.block = Box(30 * mm, 30 * mm, 12 * mm)
            self.tapped = Holes(hole.tapped(t)).through(self.block.top)

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 5 * mm)
            self.screws = Holes(hole.clearance(M6_FLAT, seat="countersink")).through(self.plate.top)

    class Stack(Assembly):
        def build(self):
            self.base = Block()
            self.lid = Lid().at(0 * mm, 0 * mm, 12 * mm)

        def checks(self):
            yield screw_fits(M6_FLAT, length, through=self.lid.screws, into=self.base.tapped)

    return Stack()


def _check(result):
    [c] = [c for c in result.checks if c.name.startswith("screw_fits") or c.name == "checks"]
    return c


def test_a_screw_fits_a_tapped_hole_of_its_thread():
    c = _check(build(stack(thread.metric("M6"))))
    assert c.passed, c.message
    assert c.message == "M6x12 engages 7.2mm in the tapped hole (needs 6mm), coaxial within 0.00mm"


def test_a_tapped_hole_of_another_pitch_is_refused_at_the_line():
    c = _check(build(stack(thread.metric("M6x0.75"))))
    assert c.status == "fail" and c.code == "bad-check-args"
    assert c.message == ("screw_fits: the into hole is tapped M6x0.75, but M6_FLAT's thread is M6x1: tap it "
                         "hole.tapped(M6_FLAT), or thread.metric(\"M6\")")
    assert c.source.endswith("test_screw_fits.py:30")


def test_a_left_hand_or_trapezoidal_tapped_hole_is_refused():
    """Called as an assembly's checks() would (the declaration needs no build)."""
    import pytest

    from aicad.core.graph import ModelError

    lid = Holes(hole.clearance(M6_FLAT, seat="countersink"))
    for t, shown in ((thread.metric("M6", hand="left"), "M6x1 LH"), (thread.trapezoidal("Tr6x1"), "Tr6x1")):
        with pytest.raises(ModelError) as err:
            screw_fits(M6_FLAT, 12 * mm, through=lid, into=Holes(hole.tapped(t)))
        assert err.value.code == "bad-check-args"
        assert str(err.value).startswith(f"screw_fits: the into hole is tapped {shown}, but M6_FLAT's thread is M6x1")
