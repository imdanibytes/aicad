"""Option 2 for the switch plate: the same plate with flat-bottomed
counterbores for a pan head, in place of the countersinks. Compared with the
chosen design by `aicad compare`; not the design."""
from aicad import Extrude, Fillet, Holes, Sketch, Chamfer, clearance, mm
from parts.switch_plate import SwitchPlate, rounded


class CounterborePlate(SwitchPlate):
    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.t)
        self.front_edge = Fillet(self.edge, edges_of=self.body.end)
        self.toggle = Extrude(rounded(self.slot_w + self.slot_play, self.slot_h + self.slot_play, self.slot_corner)
                              .on(self.body.end), self.t, cut=True)
        half = self.screw_pitch / 2
        poses = [(0 * mm, half), (0 * mm, -half)]
        self.bore = Holes(self.screw.head_d + 0.4 * mm, self.screw.head_h + 0.2 * mm, at=poses).through(self.body.end)
        self.screws = Holes(clearance(self.screw), at=poses).through(self.body.end)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        self.port("wall", self.body.start, load="up")
        self.port("fixings", self.screws, hardware=self.screw)
        self.allow("load-across-layers", on=self.wall, reason="compression against the wall, as in the chosen plate")


__main_part__ = CounterborePlate
