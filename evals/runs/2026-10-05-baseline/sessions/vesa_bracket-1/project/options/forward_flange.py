"""Option 2 for aicad compare: the flange in front of the plate, over the
monitor's top edge, no braces. Not part of the project's parts (not built by
aicad test): it is the structure that was weighed and not chosen."""
from aicad import Chamfer, Datum, Extrude, Holes, Length, M4, Sketch, check, clearance, min_wall, mm
from parts.vesa_bracket import WOOD_SCREW, VesaBracket


class ForwardFlange(VesaBracket):
    screw_rows = (14 * mm, 42 * mm)  # y from the plate's front face: over the monitor's top
    monitor_cog: Length = 25 * mm

    def build(self):
        H = self.height
        t = self.plate
        ft = self.flange_t
        reach = self.depth - t  # the flange in front of the plate
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((-t, 0 * mm), key="bottom")
            .line_to((-t, H), key="rear")
            .line_to((reach, H), key="top")
            .line_to((reach, H - ft), key="tip")
            .line_to((0 * mm, H - ft), key="under").fillet(self.corner)
            .close(key="front")
            .on(self.side_plane),
            self.width)
        self.vesa_holes = Holes(clearance(M4), at=[
            (u, self.vesa_z - H / 2 + v) for u in (-self.vesa / 2, self.vesa / 2) for v in (-self.vesa / 2, self.vesa / 2)
        ]).through(self.profile.side["front"])
        mid = (reach - t) / 2
        self.shelf_holes = Holes(clearance(WOOD_SCREW), at=[
            (u, y - mid) for u in (-self.screw_x, self.screw_x) for y in self.screw_rows
        ]).through(self.profile.side["top"])
        self.break_top = Chamfer(0.5 * mm, edges_of=self.profile.side["top"])
        self.break_tip = Chamfer(0.5 * mm, edges_of=self.profile.side["tip"])
        self.break_bottom = Chamfer(0.5 * mm, edges_of=self.profile.side["bottom"])
        self.port("fixings", self.vesa_holes, hardware=M4)
        self.port("monitor", self.profile.side["front"], load="down")
        self.port("shelf", self.profile.side["top"], load="up")
        self.port("shelf_fixings", self.shelf_holes, hardware=WOOD_SCREW)
        self.allow("load-on-brace", on=self.shelf,
                   reason="the flange hangs from the shelf by its screws, in tension, by design")

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check(f"screws: the worst of 4 pulls {self.screw_pull():.0f}N at 4 times the monitor's weight, under "
                    f"one screw's assumed grip {self.screw_grip():.0f}N", self.screw_pull() <= self.screw_grip())
