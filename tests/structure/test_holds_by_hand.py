"""`holds_ok` on single bars whose answer is known by hand: a strip with a hole of any width (#291), a round and a
square bar twisted (#308), and a bar drawn at an angle to its own axes (#304)."""
import math
import re

import pytest

from aicad import (Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, N, Part, SignedLength, Sketch, build, deg,
                   mm)
from aicad.kits.structure import Load, Support, holds_ok
from aicad.strength.data import hole_kt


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
    """Pulled: Heywood's Kt on the net section, 2 + (1 - d/W)³, a fit of its own to the same charts. Bent out of its
    plane: Reissner's for a sheet, 1.79 where the hole is wide beside its thickness, less as it takes the width."""
    sigma, _, said = _read(Strip(hole=hole * mm), force=(1000, 0, 0))
    assert sigma == pytest.approx((2 + (1 - hole / 60) ** 3) * 1000 / ((60 - hole) * 4), rel=0.02), said


def test_a_wide_hole_in_a_bent_sheet_concentrates_less_than_in_a_pulled_one():
    pulled, bent = hole_kt(22, 50, 5)
    assert pulled == pytest.approx(2 + (1 - 22 / 50) ** 3, rel=0.02)
    assert 1.3 < bent < 1.79 and hole_kt(1, 1000, 100) == pytest.approx((3, 3), rel=0.01)
    assert hole_kt(100, 1e5, 1)[1] == pytest.approx((5 + 3 * 0.3) / (3 + 0.3), rel=0.01)  # the thin sheet's


@pytest.mark.parametrize("part, shear", [(Rod, 16 / (math.pi * 10 ** 3)), (Square, 1 / (0.208 * 10 ** 3))])
def test_a_twisted_bar_reads_its_own_sections_shear(part, shear):
    sigma, _, said = _read(part(), moment=(0, 0, 8000))
    assert sigma == pytest.approx(math.sqrt(3) * 8000 * shear, rel=0.01), said


@pytest.mark.parametrize("turn", [0, 15, 45, 60])
def test_a_bar_reads_alike_however_it_is_drawn(turn):
    sigma, sag, said = _read(Arm(turn=turn * deg), force=(0, 0, -25))
    assert sigma == pytest.approx(60, rel=0.01), said
    assert sag == pytest.approx(25 * 200 ** 3 / (3 * 69000 * 20 * 5 ** 3 / 12), rel=0.02), said


class Bored(Part):
    """A Ø20 x 200 bar with a Ø14 bore along it, stopped `ends` short of each end (0: right through; 100mm: no bore), and a Ø4
    hole square across it, `cross` deep from its side."""

    material = "steel_s355"
    ends: SignedLength = 0 * mm
    cross: SignedLength = 0 * mm

    def build(self):
        self.body = Cylinder(10 * mm, 200 * mm)
        if self.ends < 100 * mm:
            self.start = Datum.frame(at=(0 * mm, 0 * mm, 200 * mm - self.ends), normal="+z")
            self.bore = Extrude(Sketch.circle(7 * mm).on(self.start), 200 * mm - 2 * self.ends, cut=True)
        if self.cross.value:
            self.beside = Datum.frame(at=(10 * mm, 0 * mm, 101 * mm), normal="+x")
            self.hole = Extrude(Sketch.circle(2 * mm).on(self.beside), self.cross, cut=True)
        self.port("root", self.body.bottom)
        self.port("tip", self.body.top)


def test_a_tubes_bore_runs_along_the_stress_and_does_not_raise_it():
    """#317: the bore was read as a hole, Kt 3."""
    second = math.pi * (20 ** 4 - 14 ** 4) / 64
    assert _read(Bored(), force=(0, 0, 1000))[0] == pytest.approx(1000 / (math.pi * 51), rel=0.01)
    assert _read(Bored(), force=(100, 0, 0))[0] == pytest.approx(100 * 199 * 10 / second, rel=0.02)
    # shut inside, 160mm of a 14mm bore: the stress runs beside it
    assert _read(Bored(ends=20 * mm), force=(0, 0, 1000))[0] == pytest.approx(1000 / (math.pi * 51), rel=0.2)


@pytest.mark.parametrize("part, area", [
    (Bored(ends=95 * mm), math.pi * 51),  # a pocket shut in the middle, 10mm long
    (Bored(cross=6 * mm), math.pi * 51 - 4 * 3),  # through one wall of the tube
    (Bored(ends=100 * mm, cross=5 * mm), math.pi * 100 - 4 * 5),  # a blind hole in the solid bar
])
def test_a_hole_the_stress_goes_round_raises_it(part, area):
    """Air in the section with metal before and after it along the bar: Kt 3 on the least section, and the bending it adds."""
    assert _read(part, force=(0, 0, 1000))[0] >= 0.97 * 3 * 1000 / area
