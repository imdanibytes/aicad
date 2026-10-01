import sys
from aicad import Box, Extrude, Part, Shell, Sketch, grid, mm, Length
from aicad.kernel.evaluate import evaluate
from aicad.errors import AicadError
class Vented(Part):
    depth: Length = 3 * mm
    n: Length = 6 * mm
    wall: Length = 2 * mm
    def build(self):
        b = self.body = Box(80 * mm, 50 * mm, 30 * mm)
        self.vents = Extrude(Sketch.rect(3 * mm, 10 * mm).on(b.front).at_each(grid(round(self.n.value), 1, 6 * mm, 0 * mm)), self.depth, cut=True)
        self.cavity = Shell(b.top, self.wall)
for depth, n in [(3, 6), (1.5, 6), (3, 1), (3, 2), (2.5, 6), (2.1, 6)]:
    try:
        evaluate(Vented(depth=depth * mm, n=n * mm)); print(depth, n, "built")
    except AicadError as e:
        print(depth, n, "ERR", e)
    except Exception as e:
        print(depth, n, "EXC", type(e), e)
for pitch, depth in [(9, 3), (7, 3), (6.5, 3), (6, 2), (6, 1.9)]:
    class V2(Vented):
        def build(self):
            b = self.body = Box(80 * mm, 50 * mm, 30 * mm)
            self.vents = Extrude(Sketch.rect(3 * mm, 10 * mm).on(b.front).at_each(grid(6, 1, pitch * mm, 0 * mm)), self.depth, cut=True)
            self.cavity = Shell(b.top, self.wall)
    try:
        evaluate(V2(depth=depth * mm)); print("pitch", pitch, depth, "built")
    except AicadError as e:
        print("pitch", pitch, depth, "ERR", e)
