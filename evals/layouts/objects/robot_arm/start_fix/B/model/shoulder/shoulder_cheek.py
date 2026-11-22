from aicad import M3, Box, Holes, Length, Part, hole, mm, xyz
from aicad.kits import mech

from model.dims import PLATE_T
from model.shoulder.dims import CHEEK_T, H2, J2_CENTRE

BEARING_J2 = mech.B608


class ShoulderCheek(Part):
    """One of the two printed (PETG) cheeks that carry J2: a plate 10mm thick (y), standing on the turntable, a
    608 seat for the shaft at (0, H2) opening to its +y face; the right one (the default `back`) also carries the J2 motor
    on its inner face (the left one is the same part with a short `back`, no lobe).

    Frame: origin the J1 axis at the turntable's underside, the plate centred on y = 0 (placed at y = +-(CHEEK_IN + 5))."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)
    back: Length = J2_CENTRE + 30 * mm  # how far the plate runs behind the J2 axis: past the motor's, or just 30mm

    def build(self):
        back = self.back
        length = back + 38 * mm
        self.plate = Box(length, CHEEK_T, H2 + 30 * mm - PLATE_T).at(
            (38 * mm - back) / 2, 0 * mm, PLATE_T
        )
        self.seat = Holes(
            hole.bore(BEARING_J2, fit="press", shoulder=True), at=[xyz(x=0 * mm, z=H2)]
        ).through(self.plate.back)
        if back > J2_CENTRE:
            self.motor_screws = Holes(
                hole.clearance(M3, slot=4 * mm, along="x"),
                at=[
                    xyz(x=-J2_CENTRE + 15.5 * mm * sx, z=H2 + 15.5 * mm * sz)
                    for sx in (-1, 1)
                    for sz in (-1, 1)
                ],
            ).through(self.plate.front)
            self.motor_pilot = Holes(
                hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm), at=[xyz(x=-J2_CENTRE, z=H2)]
            ).through(self.plate.front)
        self.port("foot", self.plate.bottom)
