"""A VESA bracket: it hangs a 24-inch monitor under a shelf, in place of its
stand. One machined 6061 aluminium piece: a flange screwed up into the
shelf's underside and a leg hanging from the flange's back edge, its front
face carrying the monitor's 100 x 100mm VESA pattern. The monitor hangs
below the flange, close to the wall.

Intake:
- purpose: hang a 24-inch monitor under the shelf above a desk, instead of
  using its stand (given);
- what it carries: the monitor, about 4kg (given), hanging by its VESA holes,
  100 x 100mm (given), M4 threaded in the monitor (assumed: VESA MIS-D);
  every day, so it is checked at 5 times the weight (assumed: a knock, a hand
  pulling it, a fall of the load onto its fixings);
- what it hangs from: the shelf, 18mm plywood (given), at least 300mm deep
  and wide enough to carry the monitor between its supports (assumed);
- plain or fancy: plain, a functional machined part, its outside edges
  broken (assumed);
- process and material: machined aluminium (given), 6061-T6 (given), a small
  3-axis CNC mill, 12mm end mills and a 16mm ball-nose (assumed);
- the monitor, as a block (assumed): 541 x 323mm across the back, 60mm deep,
  its VESA pattern centred on the back, its centre of mass 35mm in front of
  the VESA face (the block's own is 30mm; 35 is the more cautious), its top edge 25mm under the shelf so it clears the flange
  and the fillet;
- fixings (assumed): four 4 x 20mm countersunk wood screws (DIN 7997, head
  8mm) up through the flange into the shelf, 12mm deep into the 18mm
  plywood, 6mm short of its top face; four M4 x 16 cap screws with washers
  through the leg into the monitor's M4 inserts, 8mm of thread in the
  monitor.

The standard (working-to-a-standard): VESA FDMI, MIS-D, the 100 x 100mm
pattern, four M4 holes on a square, centred on the monitor's back. The user
gave 100 x 100mm; aicad's resources have no VESA table, so the M4 thread is
typical (assumed). The pattern is a named constant (VESA), placed square and
centred on the leg's width, and one hole's centre is measured on the model
(`aicad measure parts/vesa_bracket.py "bbox(hung.bracket.vesa_holes[0])"`).
The allowance is on the mating side: the holes are `clearance(M4)`, 4.5mm,
for an M4 screw going into the monitor's own threads.

Bill of materials (bought in, not modelled as parts; their holes are):
- 4 x 4 x 20mm countersunk wood screws, DIN 7997, steel (into the shelf);
- 4 x M4 x 16 ISO 4762 cap screws, steel, with 4 x M4 washers (into the
  monitor);
- the shelf and the monitor are context parts, modelled only to show where
  the bracket goes and to carry the loads; they are not made.

Options considered:
1. an L, the flange over the monitor and the leg at its back edge (chosen):
   the monitor's weight falls between the two screw rows, so the screws
   share it and none is levered out; the monitor sits against the wall;
2. an L, the flange behind the leg, toward the wall, the monitor in front of
   it (the shelf-bracket way round, options/rear_flange.py, modelled and
   compared with `aicad compare parts/vesa_bracket.py --option "rear
   options/rear_flange.py"`): the same size, mass (bracket 822.4g against
   823.1g) and part count, but the weight falls in front of every screw: its
   two checks fail, the weight between the screw rows and a screw's pull at 5
   times the weight (235N a screw against 52N in the chosen design, over the
   100N allowed), so the front screws are levered out and the flange's back
   edge presses on the shelf; and the monitor stands 101mm from the wall
   against 33mm (`aicad measure`);
3. the leg and the flange as two plates bolted together: a bolted corner
   takes the monitor's moment through a joint 8mm deep, with more hardware
   than the one-piece L (not modelled);
4. through-bolts, not wood screws, up through the shelf: stronger, but they
   need a hole through the shelf and a nut on its top face. At 5 times the
   weight each of the four screws carries a third of what it holds in 18mm
   plywood (check below), so wood screws are enough (chosen).

The load, from the monitor to the shelf: the monitor hangs on the four M4
screws through the leg (the `monitor` port, `load="down"`, along the leg's
front face); the leg carries it up into the flange through the 8mm fillet;
the flange hangs from its four wood screws, which pull up out of the shelf
(the `shelf` port, `load="up"`: the shelf holds the flange up, through the
screws). The monitor's centre of mass is 35mm in front of the leg, so the
weight falls between the screw rows (a check() below).

Departures from the skills' conventions:
- mounting-and-bracing: this is a hung part, not a shelf bracket: the shelf
  does not rest on an arm, it holds the flange up by screws, so the `shelf`
  port's `load="up"` points out of its face and `load-on-brace` warns of it;
  that is the design, allowed on that port alone (below). No brace: the leg
  is an 8mm plate joined to the flange by an 8mm fillet, and the stress at
  the fillet at 5 times the weight is 9MPa, under 4% of the 240MPa yield (a
  check() below), so a gusset adds weight, not strength; and a gusset under
  the flange would stand where the monitor hangs. The arm-length rule is for
  a shelf bracket's arm under its shelf: the flange is 76mm of a 300mm
  shelf, because the monitor, not the shelf, sets it.
- machining-parts: the fillet is a floor fillet (a ball-nose R8), not a
  vertical inside corner, because the notch is cut from the front (setup 1).

The design for machining (machining-parts), rule by rule:
- stock: 6061-T6 plate 80mm thick (a stock plate thickness), cut to 125 x
  255mm: the part is 76mm deep, 120mm wide and 249mm tall, so every face but
  the back is machined, about 2 to 3mm a side; the back face (x=0) is the
  stock's own face;
- setups, two. 1, the plate lies flat, its back face down on parallels,
  gripped by its two 125mm sides in the vice; datum the back face; the
  cutter comes down from the front (+x): the tip face is faced to 76mm, the
  notch (68mm deep, 120mm wide, open at both ends) is cut down to the leg's
  front face with a 12mm end mill, and the 8mm fillet at its top end with a
  16mm ball-nose; the four M4 VESA holes are drilled through the leg, and
  the 0.3mm breaks on their mouths; the leg's bottom edge and the long
  edges are broken. No feature is cut through a clamped face: the vice holds
  the 125mm sides, and nothing is cut in them in this setup. 2, the part
  stands on the flange's top face (the shelf face) on parallels, upside
  down, gripped in soft jaws by the leg's two faces; datum the top face; the
  cutter comes down from the flange's underside: the four 4.5mm holes are
  drilled through the flange and countersunk 1.75mm, and the underside's
  edges broken. The VESA holes in the clamped leg were cut in setup 1;
- inside corners: the notch has no vertical inside corner (open on three
  sides); its one inside corner, between the leg and the flange, is the
  8mm floor fillet, as a ball-nose of that radius leaves it (a check()
  holds the radius to the ball's);
- pockets: the notch is 68mm deep and 120mm wide, 0.6 of 4 times its width;
  the holes are 8mm deep in 4.5mm holes, under 2 diameters;
- walls: the leg and the flange are 8mm, far over the 0.8mm of metal;
- holes: the M4 holes are ISO 273's 4.5mm (`clearance(M4)` with the
  project's `[fits] clearance = "0mm"`), the wood-screw holes 4.5mm for a
  4mm screw; none is tapped (the M4 threads are in the monitor); aicad has no
  threads, so the thread is named here and on the `vesa` port: M4 x 0.7;
- heads: the wood screws' DIN 7997 heads are countersunk flush in the
  flange's underside (a 90deg 1.75mm Chamfer on each hole's edge, to 8mm
  across), over 6.25mm of flange; the M4 cap screw heads stand proud on the
  leg's back face: nothing there needs them flush;
- tolerances: no fit: every size is at the shop's default, about +-0.1mm
  (typical); the 100 x 100mm pattern is held +-0.1mm, as a VESA pattern asks
  for no more;
- edges: every outside edge has a 0.5mm chamfer, and the hole mouths 0.3mm.

Printing is not involved: it is machined, so none of the printing rules apply."""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   gap, min_wall, mm, no_interference)

# a 4 x 20 countersunk wood screw, DIN 7997 (the catalog has no wood screw): head 8mm across, 2.2mm high
WOOD = Bolt(name="4x20", d=4 * mm, head_d=8 * mm, head_h=2.2 * mm, nut_af=7 * mm, nut_h=3 * mm,
            clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})
WOOD_LENGTH = 20 * mm
SHELF_T = 18 * mm  # the plywood shelf (given)
MONITOR_KG = 4.0  # given
SAFETY = 5  # times the weight (assumed)
G = 9.81  # m/s2
CG_OFFSET = 35 * mm  # the monitor's centre of mass in front of its VESA face (assumed)
WITHDRAWAL_N = 300  # what one 4 x 20 screw holds, 12mm into 18mm plywood (assumed, typical; not a rating)
YIELD_MPA = 240  # 6061-T6, the minimum yield (typical)
BALL = 16 * mm  # the ball-nose that cuts the fillet
VESA = 100 * mm  # VESA FDMI, MIS-D 100 x 100 pattern (given by the user); M4 holes: typical for MIS-D (assumed: not in aicad's resources)
SCREW_PITCH = 0.7 * mm  # M4 coarse (ISO 261)


class VesaBracket(Part):
    width: Length = 120 * mm  # across, along y: 100mm of pattern and 10mm of edge each side
    leg: Length = 8 * mm  # the leg's thickness, along x
    flange: Length = 8 * mm  # the flange's thickness, along z
    reach: Length = 68 * mm  # the flange beyond the leg's front face, over the monitor
    height: Length = 249 * mm  # the flange's top (the shelf face) above the leg's foot
    corner: Length = 8 * mm  # the inside corner's fillet: a ball-nose R8
    monitor_h: Length = 323 * mm  # the monitor's body (assumed), its pattern centred on it
    drop_gap: Length = 25 * mm  # the shelf's underside to the monitor's top (assumed)
    row1: Length = 24 * mm  # the screw rows, from the leg's back face
    row2: Length = 64 * mm
    side: Length = 30 * mm  # the screws' distance from the middle, either way
    screw: Bolt = WOOD

    def build(self):
        t, f, H = self.leg, self.flange, self.height
        # drawn on a plane square to y (n -y, u +x, v +z) at the width's far side, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="bottom")
            .line_to((t, H - f), key="front").fillet(self.corner)  # the leg's front face, then the 8mm fillet
            .line_to((t + self.reach, H - f), key="underside")
            .line_to((t + self.reach, H), key="tip")
            .line_to((0 * mm, H), key="top")  # the shelf face
            .close(key="back")
            .on(self.side_plane), self.width)
        # the VESA pattern, from the front face's centre (its flat part runs from the foot to the fillet)
        centre = H - self.drop_gap - self.monitor_h / 2
        face_mid = (H - f - self.corner) / 2
        pattern = [(u, centre - face_mid + v) for u in (-VESA / 2, VESA / 2) for v in (-VESA / 2, VESA / 2)]
        self.vesa_holes = Holes(clearance(M4), at=pattern).through(self.profile.side["front"])
        # the wood screws, from the top face's centre (x from the leg's back face, y from the middle)
        cx = (t + self.reach) / 2
        screws = [(x - cx, y) for x in (self.row1, self.row2) for y in (-self.side, self.side)]
        self.shelf_holes = Holes(clearance(self.screw), at=screws).through(self.profile.side["top"])
        # countersunk flush from the flange's underside: a 90deg chamfer to the head's diameter
        self.sink = Chamfer((self.screw.head_d - clearance(self.screw)) / 2,
                            edges_between=(self.profile.side["underside"], self.shelf_holes.wall))
        # the edge breaks: the M4 holes' mouths, then every outside edge
        self.vesa_front = Chamfer(0.3 * mm, edges_between=(self.profile.side["front"], self.vesa_holes.wall))
        self.vesa_back = Chamfer(0.3 * mm, edges_between=(self.profile.side["back"], self.vesa_holes.wall))
        self.edges_far = Chamfer(0.5 * mm, edges_of=self.profile.start)
        self.edges_near = Chamfer(0.5 * mm, edges_of=self.profile.end)
        for name, pair in (("top_back", ("top", "back")), ("top_tip", ("top", "tip")),
                           ("tip_underside", ("tip", "underside")), ("foot_front", ("bottom", "front")),
                           ("foot_back", ("bottom", "back"))):
            self.add(f"break_{name}", Chamfer(0.5 * mm, edges_between=(self.profile.side[pair[0]],
                                                                       self.profile.side[pair[1]])))
        self.port("monitor", self.profile.side["front"], load="down")  # the monitor hangs on the leg, along its face
        self.port("vesa", self.vesa_holes, hardware=M4)  # M4 x 0.7, tapped in the monitor
        self.port("shelf", self.profile.side["top"], load="up")  # the shelf holds the flange up, through the screws
        self.port("fixings", self.shelf_holes, hardware=self.screw)  # 4 x 20 wood screws into the shelf
        self.port("underside", self.profile.side["underside"])  # what hangs below the flange clears it
        self.allow("load-on-brace", on=self.shelf,
                   reason="a hung part: the shelf holds the flange up by screws, so the load points out of the "
                          "top face by design; nothing is a brace above it")

    def checks(self):
        pattern_top = self.height - self.drop_gap - self.monitor_h / 2 + VESA / 2  # the top row's height
        pattern_foot = self.height - self.drop_gap - self.monitor_h / 2 - VESA / 2  # the bottom row's height
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("the VESA holes keep 2 diameters of metal to the leg's sides and foot (typical)",
                    (self.width - VESA) / 2 >= 2 * clearance(M4) and pattern_foot >= 2 * clearance(M4))
        yield check("the VESA pattern's top row clears the fillet by 2 diameters (typical)",
                    self.height - self.flange - self.corner - pattern_top >= 2 * clearance(M4))
        yield check("the stock holds the part, 1mm or more a machined side: 80mm plate, 125 x 255mm",
                    (80 * mm - (self.leg + self.reach) >= 1 * mm) and (125 * mm - self.width) / 2 >= 1 * mm
                    and (255 * mm - self.height) / 2 >= 1 * mm)
        yield check("the inside corner is a floor fillet of the 16mm ball-nose's radius, 1mm or more",
                    self.corner == BALL / 2 and self.corner >= 1 * mm)
        yield check("the notch is no deeper than 4 times its narrowest width, 120mm (typical)",
                    self.reach <= 4 * self.width)
        yield check("each hole is no deeper than 4 times its diameter (typical)",
                    self.leg <= 4 * clearance(M4) and self.flange <= 4 * clearance(self.screw))
        yield check("the wood-screw heads sink into the flange's underside, 3mm or more of flange left under "
                    "each (typical)", self.flange - (self.screw.head_d - clearance(self.screw)) / 2 >= 3 * mm)
        yield check("the countersinks clear the fillet: the nearest screw's head is past it",
                    self.row1 - self.screw.head_d / 2 >= self.leg + self.corner)
        yield check("the monitor's weight falls between the two screw rows, so no screw is levered out",
                    self.row1 < self.leg + CG_OFFSET < self.row2)
        yield check("the monitor's top clears the flange and the fillet by 5mm or more",
                    self.drop_gap >= self.flange + self.corner + 5 * mm)
        yield check("the screws go 12mm into the 18mm shelf: 10mm or more in, 3mm or more short of its top",
                    10 * mm <= WOOD_LENGTH - self.flange <= SHELF_T - 3 * mm)
        yield check("a screw takes at most a third of the 300N it holds (assumed, typical for 12mm into "
                    "plywood), at 5 times the monitor's weight", self.worst_screw_newtons() <= WITHDRAWAL_N / 3)
        yield check("the fillet's bending stress at 5 times the weight is under a third of 6061-T6's 240MPa yield",
                    self.fillet_mpa() <= YIELD_MPA / 3)

    def worst_screw_newtons(self):
        """The load on one screw of the row that takes more, at 5 times the weight: the monitor's centre of
        mass at xw, the rows at x1 and x2, two screws a row, each row's share by its lever."""
        w = MONITOR_KG * G * SAFETY
        x1, x2 = (self.row1 / mm), (self.row2 / mm)
        xw = ((self.leg + CG_OFFSET) / mm)
        return max(w * (x2 - xw) / (x2 - x1), w * (xw - x1) / (x2 - x1)) / 2

    def fillet_mpa(self):
        """The bending stress in the leg at the fillet, 5 times the weight at the centre of mass's lever from the
        leg's middle, a stress concentration of 1.5 for the fillet."""
        w = MONITOR_KG * G * SAFETY
        lever = (self.leg / 2 + CG_OFFSET) / mm
        z = (self.width / mm) * (self.leg / mm) ** 2 / 6
        return 1.5 * w * lever / z


class Shelf(Part):
    """The plywood shelf the bracket hangs from: a context part, not made."""

    process = "none"
    material = "plywood"
    depth: Length = 300 * mm
    span: Length = 700 * mm

    def build(self):
        self.board = Box(self.depth, self.span, SHELF_T)
        self.port("underside", self.board.bottom)


class Monitor(Part):
    """The monitor as a block, 4kg: a context part, bought in."""

    process = "none"
    material = "monitor_panel"
    across: Length = 541 * mm
    tall: Length = 323 * mm
    deep: Length = 60 * mm

    def build(self):
        self.body = Box(self.deep, self.across, self.tall)
        self.port("back", self.body.left, load="up")  # the VESA face: the bracket holds it up, along the face
        self.port("top", self.body.top)


class Hung(Assembly):
    """The bracket on the shelf, the monitor on the bracket."""

    def build(self):
        b = self.bracket = VesaBracket()
        self.shelf = Shelf().at(-25 * mm + 150 * mm, 0 * mm, b.height)  # 25mm from the wall behind the leg
        centre = b.height - b.drop_gap - b.monitor_h / 2
        self.monitor = Monitor().at(b.leg + 30 * mm, 0 * mm, centre - 161.5 * mm)

    def checks(self):
        yield no_interference(self.monitor, self.bracket)
        yield gap(self.bracket.monitor, self.monitor.back, at_most=0.01 * mm)
        yield gap(self.shelf.underside, self.bracket.shelf, at_most=0.01 * mm)
        yield gap(self.monitor.top, self.bracket.underside, at_least=5 * mm)


__main_part__ = Hung
