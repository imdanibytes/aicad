"""W1 review fixes in the cable's body (W1 spec §5).

- A straight cable whose span is not along an axis drew acos noise as two 1e-6mm arcs, whose pipes OpenCascade
  swept invalid and a third short (OCCT-051), and the volume guard refused a valid model naming OCCT-049 (Task 4
  review I1): the path is straight, and a piece under `DRAW_TOL` is left out of the body; the guard stays.
- A cable whose free spans are all under the drawing floor (its ends at its chain's mouths) crashed `turns` with a
  raw `min()` error (Task 1 review I3): it has nothing to meet.
- A drag chain of your own whose inside is not under its outside is refused (Task 4 review I2): its open channel
  is built from both.
"""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, evaluate, mm
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.kits.cnc import DragChain
from aicad.kits.wiring.cable_catalogue import CABLES, CableSpec
from aicad.parts.bought import PartError
from aicad.kits.cnc.chain_data import ChainSpec
from aicad.kits.wiring.cables import Cable

U = (0.6639146003258036, 0.7470264646718456, 0.03418866119215739)
LENGTH = 252.76319267505107
LAPP_LIKE = CableSpec("MY_CABLE", od=9.1 * mm, cores=4, k_moving=7.5, k_fixed=7.5, source="mine")  # R68.25


def _run(u, length, spec, offset=(0.0, 0.0, 0.0)):
    class End(Part):
        process = "none"
        material = "aluminium_6061"
        n = u

        def build(self):
            self.body = Box(4 * mm, 4 * mm, 4 * mm).at(0 * mm, 0 * mm, -20 * mm)
            self.end_frame = Datum.frame(normal=self.n)
            self.port("end", self.end_frame)

    class Back(End):
        n = tuple(-c for c in u)

    class Run(Assembly):
        def build(self):
            self.a = End()
            self.b = Back().at(*((length * c + o) * mm for c, o in zip(u, offset)))
            self.cable = Cable(spec, ends=(self.a.end, self.b.end))

    return Run()


@pytest.mark.parametrize("u, length, spec, offset", [
    (U, LENGTH, LAPP_LIKE, (0.0, 0.0, 0.0)),  # the review's diagonal: "swept d.cable's span0 short (30% ...)"
    ((1.0, 0.0, 0.0), 200.0, CABLES["CF9_4X05"], (0.0, 1e-5, 0.0)),  # 4.9e-8rad turns: straight
    ((1.0, 0.0, 0.0), 200.0, CABLES["CF9_4X05"], (0.0, 1e-4, 0.0)),  # 1.4e-5mm arcs, real: under the floor
])
def test_a_straight_cable_builds_whole(u, length, spec, offset):
    part = _run(u, length, spec, offset)
    result = build(part)
    assert not [d.message for d in result.diagnostics if d.level == "error"]
    r = spec.od.value / 2
    body = evaluate(part).children["cable"].shape
    assert volume(body) == pytest.approx(math.pi * r * r * math.hypot(length, *offset[1:]), rel=1e-3)


LIFT = 20 * mm


class Base(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 200 * mm, 20 * mm)
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, LIFT + 9.65 * mm), normal="+x")  # the fixed bracket's mouth
        self.port("end", self.end_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)
        self.join_frame = Datum.frame(at=(0 * mm, 0 * mm, -94.35 * mm), normal="+x")  # the moving bracket's mouth
        self.port("join", self.join_frame)


class Post(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 60 * mm)


class Mouths(Assembly):
    """The junction at the moving bracket's mouth and the terminal at the fixed one's: every free span a point."""

    def build(self):
        self.base = Base()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 200 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.post = Post().at(-160 * mm, 200 * mm, LIFT)
        self.cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.base.end), via=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_cable_with_no_free_piece_sweeps_clear():
    [c] = [c for c in build(Mouths()).checks if c.name.startswith("turns")]
    assert c.passed and "failed to measure" not in c.message, c.message


@pytest.mark.parametrize("inner_h, inner_w, outer_h, outer_w, axis", [
    (19.3, 28.2, 19.3, 28.2, "h"),  # inner == outer: own_density's ZeroDivisionError
    (19.3, 28.2, 15, 20, "h"),  # inner > outer: an inside-out section
    (19.3, 20, 19.3, 28.2, "h"),  # inner_h == outer_h: no web
    (15, 28.2, 19.3, 28.2, "w"),  # inner_w == outer_w: no side plates
    (0, 20, 19.3, 28.2, "h"),
])
def test_a_chain_of_your_own_with_no_walls_is_refused(inner_h, inner_w, outer_h, outer_w, axis):
    """Task 4 review I2: the open channel is built from the inside and outside sizes; nothing checked them."""
    spec = ChainSpec("MINE", inner_h * mm, inner_w * mm, outer_h * mm, outer_w * mm, 38 * mm, 95 * mm, 110 * mm,
                     20 * mm, 160 * mm)
    with pytest.raises(PartError) as err:
        DragChain(spec=spec, stroke=300 * mm)
    # merged with the data fix's one check (`frame._section_fits`): height read first, its words
    assert err.value.code == "bad-part" and f"its ChainSpec MINE's inner_{axis} " in err.value.message
    assert "is its inside" in err.value.message
    assert "IGUS_08_20_R38, inner 15 x 20mm, outer 19.3 x 28.2mm" in err.value.message


def test_a_chain_of_your_own_with_walls_builds():
    spec = ChainSpec("MINE", 15 * mm, 20 * mm, 19.3 * mm, 28.2 * mm, 38 * mm, 95 * mm, 110 * mm, 20 * mm, 160 * mm)
    assert build(DragChain(spec=spec, stroke=300 * mm)).ok
