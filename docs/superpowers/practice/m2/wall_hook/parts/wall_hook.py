"""A wall hook, modelled in its print orientation: lying on its side, the profile (back plate, curved arm, lip)
in the layers and the width up the z axis, so the bend and the load run along the layers.

Profile axes: x is out from the wall, y is up the wall (in use). The plate's outer face is x = 0.
Two M4 screws go through the plate, countersunk on the front (x = plate)."""
from aicad import M4, Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class WallHook(Part):
    width: Length = 24 * mm  # across the layers' stack (z when printed)
    plate_h: Length = 60 * mm
    plate_t: Length = 5 * mm
    arm_t: Length = 6 * mm
    reach: Length = 38 * mm  # the arm's straight run from the wall
    bend_r: Length = 14 * mm  # the arm's inside bend radius
    lip_h: Length = 12 * mm  # the lip's straight rise after the bend
    screw: Bolt = M4

    def build(self):
        t, ri = self.arm_t, self.bend_r
        ro = ri + t
        x0 = self.reach  # the bend's centre x
        yc = ri + t  # the bend's centre y: the arm's bottom is y = 0, its top y = t
        # plate: a rectangle in the profile, extruded over the width
        self.plate = Extrude(Sketch.path().line_to((self.plate_t, 0 * mm)).line_to((self.plate_t, self.plate_h))
                             .line_to((0 * mm, self.plate_h)).close(), self.width)
        # arm and lip: one J drawn as an outline of constant thickness, starting inside the plate
        j = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((x0, 0 * mm))
             .arc_to((x0 + ro, ro), center=(x0, ro))
             .line_to((x0 + ro, ro + self.lip_h)).line_to((x0 + ri, ro + self.lip_h))
             .line_to((x0 + ri, ro)).arc_to((x0, t), center=(x0, ro), ccw=False)
             .line_to((0 * mm, t)).close())
        self.arm = Extrude(j, self.width)
        mid = self.plate_h / 2
        self.allow("potential-overhang", reason="the screw holes lie along the print's x axis; a round top about 5mm across prints")
        self.screws = Holes(clearance(self.screw), at=[(-mid + 30 * mm, 0 * mm), (-mid + 50 * mm, 0 * mm)]).through(self.plate.side[1])
        self.sink = Chamfer(1.5 * mm, edges_between=(self.plate.side[1], self.screws.wall))

    def checks(self):
        yield min_wall()
        yield check("the countersink leaves the plate", 1.5 * mm < self.plate_t - 1.2 * mm)
        yield check("the screw heads clear the arm", 30 * mm - self.screw.head_d / 2 > self.arm_t)


__main_part__ = WallHook
