"""Option 2 for the VESA bracket: the same L with two gusset ribs behind the
plate, below the flange, kept out of parts/ because it is only for
`aicad compare` (it is not the design chosen)."""
from aicad import Extrude, Length, Sketch, mm
from parts.vesa_bracket import Hanging, VesaBracket


class BracedBracket(VesaBracket):
    rib: Length = 8 * mm  # each rib's thickness
    rib_y: Length = 40 * mm  # their distance from the centre line, between the VESA holes' columns
    rib_run: Length = 60 * mm  # along the flange, and down the plate

    def build(self):
        super().build()
        t, tf, H, W = self.plate, self.flange, self.drop(), self.width
        tri = [(t, H - tf), (t, H - tf - self.rib_run), (t + self.rib_run, H - tf)]
        # on the side plane (n -y, at y=+W/2), lifted along n to each rib's +y face, then extruded along -y
        self.rib_a = Extrude(Sketch.polygon(points=tri).on(self.side_plane, lift=W / 2 - (self.rib_y + self.rib / 2)),
                             self.rib)
        self.rib_b = Extrude(Sketch.polygon(points=tri).on(self.side_plane, lift=W / 2 + self.rib_y - self.rib / 2),
                             self.rib)


class BracedHanging(Hanging):
    def make_bracket(self):
        return BracedBracket(monitor_h=self.monitor_h, top_gap=self.top_gap)


__main_part__ = BracedHanging
