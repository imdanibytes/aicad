"""An L shelf bracket, SLS nylon: a shelf leg with two round holes, a wall
leg with two vertical adjustment slots, and a rounded inside corner (Tier 2
practice, redone in M2a: the slots are one `Sketch.slot` cut, a pattern of
two placed `.at_each()`)."""
from aicad import M5, Bolt, Box, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, deg, min_wall, mm


class ShelfBracket(Part):
    process = "sls"
    material = "nylon"
    wall_leg: Length = 150 * mm
    shelf_leg: Length = 120 * mm
    width: Length = 25 * mm
    thickness: Length = 4 * mm
    bolt: Bolt = M5
    travel: Length = 12 * mm  # the slots' vertical adjustment

    def build(self):
        self.shelf = Box(self.width, self.shelf_leg, self.thickness)
        self.wall = Box(self.width, self.thickness, self.wall_leg).on(
            self.shelf.top, offset=(0 * mm, self.shelf_leg / 2 - self.thickness / 2)
        )
        self.corner = Fillet(3 * mm, edges_between=(self.wall.front, self.shelf.top))
        d = clearance(self.bolt)
        # wall.back: n +y, u -x, v +z; a slot's length runs along u, so turn it 90deg to run up the wall;
        # the poses are in wall.back's frame: 45mm above its centre, and 40mm below
        self.slots = Extrude(
            Sketch.slot(d + self.travel, d).on(self.wall.back, turn=90 * deg).at_each(
                [(0 * mm, 45 * mm), (0 * mm, -40 * mm)]),
            cut=True,
        )
        self.shelf_holes = Holes(d, at=[(0 * mm, -20 * mm), (0 * mm, -50 * mm)]).through(self.shelf.top)

    # the two slots by the names the Task 3 practice test reads
    @property
    def upper_slot(self):
        return self.slots[0]

    @property
    def lower_slot(self):
        return self.slots[1]

    def checks(self):
        yield min_wall()
        yield check("fits a standard shelf depth", self.shelf_leg <= 300 * mm)
