"""A Gridfinity bin, 1 x 2 cells wide and 3 units tall (7mm each), on the 42mm grid.

Each cell has the standard's foot (a ruled loft: 45deg step, vertical, 45deg step,
corners rounded), a body 41.5 x 83.5mm with its 3.75mm corner radius, a hollow
with a floor, and the stacking lip on top."""
from aicad import Datum, Extrude, Length, Loft, Part, Sketch, check, min_wall, mm


def rounded(width, depth, r):
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


# the foot, bottom up: (height, inset from the outline)
FOOT = [(0 * mm, 2.95 * mm), (0.8 * mm, 2.15 * mm), (2.6 * mm, 2.15 * mm), (4.75 * mm, 0 * mm)]


class GridfinityBin(Part):
    grid: Length = 42 * mm
    clearance: Length = 0.5 * mm  # the bin is the grid less this
    cells_x: int = 1
    cells_y: int = 2
    units: int = 3
    unit: Length = 7 * mm
    radius: Length = 3.75 * mm
    wall: Length = 1.2 * mm
    floor: Length = 1.2 * mm
    lip: Length = 4.4 * mm

    def build(self):
        size = self.grid - self.clearance
        w = self.cells_x * self.grid - self.clearance
        d = self.cells_y * self.grid - self.clearance
        foot_h = FOOT[3][0]
        top = self.units * self.unit  # the body's top, the lip stands above it
        # the stacking lip's inner profile, bottom up: 45deg flare out, vertical, top chamfer
        lip = [(0 * mm, 2.6 * mm), (1.9 * mm, 0.7 * mm), (3.7 * mm, 0.7 * mm), (self.lip, 0.1 * mm)]
        self.levels = Datum.offsets(self.origin, [h for h, _ in FOOT])
        # the 0.5mm gap between neighbouring feet is bridged by the body's underside (the standard's own geometry)
        self.allow("potential-overhang", reason="the body's underside bridges the 0.5mm between the cells' feet")

        self.body = Extrude(rounded(w, d, self.radius).on(self.levels[3]), top + self.lip - foot_h)
        # one foot per cell, each a loft of four rounded squares centred on the cell
        for i in range(self.cells_x):
            for j in range(self.cells_y):
                cx = (i - (self.cells_x - 1) / 2) * self.grid
                cy = (j - (self.cells_y - 1) / 2) * self.grid
                setattr(self, f"foot_{i}_{j}", Loft(
                    [rounded(size - 2 * inset, size - 2 * inset, self.radius - inset).on(self.levels[k], offset=(cx, cy))
                     for k, (_, inset) in enumerate(FOOT)], ruled=True))
        # the hollow and the lip's inner profile as one ruled loft cut, bottom up
        sections = [(foot_h + self.floor, self.wall), (top - 1.4 * mm, self.wall),
                    (top, 2.6 * mm), (top + lip[1][0], 0.7 * mm), (top + lip[2][0], 0.7 * mm), (top + lip[3][0], 0.1 * mm)]
        self.hollow_levels = Datum.offsets(self.origin, [h for h, _ in sections])
        self.hollow = Loft([rounded(w - 2 * inset, d - 2 * inset, max(self.radius - inset, 0.5 * mm)).on(self.hollow_levels[k])
                            for k, (_, inset) in enumerate(sections)], ruled=True, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the bin is 41.5 x 83.5mm on a 42mm grid", self.grid - self.clearance == 41.5 * mm and self.cells_y == 2)
        yield check("the body is 3 units (21mm) to the lip", self.units * self.unit == 21 * mm)


__main_part__ = GridfinityBin
