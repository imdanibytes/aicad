"""The probe's belt axes as sub-assemblies (A1 planning): the same parts as lib/axis.py, each axis built in its own
frame (x along it, z up) and placed by the plotter, its parts and motions exported for the plotter's checks."""
import math

from aicad import Angle, Assembly, Length, Pose, deg, joint, mm
from aicad.kits import mech
from aicad.kits.mech import Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn

from lib.axis import (ROD_Y, ROD_Z, SERVO, SLIDER_Z, X_GEO, Y_GEO, Bed, BedCarriage, Carriage, Deck, EndBlock,
                      FixedEnd, IdlerMount, IdlerSlider, MotorBridge, Pen, PenCarriage, PenSleeve, XBridge, XEnd,
                      XFixedEnd, XMount, XPostA, XPostB, YBridge, YEnd, YFixedEnd, YMount)

EXPORTS = ("left_end", "right_end", "rods", "bridge", "post_a", "post_b", "motor", "pulley", "mount", "slider", "idler",
           "carriage", "bearings", "belt", "servo", "horn", "sleeve", "pen", "deck", "bed")


class NBeltAxis(Assembly):
    """One belt axis in its own frame: the rods in two end blocks, the motor on its bridge outboard of one, the idler
    on its tensioner outboard of the other, the belt clamped in the carriage at `pos` along the travel."""

    pos: Length = 0 * mm
    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = EndBlock, FixedEnd, MotorBridge, IdlerMount, Carriage
    PostA, PostB = None, None

    def build(self):
        g = self.geo
        e = g.end_x
        zero = 0 * mm
        self.left_end = self.FixedEnd().at(-e - 10 * mm, zero, zero)
        self.right_end = self.End().at(e + 10 * mm, zero, zero)
        self.rods = Rod(8 * mm, length=g.rod_len).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-e - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.bridge = self.Bridge().at(g.motor_x, zero, zero)
        if g.tall:
            self.post_a = self.PostA().at(g.motor_x - 29 * mm, zero, zero)
            self.post_b = self.PostB().at(g.motor_x + 29 * mm, zero, zero)
        self.motor = Nema(17, 40 * mm)
        joint(self.bridge.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.mount = self.Mount().at(g.idler_x, zero, zero)
        self.slider = IdlerSlider().at(g.idler_x, zero, zero)
        self.idler = Idler(20).at(g.idler_x, zero, SLIDER_Z + 10 * mm)
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        t = self.pos
        self.carriage = self.Carr().at(t, zero, zero)
        self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(t + x, y, ROD_Z) for x in (-30 * mm, 6 * mm) for y in (-ROD_Y, ROD_Y)])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)
        self.extras()
        self.travel_slide = mech.Slide(self.carriage, along="+x", range=(-g.half * mm, g.half * mm), at=self.pos,
                                       carried=self.carried(), rides=[self.rods])
        self.port("travel", self.travel_slide)
        self.motion_ports()
        for name in EXPORTS:
            if name in self.__dict__:
                self.port(name, getattr(self, name))

    def extras(self):
        pass

    def motion_ports(self):
        pass

    def carried(self):
        return [self.bearings]


class NPenAxis(NBeltAxis):
    """The pen axis (X): the carriage carries the SG90 pen lift, the sleeve and the pen."""

    lift: Angle = 0 * deg
    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = XEnd, XFixedEnd, XBridge, XMount, PenCarriage
    PostA, PostB = XPostA, XPostB

    def extras(self):
        t = self.pos
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(t + sx, sy, sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.sleeve = PenSleeve().at(t, 0 * mm, self.raised())
        self.pen = Pen().at(t, 0 * mm, self.raised())

    def raised(self) -> Length:
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def carried(self):
        return [self.bearings, self.servo, self.horn, self.sleeve, self.pen]

    def motion_ports(self):
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                                rides=[self.servo])
        self.follow = mech.Follower(self.sleeve, along="+z", rides_on=self.swing, carried=[self.pen],
                                    stop=-self.raised())
        self.port("lift_swing", self.swing)
        self.port("pen_follower", self.follow)


class NBedAxis(NBeltAxis):
    """The bed axis (Y): the carriage carries the deck and the paper bed."""

    geo = Y_GEO
    End, FixedEnd, Bridge, Mount, Carr = YEnd, YFixedEnd, YBridge, YMount, BedCarriage

    def extras(self):
        zero = 0 * mm
        self.deck = Deck().at(self.pos, zero, zero)
        self.bed = Bed().at(self.pos, zero, zero)

    def carried(self):
        return [self.bearings, self.deck, self.bed]
