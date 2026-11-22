"""A camshaft of this engine: a forged C45 steel bar (EN 10083-2), turned, its eight lobes induction hardened and
ground on a cam grinder, its five journals ground (e7) to run straight in the head's aluminium (H7, line bored with
the caps on: plain bearings with no shells). Along its own +z from its front end (`CAM_FRONT`), placed along the
engine's +x by its `mech.CamDrive`. The intake and exhaust shafts differ only in their lobes (`IntakeCamshaft`,
`ExhaustCamshaft`)."""
from aicad import M10, Datum, Holes, hole, mm
from aicad.kits import mech

from model.head.dims import SADDLES
from model.valvetrain.dims import JOURNAL_FIT


class EngineCamshaft(mech.Camshaft):
    process = "turn"
    material = "steel_c45"

    def build(self):
        super().build()
        # the cam pulley's centre bolt, into the front end
        self.front_end = Datum.frame(normal="-z")
        self.pulley_tap = Holes(hole.tapped(M10, thread_length=22 * mm), depth=27 * mm).through(self.front_end)
        for i in range(len(SADDLES)):
            self.fit(getattr(self, f"journal_{i}"), JOURNAL_FIT[0])
        self.allow("turn-off-axis", reason="the lobes are ground on a cam grinder: the shaft turns about its axis "
                   "while the wheel follows each lobe's lift")
