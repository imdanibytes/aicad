"""A Gridfinity bin, 1 x 2 units wide and 3 units tall, with the standard's foot
profile on a 42mm grid and a stacking lip, printed feet down.

Intake (given = from the task, assumed = my choice):
- purpose: a storage bin for small parts that drops into a Gridfinity
  baseplate and stacks under another bin (given: "Gridfinity bin, 1x2x3u");
- what it holds: loose small parts, a few hundred grams (assumed); one open
  compartment, no dividers, no label tab, no finger scoop (assumed: plain);
- plain or fancy: plain, one printed part (assumed);
- constraints: FDM, PLA (given), 0.4mm nozzle (assumed); the footprint and
  height are the standard's (given): 1 unit across, 2 units long, 3 units tall.

The standard (working-to-a-standard): Gridfinity, a 1 x 2 x 3 unit bin. Every
size is a named constant below, its source on its line. The values are
`working-to-a-standard`'s resources/numbers.md (the Gridfinity specification,
typical until checked against it); the two values the numbers do not give are
marked, with how I derived them:
- the grid pitch 42mm and the height unit 7mm; the bin is 0.5mm less than the
  grid each way (41.5 x 83.5mm: the gap to its neighbour is the standard's, so I
  add no printer allowance on top, as the skill says);
- the foot, 4.75mm tall, a ruled loft of four rounded sections on the profile
  0.8mm at 45deg, 1.8mm upright, 2.15mm at 45deg; its outline radius is
  3.75mm at the top, each section's radius that less its inset;
- the height: 3 units = 21mm from the bottom of the feet to the top of the wall
  (I name the one I match: the lip stands above that, to 25.4mm);
- the stacking lip: 0.7mm at 45deg, 1.8mm upright, 1.9mm at 45deg (4.4mm tall).
  The numbers give its heights and angles but not where the profile sits across
  the wall: I put its upright at the inset of the foot's upright, 2.15mm, so
  the foot of a bin above meets it (typical, derived, not from the document);
- the wall is the project's min_wall, 1.2mm (typical; the standard allows
  thinner, the 0.4mm printer does not).

Options considered:
1. one printed bin, feet as a ruled loft of rounded sections, the lip as the
   top of the same cavity loft (chosen): the whole inside, from the floor to
   the lip's top, is one loft cut, so nothing hangs in the air;
2. a bin with a plain square-footed slab: prints the same, but it does not seat
   in a baseplate (the standard's rounded steps are what seat it);
3. the lip as a separate ring part: two parts to glue for nothing.
Chosen: 1.

Printing (designing-for-fdm): feet down on the bed, the opening up. The bed
face is the bottom of the feet, whose 0.8mm 45deg step is the bed chamfer,
larger than 0.5mm. The cavity is one pocket from the top that stops above the
feet (a solid 6mm floor), not a Shell. Under the lip the cavity narrows
at 45deg (down to the wall's inside), so nothing under it faces down more than
45deg: a departure from the standard's lip profile, which has no stated
underside (an overhang would need a bridge); the 2.85mm-deep wedge it adds is
mine."""
from aicad import Datum, Extrude, Length, Loft, Part, Sketch, check, min_wall, mm

# Gridfinity (the specification; working-to-a-standard resources/numbers.md, typical)
GRID = 42 * mm  # the baseplate's pitch
UNIT = 7 * mm  # a height unit
GAP = 0.5 * mm  # a bin is this much smaller than the grid, overall (the standard's own clearance)
R_TOP = 3.75 * mm  # the outline's corner radius, at the foot's top and up the body
# the foot, bottom up: (height above the bed, inset from the outline): 0.8 at 45deg, 1.8 upright, 2.15 at 45deg
FOOT = [(0 * mm, 2.95 * mm), (0.8 * mm, 2.15 * mm), (2.6 * mm, 2.15 * mm), (4.75 * mm, 0 * mm)]
# the stacking lip, from its top inward and down: 0.7 at 45deg, 1.8 upright, 1.9 at 45deg
LIP_CHAMFER, LIP_UPRIGHT, LIP_LOWER = 0.7 * mm, 1.8 * mm, 1.9 * mm
LIP_INSET = 2.15 * mm  # typical, derived: the lip's upright sits at the foot's upright inset, so a foot above meets it


def rounded(width, depth, r):
    """A width x depth rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


def radius(inset):
    """The corner radius of a section inset from the outline: the outline's less the inset, 0.4mm at least."""
    return max(R_TOP - inset, 0.4 * mm)


class GridfinityBin(Part):
    cells_x: int = 1  # units across
    cells_y: int = 2  # units along
    units: int = 3  # height units: 7mm each, from the bottom of the feet to the top of the wall
    wall: Length = 1.2 * mm  # the project's min_wall
    floor_top: Length = 6 * mm  # the cavity's floor above the bed: 1.25mm over the feet's top

    def build(self):
        w, d = self.cells_x * GRID - GAP, self.cells_y * GRID - GAP
        foot_h = FOOT[-1][0]
        wall_top = self.units * UNIT
        lip_h = LIP_CHAMFER + LIP_UPRIGHT + LIP_LOWER
        top = wall_top + lip_h
        # the body that joins the feet, first (a loft that touches nothing is refused): the outline from the foot's top
        # to the lip's top
        self.levels = Datum.offsets(self.origin, [h for h, _ in FOOT])
        self.body = Extrude(rounded(w, d, R_TOP).on(self.levels[-1]), top - foot_h)
        # one foot per unit, on the 42mm pitch
        for i in range(self.cells_x):
            for j in range(self.cells_y):
                at = ((i - (self.cells_x - 1) / 2) * GRID, (j - (self.cells_y - 1) / 2) * GRID)
                setattr(self, f"foot_{i}_{j}", Loft(
                    [rounded(GRID - GAP - 2 * inset, GRID - GAP - 2 * inset, radius(inset)).on(self.levels[k], offset=at)
                     for k, (_, inset) in enumerate(FOOT)], ruled=True))
        # the cavity, bottom up: the wall's inside up to a 45deg wedge that is the lip's underside, then the lip's own
        # inside, 1.9mm at 45deg, 1.8mm upright, 0.7mm at 45deg, out to the top. (height, inset)
        lip_low = LIP_INSET + LIP_LOWER  # the inset where the lip meets the wall top
        steps = [(self.floor_top, self.wall), (wall_top - (lip_low - self.wall), self.wall), (wall_top, lip_low),
                 (wall_top + LIP_LOWER, LIP_INSET), (wall_top + LIP_LOWER + LIP_UPRIGHT, LIP_INSET),
                 (top, LIP_INSET - LIP_CHAMFER)]
        self.cavity_levels = Datum.offsets(self.origin, [h for h, _ in steps])
        self.cavity = Loft([rounded(w - 2 * inset, d - 2 * inset, radius(inset)).on(self.cavity_levels[k])
                            for k, (_, inset) in enumerate(steps)], ruled=True, cut=True)
        # the body's underside between the feet: a notch at each junction of two cells, 0.5mm wide with the feet's
        # rounded corners opening it to 2 x 3.75mm = 8mm at the outline, a bridge under the typical 10mm
        self.allow("potential-overhang", on=self.body,
                   reason="the body's underside between two feet: the 0.5mm gap, 8mm wide at the outline between "
                          "their rounded corners (2 x 3.75mm radius): a bridge under 10mm, the standard's own")

    def checks(self):
        yield min_wall()
        w, d = self.cells_x * GRID - GAP, self.cells_y * GRID - GAP
        yield check("the foot's steps are 45deg where the standard says: 0.8mm in over 0.8mm, then 2.15 over 2.15",
                    abs((FOOT[0][1] - FOOT[1][1]) - (FOOT[1][0] - FOOT[0][0])) < 0.001 * mm
                    and abs((FOOT[2][1] - FOOT[3][1]) - (FOOT[3][0] - FOOT[2][0])) < 0.001 * mm
                    and abs(FOOT[2][1] - FOOT[1][1]) < 0.001 * mm)
        yield check("the foot stands 4.75mm: its steps are 0.8 + 1.8 + 2.15 (the standard)",
                    abs(FOOT[-1][0] - 4.75 * mm) < 0.001 * mm)
        yield check("the stacking lip is 4.4mm tall: 0.7 + 1.8 + 1.9 (the standard)",
                    abs(LIP_CHAMFER + LIP_UPRIGHT + LIP_LOWER - 4.4 * mm) < 0.001 * mm)
        yield check("a solid floor of 2mm or more under the cavity, and above the feet's top (typical)",
                    self.floor_top - FOOT[-1][0] >= 1 * mm and self.floor_top >= 2 * mm)
        yield check("the lip's top is 1.2mm wide or more at the foot-upright inset: no thin-wall allowance needed",
                    LIP_INSET - LIP_CHAMFER >= 1.2 * mm)
        yield check("the wall is the project's min_wall or more", self.wall >= 1.2 * mm)
        lip_low = LIP_INSET + LIP_LOWER  # the inset where the lip meets the wall's top
        yield check("the opening at the lip's narrowest is 30mm across or more, so a hand or a part gets in (typical)",
                    w - 2 * lip_low >= 30 * mm and d - 2 * lip_low >= 30 * mm)


__main_part__ = GridfinityBin
