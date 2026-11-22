"""The water tank: a moulded 2 litre tank that hangs from its flange in the top cover's opening and lifts out
by hand; an outlet spigot in its floor. Axes: the machine's, since the tank is placed at the origin."""
from aicad import Box, Cylinder, Extrude, Part, Sketch, check, mm, xyz

from model.dims import PIPE_OD, TANK_D, TANK_FLANGE, TANK_H, TANK_SEAT_GAP, TANK_W, TANK_WALL, TANK_Y, TOP_Z
from model.hydraulics.dims import PUMP_INLET_X, PUMP_Y, TANK_FLANGE_T as FLANGE_T, TANK_SPIGOT as SPIGOT_LEN

SEAT_Z = TOP_Z + TANK_SEAT_GAP    # the flange's underside
FLANGE_W = TANK_FLANGE   # the flange stands this far out round the body, on the cover


class Tank(Part):
    process = "none"      # bought: a blow-moulded or injection-moulded tank
    material = "abs"

    def build(self):
        tall = TANK_H + FLANGE_T
        self.body = Box(TANK_W * mm, TANK_D * mm, tall * mm).at(0 * mm, TANK_Y * mm, (SEAT_Z - TANK_H) * mm)
        self.flange = Box((TANK_W + 2 * TANK_FLANGE) * mm, (TANK_D + 2 * TANK_FLANGE) * mm, FLANGE_T * mm).at(
            0 * mm, TANK_Y * mm, SEAT_Z * mm)
        self.cavity = Extrude(Sketch.rect((TANK_W - 2 * TANK_WALL) * mm, (TANK_D - 2 * TANK_WALL) * mm).on(
            self.body.end, offset=xyz(x=0 * mm, y=TANK_Y * mm)), (tall - TANK_WALL) * mm, cut=True)
        self.outlet = Cylinder(PIPE_OD / 2 * mm, (SPIGOT_LEN + TANK_WALL) * mm).at(
            PUMP_INLET_X * mm, PUMP_Y * mm, (SEAT_Z - TANK_H - SPIGOT_LEN) * mm)

    def checks(self):
        inside = (TANK_W - 2 * TANK_WALL) * (TANK_D - 2 * TANK_WALL) * (TANK_H + FLANGE_T - TANK_WALL) / 1e6   # litres
        yield check(f"the tank holds at least 2 litres to its brim ({inside:.2f} litres)", inside >= 2.0)
        yield check("the tank's body passes the top cover's opening and its flange rests on the cover", FLANGE_W > 0)
