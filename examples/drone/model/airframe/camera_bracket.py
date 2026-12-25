"""What holds the camera in front of the plates."""
from aicad import M2, M3, Datum, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz
from model.airframe.plates import CAMERA_SCREWS
from model.dims import GAP

CAMERA_X, CAMERA_Z = 72.0, 1.0   # the camera's two side screws, the axis it tilts on
CAMERA_W = 20.0
WALL = 2.5


class CameraBracket(Part):
    """A floor screwed to the bottom plate and two cheeks forward of it, the camera between them on an M2 screw each side.
    In the drone's axes."""

    def build(self):
        half = CAMERA_W / 2 + 0.2 + WALL
        self.under = Datum.offset(self.origin, -GAP / 2 * mm)
        floor = [(39, -12), (44.5, -17.5), (60, -17.5), (60, 17.5), (44.5, 17.5), (39, 12)]  # its corners clear the arms' clamps
        self.floor = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in floor]).on(self.under), 3 * mm)
        self.left_face = Datum.frame(at=(0 * mm, half * mm, 0 * mm), normal="-y")
        self.right_face = Datum.frame(at=(0 * mm, -half * mm, 0 * mm), normal="+y")
        for name, face, way in (("left", self.left_face, 1), ("right", self.right_face, -1)):
            cheek = (Sketch.path((way * 54 * mm, -GAP / 2 * mm)).line_to((way * 60 * mm, -GAP / 2 * mm))
                     .line_to((way * (CAMERA_X + 4) * mm, (CAMERA_Z - 4) * mm)).line_to((way * (CAMERA_X + 4) * mm, (CAMERA_Z + 4) * mm))
                     .line_to((way * (CAMERA_X - 5) * mm, (CAMERA_Z + 4) * mm)).line_to((way * 54 * mm, (3 - GAP / 2) * mm)).close())
            setattr(self, name, Extrude(cheek.on(face), WALL * mm))
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=y * mm) for x, y in CAMERA_SCREWS]).through(self.floor.end)
        self.pivot_at = Datum.frame(at=(CAMERA_X * mm, half * mm, CAMERA_Z * mm), normal="+y")
        self.pivots = Holes(hole.clearance(M2), until="all").through(self.pivot_at)

    def checks(self):
        yield min_wall(1 * mm)
