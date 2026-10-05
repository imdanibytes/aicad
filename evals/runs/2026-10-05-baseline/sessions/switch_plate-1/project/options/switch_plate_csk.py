"""Option 2 for the switch plate: the same plate with each screw hole countersunk
90deg to the head's diameter, the heads flush (compared with parts/switch_plate.py;
the chosen design is the flat-seat plate there)."""
from aicad import Chamfer, check, clearance, mm
from parts.switch_plate import SwitchPlate


class SwitchPlateCountersunk(SwitchPlate):
    def seat(self):
        hole = clearance(self.screw)
        self.sink_depth = (self.screw.head_d - hole) / 2  # a 90deg cone, 45deg a side
        self.sink = Chamfer(self.sink_depth, edges_between=(self.body.start, self.screws.wall))

    def checks(self):
        yield from super().checks()
        yield check("2mm or more of plate stays under a countersunk head (screw load, typical)",
                    self.thickness - self.sink_depth >= 2 * mm)


__main_part__ = SwitchPlateCountersunk
