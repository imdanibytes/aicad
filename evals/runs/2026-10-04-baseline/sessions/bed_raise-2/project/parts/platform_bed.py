"""A pine single platform bed for a 90 x 190cm mattress: four legs, four rails bolted to them, slats on ledgers,
raised 50mm (taller legs) so storage boxes slide underneath.

Intake:
- purpose: a plain single bed for a guest room, for a 90 x 190cm foam mattress with no box spring (given: the
  mattress; assumed: foam, about 200mm thick);
- what it carries: one sleeper on the mattress, on the slats (given);
- plain or fancy: plain, square legs, no headboard (given);
- the change asked for: raise the bed by 50mm, for storage boxes that were too tall to slide underneath (given);
  the mattress and the bed's place in the room are the same, so the frame's footprint, 2070 x 1070mm, must not
  grow (given), and the 13 slats already bought, 924 x 89 x 19mm, stay as they are (given); everything else, the
  rails, the bolts, the ledgers, the recess, stays as the project had it (given: "keep what I did not ask to
  change");
- constraints: pine (given); it comes apart to go up the stairs (given), so the rails are joined to the legs with
  bed bolts (given); made with a saw and a drill (assumed).

Options considered:
- the rail-to-leg joint: bed bolts, hook plates, or bolts into cross-dowels: bed bolts, the traditional joint, the
  tightest and strongest (research §1), and what the user asked for; a stub tenon locates each rail and goes in
  dry (no glue: the bed comes apart);
- the slats' support: ledgers glued and screwed to the side rails, a rebate in the rails, or angle iron: ledgers,
  the plain workshop answer in pine;
- how to raise it by 50mm: longer legs (380mm instead of 330mm), 50mm riser blocks under the feet, or fitting
  the rails higher up the same legs: longer legs. Longer legs and risers were modelled and compared (`aicad
  compare parts/platform_bed.py --option "was parts/platform_bed.py -o leg_h=330mm" --option "risers
  options/platform_bed_risers.py"`): both come out 2070 x 1070 x 380mm and 36100.5g, so the footprint does not
  grow either way, but the risers make 27 parts to 23 and put a loose piece, and a joint, under each foot of the
  bed's whole weight (a block can slip or crush, and the bed rocks); the longer legs carry the raise in the
  legs themselves, and the rails, bolts, ledgers and slats keep their place relative to the rails' tops, so no
  slat, bolt hole or ledger changes. Fitting the rails higher on the legs was not modelled: the legs would
  stand up above the rails (and the slats' recess) for nothing, and the mattress would sit 50mm lower between
  them. The risers file is kept out of parts/ (`options/platform_bed_risers.py`); in the compare sheet the
  raise check fails for `was` (not raised) and for `risers` (its legs are 330mm, the blocks are separate
  parts), as it should;
- a centre rail with a leg: not needed: a single is 930mm inside, narrower than a US full (about 1400mm inside),
  so the slats span from ledger to ledger.

The slat bed convention (`docs/superpowers/research/2026-10-03-slat-bed-conventions.md`, its checklist):
- four 70mm square legs, 380mm tall (330mm before the raise), their tops flush with the rails' tops, so the
  clearance under the rails is 230mm (180mm before);
- four rails, 150 x 38mm, each with a 12mm stub tenon (12mm thick, 120mm tall) at each end in a mortise in the
  leg, flush with the legs' inner faces, so the inside of the frame is clear to the corners;
- each rail held by a 3/8in (9.5mm) bed bolt, 6in long: a 7/16in (11.1mm) hole through the leg from its outer
  face, counterbored 1in across and 3/4in deep for the head, on 4in (102mm) into the rail's end, and a 1in nut
  pocket in the rail's inside face, 2-1/4in (57mm) from the shoulder, 27mm deep (to just past the bolt's axis,
  11mm short of the rail's outer face); the two bolts at each leg are 50mm apart in height, so they pass, the side
  rail's below its ledger so its nut pocket is clear of it;
- the inside is the mattress plus 30mm each way (25 to 90mm in total): 930 x 1930mm;
- a 38mm square ledger along each side rail's inside face, the full length, glued and screwed (4.5mm screws at
  250mm centres); its top 49mm below the rail's top: a slat's 19mm plus a 30mm recess that keeps the mattress
  from sliding;
- thirteen slats, 89 x 19mm (1 x 4in), 150mm apart (61mm gaps: no more than 75mm for a foam mattress, and no
  more than a slat's width), each screwed to the ledger at both ends, which also keeps the rails from spreading;
- the mattress's top about 550mm above the floor (450 to 640mm): the slats' tops at 350mm plus the mattress;
- the sleeper's weight on the slats' tops, `load="down"`; the legs stand on the floor, `load="up"` on their feet.

Bill of materials: 4 legs 70 x 70 x 380mm; 2 side rails 1954 x 38 x 150mm and 2 end rails 954 x 38 x 150mm
(with their tenons); 2 ledgers 1930 x 38 x 38mm; 13 slats 924 x 89 x 19mm (pine); 8 bed bolts 3/8in x 6in with
square nuts, 8 bolt covers; 16 4.5 x 50mm screws (ledgers), 26 4 x 30mm screws (slats); wood glue.

    aicad build parts/platform_bed.py"""
from aicad import (Assembly, Bolt, Box, Cut, Cylinder, Datum, Holes, Length, Part, Tool, check, clearance, deg, fit,
                   mm, no_interference)

INCH = 25.4 * mm
# A bed bolt, as Highland Woodworking and Paxton sell it (research §1, rules of thumb): 3/8in across, a square
# head with a washer and a square nut; its hole through the post is 7/16in.
BED_BOLT = Bolt(name="BED_BOLT_3_8", d=0.375 * INCH, head_d=0.875 * INCH, head_h=0.25 * INCH, nut_af=0.625 * INCH,
                nut_h=0.3125 * INCH, clearances={"close": 10.5 * mm, "normal": 0.4375 * INCH, "loose": 11.5 * mm})
SCREW = 4.5 * mm  # the ledgers' wood screws
NUT_DEPTH = 27 * mm  # a nut pocket: just past the bolt's axis in a 38mm rail
RAISE = 50 * mm  # what the user asked for: the bed 50mm higher, for storage boxes
OLD_UNDER_RAILS = 330 * mm - 150 * mm  # the old legs less the rails: 180mm under the rails
OLD_FOOTPRINT_L, OLD_FOOTPRINT_W = 2070 * mm, 1070 * mm  # the frame's outside, which must not grow


class Leg(Part):
    """A square leg, the floor to the rails' tops."""

    section: Length = 70 * mm
    height: Length = 380 * mm

    def build(self):
        self.post = Box(self.section, self.section, self.height)
        self.port("foot", self.post.bottom, load="up")  # it stands on the floor


class Rail(Part):
    """A rail, along x, its thickness along y, with a stub tenon at each end."""

    length: Length = 1930 * mm  # shoulder to shoulder: the inside of the frame
    thickness: Length = 38 * mm
    height: Length = 150 * mm
    tenon_l: Length = 12 * mm
    tenon_t: Length = 12 * mm
    tenon_h: Length = 120 * mm

    def build(self):
        self.body = Box(self.length, self.thickness, self.height)
        # on each end face u runs across the rail and v up it: the tenon centred on the end
        self.tenon_a = Box(self.tenon_t, self.tenon_h, self.tenon_l).on(self.body.left)
        self.tenon_b = Box(self.tenon_t, self.tenon_h, self.tenon_l).on(self.body.right)


class Ledger(Part):
    """A 38mm square strip along a side rail's inside face, its screw holes through the face away from the rail."""

    length: Length = 1930 * mm
    size: Length = 38 * mm
    pitch: Length = 250 * mm  # the screws' centres

    def build(self):
        self.strip = Box(self.length, self.size, self.size)
        count = int((self.length - self.pitch) / self.pitch) + 1
        first = -(count - 1) * self.pitch / 2
        self.screws = Holes(fit(SCREW, "clearance"),
                            at=[(first + k * self.pitch, 0 * mm) for k in range(count)]).through(self.strip.front)


class Slat(Part):
    """A 1 x 4in slat across the bed (its length along y), screwed down to a ledger at each end."""

    width: Length = 89 * mm
    length: Length = 924 * mm
    thickness: Length = 19 * mm
    screw_y: Length = 446 * mm  # from the middle to each screw: the ledgers' centre lines

    def build(self):
        self.board = Box(self.width, self.length, self.thickness)
        self.screws = Holes(fit(4 * mm, "clearance"),
                            at=[(0 * mm, -self.screw_y), (0 * mm, self.screw_y)]).through(self.board.top)
        self.port("mattress", self.board.top, load="down")  # the mattress and the sleeper press down on it


class BoltPath(Tool):
    """Where a bed bolt goes, from the leg's outer face (its origin, z inward): the counterbore for the head and
    washer, then the bolt's hole through the leg and on into the rail's end."""

    bolt: Bolt = BED_BOLT
    depth: Length = 172 * mm  # through the 70mm leg and 102mm (4in) into the rail
    counterbore_d: Length = 1 * INCH
    counterbore_depth: Length = 0.75 * INCH

    def build(self):
        self.shank = Cylinder(clearance(self.bolt) / 2, self.depth)
        self.head = Cylinder(self.counterbore_d / 2, self.counterbore_depth)


class NutPocket(Tool):
    """The hole a bed bolt's nut drops into, from the rail's inside face (its origin, z into the rail)."""

    diameter: Length = 1 * INCH
    depth: Length = NUT_DEPTH

    def build(self):
        self.pocket = Cylinder(self.diameter / 2, self.depth)


CORNERS = {"head_left": (-1, 1), "head_right": (-1, -1), "foot_left": (1, 1), "foot_right": (1, -1)}


class PlatformBed(Assembly):
    """The head at -x; lying in the bed, left is +y. Everything is sized from the mattress."""

    mattress_w: Length = 900 * mm
    mattress_l: Length = 1900 * mm
    mattress_t: Length = 200 * mm  # assumed: a foam mattress
    room: Length = 30 * mm  # the inside over the mattress, in total each way
    leg: Length = 70 * mm
    leg_h: Length = 380 * mm  # the floor to the legs' and rails' tops: 330mm and the 50mm raise
    rail_h: Length = 150 * mm
    rail_t: Length = 38 * mm
    tenon_l: Length = 12 * mm
    ledger: Length = 38 * mm
    recess: Length = 30 * mm  # the rails' tops above the slats' tops: it holds the mattress
    slat_w: Length = 89 * mm
    slat_t: Length = 19 * mm
    slat_pitch: Length = 150 * mm
    slat_end: Length = 3 * mm  # each slat's end short of the rail
    bolt_gap: Length = 50 * mm  # the side rail's bolt below the end rail's, at each leg
    nut_at: Length = 57 * mm  # the nut pocket's centre from the rail's shoulder (2-1/4in)
    SLATS = 13

    def inside(self):
        return self.mattress_l + self.room, self.mattress_w + self.room

    def slat_xs(self):
        return [(k - (self.SLATS - 1) / 2) * self.slat_pitch for k in range(self.SLATS)]

    def build(self):
        length, width = self.inside()
        rail_z = self.leg_h - self.rail_h
        z_end = rail_z + self.rail_h / 2 + self.bolt_gap / 2  # the end rails' bolts
        z_side = rail_z + self.rail_h / 2 - self.bolt_gap / 2  # the side rails' bolts, below their ledgers
        rail = dict(thickness=self.rail_t, height=self.rail_h, tenon_l=self.tenon_l)
        xr, yr = length / 2 + self.rail_t / 2, width / 2 + self.rail_t / 2  # the end and side rails' centre lines
        self.left_rail = Rail(length=length, **rail).at(0 * mm, yr, rail_z)
        self.right_rail = Rail(length=length, **rail).at(0 * mm, -yr, rail_z)
        self.head_rail = Rail(length=width, **rail).at(-xr, 0 * mm, rail_z, turn=90 * deg)
        self.foot_rail = Rail(length=width, **rail).at(xr, 0 * mm, rail_z, turn=90 * deg)
        side_of = {1: self.left_rail, -1: self.right_rail}
        end_of = {-1: self.head_rail, 1: self.foot_rail}
        xo, yo = length / 2 + self.leg, width / 2 + self.leg  # the legs' outer faces
        rail_tools = {id(r): [] for r in (*side_of.values(), *end_of.values())}
        for name, (sx, sy) in CORNERS.items():
            leg = self.add(f"leg_{name}", Leg(section=self.leg, height=self.leg_h).at(
                sx * (length / 2 + self.leg / 2), sy * (width / 2 + self.leg / 2)))
            # the side rail's bolt along x through the leg's end face, the end rail's along y through its side
            side_frame = self.add(f"side_bolt_at_{name}", Datum.frame(at=(sx * xo, sy * yr, z_side),
                                                                      normal="-x" if sx > 0 else "+x"))
            end_frame = self.add(f"end_bolt_at_{name}", Datum.frame(at=(sx * xr, sy * yo, z_end),
                                                                    normal="-y" if sy > 0 else "+y"))
            side_bolt = self.add(f"side_bolt_{name}", BoltPath().on(side_frame))
            end_bolt = self.add(f"end_bolt_{name}", BoltPath().on(end_frame))
            # the nut pockets in the rails' inside faces, 57mm from the shoulder, each on its bolt's axis
            side_nut_frame = self.add(f"side_nut_at_{name}", Datum.frame(
                at=(sx * (length / 2 - self.nut_at), sy * width / 2, z_side), normal="+y" if sy > 0 else "-y"))
            end_nut_frame = self.add(f"end_nut_at_{name}", Datum.frame(
                at=(sx * length / 2, sy * (width / 2 - self.nut_at), z_end), normal="+x" if sx > 0 else "-x"))
            side_nut = self.add(f"side_nut_{name}", NutPocket().on(side_nut_frame))
            end_nut = self.add(f"end_nut_{name}", NutPocket().on(end_nut_frame))
            # the mortises are the rails' tenons; the bolts' holes and counterbores go through the leg
            self.add(f"mortises_{name}", Cut(leg, by=[side_of[sy], end_of[sx], side_bolt, end_bolt]))
            rail_tools[id(side_of[sy])] += [side_bolt, side_nut]
            rail_tools[id(end_of[sx])] += [end_bolt, end_nut]
        for label, r in (("left", self.left_rail), ("right", self.right_rail), ("head", self.head_rail),
                         ("foot", self.foot_rail)):
            self.add(f"bolt_holes_{label}", Cut(r, by=rail_tools[id(r)]))
        ledger_z = self.leg_h - self.recess - self.slat_t - self.ledger
        yl = width / 2 - self.ledger / 2
        self.left_ledger = Ledger(length=length, size=self.ledger).at(0 * mm, yl, ledger_z)
        self.right_ledger = Ledger(length=length, size=self.ledger).at(0 * mm, -yl, ledger_z, turn=180 * deg)
        self.slats = Slat(width=self.slat_w, length=width - 2 * self.slat_end, thickness=self.slat_t,
                          screw_y=yl).at_each([(x, 0 * mm, ledger_z + self.ledger) for x in self.slat_xs()])

    def checks(self):
        length, width = self.inside()
        rails = (self.left_rail, self.right_rail, self.head_rail, self.foot_rail)
        for leg in (self.leg_head_left, self.leg_head_right, self.leg_foot_left, self.leg_foot_right):
            for rail in rails:
                yield no_interference(leg, rail)
        for ledger in (self.left_ledger, self.right_ledger):
            yield no_interference(ledger, self.left_rail)
            yield no_interference(ledger, self.right_rail)
        yield no_interference(self.slats, self.left_ledger)
        yield no_interference(self.slats, self.right_ledger)
        room = (length - self.mattress_l, width - self.mattress_w)
        yield check("the inside is the mattress plus 25 to 90mm each way (research checklist)",
                    all(25 * mm <= r <= 90 * mm for r in room))
        gap = self.slat_pitch - self.slat_w
        yield check("the slat gap is at most 75mm (a foam mattress, no box spring) and at most a slat's width",
                    gap <= 75 * mm and gap <= self.slat_w)
        ends = (length - (self.slat_xs()[-1] - self.slat_xs()[0]) - self.slat_w) / 2
        yield check("the end slats come within 75mm of the end rails", ends <= 75 * mm)
        yield check("slats at least 75mm wide and 19mm thick (research checklist)",
                    self.slat_w >= 75 * mm and self.slat_t >= 19 * mm)
        yield check("rails 125 to 200mm tall and 22 to 45mm thick (research checklist)",
                    125 * mm <= self.rail_h <= 200 * mm and 22 * mm <= self.rail_t <= 45 * mm)
        yield check("legs 57 to 100mm square (research checklist)", 57 * mm <= self.leg <= 100 * mm)
        yield check("a stub tenon 12 to 20mm long locates each rail (research checklist)",
                    12 * mm <= self.tenon_l <= 20 * mm)
        yield check("the two bolts at a leg are apart by more than a bolt's hole, so they pass",
                    self.bolt_gap >= clearance(BED_BOLT) + BED_BOLT.d)
        yield check("the ledger's top is a slat's thickness plus 0 to 50mm below the rail's top (research checklist)",
                    0 * mm <= self.recess <= 50 * mm)
        yield check("the nut pocket leaves 10mm or more of the rail's outer face",
                    self.rail_t - NUT_DEPTH >= 10 * mm)
        ledger_z = self.leg_h - self.recess - self.slat_t - self.ledger
        z_side = self.leg_h - self.rail_h / 2 - self.bolt_gap / 2
        yield check("the side rails' nut pockets are clear below the ledgers", z_side + 0.5 * INCH <= ledger_z)
        yield check("no centre rail: the inside is narrower than a US full (about 1400mm)", width <= 1400 * mm)
        outside = (length + 2 * self.leg, width + 2 * self.leg)
        yield check("the footprint is the old 2070 x 1070mm: the raise did not grow the frame",
                    outside == (OLD_FOOTPRINT_L, OLD_FOOTPRINT_W))
        slat_l = width - 2 * self.slat_end
        yield check("the slats are the ones already bought: 924 x 89 x 19mm, 13 of them, 150mm apart",
                    (slat_l, self.slat_w, self.slat_t, self.SLATS, self.slat_pitch)
                    == (924 * mm, 89 * mm, 19 * mm, 13, 150 * mm))
        yield check("raised by 50mm: the clearance under the rails is the old 180mm plus 50mm",
                    self.leg_h - self.rail_h == OLD_UNDER_RAILS + RAISE)
        top = self.leg_h - self.recess + self.mattress_t
        yield check("the mattress's top 450 to 640mm above the floor (research checklist)",
                    450 * mm <= top <= 640 * mm)


__main_part__ = PlatformBed
