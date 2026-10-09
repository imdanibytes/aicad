"""The slide's housing, printed in PETG: a base that holds the stepper, the worm's far-end bushing and the wheel
shaft's lower 608 bearing, and a lid that holds the upper bearing. See slide.py for the whole design.

Modelled as assembled (the wheel's shaft is z, the worm's axis y at x = 29.5mm). The base prints floor down; the lid
prints plate down, its bearing boss up."""
from aicad import (BEARING_608, M3, M3_FLAT, M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, hole,
                   min_wall, mm, thread, xyz)
from parts.hw import MOTOR
from parts.layout import DRIVE

CD = DRIVE.centre_distance
Z_BOT, FLOOR, PED_TOP, WALL_TOP, PLATE_TOP = -25.5*mm, -22.5*mm, -10*mm, 16*mm, 21.5*mm
X0, X1, Y0, Y1 = -30*mm, 44*mm, -34*mm, 32*mm  # the box's outside
CAV_X0, CAV_X1, CAV_Y0, CAV_Y1 = -26*mm, 40*mm, -28*mm, 26*mm  # the cavity
EAR_X1 = 50.5*mm  # the motor plate's ear, beyond the +x wall
LID_SCREWS = [(-22.5*mm, 22.5*mm), (36.5*mm, 22.5*mm)]  # on pillars, +y side
RAIL_BOLT_Y, RAIL_BOLT_Z = -49.5*mm, (4.5*mm, 13*mm)  # the rail's bolts through the ear
LID_SCREWS_FRONT = [(-18*mm, -31*mm), (34*mm, -31*mm)]  # in the -y wall


class Base(Part):
    """Walls 4mm (x ends) and 6mm (y sides: they carry the lid's screws), a 3mm floor, a pedestal for the lower
    bearing, a pier for the worm's far end, the motor plate on the +y side (6mm, thicker than the 2mm pilot boss)."""

    def build(self):
        w = Z_BOT
        self.body = Extrude(Sketch.rect(X1 - X0, Y1 - Y0).at((X0 + X1) / 2, (Y0 + Y1) / 2, w), WALL_TOP - w)
        # the motor plate: the +y wall, taller than the walls so the screws' square fits, with an ear past the +x wall
        self.plate = Extrude(Sketch.rect(EAR_X1 - X0, 6*mm).at((X0 + EAR_X1) / 2, 29*mm, w), PLATE_TOP - w)
        # the rail's mount ear on the -x side: the wall extended out along -y
        self.ear = Extrude(Sketch.rect(6*mm, 24*mm).at(-27*mm, -46*mm, w), PLATE_TOP - w)
        self.cavity = Extrude(Sketch.rect(CAV_X1 - CAV_X0, CAV_Y1 - CAV_Y0).at((CAV_X0 + CAV_X1) / 2, (CAV_Y0 + CAV_Y1) / 2,
                                                                              WALL_TOP), WALL_TOP - FLOOR, cut=True)
        # the lower bearing's pedestal: a 608 seat 7mm deep, flush with the pedestal's top, a 16mm hole under it
        # (the shoulder stops the outer ring and clears the inner ring; a drift pushes the bearing out from below)
        self.pedestal = Extrude(Sketch.circle(16*mm).at(0*mm, 0*mm, FLOOR), PED_TOP - FLOOR)
        self.shoulder = Holes(16*mm).through(self.pedestal.end)
        self.seat = Holes(hole.bore(BEARING_608, fit="press"), depth=BEARING_608.width).through(self.pedestal.end)
        # the worm's far end runs in a plain bushing: a 5mm slide bore in a pier under the rack
        self.pier = Extrude(Sketch.rect(15*mm, 14.5*mm).at(CD, -20.75*mm, FLOOR), 5.4*mm - FLOOR)
        self.bushing = Holes(hole.bore(5*mm, fit="slide"), depth=6*mm, at=[xyz(x=CD, z=0*mm)]).through(self.pier.side["+v"])
        # lid screws: M3 forming pilots, two in pillars (+y), two in the -y wall
        self.floor_plane = Datum.frame(at=(0*mm, 0*mm, FLOOR), normal="+z")
        self.pillars = Extrude(Sketch.circle(4.5*mm).on(self.floor_plane).at_each([xyz(x=x, y=y) for x, y in LID_SCREWS]),
                               WALL_TOP - FLOOR)
        pilot = hole.pilot(M3, kind="forming")
        self.pilots_back = Holes(pilot, depth=8*mm).through(self.pillars.end)
        self.pilots_front = Holes(pilot, depth=8*mm, at=[xyz(x=x, y=y) for x, y in LID_SCREWS_FRONT]).through(self.body.end)
        # the rack's notches in the x walls, open at the top and closed by the lid
        self.notch_l = Extrude(Sketch.rect(6*mm, 11.6*mm).at(-28*mm, -21.5*mm, WALL_TOP), WALL_TOP - 5.2*mm, cut=True)
        self.notch_r = Extrude(Sketch.rect(6*mm, 11.6*mm).at(42*mm, -21.5*mm, WALL_TOP), WALL_TOP - 5.2*mm, cut=True)
        # the motor plate: the pilot's hole through the plate (the boss drops in) and the four M3 screws' square
        self.pilot = Holes(MOTOR.pilot_hole(), depth=6*mm, at=[xyz(x=CD, z=0*mm)]).through(self.plate.side["+v"])
        self.allow("potential-overhang", on=self.pilot, reason="the card wants the pilot's hole round (a teardrop fails its "
                   "pilot-fit rule); its 22.3mm top sags a little under the flange, which covers it")
        sq = MOTOR.pattern()
        self.motor_holes = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[xyz(x=CD + u, z=v) for u, v in sq]).through(self.plate.side["-v"])
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_holes)
        self.bed_edge = Chamfer(0.5*mm, edges_of=self.body.start)  # against the first layer's flare
        # the rail's two M4 bolts through the ear (heads on its +x face, the nuts in the rail's flange)
        bolts = [xyz(y=RAIL_BOLT_Y, z=RAIL_BOLT_Z[0]), xyz(y=RAIL_BOLT_Y, z=RAIL_BOLT_Z[1])]
        self.rail_holes = Holes(hole.clearance(M4), at=bolts).through(self.ear.side["-u"])
        self.port("rail", self.rail_holes, hardware=M4)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """The cover: a 4mm plate on the walls' tops (z 16 to 20) closing the rack's notches, held by four countersunk M3
    screws, and a boss on top with the upper 608's seat (7mm, open upward), a 16mm hole under it for the shaft.
    Prints plate down, the boss up and the seat opening upward: nothing overhangs."""

    def build(self):
        self.plate = Extrude(Sketch.rect(X1 - X0, 26*mm - Y0).at((X0 + X1) / 2, (Y0 + 26*mm) / 2, WALL_TOP), 4*mm)
        self.boss = Extrude(Sketch.circle(16*mm).at(0*mm, 0*mm, WALL_TOP + 4*mm), 7*mm)
        self.shoulder = Holes(16*mm).through(self.boss.end)
        self.seat = Holes(hole.bore(BEARING_608, fit="press"), depth=BEARING_608.width).through(self.boss.end)
        cs = hole.clearance(M3_FLAT, seat="countersink")
        self.screws_back = Holes(cs, at=[xyz(x=x, y=y) for x, y in LID_SCREWS]).through(self.plate.end)
        self.screws_front = Holes(cs, at=[xyz(x=x, y=y) for x, y in LID_SCREWS_FRONT]).through(self.plate.end)
        self.bed_edge = Chamfer(0.5*mm, edges_of=self.plate.start)
        self.port("fixing", self.screws_back, hardware=M3_FLAT)

    def checks(self):
        yield min_wall()


__main_part__ = Base
