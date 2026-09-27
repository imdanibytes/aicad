"""A printable wall bracket: an L of two plates, two screw holes in the base
(to screw up into the shelf), and a fillet in the inside corner. The upright's
back face mounts to the wall; the base's top carries the shelf.
Run: uv run python examples/wall_bracket.py"""
from aicad import Box, Fillet, Holes, Length, Part, evaluate, mm


class WallBracket(Part):
    width: Length = 40 * mm
    depth: Length = 30 * mm
    height: Length = 50 * mm
    wall: Length = 4 * mm
    screw_hole: Length = 4.5 * mm

    def build(self):
        self.base = Box(self.width, self.depth, self.wall)
        self.upright = Box(self.width, self.wall, self.height).on(
            self.base.top, offset=(0 * mm, self.depth / 2 - self.wall / 2)
        )
        self.screws = Holes(
            self.screw_hole, at=[(-self.width / 4, -self.wall), (self.width / 4, -self.wall)]
        ).through(self.base.top)
        self.corner = Fillet(3 * mm, edges_between=(self.upright.front, self.base.top))
        self.port("wall_mount", self.upright.back)  # it faces the wall
        self.port("shelf", self.base.top)  # a shelf rests on top of the arm


if __name__ == "__main__":
    from aicad.kernel.faces import volume

    bracket = WallBracket()
    built = evaluate(bracket)
    print(f"{bracket.path}: volume {volume(built.body.shape):.0f} mm^3")
    for feature in bracket.features:
        print(" ", feature.path, type(feature).__name__)
    print("  ports:", ", ".join(map(str, bracket.ports.values())))
