"""Option 2 for the VESA bracket, kept out of parts/ (its checks fail by
design): the shelf-bracket way round. The flange runs back from the leg,
toward the wall, and the monitor hangs in front of the leg, not under the
flange: the monitor's weight falls in front of every screw, so the front
screws take more than all of it and the flange's back edge presses on the
shelf. Compared with the chosen design by `aicad compare` (see the answer)."""
from aicad import Assembly, Chamfer, Datum, Extrude, Holes, Length, M4, Part, Sketch, check, clearance, gap, min_wall, mm, no_interference
from parts.vesa_bracket import (CG_OFFSET, G, MONITOR_KG, SAFETY, SHELF_T, WITHDRAWAL_N, WOOD, Monitor, Shelf, VESA)


class RearBracket(Part):
    process = "cnc"
    material = "aluminium_6061"
    width: Length = 120 * mm
    leg: Length = 8 * mm
    flange: Length = 8 * mm
    reach: Length = 68 * mm  # the flange behind the leg's back face
    height: Length = 249 * mm
    corner: Length = 8 * mm
    monitor_h: Length = 323 * mm
    drop_gap: Length = 25 * mm  # the monitor's top under the shelf: it is not under the flange now
    row1: Length = 24 * mm  # the screw rows, behind the leg's back face
    row2: Length = 58 * mm
    side: Length = 30 * mm

    def build(self):
        t, f, H, r = self.leg, self.flange, self.height, self.reach
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="bottom")
            .line_to((t, H), key="front")
            .line_to((-r, H), key="top")
            .line_to((-r, H - f), key="tip")
            .line_to((0 * mm, H - f), key="underside").fillet(self.corner)
            .close(key="back")
            .on(self.side_plane), self.width)
        centre = H - self.drop_gap - self.monitor_h / 2
        mid = H / 2
        pattern = [(u, centre - mid + v) for u in (-VESA / 2, VESA / 2) for v in (-VESA / 2, VESA / 2)]
        self.vesa_holes = Holes(clearance(M4), at=pattern).through(self.profile.side["front"])
        cx = (t - r) / 2
        screws = [(-x - cx, y) for x in (self.row1, self.row2) for y in (-self.side, self.side)]
        self.shelf_holes = Holes(clearance(WOOD), at=screws).through(self.profile.side["top"])
        self.sink = Chamfer((WOOD.head_d - clearance(WOOD)) / 2,
                            edges_between=(self.profile.side["underside"], self.shelf_holes.wall))
        self.port("monitor", self.profile.side["front"], load="down")
        self.port("vesa", self.vesa_holes, hardware=M4)
        self.port("shelf", self.profile.side["top"], load="up")
        self.port("fixings", self.shelf_holes, hardware=WOOD)
        self.allow("load-on-brace", on=self.shelf,
                   reason="a hung part: the shelf holds the flange up by screws, so the load points out of the "
                          "top face by design")

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("the monitor's weight falls between the two screw rows, so no screw is levered out",
                    -self.row2 < self.leg + CG_OFFSET < -self.row1 or -self.row1 < self.leg + CG_OFFSET < -self.row2)
        yield check("a screw takes at most a third of the 300N it holds, at 5 times the monitor's weight",
                    self.worst_screw_newtons() <= WITHDRAWAL_N / 3)

    def worst_screw_newtons(self):
        """The flange as a rigid plate turning about its back edge: a screw's pull grows with its distance from
        that edge; the weight, at the monitor's centre of mass in front of the leg, sets the moment."""
        w = MONITOR_KG * G * SAFETY
        x_edge = -(self.reach / mm)
        d = [(-(self.row1 / mm)) - x_edge, (-(self.row2 / mm)) - x_edge]
        xw = (self.leg + CG_OFFSET) / mm
        k = w * (xw - x_edge) / (2 * (d[0] ** 2 + d[1] ** 2))
        return k * max(d)


class RearHung(Assembly):
    def build(self):
        b = self.bracket = RearBracket()
        self.shelf = Shelf().at(-93 * mm + 150 * mm, 0 * mm, b.height)  # 25mm from the wall behind the flange
        centre = b.height - b.drop_gap - b.monitor_h / 2
        self.monitor = Monitor().at(b.leg + 30 * mm, 0 * mm, centre - 161.5 * mm)

    def checks(self):
        yield no_interference(self.monitor, self.bracket)
        yield gap(self.bracket.monitor, self.monitor.back, at_most=0.01 * mm)
        yield gap(self.shelf.underside, self.bracket.shelf, at_most=0.01 * mm)


__main_part__ = RearHung
