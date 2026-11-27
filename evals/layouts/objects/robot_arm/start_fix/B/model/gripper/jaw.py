from aicad import Box, Holes, Part, hole, mm, xyz

from model.gripper.dims import JAW_T, ROD_D, ROD_Z

class Jaw(Part):
    """One printed (PETG) jaw: a block with two slide bores for the guide rods and a finger reaching forward.  Frame:
    centred on its own y, the rods' axis at x = 0; one class placed twice, the pair's inner faces facing."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.block = Box(20 * mm, JAW_T, 36 * mm).at(0 * mm, 0 * mm, -18 * mm)
        self.finger = Box(45 * mm, JAW_T, 20 * mm).at(32.5 * mm, 0 * mm, -10 * mm)
        self.bores_back = Holes(
            hole.bore(ROD_D, fit="slide"), at=[xyz(x=0 * mm, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.back)
        self.port("face_pos", self.finger.back)
        self.port("face_neg", self.finger.front)
