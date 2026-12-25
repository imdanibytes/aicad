"""One X axis of a pen plotter, printed in PETG and ASA (G2b's reference example): a NEMA 17 drives a GT2 belt over
a 20T pulley and a 20T idler; the belt's two ends are clamped in the carriage, which runs on two 8mm rods and four
LM8UU over 120mm; an SG90 on the carriage lifts the pen, and gravity lowers it. Every bought part is a catalogue part.
`aicad build parts/axis.py -o travel=60mm` moves the carriage (-60 to 60mm); `-o lift=30deg` lifts the pen (the
horn turned 30deg up, the sleeve and pen raised by what it lifts: 4.82mm).

Intake (assumed: this is an example): one axis of an A4 pen plotter (a second, crossing it, is the same again), a
pen and its sleeve (17g) on a carriage; 200mm/s and 2000mm/s² (typical of hobby plotters); a NEMA 17-40
stepper, a GT2 6mm belt, two 8mm rods and four LM8UU; an SG90 servo; PETG on a 0.4mm nozzle, ASA for the part on the
motor (it runs at about 50C, where PETG keeps half its strength); M3 and M2 screws, M3 heat-set inserts.
Options: a belt (chosen: fast, quiet, and the axis is horizontal, so it need not hold up a load unpowered) or a lead
screw (slower, it holds a vertical axis: examples/stage); the belt open, its ends clamped in the carriage (chosen:
Gates' "reciprocating carriage drives") or a closed loop (for shaft-to-shaft drives); the motor and the idler
outboard of the rods' end blocks (chosen: the rods then pass no motor, and the belt runs above the end blocks) or
between them (the motor's body then sits in the rods' way); a servo pen lift (chosen: gravity lowers the pen, so the
servo only lifts) or a solenoid.
Printing: the end blocks, the idler's mount and slider upright, their horizontal bores teardrops (the mount's insert
holes' 4.2mm roofs short bridges, allowed); the motor bridge on its side (print_direction +y: its legs bend in their
layers under the belt's pull; its pilot a slide bore, a teardrop); the carriage on its -x end, so the LM8UU pockets,
the servo's pocket and its pilots print upright (the lower pockets' lips, 1.7mm rings, and the clamp slots' far ends
and ridges, under 2mm, are short bridges, allowed on those features), its sleeve bore a teardrop; the sleeve on its
top.
Layout: x along the axis, z up, the base's top at z 0; the rods at y ±20, z 25, free over 200mm between the end
blocks (x ±100 to ±120), running on to bear on the motor bridge's inner leg (x -120) and the idler mount's
pedestal (x 124); the motor at x -155 under a bridge, the idler at x 150, both screwed down to the board from below
(four M3 each into inserts); the belt's plane at z 57 (the pulley 3mm up its shaft, so its hub's grub screws clear
the bridge's plate).

building-mechanisms: bought-in (aicad.parts throughout: Nema, Pulley, Idler, Rod, LinearBearing, Servo, ServoHorn,
Foot; the horn's sizes and the pen are assumed, labelled so; the servo's pocket takes the tabs' 15.9 to 17mm
spread, the tabs bearing on its face: on a 15.9mm servo the horn sits 1.1mm further in, its arm still under the
collar); guide-rods (the front rod pressed in the left end block, the rest in slide bores: one fixed, one floating;
the bearings in shouldered press pockets, two from either end of each rod's bore, under seat 12mm); lead-screw
(none: a belt axis); motor-mount (the nema_motor card: the pilot through the bridge's 5mm plate, four M3x8 through
it, 3mm into the motor's 4.5mm threads; ASA); stroke (mech.Slide over -60 to 60mm, the bearings, the servo, the
horn, the sleeve and the pen carried, the rods riding: turns re-solves the belt at every step); reach (the motor's
screws, the pull screw, the servo's tab screws and the sleeve's grub screws, the last two with the carriage at
travel 0, at=x.to(0 * mm): at 60mm the right end block is in the hand's way; the pulley's grub screws, the pulley
turned 180deg on its shaft so they face away from the belt's runs); nut-traps (the slider's M3 nut, captive, dropped
in from the top before the idler goes on); load-path (holds on the belt loop passes: the rods carry the belt's pull
between the towers at their own height, the board holds the towers down at each screw group (their screws rated as
its support; the plywood under their heads has no strength data, said), the loop closes 0.023mm, the worst member at
x0.038 of its allowable; the mount is a solid block, L/d about 1, its needs-fea allowed; belt_ok's frame rule passes
with 0.047mm of slack against 24mm of take-up; the carriage rides on its bearings; the motor hangs on its four M3,
their heads bearing down on the plate: the print is in compression, the threads in the motor's metal); belt (an
open GT2 belt in two printed tooth clamps on the carriage's tower, 8 teeth each, no screw: the belt is pressed into
the slots; belt_ok passes: 10 teeth in mesh, 642mm to cut; its tensioner the idler's slider, a Slide locked by the
M3x25 pull screw, its 12mm of range taking up 24mm of belt against belt_ok's 7.69mm); drive-sizing (drives: 29.4mN·m
needed at 300rpm against 331 available, inertia ratio 1.8, no warning; sag 0.00708mm on each rod; every mass read
from the parts, none typed); pen-lift (mech.Swing on the horn over 0 to 30deg, mech.Follower on the sleeve: the pen
rises 4.82mm and rests just over the paper at 0deg, clear of the horn, so lifts passes with no servo-preload
warning); cables (none modelled: one axis alone; examples/plotter routes the machine's)."""
import math

from aicad import (M2, M3, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, deg,
                   M3_HEATSET, hole, joint, min_wall, mm, no_interference, reach, s, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits import mech, structure
from aicad.kits.mech import LM8UU, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn
from aicad.parts import Foot, set_screw

MOTOR = nema_motor.face(17)
PLANE = 57 * mm  # the belt's plane: the pulley 3mm up its shaft, its hub's grub screws clear of the motor bridge
R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y, where the carriage's clamps hold it
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line
ROD_Y, ROD_Z = 20 * mm, 25 * mm  # the rods' axes: y ±20, z 25
END_X = 100 * mm  # the end blocks' inner faces at x ±100: the rods' free span 200mm
MOTOR_X, IDLER_X = -155 * mm, 150 * mm  # outboard of the end blocks
SERVO = (-25 * mm, 32 * mm, 46 * mm)  # the SG90's shaft axis, on the carriage at travel 0: x along it
PEN = (16 * mm, 40 * mm)  # the pen's axis on the carriage at travel 0
SLIDER_Z = PLANE - 4.25 * mm - 10 * mm  # the slider's underside: the idler on its 10mm top, its belt port on PLANE


class Base(Part):
    """A 400 x 100 x 6mm plywood board under z 0 (bought, cut to size): the paper lies on it under the pen; four M3
    clearance holes under each tower, screwed up from below into the towers' inserts at the bench, before the board
    stands on its feet."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(400 * mm, 100 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
        self.bridge_holes = Holes(hole.clearance(M3), at=[xyz(x=MOTOR_X + x, y=y) for x in (-29 * mm, 29 * mm)
                                                          for y in (-15 * mm, 15 * mm)]).through(self.under)
        self.mount_holes = Holes(hole.clearance(M3), at=[xyz(x=IDLER_X + 3 * mm + x, y=y) for x in (-20 * mm, 20 * mm)
                                                         for y in (-15 * mm, 15 * mm)]).through(self.under)


class EndBlock(Part):
    """A 20 x 70 x 40mm block holding the rods' ends in slide bores (floating), printed on its base."""

    process = "fdm"
    fixed = False

    def build(self):
        self.block = Box(20 * mm, 70 * mm, 40 * mm)
        front = "press" if self.fixed else "slide"
        self.front_bore = Holes(hole.bore(8 * mm, fit=front), at=[xyz(y=-ROD_Y, z=ROD_Z)]).through(self.block.left)
        self.back_bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=ROD_Y, z=ROD_Z)]).through(self.block.left)

    def checks(self):
        yield min_wall()


class FixedEnd(EndBlock):
    """The left end block: the front rod pressed (fixed), the back rod sliding (floating), so the pair never binds."""

    fixed = True


class Carriage(Part):
    """The carriage (60 x 60 x 24mm, z 13 to 37, printed on its -x end), its origin on the axis at x = travel: four
    LM8UU in shouldered press pockets, two from each end on each rod; a clamp tower on its top (z 37 to the belt's
    plane + 3.5) with two printed tooth clamps; on its +y side an ear with the pen sleeve's slide bore and, on top, the SG90's
    pocket (the servo laid along +x, its tabs on the pocket's face, two M2 into pilots)."""

    process = "fdm"
    print_direction = (1, 0, 0)

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        self.ear = Box(60 * mm, 26 * mm, 24 * mm).at(0 * mm, 43 * mm, 13 * mm)
        rods = [xyz(y=-ROD_Y, z=ROD_Z), xyz(y=ROD_Y, z=ROD_Z)]
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                  at=rods).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                   at=rods).through(self.body.right)
        self.tower = Box(60 * mm, 15 * mm, PLANE + 3.5 * mm - 37 * mm).at(0 * mm, R, 37 * mm)
        self.slot_a = Holes(mech.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.tower.top)
        self.slot_b = Holes(mech.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.tower.top)
        self.sleeve_bore = Holes(hole.bore(16 * mm, fit="slide"), at=[xyz(x=PEN[0], y=PEN[1])]).through(self.ear.top)
        _, sy, sz = SERVO
        mid = sy + 5.45 * mm  # the servo's body centre along y: its shaft 5.9mm from one end of 22.7mm
        self.servo_block = Box(22 * mm, 36 * mm, 19 * mm).at(-19 * mm, 38 * mm, 37 * mm)
        mouth = Sketch.rect(23.3 * mm, 12.8 * mm).on(self.servo_block.right, offset=xyz(y=mid, z=sz))
        self.servo_pocket = Extrude(mouth, 17.5 * mm, cut=True)  # the body, 0.3mm clear all round
        tabs = [xyz(y=mid - 13.55 * mm, z=sz), xyz(y=mid + 13.55 * mm, z=sz)]  # the tab holes, 27.1mm apart
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 6 * mm, at=tabs).through(self.servo_block.right)
        self.allow("potential-overhang", on=self.left_pockets,
                   reason="the lip in each pocket that opens on the bed: a 1.7mm ring")
        for slot in (self.slot_a, self.slot_b):
            self.allow("potential-overhang", on=slot,
                       reason="the slot's far end and its ridges' faces: 1.7mm and 0.75mm bridges")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)

    def checks(self):
        yield min_wall()


class MotorBridge(Part):
    """The motor's bridge (ASA beside the motor, printed on its side so its legs bend in their layers): a 5mm plate at
    z 42 to 47 on two 12mm legs at x ±29, made to the nema_motor card (the pilot through, a slide bore; four M3 in
    plain clearance holes from the top into the motor's threads, their heads on the plate); two M3 inserts in each
    foot for the board's screws; its inner leg bears on the rods' ends. Its origin on the motor's axis."""

    process = "fdm"
    material = "asa"
    print_direction = (0, 1, 0)

    def build(self):
        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.legs = Box(12 * mm, 50 * mm, 42 * mm).at_each([Pose(x, 0 * mm, 0 * mm) for x in (-29 * mm, 29 * mm)])
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.feet = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=y) for x in (-29 * mm, 29 * mm)
                                                          for y in (-15 * mm, 15 * mm)]).through(self.feet)

    def checks(self):
        yield min_wall()


class IdlerMount(Part):
    """The idler's mount: a pedestal up to the slider (50mm wide, so the rods' ends bear on it), two rails the slider
    runs between (0.2mm a side) and a 6mm lug 7mm past the slider's end, the M3 pull screw through it; four M3 inserts
    in its base for the board's screws; its origin under the idler's axis."""

    process = "fdm"

    def build(self):
        self.pedestal = Box(58 * mm, 50 * mm, SLIDER_Z).at(3 * mm, 0 * mm, 0 * mm)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm,
                                                                                                12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)
        self.feet = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=3 * mm + x, y=y) for x in (-20 * mm, 20 * mm)
                                                          for y in (-15 * mm, 15 * mm)]).through(self.feet)
        self.allow("potential-overhang", on=self.inserts, reason="the insert holes' 4.2mm roofs: short bridges")

    def checks(self):
        yield min_wall()


class IdlerSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it (dropped in from the top), 3mm in
    from its +x end, the pull screw's bore running on to 20mm."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, SLIDER_Z)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.body.right)

    def checks(self):
        yield min_wall()


class PenSleeve(Part):
    """The pen's sleeve (printed on its top): a Ø16 tube in the carriage's slide bore, a Ø10 pen in its own, held by
    two M3 grub screws; a collar out over the horn's arm, 0.9mm above it when the arm lies level."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        px, py = PEN
        sx, sy, sz = SERVO
        top = sz + 7 * mm
        self.tube = Cylinder(8 * mm, top - 15 * mm).at(px, py, 15 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(sx + 32 * mm, sy + 8 * mm, sz + 3 * mm)
        self.bore = Holes(hole.bore(10 * mm, fit="slide")).through(self.tube.top)
        self.boss = Box(6 * mm, 7 * mm, top - 38 * mm).at(px + 8 * mm, py, 38 * mm)
        self.grub_a_frame = Datum.frame(at=(px + 11 * mm, py, 42 * mm), normal="+x")
        self.grub_b_frame = Datum.frame(at=(px + 11 * mm, py, 49 * mm), normal="+x")
        self.grub_a_hole = Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(self.grub_a_frame)
        self.grub_b_hole = Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(self.grub_b_frame)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(M3))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


class Pen(Part):
    """A Ø10 x 130mm pen (assumed: plotters take 8 to 12mm pens), its tip 0.5mm over the base: just over the
    paper."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(5 * mm, 130 * mm).at(PEN[0], PEN[1], 0.5 * mm)


class PlotterAxis(Assembly):
    travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = Base()
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -6 * mm) for x in (-190 * mm, 190 * mm)
                                            for y in (-40 * mm, 40 * mm)])
        self.left_end = FixedEnd().at(-END_X - 10 * mm, 0 * mm, 0 * mm)
        self.right_end = EndBlock().at(END_X + 10 * mm, 0 * mm, 0 * mm)
        self.rods = Rod(8 * mm, length=244 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-END_X - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.bridge = MotorBridge().at(MOTOR_X, 0 * mm, 0 * mm)
        self.motor = Nema(17, 40 * mm)
        joint(self.bridge.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.mount = IdlerMount().at(IDLER_X, 0 * mm, 0 * mm)
        self.slider = IdlerSlider().at(IDLER_X, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(IDLER_X, 0 * mm, SLIDER_Z + 10 * mm)
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        t = self.travel
        self.carriage = Carriage().at(t, 0 * mm, 0 * mm)
        self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(t + x, y, ROD_Z) for x in (-30 * mm, 6 * mm) for y in (-ROD_Y, ROD_Y)])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(t + sx, sy, sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.sleeve = PenSleeve().at(t, 0 * mm, self.raised())
        self.pen = Pen().at(t, 0 * mm, self.raised())
        self.allow("needs-fea", reason="the idler's mount is a solid block (L/d about 1): no beam to read, and the "
                                       "frame round it holds")

    def raised(self) -> Length:
        """How far the horn's arm, at `lift`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
        collar's underside, 3mm over the axis."""
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def slide(self):
        return mech.Slide(self.carriage, along="+x", range=(-60 * mm, 60 * mm), at=self.travel,
                          carried=[self.bearings, self.servo, self.horn, self.sleeve, self.pen], rides=[self.rods])

    def checks(self):
        x = self.slide()
        swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                           rides=[self.servo])
        pen = mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.pen], stop=-self.raised())
        yield from mech.belt_ok(self.belt, slide=x)
        yield mech.turns_ok(self, x)
        yield mech.turns_ok(self, [swing, pen])
        yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
        yield mech.sag_ok(self.rods[0], x)
        yield mech.sag_ok(self.rods[1], x)
        yield mech.lifts_ok(self.servo, pen)
        yield screw_fits(M3, 8 * mm, through=self.bridge.screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 25 * mm, through=self.mount.pull, into=self.slider.nut)
        yield screw_fits(M2, 8 * mm, through=self.servo.tab_holes, into=self.carriage.servo_pilots)
        yield reach(self.bridge.screws)
        yield reach(self.mount.pull)
        yield reach(self.servo.tab_holes, at=x.to(0 * mm))
        yield reach([self.sleeve.grub_a, self.sleeve.grub_b], at=x.to(0 * mm))
        yield reach([self.pulley.grub_a, self.pulley.grub_b])
        yield structure.holds_ok(self.bridge, self.rods, self.mount, loads=self.belt, supports=structure.Support(self.base))
        yield screw_fits(M3, 12 * mm, through=self.base.bridge_holes, into=self.bridge.inserts)
        yield screw_fits(M3, 12 * mm, through=self.base.mount_holes, into=self.mount.inserts)
        # screwed up from under the board at the bench, before it stands on its feet: the desk would block them
        yield reach(self.base.bridge_holes, desk=False)
        yield reach(self.base.mount_holes, desk=False)
        yield no_interference(self.motor, self.bridge)
        yield no_interference(self.slider, self.mount)
        yield no_interference(self.servo, self.carriage)
        yield no_interference(self.sleeve, self.carriage)


__main_part__ = PlotterAxis
