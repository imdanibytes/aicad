"""The D1 recipes (spec §6), each as the skills' resources write it, built by tests/skills/test_fitting_recipes.py; the G2b
recipes after them (G2b spec §6), built by tests/skills/test_belt_axis_recipes.py; the E1 recipe (E1 spec §7), built by
tests/skills/test_belt_loop_recipe.py; the A1 recipe (A1 spec §7), built by tests/skills/test_two_axes_recipe.py; the R1 recipe
(R1 spec §5), built by tests/skills/test_ballscrew_axis_recipe.py; the R2 recipe last (a router's tool tip), a project file on
examples/router, built in a copy of it by tests/skills/test_tool_tip_recipe.py."""
from aicad import (M3, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, N, Part, Pose, Sketch, Stack, check, deg,
                   hole, joint, min_wall, mm, reach, s, screw_fits, xyz)
from aicad.kits import structure
from aicad.cards import nema_motor
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits import mech
from aicad.kits.mech import (B608, LM8UU, BallNut, BallScrew, Carriage, Coupler, EndSupport, Idler, LeadScrew, Nema,
                             Pulley, Rail, Rod, Servo, ServoHorn)

MOTOR = nema_motor.face(17)


class RodBlock(Part):
    """Guide rods: one rod fixed (a press seat), the other floating (a slide bore 0.4mm over): the pair never binds.
    The fixed rod clamped: a 1mm slit from the block's end through its bore and past the clamp screw (x -40 to -8),
    and an M3 across the slit into a captive nut dropped in from the top."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 20 * mm, 16 * mm)
        self.fixed = Holes(hole.bore(8 * mm, fit="press"), 12 * mm, at=[xyz(x=-26 * mm, y=0 * mm)]).through(self.block.top)
        self.floating = Holes(hole.bore(8 * mm, fit="slide"), 12 * mm, at=[xyz(x=26 * mm, y=0 * mm)]).through(
            self.block.top)
        self.slit = Extrude(Sketch.rect(32 * mm, 1 * mm).on(self.block.top, offset=xyz(x=-24 * mm, y=0 * mm)), 16 * mm,
                            cut=True)
        self.allow("hole-edge", on=self.fixed, reason="the clamp's slit opens the fixed rod's bore by design")
        self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)],
                           until="all").through(self.block.front)


class BearingHousing(Part):
    """LM8UU retention: two press pockets from either end with a 4mm lip between (shoulder=True): no clip, no glue."""

    process = "fdm"

    def build(self):
        self.body = Box(24 * mm, 24 * mm, 52 * mm)
        self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.top)
        self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.bottom)
        self.allow("potential-overhang", on=self.lower, reason="the lip under the lower pocket: a 1.7mm ring")


class MotorMount(Part):
    """A motor mount: a plate made to the card, the pilot through it, the screws counterbored from below."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 8 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]
                            ).through(self.plate.bottom)
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("seat", self.face)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)


class MotorAndScrew(Assembly):
    """The lead screw fixed at one end only: the motor's coupler holds it, its free end hanging (a loose guide below);
    the coupler turned so its set screws face the open side."""

    def build(self):
        self.mount = MotorMount()
        self.motor = Nema(17)
        joint(self.mount.seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a, turn=-90 * deg)
        self.screw = LeadScrew("Tr8x2", 100 * mm)
        joint(self.coupler.seat_b, self.screw.top)

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.mount.screws, into=self.motor.screw_holes)
        yield reach(self.mount.screws)
        yield reach([self.coupler.set_a, self.coupler.set_b])


class Lid(Part):
    """A board above a part that fills the footprint: its standoffs hang from the lid (printed lid-down), not from
    the floor."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.top = Box(60 * mm, 40 * mm, 2 * mm)
        self.posts = Box(6 * mm, 6 * mm, 8 * mm).on(self.top.bottom).at_each(
            [xyz(x=x * mm, y=y * mm) for x in (-20, 20) for y in (-12, 12)])


class ShaftStack(Part):
    """A shaft's axial stack with 608 shoulders: a Stack of the bearing, a spacer as wide as NSK's minimum shoulder
    (10mm) and under its inner ring's 12.2mm, and the next bearing."""

    process = "fdm"
    STACK = Stack(lower=B608.width, spacer=4 * mm, upper=B608.width)
    spacer_r: Length = 5.5 * mm

    def build(self):
        self.spacer = Cylinder(self.spacer_r, self.STACK["spacer"][1] - self.STACK["spacer"][0])
        self.bore = Holes(hole.bore(8 * mm, fit="slide")).through(self.spacer.top)

    def checks(self):
        d = 2 * self.spacer.r * mm  # the spacer's diameter, read off the cylinder it is built from
        yield check(f"the spacer ({d}) bears on the inner rings only (10 to 12.2mm)",
                    B608.shaft_shoulder <= d <= B608.shaft_shoulder_max)


# --- G2b: belts and the pen lift ------------------------------------------------------------------------------------

R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line


class BeltCarriage(Part):
    """A carriage over the top run, a toothed clamp at each end (ridges on -v, toward the pulleys' centres)."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 2.5 * mm)
        self.clamp_a = Holes(mech.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(mech.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class IdlerSlider(Part):
    """The idler's slider: the tensioner's slide moves it (a slot and a pull screw in a real design)."""

    process = "fdm"

    def build(self):
        self.body = Box(20 * mm, 24 * mm, 4 * mm).at(0 * mm, 0 * mm, -5 * mm)


class BeltAxis(Assembly):
    """One belt axis: a stepper and a 20T pulley at x -150, a 20T idler on a tensioner at x 150, the belt clamped at
    the carriage; the belt's plane at z 10."""

    def build(self):
        self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.slider = IdlerSlider().at(150 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
        self.carriage = BeltCarriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield mech.turns_ok(self, travel)
        yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, travel)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)


class ClampedCarriage(Part):
    """Two printed tooth clamps on the top run (y = R): each slot dropped into the carriage's top, its ridges on its -v
    wall (toward the pulleys' centres, where the belt's teeth face), its centre clamp_pitch_offset under the run."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 12 * mm, 10 * mm).at(0 * mm, R, 3.5 * mm)
        self.a_slot = Holes(mech.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.b_slot = Holes(mech.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("clamp_a", self.a_slot)
        self.port("clamp_b", self.b_slot)

    def checks(self):
        yield min_wall()


class RodAlongY(Assembly):
    """A rod, a stepper and an SG90 laid along +y: axis= lays each part's own +z along it."""

    def build(self):
        self.rod = Rod(8 * mm, length=100 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="+y")
        self.motor = Nema(17).at(60 * mm, 0 * mm, 30 * mm, axis="+y")
        self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=90 * deg)


class TensionSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler (the belt's plane at z 10): an M3 nut captive in it, dropped
    in from the top (slot="+v": up, on its +x face), 3mm in from its +x end; the pull screw's bore runs on to 20mm."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -4.25 * mm)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=0.75 * mm)]).through(self.body.right)


class TensionMount(Part):
    """The slider's mount: a floor, two rails the slider runs between (0.2mm a side) and a 6mm lug 7mm past the
    slider's end, the M3 pull screw through it."""

    process = "fdm"

    def build(self):
        self.floor = Box(58 * mm, 30 * mm, 3 * mm).at(3 * mm, 0 * mm, -7.25 * mm)
        rails = [Pose(0 * mm, y, -4.25 * mm) for y in (-12.5 * mm, 12.5 * mm)]
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each(rails)
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, -4.25 * mm)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=0.75 * mm)]).through(self.lug.right)


class Tensioner(Assembly):
    """An idler tensioner: the idler on a slider in its mount, an M3 pull screw through the mount's lug into a nut
    captive in the slider; tightened, it pulls the slider and the idler away from the motor. Locked by the screw,
    never a free spring (Gates p. 68)."""

    def build(self):
        self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.carriage = BeltCarriage()
        self.mount = TensionMount().at(150 * mm, 0 * mm, 0 * mm)
        self.slider = TensionSlider().at(150 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield screw_fits(M3, 25 * mm, through=self.mount.pull, into=self.slider.nut)
        yield reach(self.mount.pull)


class PenSleeve(Part):
    """The pen's sleeve: a Ø16 tube on x 41, y 8 (a Ø10 pen in its bore), a collar out over the horn's arm, 0.9mm
    above it when it lies level: the follower. Printed on its top (the collar's top flush with the tube's)."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.tube = Cylinder(8 * mm, 30 * mm).at(41 * mm, 8 * mm, -23 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(32 * mm, 8 * mm, 3 * mm)
        self.bore = Holes(hole.bore(10 * mm, fit="slide")).through(self.tube.top)


class Pen(Part):
    """A Ø10 x 130mm pen, its tip at z -100 (assumed: a plotter takes 8 to 12mm pens)."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(5 * mm, 130 * mm).at(41 * mm, 8 * mm, -100 * mm)


class PenLift(Assembly):
    """A servo pen lift: an SG90 lying along +x, its single horn on the spline (the arm along +y, level at 0deg), the
    sleeve's collar over the arm. The horn lifts the sleeve and the pen; gravity lowers them."""

    def build(self):
        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub)
        self.sleeve = PenSleeve()
        self.pen = Pen()

    def checks(self):
        swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        pen = mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.pen])
        yield mech.turns_ok(self, [swing, pen])
        yield mech.lifts_ok(self.servo, pen)
        yield reach(self.servo.tab_holes)


# --- E1 (spec §7): a stiff belt loop, built by tests/skills/test_belt_loop_recipe.py -------------------------------------
class LoopCarriage(Part):
    """A carriage over the top run, a toothed clamp at each end; the belt's plane at z 13."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 5.5 * mm)
        self.clamp_a = Holes(mech.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(mech.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class LoopSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it for the pull screw."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -1.25 * mm)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=3.75 * mm)]).through(self.body.right)


class LoopFrame(Part):
    """The motor's plate, a deck to the idler's mount and two ribs beside the belt, one ASA piece."""

    process = "fdm"
    material = "asa"

    def build(self):
        self.plate = Box(50 * mm, 50 * mm, 5 * mm).at(-75 * mm, 0 * mm, -4.25 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=-75 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=-75 * mm + u, y=v) for u, v in MOTOR.pattern()]
                            ).through(self.plate.top)
        self.seat = Datum.frame(at=(-75 * mm, 0 * mm, -4.25 * mm), normal="-z")
        self.port("motor", self.seat)
        self.deck = Box(101 * mm, 50 * mm, 7 * mm).at(-0.5 * mm, 0 * mm, -4.25 * mm)
        self.ribs = Box(200 * mm, 6 * mm, 18 * mm).at_each([Pose(2 * mm, y, -4.25 * mm) for y in (-22 * mm, 22 * mm)])
        self.floor = Box(58 * mm, 50 * mm, 3 * mm).at(78 * mm, 0 * mm, -4.25 * mm)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(75 * mm, y, -1.25 * mm) for y in (-12.5 * mm,
                                                                                                       12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(103 * mm, 0 * mm, -1.25 * mm)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=3.75 * mm)]).through(self.lug.right)


class StiffLoop(Assembly):
    """A belt loop whose frame holds its tension: the pulley's motor and the idler's mount joined by ribs at the
    belt's height (the belt's plane at z 13); holds_ok(...) on the loop and belt_ok's frame rule pass."""

    def build(self):
        self.frame = LoopFrame()
        self.motor = Nema(17, 40 * mm)
        joint(self.frame.motor, self.motor.face)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 5.25 * mm))
        self.slider = LoopSlider().at(75 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(75 * mm, 0 * mm, 8.75 * mm)
        self.carriage = LoopCarriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield structure.holds_ok(self.frame, loads=self.belt)
        yield screw_fits(M3, 8 * mm, through=self.frame.screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 25 * mm, through=self.frame.pull, into=self.slider.nut)


# --- A1 (spec §7): two axes from one sub-assembly, built by tests/skills/test_two_axes_recipe.py ---------------------------
class LoopAxis(StiffLoop):
    """The stiff belt loop as an axis a machine places twice: it exports its travel, its carriage and its belt."""

    def build(self):
        super().build()
        self.slide = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 8 * mm), at=0 * mm)
        self.port("travel", self.slide)
        self.port("carriage", self.carriage)
        self.port("belt", self.belt)


class TwoAxes(Assembly):
    """One axis class placed twice: X 60mm up, Y turned 90deg under it; the machine sweeps both travels."""

    def build(self):
        self.x = LoopAxis().at(0 * mm, 0 * mm, 60 * mm)
        self.y = LoopAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns_ok(self, [self.x.travel, self.y.travel])
        yield from mech.belt_ok(self.y.belt, slide=self.y.travel)


# --- R1 (spec §5): a router's ball-screw axis, built by tests/skills/test_ballscrew_axis_recipe.py ------------------------------
class AxisBed(Part):
    """The axis' bed: a 500 x 120 x 10 6061 plate under the rails and the supports."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(500 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class AxisTable(Part):
    """The moving table, 150 x 120 x 12 6061, on four MGN12H; the cut acts at its top."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(150 * mm, 120 * mm, 12 * mm)
        self.port("top", self.slab.top)


class BallScrewAxis(Assembly):
    """An SFU1204 on a BK10 and a BF10, its nut under a table on four MGN12H, a 56mm stepper (23HS22-2804S) at 48V
    through a slit coupler. (Its docstring names no motor standard: the card lint reads this module's text, and the
    D1 recipes beside it must not be told to follow a card.)"""

    def build(self):
        self.bed = AxisBed()
        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.table = AxisTable().at(0 * mm, 0 * mm, 45 * mm)
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
                                                     for y in (-50 * mm, 50 * mm)])
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)

    def checks(self):
        slide = mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, slide, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
                          force=30 * N)
        yield mech.turns_ok(self, slide)


# The R2 recipe: building-mechanisms' "A router's tool tip", the router's tip checked over its three axes at the design
# force, then with the cutter read at its cut's peak. It needs the router (examples/router's parts.router), so it is a
# project file, written into a copy of the example and built there (the router's own allow covers its straddles).
ROUTER_TIP = '''
from aicad import *
from aicad.kits import cnc
from aicad.kits.cnc import cutting_force
from parts.router import Router


class RouterTip(Router):
    """The router, its checks only the tool tip's (x, y, z its three mech.Slides)."""

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=20 * N, within=0.1 * mm, by=[x, y, z])
        cut = cutting_force("hardwood", self.x.cutter, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, spindle=self.x.spindle)
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=20 * N, cut=cut, within=0.1 * mm, by=[x, y, z])


__main_part__ = RouterTip
'''
