"""The stage's frame (PETG, printed upright on its foot): a 120 x 50 x 8mm foot holding the rods' lower ends (the
left rod pressed, the right one sliding: one fixed, one floating, so they never bind) and the lead screw's free end
in a loose guide (fixed at the motor only), four M3 holes down to the base plate's nut traps, and a 100 x 10 x 200mm
spine at the back carrying the motor plate on two heat-set inserts. The spine stands 30mm behind the axis: the motor
screws' hand zones (reach) clear it, and the back foot screws' (y = 18) clear its front face by 2mm."""
from aicad import M3, M3_HEATSET, Box, Holes, Part, hole, min_wall, mm, xyz

ROD_X = 26 * mm
SPINE_Y = 35 * mm  # the spine's centre line: its front face at y = 30
FOOT = [xyz(x=sx * 52 * mm, y=y * mm) for sx in (-1, 1) for y in (-2, 18)]  # 8mm in from the foot's ends and front


class Frame(Part):
    def build(self):
        self.foot = Box(120 * mm, 50 * mm, 8 * mm).at(0 * mm, 15 * mm, 0 * mm)
        self.spine = Box(100 * mm, 10 * mm, 200 * mm).at(0 * mm, SPINE_Y, 0 * mm)
        self.fixed_seat = Holes(hole.bore(8 * mm, fit="press"), 6 * mm, at=[xyz(x=-ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.floating_seat = Holes(hole.bore(8 * mm, fit="slide"), 6 * mm, at=[xyz(x=ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.guide = Holes(hole.bore(8 * mm, fit="slide"), 5 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.foot.top)
        self.foot_screws = Holes(hole.clearance(M3), at=FOOT).through(self.foot.top)
        self.plate_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=sx * 30 * mm, y=SPINE_Y) for sx in (-1, 1)]
                                   ).through(self.spine.top)

    def checks(self):
        yield min_wall()


__main_part__ = Frame
