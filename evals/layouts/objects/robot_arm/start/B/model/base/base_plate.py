from aicad import M4, Box, Holes, Part, check, hole, mm, xyz

from model.base.dims import FOOT_XY, HOUSING_SCREW_XY
from model.dims import PLATE_T

BASE_SIDE = 240 * mm  # the base plate's side: inside the 250mm square with 5mm to spare each side


class BasePlate(Part):
    """The arm's foot: a 240mm square 6mm aluminium plate, waterjet cut, with the four foot screws' holes and the
    housing's four screws' holes."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(BASE_SIDE, BASE_SIDE, PLATE_T)
        self.foot_holes = Holes(
            hole.clearance(M4),
            at=[xyz(x=FOOT_XY * sx, y=FOOT_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.plate.top)
        self.housing_holes = Holes(
            hole.clearance(M4),
            at=[xyz(x=HOUSING_SCREW_XY * sx, y=HOUSING_SCREW_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.plate.top)
        self.port("top", self.plate.top)

    def checks(self):
        yield check("fits the 250mm square", BASE_SIDE <= 250 * mm, measured=BASE_SIDE, expected="<= 250mm")
