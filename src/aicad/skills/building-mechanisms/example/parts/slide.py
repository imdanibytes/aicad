"""A lead-screw stand: a printed carriage lifted 60mm on two 8mm rods by a Tr8x2 lead screw's T8 nut, between a
printed base and a printed top plate (PETG). The motor and its coupler sit above the top plate and are left out.

Intake (assumed: this is an example): a light carriage (a sensor, a camera) moved 60mm up and down; two 8mm rods and
two LM8UU; a Tr8x2 lead screw (2mm per turn) and its T8 flange nut; PETG on a 0.4mm nozzle.
Options: a lead screw (chosen: it holds its place unpowered, 2mm a turn) or a belt (faster, needs a brake on a
vertical axis); one LM8UU per rod (chosen: the carriage is short and light) or two per rod (a longer carriage, stiffer
against tilt, as examples/stage does).

building-mechanisms:
- bought-in: the rods, the LM8UU, the Tr8x2 screw and the T8 nut are aicad.parts parts (Rod, LinearBearing,
  LeadScrew, FlangeNut), their sizes from aicad catalog; the T8 nut's are vendor-typical.
- guide-rods: the left rod pressed into the base (fixed: hole.bore(8 * mm, fit="press")), the right one in slide
  bores (floating: hole.bore(8 * mm, fit="slide")), the top's bores both sliding, so the pair never binds; each
  LM8UU pressed into its pocket from the top against a 4mm lip at the bottom (hole.bore(LM8UU, fit="press",
  shoulder=True)), its under-seat check passing.
- lead-screw: the screw stands free of the base (its lower end 4mm above it) and runs up through the top's clearance
  hole to the motor's coupler above it (the motor and coupler left out): fixed at that end only.
- motor-mount: not applicable: the motor is left out.
- stroke: mech.turns_ok(self, train, over=60 * mm) sweeps the nut, the carriage and the bearings up the screw, 30 turns.
- reach: not applicable: the nut's four M3 (screw_fits: M3x10, 6.5mm into the carriage's pilots) are driven at the
  bench, before the carriage goes onto the rods; no screw is driven in place (examples/stage checks reach on the
  screws it drives in place).
- nut-traps: not applicable: the nut's screws form their own thread in pilots.
- load-path: the T8 nut's flange is under the carriage, its body up through it: the carriage bears on the flange.
- stiffness: not applicable: the light carriage holds no place under a working load.
- cables: not applicable: the motor is left out.
Printing: each plate and the carriage flat on the bed, their holes upright, so none needs a pointed top; the
carriage's pockets open upward, their lips on the bed."""
from aicad import (M3, Assembly, Box, Datum, Holes, Part, Pose, hole, joint, min_wall, mm, no_interference,
                   screw_fits, xyz)
from aicad.kits import mech
from aicad.parts import LM8UU, T8, FlangeNut, LeadScrew, LinearBearing, Rod

ROD_X = 25 * mm


class Plate(Part):
    """The top (z 120..128): both rods' upper ends in slide bores through it, the lead screw up through a clearance
    hole between them."""

    fixed = False  # the base presses the left rod

    def build(self):
        self.slab = Box(80 * mm, 30 * mm, 8 * mm)
        self.left = Holes(hole.bore(8 * mm, fit="press" if self.fixed else "slide"),
                          at=[xyz(x=-ROD_X, y=0 * mm)]).through(self.slab.top)
        self.right = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=ROD_X, y=0 * mm)]).through(self.slab.top)
        if not self.fixed:  # the top: the screw passes through, 1mm clear all round
            self.screw_hole = Holes(10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.slab.top)

    def checks(self):
        yield min_wall()


class Base(Plate):
    """The base (z 0..8): the left rod pressed into it (fixed), the right one sliding (floating)."""

    fixed = True


class Carriage(Part):
    """A 70 x 24 x 28mm block: an LM8UU in each end pressed down against a lip, the T8 nut's body up through the
    middle, its flange's four M3 up into pilots through the block; `nut` its underside."""

    def build(self):
        self.block = Box(70 * mm, 24 * mm, 28 * mm)
        self.pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True),
                             at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]).through(self.block.top)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.nut_pilots = Holes(hole.pilot(M3, kind="forming"), 28 * mm,
                                at=[xyz(x=u, y=v) for u, v in T8.pattern()]).through(self.block.bottom)
        self.under = Datum.frame(normal="-z")
        self.port("nut", self.under)

    def checks(self):
        yield min_wall()


class Stand(Assembly):
    def build(self):
        self.base = Base()
        self.top = Plate().at(0 * mm, 0 * mm, 120 * mm)
        self.rods = Rod(8 * mm, length=124 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        self.screw = LeadScrew("Tr8x2", 140 * mm).at(0 * mm, 0 * mm, 12 * mm)  # up to 152, into the coupler
        self.carriage = Carriage().at(0 * mm, 0 * mm, 20 * mm)
        self.bearings = LinearBearing("LM8UU").at_each([Pose(sx * ROD_X, 0 * mm, 24 * mm) for sx in (-1, 1)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut), (self.bearings, self.nut)],
                           rides=[self.rods])
        yield mech.turns_ok(self, train, over=60 * mm)
        yield no_interference(self.carriage, self.top)
        yield screw_fits(M3, 10 * mm, through=self.nut.holes, into=self.carriage.nut_pilots)


__main_part__ = Stand
