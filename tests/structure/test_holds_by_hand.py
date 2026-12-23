"""`holds_ok` on single bars whose answer is known by hand: a strip with a hole of any width (#291), a round and a
square bar twisted (#308), and a bar drawn at an angle to its own axes (#304)."""
import math
import re

import pytest

from aicad import (Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Load, N, Part, Sketch, Support, build,
                   deg, holds_ok, mm)


YIELD = {"steel_s355": 355, "aluminium_6061": 276}


class Strip(Part):
    material = "steel_s355"
    hole: Length = 8 * mm

    def build(self):
        self.body = Box(200 * mm, 60 * mm, 4 * mm)
        self.bore = Holes(self.hole).through(self.body.top)
        self.port("root", self.body.left)
        self.port("tip", self.body.right)


class Rod(Part):
    material = "steel_s355"

    def build(self):
        self.body = Cylinder(5 * mm, 200 * mm)
        self.port("root", self.body.bottom)
        self.port("tip", self.body.top)


class Square(Part):
    material = "steel_s355"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 200 * mm)
        self.port("root", self.body.bottom)
        self.port("tip", self.body.top)


class Arm(Part):
    material = "aluminium_6061"
    turn: Angle = 0 * deg

    def build(self):
        self.at_frame = Datum.frame(turn=self.turn)
        self.body = Extrude(Sketch.rect(200 * mm, 20 * mm).on(self.at_frame), 5 * mm)
        self.port("root", self.body.side["-u"])
        self.port("tip", self.body.side["+u"])


def _read(part, force=(0, 0, 0), moment=(0, 0, 0)):
    """The worst stress (MPa) and the tip's deflection (mm) `holds_ok` reads on `part` held at its root."""

    class Held(Assembly):
        def build(self):
            self.bar = part

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, tuple(f * N for f in force),
                                                moment=tuple(m * N * mm for m in moment)),
                           supports=Support(self.bar.root), deflection=100 * mm)

    [check] = build(Held(), level="heavy").checks
    use = float(re.search(r"x([\d.e+-]+) of its allowable", check.message).group(1))
    sag = float(re.search(r"give ([\d.]+)mm", check.message).group(1))
    return use * YIELD[part.material] / 4, sag, check.message  # the safety factor is 4 under a sustained load


@pytest.mark.parametrize("hole", [4, 8, 14, 20, 30, 36])
def test_a_strips_hole_takes_kt_on_the_least_section_whatever_its_width(hole):
    sigma, _, said = _read(Strip(hole=hole * mm), force=(1000, 0, 0))
    assert sigma == pytest.approx(3 * 1000 / ((60 - hole) * 4), rel=0.01), said


@pytest.mark.parametrize("part, shear", [(Rod, 16 / (math.pi * 10 ** 3)), (Square, 1 / (0.208 * 10 ** 3))])
def test_a_twisted_bar_reads_its_own_sections_shear(part, shear):
    sigma, _, said = _read(part(), moment=(0, 0, 8000))
    assert sigma == pytest.approx(math.sqrt(3) * 8000 * shear, rel=0.01), said


@pytest.mark.parametrize("turn", [0, 15, 45, 60])
def test_a_bar_reads_alike_however_it_is_drawn(turn):
    sigma, sag, said = _read(Arm(turn=turn * deg), force=(0, 0, -25))
    assert sigma == pytest.approx(60, rel=0.01), said
    assert sag == pytest.approx(25 * 200 ** 3 / (3 * 69000 * 20 * 5 ** 3 / 12), rel=0.02), said
