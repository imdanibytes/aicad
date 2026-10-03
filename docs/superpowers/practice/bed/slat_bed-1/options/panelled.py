"""Option C for the compare: a floating 1/2in oak panel in grooves in the lower and top rails instead of spindles.
Its side edges would stand free against the posts' round shafts (no stile to groove): kept out of parts/."""
from aicad import Box, Length, mm
from aicad.kits import wood
from parts.slat_bed import IN, OakPart, SlatBed


class Panel(OakPart):
    width: Length = 60 * IN
    height: Length = 40 * IN
    thick: Length = 0.5 * IN

    def build(self):
        self.board = Box(self.width, self.thick, self.height)


class Panelled(SlatBed):
    def infill(self, name, W, y, low, top, z_low, z_top):
        gd = wood.groove_depth(low.thick)  # a third of the rail's thickness: 1/2in
        panel = Panel(width=W - 6 * mm, height=z_top - z_low + 2 * gd - 1 * mm).at(0 * IN, y, z_low - gd + 0.5 * mm)
        setattr(self, f"{name}_panel", panel)
        why = "the panel floats in the rail's groove, unglued"
        setattr(self, f"{name}_groove_low", wood.groove(low, panel, clearance=0.5 * mm, reason=why))
        setattr(self, f"{name}_groove_top", wood.groove(top, panel, clearance=0.5 * mm, reason=why))
        return [panel]


__main_part__ = Panelled
