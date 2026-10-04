"""A wall-mounted holder for one 1kg filament spool, beside a printer: the spool
turns on two ball bearings, so no printed surface wears.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold one 1kg filament spool on a wall next to the printer, so the
  spool turns freely as the printer pulls the filament (given);
- what it carries: the spool, 200mm across, 70mm wide, 53mm hole (given:
  "about", so the hub and its window leave room); 1kg of filament and a
  0.25kg reel, call it 1.5kg with margin, a steady pull-off at the rim
  (assumed);
- no wear: "I'd rather not print anything that wears out" (given), read as: no
  printed surface slides or rubs on anything that moves; the moving parts are
  two steel ball bearings, bought in and replaceable (assumed);
- plain or fancy: plain, one spool, spool changed by hand (assumed);
- process and material: FDM, PETG (given), a printer with a 220 x 220 x 250mm
  build volume and a 0.4mm nozzle (assumed);
- the wall: a timber stud wall faced with plasterboard; the screws go into a
  stud (assumed), or plugs rated at 50N a screw or better in masonry;
- where: the user picks the height; the spool's axis is level (assumed);
- must it come apart: the spool slides off the front once the cap is pulled
  off its plug; the hub, the bolt and the bearings come apart with tools, to
  service the bearings (assumed).

Options considered:
1. a printed spindle: the wall plate with a round arm the spool's hole slides
   over, one printed part (`options/printed_spindle.py`, kept out of parts/ so
   `aicad test` does not build it). `aicad compare parts/spool_holder.py
   --option "printed_spindle options/printed_spindle.py"`: both build ok;
   option 1 is 1 part against 9 (8 without the spool), and 252g of PETG against
   229g of PETG in option 2 (as modelled, solid), which also has 98g of steel
   (the sheet's 1577g for it includes the 1250g reel). So option 1 is fewer
   parts and no cheaper in plastic, and it wears: the spool's hole rubs the
   printed arm each time the printer pulls filament, which the user ruled out.
   Compare shows no lint for rubbing, and no load-across-layers warning for
   the arm either (its load, -y, is 90deg from the print direction: the lint
   reads a load's direction, not the bending it causes), though an 80mm round
   arm standing out of a plate is bent across its layers at the root;
2. a hub on two 608 skate bearings, on a steel M8 bolt fixed to the wall
   plate (chosen): the spool rides on a hub that turns on the bearings, and
   the only printed surfaces the spool touches are the hub's two flanges, which
   turn with it. 3 printed parts, 5 bought-in parts (bolt, nut, two bearings,
   a spacer tube) and 4 wall screws;
3. two or four bearing rollers the spool's hole rests on: no bolt through the
   hub, but a spool that sits askew or has another hole size wanders off its
   rollers, and it needs more plates; not modelled.
Chosen: 2, because the wear and the free turning the user asked for both
decide it. The load decides the shape of 2: the spool's weight and the
filament's pull act on the steel bolt, a cantilever 100mm long, 8mm across, so
the printed bracket carries only the bolt's root: a 6mm plate, a 32mm boss the
bolt passes through, and the bolt's head in a hex pocket in the plate's
back, held there by the wall. No printed arm bends under the spool.

Pieces (each its own Part; the Assembly `SpoolHolder` places them along the
spindle, z out of the wall, +y up in use, the wall plate's back on z = 0):
- bracket (fdm, PETG): the wall plate, 70 x 100 x 6mm, four M4 screws to the
  wall, a 32mm boss 16mm high, filleted at its root, with the 8.3mm bore and
  the bolt head's hex pocket; a 1mm stub on the boss holds the inner ring
  off the boss. Joined to the wall by its four screws, to the hub by the
  stub (the bearing's inner ring rests on it);
- axle (steel, bought in): an M8 x 100 hex bolt: its head in the plate's
  pocket, its shank through the bore and the bearings and the spacer, its
  tip through the nut. Held by the nut, which pulls the head onto the pocket's
  floor;
- back_bearing and front_bearing (steel, bought in): 608 bearings, 8 x 22 x
  7mm, pressed into the hub's two seats; their inner rings turn on the bolt;
- spacer (steel, bought in): a tube 10mm across and 60mm long on the bolt,
  between the two inner rings, so the nut's clamp goes through the inner rings
  and the spacer, not through the balls (no preload, no drag);
- nut (steel, bought in): M8, on the bolt's tip against the front inner
  ring;
- hub (fdm, PETG): the part the spool rides on: a 50mm tube with a 80mm
  flange at the wall end, a hollow between the two bearing seats, a socket for
  the cap at the front; it turns with the spool;
- cap (fdm, PETG): the 80mm flange at the front, with a plug pressed into the
  hub's socket, whose end holds the front bearing's outer ring; its hole
  clears the nut and the bolt's tip, so the cap turns with the hub;
- spool (the user's reel, context, not made): shows where the spool sits,
  70mm wide in a 77mm window, to measure the clearances against.

Loads: the wall holds the bracket up through its screws: its back is a port
with `load="+y"` (up in use, along the face), the four screws a hole pattern
on a port beside it; the assembly restates it (`SpoolHolder.wall`). The
bearings hold the hub up: `back_seat` and `front_seat` are the hub's seat walls,
`load="+y"`; the spool presses down on the tube, `rim`, `load="-y"`. The
bolt's clamp (head on the pocket floor, nut on the inner ring, the stack
through the stub) is in compression through the boss, along the print
direction, and states no load: an axial clamp that the lints cannot read as
anything but a load across the layers.

Designing for FDM: every part is modelled as it prints, its flat face on the
bed (z = 0), the project's print direction the default +z.
- bracket: the plate's back face on the bed, the boss standing up. The plate
  is loaded in its own plane (the screws' shear), along the layers. The bolt
  carries the spool, so the boss root sees only the bolt's reaction, 0.26MPa
  in bending (a check below), far under what a layer line holds;
- hub: the flange on the bed, the tube standing up. Round, with no flat face
  but the bed's, its walls 8mm; the spool's weight is carried by the bearings
  at the two ends, the hub's bending along z (across the layers) is 0.02MPa
  (a check below);
- cap: its front face on the bed, the plug standing up; the plug's hole clears
  the nut.
The hub's cavity has a flat floor above the bed and a 40deg cone for its roof
(no flat roof), the front bearing's seat opens upward (nothing to bridge), and
the back bearing's seat opens on the bed: its shoulder is a 1mm flat ledge and
a 40deg cone inside it; the bracket's hex pocket, opening on the bed, has a
flat roof that is a hex ring round the bore, 3.6mm wide at its widest. Those
two are short bridges, allowed on their features alone, below. Every bed face
has a 0.5mm chamfer round it (in the hub's and cap's half-sections, a
`Chamfer` on the bracket's back face).

Bill of materials, bought in:
- 1 x M8 x 100 hex bolt (ISO 4017), steel, with a drop of thread locker;
- 1 x M8 hex nut (ISO 4032), steel;
- 2 x 608 ball bearings (8 x 22 x 7mm), steel, the usual skate bearings;
- 1 x steel tube spacer 10mm OD, 8.2mm ID or more, 60mm long;
- 4 x 4mm wood screws, 35mm or longer (pan head, 7mm across), into a stud,
  or 4 x 4.5mm screws with plugs for masonry or plasterboard anchors rated at
  50N a screw or better (assumed);
- the user's own spool.

Departures from a skill's convention, and why:
- mounting-and-bracing: its brace, arm and shelf rules (an arm under a shelf, a
  gusset below it, an arm 2/3 to 3/4 of a shelf's depth, a screw within 15mm
  of the arm's top) are for a shelf bracket; this holder carries a spool on a
  round hub, whose arm is a steel bolt, not a printed arm. There is no
  shelf and no printed arm to brace; the boss's 2mm fillet and the bolt's
  bearing in a 23mm-long bore (the plate, boss and stub) do that work. The
  four screws are two high and two low (58mm apart, the high pair 13mm over
  the boss's top), so the spool's moment presses on the plate's low screws and
  pulls on the high ones with 8N each (a check below); they sit behind the
  hub's flange, so the plate goes on the wall before the hub is fitted;
- designing-for-fdm: the part loaded in bending (the hub) stands upright on
  its flange; the lint reads a load's direction, not the bending it causes, so
  that stands as the checks' numbers say, and the bolt carries the bending;
- fitting-parts: the bolt's bore is 8.3mm for a 7.9mm shank (`fit(d,
  "clearance")`, not `clearance(M8)`'s 9.3mm: the axle should be located);
- the pocket's roof and the bearing seat's ledge are flat roofs, allowed on
  their features with their spans in the reasons.
"""
import math

from aicad import (BEARING_608, M4, Assembly, Bearing, Bolt, Chamfer, Cylinder, Datum, Extrude, Fillet, Holes, Length,
                   Part, Revolve, Sketch, check, clearance, fit, gap, joint, min_wall, mm, no_interference)

# The one fastener the catalog lacks: an M8 hex bolt, the spindle, from its standards' tables.
M8 = Bolt(name="M8",
          d=8 * mm,  # ISO 4017 / ISO 4032: the nominal diameter
          head_d=13 * mm,  # ISO 4017: the head's width across flats, s = 13mm (a hex head: across flats)
          head_h=5.3 * mm,  # ISO 4017: the head's height, k = 5.3mm
          nut_af=13 * mm,  # ISO 4032: the nut's width across flats, s = 13mm
          nut_h=6.8 * mm,  # ISO 4032: the nut's height, m = 6.8mm
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})  # ISO 273: fine, medium, coarse

# The stack along the spindle (z out of the wall), the sizes the parts that line up on it share.
PLATE_T = 6 * mm  # the wall plate
BOSS_H = 16 * mm  # the boss round the spindle, on the plate
STUB_H = 1 * mm  # the stub on the boss: the inner ring rests on it, the hub stands 1mm off the boss
HEAD_POCKET = M8.head_h + 0.2 * mm  # the bolt head's pocket in the plate's back
HUB_LEN = 80 * mm  # the hub, back face to front face
HUB_FLANGE = 3 * mm
SOCKET = 6 * mm  # the cap's plug, in the hub's front
PLUG_D = 34 * mm  # the cap's plug: a press fit in the hub's front
BOLT_LEN = 100 * mm  # M8 x 100
SHANK_D = 7.9 * mm  # an M8 shank, within its tolerance
SPACER_ID = 8.2 * mm
CONE = 1.2  # the hub's cones rise 1.2mm per mm of run: 40deg from vertical, steeper than the 45deg limit
SPOOL_W = 70 * mm  # given
SPOOL_HOLE = 53 * mm  # given
SPOOL_D = 200 * mm  # given
SPACER_LEN = HUB_LEN - SOCKET - 2 * BEARING_608.width  # between the two inner rings
LOAD = 1.5 * 9.81  # the spool and its filament, newtons (assumed 1.5kg)
LAYER_STRENGTH = 12.0  # MPa across a PETG layer line: 30% of an assumed 40MPa along it (the skills: 30 to 50%)


class Bracket(Part):
    """The wall plate, printed on its back, the boss standing up."""

    process = "fdm"
    material = "petg"

    width: Length = 70 * mm
    height: Length = 100 * mm  # up the wall: +y is up in use
    corner: Length = 6 * mm
    boss_d: Length = 32 * mm
    root: Length = 2 * mm  # the boss's root fillet (typical: 1mm or more, 2mm on printed brackets)
    stub_d: Length = 11 * mm  # inside the inner ring's 12.1mm
    screws_x: Length = 30 * mm  # inside a stud's 38mm face
    screws_y: Length = 58 * mm  # the top pair 13mm over the boss's top (typical: within 15mm of the arm's top)
    axle: Bolt = M8
    screw: Bolt = M4

    def build(self):
        w, h, c = self.width, self.height, self.corner
        outline = (Sketch.path(start=(-w / 2, -h / 2)).line_to((w / 2, -h / 2)).fillet(c)
                   .line_to((w / 2, h / 2)).fillet(c).line_to((-w / 2, h / 2)).fillet(c).close(fillet=c))
        self.base = Extrude(outline, PLATE_T)
        self.boss = Cylinder(self.boss_d / 2, BOSS_H).on(self.base.end)
        self.stub = Cylinder(self.stub_d / 2, STUB_H).on(self.boss.end)
        self.root_fillet = Fillet(self.root, edges_between=(self.boss.side, self.base.end))
        # the bolt's head, in a hex pocket in the back: it cannot turn, and the wall holds it in. Its roof is a hex
        # ring round the bore, 2.5mm wide at the flats and 3.6mm at the corners: a short bridge
        self.head_pocket = Extrude(
            Sketch.polygon(6, across_flats=fit(self.axle.head_d, "clearance")).on(self.base.start), HEAD_POCKET,
            cut=True)
        self.allow("potential-overhang", on=self.head_pocket,
                   reason="the pocket's roof is a hex ring round the 8.3mm bore, at most 3.6mm wide (2.5mm at the "
                          "flats): a bridge well under the typical 10mm")
        self.bore = Extrude(Sketch.circle(fit(self.axle.d, "clearance") / 2).on(self.base.start),
                            PLATE_T + BOSS_H + STUB_H, cut=True)
        xs, ys = self.screws_x / 2, self.screws_y / 2
        self.wall_screws = Holes(clearance(self.screw), at=[(-xs, -ys), (xs, -ys), (-xs, ys), (xs, ys)]).through(
            self.base.end)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.base.start)
        self.port("wall", self.base.start, load="+y")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("spindle", self.stub.end)  # the inner ring's seat: the hub is jointed here
        self.port("head_seat", self.head_pocket.end)  # the pocket's floor, where the bolt's head bears

    def checks(self):
        yield min_wall()
        af = fit(self.axle.head_d, "clearance")
        yield check("the hex pocket is 0.2 to 0.6mm over the head's 13mm across flats, so it takes the head and "
                    "holds it from turning", 0.2 * mm <= af - self.axle.head_d <= 0.6 * mm)
        yield check("the pocket is the head's height and 0.1 to 0.5mm more",
                    0.1 * mm <= HEAD_POCKET - self.axle.head_h <= 0.5 * mm)
        yield check("the bore is 0.2 to 0.6mm over the bolt's shank, so the bolt stands square to the plate",
                    0.2 * mm <= fit(self.axle.d, "clearance") - SHANK_D <= 0.6 * mm)
        yield check("the boss keeps 2mm or more of wall outside the pocket's corners (a clamp load through it)",
                    (self.boss_d - af / 0.866) / 2 >= 2 * mm)
        yield check("the stub stands inside the inner ring's 12.1mm and clears the bolt",
                    fit(self.axle.d, "clearance") < self.stub_d < 12.1 * mm)
        # the bolt reacts the spool's moment on the bore: a force F on the bore's front mouth, a bore as long as the
        # plate and boss, 6mm in from the bolt's seat (all in mm and newtons)
        zc = (PLATE_T + BOSS_H + STUB_H + HUB_FLANGE + (HUB_LEN - HUB_FLANGE - SPOOL_W) / 2 + SPOOL_W / 2) / mm
        seat = HEAD_POCKET / mm  # where the bolt's head bears: the other end of the lever
        lever = (PLATE_T + BOSS_H + STUB_H) / mm - seat
        force = LOAD * (zc - seat) / lever
        moment = force * (BOSS_H + STUB_H) / mm  # at the boss's root, on the plate
        d_out, d_in = self.boss_d / mm, fit(self.axle.d, "clearance") / mm
        section = 3.14159 * (d_out ** 4 - d_in ** 4) / (32 * d_out)
        yield check("the boss root's bending stress from the bolt's reaction to a 1.5kg spool (assumed) stays under "
                    "1MPa, a tenth of what a layer line holds (12MPa, assumed)", moment / section < 1.0)
        top_pull = LOAD * zc / (2 * (self.screws_y / mm))  # the spool's moment over the two high screws
        yield check("each of the two high screws is pulled out with under 50N by the spool's moment (a plug rated at "
                    "50N or better, assumed)", top_pull < 50)
        yield check("the screw heads (7mm across) clear the plate's edge by 3mm or more",
                    (self.width - self.screws_x) / 2 - self.screw.head_d / 2 >= 3 * mm)
        yield check("the two high screws are within 15mm of the boss's top, the spindle's support (typical: the top "
                    "screw within 15mm of the arm's top)", self.screws_y / 2 - self.boss_d / 2 <= 15 * mm)
        yield check("the screw heads (7mm across) clear the boss's root fillet",
                    ((self.screws_x / mm) ** 2 + (self.screws_y / mm) ** 2) ** 0.5 / 2 - self.screw.head_d / mm / 2
                    > self.boss_d / mm / 2 + self.root / mm)


class Hub(Part):
    """The hub the spool rides on: flange on the bed, tube standing up, a bearing seat at each end."""

    process = "fdm"
    material = "petg"

    tube_d: Length = 50 * mm  # inside the spool's 53mm hole
    flange_d: Length = 80 * mm
    neck_d: Length = 16 * mm  # the shoulders' bore: over the inner ring's 12.1mm, under the outer ring's 22mm
    ledge: Length = 1 * mm  # the flat under the back seat's shoulder; the rest of it is a cone
    seat_round: Length = 0 * mm  # the seats' inside corners: 0mm leaves them sharp (under the 608's 0.3mm chamfer)
    notch: Length = 2.5 * mm  # each removal notch's width
    bearing: Bearing = BEARING_608

    def build(self):
        bw = self.bearing.width
        s = fit(self.bearing, "press") / 2  # a seat: the 608's 22mm less the press allowance
        rc = fit(PLUG_D, "press") / 2  # the cavity and the cap's socket
        rn = self.neck_d / 2
        rl = s - self.ledge  # the flat ledge's inside edge
        k = CONE
        zf = HUB_LEN - SOCKET - bw  # the front bearing's seat floor
        zt = zf - 2 * mm  # where the cavity's roof meets the neck
        zc = 10 * mm  # the cavity's floor
        zb = bw  # the back bearing's seat roof
        self.axial = Datum.axial("+z")  # u the radius, v along +z

        def corner(path):
            """The seat's inside corner, round if seat_round says so."""
            return path.fillet(self.seat_round) if self.seat_round > 0 * mm else path

        path = (Sketch.path(start=(s + 0.5 * mm, 0 * mm))
                .line_to((self.flange_d / 2 - 0.5 * mm, 0 * mm), key="back")
                .line_to((self.flange_d / 2, 0.5 * mm), key="bed_chamfer")
                .line_to((self.flange_d / 2, HUB_FLANGE), key="flange_rim")
                .line_to((self.tube_d / 2, HUB_FLANGE), key="flange_front").fillet(2 * mm)
                .line_to((self.tube_d / 2, HUB_LEN), key="tube")
                .line_to((rc, HUB_LEN), key="front")
                .line_to((rc, HUB_LEN - SOCKET), key="socket_wall")
                .line_to((s, HUB_LEN - SOCKET), key="socket_floor")
                .line_to((s, zf), key="front_seat"))
        path = (corner(path).line_to((rn, zf), key="front_shoulder")
                .line_to((rn, zt), key="neck_front")
                .line_to((rc, zt - (rc - rn) * k), key="cone_roof")
                .line_to((rc, zc), key="cavity_wall")
                .line_to((rn, zc), key="cavity_floor")
                .line_to((rn, zb + (rl - rn) * k), key="neck_back")
                .line_to((rl, zb), key="back_cone")
                .line_to((s, zb), key="back_shoulder"))
        section = corner(path.line_to((s, 0.5 * mm), key="back_seat")).close(key="mouth")
        self.body = Revolve(section.on(self.axial), axis="v")
        # the back seat's shoulder is a flat ledge 1mm wide and a cone, printed over the pocket that opens on the bed
        self.allow("potential-overhang", on=self.body.side["back_shoulder"],
                   reason="the shoulder's ledge is flat and 1mm wide (the cone inside it is 40deg): a bridge far under "
                          "the typical 10mm")
        # two removal notches through each shoulder, from the bore out to 0.5mm inside the seat, where it covers the
        # outer ring: a drift through them pushes the outer ring, never the inner one
        out = s - self.seat_round - 0.5 * mm
        reach = out - (rn - 1 * mm)
        mid = (out + rn - 1 * mm) / 2
        self.back_plane = Datum.frame(at=(0 * mm, 0 * mm, zb - 0.5 * mm), normal="-z")  # a cut runs against n: up
        self.back_notches = Extrude(Sketch.rect(reach, self.notch).on(self.back_plane).at_each(
            [(-mid, 0 * mm), (mid, 0 * mm)]), zc - zb + 1 * mm, cut=True)
        self.front_plane = Datum.frame(at=(0 * mm, 0 * mm, zf + 0.5 * mm), normal="+z")  # down
        self.front_notches = Extrude(Sketch.rect(reach, self.notch).on(self.front_plane).at_each(
            [(-mid, 0 * mm), (mid, 0 * mm)]), zf - zt + 4 * mm, cut=True)
        self.port("back", self.body.side["back"])
        self.port("front", self.body.side["front"])
        self.port("flange_front", self.body.side["flange_front"])
        self.port("back_shoulder", self.body.side["back_shoulder"], hardware=self.bearing)
        self.port("front_shoulder", self.body.side["front_shoulder"], hardware=self.bearing)
        self.port("back_seat", self.body.side["back_seat"], hardware=self.bearing, load="+y")  # the bearing holds it up
        self.port("front_seat", self.body.side["front_seat"], hardware=self.bearing, load="+y")
        self.port("rim", self.body.side["tube"], load="-y")  # the spool rests on the tube

    def checks(self):
        yield min_wall()
        bw = self.bearing.width
        press = self.bearing.od - fit(self.bearing, "press")
        yield check("press fit: each seat is 0.05 to 0.15mm under the bearing's OD (typical for PETG; aicad has no "
                    "press-fit check)", 0.05 * mm <= press <= 0.15 * mm)
        yield check("the cap's plug is pressed 0.05 to 0.15mm into the hub's socket (typical for PETG)",
                    0.05 * mm <= PLUG_D - fit(PLUG_D, "press") <= 0.15 * mm)
        yield check("each shoulder stops the outer ring and clears the inner ring (608: about 12.1mm)",
                    12.1 * mm < self.neck_d < self.bearing.od - 2 * mm)
        yield check("the back ledge reaches under the outer ring's face, inside the seat (608's outer ring face "
                    "starts about 9.6mm out)", 9.6 * mm < fit(self.bearing, "press") / 2 - self.ledge
                    and self.ledge > 0 * mm)
        yield check("each seat's inside corner round is under the 608's 0.3mm chamfer (typical: see its datasheet)",
                    self.seat_round < 0.3 * mm)
        notch_out = fit(self.bearing, "press") / 2 - self.seat_round - 0.5 * mm
        yield check("the removal notches reach past the shoulder onto the outer ring (608: from about 9.5mm out), "
                    "inside the seat", self.neck_d / 2 < 9.5 * mm < notch_out)
        yield check("the cavity's roof and the back shoulder's cone are within 45deg of vertical ([fdm] max_overhang), "
                    "so they print without support", math.degrees(math.atan(1 / CONE)) <= 45)
        yield check("the tube leaves 3mm slack in the spool's 53mm hole (given), under 6mm so the spool stays near "
                    "the axis", 2 * mm <= SPOOL_HOLE - self.tube_d <= 6 * mm)
        yield check("the flange stands 10mm or more proud of the tube, so the spool's side cannot ride over it "
                    "(assumed rule)", (self.flange_d - self.tube_d) / 2 >= 10 * mm)
        yield check("the tube's wall round the cavity is 2mm or more (a load through it)",
                    (self.tube_d - 2 * fit(PLUG_D, "press") / 2) / 2 >= 2 * mm)
        # the hub as a beam between its two seats, standing on its flange: bending along z is across the layers
        span = (HUB_LEN - SOCKET - bw - bw) / mm
        inertia = 3.14159 / 64 * ((self.tube_d / mm) ** 4 - (fit(PLUG_D, "press") / mm) ** 4)
        stress = LOAD * span / 4 * (self.tube_d / mm / 2) / inertia
        yield check("the hub's bending between its seats under a 1.5kg spool (assumed) is under 1MPa, along z "
                    "(across the layers; a layer line holds 12MPa, assumed)", stress < 1.0)


class Cap(Part):
    """The front flange: front face on the bed, a plug standing up, pressed into the hub."""

    process = "fdm"
    material = "petg"

    flange_d: Length = 80 * mm
    disc: Length = 3 * mm
    stem: Length = SOCKET
    hole_d: Length = 17 * mm  # clears the nut's 15mm across corners, and the bolt's tip

    def build(self):
        self.axial = Datum.axial("+z")
        rh = self.hole_d / 2
        section = (Sketch.path(start=(rh + 0.5 * mm, 0 * mm))
                   .line_to((self.flange_d / 2 - 0.5 * mm, 0 * mm), key="front")
                   .line_to((self.flange_d / 2, 0.5 * mm), key="bed_chamfer")
                   .line_to((self.flange_d / 2, self.disc), key="rim")
                   .line_to((PLUG_D / 2, self.disc), key="seat")
                   .line_to((PLUG_D / 2, self.disc + self.stem), key="plug")
                   .line_to((rh, self.disc + self.stem), key="plug_end")
                   .line_to((rh, 0.5 * mm), key="hole")
                   .close(key="hole_chamfer"))
        self.body = Revolve(section.on(self.axial), axis="v")
        self.port("seat", self.body.side["seat"])  # the flange's back: it lands on the hub's front face
        self.port("plug_end", self.body.side["plug_end"])  # the plug's end, on the front bearing's outer ring

    def checks(self):
        yield min_wall()
        yield check("the hole clears the nut's corners (13mm across flats: 15mm across corners) by 1mm or more, "
                    "and the inner ring's 12.1mm",
                    self.hole_d >= M8.nut_af / 0.866 + 1 * mm and self.hole_d > 12.1 * mm)
        yield check("the plug's end still lands on the outer ring (hole under 19mm)",
                    self.hole_d < BEARING_608.od - 3 * mm)


class AxleBolt(Part):
    """Bought in: the M8 x 100 hex bolt."""

    process = "none"
    material = "steel"

    def build(self):
        self.head = Extrude(Sketch.polygon(6, across_flats=M8.head_d), M8.head_h)
        self.shank = Extrude(Sketch.circle(SHANK_D / 2).on(self.head.end), BOLT_LEN)
        self.port("tip", self.shank.end)
        self.port("head_top", self.head.start)  # the head's outer face, 0.2mm under the plate's back
        self.port("under_head", self.head.end)  # its underside, on the pocket's floor


class Nut(Part):
    """Bought in: the M8 nut. Its hole is the shank's size: the thread is not modelled."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=M8.nut_af), M8.nut_h)
        self.hole = Holes(SHANK_D).through(self.body.end)
        self.port("seat", self.body.start)
        self.port("top", self.body.end)


class Spacer(Part):
    """Bought in: a tube on the bolt between the two inner rings."""

    process = "none"
    material = "steel"

    def build(self):
        self.tube = Cylinder(5 * mm, SPACER_LEN)
        self.bore = Holes(SPACER_ID).through(self.tube.top)
        self.port("foot", self.tube.bottom)
        self.port("top", self.tube.top)


class Bearing608(Part):
    """Bought in: a 608 ball bearing, a ring as wide as it is, for its place and mass."""

    process = "none"
    material = "steel"
    bearing: Bearing = BEARING_608

    def build(self):
        self.ring = Cylinder(self.bearing.od / 2, self.bearing.width)
        self.bore = Holes(self.bearing.bore).through(self.ring.top)
        self.port("face", self.ring.bottom)
        self.port("top", self.ring.top)


class Spool(Part):
    """The user's spool: 200mm across, 70mm wide, 53mm hole. Context, not made or bought by this design."""

    process = "none"
    material = "filament_reel"

    def build(self):
        self.axial = Datum.axial("+z")
        r, f = SPOOL_D / 2, 3 * mm
        section = (Sketch.path(start=(SPOOL_HOLE / 2, 0 * mm)).line_to((r, 0 * mm), key="back")
                   .line_to((r, f), key="rim").line_to((50 * mm, f)).line_to((50 * mm, SPOOL_W - f))
                   .line_to((r, SPOOL_W - f)).line_to((r, SPOOL_W), key="rim2")
                   .line_to((SPOOL_HOLE / 2, SPOOL_W), key="front").close(key="bore"))
        self.body = Revolve(section.on(self.axial), axis="v")
        self.port("back", self.body.side["back"])
        self.port("front", self.body.side["front"])
        self.port("bore", self.body.side["bore"])


class SpoolHolder(Assembly):
    def build(self):
        self.bracket = Bracket()
        # the bolt: its head in the pocket (0.2mm under the plate's back), its shank out along +z
        self.axle = AxleBolt().at(0 * mm, 0 * mm, HEAD_POCKET - M8.head_h)
        # the hub stands 1mm off the boss; the stub is what the back bearing's inner ring rests on
        self.hub = Hub()
        joint(self.bracket.spindle, self.hub.back)
        self.back_bearing = Bearing608()
        joint(self.hub.back_shoulder, self.back_bearing.top)
        self.front_bearing = Bearing608()
        joint(self.hub.front_shoulder, self.front_bearing.face)
        self.spacer = Spacer()
        joint(self.back_bearing.top, self.spacer.foot)
        self.nut = Nut()
        joint(self.front_bearing.top, self.nut.seat)
        self.cap = Cap()
        joint(self.hub.front, self.cap.seat)
        # the spool, centred in the window between the hub's flange and the cap (it rests on the tube's top in use)
        z0 = PLATE_T + BOSS_H + STUB_H + HUB_FLANGE + (HUB_LEN - HUB_FLANGE - SPOOL_W) / 2
        self.spool = Spool().at(0 * mm, 0 * mm, z0)
        # the assembly restates the wall's load in its own axes (+y up in use), and the spool's
        self.port("wall", self.bracket.wall, load="+y")
        self.port("spool_rim", self.hub.rim, load="-y")

    def checks(self):
        # the spool turns freely: it clears every part that does not turn with it, and the hub clears what is fixed
        yield no_interference(self.hub, self.bracket)
        yield no_interference(self.hub, self.axle)
        yield no_interference(self.hub, self.spacer)
        yield no_interference(self.cap, self.nut)
        yield no_interference(self.cap, self.axle)
        yield no_interference(self.spool, self.bracket)
        yield no_interference(self.spool, self.hub)
        yield no_interference(self.spool, self.cap)
        yield gap(self.hub.flange_front, self.cap.seat, at_least=SPOOL_W + 4 * mm, at_most=SPOOL_W + 10 * mm)
        yield gap(self.spool.back, self.hub.flange_front, at_least=2 * mm)
        yield gap(self.spool.front, self.cap.seat, at_least=2 * mm)
        yield gap(self.spool.bore, self.hub.rim, at_least=1.5 * mm)
        yield gap(self.hub.back, self.bracket.spindle, at_least=0.5 * mm)
        # the stack along the bolt closes: the spacer meets both inner rings, the nut meets the front one
        yield gap(self.spacer.top, self.front_bearing.face, at_most=0.01 * mm)
        yield gap(self.nut.top, self.axle.tip, at_least=1.25 * mm)  # one M8 thread pitch of bolt past the nut
        yield gap(self.axle.under_head, self.bracket.head_seat, at_most=0.01 * mm)  # the head bears on the pocket's floor
        yield gap(self.back_bearing.face, self.bracket.spindle, at_most=0.01 * mm)  # the inner ring rests on the stub
        yield gap(self.cap.plug_end, self.front_bearing.top, at_most=0.01 * mm)  # the plug's end lands on the front bearing
        yield gap(self.axle.head_top, self.bracket.wall, at_least=0.1 * mm, at_most=1 * mm)  # the head is under the wall (its nearest point is past the pocket's chamfer)


__main_part__ = SpoolHolder
