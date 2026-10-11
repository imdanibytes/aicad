"""The pen sleeve (PETG): an 18mm tube that slides up and down in the carriage's guide bore, a 12mm bore for the pen
(brief: 8 to 12mm; the bore is 12.4mm with the process's slide allowance) and a 17mm-radius collar at its top for
the servo horn to lift. Two M3 grub screws at 90deg, both on the -x and -y sides, press the pen against the bore's far side
whatever its diameter (through a 13mm-radius boss ring, 6.8mm to the bore, an 8mm pen needs 2.2mm more: M3x10 grubs). Printed collar down on the bed
(print_direction -z): the collar is the bed face, so it needs no support. World axes, z 12..86 (pen down)."""
from aicad import M3, Cylinder, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.parts import set_screw
from layout import *


class PenSleeve(Part):
    print_direction = (0, 0, -1)

    def build(self):
        self.tube = Cylinder(SLEEVE_D / 2, SLEEVE_Z1 - SLEEVE_Z0).at(0 * mm, 0 * mm, SLEEVE_Z0)
        self.ring = Cylinder(13 * mm, COLLAR_Z0 - RING_Z0).at(0 * mm, 0 * mm, RING_Z0)   # the boss the clamp screws bite in
        self.collar = Cylinder(COLLAR_R, SLEEVE_Z1 - COLLAR_Z0).at(0 * mm, 0 * mm, COLLAR_Z0)
        self.bore = Holes(hole.bore(12 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.collar.top)
        self.port("tube_wall", self.tube.side)   # the guide bore's clearance is measured to it
        z = (RING_Z0 + COLLAR_Z0) / 2
        self.tangent_x = Datum.frame(at=(-13 * mm, 0 * mm, z), normal="-x")
        self.tangent_y = Datum.frame(at=(0 * mm, -13 * mm, z), normal="-y")
        self.clamp_x = Holes(hole.pilot(M3, kind="forming"), 8 * mm).through(self.tangent_x)
        self.clamp_y = Holes(hole.pilot(M3, kind="forming"), 8 * mm).through(self.tangent_y)
        # the two clamp screws are M3 grub screws (ISO 4026: a 1.5mm key): ports carrying them, for reach()
        self.port("grub_x", self.tangent_x, hardware=set_screw(M3))
        self.port("grub_y", self.tangent_y, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


__main_part__ = PenSleeve
