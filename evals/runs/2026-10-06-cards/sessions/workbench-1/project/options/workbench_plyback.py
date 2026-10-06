"""Option B: the same bench, braced by a 1/2in plywood back panel instead of two knee braces."""
from aicad import Box, Length, Part, mm, no_interference
from aicad.cards import timber

from parts.workbench import T, Shelf, Workbench

BACK = timber.plywood("1/2")


class BackPanel(Part):
    """A plywood panel standing between the back legs, in the legs' plane, screwed to the back rails' inner faces."""
    material = "plywood"
    width: Length = 946 * mm
    height: Length = 731 * mm

    def build(self):
        self.board = Box(self.width, BACK.thickness, self.height)


class PlyBackShelf(Shelf):
    braced = False


class PlyBackBench(Workbench):
    SHELF = PlyBackShelf

    def shelf_params(self):
        return {"back_slot": BACK.thickness}

    def bracing(self, h, inner, ly, rails):
        self.back_panel = BackPanel(width=2 * inner, height=h - self.low).at(
            0 * mm, self.depth / 2 - T - BACK.thickness / 2, self.low)
        self.follows(BACK, board=self.back_panel)
        return []

    def bracing_checks(self):
        yield no_interference(self.back_panel, self.shelf)
        yield no_interference(self.back_panel, self.leg_bl)
        yield no_interference(self.back_panel, self.leg_br)

    def pieces(self):
        return super().pieces()[:-2]


__main_part__ = PlyBackBench
