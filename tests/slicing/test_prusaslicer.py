"""PrusaSlicer itself, on shapes whose volume and faults are known by hand, by filament and by resin."""
import re
import shutil

import pytest

from aicad import Box, Part, build, mm
from aicad.kernel.common import find_node
from aicad.kits import slicing
from aicad.kits.slicing.kernel.print_checks import print_of
from aicad.profile import Profile

pytestmark = pytest.mark.skipif(shutil.which("prusa-slicer") is None, reason="needs PrusaSlicer")
SOLID = Profile(sections={"fdm": {"infill": 1.0}})


class Shape(Part):
    process, material = "fdm", "pla"


class Tee(Shape):
    def build(self):
        self.leg = Box(10 * mm, 10 * mm, 10 * mm)
        self.top = Box(40 * mm, 10 * mm, 2 * mm).on(self.leg.top)


class Room(Shape):
    """A block with a room in it, open to one side by a slit 1.2mm wide."""

    def build(self):
        self.floor = Box(24 * mm, 24 * mm, 4 * mm)
        self.left = Box(4 * mm, 24 * mm, 8 * mm).at(-10 * mm, 0 * mm, 4 * mm)
        self.front = Box(24 * mm, 4 * mm, 8 * mm).at(0 * mm, -10 * mm, 4 * mm)
        self.back = Box(24 * mm, 4 * mm, 8 * mm).at(0 * mm, 10 * mm, 4 * mm)
        self.right_a = Box(4 * mm, 11.4 * mm, 8 * mm).at(10 * mm, -6.3 * mm, 4 * mm)
        self.right_b = Box(4 * mm, 11.4 * mm, 8 * mm).at(10 * mm, 6.3 * mm, 4 * mm)
        self.lid = Box(24 * mm, 24 * mm, 4 * mm).on(self.back.top, offset=(0 * mm, -10 * mm))


class Fin(Shape):
    """A foot with a wall on it no nozzle lays."""

    def build(self):
        self.foot = Box(20 * mm, 20 * mm, 2 * mm)
        self.fin = Box(15 * mm, 0.08 * mm, 10 * mm).on(self.foot.top)


def printed(part, supports="auto", profile=SOLID, **how):
    built = build(type(part.__name__, (part,), how)(), profile=profile)
    return print_of(find_node(built.built, built.built.part), profile, supports), built.built.local_body.shape


@pytest.mark.parametrize("kind", [{}, {"process": "sla", "material": "resin_tough"}])
def test_a_tee_is_laid_whole_and_held(kind):
    printing, _ = printed(Tee, **kind)
    sliced, found = printing.part, printing.part.found
    assert sliced.solid - sliced.support == pytest.approx(10 * 10 * 10 + 40 * 10 * 2, rel=0.04)
    assert found.missing.much < 0.1 and found.adrift.much == 0 and found.reaching.at is None and printing.part.off_bed == 0
    assert found.support > 0 and printing.touched


def test_a_room_with_a_slit_traps_its_resin_supports():
    printing, _ = printed(Room, process="sla", material="resin_tough")
    assert printing.part.found.stuck.much > 1


def test_a_wall_too_thin_is_left_out_and_the_slicer_does_not_say():
    printing, _ = printed(Fin)
    assert printing.part.found.missing.much == pytest.approx(15 * 0.08 * 10, rel=0.1)


@pytest.mark.parametrize("kind", [{}, {"process": "sla", "material": "resin_tough"}])
@pytest.mark.parametrize("size, past", [((30, 30, 30), 5), ((60, 60, 8), 4)])
def test_a_part_larger_than_the_printer_is_told_by_how_much(kind, size, past):
    room = [v * mm for v in size]
    printing, _ = printed(Tee, "none", Profile(sections={"fdm": {"build_volume": room}, "sla": {"build_volume": room}}), **kind)
    assert printing.part.off_bed == pytest.approx(past, abs=0.01)


def test_a_part_that_fits_whose_resin_supports_do_not_is_no_pass():
    """One version cuts them off at the screen's edge without a word, another writes no file."""
    room = [40.5 * mm, 10.5 * mm, 60 * mm]
    part = type("Tee", (Tee,), {"process": "sla", "material": "resin_tough", "checks": lambda self: [slicing.prints_ok(self)]})
    [check] = build(part(), profile=Profile(sections={"sla": {"build_volume": room}}), level="heavy", only=["slicing.prints_ok(tee)"]).checks
    assert check.code in ("print-off-bed", "program-failed"), check.message


def test_a_part_too_long_for_the_bed_is_told_to_stand_on_its_end():
    part = type("Tee", (Tee,), {"checks": lambda self: [slicing.prints_ok(self)]})
    room = Profile(sections={"fdm": {"build_volume": [30 * mm, 30 * mm, 60 * mm]}})
    [check] = build(part(), profile=room, level="heavy", only=["slicing.prints_ok(tee)"]).checks
    assert check.code == "print-off-bed" and re.search(r"print_direction = \(-?1, 0, 0\)", check.message), check.message


def test_a_real_printer_s_own_profile():
    asked = Profile(sections={"slicing": {"printer": "Original Prusa MK4 0.4 nozzle", "filament": "Prusament PETG @PG"}})
    part = type("Tee", (Tee,), {"material": "petg", "checks": lambda self: [slicing.prints_ok(self, clean=[self.top.top])]})
    [check] = build(part(), profile=asked, level="heavy", only=["slicing.prints_ok(tee)"]).checks
    assert check.passed, check.message
