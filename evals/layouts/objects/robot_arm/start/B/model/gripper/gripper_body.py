from aicad import M3, Box, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz

from model.dims import MOUNT
from model.gripper.dims import GRIPPER_W, ROD_D, ROD_X, ROD_Z

class GripperBody(Part):
    """The printed (PETG) gripper body: a 14mm mounting plate with the flange's four M3 holes, two end blocks 12mm
    thick that carry the guide rods (pressed in), and a window between them where the jaws slide.  Frame: origin the
    flange face's centre, x forward (the body starts at the face)."""

    process = "fdm"
    material = "petg"
    print_direction = (1, 0, 0)

    def build(self):
        self.block = Box(40 * mm, GRIPPER_W, 40 * mm).at(20 * mm, 0 * mm, -20 * mm)
        self.window_frame = Datum.frame(at=(40 * mm, 0 * mm, 0 * mm), normal="+x")
        self.window = Extrude(
            Sketch.rect(GRIPPER_W - 24 * mm, 44 * mm).on(self.window_frame), 26 * mm, cut=True
        )
        self.mount = Holes(
            hole.clearance(M3), at=[xyz(y=MOUNT * sy, z=MOUNT * sz) for sy in (-1, 1) for sz in (-1, 1)]
        ).through(self.block.left)
        self.rod_seats_right = Holes(
            hole.bore(ROD_D, fit="press"), at=[xyz(x=ROD_X, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.back)
        self.rod_seats_left = Holes(
            hole.bore(ROD_D, fit="press"), at=[xyz(x=ROD_X, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.front)
        self.port("seat_face", self.block.left)
        self.port("top", self.block.top)
