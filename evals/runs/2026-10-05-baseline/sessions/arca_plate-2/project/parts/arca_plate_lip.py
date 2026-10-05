"""Option 3 for the Arca-Swiss plate: a lip instead of the anti-twist pin
(the chosen design is parts/arca_plate.py; read its docstring first).

A 4mm rib stands 3mm out of the camera face along one long edge (1mm in from it), and the
camera's body edge butts against it: the camera cannot turn on the screw
because the lip is in the way, and no hole is needed in the camera. It is
for a camera whose base has a flat edge to butt against (assumed); the pin
option needs a hole in the camera instead.

What it costs, against the pin option (aicad compare parts/arca_plate.py
parts/arca_plate_lip.py): the bar is 13mm, not 10mm, so the plate is 3mm taller and
heavier; the camera face is machined (the lip stands on it), so it cannot be
the stock's own datum face: a second setup, the plate turned over and held by
its bevels in soft jaws, to cut the face down to the lip."""
from aicad import Chamfer, Extrude, Length, Sketch, check, mm
from parts.arca_plate import CLAMP_WIDTH, ArcaPlate


class ArcaPlateLip(ArcaPlate):
    lip: Length = 3 * mm  # the rib's height out of the camera face
    stock_t: Length = 13 * mm  # the bar: the plate and the lip
    lip_w: Length = 4 * mm  # the rib's width, along the edge

    def build(self):
        super().build()
        self.allow("port-obstructed", on=self.camera, reason="the lip is the camera's stop: the camera body butts "
                   "against it and sits on the rest of the face, so the lip is meant to stand on the camera port's face")

    def anti_twist(self):
        """The lip, on the camera face along its +x edge: machined out of the thicker bar."""
        offset = CLAMP_WIDTH / 2 - self.lip_w / 2 - 1 * mm  # 1mm in from the edge, so the edge break still has its edge
        self.lip_rib = Extrude(Sketch.rect(self.lip_w, self.length).on(self.body.side["camera"], offset=(offset, 0 * mm)),
                               self.lip)

    def anti_twist_mouths(self):
        pass

    def anti_twist_checks(self):
        yield check("the lip stands 2 to 4mm out of the camera face and is 3mm wide or more (typical)",
                    2 * mm <= self.lip <= 4 * mm and self.lip_w >= 3 * mm)
        yield check("the lip clears the screw's hole: the counterbore's edge is 3mm or more inside it",
                    CLAMP_WIDTH / 2 - 1 * mm - self.lip_w - self.cbore_d / 2 >= 3 * mm)
