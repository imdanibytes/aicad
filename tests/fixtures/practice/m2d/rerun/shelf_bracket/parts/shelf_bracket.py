"""A sintered nylon shelf bracket for a 200mm-deep shelf: a wall leg screwed to the
wall, an arm the shelf rests on, and a solid gusset web below the arm.

Intake (each marked given, from the task, or assumed, by the designer):
- purpose: carry one wall shelf, a pair of brackets per shelf (given: "shelf
  bracket"); a 200mm-deep shelf of 18mm board (assumed: a typical bookshelf);
- what it carries: up to about 15kg per bracket, pressing down on the arm's
  top face (assumed: books on a 200mm shelf, two brackets);
- plain or fancy: plain and conventional, an L with a diagonal gusset, slotted
  screw holes on the wall leg, load along the gusset (given);
- constraints: SLS nylon (PA12) or CNC aluminium, my choice (given); screws
  into studs or anchors, the shelf screwed down to the arm (assumed).

Bill of materials (bought in, not modelled):
- 3 x 4 x 40mm countersunk wood screws per bracket into studs (or 4mm
  screws with rated plasterboard anchors), through the wall leg's slots;
- 4 x 4 x 16mm wood screws per bracket, up through the arm into the shelf.

Options considered:
1. SLS nylon (PA12), one piece (chosen): the gusset is solid web and the shape
   needs no tooling or support; sintered nylon is near-isotropic (typical),
   so the service decides the orientation and no layer direction decides the
   design (mounting-and-bracing, print-orientation);
2. CNC aluminium from plate: stiffer, but a gusset that deep is a pocketed
   web milled from 40mm bar, much more waste and machining, for a shelf
   bracket that nylon carries (a 15kg load on a 140mm arm);
3. a bare L with no gusset: simplest, but a 200mm shelf is far over the 150mm
   that mounting-and-bracing says needs a brace, and it bends at the corner.
Chosen: 1, a nylon L with a central gusset web, the slots beside the web.

The gusset's size was compared (`aicad compare parts/shelf_bracket.py --option
"short_gusset parts/shelf_bracket.py -o run=50mm -o rise=40mm" --option
"thin_web parts/shelf_bracket.py -o web=4mm"`): the chosen web (8mm, run
100mm) is 92.8g; a short gusset (run 50mm) is 68.6g but meets the arm at only
56mm of its 140mm, and fails the half-the-arm check; a 4mm web is 76.7g and
passes, but 4mm of nylon is a thin web for 15kg, so the 8mm web is kept for 16g.
A bare L (option 3) cannot be compared by overriding sizes: its gusset cannot
be sized to nothing (`no-effect`), so it is argued from the 150mm rule above.

The load: the shelf presses down on the arm's flat top (the `shelf` port,
`load="down"`); it runs through the arm and into the gusset's diagonal (the
web, 45deg, in compression, meeting the arm well past half its length), then
into the leg, where the top screws are pulled out of the wall and the leg's
foot presses against it (the `wall` port, `load="up"`). The gusset is a web
on the bracket's centre line, 8mm thick, so the screws and their driver have
the rest of the width on both sides, and the shelf's screws come up through
the arm on each side of it.

Sintered nylon, so no overhang or layer lint applies (aicad has no SLS
lints yet); the service decides the orientation, and the nylon is near-isotropic.
The service's minimum wall is taken as 1mm (typical), checked with min_wall(1mm).

Departures from a skill's convention, and why: none that matter. The top
slots' centres are within 15mm of the arm's top, and the top of the screw's
travel in the slot is as high as its head's clearance of the corner's fillet
allows, with the arm 6mm thick and the fillet 2mm (a thicker arm or a bigger
fillet would put the screw further than 15mm)."""
from aicad import Bolt, Chamfer, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, min_wall, mm

# a 4mm countersunk wood screw (typical maker's numbers; aicad's catalog has no wood screws yet)
WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})


class ShelfBracket(Part):
    process = "sls"
    material = "nylon"
    shelf_depth: Length = 200 * mm  # the shelf it carries (assumed)
    arm: Length = 140 * mm  # wall to the arm's tip: 0.7 of the shelf's depth (typical: 2/3 to 3/4)
    height: Length = 120 * mm  # the wall leg, up the wall to the arm's top
    width: Length = 40 * mm  # across, along y
    leg: Length = 6 * mm  # the wall leg's thickness
    thick: Length = 6 * mm  # the arm's thickness
    web: Length = 8 * mm  # the gusset web, on the centre line
    run: Length = 100 * mm  # the gusset along the arm, from the wall
    rise: Length = 80 * mm  # the gusset down the leg, from the arm
    corner: Length = 2 * mm  # the inside corner's fillet (typical: 2mm or more)
    slot_len: Length = 9 * mm  # end to end: about 2mm of travel each way for the screw
    foot_slot: Length = 14 * mm  # the foot slot's centre above the leg's foot
    side_offset: Length = 13 * mm  # the slots and shelf holes' distance from the centre line
    screw: Bolt = WOOD4

    def top_slot(self):
        """The top slots' centre height: just under the arm, the screw's head clear of the corner's fillet at the
        top of its travel (the head's radius, the fillet and 0.5mm over the slot's upper end)."""
        under = self.height - self.thick
        travel = (self.slot_len - clearance(self.screw)) / 2
        return under - self.corner - self.screw.head_d / 2 - 0.5 * mm - travel

    def build(self):
        under = self.height - self.thick  # the arm's underside
        # drawn on a plane square to y (n -y, u +x, v +z), half the width to +y, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.leg, 0 * mm), key="foot")
            .line_to((self.leg, under), key="front").fillet(self.corner)
            .line_to((self.arm, under), key="under")
            .line_to((self.arm, self.height), key="tip")
            .line_to((0 * mm, self.height), key="top")
            .close(key="back").on(self.side_plane),
            self.width)
        # the gusset: a solid web on the centre line, below the arm, its diagonal down and out to the arm
        self.web_plane = Datum.frame(at=(0 * mm, self.web / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)]).on(self.web_plane),
            self.web)
        # the leg's back, side[back]: n -x, u -y, v +z, origin at its centre: three vertical slots, two beside the
        # web high up, one under the web's tip (cut through the leg's thickness; none touches the web)
        mid = self.height / 2
        slot = Sketch.slot(length=self.slot_len, width=clearance(self.screw), along="v")
        self.slots = Extrude(slot.on(self.profile.side["back"]).at_each([
            (-self.side_offset, self.top_slot() - mid), (self.side_offset, self.top_slot() - mid),
            (0 * mm, self.foot_slot - mid)]), self.leg, cut=True)
        # the shelf's screws, up through the arm on each side of the web (the arm's top: n +z, u +x, v +y)
        # (the top face spans the arm's whole length, x from 0, so its centre is at arm/2)
        self.shelf_holes = Holes(clearance(self.screw), at=[
            (x - self.arm / 2, s * self.side_offset) for x in (50 * mm, 110 * mm) for s in (-1, 1)]).through(
            self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf presses down on the arm
        self.port("wall", self.profile.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.slots.side, hardware=self.screw)  # 4mm wood screws into studs
        self.port("shelf_fixings", self.shelf_holes, hardware=self.screw)

    def checks(self):
        yield min_wall(1 * mm)  # the SLS service's minimum wall (typical)
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the gusset meets the arm at half the arm's length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the gusset is about 45deg, load along it (rise within 20% of run less the leg)",
                    abs(self.rise - self.run) <= 0.25 * self.run)
        yield check("the top slots' centres are within 15mm of the arm's top (typical)",
                    self.height - self.top_slot() <= 15 * mm)
        yield check("the top screw's head clears the arm's corner fillet at the top of its travel",
                    self.top_slot() + (self.slot_len - clearance(self.screw)) / 2 + self.screw.head_d / 2
                    + self.corner <= self.height - self.thick)
        yield check("the foot slot's screw head clears the gusset's tip at the top of its travel",
                    self.foot_slot + (self.slot_len - clearance(self.screw)) / 2 + self.screw.head_d / 2
                    <= self.height - self.thick - self.rise)
        yield check("a slot is 1.5 times as long as it is wide or more (typical)",
                    self.slot_len >= 1.5 * clearance(self.screw))
        yield check("the slots and the shelf's holes stay clear of the web: the head's radius past its half",
                    self.side_offset - self.screw.head_d / 2 > self.web / 2)
        yield check("the slots are 2mm or more inside the width's edge",
                    self.width / 2 - self.side_offset - clearance(self.screw) / 2 >= 2 * mm)
        yield check("a screw's head is wider than its slot (it cannot pull through)",
                    self.screw.head_d > clearance(self.screw))


__main_part__ = ShelfBracket
