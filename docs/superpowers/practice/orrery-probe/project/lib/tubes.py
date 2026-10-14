"""The two nested tubes round the Sun's post: the Moon tube (inside, on the post) and the Earth tube (round it).

Both print upright, their gear on the bed and the tube growing from it; each bearing seat is a hole.bore with its
retaining step, the through bore between the two seats the step's opening. The origin is on the axis at the gear's
bottom face, so mech.Train places the gear.
"""
from aicad import BEARING_608, M3_HEATSET, Angle, Datum, Extrude, Holes, Part, Revolve, Sketch, deg, hole, mm, polar
from aicad.kits import mech

from lib.gears import LIP
from lib.dims import A2, B6806, D, L1, L3, W

MOON_TUBE_D = 30 * mm  # the 6806's bore: the Earth tube's bearings run on it
MOON_STEP_D = 34 * mm  # the step under the Earth tube's lower bearing: more than its inner ring's shoulder (33mm)
EARTH_TUBE_D = 48 * mm
EARTH_FLANGE_D = 72 * mm  # the top flange the arm screws to
MOON_TUBE_H = 78 * mm  # from the gear's bottom at z 12mm to z 90mm
EARTH_TUBE_H = 41 * mm  # from the gear's bottom at z 32mm to z 73mm
BOLT_CIRCLE = 58 * mm  # the flange's four M3 inserts


class MoonTube(Part):
    """The Moon tube: its 30-tooth gear A2 at the bottom (turned by the idler), a 34mm hub up to the Earth tube's
    bearing, then the 30mm tube, a 608 pressed in at each end to run on the 8mm post. Gc is pressed on its top."""

    def build(self):
        self.gear = Extrude(mech.gear_sketch(A2), W)
        self.hub = Extrude(Sketch.circle(MOON_STEP_D / 2).on(self.gear.end), L3 - L1 - W)
        self.tube = Extrude(Sketch.circle(MOON_TUBE_D / 2).on(self.hub.end), MOON_TUBE_H - (L3 - L1))
        self.seat_low = Holes(hole.bore(BEARING_608, fit="press", shoulder=True)).through(self.gear.start)
        self.allow("potential-overhang", on=self.seat_low, reason=LIP)
        self.seat_high = Holes(hole.bore(BEARING_608, fit="press", shoulder=True)).through(self.tube.end)


class EarthTube(Part):
    """The Earth tube: its 61-tooth gear D at the bottom, the 48mm tube, a flange on top (a 45deg cone out of the tube, so
    it prints with no support) with four M3 inserts for the arm, and a 6806 pressed in at each end to run on the Moon tube.
    `insert_start` turns the inserts' circle: the arm's heading at the epoch is set by it."""

    insert_start: Angle = 0 * deg
    CAP = 4 * mm  # the flange's flat above the cone

    def build(self):
        self.gear = Extrude(mech.gear_sketch(D), W)
        rt, rf, top = EARTH_TUBE_D / 2, EARTH_FLANGE_D / 2, EARTH_TUBE_H
        cone = top - self.CAP - (rf - rt)  # the cone starts here, at the tube's radius, and widens 45deg to rf
        self.axis = Datum.axial("+z")
        body = (Sketch.path(start=(0 * mm, W / 2)).line_to((rt, W / 2)).line_to((rt, cone))
                .line_to((rf, cone + (rf - rt))).line_to((rf, top)).line_to((0 * mm, top), key="top").close())
        self.body = Revolve(body.on(self.axis), axis="v")
        self.seat_low = Holes(hole.bore(B6806, fit="press", shoulder=True)).through(self.gear.start)
        self.allow("potential-overhang", on=self.seat_low, reason=LIP)
        self.seat_high = Holes(hole.bore(B6806, fit="press", shoulder=True)).through(self.body.side["top"])
        self.inserts = Holes(hole.insert(M3_HEATSET), at=polar(4, BOLT_CIRCLE / 2, start=self.insert_start)).through(
            self.body.side["top"])
        self.port("mount", self.inserts, hardware=M3_HEATSET)
