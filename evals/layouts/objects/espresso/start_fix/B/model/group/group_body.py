"""The group body, E61 style: a brass brew head (a vertical boss with the gasket's recess and the bore above it) and an
arm toward the boiler, machined from a hot-forged brass blank."""
from aicad import Cylinder, Datum, Extrude, Holes, Part, Sketch, mm

from model.dims import BOILER_FRONT, FEED_NIPPLE, GROUP_ARM_D as ARM_D, GROUP_FEED_Z, GROUP_Y, GROUP_Z, PIPE_ID
from model.group.dims import BORE_D, BOSS_D, BOSS_H, GASKET_T, RECESS_D

ARM_LEN = BOILER_FRONT - FEED_NIPPLE - GROUP_Y        # the arm's end, the feed nipple's start (the boiler's side)
ARM_Z = GROUP_FEED_Z - GROUP_Z                        # the arm's axis over the underside


class GroupBody(Part):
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
