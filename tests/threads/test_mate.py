"""threads_mate (G2a Task 5, spec §2.3): the screw's Thread and the nut's tapped hole coaxial within 0.05mm and of
one thread, engaged at least 0.8·d, and clear over a window of at least 20deg of a turn of the screw, the 36 phases
searched by rigid rotations of the evaluated solids. At [fits] thread 0.2mm the M10 pair mates; at 0 it does not."""
import pytest

from aicad import Assembly, Length, build, deg, mm, thread, threads_mate
from aicad.core.graph import ModelError
from aicad.profile import Profile
from tests.threads.parts import Nut, Screw


class Clamp(Assembly):
    """An M10 screw through a printed nut: its head z -2 to 3, its thread 3 to 18; the nut 5 to 13.4."""

    nut_at: Length = 5 * mm
    nut_off: Length = 0 * mm

    def build(self):
        self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
        self.nut = Nut().at(self.nut_off, 0 * mm, self.nut_at)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


def _check(result):
    [check] = [c for c in result.checks if c.name.startswith("threads_mate")]
    return check


def test_the_m10_pair_mates_at_0_2mm():
    """Spec §7.3: a window of at least 20deg at 0.2mm (planning measured 100deg)."""
    check = _check(build(Clamp(), Profile(process="fdm")))
    assert check.status == "pass", check.message
    assert check.name == "threads_mate(screw.thread, nut.tapped)"
    assert "M10x1.5: coaxial within 0.00mm, engaged 8.4mm (>= 8mm, 0.8·d, typical)" in check.message
    window = check.measured.value
    assert window >= 20 and window <= 120


def test_at_zero_clearance_there_is_no_window():
    """Spec §7.3: it fails at 0, naming the clearance to add."""
    check = _check(build(Clamp(), Profile(process="fdm", thread_clearance=0 * mm)))
    assert check.status == "fail" and check.code == "threads-interfere"
    assert "no zero-overlap window of 20deg in a turn of the screw: clear over 0deg (0 of 36 phases)" in check.message
    assert "add about 0.06mm a side of clearance ([fits] thread, 0mm a side now; 0.2mm suits FDM)" in check.message
    # where the screw meets the nut, in the clamp's frame, on the face holding it (L1's face_at)
    assert "overlapping at every phase, at 0deg meeting the nut at (" in check.message
    assert check.message.split(" on ", 1)[1].startswith("clamp.nut.tapped.")


def test_off_axis_fails_naming_how_far():
    check = _check(build(Clamp(nut_off=0.3 * mm), Profile(process="fdm")))
    assert check.status == "fail" and "0.30mm off the screw's axis (at most 0.05mm)" in check.message


def test_too_little_engagement_fails():
    check = _check(build(Clamp(nut_at=12 * mm), Profile(process="fdm")))  # the nut 12 to 20.4: 6mm of thread in it
    assert check.status == "fail"
    assert "engages 6.0mm of the nut, under 8mm (0.8·d, typical for a printed nut)" in check.message


def test_another_thread_fails_by_name():
    class Other(Clamp):
        def checks(self):
            yield threads_mate(self.screw.thread, self.nut.tapped)

    class M8Nut(Nut):
        def build(self):
            from aicad import Extrude, Holes, Sketch, hole

            self.body = Extrude(Sketch.polygon(6, across_flats=16 * mm), self.thickness)
            self.tapped = Holes(hole.tapped(thread.metric("M8"))).through(self.body.end)

    class Mixed(Other):
        def build(self):
            self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
            self.nut = M8Nut().at(0 * mm, 0 * mm, 5 * mm)

    check = _check(build(Mixed(), Profile(process="fdm")))
    assert check.status == "fail" and "the screw is M10x1.5 and the nut M8x1.25" in check.message


def test_its_arguments_are_checked_at_the_line():
    class Bad(Clamp):
        def checks(self):
            yield threads_mate(self.nut.tapped, self.screw.thread)

    result = build(Bad(), Profile(process="fdm"))
    [check] = [c for c in result.checks if c.status == "fail"]
    assert check.code == "bad-check-args" and "a Thread feature of a child part, like self.screw.thread" in check.message


def test_a_cosmetic_tapped_hole_has_no_thread_to_mate():
    class Machined(Nut):
        process = "cnc"

    class Cosmetic(Clamp):
        def build(self):
            self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
            self.nut = Machined().at(0 * mm, 0 * mm, 5 * mm)

    check = _check(build(Cosmetic(), Profile(process="fdm")))
    assert check.status == "fail"
    assert "cosmetic tapped hole on a cnc part" in check.message and "hole.tapped(..., modelled=True)" in check.message


def test_the_longest_clear_run_wraps_round_the_turn():
    from aicad.kernel.thread_checks import _runs

    flags = [True, True, False, False, False, True]
    assert _runs(flags, True) == (3, 0)  # 5, 0, 1: its middle at 0
    assert _runs(flags, False) == (3, 3)
    assert _runs([False] * 4, True) == (0, 0) and _runs([False] * 4, False) == (4, 0)
