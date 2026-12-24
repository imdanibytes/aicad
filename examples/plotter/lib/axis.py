"""One belt axis of the plotter, built once and placed twice (parts/plotter.py): `BeltAxis`, an Assembly in its own
frame (x along it, z up), a NEMA 17 and a 20T pulley on a bridge outboard of one end block, a 20T idler on a locked
tensioner outboard of the other, an open GT2 6mm belt clamped in a carriage that runs on two 8mm rods and four LM8UU.
`PenAxis` (X, the fixed gantry) carries the pen on an SG90 lift; `BedAxis` (Y, the moving bed) carries the paper bed
on a deck. Each axis exports its travel, its belt, its carriage and the parts the machine checks; its own checks
(the drive, the rods' sag, the motor's and the tensioner's screws, the pen lift) stay here, measured in place. W1:
each motor states its stock lead (the 17HS19's, typical for a generic NEMA 17-40), its `lead` port the cable's end;
the pen axis exports the servo cable's junction on its carriage and the clips on its left end block and inner post
(`servo_join`, `clip_in`, `clip_toe`), so the machine declares the cables (parts/plotter.py).

Layout of one axis in its own frame (mm): the rods at y ±20, z 25, the belt's plane at z 57; the carriage's origin on
the axis at x = pos; the end blocks' inner faces at ±(half + 40) (the travel, the carriage's half, 10 clear); the motor
at -(half + 95), the idler at half + 90. The pen axis stands on its towers `drop` above the base (the paper's height),
so its z 0 is the paper's level; the bed axis stands on the base. Sizes from examples/plotter_axis (read because
building-mechanisms points to it) and the E1 probe's plotter, re-sized to A6: half travels 52.5 (X) and 74 (Y)."""
import math
from dataclasses import dataclass

from aicad import (M2, M3, M3_FLAT, M3_HEATSET, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part,
                   Pose, Sketch, deg, hole, joint, min_wall, mm, no_interference, s, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.kits import mech
from aicad.parts import set_screw
from aicad.kits.wiring import HARWIN_254, Clip
from aicad.kits.mech import LM8UU, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn, clamp_pitch_offset

MOTOR = nema_motor.face(17)
PLANE = 57 * mm  # the belt's plane: the pulley 3mm up its shaft, its hub's grub screws clear of the motor bridge
R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y, where the carriage's clamps hold it
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line
ROD_Y, ROD_Z = 20 * mm, 25 * mm  # the rods' axes: y ±20, z 25
FOOT_T = 8 * mm  # the towers' feet and toes
SLIDER_Z = PLANE - 4.25 * mm - 10 * mm  # the slider's underside: the idler on its 10mm top, its belt port on PLANE
TOWER_TOP = PLANE + 3.5 * mm  # the carriage tower's top (the clamp slots open here)
ACCEL, SPEED = 2000 * mm / s**2, 200 * mm / s  # assumed: a hobby plotter's (typical)


@dataclass(frozen=True)
class Geo:
    """One axis's layout: half its travel, and how far below its z 0 the base's top lies (drop). It places the towers
    along the axis and their foot screws, which the base's inserts follow (parts/plotter.py)."""

    half: float  # mm: the carriage origin travels -half to +half
    drop: float = 0.0  # mm

    @property
    def end_x(self) -> Length:  # the end blocks' inner faces: travel + the carriage's half + 10mm
        return (self.half + 40) * mm

    @property
    def motor_x(self) -> Length:  # outboard of the left end block, the bridge's inner leg on the rods' ends
        return -(self.half + 95) * mm

    @property
    def idler_x(self) -> Length:  # outboard of the right end block, the mount's pedestal on the rods' ends
        return (self.half + 90) * mm

    @property
    def rod_len(self) -> Length:  # from the bridge's inner leg to the idler mount's pedestal
        return (2 * (self.half + 40) + 44) * mm

    @property
    def tall(self) -> bool:  # a gantry over the paper: its motor plate stands on two posts
        return self.drop > 0

    @property
    def dz(self) -> Length:
        return self.drop * mm

    def towers(self) -> dict:
        """Each tower standing on the base: its x along the axis, and its foot screws (x, y) in its own frame."""
        e = self.end_x
        out = {"left_end": (-e - 10 * mm, [(x, y) for x in (25 * mm, 39 * mm) for y in (-29 * mm, 29 * mm)]),
               "right_end": (e + 10 * mm, [(-x, y) for x in (25 * mm, 39 * mm) for y in (-29 * mm, 29 * mm)])}
        if self.tall:  # each post's toe runs 12mm on, away from the other's: four screws a toe, so they never hinge
            out["post_a"] = (self.motor_x - 29 * mm, [(x, y) for x in (0 * mm, 12 * mm) for y in (-35 * mm, 35 * mm)])
            out["post_b"] = (self.motor_x + 29 * mm, [(x, y) for x in (0 * mm, -12 * mm) for y in (-48 * mm, 48 * mm)])
        else:  # a low bridge: its four screws down through its plate and legs
            out["bridge"] = (self.motor_x, [(x, y) for x in (-29 * mm, 29 * mm) for y in (-15 * mm, 15 * mm)])
        y = 35 * mm if self.tall else 20 * mm  # a tall mount's foot is 90mm wide; a low one's screws in its pedestal
        out["mount"] = (self.idler_x, [(3 * mm + x, v) for x in (-20 * mm, 20 * mm) for v in (-y, y)])
        return out


class Axis:
    """A mixin: the part classes read their axis's layout from `geo`."""

    geo = Geo(60)

    def foot_points(self, key: str) -> list:
        return [xyz(x=x, y=y) for x, y in self.geo.towers()[key][1]]


class EndBlock(Axis, Part):
    """A 20 x 70mm post holding the rods' ends in slide bores (floating), on a 58 x 70 x 8mm foot running toward the
    carriage (clear of the motor bridge and the idler mount), four M3 counterbored down through it into the base's
    inserts; printed on its foot."""

    process = "fdm"
    fixed = False
    inward = 1  # which way its foot runs: toward the carriage (+x for the left block, -x for the right one)
    key = "left_end"

    def build(self):
        dz = self.geo.dz
        self.block = Box(20 * mm, 70 * mm, 40 * mm + dz).at(0 * mm, 0 * mm, -dz)
        self.foot = Box(58 * mm, 70 * mm, FOOT_T).at(self.inward * 19 * mm, 0 * mm, -dz)
        front = "press" if self.fixed else "slide"
        self.front_bore = Holes(hole.bore(8 * mm, fit=front), at=[xyz(y=-ROD_Y, z=ROD_Z)]).through(self.block.left)
        self.back_bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=ROD_Y, z=ROD_Z)]).through(self.block.left)
        self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"), at=self.foot_points(self.key)
                                 ).through(self.foot_top)

    def checks(self):
        yield min_wall()


class RightEnd(EndBlock):
    """The right block: its foot runs toward the carriage, so the other way; both rods slide in it."""

    inward = -1
    key = "right_end"


class FixedEnd(EndBlock):
    """The left block: the front rod pressed (fixed), the back rod sliding (floating), so the pair never binds."""

    fixed = True


class MotorBridge(Axis, Part):
    """The motor's bridge for a low axis (ASA beside the motor, printed on its side so its legs bend in their
    layers): a 5mm plate at z 42 to 47 on two 12mm legs at x ±29, made to the nema_motor card (the pilot through, a
    slide bore; four M3 in plain clearance holes from the top into the motor's threads); four counterbored M3 down
    through the plate and the legs into the base's inserts; its inner leg bears on the rods' ends. Its origin on the
    motor's axis."""

    process = "fdm"
    material = "asa"
    print_direction = (0, 1, 0)

    def build(self):
        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.legs = Box(12 * mm, 50 * mm, 42 * mm).at_each([Pose(x, 0 * mm, 0 * mm) for x in (-29 * mm, 29 * mm)])
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore", recess=25 * mm),  # M3x25s (4762 stops at 30)
                                 at=self.foot_points("bridge")).through(self.plate.top)
        self.allow("potential-overhang", on=self.foot_screws,
                   reason="a counterbore's floor on the side print: a 6.2mm round bridge, under 10mm")

    def checks(self):
        yield min_wall()


class BridgePlate(Axis, Part):
    """The motor's plate for the gantry (ASA beside the motor, printed flat): 70 x 50 x 5mm at z 42 to 47, made to
    the nema_motor card, and four counterbored M3 into the inserts in the two posts' tops. Its origin on the motor's
    axis."""

    process = "fdm"
    material = "asa"

    def build(self):
        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.post_screws_a = Holes(hole.clearance(M3, seat="counterbore"),
                                   at=[xyz(x=-29 * mm, y=y) for y in (-15 * mm, 15 * mm)]).through(self.plate.top)
        self.post_screws_b = Holes(hole.clearance(M3, seat="counterbore"),
                                   at=[xyz(x=29 * mm, y=y) for y in (-15 * mm, 15 * mm)]).through(self.plate.top)

    def checks(self):
        yield min_wall()


class BridgePost(Axis, Part):
    """One of the gantry's motor plate's two posts (ASA, printed upright on its toe): 12 x 50mm up to the plate's
    underside at z 42, two M3 inserts in its top for the plate, a toe 24mm long and 8mm thick under it with four
    counterbored M3 in a rectangle down into the base's inserts (two in a row would let the posts and the plate rack
    as a parallelogram)."""

    process = "fdm"
    material = "asa"
    toe = 90  # mm, along y
    on = 1  # the way its toe runs on along x, under the motor plate: toward the other post (inner: away from it)
    key = "post_a"

    def build(self):
        dz = self.geo.dz
        self.post = Box(12 * mm, 50 * mm, 42 * mm + dz).at(0 * mm, 0 * mm, -dz)
        self.toes = Box(24 * mm, self.toe * mm, FOOT_T).at(self.on * 6 * mm, 0 * mm, -dz)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y) for y in (-15 * mm, 15 * mm)]
                             ).through(self.post.top)
        self.toe_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"), at=self.foot_points(self.key)
                                 ).through(self.toe_top)

    def checks(self):
        yield min_wall()


class PostA(BridgePost):
    """The outer post (away from the rods)."""


class PostB(BridgePost):
    """The inner post, the rods' ends bearing on its face: its toe longer, so its screws clear the end block's
    foot."""

    toe = 112
    on = -1  # its toe runs outward, clear of the end block's foot
    key = "post_b"


class IdlerMount(Axis, Part):
    """The idler's mount: a pedestal up to the slider (50mm wide, so the rods' ends bear on it), two rails the slider
    runs between (0.2mm a side) and a 6mm lug 7mm past the slider's end, the M3 pull screw through it; on the gantry
    an 8mm foot 90mm wide under it, on the bed axis its four screws down through the pedestal; its origin under the
    idler's axis."""

    process = "fdm"

    def build(self):
        dz = self.geo.dz
        self.pedestal = Box(58 * mm, 50 * mm, SLIDER_Z + dz).at(3 * mm, 0 * mm, -dz)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm,
                                                                                                12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)
        if self.geo.tall:
            self.foot = Box(58 * mm, 90 * mm, FOOT_T).at(3 * mm, 0 * mm, -dz)
            self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        else:
            self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, SLIDER_Z), normal="+z")
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore", recess=None if self.geo.tall else 20 * mm),
                                 at=self.foot_points("mount")).through(self.foot_top)  # low: M3x25s, as the bridge's

    def checks(self):
        yield min_wall()


class IdlerSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it (dropped in from the top), 3mm in
    from its +x end, the pull screw's bore running on to 14mm (an M3x20's tip short of the axle's insert); an M3
    heat-set insert in its top for the idler's axle."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, SLIDER_Z)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 14 * mm,
                         at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.body.right)
        self.axle = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    def checks(self):
        yield min_wall()


class Carriage(Part):
    """The carriage (60 x 60 x 24mm, z 13 to 37, printed on its -x end), its origin on the axis: four LM8UU in
    shouldered press pockets, two from each end on each rod; a clamp tower on its top (z 37 to the belt's plane +
    3.5) with two printed tooth clamps."""

    process = "fdm"
    print_direction = (1, 0, 0)
    tower_w = 15

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        rods = [xyz(y=-ROD_Y, z=ROD_Z), xyz(y=ROD_Y, z=ROD_Z)]
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                  at=rods).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                   at=rods).through(self.body.right)
        self.tower = Box(60 * mm, self.tower_w * mm, TOWER_TOP - 37 * mm).at(0 * mm, R, 37 * mm)
        self.slot_a = Holes(mech.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.tower.top)
        self.slot_b = Holes(mech.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.tower.top)
        self.allow("potential-overhang", on=self.left_pockets,
                   reason="the lip in each pocket that opens on the bed: a 1.7mm ring")
        for slot in (self.slot_a, self.slot_b):
            self.allow("potential-overhang", on=slot,
                       reason="the slot's far end and its ridges' faces: 1.7mm and 0.75mm bridges")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)
        self.extra()

    def extra(self):
        pass

    def checks(self):
        yield min_wall()


class BeltAxis(Assembly):
    """One belt axis in its own frame: the rods in two end blocks, the motor on its bridge outboard of one, the idler
    on its tensioner outboard of the other, the belt clamped in the carriage at `pos` along the travel. Subclasses
    say its layout (`geo`), its towers' classes and what the carriage carries. W1: the motor states its stock lead
    (`Nema(17, 40*mm, lead="LEAD_17HS19")`) and may be turned on its shaft (`motor_turn`: its square of screws allows
    any quarter turn) so its lead leaves toward the board; its pulley keeps its own turn in the axis' frame."""

    pos: Length = 0 * mm  # the carriage's place on its travel
    geo = Geo(60)
    End, FixedEnd, Bridge, Mount, Carr = RightEnd, FixedEnd, MotorBridge, IdlerMount, Carriage
    PostA, PostB = None, None  # the gantry's motor plate stands on two posts
    motor_turn = 0 * deg  # W1: the motor turned on its shaft (its square of screws allows it), its lead's exit with it

    def build(self):
        g = self.geo
        towers = g.towers()
        zero = 0 * mm
        self.left_end = self.FixedEnd().at(towers["left_end"][0], zero, zero)
        self.right_end = self.End().at(towers["right_end"][0], zero, zero)
        self.rods = Rod(8 * mm, length=g.rod_len).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-g.end_x - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.bridge = self.Bridge().at(g.motor_x, zero, zero)
        if g.tall:
            self.post_a = self.PostA().at(towers["post_a"][0], zero, zero)
            self.post_b = self.PostB().at(towers["post_b"][0], zero, zero)
        # W1: its stock lead stated, the 17HS19's (typical for a generic NEMA 17-40: StepperOnline's 1000mm drawing)
        self.motor = Nema(17, 40 * mm, lead="LEAD_17HS19")
        joint(self.bridge.motor, self.motor.face, turn=self.motor_turn)
        self.pulley = Pulley(20)
        # turned 180deg on its shaft as the axis is laid out (less the motor's own turn): its hub's grub screws face
        # away from the belt's runs
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg - self.motor_turn)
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
        self.slide = mech.Slide(self.carriage, along="+x", range=(-g.half * mm, g.half * mm), at=self.pos,
                                carried=self.carried(), rides=[self.rods])
        # what the machine sweeps, checks and screws down, exported
        self.port("travel", self.slide)
        self.port("belt", self.belt)
        for name in ("carriage", "left_end", "right_end", "rods", "bearings", "bridge", "post_a", "post_b", "mount",
                     "motor", "pulley", "slider") + self.exports():
            if name in self.__dict__:
                self.port(name, getattr(self, name))

    def extras(self):
        pass

    def exports(self) -> tuple:
        return ()

    def carried(self) -> list:
        return [self.bearings]

    def checks(self):
        """The axis' own checks, measured in place: its drive, its rods' sag, the motor's and the tensioner's screws."""
        yield mech.drives_ok(self.motor, self.slide, via=self.belt, accel=ACCEL, speed=SPEED)
        yield mech.sag_ok(self.rods[0], self.slide)
        yield mech.sag_ok(self.rods[1], self.slide)
        yield screw_fits(M3, 8 * mm, through=self.bridge.screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 20 * mm, through=self.mount.pull, into=self.slider.nut)
        yield no_interference(self.motor, self.bridge)
        yield no_interference(self.slider, self.mount)
        if self.geo.tall:
            yield screw_fits(M3, 8 * mm, through=self.bridge.post_screws_a, into=self.post_a.inserts)
            yield screw_fits(M3, 8 * mm, through=self.bridge.post_screws_b, into=self.post_b.inserts)


# ---------------------------------------------------------------------------------------------------------------
# The pen axis: the carriage carries a pen sleeve and an SG90 pen lift.

SERVO = (-25 * mm, 32 * mm, 46 * mm)  # the SG90's shaft axis, on the carriage at travel 0: x along it
PEN = (16 * mm, 40 * mm)  # the pen's axis on the carriage at travel 0
SLEEVE_R = 9.5 * mm  # the sleeve's tube: Ø19, a Ø12.2 bore for pens 8 to 12mm
LEAD_X = SERVO[0] + 4 * mm  # W1: the servo's lead leaves its case's far end 4mm over its base (Servo's `lead`)
PEN_BORE = 12.2 * mm


class PenCarriage(Carriage):
    """The pen axis's carriage: on its +y side an ear with the pen sleeve's slide bore and, on top, the SG90's pocket
    (the servo laid along +x, its tabs on the pocket's face, two M2 into pilots). W1: a slot from the pocket's end
    through its back wall for the servo's lead (its case's far end, 4mm over its base: Servo's `lead`), and the
    junction behind it (`servo_join`, n +y, the way the run goes on: the servo's lead ends there, its cable to the
    board starts there): a 2.54mm housing (HARWIN_254, the catalogue's nearest to the SG90's own 2.54mm plug; its 4
    pins against the servo's 3 cores) on the block's back face, straight ahead of the lead, which can't turn there
    (a stock lead lies at 10 x d, R40)."""

    def extra(self):
        px, py = PEN
        _, sy, sz = SERVO
        self.ear = Box(60 * mm, 30 * mm, 24 * mm).at(0 * mm, 45 * mm, 13 * mm)
        self.sleeve_bore = Holes(hole.bore(2 * SLEEVE_R, fit="slide"), at=[xyz(x=px, y=py)]).through(self.ear.top)
        mid = sy + 5.45 * mm  # the servo's body centre along y: its shaft 5.9mm from one end of 22.7mm
        self.servo_block = Box(22 * mm, 36 * mm, 19 * mm).at(-19 * mm, 38 * mm, 37 * mm)
        mouth = Sketch.rect(23.3 * mm, 12.8 * mm).on(self.servo_block.right, offset=xyz(y=mid, z=sz))
        self.servo_pocket = Extrude(mouth, 17.5 * mm, cut=True)  # the body, 0.3mm clear all round
        tabs = [xyz(y=mid - 13.55 * mm, z=sz), xyz(y=mid + 13.55 * mm, z=sz)]  # the tab holes, 27.1mm apart
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 6 * mm, at=tabs).through(self.servo_block.right)
        # W1: the lead's slot from the pocket's end out through the block's back face, 8.5mm along x (the SG90's
        # 7.6mm plug threads through) by 5mm (the lead's 4mm), from the pocket's floor: clear of the tab's pilot
        end, back = mid + 11.65 * mm, 56 * mm  # the pocket's +y end and the block's back face
        slot = Sketch.rect(8.5 * mm, 5 * mm).on(self.servo_block.back, offset=xyz(x=-21.25 * mm, z=sz))
        self.lead_slot = Extrude(slot, back - end + 0.5 * mm, cut=True)
        self.allow("potential-overhang", on=self.lead_slot,
                   reason="the lead slot's roof as printed (on the carriage's -x end): a 5mm bridge")
        self.servo_join_frame = Datum.frame(at=(LEAD_X, back + 2 * mm, sz), normal="+y")
        self.port("servo_join", self.servo_join_frame, hardware=HARWIN_254)
        self.allow("thin-wall", on=self.servo_pilots, with_=self.servo_pocket, reason=_PILOTS)

    def checks(self):
        yield from super().checks()
        yield min_wall(1 * mm, on=[self.servo_pilots, self.servo_pocket])  # _PILOTS


# the tab's M2 pilots sit 1.1mm from the servo pocket's ends (the SG90's 27.1mm tab holes against its 22.7mm body
# in a 0.3mm-clear pocket): held to the forming screw's own pilot wall, 1mm (EJOT), not the 1.2mm print wall
_PILOTS = "the servo tab's pilots 1.1mm from the pocket: the M2 forming screw's 1mm pilot wall (EJOT)"


class PenSleeve(Part):
    """The pen's sleeve (printed on its top): a Ø19 tube in the carriage's slide bore, a Ø12.2 bore for the pen held
    by two M3 grub screws on one side (the pen pressed to the far wall: Ø8 to 12 pens); a collar out over the horn's
    arm, 0.9mm above it when the arm lies level."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        px, py = PEN
        sx, sy, sz = SERVO
        top = sz + 7 * mm
        self.tube = Cylinder(SLEEVE_R, top - 15 * mm).at(px, py, 15 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(sx + 32 * mm, sy + 8 * mm, sz + 3 * mm)
        self.bore = Holes(hole.bore(PEN_BORE, fit="slide")).through(self.tube.top)
        bx = px + SLEEVE_R
        self.boss = Box(6 * mm, 7 * mm, top - 38 * mm).at(bx, py, 38 * mm)
        self.grub_a_frame = Datum.frame(at=(bx + 3 * mm, py, 42 * mm), normal="+x")
        self.grub_b_frame = Datum.frame(at=(bx + 3 * mm, py, 49 * mm), normal="+x")
        self.grub_a_hole = Holes(hole.pilot(M3, kind="forming"), 7 * mm).through(self.grub_a_frame)
        self.grub_b_hole = Holes(hole.pilot(M3, kind="forming"), 7 * mm).through(self.grub_b_frame)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(M3))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


class Pen(Part):
    """A Ø12 x 130mm pen (assumed: plotters take 8 to 12mm pens; the largest), its tip 0.5mm over the paper."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(6 * mm, 130 * mm).at(PEN[0], PEN[1], 0.5 * mm)


# ---------------------------------------------------------------------------------------------------------------
# The bed axis: the carriage carries a deck, and on it the paper bed.

DECK_Z = TOWER_TOP  # the deck's underside, on the tower's top
DECK_T = 8 * mm
BED_T = 4 * mm  # the paper bed: 4mm hardboard, bought, cut to size
BED_Z = DECK_Z + DECK_T  # the bed's underside
PAPER_Z = BED_Z + BED_T  # the paper's level: the gantry's z 0
TOWER_X = 25 * mm  # the deck's screws into the tower: x ±25 (the tower is 60mm long, its slots end at ±20)
DECK_L, DECK_W = 80 * mm, 110 * mm
DECK_Y = 45 * mm  # the deck's corner inserts for the bed at y ±45, x ±30
BED_L, BED_W = 220 * mm, 125 * mm  # along the travel and across it


class BedCarriage(Carriage):
    """The bed axis's carriage: two M3 inserts in the tower's top for the deck (x ±25, 5mm past the slots' ends)."""

    tower_w = 16  # 8mm round an M3 insert's 4.2mm hole, its teardrop point included

    def extra(self):
        self.deck_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]
                                  ).through(self.tower.top)


class Deck(Part):
    """The bed's deck (printed flat): 80 x 110 x 8mm on the carriage's tower, two M3 counterbored down into the
    tower's inserts (over the belt's clamps once the belt is in), four M3 inserts at its corners for the bed."""

    process = "fdm"

    def build(self):
        self.plate = Box(DECK_L, DECK_W, DECK_T).at(0 * mm, 0 * mm, DECK_Z)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]
                            ).through(self.plate.top)
        self.corner_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=y) for x in (-30 * mm, 30 * mm)
                                                                 for y in (-DECK_Y, DECK_Y)]).through(self.plate.top)

    def checks(self):
        yield min_wall()


class Bed(Part):
    """The paper bed: 220 x 125 x 4mm hardboard (bought, cut to size; entered as plywood: aicad has no hardboard) on
    the deck, four M3 flat heads into the deck's corner inserts, two 12mm access holes over the deck's screws; the
    A6 sheet (148 x 105) lies on it."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(BED_L, BED_W, BED_T).at(0 * mm, 0 * mm, BED_Z)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[xyz(x=x, y=y) for x in (-30 * mm, 30 * mm) for y in (-DECK_Y, DECK_Y)]
                            ).through(self.board.top)
        self.access = Holes(12 * mm, at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]).through(self.board.top)


# ---------------------------------------------------------------------------------------------------------------
# The two axes. A6 is 105 x 148mm: X (the pen) travels ±52.5, Y (the bed) ±74.

X_GEO = Geo(52.5, drop=PAPER_Z.value)  # the gantry: standing on the base, its z 0 the paper's level
Y_GEO = Geo(74)  # the bed axis: on the base


class XEnd(RightEnd):
    geo = X_GEO


class XFixedEnd(FixedEnd):
    """The gantry's left block. W2: the servo cable's tie slot in its back face is the pen axis' (`clip_in`)."""

    geo = X_GEO


class XPostA(PostA):
    geo = X_GEO


class XPostB(PostB):
    """The gantry's inner post. W2: the servo cable's tie slot in its toe's top is the pen axis' (`clip_toe`)."""

    geo = X_GEO


class XMount(IdlerMount):
    geo = X_GEO


class YEnd(RightEnd):
    geo = Y_GEO


class YFixedEnd(FixedEnd):
    geo = Y_GEO


class YBridge(MotorBridge):
    geo = Y_GEO


class YMount(IdlerMount):
    geo = Y_GEO


class PenAxis(BeltAxis):
    """The pen axis (X, the fixed gantry): the carriage carries the SG90 pen lift, the sleeve and the pen. Exports
    the lift (`lift`: the horn's swing) and the pen's follower (`pen`), the servo and the sleeve; W1: the servo
    cable's junction on the carriage (`servo_join`) and its clips on the left end block (`clip_in`) and the inner
    post's toe (`clip_toe`), forwarded for the machine's cables. Its motor's lead leaves along -y as built, toward the
    board in front of the posts."""

    up: Angle = 0 * deg  # the horn's angle: 0 the pen down, 30deg up
    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = XEnd, XFixedEnd, BridgePlate, XMount, PenCarriage
    PostA, PostB = XPostA, XPostB

    def extras(self):
        t = self.pos
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(t + sx, sy, sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.up)
        self.sleeve = PenSleeve().at(t, 0 * mm, self.raised())
        self.marker = Pen().at(t, 0 * mm, self.raised())  # the pen itself; "pen" names its lift's follower
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.up,
                                rides=[self.servo])
        self.follow = mech.Follower(self.sleeve, along="+z", rides_on=self.swing, carried=[self.marker],
                                    stop=-self.raised())
        self.port("lift", self.swing)
        self.port("pen", self.follow)
        # W1: the servo cable's junction and clips, for the machine's cables. W2: each clip a printed tie slot for an
        # HT_T18R (2.9 x 1.5mm slots): in the left block's back face, 6.5mm in from its outer edge and 47.5mm under
        # its top, where the cable from the carriage meets it (its span across X turns at R22 at every pose there),
        # the cable on down the face; and in the inner post's toe behind the post, the cable laid along it toward the
        # gap between the two posts' toes, under the motor. A push mount would stand its barbs in the base under the
        # toe; an adhesive clip there would sit on a face printed up, not on the bed. Why these places, measured:
        # clip_in's z -8.5 is 1mm lower than W1's -7.5 because at -7.5 the span across X, from the carriage to the
        # block, is 64.9mm at the far end of the carriage's travel (x_travel -52.5mm) where its R22 turn needs 65mm
        # (turn fails); clip_toe's x -13.5 is not forced: it puts the slots in the toe's outer half, 3.05mm from its
        # outer edge (the post's thinnest wall, over the 1.2mm min_wall), and -3.5 builds clean too
        self.port("servo_join", self.carriage.servo_join)
        self.clip_in = Clip("TIE_SLOT", on=self.left_end, face="+y", at=xyz(x=-3.5 * mm, z=-8.5 * mm), along="z",
                            tie="HT_T18R")
        self.clip_toe = Clip("TIE_SLOT", on=self.post_b, face="+z", at=xyz(x=-13.5 * mm, y=37 * mm), along="x",
                             tie="HT_T18R")
        self.port("clip_in", self.clip_in)
        self.port("clip_toe", self.clip_toe)

    def raised(self) -> Length:
        """How far the horn's arm, at `up`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
        collar's underside, 3mm over the axis."""
        a = math.radians(self.up.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def exports(self) -> tuple:
        return ("servo", "sleeve")

    def carried(self) -> list:
        return [self.bearings, self.servo, self.horn, self.sleeve, self.marker]

    def checks(self):
        yield from super().checks()
        yield mech.lifts_ok(self.servo, self.follow)
        yield screw_fits(M2, 8 * mm, through=self.servo.tab_holes, into=self.carriage.servo_pilots)
        yield no_interference(self.servo, self.carriage)
        yield no_interference(self.sleeve, self.carriage)


class BedAxis(BeltAxis):
    """The bed axis (Y, the moving bed): the carriage carries the deck and the paper bed (exported). W1: its motor is
    turned half round on its shaft, so its lead leaves along the machine's -x, toward the board (as built it left
    along +x, away from it; along y its bridge's legs stand in the way)."""

    geo = Y_GEO
    End, FixedEnd, Bridge, Mount, Carr = YEnd, YFixedEnd, YBridge, YMount, BedCarriage
    motor_turn = 180 * deg  # W1: its lead leaves along -x, toward the board (as built it left along +x)

    def extras(self):
        zero = 0 * mm
        self.deck = Deck().at(self.pos, zero, zero)
        self.bed = Bed().at(self.pos, zero, zero)

    def exports(self) -> tuple:
        return ("deck", "bed")

    def carried(self) -> list:
        return [self.bearings, self.deck, self.bed]

    def checks(self):
        yield from super().checks()
        yield screw_fits(M3, 10 * mm, through=self.deck.screws, into=self.carriage.deck_inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.bed.screws, into=self.deck.corner_inserts)
        yield no_interference(self.deck, self.carriage)
