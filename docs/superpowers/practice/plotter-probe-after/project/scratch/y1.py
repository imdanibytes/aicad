"""Prototype: the Y axis in its own frame (x along the travel)."""
from aicad import (M3, M3_FLAT, M3_HEATSET, Assembly, Box, Datum, Holes, Length, Part, Pose, deg, hole, joint, min_wall,
                   mm, no_interference, reach, s, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.hole import clamp_pitch_offset
from aicad.kits import mech
from aicad.parts import LM8UU, Idler, LinearBearing, Nema, Pulley, Rod

MOTOR = nema_motor.face(17)
PLANE = 57 * mm
R = Pulley(20).spec.pd / 2
OFF = clamp_pitch_offset(hole.belt_clamp()) * mm
ROD_Y, ROD_Z = 80 * mm, 57.5 * mm
MOTOR_X, IDLER_X = -190 * mm, 190 * mm
SLIDER_Z = PLANE - 4.25 * mm - 10 * mm
BB = 69.5 * mm  # board bottom


class MotorBridge(Part):
    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(66 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.legs = Box(8 * mm, 50 * mm, 42 * mm).at_each([Pose(x, 0 * mm, 0 * mm) for x in (-29 * mm, 29 * mm)])
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)

    def checks(self):
        yield min_wall()


class IdlerMount(Part):
    process = "fdm"

    def build(self):
        self.pedestal = Box(58 * mm, 30 * mm, SLIDER_Z).at(3 * mm, 0 * mm, 0 * mm)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm, 12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)

    def checks(self):
        yield min_wall()


class IdlerSlider(Part):
    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, SLIDER_Z)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.body.right)

    def checks(self):
        yield min_wall()


class BedBlock(Part):
    """Two LM8UU per block."""
    process = "fdm"
    side = 1
    print_direction = (1, 0, 0)

    def build(self):
        self.body = Box(60 * mm, 54 * mm, 24 * mm).at(0 * mm, self.side * 12 * mm, -12 * mm)
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                  at=[xyz(y=0 * mm, z=0 * mm)]).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                   at=[xyz(y=0 * mm, z=0 * mm)]).through(self.body.right)
        self.allow("potential-overhang", on=self.left_pockets, reason="the lip: a 1.7mm ring")

    def checks(self):
        yield min_wall()


class ClampBlock(Part):
    """Under the board: slots open downward; printed flipped."""
    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.block = Box(66 * mm, 15 * mm, BB - 54 * mm).at(0 * mm, R, 54 * mm)
        self.slot_a = Holes(hole.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.block.bottom)
        self.slot_b = Holes(hole.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.block.bottom)
        for slot in (self.slot_a, self.slot_b):
            self.allow("potential-overhang", on=slot, reason="ridges")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)

    def checks(self):
        yield min_wall()


class Board(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(320 * mm, 230 * mm, 5 * mm).at(0 * mm, 0 * mm, BB)


class YAxis(Assembly):
    travel: Length = 0 * mm

    def build(self):
        t = self.travel
        self.rods = Rod(8 * mm, length=404 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-202 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.bridge = MotorBridge().at(MOTOR_X, 0 * mm, 0 * mm)
        self.motor = Nema(17, 40 * mm)
        joint(self.bridge.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.mount = IdlerMount().at(IDLER_X, 0 * mm, 0 * mm)
        self.slider = IdlerSlider().at(IDLER_X, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(IDLER_X, 0 * mm, SLIDER_Z + 10 * mm)
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.clampblock = ClampBlock().at(t, 0 * mm, 0 * mm)
        self.block_a = BedBlock().at(t, ROD_Y, ROD_Z)
        self.block_b = type("BedBlockB", (BedBlock,), {"side": -1})().at(t, -ROD_Y, ROD_Z)
        self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(t + x, y, ROD_Z) for x in (-30 * mm, 6 * mm) for y in (-ROD_Y, ROD_Y)])
        self.board = Board().at(t, 0 * mm, 0 * mm)
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.clampblock.clamp_a, self.clampblock.clamp_b), tensioner=self.tension)

    def slide(self):
        return mech.Slide(self.clampblock, along="+x", range=(-145 * mm, 145 * mm), at=self.travel,
                          carried=[self.block_a, self.block_b, self.bearings, self.board], rides=[self.rods])

    def checks(self):
        x = self.slide()
        yield from mech.belt_ok(self.belt, slide=x)
        yield mech.turns(self, x)
        yield mech.drives(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)


__main_part__ = YAxis
