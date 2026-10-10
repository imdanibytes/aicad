"""Holes.through(<a datum>) beyond the page's snippet (D1 Task 8): a datum off the body starts at the first material
(a seat or a nut trap's pocket too), a datum pattern or a list of datums is refused (one frame), and a card reads
holes drilled from a datum, placed."""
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


def _from(spec, height):
    """A block with `spec` drilled at its centre from a datum `height` above its base (10: on its top)."""

    def build(self):
        Block.build(self)
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, height * mm), normal="+z")
        self.hole = Holes(spec).through(self.plane)

    return type("Drilled", (Block,), {"build": build})()


@pytest.mark.parametrize("spec", [hole.nut_trap(M3), hole.clearance(M3, seat="counterbore")],
                         ids=["nut_trap", "counterbore"])
def test_a_seat_or_pocket_from_a_datum_above_starts_at_the_material(spec):
    whole = volume(evaluate(Block()).body.shape)
    on_face, above = (whole - volume(evaluate(_from(spec, h)).body.shape) for h in (10, 13))
    assert above == pytest.approx(on_face, rel=1e-6), (on_face, above)


class Stepped(Part):
    """A block with a step: its left half 10mm tall, its right 6mm; holes drilled from a datum at 13mm."""

    process = "fdm"
    at = [xyz(x=-10 * mm, y=0 * mm), xyz(x=10 * mm, y=0 * mm)]

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 6 * mm)
        self.step = Box(20 * mm, 20 * mm, 4 * mm).on(self.block.top, (-10 * mm, 0 * mm))
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 13 * mm), normal="+z")
        self.holes = Holes(hole.clearance(M3, seat="counterbore"), at=self.at).through(self.plane)


@pytest.mark.parametrize("at, words", [
    ([xyz(x=-10 * mm, y=0 * mm), xyz(x=10 * mm, y=0 * mm)], "first meet material at different depths under "
                                                             "stepped.plane (3mm, 7mm)"),
    ([xyz(x=-10 * mm, y=0 * mm, z=13 * mm)], "gives the coordinate along stepped.plane's normal, but the holes start "
                                             "where they meet material, 3mm under its plane: leave that coordinate "
                                             "out"),
], ids=["depths", "xyz_z"])
def test_holes_from_a_datum_above_that_cannot_start_together_are_refused(at, words):
    with pytest.raises(ModelError) as exc:
        evaluate(type("Stepped", (Stepped,), {"at": at})())
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message
    assert exc.value.message.endswith(" (aicad help addressing)")


def test_a_datum_pattern_is_refused():
    class Levels(Block):
        def build(self):
            super().build()
            self.levels = Datum.offsets(self.block.top, [1 * mm, 2 * mm])
            self.hole = Holes(2 * mm).through(self.levels)

    with pytest.raises(ModelError) as exc:
        Levels().record()
    assert exc.value.message == ("Holes.through() takes one datum frame; levels.levels is a pattern of 2 datums: use "
                                 "levels[i] (aicad help addressing)")


@pytest.mark.parametrize("given", ["slice", "list", "inline"])
def test_a_list_of_datums_or_an_unnamed_pattern_is_refused(given):
    class Levels(Block):
        def build(self):
            super().build()
            if given == "inline":
                self.hole = Holes(2 * mm).through(Datum.offsets(self.block.top, [1 * mm, 2 * mm]))
                return
            self.levels = Datum.offsets(self.block.top, [1 * mm, 2 * mm])
            target = self.levels[:] if given == "slice" else [self.levels[0], self.block.top]
            self.hole = Holes(2 * mm).through(target)

    with pytest.raises(ModelError) as exc:
        Levels().record()
    assert exc.value.message.startswith("Holes.through() takes one datum frame") and "None" not in exc.value.message
    assert exc.value.message.endswith(" (aicad help addressing)"), exc.value.message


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
