"""Option 2 for the switch plate: the same slab, each screw in a 45deg countersink
instead of a flat-floored counterbore. Kept out of parts/ (a pan head does not seat
in a cone): `aicad compare parts/switch_plate.py --option "countersunk options/countersunk.py"`."""
from aicad import Chamfer, Length, mm
from parts.switch_plate import SwitchPlate


class CountersunkPlate(SwitchPlate):
    def seat_cut(self, pos):
        # a 45deg cone from the hole's 4.4mm to the counterbore's 7.2mm across: 1.4mm on a side
        return Chamfer((self.screw.head_d + 2 * self.head_gap - 4.4 * mm) / 2,
                       edges_between=(self.body.end, self.screws.wall))

    def seat_face(self):
        return self.seats.faces


__main_part__ = CountersunkPlate
