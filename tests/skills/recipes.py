"""The D1 recipes (spec §6), each as the skills' resources write it, built by tests/skills/test_d1_recipes.py."""
from aicad import (M3, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Stack, check, deg, hole,
                   joint, mm, reach, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.parts import B608, LM8UU, Coupler, LeadScrew, Nema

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
        self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)]).through(
            self.block.front)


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
