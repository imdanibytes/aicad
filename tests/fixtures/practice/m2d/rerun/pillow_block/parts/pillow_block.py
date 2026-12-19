"""A machined aluminium pillow block for a 608 bearing (8mm bore, 22mm outside, 7mm
wide): a base with two slotted mounting holes, a boss with the bearing's seat at a
press fit, and a shoulder behind it that locates the bearing. The shaft runs along y,
horizontal, parallel to the base.

Intake (each marked given, from the task, or assumed, by the designer):
- purpose: hold one 608 bearing so an 8mm shaft turns on a frame (given);
- what it carries: the shaft's radial load, about 50N, taken by the bearing's outer
  ring into the boss, down through the base into the frame (assumed: a light shaft);
- plain or fancy: plain, a functional machined part (given: "conventional design");
- constraints: CNC machined in 6061 aluminium (given); two M5 cap screws into the
  frame, slotted so the block can be lined up across the shaft (assumed M5);
  a small mill and a boring head; the bearing pressed in by hand or in a vice (assumed);
  the shaft height, the base's underside to the bore's centre, is 24mm (assumed).

Bill of materials (not modelled): 1 x 608 bearing (the catalog's BEARING_608, 8 x 22 x 7mm);
2 x M5 x 16 ISO 4762 cap screws with washers and T-nuts or tapped frame holes.

Options considered:
1. a block milled from 15mm plate: the silhouette (base and a round boss, one
   profile) cut from one side, the bore bored in the same setup, then the slots from
   the top (chosen): two setups, no thickness machined;
2. a block turned from round bar with the base milled flat on it: the boss is a free
   turned cylinder, but the base then needs a flat milled across the bar and a second
   fixture, more setups and more waste for a part this small;
3. a split (two-piece, capped) housing: the standard for a larger shaft that must be
   assembled from the side, over-built for a 608 pressed in from the front.
Chosen: 1.

Machining (machining-parts), rule by rule:
- stock: 6061 plate 15mm thick (a stock thickness, so the width along the shaft is not
  machined), 80mm x 45mm; the part is 72 x 41 x 15mm and `checks()` keeps it inside;
- setup 1 (the cutter along the shaft, y): the plate stands on its long edge on parallels,
  its base's underside (the stock's own long edge) on them, the vice gripping its two
  faces (the 45mm faces: gripped before they are profiled, 2mm margin each); the datum is
  the base's underside (z = 0 in the model). The silhouette (base, boss, fillets), the
  16mm shoulder bore, the 22mm seat 7mm deep and the two removal notches are all
  cut or bored from the front face in this one setup, so the bore is
  parallel to the base by construction, at a shaft height of 24mm from the datum;
- setup 2 (the cutter down, z): the part laid on its base underside's opposite
  (parallels under the boss's flat ends, clamps at the boss), the two slots milled
  through the base from the top. No feature needs an undercut;
- inside corners: the boss meets the base in a fillet of 6.5mm, 1.3 times the 5mm
  radius of a 10mm end mill and more than a third of the 15mm deep cut; the slots' ends
  are the 5.5mm cutter's own radius; the seat's and shoulder's floor corners stay as a
  boring head leaves them (sharp, under the 608's 0.3mm chamfer);
- pocket depth: the seat is 7mm deep in a 22mm bore, the shoulder bore 8mm in a 16mm one:
  both well under 4 diameters;
- walls: the thinnest is the boss round the seat (6mm), the base's 10mm, the web behind
  the seat 8mm; min_wall(0.8mm) checks them;
- holes: two M5 slots 5.5mm wide (ISO 273 normal clearance for M5), a standard
  cutter; no tapped hole, so no thread; the screw heads sit on washers on the flat top:
  they need not sit below the surface, so no counterbore;
- tolerances: the seat is the one fit, M7/N7 for a pressed outer ring (0 to -28um at 22mm;
  the 608's ring is 0 to -8um), so the project's `[fits] press` is -0.015mm and the seat
  21.985mm; the shaft height is a dimension to the shop's default (about +-0.1mm);
  nothing else is toleranced;
- edges: the front and back faces' outside edges and the seat mouth are chamfered 0.5mm.

The slots run across the shaft (along x, the shaft is along y): that is the direction
the block is lined up in, so the shaft meets the frame's other bearing in line. Each slot
is 10mm end to end, 1.8 times its 5.5mm width."""
from aicad import (BEARING_608, M5, Bearing, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check,
                   clearance, fit, min_wall, mm)
from math import sqrt


class PillowBlock(Part):
    length: Length = 72 * mm  # the base, across the shaft (x)
    width: Length = 15 * mm  # along the shaft (y): the plate's stock thickness, not machined
    base_t: Length = 10 * mm  # the base's thickness
    shaft_h: Length = 24 * mm  # the base's underside to the bore's centre
    boss_r: Length = 17 * mm  # the boss's radius: 6mm of wall round the 22mm seat
    shoulder_d: Length = 16 * mm  # the shoulder's bore: under the 22mm outer ring, over the inner ring's 12.1mm
    notch: Length = 2.5 * mm  # each removal notch's width
    cutter: Length = 10 * mm  # the end mill that cuts the boss's fillet
    corner: Length = 6.5 * mm  # the boss-to-base fillet: 1.3 times the cutter's radius
    slot_at: Length = 27.5 * mm  # each slot's centre from the bore's centre line, along x
    slot_len: Length = 10 * mm  # end to end
    edge: Length = 0.5 * mm  # the broken edges
    seat_round: Length = 0 * mm  # the seat's floor corner: a boring head leaves it sharp
    bearing: Bearing = BEARING_608
    screw: Bolt = M5

    def build(self):
        h, r, t = self.shaft_h, self.boss_r, self.base_t
        half = self.length / 2
        edge_x = r * sqrt(1 - ((h - t) / r) ** 2)  # the boss circle meets the base's top here
        top = h + r
        # the silhouette in the x-z plane, drawn on a plane at the front (y = -width/2, n +y, u -x, v +z)
        # and extruded back along y: the base and the boss are one profile, the boss's round fillet to the base
        self.front_plane = Datum.frame(at=(0 * mm, -self.width / 2, 0 * mm), normal="+y")
        self.body = Extrude(
            Sketch.path(start=(-half, 0 * mm))
            .line_to((half, 0 * mm), key="bottom")
            .line_to((half, t), key="end_r")
            .line_to((edge_x, t), key="top_r").fillet(self.corner)
            .arc_to((-edge_x, t), through=(0 * mm, top), key="boss").fillet(self.corner)
            .line_to((-half, t), key="top_l")
            .close(key="end_l").on(self.front_plane),
            self.width)
        # the seat and the shoulder, bored from the front: the seat as deep as the bearing is wide
        # (a datum at the bore's centre on the front face, n -y so the cut runs +y into the part: a face's own
        # centre is its centroid, which is not the bore's centre on this silhouette)
        self.bore_plane = Datum.frame(at=(0 * mm, -self.width / 2, h), normal="-y")
        self.seat = Extrude(Sketch.circle(fit(self.bearing, "press") / 2).on(self.bore_plane),
                            self.bearing.width, cut=True)
        self.shoulder = Holes(self.shoulder_d).through(self.seat.end)  # on the floor's centre: the bore's axis
        # two removal notches through the shoulder where it covers the outer ring, so a drift reaches it
        seat_r = fit(self.bearing, "press") / 2
        inner, outer = self.shoulder_d / 2 - 1 * mm, seat_r - 0.5 * mm
        mid = (inner + outer) / 2
        self.notches = Extrude(Sketch.rect(outer - inner, self.notch).on(self.seat.end).at_each(
            [(-mid, 0 * mm), (mid, 0 * mm)]), None, cut=True)
        # R2 (fix F): R2's cnc-inside-corner reads the notches' square outer corners, which no cutter leaves; drawn
        # as slots their round inner ends break the back face's chamfer, so they stay square in the model
        self.allow("cnc-inside-corner", on=self.notches, reason="the notches' outer corners come out at the 2.5mm "
                   "cutter's r1.25, not square as modelled: a drift needs only the gap")
        self.base_top = Datum.frame(at=(0 * mm, 0 * mm, t), normal="+z")  # n +z, u +x, v +y
        self.slots = Extrude(Sketch.slot(length=self.slot_len, width=clearance(self.screw), along="u")
                             .on(self.base_top).at_each([(-self.slot_at, 0 * mm), (self.slot_at, 0 * mm)]),
                             t, cut=True)
        # break the outside edges: the base's four edges along y first, then the front and back loops (the seat's mouth too)
        self.edge_br = Chamfer(self.edge, edges_between=(self.body.side["bottom"], self.body.side["end_r"]))
        self.edge_bl = Chamfer(self.edge, edges_between=(self.body.side["bottom"], self.body.side["end_l"]))
        self.edge_tr = Chamfer(self.edge, edges_between=(self.body.side["end_r"], self.body.side["top_r"]))
        self.edge_tl = Chamfer(self.edge, edges_between=(self.body.side["end_l"], self.body.side["top_l"]))
        self.front_edges = Chamfer(self.edge, edges_of=self.body.start)
        self.back_edges = Chamfer(self.edge, edges_of=self.body.end)
        self.port("seat_floor", self.seat.end, hardware=self.bearing, load="+y")  # the bearing's outer ring presses back on it
        self.port("base", self.body.side["bottom"], load="up")  # the frame holds it up
        self.port("mount", self.slots.side, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal (typical)
        seat = fit(self.bearing, "press")
        yield check("608 seat: M7/N7 for a pressed outer ring, 21.979 to 21.993mm (M7 21.979 to 22.000, "
                    "N7 21.972 to 21.993) (aicad has no tolerances)", 21.979 * mm <= seat <= 21.993 * mm)
        yield check("the shoulder stops the outer ring and clears the inner ring (608: about 12.1mm)",
                    12.1 * mm < self.shoulder_d < self.bearing.od - 2 * mm)
        yield check("a floor of 3mm or more behind the seat holds the shoulder",
                    self.width - self.bearing.width >= 3 * mm)
        yield check("the seat's inside corner round is under the 608's 0.3mm chamfer (a boring head leaves it sharp)",
                    self.seat_round < 0.3 * mm)
        yield check("the removal notches reach past the shoulder onto the outer ring and stay inside the seat",
                    self.shoulder_d / 2 - 1 * mm < self.shoulder_d / 2 < seat / 2 - 0.5 * mm)
        yield check("each pocket and drilled hole is at most 4 times its width deep (typical): the seat 7mm in 22mm, "
                    "the shoulder bore through the 8mm web, the slots 10mm in 5.5mm",
                    self.bearing.width <= 4 * seat and self.width - self.bearing.width <= 4 * self.shoulder_d
                    and self.base_t <= 4 * clearance(self.screw))
        yield check("the boss wall round the seat is 2mm or more (typical)", self.boss_r - seat / 2 >= 2 * mm)
        yield check("the boss meets the base in a fillet of at least 1.3 times the cutter's radius and a third of "
                    "the cut's depth (the 15mm width)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= self.width / 3)
        yield check("the slots are 1.5 times as long as they are wide, along x, across the shaft (typical)",
                    self.slot_len >= 1.5 * clearance(self.screw))
        yield check("a slot's end clears the base's end by 2mm or more",
                    self.length / 2 - (self.slot_at + self.slot_len / 2) >= 2 * mm)
        yield check("an M5 head on its washer clears the boss at the slot's inner end",
                    self.slot_at - (self.slot_len - clearance(self.screw)) / 2 - self.screw.head_d / 2 > self.boss_r)
        yield check("the part is inside its stock: 15mm plate, 80 x 45mm",
                    self.length <= 80 * mm and self.shaft_h + self.boss_r <= 45 * mm and self.width == 15 * mm)


__main_part__ = PillowBlock
