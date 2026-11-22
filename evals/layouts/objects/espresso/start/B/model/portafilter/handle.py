"""The portafilter's handle: a turned beech grip on the body's spigot."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.portafilter.dims import HANDLE_D, HANDLE_LEN, SOCKET_DEPTH, SPIGOT_D


class Handle(Part):
    process = "turn"
    material = "beech"

    def build(self):
        self.grip = Cylinder(HANDLE_D / 2 * mm, HANDLE_LEN * mm)
        # the socket on the spigot, 1mm over its diameter
        self.port("tip", self.grip.end)
        self.socket = Extrude(Sketch.circle((SPIGOT_D + 1) / 2 * mm).on(self.grip.start), SOCKET_DEPTH * mm, cut=True)
