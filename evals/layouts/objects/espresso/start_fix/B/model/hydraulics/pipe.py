"""A pipe: an 8mm stainless tube (6mm bore) along a route of straight legs joined by bends; the same part at every run
between the tank, the pump, the boiler, the group and the steam wand, each with its own route (points in mm in the
machine's axes, the part placed at its origin)."""
from aicad import Part, Sketch, Spine, Sweep, mm

from model.dims import PIPE_ID, PIPE_OD
from model.hydraulics.dims import BEND


class Pipe(Part):
    process = "none"      # bought by the metre, cut and bent to its route (the fab pack's cut list)
    material = "stainless_316"

    def __init__(self, route, **params):
        super().__init__(**params)
        self.route = tuple(tuple(float(v) for v in p) for p in route)

    def build(self):
        self.spine = Spine.lines([(x * mm, y * mm, z * mm) for x, y, z in self.route], bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(PIPE_OD / 2 * mm), self.spine)
        self.bore = Sweep(Sketch.circle(PIPE_ID / 2 * mm), self.spine, cut=True)
