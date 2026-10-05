"""Option 2 for the switch plate, kept to compare against it: the same plate
with a counterbored seat, a flat-bottomed round pocket for each screw head
(its depth the head's height), in place of the 82deg countersink.
`aicad compare parts/switch_plate.py --option "counterbored options/switch_plate_cbore.py"`."""
from aicad import Extrude, Length, Sketch, mm

from parts.switch_plate import SwitchPlate


class SwitchPlateCounterbored(SwitchPlate):
    pocket: Length = 2.3 * mm  # the head's height: it sits flush

    @property
    def seat_depth(self):
        return self.pocket

    def add_seats(self):
        for i, p in enumerate(self.screw_at):
            self.add(f"seat_{i}", Extrude(Sketch.circle(self.seat_d / 2).on(self.body.end, offset=p),
                                          self.pocket, cut=True))


__main_part__ = SwitchPlateCounterbored
