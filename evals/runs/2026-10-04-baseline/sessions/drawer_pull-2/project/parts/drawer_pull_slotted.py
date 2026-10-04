"""Option 2 for the drawer pull (not the chosen design, parts/drawer_pull.py):
the same pull cut from a 40 x 12mm bar, the gap between the legs a slot
milled from the foot side in one setup (the bar stands on its back, the
cutter's axis along the way the pull points out of the drawer), both tapped
holes drilled in that same setup. The slot is open through the bar's full
12mm height, so it has no vertical inside corner for the cutter to round:
its root corners (leg to bar) are the floor's own corners, square as a flat
end mill leaves them, a stress raiser where the legs meet the bar. It is
here for `aicad compare` against the chosen design."""
from aicad import Chamfer, Datum, Extrude, Holes, Sketch, check, min_wall, mm

from parts.drawer_pull import DrawerPull


class DrawerPullSlotted(DrawerPull):
    def build(self):
        top = self.gap + self.bar_t
        centre = Datum.frame(at=(top / 2, 0 * mm, 0 * mm), normal="+z")  # x from 0 to the bar's back
        self.centre = centre
        self.body = Extrude(Sketch.rect(top, self.length).on(centre), self.stock)
        foot = self.body.side["-u"]  # the face against the drawer, n -x
        # the holes and their entry chamfer first, while the foot is one face: the slot then splits it in two
        tap = self.screw.d - self.pitch
        a = self.spacing / 2
        self.holes_a = Holes(tap, self.drill_depth, at=[(-a, 0 * mm), (a, 0 * mm)]).through(foot)
        self.entry = Chamfer(0.5 * mm, edges_between=(foot, self.holes_a.wall))
        self.slot = Extrude(Sketch.rect(self.spacing - self.leg_w, self.stock).on(foot), self.gap, cut=True)
        self.port("grip", self.slot.end, load="+x")  # the slot's floor, the bar's inside face
        self.port("drawer", self.body.side["-u"], load="-x")
        self.port("screws", self.holes_a, hardware=self.screw)
        self.allow("load-on-brace", on=self.drawer, reason=(
            "a drawer pull hangs from its screws when it opens the drawer: the load pulls it off the foot's face by "
            "design, and the screws carry it"))

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("fingers: the gap between the bar and the drawer front is 25mm or more", self.gap >= 25 * mm)


__main_part__ = DrawerPullSlotted
