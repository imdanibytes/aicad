"""Holes.through(<a datum>) beyond the page's snippet (D1 Task 8): a datum off the body starts at the first material
(a seat or a nut trap's pocket too), a datum pattern or a list of datums is refused (one frame), and a card reads
holes drilled from a datum, placed."""
import math

import pytest

from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, build, clearance, evaluate, hole, mm, xyz
from aicad.cards import nema_motor
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.hole.kernel.hole_checks import hole_axes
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


def test_holes_from_a_datum_above_that_cannot_start_together_are_refused():
    with pytest.raises(ModelError) as exc:
        evaluate(Stepped())
    assert exc.value.code == "bad-feature-args"
    assert "first meet material at different depths under stepped.plane (3mm, 7mm)" in exc.value.message
    assert exc.value.message.endswith(" (aicad help addressing)")


class Tilted(Part):
    """A block drilled from a datum clear of it and 12deg off upright: 14.5mm of air on the way (#307)."""

    at = (0 * mm, 0 * mm)

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 25 * mm)
        self.way = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal=(0.2126, 0, 1))
        self.hole = Holes(8 * mm, at=[self.at]).through(self.way)


def _hole(part, at):
    n = evaluate(type(part.__name__, (part,), {"at": at})())
    return volume(n.body.shape), n


def test_a_point_on_a_datums_plane_places_the_hole_whatever_the_planes_tilt():
    plain, _ = _hole(Tilted, (0 * mm, 0 * mm))
    given, node = _hole(Tilted, xyz(x=0 * mm, y=0 * mm, z=40 * mm))
    assert given == pytest.approx(plain, rel=1e-12) and plain < 80 * 50 * 25
    [axis] = hole_axes(node, node.part.hole)
    t = (axis.point[2] - 25) / -axis.direction[2]  # to the top face
    assert axis.point[0] + t * axis.direction[0] == pytest.approx(-15 * 0.2126, abs=1e-6)


def test_a_point_off_a_datums_plane_is_refused_there():
    with pytest.raises(AicadError) as exc:
        _hole(Tilted, xyz(x=0 * mm, y=0 * mm, z=38 * mm))
    assert exc.value.code == "bad-point" and "off tilted.way's plane" in exc.value.message, exc.value.message


@pytest.mark.parametrize("given", ["pattern", "slice", "list", "inline"])
def test_holes_through_several_datums_make_one_hole_each(given):
    """#60: a datum pattern, a slice or list of its datums, or one made inline, drills a hole from each frame."""
    class Levels(Block):
        def build(self):
            super().build()
            if given == "inline":
                self.hole = Holes(2 * mm).through(Datum.offsets(self.block.top, [1 * mm, 2 * mm]))
                return
            self.levels = Datum.offsets(self.block.top, [1 * mm, 2 * mm])
            target = {"pattern": self.levels, "slice": self.levels[:], "list": [self.levels[1], self.levels[0]]}
            self.hole = Holes(2 * mm).through(target[given])

    part = Levels()
    part.record()
    assert part.hole.pattern_count == 2


def test_faces_and_datums_in_one_list_are_refused():
    class Levels(Block):
        def build(self):
            super().build()
            self.levels = Datum.offsets(self.block.top, [1 * mm, 2 * mm])
            self.hole = Holes(2 * mm).through([self.levels[0], self.block.top])

    with pytest.raises(ModelError) as exc:
        Levels().record()
    assert exc.value.message == ("Holes.through() takes faces or datum frames, not both in one list: a Holes each "
                                 "(aicad help addressing)")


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
