"""The bracket itself: one machined piece of 6061 aluminium that hangs a VESA
100 monitor from the underside of a shelf. Its story, the intake and the
options are in parts/vesa_bracket.py, the assembly that places it.

Shape (as mounted, z up, the shelf's underside at z = 0): a flange 12mm thick
that lies against the shelf's underside and is bolted to it through the shelf
by four M5 bolts, which screw into tapped holes in the flange; and a web,
8mm thick, that hangs from the flange's front edge and carries the VESA
100 x 100 pattern (four M4 clearance holes). The monitor hangs in front of
the web, the flange runs back from it, and an 8mm radius rounds the inside
corner behind the web.

Machining (machining-parts):
- stock: 6061 flat bar, 70mm thick x 135mm wide, sawn 275mm long: the part is
  64 x 130 x 245mm, so the bar leaves 3mm a side to clean up, and 30mm of
  length that the vice holds and the saw takes off at the end.
- setup 1, from the rear: the bar lies flat on parallels, its front face down,
  held by strap clamps on the 30mm waste end (nothing is cut there); datum the
  front face (the VESA face, the stock's own, faced flat first). The cutter comes
  down on the rear and reaches everything in this setup: the step behind the
  web (an end mill, then a 16mm corner-radius cutter for the 8mm floor corner),
  the width trimmed to 130mm by side-milling both edges, the 4 x M4
  clearance holes through the web, the edge breaks on the rear and the foot.
- setup 2, from the flange top: the bar stands on its waste end in the vice,
  gripped across its two wide faces over the waste (still nothing cut there);
  datum the flange top (the stock's end, faced flat to 245mm); the 4 x M5
  tap-drill holes, tapped through, their entries chamfered, the edge break
  round the top. The bench then saws the waste off and breaks the foot's edge.
- the step behind the web is open at both ends of the bar, so it has no
  vertical inside corner; its floor corner is the corner-radius cutter's.
- the M5 holes are tapped 12mm through the flange: 2.4 times the diameter,
  and a 30mm bolt engages 10.8mm of it (assembly check); the tap drill is
  M5 less its 0.8mm pitch (ISO 261): 4.2mm.
- fits and tolerances: none. Every size is at the shop's default, about
  +-0.1mm (typical); the VESA holes are clearance holes (ISO 273 medium,
  4.5mm for M4) so the pattern's 100mm needs no tighter tolerance.
"""
from aicad import (M4, M5, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm)


class VesaBracket(Part):
    process = "cnc"
    material = "aluminium_6061"
    width: Length = 130 * mm  # across: the VESA 100mm pattern and 15mm of edge each side
    depth: Length = 64 * mm  # front to back, the web included
    flange_t: Length = 12 * mm  # a stock thickness (12mm), tapped through for M5
    web_t: Length = 8 * mm
    height: Length = 245 * mm  # from the shelf's underside to the web's foot
    corner: Length = 8 * mm  # the inside corner behind the web: the corner-radius cutter's
    edge: Length = 0.5 * mm  # the edge break (0.2 to 0.5mm, typical)
    vesa: Length = 100 * mm  # VESA FDMI MIS-D: 100 x 100mm square, M4 (vesa-adapter.com/guide/all-vesa-standards); the user gave 100 x 100
    drop: Length = 180 * mm  # the shelf's underside down to the pattern's centre
    fix_dx: Length = 90 * mm  # the four shelf bolts, across
    fix_row1: Length = 20 * mm  # and the two rows, from the web's front face
    fix_row2: Length = 54 * mm
    pitch: Length = 0.8 * mm  # M5 coarse pitch (ISO 261, as machining-parts' numbers.md)
    screw: Bolt = M4  # the monitor's VESA screws
    bolt: Bolt = M5  # the bolts up through the shelf

    def build(self):
        c, h, w, f = self.edge, self.height, self.web_t, self.flange_t
        y0 = -self.depth / 2  # the web's front face
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z
        # the L, in the y-z plane: top on the shelf, rear, underside, the web's back, foot and front; every
        # outside corner has the edge break, the inside corner the cutter's radius
        self.profile = Extrude(
            Sketch.path(start=(y0 + c, 0 * mm))
            .line_to((-y0 - c, 0 * mm), key="top")
            .line_to((-y0, -c), key="break_rear_top")
            .line_to((-y0, -f + c), key="rear")
            .line_to((-y0 - c, -f), key="break_rear_under")
            .line_to((y0 + w, -f), key="under").fillet(self.corner)
            .line_to((y0 + w, -h + c), key="web_back")
            .line_to((y0 + w - c, -h), key="break_foot_back")
            .line_to((y0 + c, -h), key="foot")
            .line_to((y0, -h + c), key="break_foot_front")
            .line_to((y0, -c), key="front")
            .close(key="break_front_top").on(self.side_plane), self.width)
        # the VESA pattern on the web's front face: n -y, u +x, v +z, its centre at the face's middle, -h/2
        v0 = -self.drop + h / 2
        pattern = [(u, v0 + v) for u in (-self.vesa / 2, self.vesa / 2) for v in (-self.vesa / 2, self.vesa / 2)]
        self.vesa_holes = Holes(clearance(self.screw), at=pattern).through(self.profile.side["front"])
        # the shelf bolts, tapped through the flange; on the top face: n +z, u +x, v +y, centred
        rows = [y0 + self.fix_row1, y0 + self.fix_row2]
        self.tapped = Holes(self.bolt.d - self.pitch, at=[
            (u, y) for u in (-self.fix_dx / 2, self.fix_dx / 2) for y in rows]).through(self.profile.side["top"])
        self.tap_entry = Chamfer(self.edge, edges_between=(self.profile.side["top"], self.tapped.wall))
        self.vesa_front = Chamfer(self.edge, edges_between=(self.profile.side["front"], self.vesa_holes.wall))
        self.vesa_back = Chamfer(self.edge, edges_between=(self.profile.side["web_back"], self.vesa_holes.wall))
        self.break_left = Chamfer(self.edge, edges_of=self.profile.start)
        self.break_right = Chamfer(self.edge, edges_of=self.profile.end)
        # ports: the shelf takes the flange's top (the compression side of the monitor's moment; the weight itself
        # hangs on the bolts, the hole pattern), the monitor takes the web's front face
        self.port("shelf", self.profile.side["top"], load="down")
        self.port("fixings", self.tapped, hardware=self.bolt)  # no face=: the entry chamfers change the top face, and the frame comes from the holes
        self.port("monitor_face", self.profile.side["front"], load="down")
        self.port("vesa_pattern", self.vesa_holes, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: 70 x 135mm 6061 flat bar, 275mm long, holds the part with 1.5mm a side to clean up",
                    self.depth + 3 * mm <= 70 * mm and self.width + 3 * mm <= 135 * mm
                    and self.height + 30 * mm <= 275 * mm)
        yield check("the step behind the web is 56mm deep, far under 4 times its 130mm width (typical)",
                    self.depth - self.web_t <= 4 * self.width)
        yield check("the inside corner is the corner-radius cutter's, 1mm or more (typical)",
                    self.corner >= 1 * mm)
        yield check("the M4 holes are drilled through the 8mm web: 8mm is under 4 times their 4.5mm (typical)",
                    self.web_t <= 4 * clearance(self.screw))
        yield check("the M5 holes are tapped through the flange: its 12mm is 1.5 to 2.5 times the diameter",
                    1.5 * self.bolt.d <= self.flange_t <= 2.5 * self.bolt.d)
        yield check("the tap drill is the screw less its pitch (ISO 261): M5 4.2mm",
                    self.bolt.d - self.pitch == 4.2 * mm)
        yield check("the first row of tapped holes clears the end of the 8mm corner by 1mm or more",
                    self.fix_row1 - (self.bolt.d - self.pitch) / 2 - (self.web_t + self.corner) >= 1 * mm)
        yield check("the VESA holes keep 3 hole diameters or more of metal to every edge (typical)",
                    (self.width - self.vesa) / 2 >= 3 * self.screw.d
                    and self.height - self.drop - self.vesa / 2 >= 3 * self.screw.d)
        yield check("the pattern: a 4.5mm hole on an M4 screw takes +-0.25mm of the monitor's pattern, "
                    "more than the shop's default +-0.1mm, so the pattern needs no tighter tolerance",
                    (clearance(self.screw) - self.screw.d) / 2 > 0.1 * mm)
        yield check("the edge breaks are 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)


__main_part__ = VesaBracket
