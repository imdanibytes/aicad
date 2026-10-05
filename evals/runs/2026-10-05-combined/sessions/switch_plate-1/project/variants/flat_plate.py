"""Option 1 for the switch plate: a flat slab, 3mm thick, its whole back on the
wall. Kept out of `parts/` (it is the option not chosen); compared with
`aicad compare parts/switch_plate.py --option "flat variants/flat_plate.py"`."""
from aicad import Bolt, Chamfer, Extrude, Holes, Length, Part, check, clearance, min_wall, mm

from parts.switch_plate import PLATE_H, PLATE_W, SCREW_6_32, SCREW_PITCH, TOGGLE_H, TOGGLE_W, rounded


class FlatPlate(Part):
    process = "fdm"
    material = "petg"
    width: Length = PLATE_W
    height: Length = PLATE_H
    thick: Length = 3 * mm
    corner: Length = 4 * mm
    fillet: Length = 1 * mm
    pitch: Length = SCREW_PITCH
    edge: Length = 0.4 * mm
    screw: Bolt = SCREW_6_32

    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.thick)
        self.toggle = Extrude(rounded(TOGGLE_W, TOGGLE_H, self.fillet).on(self.body.end), None, cut=True)
        self.screws = Holes(clearance(self.screw), at=[(0 * mm, -self.pitch / 2), (0 * mm, self.pitch / 2)]).through(
            self.body.end)
        self.bed_edge = Chamfer(self.edge, edges_of=self.body.end)
        self.port("seat", self.body.end, load="down")
        self.port("wall", self.body.start, load="up")
        self.allow("load-across-layers", on=self.seat, reason="as the tray: the clamping load is compression across "
                   "the layers of a plate printed flat")

    def checks(self):
        yield min_wall()
        yield check("the face is 2mm or more where a screw load goes through it (typical)", self.thick >= 2 * mm)


__main_part__ = FlatPlate
