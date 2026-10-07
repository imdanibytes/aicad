"""Option: the lid with counterbored socket-head M3 screws instead of countersunk ones (not in parts/: aicad test
builds every file there)."""
from aicad import Extrude, Length, Sketch, mm
from parts.enclosure import Lid
from parts.pcb import corners


class LidCounterbored(Lid):
    thickness: Length = 4.5 * mm  # head 3mm + 0.3mm + 1.2mm min_wall

    def build(self):
        super().build()
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.counterbores = Extrude(Sketch.circle(5.8 * mm / 2 + 0.2 * mm).on(self.plate.bottom).at_each(at), 3.3 * mm, cut=True)


__main_part__ = LidCounterbored
