"""The camera in its bracket, tilted by hand and held by its two side screws."""
from aicad import Assembly, mm
from aicad.parts import Screw
from model.airframe.camera_bracket import CAMERA_W, CAMERA_X, CAMERA_Z, WALL, CameraBracket
from model.avionics.camera import Camera


class CameraHead(Assembly):
    """In the drone's axes."""

    def build(self):
        self.bracket = CameraBracket()
        self.camera = Camera().at(CAMERA_X * mm, 0 * mm, CAMERA_Z * mm)
        out = CAMERA_W / 2 + 0.2 + WALL
        self.left_screw = Screw("ISO 4762 M2", length=6 * mm).at(CAMERA_X * mm, out * mm, CAMERA_Z * mm, axis="-y")
        self.right_screw = Screw("ISO 4762 M2", length=6 * mm).at(CAMERA_X * mm, -out * mm, CAMERA_Z * mm, axis="+y")
        self.port("lead", self.camera.lead)
