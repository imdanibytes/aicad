"""A Gridfinity bin, 1 x 2 cells and 3 height units (42mm grid, 7mm height unit).

Printed as modelled, base down. Footprint 41.5 x 83.5mm (each cell 0.5mm under the 42mm pitch), total height
21mm to the top of the stacking lip. One base profile under each cell: a 0.8mm 45deg chamfer, a 1.8mm vertical,
a 2.15mm 45deg chamfer (4.75mm in all, drawn as a ruled loft). A body above it, one pocket with a stacking lip at
its mouth, shaped as the base's own profile so the next bin's feet seat in it. Corners are square (no corner radius
and no magnet holes)."""
from aicad import Datum, Extrude, Length, Loft, Part, Sketch, check, min_wall, mm

PITCH = 42 * mm
UNIT = 7 * mm


class GridfinityBin(Part):
    nx: int = 1  # cells along x
    ny: int = 2  # cells along y
    units: int = 3  # height units
    tol: Length = 0.5 * mm  # a bin is this much under its cells' pitch
    wall: Length = 1.2 * mm
    floor_z: Length = 6 * mm  # the pocket's floor above the bed

    # the base's profile: height and inset from the cell outline, bottom up
    BASE = ((0.0, 2.95), (0.8, 2.15), (2.6, 2.15), (4.75, 0.0))
    # the pocket's profile at the lip: height above the lip's start and inset from the outline
    LIP = ((0.0, 1.2), (1.75, 2.95), (2.55, 2.15), (4.35, 2.15), (5.3, 1.2), (6.2, 1.2))  # the last is above the top face

    def build(self):
        w, d = self.nx * PITCH - self.tol, self.ny * PITCH - self.tol
        top = self.units * UNIT
        base_h = self.BASE[-1][0] * mm
        lip_z = top - self.LIP[-2][0] * mm  # the lip's profile runs up to the top face; one more point overshoots it
        self.base_levels = Datum.offsets(self.origin, [h * mm for h, _ in self.BASE])
        self.lip_levels = Datum.offsets(self.origin, [lip_z + h * mm for h, _ in self.LIP])
        self.floor_level = Datum.offset(self.origin, base_h)
        self.body = Extrude(Sketch.rect(w, d).on(self.floor_level), top - base_h)
        self.allow("potential-overhang", reason="between the two feet the body bottoms out on a 0.5mm strip, a bridge")
        cells = [((i - (self.nx - 1) / 2) * PITCH, (j - (self.ny - 1) / 2) * PITCH)
                 for i in range(self.nx) for j in range(self.ny)]
        for k, (cx, cy) in enumerate(cells):
            sections = [Sketch.rect(PITCH - self.tol - 2 * inset * mm, PITCH - self.tol - 2 * inset * mm)
                        .on(self.base_levels[i], offset=(cx, cy)) for i, (_, inset) in enumerate(self.BASE)]
            setattr(self, f"foot_{k}", Loft(sections, ruled=True))
        # the pocket: a ruled loft for the lip (overshooting the top by 0.9mm), and straight walls below it
        sections = [Sketch.rect(w - 2 * inset * mm, d - 2 * inset * mm).on(self.lip_levels[i])
                    for i, (_, inset) in enumerate(self.LIP)]
        self.lip = Loft(sections, ruled=True, cut=True)
        self.pocket = Extrude(Sketch.rect(w - 2 * self.wall, d - 2 * self.wall).on(self.lip_levels[0]),
                              lip_z - self.floor_z, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the footprint is under the grid", self.nx * PITCH - self.tol < self.nx * PITCH)
        yield check("the pocket floor is above the base", self.floor_z > self.BASE[-1][0] * mm)
        yield check("the lip is above the pocket floor", self.units * UNIT - 5.3 * mm > self.floor_z)


__main_part__ = GridfinityBin
