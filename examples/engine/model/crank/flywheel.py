"""The flywheel: grey iron, its starter ring gear's teeth not drawn (a disc to their tips), on the crank's spigot and
held by six M10 bolts. Built along its own z from its face on the crank's flange (z 0) to its clutch face."""
import math

from aicad import M10, Cylinder, Holes, Part, hole, mm
from model.crank.dims import (
    FLYWHEEL_BOLT_PCD,
    FLYWHEEL_BOLTS,
    FLYWHEEL_D,
    FLYWHEEL_T,
    SPIGOT_D,
    SPIGOT_H,
)


def bolt_circle():
    r = FLYWHEEL_BOLT_PCD / 2
    return [(r * math.cos(2 * math.pi * k / FLYWHEEL_BOLTS + math.pi / 6) * mm,
             r * math.sin(2 * math.pi * k / FLYWHEEL_BOLTS + math.pi / 6) * mm) for k in range(FLYWHEEL_BOLTS)]


class Flywheel(Part):
    process = "cnc"
    material = "grey_iron"

    def build(self):
        self.disc = Cylinder(FLYWHEEL_D / 2 * mm, FLYWHEEL_T * mm)
        self.spigot_bore = Holes(hole.bore(SPIGOT_D * mm, fit="snug"), depth=SPIGOT_H * mm).through(self.disc.start)
        self.bolts = Holes(hole.clearance(M10), at=bolt_circle()).through(self.disc.end)
