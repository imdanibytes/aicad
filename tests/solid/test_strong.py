"""`solid.strong_ok` read from a design: its loads from the assembly's `sims()`, its parts' highest stress against beam
theory, and the stresses it must refuse to read."""
import pytest

from aicad import Assembly, Box, Datum, Holes, MPa, N, Part, Sim, State, build, given, hole, mm
from aicad.catalog import M8
from aicad.kits import solid
from aicad.kits.solid.kernel import study
from aicad.parts import Screw

LONG, WIDE, DEEP, LOAD = 80.0, 10.0, 12.0, 400.0
BEAM = 250 / (6 * LOAD * LONG / (WIDE * DEEP**2))  # steel's yield over the stress at the bar's root


class Arm(Part):
    """A bar held at its left end and pushed down at its right."""

    material = "steel"
    process = "cnc"

    def build(self):
        self.bar = Box(LONG * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Stepped(Arm):
    """The same bar with a block on it: a sharp inside corner in its stretched side."""

    def build(self):
        super().build()
        self.block = Box(20 * mm, WIDE * mm, 10 * mm).at(-20 * mm, 0 * mm, DEEP * mm)


class Rig(Assembly):
    Arm = Arm
    margin = 1.5

    def build(self):
        self.arm = self.Arm()

    def sims(self):
        yield Sim("pushed", given(self.arm.tip, force=(0 * N, 0 * N, -LOAD * N)))

    def checks(self):
        yield solid.strong_ok(self.arm, held=[self.arm.root], margin=self.margin, name="strong")


def strong(rig):
    result = build(rig, level="heavy", only=["strong"])
    assert len(result.checks) == 1, result.diagnostics
    return result.checks[0]


def test_a_bent_bar_reads_as_beam_theory_and_is_held_to_its_yield():
    check = strong(Rig())
    assert check.passed, check.message
    assert check.measured == pytest.approx(BEAM, rel=0.05)  # read a little way off the edge that is held
    tight = type("Rig", (Rig,), {"margin": 1.05 * check.measured})
    assert strong(tight()).code == "over-stressed"


def test_a_sharp_corner_that_would_decide_it_is_not_read():
    check = strong(type("Rig", (Rig,), {"Arm": Stepped, "margin": 0.95 * BEAM})())
    assert check.code == "stress-unresolved" and "sharp inside corner" in check.message


class Shaken(Rig):
    """The bar pushed down and up by the same: its stress swings by all of it either way, about nothing."""

    endurance = 200

    def sims(self):
        yield Sim("shaken", states=[State(way, given(self.arm.tip, force=(0 * N, 0 * N, by * LOAD * N)))
                                    for way, by in (("down", -1), ("up", 1))])

    def checks(self):
        yield solid.strong_ok(self.arm, held=[self.arm.root], margin=1.2, endurance=self.endurance * MPa, name="strong")


def test_a_swing_between_two_states_is_held_to_what_the_part_bears_endlessly():
    check = strong(Shaken())
    assert check.passed and check.measured == pytest.approx(BEAM * 200 / 250, rel=0.05), check.message
    check = strong(type("Rig", (Shaken,), {"endurance": 120})())
    assert check.code == "over-stressed" and "endlessly" in check.message


PULL = 5000.0


class Base(Part):
    material = "steel"
    process = "cnc"

    def build(self):
        self.block = Box(24 * mm, 24 * mm, 16 * mm)
        self.port("foot", self.block.bottom)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 16 * mm), normal="+z")
        self.tap = Holes(hole.tapped(M8, thread_length=13 * mm), depth=15 * mm).through(self.top)


class Lid(Part):
    material = "steel"
    process = "cnc"

    def build(self):
        self.plate = Box(24 * mm, 24 * mm, 8 * mm).at(0 * mm, 0 * mm, 16 * mm)
        self.port("face", self.plate.top)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 24 * mm), normal="+z")
        self.hole = Holes(hole.clearance(M8)).through(self.top)


class Bolted(Assembly):
    """A lid screwed down on a block and pulled off it with less than the screw's clamp."""

    preload = 8000 * N

    def build(self):
        self.base = Base()
        self.lid = Lid()
        self.screw = Screw("ISO 4017 M8", length=20 * mm).at(0 * mm, 0 * mm, 24 * mm, axis="-z")

    def sims(self):
        yield Sim("pulled", given(self.lid.face, force=(0 * N, 0 * N, PULL * N)))

    def checks(self):
        yield solid.strong_ok(self.base, self.lid, self.screw, held=[self.base.foot], preload=self.preload,
                              margin=1.2, name="strong")


@pytest.mark.slow
def test_a_lid_pulled_with_less_than_its_screw_s_clamp_stays_down_and_the_screw_feels_a_part_of_it(monkeypatch):
    monkeypatch.setattr(study, "MESHES", 1)  # the pulls settle on any mesh; the peaks are not what is asked
    check = strong(Bolted())
    pulls = {i.name: i.value for i in check.inputs if i.name.startswith("screws' pull")}
    clamp, pulled = (float(v.removesuffix("kN")) for v in pulls.values())
    assert clamp == pytest.approx(8.0, abs=0.13)  # CLAMPED, and the tenth it is written to
    assert clamp < pulled < clamp + 0.5 * PULL / 1000  # the plates, stiffer than the screw, give up the rest
    assert check.passed, check.message


def test_screws_that_join_the_parts_need_their_clamp_said():
    result = build(type("Rig", (Bolted,), {"preload": None})(), level="heavy", only=["strong"])
    assert "preload=" in str(result.checks[0].message if result.checks else result.diagnostics)
