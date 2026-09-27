"""A Gridfinity storage bin, 1x2 grid units, 3 units tall: the 42mm grid,
7mm-per-u height, a stepped base ("feet") that registers on a Gridfinity
baseplate, and a stacking lip at the top rim.

Honest approximation: the real Gridfinity base and lip profiles are built
from 45-degree chamfers between the steps (so the steps print without
support). aicad's public API (Box, Cylinder, Fillet, Shell, Holes) has no
chamfer feature -- Fillet only rounds an edge between two named faces, it
does not bevel -- so the base is modelled as plain right-angle steps
(stacked boxes of decreasing footprint) and the lip as a single inset
collar, not the true two-angle lip profile. The step counts, step size and
lip width are close to the published spec but not exact, since the spec's
exact sub-millimetre breakdown isn't in aicad's own docs and re-deriving
it from the chamfer geometry aicad cannot build didn't seem worthwhile."""
from aicad import Box, Length, Part, Shell, build, check, min_wall, mm


class GridfinityBin(Part):
    units_x: int = 1
    units_y: int = 2
    units_z: int = 3
    unit: Length = 42 * mm
    u_height: Length = 7 * mm
    fit_gap: Length = 0.5 * mm  # bin is undersized vs. the grid so it drops in freely

    wall: Length = 1.2 * mm  # also the floor thickness: Shell() only takes one uniform wall

    base_step: Length = 1.6 * mm  # height of each of the 3 base steps
    base_inset: Length = 1.0 * mm  # each step is inset this much further per level

    lip_width: Length = 1.6 * mm  # the stacking lip: inset from the outer wall
    lip_height: Length = 2.4 * mm

    def build(self):
        width = self.units_x * self.unit - self.fit_gap
        depth = self.units_y * self.unit - self.fit_gap

        # The main wall, with the stacking lip (an inset collar, so a
        # second bin's feet register against it when stacked) built as a
        # solid step on top of it -- then the whole stack is hollowed in
        # one Shell call from the lip's own top face. Shelling has to
        # happen last: once a face is consumed as a Shell's opening, no
        # further feature can attach to it.
        body_height = self.units_z * self.u_height - 3 * self.base_step - self.lip_height
        self.body = Box(width, depth, body_height)
        self.lip = Box(width - 2 * self.lip_width, depth - 2 * self.lip_width, self.lip_height).on(self.body.top)
        self.cavity = Shell(self.lip.top, self.wall)

        # The stepped foot, hung off the body's floor: three boxes, each
        # narrower than the one above, stacked downward -- an honest
        # right-angle stand-in for the chamfered Gridfinity base profile.
        w1, d1 = width, depth
        self.foot1 = Box(w1, d1, self.base_step).on(self.body.bottom)
        w2, d2 = width - 2 * self.base_inset, depth - 2 * self.base_inset
        self.foot2 = Box(w2, d2, self.base_step).on(self.foot1.top)
        w3, d3 = width - 4 * self.base_inset, depth - 4 * self.base_inset
        self.foot3 = Box(w3, d3, self.base_step).on(self.foot2.top)

    def checks(self):
        yield min_wall()
        body_height = self.units_z * self.u_height - 3 * self.base_step - self.lip_height
        yield check("body wall has positive height", body_height > 0 * mm)


if __name__ == "__main__":
    print(build(GridfinityBin()))
