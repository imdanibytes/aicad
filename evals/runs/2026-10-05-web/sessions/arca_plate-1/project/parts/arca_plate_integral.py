"""Option 2 for the Arca-Swiss plate (compared in parts/arca_plate.py's docstring): the
anti-twist pin milled from the plate itself, a 4.8mm boss left standing 3mm
proud of the camera face, instead of a steel pin pressed into a bore. The
blank is 12.5mm bar (the face is milled down 3mm round the boss), so there is
no bought pin and no press fit, but a second setup with the camera face up
and a long cutter round the boss. The dovetail, the screw's counterbore and
hole, and every size the user gave are as in parts/arca_plate.py."""
from aicad import Assembly, Extrude, Sketch, mm, no_interference

from parts.arca_plate import PIN_D, PIN_OFFSET, PIN_STICKOUT, Plate, Screw, UNC_1_4


class IntegralPlate(Plate):
    def seat_pin(self, top):
        pass  # no bore: the pin is the plate's own boss, added after the edges are broken

    def build(self):
        super().build()
        # a boss PIN_STICKOUT proud of the camera face (milled from 12.5mm bar)
        self.pin = Extrude(Sketch.circle(PIN_D / 2).on(self.body.side["top"], offset=(PIN_OFFSET, 0 * mm)), PIN_STICKOUT)


class ArcaPlateIntegral(Assembly):
    def build(self):
        self.plate = IntegralPlate()
        self.screw = Screw().at(0 * mm, 0 * mm, self.plate.cbore_depth - UNC_1_4.head_h)

    def checks(self):
        yield no_interference(self.plate, self.screw)


__main_part__ = ArcaPlateIntegral
