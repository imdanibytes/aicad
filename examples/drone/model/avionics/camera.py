"""The camera, which comes with the video unit."""
from aicad import M2, Box, Cylinder, Datum, Holes, Part, g, hole, mm
from model.power.leads import JST_GH

DEEP, WIDE, HIGH, BACK = 20.0, 20.0, 23.3, 10.5  # BACK: from its back to the screws it tilts on (assumed)


class Camera(Part):
    """Its screws' axis along y through the origin, looking along +x."""

    process, material = "none", "aluminium_6061"
    weighs = 8.2 * g
    designation = "DJI O4 Air Unit Pro's camera and its lead"
    source = "dji.com's specifications: 25.55 x 20 x 23.3mm with its lens"

    def build(self):
        self.body = Box(DEEP * mm, WIDE * mm, HIGH * mm).at((DEEP / 2 - BACK) * mm, 0 * mm, -HIGH / 2 * mm)
        self.lens = Cylinder(8 * mm, 5.55 * mm).on(self.body.right)
        self.left = Datum.frame(at=(0 * mm, WIDE / 2 * mm, 0 * mm), normal="+y")
        self.right_side = Datum.frame(at=(0 * mm, -WIDE / 2 * mm, 0 * mm), normal="-y")
        self.left_thread = Holes(hole.tapped(M2), depth=4 * mm).through(self.left)
        self.right_thread = Holes(hole.tapped(M2), depth=4 * mm).through(self.right_side)
        self.lead_at = Datum.frame(at=(-BACK * mm, 0 * mm, 0 * mm), normal="-x")
        self.port("lead", self.lead_at, hardware=JST_GH)
