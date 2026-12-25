"""What a kit's drive and motion are to `stiffness_ok`, published by the kit and never named by the check: a jack the
core has never heard of (`DriveTrain`) holds a table over a bed, and a motion of its own (`LinearMotion`) moves it.

The jack is the only thing between the table and the bed, stiff alike every way along and very stiff in turning, so
the table's end gives F / K along each axis plus the little its parts bend."""
import re
from dataclasses import dataclass

import pytest

from aicad import M6, N, Assembly, Box, Cylinder, Datum, Holes, Part, build, hole, mm, screw_fits, xyz
from aicad.core.graph import ModelError
from aicad.mechanism import LinearMotion
from aicad.strength import frame_springs
from aicad.kits.structure import stiffness_ok
from aicad.strength.frame_springs import DriveTrain, FrameSprings
from aicad.strength.springs import Band

K = 100.0  # N/mm: soft beside the steel blocks it joins
AT = [(-12, -12), (-12, 12), (12, -12), (12, 12)]


def _block(w, d, h, spec, x=0.0):
    """A steel block standing on its own z = 0, its four M6 holes at `AT` round (`x`, 0) through its top."""

    class Block(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(w * mm, d * mm, h * mm)
            self.holes = Holes(spec, at=[xyz(x=(x + a) * mm, y=b * mm) for a, b in AT]).through(self.body.top)
            self.end_at = Datum.frame(at=(0 * mm, 0 * mm, h * mm), normal="+z")
            self.port("end", self.end_at)

    return Block


Bed = _block(200, 60, 30, hole.tapped(M6), x=-60)
Table = _block(60, 60, 20, hole.tapped(M6))
Foot = _block(40, 40, 10, hole.clearance(M6))


class Rod(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(4 * mm, 80 * mm)


@dataclass(eq=False, kw_only=True)
class Jack(DriveTrain):
    def band(self, support, a_mm, force, *, holding=None, length=None):
        k = (K, K, K, 1e9, 1e9, 1e9)
        return Band(k, k, k, "typical", f"a jack from {support}, {a_mm:.0f}mm out")


class Jacks(FrameSprings):
    def trains(self, node):
        return [Jack(nut="nut", screw="rod", fixed=("foot",), supports=("foot",), couplers=(), name="JK-1",
                     makers="the jack's maker", lead=5.0, play=0.02 * mm)]


class Travel(LinearMotion):
    def __init__(self, part, moved):
        self.part, self.moved = part, moved
        self.vector, self.lo, self.hi, self.at = (1.0, 0.0, 0.0), 0.0, 40.0, 0.0

    def carries(self, part, top):
        return any(part is m for m in self.moved)


class Jacked(Assembly):
    """The foot on the bed at x = -60, the nut under the table at x = 40, the rod between them touching neither."""

    def build(self):
        self.bed = Bed()
        self.foot = Foot().at(-60 * mm, 0 * mm, 30 * mm)
        self.rod = Rod().at(-40 * mm, 0 * mm, 50 * mm, axis="+x")
        self.table = Table().at(60 * mm, 0 * mm, 70 * mm)
        self.nut = Foot().at(60 * mm, 0 * mm, 60 * mm)
        self.travel = Travel(self.table, (self.table, self.nut))

    def checks(self):
        yield screw_fits(M6, 16 * mm, through=self.foot.holes, into=self.bed.holes)
        yield screw_fits(M6, 16 * mm, through=self.nut.holes, into=self.table.holes)
        yield stiffness_ok(self.table.end, self.bed, load=10 * N, within=1 * mm, by=self.travel)


def _read():
    [c] = [c for c in build(Jacked()).checks if c.name.startswith("stiffness_ok")]
    return c


def test_a_kits_own_drive_holds_the_table_and_its_own_motion_moves_it(monkeypatch):
    apart = _read()
    assert apart.status == "fail" and "no loop joins" in apart.message, apart.message
    monkeypatch.setattr(frame_springs, "finders", lambda: (Jacks(),))
    c = _read()
    assert c.passed, c.message
    assert "rod's drive: JK-1 nut" in c.message and "(the jack's maker)" in c.message, c.message
    centre = float(re.search(r"along x at .*?centre ([\d.e+]+)µm", c.message).group(1)) / 1000
    assert centre == pytest.approx(10.0 / K, rel=0.05), c.message
    assert "table 0mm" in c.message and "table 40mm" in c.message, c.message


def test_what_is_no_straight_motion_is_refused():
    table = Table()
    with pytest.raises(ModelError, match="by is the slides that move"):
        stiffness_ok(table.end, Bed(), load=10 * N, within=1 * mm, by=table)
