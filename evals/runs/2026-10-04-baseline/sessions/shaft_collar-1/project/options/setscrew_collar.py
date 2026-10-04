"""Option 2 for the shaft collar: the set-screw collar, kept out of parts/ (it
is compared, not built by `aicad test`). The same turned ring (28mm across,
12mm wide, an H7 bore), with no slit and one M4 grub screw tapped radially
through the wall: the cheapest and commonest collar. Its screw's point bears
on the shaft at one spot and digs a dimple into it, which the user ruled
out; it is here to be compared, not chosen."""
import math

from aicad import Chamfer, Datum, Extrude, Length, Part, Revolve, Sketch, check, fit, min_wall, mm


class SetScrewCollar(Part):
    process = "cnc"
    material = "aluminium_6061"
    shaft: Length = 12 * mm
    od: Length = 28 * mm
    width: Length = 12 * mm
    tap_drill: Length = 3.3 * mm  # M4 x 0.7 (ISO 261)

    def build(self):
        rb, ro, w = fit(self.shaft, "close") / 2, self.od / 2, self.width
        self.axial = Datum.axial("+z")
        section = (Sketch.path(start=(rb, 0 * mm)).line_to((ro, 0 * mm), key="bottom").line_to((ro, w), key="od")
                   .line_to((rb, w), key="top").close(key="bore"))
        self.body = Revolve(section.on(self.axial))
        self.edges_od = Chamfer(0.5 * mm, edges_between=(self.body.side["od"], self.body.side["bottom"]))
        self.edges_od_top = Chamfer(0.5 * mm, edges_between=(self.body.side["od"], self.body.side["top"]))
        self.mouth_bottom = Chamfer(0.3 * mm, edges_between=(self.body.side["bore"], self.body.side["bottom"]))
        self.mouth_top = Chamfer(0.3 * mm, edges_between=(self.body.side["bore"], self.body.side["top"]))
        # the grub screw's tapped hole, radial, from the OD on +x into the bore, at mid-width
        self.screw_plane = Datum.frame(at=(ro + 1 * mm, 0 * mm, w / 2), normal="+x")
        self.grub = Extrude(Sketch.circle(self.tap_drill / 2).on(self.screw_plane), ro + 1 * mm - rb, cut=True)

    def checks(self):
        yield min_wall(0.8 * mm)


__main_part__ = SetScrewCollar
