"""A printable wall bracket: an L of two plates with a fillet in the inside
corner. Two M4 screws hold the upright to the wall; the shelf is bolted down
onto the base with M3 screws into heat-set inserts.

    uv run aicad build examples/wall_bracket.py
    uv run python examples/wall_bracket.py"""
from aicad import (
    M3_HEATSET, M4, Bolt, Box, Fillet, Holes, Insert, Length, Part, build, check, clearance, insert_hole, min_wall,
    mm,
)


class WallBracket(Part):
    process = "fdm"  # printed: the FDM lints (thin-wall, overhang, build volume) apply
    width: Length = 40 * mm
    depth: Length = 30 * mm
    height: Length = 50 * mm
    wall: Length = 4 * mm  # the upright
    floor: Length = 8 * mm  # the base: thick enough to keep the insert holes blind
    screw: Bolt = M4  # into the wall
    insert: Insert = M3_HEATSET  # for the shelf's screws

    def build(self):
        self.base = Box(self.width, self.depth, self.floor)
        self.upright = Box(self.width, self.wall, self.height).on(
            self.base.top, offset=(0 * mm, (self.depth - self.wall) / 2)
        )
        self.corner = Fillet(3 * mm, edges_between=(self.upright.front, self.base.top))
        spread = [(-self.width / 4, 0 * mm), (self.width / 4, 0 * mm)]
        self.wall_screws = Holes(clearance(self.screw), at=spread).through(self.upright.front)
        self.inserts = Holes(*insert_hole(self.insert), at=[(u, -self.wall) for u, _ in spread]).through(
            self.base.top
        )
        self.port("wall_mount", self.upright.back)
        self.port("shelf", self.base.top, hardware=self.insert)

    def checks(self):
        yield min_wall()
        _, depth = insert_hole(self.insert)
        yield check("insert holes stay blind", depth < self.floor)


if __name__ == "__main__":
    print(build(WallBracket()))
