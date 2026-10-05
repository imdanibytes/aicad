"""Option B for the switch plate: the same flat plate, but each screw sits in
a flat-bottomed counterbore instead of a 45deg countersink. Kept in parts/ so
`aicad test` builds it; `aicad compare` sets it beside the chosen option A
(parts/switch_plate.py). Every size and assumption is A's.

A counterbore opens on the bed face, so its roof, the flat ledge the head
sits on, is a flat 7.5mm bridge over air: it needs `allow("potential-overhang")`
on the counterbore alone (span 7.5mm, under the typical 10mm)."""
from aicad import Holes, Length, build, mm

from parts.switch_plate import SwitchPlate


class CounterboredPlate(SwitchPlate):
    seat_depth_flat: Length = 1.6 * mm  # the same depth as option A's cone, so 2.4mm of plate stays under the head

    def make_seats(self):
        mouth = self.screw.head_d + 2 * self.seat_gap
        self.seat = Holes(mouth, self.seat_depth_flat, at=[
            (0 * mm, self.spacing / 2), (0 * mm, -self.spacing / 2)]).through(self.body.start)
        self.allow("potential-overhang", on=self.seat,
                   reason="the counterbore's flat roof spans 7.5mm, under the typical 10mm bridge")

    def seat_depth(self):
        return self.seat_depth_flat


if __name__ == "__main__":
    print(build(CounterboredPlate()))
