"""The brew group: the E61-style body, its gasket, the dispersion block and shower screen stacked in the bore, and the
lever on top. Parts are placed in the machine's axes, the brew axis at (GROUP_X, GROUP_Y).

The group's own axes: origin on the brew axis at the group's underside, z up; the arm runs toward +y (the boiler).

Dimensions shared by the group's parts (mm). The group's own axes: origin on the brew axis at the group's
underside, z up; the arm runs toward +y (the boiler)."""
from aicad import Assembly, Cylinder, Datum, Extrude, Holes, Part, Revolve, Sketch, mm, polar

from lib.case import GROUP_ARM_D as ARM_D, GROUP_FEED_Z, GROUP_X
from lib.hydraulics import BOILER_FRONT, FEED_NIPPLE, PIPE_ID

# --- the group, on the front, and the cup under it ----------------------------------------------------------------
GROUP_Y = -172.0     # the brew axis: far enough forward that the group's boss (R 40) clears the fascia (y -130)
GROUP_Z = 190.0      # the group's underside, where the portafilter's rim seats
RECESS_D = 72.0      # the group's gasket recess, and the portafilter's outside diameter: its rim covers the gasket
SEAT_D = 59.0        # the gasket's inside, and the portafilter's bore: the basket's seat

BOSS_D = 80.0        # the brew head's outside
BOSS_H = 60.0        # and its height above the underside
GASKET_T = 6.0       # the gasket's thickness (the recess's depth)
GASKET_OD = RECESS_D # fills the recess: the portafilter's rim covers it
GASKET_ID = SEAT_D   # the portafilter's rim bears on it
BORE_D = 58.0        # the bore above the gasket: the screen and the dispersion block
SCREEN_D = 56.0
SCREEN_T = 1.2
BLOCK_D = 56.0
BLOCK_T = 12.0       # the block sits on the screen
LEVER_ARM_D = 12.0     # the brew lever's arm: it lies across the boss's top
LEVER_ARM_LEN = 100.0

ARM_LEN = BOILER_FRONT - FEED_NIPPLE - GROUP_Y        # the arm's end, the feed nipple's start (the boiler's side)
ARM_Z = GROUP_FEED_Z - GROUP_Z                        # the arm's axis over the underside


class DispersionBlock(Part):
    """The dispersion block: a turned brass disc behind the shower screen with a central feed and a ring of outlets."""
    process = "turn"
    material = "brass"

    def build(self):
        self.disc = Extrude(Sketch.circle(BLOCK_D / 2 * mm), BLOCK_T * mm)
        self.feed = Holes(6 * mm, 6 * mm).through(self.disc.end)
        self.outlets = Holes(3 * mm, at=polar(6, 15 * mm)).through(self.disc.start)
        self.allow("turn-off-axis", on=self.outlets, reason="drilled on a drill press: the ring of outlets is off the lathe's axis")


class Gasket(Part):
    """The group gasket: a silicone ring in the brew head's recess, the portafilter's rim presses on it to seal."""
    process = "none"      # bought: a moulded silicone ring
    material = "silicone"
    traits = frozenset({"seal"})

    def build(self):
        ring = Sketch.polygon(points=[(GASKET_ID / 2 * mm, 0 * mm), (GASKET_OD / 2 * mm, 0 * mm),
                                      (GASKET_OD / 2 * mm, GASKET_T * mm), (GASKET_ID / 2 * mm, GASKET_T * mm)])
        self.axial = Datum.axial("+z")
        self.ring = Revolve(ring.on(self.axial))


class GroupBody(Part):
    """The group body, E61 style: a brass brew head (a vertical boss with the gasket's recess and the bore above it) and an
    arm toward the boiler, machined from a hot-forged brass blank."""
    process = "cnc"
    material = "brass"

    def build(self):
        self.boss = Cylinder(BOSS_D / 2 * mm, BOSS_H * mm)
        self.arm = Cylinder(ARM_D / 2 * mm, ARM_LEN * mm).at(0 * mm, 0 * mm, ARM_Z * mm, axis="+y")
        self.recess = Extrude(Sketch.circle(RECESS_D / 2 * mm).on(self.boss.start), GASKET_T * mm, cut=True)
        self.bore = Extrude(Sketch.circle(BORE_D / 2 * mm).on(self.boss.start), 34 * mm, cut=True)
        self.feed = Holes(PIPE_ID * mm, (ARM_LEN - 25) * mm).through(self.arm.end)   # into the bore, the pipe's bore
        # where the water leaves the group: the underside's plane, closed by the portafilter's rim on the gasket
        self.brew_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("brew", self.brew_at)


KNOB_D, KNOB_LEN = 28.0, 36.0


class Lever(Part):
    """The brew lever: a turned stainless bar lying across the brew head's top, an arm along +x with a knob at its end and
    a pivot hole at its root. Drawn about its own z (its length); the assembly lays it along +x."""
    process = "turn"
    material = "stainless_316"

    def build(self):
        self.arm = Cylinder(LEVER_ARM_D / 2 * mm, LEVER_ARM_LEN * mm)
        self.knob = Cylinder(KNOB_D / 2 * mm, KNOB_LEN * mm).at(0 * mm, 0 * mm, LEVER_ARM_LEN * mm)
        self.pivot = Extrude(Sketch.circle(2.5 * mm).on(self.arm.start), 12 * mm, cut=True)


class ShowerScreen(Part):
    """The shower screen: a thin stainless disc with a field of small holes that spreads the water over the coffee."""
    process = "cut"       # laser cut from stainless sheet
    material = "stainless_316"

    def build(self):
        self.disc = Extrude(Sketch.circle(SCREEN_D / 2 * mm), SCREEN_T * mm)
        self.holes = Holes(1.3 * mm, SCREEN_T * mm, at=[xyz for ring in (polar(6, 6 * mm), polar(12, 12 * mm),
                                                                          polar(18, 18 * mm), polar(24, 24 * mm))
                                                         for xyz in ring]).through(self.disc.end)


class Group(Assembly):
    """The brew group: the E61-style body, its gasket, the dispersion block and shower screen stacked in the bore, and the
    lever on top. Parts are placed in the machine's axes, the brew axis at (GROUP_X, GROUP_Y)."""
    def build(self):
        at = (GROUP_X * mm, GROUP_Y * mm)
        self.group_body = GroupBody().at(*at, GROUP_Z * mm)
        self.gasket = Gasket().at(*at, GROUP_Z * mm)
        self.shower_screen = ShowerScreen().at(*at, (GROUP_Z + GASKET_T) * mm)
        self.dispersion_block = DispersionBlock().at(*at, (GROUP_Z + GASKET_T + SCREEN_T) * mm)
        self.lever = Lever().at(*at, (GROUP_Z + BOSS_H + LEVER_ARM_D / 2) * mm, axis="+x")
        self.port("brew", self.group_body.brew)
