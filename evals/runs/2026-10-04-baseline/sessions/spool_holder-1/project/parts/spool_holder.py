"""A wall-mounted holder for one 1kg filament spool, which turns on bearings.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold one 1kg filament spool on a wall next to a printer, so the spool turns freely as the printer pulls
  the filament off it (given);
- the spool: about 200mm across, 70mm wide, with a 53mm hole (given);
- wear: nothing printed may rub on anything that turns: "I'd rather not print anything that wears out" (given);
  so every turning surface is a bought-in bearing, and the spool rides on a printed sleeve it never turns on;
- what it carries: the spool, about 1kg, and the hub it turns on, 1.2kg in all, hanging from a horizontal axle about
  50mm out from the wall (assumed: the weight of the spool and its hub); the printer's pull on the filament, a few
  newtons along the spool's rim, is small beside it (assumed);
- plain or fancy: plain, functional (assumed);
- process and material: 3D printed (fdm) in PETG on a 0.4mm printer (given);
- the wall: plasterboard on timber studs, or masonry (assumed); the axle is placed 110mm or more from any shelf,
  desk or corner, since the spool is 100mm in radius (assumed: the user's to place);
- tools and fixings: a maker with a hex key and a 13mm spanner, who accepts bought-in bearings, a bolt and heat-set
  inserts (assumed).

Options considered:
1. a printed peg (spool_holder_peg.py, kept in parts/ so it keeps building): one part, a plate and a fixed peg the
   spool's hole slides over, with a lip. `aicad compare parts/spool_holder.py --option "peg
   parts/spool_holder_peg.py"`: the peg is 1 part and 338g of PETG, against this design's 3 printed parts (plate
   119g, hub 122g, cap 25g: 266g in all) and 7 bought-in pieces; both build with no lint and every check passing.
   Rejected: the spool turns by dragging round printed plastic, which is the wear the user asked not to print, and
   with a rubbing drag, not freely;
2. a pair of rollers under the spool's rim, on bearings: no wear, but the rollers must reach the cheek or the
   barrel, whose size varies from brand to brand (the user gave only the hole and the width), and a spool can
   walk off a pair of rollers. Not modelled;
3. a printed plate and hub on a steel screw with two 608 bearings (chosen): the spool's hole is the only size
   needed, the printed sleeve never turns against anything, the hub turns on two sealed 608 bearings, and 266g of
   printed plastic is less than the peg's 338g.

Pieces (the plate, hub and cap are printed, PETG; the rest are bought in, `process = "none"`):
- plate: a flat wall plate, 80 x 100 x 12mm, four countersunk wall screws, the axle screw's nut trapped in a hex
  pocket in its back (so the screw is turned from the front with a hex key), joined to the wall by its back face;
- hub: the sleeve the spool slides on (50mm across in the 53mm hole, 80mm long: the spool's 70mm and 7mm to spare,
  so a spool up to 77mm wide fits), a 68mm flange behind it, a 608 bearing seat in its floor, and three heat-set
  M3 inserts in its rim; it turns on the two bearings and never touches the plate (a 2.5mm gap);
- cap: the hub's front flange, a spigot that holds the front bearing and enters the hub's pocket (0.2mm a side),
  held by three M3 screws into the hub's inserts;
- 2 x 608 bearings (8 x 22 x 7mm), pressed into the hub's floor and the cap's spigot;
- axle: 1 x M8 x 90 socket cap screw, its head on the front bearing's inner ring, flush with the cap's face (a 6mm
  hex key reaches it through the cap's 16mm bore), its end in 1 x M8 nut trapped in the plate's pocket;
- 2 spacer tubes on the screw: 6.5mm behind the back bearing (through the hub's bore to the plate), 58mm between
  the bearings, so the screw's clamp load runs plate, tube, bearing, tube, bearing, head and the inner rings never
  move;
- the spool (context, not made), shown at its place on the sleeve, its back cheek on the flange.

Bill of materials (bought in, named, not checked):
- 2 x 608 sealed bearings, 8 x 22 x 7mm;
- 1 x M8 x 90 socket cap screw (ISO 4762, 8.8 steel) and 1 x M8 nut (ISO 4032);
- 1 x steel spacer tube, 14mm across, 8.7mm bore, 58mm long; 1 x the same, 6.5mm long (or washers to the same
  thickness, turned to 14mm across);
- 3 x M3 heat-set inserts (4mm hole, 5.7mm long) and 3 x M3 x 10mm socket cap screws;
- 4 x 4 x 40mm countersunk wood screws into studs, or with 6mm plugs in masonry; in plasterboard alone, 4 x M4
  cavity anchors rated 10kg or more each, instead of the screws (the wall is assumed: see the intake).

How it goes together: drop the nut in the plate's pocket from behind, and screw the plate to the wall. On the
bench, press a bearing into the hub's pocket floor and one into the cap's spigot; stand the hub on its flange,
slide the spool on (back cheek on the flange), set the 58mm tube on the back bearing, put the cap on with its three
screws, and push the screw through the cap's bore, the bearings and tubes, with the 6.5mm tube on its end. Offer the
whole to the plate and screw the M8 into the nut with a hex key through the cap's bore.

The load, and how each piece prints (designing-for-fdm):
- the spool's weight hangs on the hub's sleeve (hub.sleeve, `load="-y"`, down in use), goes through the hub's walls
  and floor into the two bearings (hub.seat and cap.seat, `load="+y"`, up on the hub), through the screw and
  spacers to the plate, and from the plate to the wall through its screws (plate.wall, `load="+y"`, up along the
  face); the nut's pull presses into the pocket floor (plate.nut_seat, `load="-z"`, toward the bed);
- the plate prints on its front face (the face the hub faces), the wall side up: every load runs along the
  plate's layers, since the weight is shear in the plate and the screws' pulls press its layers together;
  nothing hooks or bends across the layers;
- the hub prints standing on its back flange, its pocket open upward: the sleeve is a hoop, so the spool's
  weight loads it along the layers; the pocket stops at 11mm, so the floor is solid, and the bearing seat in it
  is a round hole standing on the bed, its shoulder facing up;
- the cap prints on its front face, its spigot up and the bearing's seat open upward, its shoulder facing up;
- every printed part's bed face is flat and carries a 0.5mm chamfer round its edges; no face faces down, so
  nothing overhangs, and nothing is a bridge (the nut's pocket is open to the back, which prints up).

Departures from a skill's convention, and why:
- mounting-and-bracing is about a bracket's arm under a shelf; this holder has none: the hub hangs on a steel
  screw that the plate clamps, so the arm, brace and shelf items do not apply, and the plate is printed flat, not on
  its side (the screw, not a printed arm, takes the bending: about 21MPa in the M8's root, a check below);
- designing-for-fdm: the fillet where the hub's sleeve meets its flange is 1mm, not mounting-and-bracing's 2mm,
  because the spool's hole clears the sleeve by 1.5mm and a bigger fillet would hold the spool off its flange (the
  pocket's floor, on the load path, has the 2mm);
- fitting-parts: no removal notches on the bearing seats: each seat opens on the side its bearing comes out of (the
  hub's pocket, the cap's spigot), and its inside corner is left sharp, as the skill says;
- the plate's hex pocket for the nut and a socket cap screw turned from the front are a fixing the skills do not
  name: the nut cannot turn, so the screw is tightened from the front through the cap's bore."""
import math

from aicad import (BEARING_608, M3, M3_HEATSET, Assembly, Bearing, Bolt, Chamfer, Cylinder, Fillet, Datum, Extrude, Holes,
                   Length, Part, Revolve, Sketch, check, clearance, deg, fit, gap, insert_hole, joint, min_wall, mm,
                   no_interference, polar)

HUB_GAP = 2.5 * mm  # the turning hub's flange to the plate's face

# bought-in fasteners the catalog lacks: the maker's numbers, so clearance() and the holes are honest
M8 = Bolt(name="M8", d=8 * mm, head_d=13 * mm, head_h=8 * mm, nut_af=13 * mm, nut_h=6.8 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})
WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})


class Plate(Part):
    """The wall plate, printed lying on its front face (z up is out of the wall's back): a flat plate with the
    axle bolt's nut trapped in a hex pocket in its back, and four countersunk wall screws."""

    width: Length = 80 * mm  # along x (the wall's horizontal, mirrored in the model)
    height: Length = 100 * mm  # along y: up the wall
    thick: Length = 12 * mm
    pocket: Length = 7.2 * mm  # the hex pocket for the bolt's nut: its height 6.8mm and 0.4mm
    screw_x: Length = 28 * mm
    screw_y: Length = 40 * mm
    bolt: Bolt = M8
    screw: Bolt = WOOD4

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.height), self.thick)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # the face on the bed: against elephant's foot
        at = [(sx * self.screw_x, sy * self.screw_y) for sx in (-1, 1) for sy in (-1, 1)]
        self.screws = Holes(clearance(self.screw), at=at).through(self.body.start)
        self.sink = Chamfer(1.5 * mm, edges_between=(self.body.start, self.screws.wall))
        # the axle bolt: a clearance hole through, its nut trapped in a hex pocket from the back (so the nut cannot
        # turn: the bolt is turned from the front with a hex key)
        self.axle_hole = Holes(clearance(self.bolt)).through(self.body.start)
        self.nut_pocket = Extrude(
            Sketch.polygon(6, across_flats=fit(self.bolt.nut_af, "clearance")).on(self.body.end),
            self.pocket, cut=True)
        # the pocket's inside corners, on the load path
        self.pocket_round = Fillet(1 * mm, edges_between=(self.nut_pocket.end, self.nut_pocket.side))
        # ports: the wall holds the plate up through its screws (along the face); the nut's pull presses into the
        # pocket's floor, toward the bed
        self.port("wall", self.body.end, load="+y")
        self.port("front", self.body.start)
        self.port("nut_seat", self.nut_pocket.end, load="-z")
        self.port("fixings", self.screws, hardware=self.screw)
        self.port("axle", self.axle_hole, hardware=self.bolt)

    def checks(self):
        yield min_wall()
        yield check("the floor under the nut's pocket is 2mm or more (4mm typical here), where the clamp load goes "
                    "through it", self.thick - self.pocket >= 2 * mm)
        yield check("the pocket takes the M8 nut (6.8mm tall, 13mm across flats) with its clearance, and holds it "
                    "from turning (a hex)", self.pocket >= self.bolt.nut_h and
                    fit(self.bolt.nut_af, "clearance") > self.bolt.nut_af)
        margin = self.height / 2 - self.screw_y
        yield check("the top screws are as high as the plate allows: a countersunk 8mm head and 1mm of plate above "
                    "it, and within 15mm of the edge (typical)", self.screw.head_d / 2 + 1 * mm <= margin <= 15 * mm)
        yield check("wall fixings: 4 screws in two rows 60mm or more apart up the plate (typical), so the spool's "
                    "moment is a couple of small pulls", 2 * self.screw_y >= 60 * mm)


class Hub(Part):
    """The hub the spool turns on, printed standing on its back flange, its pocket open upward: a sleeve the spool's
    bore slides over, a flange behind it, a seat for the back bearing in its floor, and heat-set inserts in its rim
    for the cap's screws."""

    length: Length = 80 * mm  # the flange's bed face to the sleeve's top: the spool's 70mm and 7mm to spare
    sleeve_r: Length = 25 * mm  # 50mm across, in a 53mm bore
    flange_r: Length = 34 * mm
    flange_t: Length = 3 * mm
    pocket_r: Length = 17 * mm  # the cap's spigot enters here; the rim is 8mm wide
    web: Length = 4 * mm  # the shoulder under the bearing: the seat's floor above the bed
    bore_r: Length = 8 * mm  # the shoulder's bore: 16mm, clear of the inner ring (about 12mm) and the spacer
    root: Length = 1 * mm  # the flange's root fillet: under the 1.5mm the spool's bore clears the sleeve by
    corner: Length = 2 * mm  # the pocket floor's inside fillet
    relief: Length = 1.5 * mm  # the pocket's top edge cut back, so the cap spigot's root fillet clears it
    seat_round: Length = 0 * mm  # the seat's inside corner round: 0mm leaves it sharp
    cap_screws: int = 3
    cap_circle: Length = 21 * mm  # the cap's screws' circle: the middle of the rim
    bearing: Bearing = BEARING_608

    def build(self):
        seat = fit(self.bearing, "press") / 2
        floor = self.web + self.bearing.width  # the pocket's floor: level with the bearing's top
        self.axis = Datum.axial("+z")
        section = (Sketch.path(start=(self.bore_r, 0 * mm))
                   .line_to((self.flange_r, 0 * mm), key="foot")
                   .line_to((self.flange_r, self.flange_t), key="flange_edge")
                   .line_to((self.sleeve_r, self.flange_t), key="flange_top").fillet(self.root)
                   .line_to((self.sleeve_r, self.length), key="sleeve")
                   .line_to((self.pocket_r + self.relief, self.length), key="top")
                   .line_to((self.pocket_r, self.length - self.relief), key="relief")
                   .line_to((self.pocket_r, floor), key="pocket_wall").fillet(self.corner)
                   .line_to((seat, floor), key="pocket_floor")
                   .line_to((seat, self.web), key="seat_wall"))
        if self.seat_round > 0 * mm:
            section = section.fillet(self.seat_round)  # the seat's inside corner
        section = section.line_to((self.bore_r, self.web), key="shoulder").close(key="bore")
        self.body = Revolve(section.on(self.axis), axis="v")
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side["foot"])
        d, depth = insert_hole(M3_HEATSET)
        self.inserts = Holes(d, depth + 1 * mm, at=polar(self.cap_screws, self.cap_circle, start=90 * deg)).through(
            self.body.side["top"])
        self.port("back", self.body.side["foot"])
        self.port("shoulder", self.body.side["shoulder"], hardware=self.bearing)  # the stop for the outer ring
        self.port("seat", self.body.side["seat_wall"], load="+y")  # the back bearing holds the hub up, round its seat
        self.port("flange_face", self.body.side["flange_top"])
        self.port("top", self.body.side["top"])
        self.port("pocket_wall", self.body.side["pocket_wall"])
        self.port("sleeve", self.body.side["sleeve"], load="-y")
        self.port("cap_inserts", self.inserts, hardware=M3_HEATSET)
        # where the spool rests: its back cheek on the flange, its middle halfway to the sleeve's top
        self.rest_plane = Datum.frame(at=(0 * mm, 0 * mm, self.flange_t + 35 * mm), normal="+z")
        self.port("spool_mid", self.rest_plane)

    def checks(self):
        yield min_wall()
        press = self.bearing.od - fit(self.bearing, "press")
        yield check("press fit: the seat is 0.05 to 0.15mm under the bearing's OD (typical for PETG; "
                    "aicad has no press-fit check)", 0.05 * mm <= press <= 0.15 * mm)
        yield check("the shoulder stops the outer ring and clears the inner ring (608: about 12.1mm)",
                    12.1 * mm < 2 * self.bore_r < self.bearing.od - 2 * mm)
        yield check("the seat's inside corner round is under the 608's 0.3mm chamfer (typical: see its datasheet), "
                    "so the bearing seats on its shoulder", self.seat_round < 0.3 * mm)
        yield check("the shoulder under the seat, from the bed to the bearing, is 3mm or more", self.web >= 3 * mm)
        yield check("the rim round each insert keeps 2mm or more of wall (M3 insert: 4mm hole, 8mm rim)",
                    (self.sleeve_r - self.pocket_r - insert_hole(M3_HEATSET)[0]) / 2 >= 2 * mm)


class Cap(Part):
    """The hub's front flange, printed on its front face (the face the spool never sees on the bed), its spigot up:
    the spigot holds the front bearing and enters the hub's pocket, and three M3 screws hold it to the hub."""

    flange_r: Length = 34 * mm
    flange_t: Length = 4 * mm
    front: Length = 8 * mm  # the front wall from the bed to the bearing's shoulder: the screw head fits in it
    spigot_r: Length = 16.8 * mm  # the hub's pocket (17mm) less 0.2mm a side
    bore_r: Length = 8 * mm
    root: Length = 1.5 * mm  # the spigot's root fillet (the hub's pocket edge is cut back to clear it)
    seat_round: Length = 0 * mm  # the seat's inside corner round: 0mm leaves it sharp
    cap_screws: int = 3
    cap_circle: Length = 21 * mm
    bearing: Bearing = BEARING_608
    screw: Bolt = M3

    def build(self):
        seat = fit(self.bearing, "press") / 2
        top = self.front + self.bearing.width  # the spigot's end: the seat opens upward here
        self.axis = Datum.axial("+z")
        section = (Sketch.path(start=(self.bore_r, 0 * mm))
                   .line_to((self.flange_r, 0 * mm), key="front")
                   .line_to((self.flange_r, self.flange_t), key="flange_edge")
                   .line_to((self.spigot_r, self.flange_t), key="mate").fillet(self.root)
                   .line_to((self.spigot_r, top), key="spigot")
                   .line_to((seat, top), key="spigot_end")
                   .line_to((seat, self.front), key="seat_wall"))
        if self.seat_round > 0 * mm:
            section = section.fillet(self.seat_round)  # the seat's inside corner
        section = section.line_to((self.bore_r, self.front), key="shoulder").close(key="bore")
        self.body = Revolve(section.on(self.axis), axis="v")
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side["front"])
        self.screws = Holes(clearance(self.screw), at=polar(self.cap_screws, self.cap_circle, start=90 * deg)).through(
            self.body.side["mate"])
        self.port("mate", self.body.side["mate"])
        self.port("spigot", self.body.side["spigot"])
        self.port("shoulder", self.body.side["shoulder"], hardware=self.bearing)
        self.port("seat", self.body.side["seat_wall"], load="+y")  # the front bearing holds the hub up, round its seat
        self.port("fixings", self.screws, hardware=self.screw)

    def checks(self):
        yield min_wall()
        press = self.bearing.od - fit(self.bearing, "press")
        yield check("press fit: the seat is 0.05 to 0.15mm under the bearing's OD (typical for PETG; "
                    "aicad has no press-fit check)", 0.05 * mm <= press <= 0.15 * mm)
        yield check("the shoulder stops the outer ring and clears the inner ring (608: about 12.1mm)",
                    12.1 * mm < 2 * self.bore_r < self.bearing.od - 2 * mm)
        yield check("the front wall under the seat, from the bed to the shoulder, is 3mm or more",
                    self.front >= 3 * mm)
        yield check("the seat's inside corner round is under the 608's 0.3mm chamfer (typical: see its datasheet), "
                    "so the bearing seats on its shoulder", self.seat_round < 0.3 * mm)


class Bearing608(Part):
    """The bearing, bought in: a ring as wide as it is, for its place and mass."""

    process = "none"
    material = "steel"
    bearing: Bearing = BEARING_608

    def build(self):
        self.ring = Cylinder(self.bearing.od / 2, self.bearing.width)
        self.bore = Holes(self.bearing.bore).through(self.ring.top)
        self.port("face", self.ring.bottom)
        self.port("back", self.ring.top)


class Spacer(Part):
    """A steel tube on the bolt: bought in, cut to length."""

    process = "none"
    material = "steel"
    length: Length = 10 * mm
    od: Length = 14 * mm
    bolt: Bolt = M8

    def build(self):
        self.tube = Cylinder(self.od / 2, self.length)
        self.bore = Holes(clearance(self.bolt, "close")).through(self.tube.top)
        self.port("a", self.tube.bottom)
        self.port("b", self.tube.top)


class CapScrew(Part):
    """The axle: an M8 socket cap screw (ISO 4762), bought in, 90mm long."""

    process = "none"
    material = "steel"
    length: Length = 90 * mm
    key: Length = 6 * mm  # the hex key, across flats
    bolt: Bolt = M8

    def build(self):
        self.head = Extrude(Sketch.circle(self.bolt.head_d / 2), self.bolt.head_h)
        self.socket = Extrude(Sketch.polygon(6, across_flats=self.key).on(self.head.end), self.bolt.head_h / 2,
                              cut=True)
        self.shank = Extrude(Sketch.circle(self.bolt.d / 2).on(self.head.start), self.length)
        self.port("underside", self.head.start)
        self.port("tip", self.shank.end)


class HexNut(Part):
    """The axle's nut: an M8 nut, bought in, trapped in the plate's pocket."""

    process = "none"
    material = "steel"
    bolt: Bolt = M8

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=self.bolt.nut_af), self.bolt.nut_h)
        self.thread = Holes(self.bolt.d).through(self.body.end)
        self.edge = Chamfer(1 * mm, edges_of=self.body.start)  # a nut's corners are chamfered: it clears the pocket's fillet
        self.port("seat", self.body.start)
        self.port("back", self.body.end)


class Spool(Part):
    """The 1kg spool, to show where it sits: not made. About 200mm across, 70mm wide, 53mm bore."""

    process = "none"
    material = "pla"
    width: Length = 70 * mm
    cheek_r: Length = 100 * mm
    cheek_t: Length = 3 * mm
    core_r: Length = 50 * mm
    bore: Length = 53 * mm

    def build(self):
        r0 = self.bore / 2
        section = (Sketch.path(start=(r0, 0 * mm))
                   .line_to((self.cheek_r, 0 * mm), key="back")
                   .line_to((self.cheek_r, self.cheek_t), key="back_in")
                   .line_to((self.core_r, self.cheek_t), key="core_back")
                   .line_to((self.core_r, self.width - self.cheek_t), key="core")
                   .line_to((self.cheek_r, self.width - self.cheek_t), key="front_in")
                   .line_to((self.cheek_r, self.width), key="front")
                   .line_to((r0, self.width), key="front_face")
                   .close(key="hole"))
        self.axis = Datum.axial("+z")
        self.body = Revolve(section.on(self.axis), axis="v")
        self.mid_plane = Datum.frame(at=(0 * mm, 0 * mm, self.width / 2), normal="+z")
        self.port("hole", self.body.side["hole"])
        # the joint to the hub turns the spool over: its z = width cheek is the one that faces the wall
        self.port("wall_cheek", self.body.side["front_face"])
        self.port("centre", self.mid_plane)


class SpoolHolder(Assembly):
    def build(self):
        self.wall = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")  # the wall's face: n out of it, into the room
        self.plate = Plate()
        self.hub = Hub()
        self.cap = Cap()
        self.bearing_back = Bearing608()
        self.bearing_front = Bearing608()
        self.bolt = CapScrew()
        self.nut = HexNut()
        self.spool = Spool()
        joint(self.wall, self.plate.wall)
        joint(self.plate.front, self.hub.back, offset=(0 * mm, 0 * mm, HUB_GAP))
        joint(self.hub.shoulder, self.bearing_back.face)
        joint(self.hub.top, self.cap.mate)
        joint(self.cap.shoulder, self.bearing_front.face)
        self.spacer_back = Spacer(length=HUB_GAP + self.hub.web)
        joint(self.bearing_back.face, self.spacer_back.b)
        mid = (self.hub.length + self.cap.flange_t - self.cap.front - self.hub.bearing.width
               - self.hub.web - self.hub.bearing.width)
        self.spacer_mid = Spacer(length=mid)
        joint(self.bearing_back.back, self.spacer_mid.a)
        joint(self.plate.nut_seat, self.nut.seat)
        joint(self.bearing_front.face, self.bolt.underside)
        joint(self.hub.spool_mid, self.spool.centre)

    def checks(self):
        spool = self.spool
        # the spool: 70mm wide, a 53mm bore (given)
        yield gap(self.hub.sleeve, spool.hole, at_least=1 * mm, at_most=3 * mm)  # 1.5mm a side: it slides on and off
        yield gap(self.hub.flange_face, self.cap.mate, at_least=spool.width + 3 * mm, at_most=spool.width + 10 * mm)
        yield gap(self.plate.front, spool.wall_cheek, at_least=3 * mm)  # the spool's cheek clears the plate and its screws
        yield check("the spool's centre lies between the two bearings, so each carries a share of its weight "
                    "(the flange's 3mm and half the 70mm, between the bearings' middles)",
                    self.hub.web + self.hub.bearing.width / 2
                    < self.hub.flange_t + spool.width / 2
                    < self.hub.length + self.cap.flange_t - self.cap.front - self.hub.bearing.width / 2)
        # the load: 1kg of spool and the hub, 1.2kg in all (assumed), 9.81N/kg, at its middle's lever arm
        weight = 1.2 * 9.81  # N
        near = self.hub.web + self.hub.bearing.width / 2  # the back bearing's middle, along the hub's axis
        far = self.hub.length + self.cap.flange_t - self.cap.front - self.hub.bearing.width / 2
        centre = self.hub.flange_t + spool.width / 2
        worst = weight * max(far - centre, centre - near) / (far - near)
        yield check("each 608 carries under 1/100 of its 3.3kN dynamic rating (typical), the spool and hub 1.2kg, "
                    "shared by the lever arms", worst < 33)
        # the wall screws: the spool's weight is a moment about the plate's face, pulling the top screws out
        arm = self.plate.thick + HUB_GAP + self.hub.flange_t + spool.width / 2  # the spool's centre from the wall
        pull = weight * arm / (2 * self.plate.screw_y) / 2  # N per top screw, from the couple
        yield check("each top wall screw is pulled out by under 20N (a plasterboard anchor holds 100N or more, "
                    "typical; the docstring names the anchor)", pull < 20)
        # nothing printed rubs on anything that stays still: the hub touches only the bearings (and the spool)
        yield no_interference(self.plate, self.hub)
        yield no_interference(self.plate, spool)
        yield no_interference(self.hub, spool)
        yield no_interference(self.cap, spool)
        yield no_interference(self.hub, self.cap)
        for fixed in (self.bolt, self.spacer_back, self.spacer_mid, self.nut):
            yield no_interference(self.hub, fixed)
            yield no_interference(self.cap, fixed)
        yield gap(self.plate.front, self.hub.back, at_least=1 * mm, at_most=3 * mm)  # the turning flange clears the plate
        # the cap's spigot drops into the hub's pocket, 0.2mm a side
        yield gap(self.cap.spigot, self.hub.pocket_wall, at_least=0.15 * mm, at_most=0.3 * mm)
        # the stack on the bolt: the tubes meet the plate and the bearings, the bolt's end is flush with its nut
        yield gap(self.spacer_back.a, self.plate.front, at_most=0.05 * mm)
        yield gap(self.spacer_mid.b, self.bearing_front.back, at_most=0.05 * mm)
        # the screw: its head's underside on the front bearing's inner ring, from the wall; its end in the nut
        under = self.plate.thick + HUB_GAP + self.hub.length + self.cap.flange_t - self.cap.front
        tip = under - self.bolt.length  # the screw's end, from the wall
        nut_back = self.plate.pocket - self.nut.bolt.nut_h  # the nut's back face in its pocket, from the wall
        engaged = self.plate.pocket - tip
        yield check("the screw's end is through the nut (6mm or more of thread, 3/4 of its 8mm: typical) and "
                    "short of the plate's back, so it never touches the wall",
                    engaged >= 0.75 * self.bolt.bolt.d and tip >= 0 * mm and tip <= nut_back + 1 * mm)
        yield gap(self.bolt.tip, self.nut.back, at_most=1 * mm)
        cap_front = self.plate.thick + HUB_GAP + self.hub.length + self.cap.flange_t  # the cap's front face
        yield check("the screw's head sits flush with, or inside, the cap's front face (within 1mm), so the spool "
                    "side is flat and a hex key reaches it", 0 * mm <= cap_front - (under + self.bolt.bolt.head_h)
                    <= 1 * mm)
        # the bolt's bending: the spool's moment about the plate's face, in the M8's 6.65mm root (typical)
        lever = (HUB_GAP + self.hub.flange_t + spool.width / 2) / mm  # mm, from the plate's face to the spool's middle
        stress = 32 * weight * lever / (math.pi * 6.65 ** 3)  # N/mm2 = MPa
        yield check("the M8 screw's bending stress under the spool's weight is under 1/10 of an 8.8 screw's "
                    "640MPa yield (typical)", stress < 64)
        yield no_interference(self.plate, self.nut)
        yield no_interference(self.plate, self.bolt)
        yield check("the cap's screws line up with the hub's inserts: the same count on the same circle",
                    self.cap.cap_screws == self.hub.cap_screws and self.cap.cap_circle == self.hub.cap_circle)


__main_part__ = SpoolHolder
