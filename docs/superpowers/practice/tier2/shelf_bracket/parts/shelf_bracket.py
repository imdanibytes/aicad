"""L-bracket shelf bracket, SLS nylon (PA12). Wall leg has slotted screw
holes for vertical adjustment; shelf leg has two round holes; a diagonal
gusset stiffens the inside corner.

    uv run aicad build practice/shelf_bracket/parts/shelf_bracket.py

Two things aicad has no primitive for, discovered by trial and error against
the real CLI (no Rotate/Slot/Chamfer/Sketch/Polygon/Extrude import exists,
and Placed.on() takes no angle/rotation keyword):
  - a slotted hole. Overlapping round Holes() don't union into a slot shape;
    the cut itself fails ("invalid-solid: splits the body into N pieces")
    as soon as two holes overlap, even for just two circles. The honest
    fallback here is a row of separate, non-overlapping round holes at
    coarse vertical positions, not a continuous slot.
  - the 45-degree gusset: approximated as a staircase of stacked boxes
    (translation-only), since there is no way to place a box at an angle
    or extrude an arbitrary polygon.
"""
from aicad import M5, Bolt, Box, Fillet, Holes, Length, Part, build, check, clearance, min_wall, mm


class ShelfBracket(Part):
    process = "sls"
    material = "nylon"
    wall_leg: Length = 150 * mm   # vertical leg, against the wall
    shelf_leg: Length = 120 * mm  # horizontal leg, under the shelf
    width: Length = 25 * mm       # leg width (out of plane, x)
    thickness: Length = 4 * mm
    bolt: Bolt = M5
    slot_travel: Length = 20 * mm  # extra vertical adjustment range
    gusset_run: Length = 30 * mm   # gusset depth at the shelf
    gusset_rise: Length = 30 * mm  # gusset height up the wall
    gusset_steps: int = 8

    def build(self):
        self.shelf = Box(self.width, self.shelf_leg, self.thickness)
        self.wall = Box(self.width, self.thickness, self.wall_leg).on(
            self.shelf.top, offset=(0 * mm, self.shelf_leg / 2 - self.thickness / 2)
        )
        self.corner = Fillet(3 * mm, edges_between=(self.wall.front, self.shelf.top))

        # Staircase gusset: each step is centred (in y) further from the wall
        # than the last, stacked on the step below, approximating the
        # 45-degree diagonal with steadily shrinking rectangles.
        corner_y = self.shelf_leg / 2 - self.thickness
        step_h = self.gusset_rise / self.gusset_steps
        face = self.shelf.top
        face_center_y = 0 * mm
        for i in range(self.gusset_steps):
            depth = self.gusset_run * (self.gusset_steps - i) / self.gusset_steps
            center_y = corner_y - depth / 2
            step = Box(self.width, depth, step_h).on(face, offset=(0 * mm, center_y - face_center_y))
            setattr(self, f"gusset{i + 1}", step)
            face, face_center_y = step.top, center_y

        # No slotted-hole primitive, and overlapping Holes() fail to cut
        # ("invalid-solid: splits the body into N pieces") rather than
        # merging into a slot. Fall back to a row of separate, non-
        # overlapping holes at coarse vertical positions.
        d = clearance(self.bolt)
        spacing = d + 2 * mm

        def slot_points(v_center, count=3):
            offsets = [(i - (count - 1) / 2) * spacing for i in range(count)]
            return [(0 * mm, v_center + o) for o in offsets]

        self.wall_holes = Holes(
            d, at=slot_points(-55 * mm) + slot_points(45 * mm),
        ).through(self.wall.back)

        self.shelf_holes = Holes(
            clearance(self.bolt), at=[(0 * mm, -20 * mm), (0 * mm, -50 * mm)]
        ).through(self.shelf.top)

        self.port("wall_mount", self.wall.back)
        self.port("shelf_mount", self.shelf.top)

    def checks(self):
        yield min_wall()
        yield check("fits a standard shelf depth", self.shelf_leg <= 300 * mm)


if __name__ == "__main__":
    print(build(ShelfBracket()))
