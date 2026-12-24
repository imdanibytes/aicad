"""R1 batch 9 (W1 feasibility §1, latent G2b/A1 bugs): a belt clamped through a forwarded port (a sub-assembly
re-exporting its carriage's clamp) was keyed by the port's owner, the forwarding assembly, which no step moves: the
band never followed its slide, nor was it counted as moving. A frame port on an assembly itself moved with
`Slide.to()` but not with turns' grid steps (150mm off in the probe). Both now move as the part or assembly holding
them does, in a stroke and in a grid."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.checks import Shift
from aicad.kits.mech.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _motion_trsf
from aicad.kits import mech
from aicad.kits.mech import Idler, Pulley
from tests.mech.test_belt_motion import PLANE, R, Carriage, LowPost


class Head(Assembly):
    """The test_belt_motion carriage inside a head that re-exports its clamps (a forwarded port each)."""

    def build(self):
        self.carriage = Carriage()
        self.port("clamp_a", self.carriage.clamp_a)
        self.port("clamp_b", self.carriage.clamp_b)


class Block(Part):
    """The carriage's block alone, no clamp frames."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)


class FrameHead(Assembly):
    """The block, its clamp frames declared on the head assembly itself (ports an assembly owns)."""

    def build(self):
        self.block = Block()
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Lever(Part):
    """A part far from the belt that a second slide moves (so turns makes a grid)."""

    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(150 * mm, 120 * mm, 0 * mm)


class Axis(Assembly):
    """test_belt_motion's axis, its carriage in a head (`head`: Head or FrameHead), the low post on the top run;
    `grid`: a second slide moving the lever, so the head's is swept as a grid."""

    head = Head
    grid = False

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carrier = self.head()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carrier.clamp_a, self.carrier.clamp_b))
        self.stop = LowPost()
        self.lever = Lever()

    def checks(self):
        slide = mech.Slide(self.carrier, along="+x", range=(0 * mm, 100 * mm), at=0 * mm)
        if self.grid:
            yield mech.turns_ok(self, [slide, mech.Slide(self.lever, along="+y", range=(0 * mm, 20 * mm), at=0 * mm)])
        else:
            yield mech.turns_ok(self, slide)


def test_a_forwarded_clamp_moves_with_the_part_that_holds_it():
    built = evaluate(Axis())
    moves = {"carrier.carriage": _motion_trsf(built, Shift((100.0, 0.0, 0.0)))}
    solved = solve_belt(built, built.part.belt, moves)
    assert [round(s.length, 6) for s in solved.path.spans] == [235.0, 300.0, 35.0]  # test_belt_motion's, moved


@pytest.mark.parametrize("head", [Head, FrameHead], ids=["forwarded", "assembly-owned"])
@pytest.mark.parametrize("grid", [False, True], ids=["stroke", "grid"])
def test_turns_re_solves_the_band_as_the_head_moves(head, grid):
    """test_belt_motion's low post: the band passes 0.3mm over it once clamp_a has passed it, re-solved at every
    step; a band left where it is built would read 0.3mm only at the start."""
    [check] = [c for c in build(type("A", (Axis,), {"head": head, "grid": grid})()).checks
               if c.name.startswith("turns")]
    assert check.status == "pass" and "belt re-solved at every step" in check.message, check.message
    assert "a.belt and a.stop" in check.message and "0.3mm" in check.message, check.message


class Wall(Part):
    """A wall across the belt's run (x=220), carried by the head: the band passes through it at every step."""

    process = "fdm"

    def build(self):
        self.body = Box(4 * mm, 10 * mm, 10 * mm).at(220 * mm, R * mm, PLANE - 5 * mm)


class WalledHead(FrameHead):
    """FrameHead with a wall inside it, set across the belt's run (the clamps' owner is the head assembly)."""

    def build(self):
        super().build()
        self.wall = Wall()


class WalledAxis(Axis):
    head = WalledHead

    def checks(self):
        slide = mech.Slide(self.carrier, along="+x", range=(0 * mm, 20 * mm), at=0 * mm)
        if self.grid:
            yield mech.turns_ok(self, [slide, mech.Slide(self.lever, along="+y", range=(0 * mm, 20 * mm), at=0 * mm)])
        else:
            yield mech.turns_ok(self, slide)


@pytest.mark.parametrize("grid", [False, True], ids=["stroke", "grid"])
def test_a_part_inside_the_assembly_holding_the_clamps_is_still_swept_against_the_belt(grid):
    """R1 batch 9 review: an assembly-owned clamp skipped every part inside that assembly from the belt's sweep, so a
    wall the head carries across the belt's run passed. Only a clamp's own part is left out (the base's reading)."""
    [check] = [c for c in build(type("A", (WalledAxis,), {"grid": grid})()).checks if c.name.startswith("turns")]
    assert check.status == "fail", check.message
    assert any(f"{x} and {y} touch or overlap" in check.message
               for x, y in (("a.carrier.wall", "a.belt"), ("a.belt", "a.carrier.wall"))), check.message
