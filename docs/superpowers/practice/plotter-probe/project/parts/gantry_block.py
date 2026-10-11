"""A gantry end block (PETG): rides the Y rod on two LM8UU and holds the ends of the two X rods."""
from aicad import M3_HEATSET, M4_HEATSET, Box, Holes, Part, hole, min_wall, mm, xyz
from aicad.parts import LM8UU
from layout import *
from parts.plates import XIdlerPlate, XMotorPlate


class GantryBlock(Part):
    sx = 1
    print_direction = (0, 1, 0)   # standing on its front face: both bearing bores print upright

    def build(self):
        sx = self.sx
        self.block = Box(BLK_W, BLK_L, BLK_Z1 - BLK_Z0).at(sx * RY, 0 * mm, BLK_Z0)
        at = [xyz(x=sx * RY, z=ZY)]
        self.pocket_front = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.front)
        self.pocket_back = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.back)
        inner = self.block.left if sx > 0 else self.block.right
        outer = self.block.right if sx > 0 else self.block.left
        rods = [xyz(y=-XR_DY, z=ZX), xyz(y=XR_DY, z=ZX)]
        self.rod_front = Holes(hole.bore(8 * mm, fit="press" if sx < 0 else "slide"), XROD_SEAT, at=rods[:1]).through(inner)
        self.rod_back = Holes(hole.bore(8 * mm, fit="slide"), XROD_SEAT, at=rods[1:]).through(inner)
        # the plate on this block's top: the left one carries the X motor, the right one the X idler
        attach = XMotorPlate.attach if sx < 0 else XIdlerPlate.attach
        self.plate_inserts = Holes(hole.insert(M4_HEATSET), at=[xyz(x=x, y=y) for x, y in attach]).through(self.block.top)
        if sx > 0:
            # the Y belt's post: a full-length rib on the outer face, the belt's near run against its face, the clamp
            # plate's two M3 above and below the strip
            self.post = Box(Y_POST_X1 - BLK_OUT, BLK_L, Y_POST_Z1 - BLK_Z0).at((BLK_OUT + Y_POST_X1) / 2, 0 * mm, BLK_Z0)
            self.belt_inserts = Holes(hole.insert(M3_HEATSET),
                                      at=[xyz(y=0 * mm, z=Y_BELT_Z - 8 * mm), xyz(y=0 * mm, z=Y_BELT_Z + 8 * mm)]
                                      ).through(self.post.right)
        self.port("plate_seat", self.block.top, load="down")   # the belt plate and what hangs from it
        self.allow("potential-overhang", on=self.pocket_front, reason="the lip over the bed-side pocket: a 1.7mm ring")

    def checks(self):
        yield min_wall()


class GantryBlockL(GantryBlock):
    sx = -1


class GantryBlockR(GantryBlock):
    sx = 1


__main_part__ = GantryBlockR
