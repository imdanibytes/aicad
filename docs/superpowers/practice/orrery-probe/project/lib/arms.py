"""The Earth arm and what rides on it: the arm plate, the Earth's gear with the Moon arm bolted on, the Moon arm, and the
balls (the Sun, the Earth and the Moon on its arm).

Every ball is a sphere cut flat at 45deg below its equator, so it prints on that flat with no support (max_overhang
45deg), and takes a blind bore for the rod it sits on.
"""
import math

from aicad import M3, M3_HEATSET, Angle, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, deg, hole, mm, polar
from aicad.kits import mech

from lib.dims import ARM_T, R_EARTH, SHAFT
from lib.gears import HubGear
from lib.tubes import BOLT_CIRCLE, EARTH_FLANGE_D

PIVOT_HUB_D = 38 * mm  # the Earth gear's hub: its bearings, and the Moon arm's three inserts round them
PIVOT_HUB_H = 10 * mm
MOON_BOLTS = 30 * mm  # the Moon arm's three M3 on this circle
MOON_R = 28 * mm  # the Moon's orbit round the Earth
MOON_T = 6 * mm
ARM_W = 26 * mm  # the Earth arm's bar


class EarthArmPlate(Part):
    """The Earth arm: a hub disc on the Earth tube's flange, a bar to the Earth, a pin for the idler J halfway (a press
    fit through the plate) and the Earth's stub at the end. Printed flat. Origin at the tube's axis, +x toward the Earth."""

    insert_start: Angle = 0 * deg

    def build(self):
        self.hub = Extrude(Sketch.circle(EARTH_FLANGE_D / 2), ARM_T)
        self.bar = Extrude(Sketch.slot(length=R_EARTH * mm + ARM_W, width=ARM_W).at(R_EARTH * mm / 2, 0 * mm), ARM_T)
        self.centre = Extrude(Sketch.circle(20 * mm).on(self.hub.end), None, cut=True)  # the Moon tube passes (30mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=polar(4, BOLT_CIRCLE / 2, start=self.insert_start)).through(self.hub.end)
        self.pin_seat = Holes(hole.bore(SHAFT, fit="press"), at=[(R_EARTH * mm / 2, 0 * mm)]).through(self.hub.end)
        self.stub_seat = Holes(hole.bore(SHAFT, fit="press"), at=[(R_EARTH * mm, 0 * mm)]).through(self.hub.end)
        self.port("screws", self.screws, hardware=M3)


class PivotGear(HubGear):
    """The Earth's gear Gp: 28 teeth on a hub with a 608 pressed in from each face, to turn on the Earth's stub, and three M3
    inserts in the hub's top for the Moon arm."""

    pockets = 2
    insert_start: Angle = 0 * deg

    def build(self):
        super().build()
        self.inserts = Holes(hole.insert(M3_HEATSET), at=polar(3, MOON_BOLTS / 2, start=self.insert_start)).through(
            self.hub.end)
        self.port("mount", self.inserts, hardware=M3_HEATSET)


class MoonArm(Part):
    """The Moon arm: a disc that sits on the Earth gear's hub (three counterbored M3, a clear bore for the stub) and a bar
    out to the Moon, a ball cut flat for printing at the bar's end. Printed flat. Origin on the stub's axis, the Moon on +x."""

    MOON_RADIUS = 4 * mm

    def build(self):
        self.hub = Extrude(Sketch.circle(PIVOT_HUB_D / 2), MOON_T)
        self.bar = Extrude(Sketch.slot(length=MOON_R + 12 * mm, width=12 * mm).at(MOON_R / 2, 0 * mm), MOON_T)
        self.stub_hole = Holes(hole.bore(SHAFT, fit="slide")).through(self.hub.end)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=polar(3, MOON_BOLTS / 2)).through(self.hub.end)
        self.moon_axis = Datum.axial("+z", at=(MOON_R, 0 * mm, MOON_T))
        self.moon = Revolve(ball_section(self.MOON_RADIUS).on(self.moon_axis), axis="v")
        self.port("screws", self.screws, hardware=M3)


def ball_section(r):
    """The half-section of a ball of radius r cut flat 45deg below its equator: u the radius, v up from the flat."""
    flat = r * math.sqrt(0.5)  # the flat's radius, and how far below the centre it lies
    return (Sketch.path(start=(0 * mm, 0 * mm)).line_to((flat, 0 * mm), key="base")
            .arc_to((0 * mm, flat + r), center=(0 * mm, flat)).close())


class Ball(Part):
    """A ball cut flat 45deg below its equator (it prints on that flat), with a blind bore from the flat for a rod. The
    origin is on the flat, its axis up."""

    radius: Length = 10 * mm
    bore: Length = 0 * mm
    bore_depth: Length = 0 * mm

    def build(self):
        self.axis = Datum.axial("+z")
        self.ball = Revolve(ball_section(self.radius).on(self.axis), axis="v")
        if self.bore > 0 * mm:
            self.rod_hole = Holes(hole.bore(self.bore, fit="press"), depth=self.bore_depth).through(self.ball.side["base"])
            self.allow("potential-overhang", on=self.rod_hole, reason="the blind bore's roof is a bridge only 8mm across")
        self.port("base", self.ball.side["base"])
