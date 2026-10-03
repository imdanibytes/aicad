"""A queen-size slat bed in solid oak, for a 60 x 80in foam mattress about 10in thick: four turned posts, a headboard
taller than the footboard, flat slats under the mattress on a centre beam, no box spring, and it comes apart.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a bed frame for a 60 x 80in foam mattress, about 10in thick, no box spring (given);
- what it carries: the mattress and two adults, about 500lb spread over the slats, plus the sideways pull of
  getting in and out (assumed);
- plain or fancy: old-fashioned, four turned posts (given); turned spindles between the rails of the head and foot
  frames, ball finials, bun feet (assumed: the conventional old-fashioned bed);
- constraints: solid oak throughout (given); a headboard taller than the footboard (given); flat wooden slats (given);
  it has to come apart, because it will not go through the doors in one piece (given); it must not creak or sag in
  the middle (given); built the way it is normally built, the user is not a woodworker (given);
- sizes: the mattress 60 x 80 x 10in (given); the opening 61 x 81in, half an inch of room each side and end so the
  mattress drops in (assumed); posts 3in square, head 54in and foot 34in tall (assumed); the slats' top 10.25in off
  the floor and the side rails' top 14in, so the rails stand 3.75in above the slats (assumed); 13 slats of
  3/4 x 3 1/2in with gaps of about 2.5in, under the 3in a foam mattress needs (assumed); doors 30in wide and 80in
  high (assumed);
- process and material: furniture, so process `none` (no printing lints), every part oak; the mattress is a context part
  (foam, not made); made by a furniture maker with a lathe, a table saw and a router (assumed).

Options considered (the numbers are `aicad compare` of the files in `options/`):
1. Slat support: (A, chosen) a centre beam on two legs, with 3/4in slats on ledgers on the side rails, or (B) no
   beam and 1 1/2in slats spanning the 61in opening. `aicad compare` of A, B and a B with the 3/4in slats: A is
   139.8kg, B 159.1kg (19kg more oak, 48 parts against 53), and B with 3/4in slats fails the sag check (a slat on a
   61in span sags 3.7 times the span/150 limit); B passes only with twice the wood. A: a queen bed is conventionally
   given a centre support (the slats' span halves, a foam mattress does not sag between slats), it is lighter, and
   the beam knocks down as one 80in piece.
2. Head and foot infill: (A, chosen) eleven turned spindles in bored rails, or (C) a floating 1/2in panel in grooves in
   the two rails (`options/panelled.py`, `wood.groove`). `aicad compare`: spindles 139.8kg, panel 147.8kg, 53 parts
   against 33. The panel's side edges have nothing to sit in against a post whose shaft is turned round (a groove
   needs the square stile of a panel bed), so with turned posts the spindles are the honest infill.
3. How the side rails come off the posts: (A, chosen) a mortise and tenon located by a 6in bed bolt through the post
   into a cross-dowel (barrel) nut in the rail, the traditional knock-down joint; or hook-plate rail fasteners
   (a bought pair of steel hooks in mortises, no bolt: quicker, but the oak is cut away beside a steel plate, and
   they are known to loosen and creak, which the user said it must not); or a loose slot-and-wedge. Chosen: the bed
   bolt, which pulls the shoulders tight and can be re-tightened.
4. Head and foot frames: glued mortise and tenon, assembled once and not taken apart (the frame is 67in wide and
   54in tall, 3in thick: it goes through a door on edge); the only joints that come apart are the four bed bolts,
   the loose beam on its cleats, and the slats' screws.

Pieces (one `Part` each, an `Assembly` places them): 4 posts, 2 side rails, 2 lower and 2 top rails (head and foot),
22 spindles, 2 ledgers, 2 beam cleats, 1 beam, 2 legs, 13 slats, and the mattress (context).

The load path. The mattress rests on the slats (`top`, load down), the slats on the two ledgers and the beam
(`underside`, up; `seat`, down); a ledger is glued and screwed to its side rail (`on_rail`, up); a rail is held
by the posts through its tenons (`seat_a`, `seat_b`, up) and by the bed bolt; the posts, and the centre legs, stand
on the floor (`foot`, up). The beam's ends rest on cleats glued to the lower head and foot rails.

Joints (`making-joints`): each rail's tenon in a post's mortise is written out, a `Cut` of the post by the rail's
tenon (the tenon is a third of the post's thickness thick, shouldered all round, 1 1/2in long: half the post, so
the side rail's tenon and the head rail's, which meet in one post, are apart in height); the spindles' round tenons
in holes bored in the rails (a `Cut` of the rail by the spindles); the centre legs' tenons in mortises in the
beam's underside; the ledgers and cleats are face-glued long grain to long grain and screwed, `wood.butt` with
that reason. The bed bolt (a 3/8in, M10 here, 6in bolt with a 22mm washer under its head in a counterbore in the
post's outer face) passes through the post and the tenon into the rail's end, where a 16 x 26mm cross-dowel nut
sits in a hole across the rail from its inside face, 1in short of the bolt's tip.

Not modelled: grain direction (the rails, ledgers, beam and slats run long grain along their length, the posts'
grain is vertical), glue, wood movement, the finish (an oil or varnish), pilot holes in the rails and the beam for the
screws, the bolt covers, the washers and the felt pads.

No creak, no sag: every tenon is glued; the slats are screwed to both ledgers and the beam, so none can shift or
rattle; the beam rests on cleats and on two legs that stand on the floor; the bed bolts are tightened with a
spanner and again after the first month. The slat span is half the opening; the checks below read the slat's
sag and stress.

Bill of materials (oak unless said):
- 4 posts, 3 x 3in, turned: 2 x 54in (head), 2 x 34in (foot);
- 2 side rails 1 1/2 x 6 x 81in between the posts, 84in with the tenons;
- 2 lower rails 1 1/2 x 5 x 61in (64in with tenons); 2 top rails 1 1/2 x 4 x 61in (64in with tenons);
- 22 spindles, 1 1/2in at the thickest, 11 x 38in (head) and 11 x 18in (foot) between the tenons;
- 2 ledgers 1 1/2 x 1 1/2 x 81in; 2 cleats 1 1/2 x 1 1/2 x 3in;
- 1 centre beam 1 1/2 x 3 1/2 x 80 1/2in; 2 centre legs 1 1/2 x 3 1/2 x 6in;
- 13 slats 3/4 x 3 1/2 x 60 3/4in;
- 4 M10 x 150mm bed bolts (3/8 x 6in) with 4 washers and 4 cross-dowel nuts 16 x 26mm, 4 oak bolt covers;
- 14 #8 x 2in countersunk wood screws (the ledgers), 39 #8 x 1 1/4in (the slats), 8 #8 x 2in (the cleats, the beam);
- 2 felt pads under the centre legs; PVA wood glue; the finish.

Departures from a skill's convention, and why:
- `making-joints` is written for boxes, carcasses, frames and tables: the bed's posts, rails, spindles and legs are
  not in its table, so their tenons are written out as `Cut`s of the post by the rail; the one kit call is
  `wood.butt`, with the reason that it is a long-grain glue joint.
- the tenon: `making-joints` numbers say a tenon is a third of the stock and five times its thickness long, "at most
  the leg's width less 6mm"; the bed's 3in posts cannot take a 5in tenon, so it is 1 1/2in long (1 1/2 times its
  thickness) and the bed bolt, not the glue, holds the side rails.
- `mounting-and-bracing` is listed because of the hole-pattern ports; nothing hangs on a wall, so its bracket items
  do not apply.

    uv run aicad build parts/slat_bed.py --root docs/superpowers/practice/bed/slat_bed-1"""
from aicad import (Assembly, Bolt, Box, Chamfer, Cut, Datum, Holes, Insert, Length, Part, Revolve, Sketch, check,
                   clearance, deg, gap, inch, insert_hole, mm, no_interference)
from aicad.kits import wood

IN = inch

# bought-in hardware, sized from its maker's numbers (a 3/8in bed bolt is M10 here)
BED_BOLT = Bolt(name="M10", d=10 * mm, head_d=22 * mm, head_h=9 * mm, nut_af=17 * mm, nut_h=8 * mm,
                clearances={"close": 10.5 * mm, "normal": 11 * mm, "loose": 12 * mm})  # the head is bolt + washer
BARREL_NUT = Insert(name="BARREL_NUT", bolt=BED_BOLT, hole_d=16 * mm, depth=26 * mm)  # M10 cross-dowel nut, 16 x 26
WOOD8 = Bolt(name="WOOD8", d=4.2 * mm, head_d=8.1 * mm, head_h=2.5 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})  # a #8 countersunk wood screw
BOLT_LEN = 6 * IN
NUT_BEFORE_TIP = 1 * IN  # the barrel nut's axis is this far short of the bolt's tip
POST = 3 * IN
TENON = 1.5 * IN


class OakPart(Part):
    process = "none"
    material = "oak"


class Post(OakPart):
    """A turned post, modelled upright from the floor (z = 0): a bun foot, a square block for the side rail and the
    lower head or foot rail, a turned shaft, a second square block for the top rail, a collar and a ball finial.
    The turning is one Revolve of the half-section; the blocks are 3in squares."""
    height: Length = 54 * IN
    rail_top: Length = 50 * IN  # the top of the top rail
    bolt_x: Length = -0.75 * IN  # where the side rail's bed bolt crosses the post (local x, signed)
    bolt_z: Length = 11 * IN
    LOW_Z = 2 * IN
    LOW_H = 13 * IN

    def build(self):
        H, zt = self.height, self.rail_top
        zb = zt - 4.5 * IN  # the upper block's lower end
        self.axial = Datum.axial("+z")
        p = (Sketch.path().line_to((1.0 * IN, 0 * IN))
             .arc_to((1.1 * IN, 2.0 * IN), through=(1.45 * IN, 1.0 * IN))  # the bun foot
             .line_to((1.1 * IN, 15.0 * IN))  # inside the lower block
             .line_to((1.4 * IN, 15.3 * IN)).line_to((1.4 * IN, 16.0 * IN)).line_to((1.0 * IN, 16.6 * IN))
             .arc_to((1.0 * IN, zb - 0.6 * IN), through=(1.25 * IN, (16.6 * IN + zb - 0.6 * IN) / 2))  # the swell
             .line_to((1.4 * IN, zb - 0.3 * IN)).line_to((1.1 * IN, zb))
             .line_to((1.1 * IN, zt + 0.5 * IN))  # inside the upper block
             .line_to((1.3 * IN, zt + 0.5 * IN)).line_to((1.3 * IN, zt + 1.0 * IN)).line_to((0.8 * IN, H - 1.6 * IN))
             .arc_to((0 * IN, H), center=(0 * IN, H - 1.0 * IN)).close())
        self.turned = Revolve(p.on(self.axial))
        self.low = Box(POST, POST, self.LOW_H).at(0 * IN, 0 * IN, self.LOW_Z)
        self.up = Box(POST, POST, 5 * IN).at(0 * IN, 0 * IN, zb)
        # the side rail's bed bolt: through the lower block from its outer face (local +y), the head and its washer
        # in a counterbore a head and 0.2mm deep, 0.4mm wider (fitting-parts)
        at = [(-self.bolt_x, self.bolt_z - (self.LOW_Z + self.LOW_H / 2))]
        self.bolt_seat = Holes(BED_BOLT.head_d + 0.4 * mm, depth=BED_BOLT.head_h + 0.2 * mm, at=at).through(
            self.low.back)
        self.bolt_hole = Holes(clearance(BED_BOLT), at=at).through(self.low.back)
        self.port("foot", self.turned.side[0], load="up")  # the floor holds the post up
        self.port("bed_bolt", self.bolt_hole, hardware=BED_BOLT)


def bolt_depth(tenon_len):
    """How far a bed bolt reaches into a rail from its tenon's end: the bolt less what stays in the post past the
    tenon (the post, less the tenon, less the counterbore the head and washer sit in)."""
    return BOLT_LEN - (POST - tenon_len - (BED_BOLT.head_h + 0.2 * mm))


class Rail(OakPart):
    """A rail along x, its thickness along y, standing on z = 0, a tenon at each end (a third of the post's
    thickness thick, shouldered all round); its inside face is local +y."""
    length: Length = 61 * IN  # between the posts
    thick: Length = 1.5 * IN
    height: Length = 5 * IN
    tenon_len: Length = TENON
    tenon_t: Length = 1 * IN
    tenon_h: Length = 4 * IN
    bolted = False  # a plain attribute: SideRail sets it

    def build(self):
        self.body = Box(self.length, self.thick, self.height)
        z = (self.height - self.tenon_h) / 2
        e = self.length / 2 + self.tenon_len / 2
        self.tenon_a = Box(self.tenon_len, self.tenon_t, self.tenon_h).at(e, 0 * IN, z)
        self.tenon_b = Box(self.tenon_len, self.tenon_t, self.tenon_h).at(-e, 0 * IN, z)
        # the post holds each tenon up, on the mortise's floor
        self.port("seat_a", self.tenon_a.bottom, load="up")
        self.port("seat_b", self.tenon_b.bottom, load="up")
        if self.bolted:
            # the bed bolt: from the post's outer face, through the post and the tenon, 6in in all, into the rail's
            # end; a cross hole for the barrel nut it threads into, 1in short of the bolt's tip
            depth = bolt_depth(self.tenon_len)  # from the tenon's end to the bolt's tip
            self.bolt_a = Holes(clearance(BED_BOLT), depth=depth).through(self.tenon_a.right)
            self.bolt_b = Holes(clearance(BED_BOLT), depth=depth).through(self.tenon_b.left)
            x = self.length / 2 + self.tenon_len - (depth - NUT_BEFORE_TIP)
            nut_d, nut_len = insert_hole(BARREL_NUT)
            # the nut is put in from the inside face, its threaded cross hole on the bolt's axis, mid-thickness
            nut_depth = self.thick / 2 + nut_len / 2
            self.nuts = Holes(nut_d, nut_depth, at=[(-x, 0 * IN), (x, 0 * IN)]).through(self.body.back)
            self.port("inside", self.body.back)
            self.port("bolt_end", self.bolt_a, hardware=BED_BOLT)


    def checks(self):
        if self.bolted:
            nut_d, nut_len = insert_hole(BARREL_NUT)
            yield check("the wall behind a barrel nut's blind hole is 2mm or more (typical)",
                        self.thick - (self.thick / 2 + nut_len / 2) >= 2 * mm)
            yield check("the bolt's tip passes the barrel nut's axis by a nut's half width or more",
                        NUT_BEFORE_TIP >= nut_d / 2)


class SideRail(Rail):
    """A side rail: its tenons bored for the bed bolts, and a cross hole for each barrel nut."""
    bolted = True


class Spindle(OakPart):
    """A turned spindle, a round tenon at each end, modelled upright from the foot of its lower tenon."""
    length: Length = 40 * IN

    def build(self):
        L = self.length
        lower = [(0.375, 0), (0.375, 1.0), (0.6, 1.0), (0.6, 1.5), (0.75, 2.0), (0.55, 2.6), (0.75, 3.4)]
        pts = lower + [(r, L / IN - z) for r, z in reversed(lower)]
        path = Sketch.path().line_to((pts[0][0] * IN, 0 * IN))
        for r, z in pts[1:]:
            path = path.line_to((r * IN, z * IN))
        self.axial = Datum.axial("+z")
        self.turned = Revolve(path.line_to((0 * IN, L)).close().on(self.axial))


class Ledger(OakPart):
    """The strip the slats rest on, glued and screwed to a side rail's inside face; its face on the rail is local +y
    (`inside`'s opposite), a countersunk screw every 12in."""
    length: Length = 81 * IN

    def build(self):
        self.body = Box(self.length, 1.5 * IN, 1.5 * IN)
        xs = [i * 12 * IN for i in range(-3, 4)]
        self.screws = Holes(clearance(WOOD8), at=[(-x, 0 * IN) for x in xs]).through(self.body.back)
        self.sink = Chamfer(WOOD8.head_d / 2 - clearance(WOOD8) / 2, edges_between=(self.body.back, self.screws.wall))
        self.port("seat", self.body.top, load="down")  # the slats rest here
        self.port("on_rail", self.body.front, load="up")  # the rail holds it up, glued and screwed
        self.port("screw_pattern", self.screws, hardware=WOOD8)


class Cleat(OakPart):
    """The cleat the centre beam's end rests on, glued and screwed to the lower head or foot rail."""

    def build(self):
        self.body = Box(3 * IN, 1.5 * IN, 1.5 * IN)
        self.port("seat", self.body.top, load="down")


class Beam(OakPart):
    """The centre beam on edge, along x (turned to run head to foot), its top level with the ledgers'."""
    length: Length = 80.5 * IN

    def build(self):
        self.body = Box(self.length, 1.5 * IN, 3.5 * IN)
        self.port("seat", self.body.top, load="down")  # the slats rest here


class Leg(OakPart):
    """A centre leg: 1.5in by 3.5in, with a tenon into the beam's underside."""
    height: Length = 6 * IN

    def build(self):
        self.body = Box(1.5 * IN, 3.5 * IN, self.height)
        self.tenon = Box(0.75 * IN, 2.5 * IN, 1.25 * IN).at(0 * IN, 0 * IN, self.height)
        self.port("foot", self.body.bottom, load="up")  # the floor holds it up
        self.port("seat", self.body.top, load="down")  # the beam rests here


class Slat(OakPart):
    """A slat across the bed, 3/4 x 3 1/2in, a countersunk screw into each ledger and one into the beam."""
    length: Length = 60.75 * IN
    thick: Length = 0.75 * IN

    def build(self):
        self.board = Box(self.length, 3.5 * IN, self.thick)
        e = self.length / 2 - 1 * IN
        self.screws = Holes(clearance(WOOD8), at=[(-e, 0 * IN), (0 * IN, 0 * IN), (e, 0 * IN)]).through(self.board.top)
        self.sink = Chamfer(WOOD8.head_d / 2 - clearance(WOOD8) / 2, edges_between=(self.board.top, self.screws.wall))
        self.port("top", self.board.top, load="down")  # the mattress rests here
        self.port("underside", self.board.bottom, load="up")  # the ledgers and the beam hold it up
        self.port("front", self.board.front)
        self.port("back", self.board.back)
        self.port("screw_pattern", self.screws, hardware=WOOD8)


class Mattress(Part):
    """The foam mattress: a context part (bought, not made), 60 x 80in, 10in thick."""
    process = "none"
    material = "foam"
    width: Length = 60 * IN
    length: Length = 80 * IN
    thick: Length = 10 * IN

    def build(self):
        self.body = Box(self.width, self.length, self.thick)
        self.port("underside", self.body.bottom, load="up")
        self.port("left", self.body.left)
        self.port("right", self.body.right)


class SlatBed(Assembly):
    mattress_w: Length = 60 * IN  # given
    mattress_l: Length = 80 * IN  # given
    mattress_t: Length = 10 * IN  # given
    play: Length = 0.5 * IN  # the mattress's room each side and end (assumed)
    slat_t: Length = 0.75 * IN
    SLAT_W = 3.5 * IN
    NSLATS = 13
    CENTRE = True  # a centre beam on two legs
    LEDGER_TOP = 9.5 * IN  # the slats rest here: the side rails' bottom edge (8in) and the ledger's 1.5in
    RAIL_TOP = 14 * IN

    def build(self):
        W, L = self.mattress_w + 2 * self.play, self.mattress_l + 2 * self.play  # the opening
        px, py = W / 2 + 1.5 * IN, L / 2 + 1.5 * IN  # the posts' centres
        ry = L / 2 + 0.75 * IN  # the head and foot rails' centre
        # the posts: head at +y, foot at -y (turned 180deg); bolt_x is local, so it flips with the turn
        self.head_r = Post(height=54 * IN, rail_top=50 * IN, bolt_x=-0.75 * IN).at(px, py, 0 * IN)
        self.head_l = Post(height=54 * IN, rail_top=50 * IN, bolt_x=0.75 * IN).at(-px, py, 0 * IN)
        self.foot_r = Post(height=34 * IN, rail_top=30 * IN, bolt_x=0.75 * IN).at(px, -py, 0 * IN, turn=180 * deg)
        self.foot_l = Post(height=34 * IN, rail_top=30 * IN, bolt_x=-0.75 * IN).at(-px, -py, 0 * IN, turn=180 * deg)
        # side rails: inside faces flush with the posts' inside faces
        self.rail_r = SideRail(length=L, height=6 * IN, tenon_h=4.5 * IN).at(W / 2 + 0.75 * IN, 0 * IN, 8 * IN,
                                                                             turn=90 * deg)
        self.rail_l = SideRail(length=L, height=6 * IN, tenon_h=4.5 * IN).at(-W / 2 - 0.75 * IN, 0 * IN, 8 * IN,
                                                                             turn=-90 * deg)
        # head and foot frames: a lower rail, a top rail and eleven spindles between
        self.head_low = Rail(length=W, height=5 * IN, tenon_h=4 * IN).at(0 * IN, ry, 3 * IN)
        self.head_top = Rail(length=W, height=4 * IN, tenon_h=3 * IN).at(0 * IN, ry, 46 * IN)
        self.foot_low = Rail(length=W, height=5 * IN, tenon_h=4 * IN).at(0 * IN, -ry, 3 * IN)
        self.foot_top = Rail(length=W, height=4 * IN, tenon_h=3 * IN).at(0 * IN, -ry, 26 * IN)
        self.head_infill = self.infill("head", W, ry, self.head_low, self.head_top, 8 * IN, 46 * IN)
        self.foot_infill = self.infill("foot", W, -ry, self.foot_low, self.foot_top, 8 * IN, 26 * IN)
        # mortises: each post cut by the tenons of the rails that meet it, glued
        for name, post, rails in (("head_r", self.head_r, (self.rail_r, self.head_low, self.head_top)),
                                  ("head_l", self.head_l, (self.rail_l, self.head_low, self.head_top)),
                                  ("foot_r", self.foot_r, (self.rail_r, self.foot_low, self.foot_top)),
                                  ("foot_l", self.foot_l, (self.rail_l, self.foot_low, self.foot_top))):
            for rn, rail in zip(("side", "low", "top"), rails):
                setattr(self, f"mortise_{name}_{rn}", Cut(post, by=rail))
        # ledgers glued and screwed to the side rails' inside faces, flush with the rails' bottom edge
        self.ledger_r = Ledger(length=L).at(W / 2 - 0.75 * IN, 0 * IN, 8 * IN, turn=90 * deg)
        self.ledger_l = Ledger(length=L).at(-W / 2 + 0.75 * IN, 0 * IN, 8 * IN, turn=-90 * deg)
        glue = "long grain glued to long grain, and screwed"
        self.butt_ledger_r = wood.butt(self.rail_r, self.ledger_r, reason=glue + ": the ledger carries the slats")
        self.butt_ledger_l = wood.butt(self.rail_l, self.ledger_l, reason=glue + ": the ledger carries the slats")
        if self.CENTRE:
            # the centre beam, on cleats on the lower head and foot rails, with two centre legs
            self.cleat_head = Cleat().at(0 * IN, L / 2 - 0.75 * IN, 4.5 * IN)
            self.cleat_foot = Cleat().at(0 * IN, -L / 2 + 0.75 * IN, 4.5 * IN)
            self.butt_cleat_head = wood.butt(self.head_low, self.cleat_head, reason=glue + ": it carries the beam")
            self.butt_cleat_foot = wood.butt(self.foot_low, self.cleat_foot, reason=glue + ": it carries the beam")
            self.beam = Beam().at(0 * IN, 0 * IN, 6 * IN, turn=90 * deg)
            self.leg_head = Leg().at(0 * IN, 13.5 * IN, 0 * IN)
            self.leg_foot = Leg().at(0 * IN, -13.5 * IN, 0 * IN)
            self.mortise_leg_head = Cut(self.beam, by=self.leg_head)
            self.mortise_leg_foot = Cut(self.beam, by=self.leg_foot)
        # the slats, across, resting on the ledgers (and the beam), evenly spaced
        g = (L - self.NSLATS * self.SLAT_W) / (self.NSLATS + 1)
        self.slats = []
        for i in range(self.NSLATS):
            y = -L / 2 + g + self.SLAT_W / 2 + i * (self.SLAT_W + g)
            s = Slat(length=W - 0.25 * IN, thick=self.slat_t).at(0 * IN, y, self.LEDGER_TOP)
            setattr(self, f"slat_{i}", s)
            self.slats.append(s)
        self.mattress = Mattress(width=self.mattress_w, length=self.mattress_l, thick=self.mattress_t).at(
            0 * IN, 0 * IN, self.LEDGER_TOP + self.slat_t)
        why = "slat spacing is measured from each slat's back to the next one's front; the outer end faces have no neighbour"
        self.allow("unused-port", on=self.slats[0], reason=why)
        self.allow("unused-port", on=self.slats[-1], reason=why)

    def infill(self, name, W, y, low, top, z_low, z_top):
        """Eleven spindles between a frame's lower and top rail, their round tenons in holes bored in the rails
        (the spindles cut out of the rails, glued): returns the spindles."""
        n, pitch = 11, 5.25 * IN
        spindles = []
        for i in range(n):
            x = (i - n // 2) * pitch
            sp = Spindle(length=z_top - z_low + 2 * IN).at(x, y, z_low - 1 * IN)
            setattr(self, f"{name}_spindle_{i}", sp)
            spindles.append(sp)
        setattr(self, f"{name}_holes_low", Cut(low, by=spindles))
        setattr(self, f"{name}_holes_top", Cut(top, by=spindles))
        return spindles

    def checks(self):
        W, L = self.mattress_w + 2 * self.play, self.mattress_l + 2 * self.play
        yield check("the headboard is taller than the footboard (given)", self.head_r.height > self.foot_r.height)
        # the mattress sits in the opening with a little room, on the slats
        yield gap(self.mattress.left, self.rail_l.inside, at_least=0.25 * IN, at_most=0.75 * IN)
        yield gap(self.mattress.right, self.rail_r.inside, at_least=0.25 * IN, at_most=0.75 * IN)
        yield gap(self.mattress.underside, self.slat_6.top, at_most=0.1 * mm)
        # the slats: no gap over 3in (a foam mattress sags into a wider one, typical)
        for a, b in zip(self.slats, self.slats[1:]):
            yield gap(a.back, b.front, at_least=1 * IN, at_most=3 * IN)
        # each slat bears on both ledgers (and the beam)
        for s in self.slats:
            yield gap(s.underside, self.ledger_l.seat, at_most=0.1 * mm)
            yield gap(s.underside, self.ledger_r.seat, at_most=0.1 * mm)
            if self.CENTRE:
                yield gap(s.underside, self.beam.seat, at_most=0.1 * mm)
        # a slat's span: 70lb on one slat at midspan (a person's 200lb spread by the foam over about three slats),
        # a 3 1/2in wide oak slat, E 1.8 million psi, bending strength 14,000 psi with a safety factor of 4 (typical)
        span = (W / 2 if self.CENTRE else W) / IN
        I = (self.SLAT_W / IN) * (self.slat_t / IN) ** 3 / 12
        P = 70
        yield check("a slat sags under span/150 under 70lb at midspan (oak, E 1.8Mpsi, typical)",
                    P * span ** 3 / (48 * 1.8e6 * I) < span / 150)
        yield check("a slat's bending stress under 70lb at midspan is under 3500psi (oak, 14000psi / 4, typical)",
                    P * span / 4 * (self.slat_t / IN / 2) / I < 3500)
        # the slats bear 1in or more on a ledger (their ends stop 1/8in short of the rail)
        bearing = (W - 0.25 * IN) / 2 - (W / 2 - 1.5 * IN)
        yield check("a slat bears 1in or more on each ledger (typical)", bearing >= 1 * IN)
        # the rails stand 3in or more above the slats: the mattress stays put (typical)
        yield check("the side rails stand 3in or more above the slats' top (typical)",
                    self.RAIL_TOP - (self.LEDGER_TOP + self.slat_t) >= 3 * IN)
        # a tenon: a third of the post's thickness thick, as long as half of it or less, so two tenons meeting in a
        # post (the side rail's and the head's) never touch
        yield check("a tenon is a third of the post's thickness thick (typical)",
                    abs(self.rail_r.tenon_t - POST / 3) < 0.01 * IN)
        yield check("a tenon goes no deeper than half the post (typical)", self.rail_r.tenon_len <= POST / 2)
        # what must come apart: every loose piece fits a door end-first, and the head frame goes through on edge
        yield check("every loose piece is 7ft or shorter (carried end-first through an 80in door, typical)",
                    L + 2 * TENON <= 7 * 12 * IN)
        yield check("the glued head frame (post to post, post height) goes through an 80in door on edge",
                    W + 2 * POST < 80 * IN and self.head_r.height < 80 * IN)
        # the tenons that meet in one post never touch (they are apart in height)
        for side in (self.rail_l, self.rail_r):
            for frame in (self.head_low, self.head_top, self.foot_low, self.foot_top):
                yield no_interference(side, frame)
        for post in (self.head_r, self.head_l, self.foot_r, self.foot_l):
            for rail in (self.rail_l, self.rail_r, self.head_low, self.head_top, self.foot_low, self.foot_top):
                yield no_interference(post, rail)
        for rails, infill in (((self.head_low, self.head_top), self.head_infill),
                              ((self.foot_low, self.foot_top), self.foot_infill)):
            for rail in rails:
                for piece in infill:
                    yield no_interference(piece, rail)
        for s in self.slats:
            for other in (self.ledger_l, self.ledger_r, self.mattress):
                yield no_interference(s, other)
            if self.CENTRE:
                yield no_interference(s, self.beam)
        if self.CENTRE:
            yield no_interference(self.beam, self.leg_head)
            yield no_interference(self.beam, self.leg_foot)


__main_part__ = SlatBed
