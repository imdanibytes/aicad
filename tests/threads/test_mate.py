"""threads_mate (G2a Task 5, spec §2.3): the screw's Thread and the nut's tapped hole coaxial within 0.05mm and of
one thread, engaged at least 0.8·d, and clear over a window of at least 20deg of a turn of the screw, the 36 phases
searched by rigid rotations of the evaluated solids. At [fits] thread 0.2mm the M10 pair mates; at 0 it does not."""
import pytest

from aicad import (Angle, Assembly, Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, build, deg, hole, mm,
                   no_interference, thread, threads_mate)
from aicad.core.graph import ModelError
from aicad.profile import Profile
from tests.threads.parts import M10, Nut, Screw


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
    assert check.status == "fail" and check.code == "threads-misfit"
    assert "0.30mm off the screw's axis (at most 0.05mm)" in check.message


def test_too_little_engagement_fails():
    check = _check(build(Clamp(nut_at=12 * mm), Profile(process="fdm")))  # the nut 12 to 20.4: 6mm of thread in it
    assert check.status == "fail" and check.code == "threads-misfit"
    assert "engages 6.0mm of the nut, under 8mm (0.8·d, typical for a printed nut)" in check.message


def test_another_thread_fails_by_name():
    class M8Nut(Nut):
        def build(self):
            from aicad import Extrude, Holes, Sketch, hole

            self.body = Extrude(Sketch.polygon(6, across_flats=16 * mm), self.thickness)
            self.tapped = Holes(hole.tapped(thread.metric("M8"))).through(self.body.end)

    class Mixed(Clamp):
        def build(self):
            self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm)
            self.nut = M8Nut().at(0 * mm, 0 * mm, 5 * mm)

    check = _check(build(Mixed(), Profile(process="fdm")))
    assert check.status == "fail" and check.code == "threads-misfit"
    assert "the screw is M10x1.5 and the nut M8x1.25" in check.message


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
    from aicad.thread.kernel.thread_checks import _runs

    flags = [True, True, False, False, False, True]
    assert _runs(flags, True) == (3, 0)  # 5, 0, 1: its middle at 0
    assert _runs(flags, False) == (3, 3)
    assert _runs([False] * 4, True) == (0, 0) and _runs([False] * 4, False) == (4, 0)


# --- fix round 1 (Task 5 review): the whole screw in the nut, radial engagement, machined pairs, the span ---------


class Bolt(Part):
    """An M10 bolt: a head (z 0 to 5), a 6mm plain shank of the major diameter, then 15mm of thread."""

    process = "fdm"

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm)
        self.shank = Cylinder(5 * mm, 6 * mm).on(self.head.top)
        self.thread = Thread(M10, 15 * mm).on(self.shank.top)


class ThickNut(Nut):
    thickness: Length = 12 * mm


class Shanked(Clamp):
    """The bolt's shank z 3 to 9, its thread 9 to 24; a 12mm nut 5 to 17: 4mm of it over the shank, 8mm threaded."""

    def build(self):
        self.screw = Bolt().at(0 * mm, 0 * mm, -2 * mm)
        self.nut = ThickNut().at(0 * mm, 0 * mm, 5 * mm)


def test_a_plain_shank_in_the_nut_fails_naming_it():
    check = _check(build(Shanked(), Profile(process="fdm")))
    assert check.status == "fail" and check.code == "threads-interfere", check.message
    assert check.message.split(" meets the nut")[0].endswith("shanked.screw.shank.side")
    assert "not its thread" in check.message and "move the nut onto the thread" in check.message
    assert "add about" not in check.message


def test_too_much_clearance_leaves_the_threads_unengaged():
    """[fits] thread 0.5mm: the screw's crest (R - 0.5) inside the nut's bore (R - h + 0.5): no thread holds, and no
    turn finds them touching (the search would read 360deg clear)."""
    check = _check(build(Clamp(), Profile(process="fdm", thread_clearance=0.5 * mm)))
    assert check.status == "fail" and check.code == "threads-misfit"
    assert ("the threads don't engage: the screw's crest radius 4.5mm is inside the nut's bore radius 4.69mm: "
            "reduce [fits] thread to at most 0.3mm a side (0.5mm now)") in check.message


class Across13(Nut):
    """An M10 nut 13mm across flats: its walls (1.3mm at the flats) inside the countersinks' mouth."""

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=13 * mm), self.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)


class Turned(Clamp):
    def build(self):
        self.screw = Screw().at(0 * mm, 0 * mm, -2 * mm, turn=137 * deg)
        self.nut = Across13().at(0 * mm, 0 * mm, 5 * mm)


def test_the_suggested_clearance_passes_whatever_the_screws_phase_in_a_slim_nut():
    """At 0 the check says add about 0.06mm a side; at 0.06mm it passes (a 30deg window: the clamp's unturned, Task 5
    review), the screw turned 137deg as assembled, in a 13mm nut whose engagement is read along the axis, not by a
    ray beside the hole."""
    check = _check(build(Turned(), Profile(process="fdm", thread_clearance=0.06 * mm)))
    assert check.status == "pass", check.message
    assert "engaged 8.4mm" in check.message and check.measured.value in (20, 30)  # 33deg of play, sampled per 10


M10_LH, TR10 = thread.metric("M10", hand="left"), thread.trapezoidal("Tr10x2")


def _screw(t, process="fdm"):
    class S(Screw):
        def build(self):
            self.head = Cylinder(8 * mm, 5 * mm)
            self.thread = Thread(t, self.length).on(self.head.top)

    S.process = process
    return S


def _nut(t, process="fdm", modelled=None):
    class N(Nut):
        def build(self):
            self.body = Extrude(Sketch.polygon(6, across_flats=16 * mm), self.thickness)
            self.tapped = Holes(hole.tapped(t, modelled=modelled)).through(self.body.end)

    N.process = process
    return N


class Hands(Assembly):
    """A left-hand M10 pair and a Tr10x2 pair, side by side."""

    def build(self):
        self.lh_screw = _screw(M10_LH)().at(0 * mm, 0 * mm, -2 * mm)
        self.lh_nut = _nut(M10_LH)().at(0 * mm, 0 * mm, 5 * mm)
        self.tr_screw = _screw(TR10)().at(40 * mm, 0 * mm, -2 * mm)
        self.tr_nut = _nut(TR10)().at(40 * mm, 0 * mm, 5 * mm)

    def checks(self):
        yield threads_mate(self.lh_screw.thread, self.lh_nut.tapped)
        yield threads_mate(self.tr_screw.thread, self.tr_nut.tapped)


def test_left_hand_and_trapezoidal_pairs_mate():
    """At 0.2mm: the left hand as the right (100deg); Tr10x2 narrower, its 15deg flanks taking a third of the axial
    play (30deg)."""
    result = build(Hands(), Profile(process="fdm"))
    lh, tr = (c for c in result.checks if c.name.startswith("threads_mate"))
    assert lh.status == "pass" and lh.measured.value == 100, lh.message
    assert tr.status == "pass" and tr.measured.value == 30, tr.message


class Machined(Assembly):
    """Two modelled pairs with a machined nut: a machined screw (both basic profiles), and a printed one."""

    def build(self):
        self.cnc_screw = _screw(M10, "cnc")().at(0 * mm, 0 * mm, -2 * mm)
        self.cnc_nut = _nut(M10, "cnc", modelled=True)().at(0 * mm, 0 * mm, 5 * mm)
        self.fdm_screw = Screw().at(40 * mm, 0 * mm, -2 * mm)
        self.fdm_nut = _nut(M10, "cnc", modelled=True)().at(40 * mm, 0 * mm, 5 * mm)

    def checks(self):
        yield threads_mate(self.cnc_screw.thread, self.cnc_nut.tapped)
        yield threads_mate(self.fdm_screw.thread, self.fdm_nut.tapped)


@pytest.fixture(scope="module")
def machined():
    result = build(Machined(), Profile(process="fdm", thread_clearance=0.05 * mm))
    return {c.name: c for c in result.checks if c.name.startswith("threads_mate")}


def test_a_machined_pair_mates_by_class_never_by_fits_thread(machined):
    """The vise's gap: two basic profiles always touch, so a machined pair is checked by class (6g/6H), not by a turn."""
    check = machined["threads_mate(cnc_screw.thread, cnc_nut.tapped)"]
    assert check.status == "pass", check.message
    assert "machined, mating by class 6g/6H" in check.message and "[fits] thread" not in check.message
    assert "the least clearance 32µm on the pitch diameter" in check.message  # ISO 965-1: 15 + 11·1.5


def test_a_machined_screw_mates_a_cosmetic_nut_by_class():
    """A machined nut is drawn cosmetic (its tap drill): it mates by class as a modelled one does."""
    class Pair(Clamp):
        def build(self):
            self.screw = _screw(M10, "cnc")().at(0 * mm, 0 * mm, -2 * mm)
            self.nut = _nut(M10, "cnc")().at(0 * mm, 0 * mm, self.nut_at)

    check = _check(build(Pair(), Profile(process="fdm")))
    assert check.status == "pass" and "by class 6g/6H" in check.message, check.message

    check = _check(build(Pair(nut_at=12 * mm), Profile(process="fdm")))  # 6mm of thread in the nut
    assert check.status == "fail" and check.code == "threads-misfit"
    assert "under 8mm (0.8·d, typical)" in check.message and "printed" not in check.message


def test_the_class_clearance_is_iso_965s_fundamental_deviation():
    from aicad.thread.kernel.thread_checks import class_clearance

    assert class_clearance(thread.metric("M6")) == ("6g", "6H", 0.026)  # 15 + 11·1
    s, n, c = class_clearance(thread.trapezoidal("Tr16x4"))
    assert (s, n) == ("7e", "7H") and abs(c - 0.094) < 1e-9  # 50 + 11·4


def test_a_printed_screw_in_a_machined_nut_takes_the_clearance_on_its_own_side(machined):
    """Only the printed screw is thinned: the 0.108mm of play a 20deg window needs (plus a step) all on its side."""
    check = machined["threads_mate(fdm_screw.thread, fdm_nut.tapped)"]
    assert check.status == "fail" and check.code == "threads-interfere"
    assert ("add about 0.06mm to [fits] thread (0.05mm now): it thins only the printed screw; the cnc nut takes "
            "the basic profile") in check.message


# --- G2a final fixes P2: the phase to build the screw at (the after-probe's stuck point 8) -------------------------


class PhasedScrew(Screw):
    """The FDM M10 screw, its thread turned `phase` on the head's top."""

    phase: Angle = 0 * deg

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm)
        self.thread = Thread(M10, self.length).on(self.head.top, turn=self.phase)


class Phased(Assembly):
    """The clamp, its screw's thread built at `phase`: at 180deg the pair passes threads_mate (its search turns the
    screw) but the model as built overlaps the nut (clear from about 330deg to 60deg)."""

    phase: Angle = 180 * deg

    def build(self):
        self.screw = PhasedScrew(phase=self.phase).at(0 * mm, 0 * mm, -2 * mm)
        self.nut = Nut().at(0 * mm, 0 * mm, 5 * mm)

    def checks(self):
        yield no_interference(self.screw, self.nut)
        yield threads_mate(self.screw.thread, self.nut.tapped)


def _turn_in(message: str) -> float:
    return float(message.split("Thread(...).on(face, turn=")[1].split("deg")[0])


def test_threads_mate_gives_the_turn_to_build_at_and_no_interference_names_it():
    result = build(Phased(), Profile(process="fdm"))
    checks = {c.name.split("(")[0]: c for c in result.checks}
    mate, clash = checks["threads_mate"], checks["no_interference"]
    assert mate.status == "pass", mate.message
    assert "build the screw at its middle, Thread(...).on(face, turn=" in mate.message and "(now 180deg)" in \
        mate.message, mate.message
    turn = _turn_in(mate.message)
    assert clash.status == "fail", clash.message
    assert "threads_mate(screw.thread, nut.tapped) passes" in clash.message, clash.message
    assert f"Thread(...).on(face, turn={turn:g}deg)" in clash.message, clash.message
    again = build(Phased(phase=turn * deg), Profile(process="fdm"))
    assert all(c.status == "pass" for c in again.checks if c.name.startswith(("no_interference", "threads_mate"))), \
        [c.message for c in again.checks]
    assert "(now 0deg)" in _check(build(Clamp(), Profile(process="fdm"))).message
