"""The exhaust manifold's heat shield: 1.2mm aluminised steel (`process = "sheet"`), a plate over the manifold's
port blocks and primaries, its outer edge bent down the outside; four M6s through the plate into the blocks' bosses.
In the engine's axes."""
from aicad import M6, Extrude, Holes, Part, Sketch, hole, mm
from aicad.kits import sheet
from model.dims import CYL_X
from model.exhaust.dims import (
    BOSS_Y,
    SHIELD_DROP,
    SHIELD_T,
    SHIELD_X,
    SHIELD_Y,
    SHIELD_Z,
)
from model.frames import frame, pattern


class HeatShield(Part):
    process = "sheet"
    material = "steel"

    def build(self):
        y0, y1 = SHIELD_Y
        bend = 2 * SHIELD_T
        self.plate = Extrude(Sketch.rect(2 * SHIELD_X * mm, (y0 - y1 - bend) * mm).on(
            frame(self, "plate_at", 0, 0, SHIELD_Z, "+z"), offset=(0 * mm, (y0 + y1 + bend) / 2 * mm)), SHIELD_T * mm)
        self.skirt = sheet.Flange(self.plate.side["-v"], height=(SHIELD_DROP - bend) * mm, toward=self.plate.start)
        f, o = pattern(self, "bolt_holes_at", (0, 0, SHIELD_Z + SHIELD_T), "+z",
                       [(x, BOSS_Y, SHIELD_Z + SHIELD_T) for x in CYL_X])
        self.bolt_holes = Holes(hole.clearance(M6), at=o).through(f)

    @property
    def designation(self) -> str:
        return f"exhaust heat shield, {SHIELD_T:g}mm aluminised steel"
