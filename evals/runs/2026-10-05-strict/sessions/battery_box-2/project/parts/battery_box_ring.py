"""Option B for the lid, kept to compare (aicad compare parts/battery_box.py --option "ring parts/battery_box_ring.py"):
the same box, but its lid has a continuous skirt ring, 1.8mm thick, standing inside the box's walls, with a bump on
each long side that clicks into the same grooves. No slots and no tongues: the whole side wall of the skirt flexes,
a beam held at both ends. That wall flexes across the layers (it stands upright from the plate), where the chosen
lid's tongues flex along them."""
from aicad import Box, Chamfer, Datum, Extrude, Length, Sketch, check, mm, min_wall
from parts.battery_box import MAX_STRAIN, BatteryBox, Lid


class RingLid(Lid):
    tip_t: Length = 1.8 * mm  # the skirt's thickness

    def build(self):
        t = self.thickness
        x_leg = self.inner_w / 2 - self.gap
        inner_d = self.depth - (self.width - self.inner_w)  # the same wall all round
        y_leg = inner_d / 2 - self.gap
        self.plate = Box(self.width, self.depth, t)
        xs = [(i - (self.cells - 1) / 2) * self.pitch for i in range(self.cells)]
        self.pads = Box(self.pad_w, self.pad_l, self.zone).on(self.plate.top).at_each([(x, 0 * mm) for x in xs])
        zc = t + self.zone / 2
        for s, name in ((1, "a"), (-1, "b")):
            self.add(f"leg_{name}", Box(self.tip_t, 2 * y_leg, self.zone).on(
                self.plate.top, offset=(s * (x_leg - self.tip_t / 2), 0 * mm)))
            plane = self.add(f"bump_plane_{name}", Datum.frame(at=(0 * mm, -self.leg_l / 2, 0 * mm), normal="+y"))
            tri = (Sketch.path(start=(-s * x_leg, zc - self.bump_base / 2))
                   .line_to((-s * (x_leg + self.bump), zc)).line_to((-s * x_leg, zc + self.bump_base / 2)).close())
            self.add(f"bump_{name}", Extrude(tri.on(plane), self.leg_l))
        for s, name in ((1, "front"), (-1, "back")):
            self.add(f"end_{name}", Box(2 * x_leg - 2 * self.tip_t, self.tip_t, self.zone).on(
                self.plate.top, offset=(0 * mm, s * (y_leg - self.tip_t / 2))))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.port("seat", self.plate.top)
        self.port("pad_tops", self.pads.top)
        self.port("leg_a_in", self.leg_a.left)
        self.port("leg_b_in", self.leg_b.right)
        for port in (self.leg_a_in, self.leg_b_in):
            self.allow("port-obstructed", on=port, reason="the skirt's end walls butt this face at its two ends; the "
                       "port only measures the skirt's clearance to the box's wall (a gap() in the assembly), "
                       "nothing is jointed here")

    def checks(self):
        yield min_wall()
        y = self.bump - self.gap
        length = self.depth - (self.width - self.inner_w) - 2 * self.gap  # a side wall of the skirt, held at both ends
        yield check("a skirt wall's strain, 12 t y / L^2 (held at both ends), within half of 0.8%: it flexes across "
                    "the layers", 12 * (self.tip_t / length) * (y / length) <= MAX_STRAIN / 2)


class RingBox(BatteryBox):
    lid_class = RingLid


__main_part__ = RingBox
