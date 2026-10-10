"""Holes.through(<a datum>) beyond the page's snippet (D1 Task 8): a datum off the body starts at the first material,
a datum pattern is refused (one frame), and a card reads holes drilled from a datum, placed."""
import math

import pytest

from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, build, clearance, evaluate, hole, mm, xyz
from aicad.cards import nema_motor
from aicad.core.graph import ModelError
from aicad.kernel.faces import volume
from aicad.profile import Profile

FDM = Profile(process="fdm")
NEMA = nema_motor.face(17)


class Block(Part):
    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 10 * mm)


class Above(Block):
    """An M3 clearance hole drilled from a datum 5mm above the block's top."""

    def build(self):
        super().build()
        self.above = Datum.frame(at=(0 * mm, 0 * mm, 15 * mm), normal="+z")
        self.hole = Holes(hole.clearance(M3), at=[xyz(x=-12 * mm, y=0 * mm)]).through(self.above)


def test_a_datum_off_the_body_starts_at_the_first_material():
    removed = volume(evaluate(Block()).body.shape) - volume(evaluate(Above()).body.shape)
    r = 3.6 / 2  # M3 clearance on FDM
    assert removed == pytest.approx(math.pi * r * r * 10, rel=1e-3)  # through the 10mm block, nothing else
    # measured from the first material, not the fallback through everything
    assert "hole-through-everything" not in [d.code for d in build(Above(), FDM).diagnostics]


def test_a_datum_pattern_is_refused():
    class Levels(Block):
        def build(self):
            super().build()
            self.levels = Datum.offsets(self.block.top, [1 * mm, 2 * mm])
            self.hole = Holes(2 * mm).through(self.levels)

    with pytest.raises(ModelError, match=r"one datum frame; levels\.levels is a pattern of 2 datums: use levels\[i\]"):
        Levels().record()


class Plate(Part):
    """A NEMA 17 plate whose pilot and screw holes are drilled from a datum on its top."""

    process = "fdm"

    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 5 * mm)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.pilot = Holes(NEMA.pilot_hole()).through(self.top_plane)
        self.holes = Holes(clearance(M3), at=NEMA.pattern()).through(self.top_plane)
        self.follows(NEMA, pilot=self.pilot, holes=self.holes)


class Mount(Assembly):
    def build(self):
        self.plate = Plate().at(Pose(10 * mm, 0 * mm, 3 * mm))


def test_a_card_reads_holes_drilled_from_a_datum():
    result = build(Mount(), FDM)
    cards = [c for c in result.checks if c.name.startswith("nema_motor")]
    assert len(cards) == 2 and all(c.status == "pass" for c in cards), [c.message for c in cards]
