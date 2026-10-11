"""The four belt-drive plates (PETG), each a flat 8mm plate lying on a block's or a tower's top, printed flat on the bed
(its underside), and the idler slider. A motor plate carries a NEMA 17 on its top (shaft down through the pilot hole,
its four M3 countersunk from below: M3_FLAT, the flat underside the belt runs under), a 20-tooth GT2 pulley hangs
below it. An idler plate has a 12mm slot for the idler bolt, which threads up into a slider sitting on the plate; an M4
screw through the plate's lug pulls the slider along the slot, which tensions the belt. World axes."""
from aicad import M3_FLAT, M3_HEATSET, M4, M4_FLAT, M4_HEATSET, Box, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz
from aicad.cards import nema_motor
from layout import *

MOTOR = nema_motor.face(17)
SLOT = 8 * mm             # the idler's travel along its slot (+-4mm)
LUG_T = 8 * mm
SLIDER_L = 24 * mm
SLIDER_H = 12 * mm
SLIDER_BOLT_X = 4 * mm      # the idler bolt's hole, this far behind the slider's middle (its origin)
LUG_GAP = 2.5 * mm           # the slider's end to the lug's face at the nominal position: the M4 pull screw's reach
LUG_REACH = SLIDER_L / 2 + SLIDER_BOLT_X + LUG_GAP   # the lug's face, from the idler's nominal axis: 18.5mm
IDLER_T = 6 * mm          # an idler plate is 6mm: the bolt's thread reaches 6mm into the slider's insert


class MotorPlate(Part):
    """Subclass sets: box (x0, x1, y0, y1), z0 (the plate's underside), motor (x, y), attach [(x, y)]."""
    box = (0 * mm, 0 * mm, 0 * mm, 0 * mm)
    z0 = 0 * mm
    motor = (0 * mm, 0 * mm)
    attach = []

    def build(self):
        x0, x1, y0, y1 = self.box
        mx, my = self.motor
        self.plate = Box(x1 - x0, y1 - y0, PLATE_T).at((x0 + x1) / 2, (y0 + y1) / 2, self.z0)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=mx, y=my)]).through(self.plate.top)
        self.motor_screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                                  at=[xyz(x=mx + u, y=my + v) for u, v in MOTOR.pattern()]).through(self.plate.bottom)
        self.fix_screws = Holes(hole.clearance(M4_FLAT, seat="countersink"),
                                at=[xyz(x=x, y=y) for x, y in self.attach]).through(self.plate.top)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_screws)

    def checks(self):
        yield min_wall()


class XMotorPlate(MotorPlate):
    """On the left block's top, the motor at x = -190, y = the X belt's centre line."""
    box = (-213 * mm, -147 * mm, -16 * mm, 68 * mm)
    z0 = X_PLATE_Z
    motor = (-X_PULLEY_X, X_BELT_Y)
    attach = [(-155 * mm, -10 * mm), (-155 * mm, 10 * mm), (-164 * mm, -10 * mm), (-164 * mm, 10 * mm)]


class YMotorPlate(MotorPlate):
    """On the front-right tower's top, the motor at x = 190, the tower's y."""
    box = (150 * mm, 215 * mm, Y_MOTOR_Y - 25 * mm, Y_F_IN + 1 * mm)
    z0 = TOWER_Z1
    motor = (Y_BELT_X, Y_MOTOR_Y)
    attach = [(155 * mm, Y_F_IN - TOWER_D / 2 - 9 * mm), (155 * mm, Y_F_IN - TOWER_D / 2 + 9 * mm),
              (164 * mm, Y_F_IN - TOWER_D / 2 - 9 * mm), (164 * mm, Y_F_IN - TOWER_D / 2 + 9 * mm)]


class IdlerPlate(Part):
    """Subclass sets: box, z0, idler (x, y), axis ("x" or "y": the slot's direction), sign (+1/-1: the lug at the +/-
    end of the slot), attach [(x, y)]."""
    box = (0 * mm, 0 * mm, 0 * mm, 0 * mm)
    z0 = 0 * mm
    idler = (0 * mm, 0 * mm)
    axis = "x"
    sign = 1
    attach = []

    def build(self):
        x0, x1, y0, y1 = self.box
        ix, iy = self.idler
        self.plate = Box(x1 - x0, y1 - y0, IDLER_T).at((x0 + x1) / 2, (y0 + y1) / 2, self.z0)
        along = "u" if self.axis == "x" else "v"
        top = self.z0 + IDLER_T
        self.slot = Extrude(Sketch.slot(SLOT + 3.8 * mm, 3.8 * mm, along="u" if self.axis == "x" else "v")
                            .on(self.plate.top, offset=xyz(x=ix, y=iy)), IDLER_T, cut=True)
        self.fix_screws = Holes(hole.clearance(M4_FLAT, seat="countersink"),
                                at=[xyz(x=x, y=y) for x, y in self.attach]).through(self.plate.top)
        # the lug at the slot's outer end: an 8mm wall standing on the plate, the M4 pull screw through it
        reach = LUG_REACH
        if self.axis == "x":
            cx, cy = ix + self.sign * (reach + LUG_T / 2), iy
            self.lug = Box(LUG_T, 20 * mm, SLIDER_H).at(cx, cy, top)
            face = self.lug.right if self.sign > 0 else self.lug.left
            self.pull = Holes(hole.clearance(M4), at=[xyz(y=iy, z=top + SLIDER_H / 2)]).through(face)
        else:
            cx, cy = ix, iy + self.sign * (reach + LUG_T / 2)
            self.lug = Box(20 * mm, LUG_T, SLIDER_H).at(cx, cy, top)
            face = self.lug.back if self.sign > 0 else self.lug.front
            self.pull = Holes(hole.clearance(M4), at=[xyz(x=ix, z=top + SLIDER_H / 2)]).through(face)

    def checks(self):
        yield min_wall()


class XIdlerPlate(IdlerPlate):
    """On the right block's top, the idler at x = +190, the slot along x, the lug outboard."""
    box = (148 * mm, 221 * mm, -16 * mm, 58 * mm)
    z0 = X_PLATE_Z
    idler = (X_PULLEY_X, X_BELT_Y)
    axis, sign = "x", 1
    attach = [(155 * mm, -10 * mm), (155 * mm, 10 * mm), (164 * mm, -10 * mm), (164 * mm, 10 * mm)]


class YIdlerPlate(IdlerPlate):
    """On the rear-right tower's top, the idler at x = 190, y = the tower's, the slot along y, the lug at the rear."""
    box = (150 * mm, 215 * mm, Y_R_IN - 1 * mm, Y_R_IN + TOWER_D + 56 * mm)
    z0 = TOWER_Z1
    idler = (Y_BELT_X, Y_R_IN + TOWER_D / 2 - 4 * mm)
    axis, sign = "y", 1
    attach = [(155 * mm, Y_R_IN + TOWER_D / 2 - 9 * mm), (155 * mm, Y_R_IN + TOWER_D / 2 + 9 * mm),
              (164 * mm, Y_R_IN + TOWER_D / 2 - 9 * mm), (164 * mm, Y_R_IN + TOWER_D / 2 + 9 * mm)]


class IdlerSlider(Part):
    """A 24 x 18 x 12mm block (z 0..12, centred on its origin in x, y) sliding on an idler plate: an M3 heat-set insert
    up from its underside, 4mm behind the middle, takes the idler bolt (the idler's axis, SLIDER_BOLT_X behind the
    slider's origin), an M4 insert in its end face (+x) takes the pull screw. Placed with its +x toward the lug.
    Printed upside down (insert holes open upward)."""
    print_direction = (0, 0, -1)

    def build(self):
        self.body = Box(SLIDER_L, 18 * mm, SLIDER_H)
        self.bolt = Holes(hole.insert(M3_HEATSET), at=[xyz(x=-SLIDER_BOLT_X, y=0 * mm)]).through(self.body.bottom)
        self.pull = Holes(hole.insert(M4_HEATSET), at=[xyz(y=0 * mm, z=SLIDER_H / 2)]).through(self.body.right)

    def checks(self):
        yield min_wall()


__main_part__ = XMotorPlate
