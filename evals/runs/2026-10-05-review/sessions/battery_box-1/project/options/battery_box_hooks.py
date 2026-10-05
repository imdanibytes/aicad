"""Option for aicad compare, not built by aicad test (it is outside parts/ because one of its checks fails by
design): the same box and cells with a lid whose snap hooks are the usual vertical ones, a post hanging from the
plate with the same bump, instead of a tongue cut out of the plate. Printed plate down, the post stands upright and
bends across the layers, and at 4mm long it has to bend 0.4mm: the strain check shows the result."""
from aicad import Length, Sketch, check, mm
from aicad import Datum, Extrude, Box, Chamfer, min_wall
from parts.battery_box import CELL_D, N_CELLS, BatteryBox, Lid, cell_y, rounded


class HookLid(Lid):
    def build(self):
        t = self.thickness
        yw = self.cavity_w / 2
        self.plate = Extrude(rounded(self.length, self.width, self.corner), t)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)
        y_o = yw - self.post_gap
        self.post_plane = Datum.frame(at=(-self.post_x / 2, 0 * mm, 0 * mm), normal="+x")
        zb = t + self.bump_z
        h, bb = self.bump_h, self.bump_base
        for s, name in ((+1, "post_back"), (-1, "post_front")):
            y0 = y_o - self.post_t
            pts = [(s * y0, t - 0.2 * mm), (s * y_o, t - 0.2 * mm), (s * y_o, zb - bb / 2),
                   (s * (y_o + h), zb - bb / 2 + h), (s * (y_o + h), zb + bb / 2 - h), (s * y_o, zb + bb / 2),
                   (s * y_o, t + self.post_h), (s * y0, t + self.post_h)]
            pts = pts if s > 0 else pts[::-1]
            self.add(name, Extrude(Sketch.polygon(points=pts).on(self.post_plane), self.post_x))
        self.pads = Box(8 * mm, self.pad_w, self.pad_h).on(self.plate.end).at_each(
            [(x, cell_y(i)) for i in range(N_CELLS) for x in (-12 * mm, 12 * mm)])
        self.port("seat", self.plate.end)
        self.port("pad_tip", self.pads[0].top)

    def checks(self):
        yield min_wall()
        # a post standing on the plate, a cantilever as long as the bump's middle above the plate, post_t thick
        y = self.bump_h - self.post_gap
        length = self.bump_z
        strain = 1.5 * (self.post_t / length) * (y / length)
        yield check(f"vertical post root strain {strain * 100:.1f}% under 0.8% (PLA's allowance, typical)",
                    strain < 0.008)


class BatteryBoxHooks(BatteryBox):
    lid_part = HookLid


__main_part__ = BatteryBoxHooks
