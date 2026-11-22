from aicad import M3, Cylinder, Holes, Part, hole, mm, xyz

from model.dims import HOBBY_SERVO, MOUNT
from model.wrist.dims import FLANGE_START, FLANGE_T

FLANGE_R = 22 * mm


class Flange(Part):
    """The printed (PETG) tool flange: a 44mm disc on the J6 servo's spline (a bore in its back) with the
    gripper's four M3 clearance holes on a 24mm square in its front face.  Frame: origin the J5 axis, x forward;
    it stands 100mm out, its face the tool flange."""

    process = "fdm"
    material = "petg"
    print_direction = (-1, 0, 0)

    def build(self):
        self.disc = Cylinder(FLANGE_R, FLANGE_T).at(FLANGE_START, 0 * mm, 0 * mm, axis="+x")
        self.spline_bore = Holes(hole.bore(HOBBY_SERVO.spline_d, fit="press"), depth=5 * mm).through(self.disc.start)
        self.mount = Holes(
            hole.clearance(M3), at=[xyz(y=MOUNT * sy, z=MOUNT * sz) for sy in (-1, 1) for sz in (-1, 1)]
        ).through(self.disc.end)
        self.port("face", self.disc.end)
