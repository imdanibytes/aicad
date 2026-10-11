"""The pen carriage (PETG): rides the two X rods on four LM8UU, holds the pen sleeve in a round guide bore, the X belt
clamp's two inserts on its back face, and the SG90 servo in a pod on its top. World axes, centred on the pen; printed
standing on its left end (x up, the pod's end), so the four bearing pockets, the belt inserts and the pod's walls print upright, and the servo's pocket opens upward."""
from aicad import M2, M3_HEATSET, Box, Datum, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz
from aicad.parts import LM8UU
from layout import *


class PenCarriage(Part):
    print_direction = (1, 0, 0)   # standing on the pod's end face x = -34

    def build(self):
        bx0, bx1 = CAR_X0, CAR_X1
        self.block = Box(bx1 - bx0, CAR_Y1 - CAR_Y0, CAR_Z1 - CAR_Z0).at((bx0 + bx1) / 2, (CAR_Y1 + CAR_Y0) / 2, CAR_Z0)
        # the servo pod on the block's top at its -x end: from the bed face up, so it prints without an overhang;
        # its +x end face (POD_XF) faces up in the print: the servo drops in from there
        self.pod = Box(POD_XF - CAR_X0, POD_Y1 - POD_Y0, POD_Z1 - CAR_Z1).at((POD_XF + CAR_X0) / 2, (POD_Y0 + POD_Y1) / 2, CAR_Z1)
        rods = [xyz(y=-XR_DY, z=ZX), xyz(y=XR_DY, z=ZX)]
        self.pocket_left = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=rods).through(self.block.left)
        self.pocket_right = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=rods).through(self.block.right)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, CAR_Z1), normal="+z")
        self.sleeve_bore = Holes(hole.bore(SLEEVE_D, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.top_plane)
        self.port("sleeve_wall", self.sleeve_bore.wall)
        # the X belt clamp's two inserts, above and below the belt strip, on the back face
        self.belt_inserts = Holes(hole.insert(M3_HEATSET),
                                  at=[xyz(x=0 * mm, z=X_BELT_Z - 8 * mm), xyz(x=0 * mm, z=X_BELT_Z + 8 * mm)]
                                  ).through(self.block.back)
        # the servo: a pocket for its body from the pod's top, two M2 pilots for its tab screws
        yc = SERVO_Y + 5.5 * mm
        self.servo_pocket = Extrude(Sketch.rect(23 * mm, 12.6 * mm).on(self.pod.right, offset=xyz(y=yc, z=SERVO_Z)),
                                    16.5 * mm, cut=True)
        self.pod_plane = Datum.frame(at=(POD_XF, 0 * mm, 0 * mm), normal="+x")
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 8 * mm,
                                  at=[xyz(y=yc - 13.75 * mm, z=SERVO_Z), xyz(y=yc + 13.75 * mm, z=SERVO_Z)]
                                  ).through(self.pod_plane)
        self.allow("potential-overhang", on=self.pocket_left, reason="the lip over the bed-side pocket: a 1.7mm ring")

    def checks(self):
        yield min_wall()


__main_part__ = PenCarriage
