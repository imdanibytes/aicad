"""Option 2 for the switch plate: the same plate, the screw heads in 90deg
countersinks instead of flat-bottomed counterbores. Kept out of parts/ (it is
only compared, never printed): `aicad compare parts/switch_plate.py
options/switch_plate_csk.py`."""
from aicad import Chamfer, Extrude, Fillet, Holes, clearance, mm
from aicad import Chamfer

from parts.switch_plate import SwitchPlate, rounded


class SwitchPlateCsk(SwitchPlate):
    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.thickness)
        self.bed_edge = Chamfer(self.edge, edges_of=self.body.start)
        self.front_edge = Fillet(self.edge_top, edges_of=self.body.end)
        self.toggle = Extrude(rounded(self.toggle_w, self.toggle_h, self.toggle_corner).on(self.body.end),
                              self.thickness, cut=True)
        spots = [(0 * mm, self.screw_pitch / 2), (0 * mm, -self.screw_pitch / 2)]
        self.screws = Holes(clearance(self.screw), at=spots).through(self.body.end)
        # a 90deg cone from the head's diameter down to the hole: the chamfer's size is the radius it adds
        self.sink = Chamfer((self.screw.head_d - clearance(self.screw)) / 2, edges_between=(self.body.end, self.screws.wall))
        self.port("fixings", self.screws, hardware=self.screw)

    def checks(self):
        yield from ()


__main_part__ = SwitchPlateCsk
