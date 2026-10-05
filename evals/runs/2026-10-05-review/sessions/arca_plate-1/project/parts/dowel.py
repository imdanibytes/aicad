"""The anti-twist dowel: a bought-in ISO 2338 hardened steel pin, 3mm
diameter (m6) by 8mm, pressed into the plate's blind H7 hole. It stands 2mm
proud of the plate's camera face, into the camera's anti-rotation hole.
`process = "none"`: bought in, not machined."""
from aicad import Cylinder, Length, Part, mm


class Dowel(Part):
    process = "none"
    material = "steel"  # defined in project.toml
    diameter: Length = 3 * mm  # ISO 2338, m6
    length: Length = 8 * mm

    def build(self):
        self.pin = Cylinder(self.diameter / 2, self.length)
        self.port("foot", self.pin.start)  # the end pressed into the plate's hole
        # the camera's anti-rotation hole pushes on the pin's side when the camera tries to twist: across the
        # plate's width, at the pin (the twist about the screw is along y there)
        self.port("hole_wall", self.pin.side, load="+y")


__main_part__ = Dowel
