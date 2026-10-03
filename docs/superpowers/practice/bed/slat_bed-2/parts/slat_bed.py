"""A queen-size slat bed in solid oak: four turned posts, a tall headboard, a low footboard, flat slats on ledgers
over a centre beam, bolted together so it comes apart.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a bed frame for one 60 x 80in foam mattress, about 10in thick (given); no box spring (given);
- what it carries: two sleepers and a mattress, taken as 1kPa over the whole mattress, about 320kg (assumed, generous);
- plain or fancy: "old-fashioned" (given): four turned posts (given), turned spindles in the head and foot (assumed:
  the usual old-fashioned infill; a solid panel is the other, see Options);
- style sizes: headboard taller than the footboard (given): posts 56.7in and 35.4in (assumed); mattress top 21.9in
  (556mm) off the floor, the usual 22in (assumed); 10mm of play round the mattress (assumed);
- must come apart (given): it will not go through a door in one piece; knock-down with bed bolts (assumed: the
  conventional way);
- must not creak or sag in the middle (given): a centre beam on two legs, slats screwed down, every joint cut and glued
  or bolted (assumed: the conventional answer to both);
- "build it the way it is normally built" (given): so mortise-and-tenon posts, bed bolts with barrel nuts, ledger
  strips, 1 x 4in slats, a centre beam: no brackets, no pocket screws;
- process and material: furniture, so process none; solid oak for every wooden piece (given: "solid oak"; the
  project default); steel hardware; the foam mattress is a bought-in context part (foam, 0.05g/cm3, assumed);
- tools: a woodworker's: table saw, router, lathe for the posts and spindles, drill press (assumed);
- fixings: 3/8in bed bolts with barrel (cross-dowel) nuts at the rails; glue and screws elsewhere (assumed).

Options considered:
1. How the side rails join the posts. (a) A tenon in a mortise with a 3/8in bed bolt through the post into a
   barrel nut in the rail (chosen): the tenon locates and carries the weight, the bolt pulls the joint tight, it
   dismantles with a wrench and is the joint a traditional oak bed has. (b) Steel hook-and-plate rail fasteners,
   mortised into the rail end and the post: quicker, nothing to see, but the hooks wear and creak, and they cannot
   resist racking like a tenon; kept as the fallback for a user with no mortising. (c) Glued tenons: stiffest, but it
   cannot come apart: refused by the brief.
2. What the head and foot are filled with. (a) Twelve turned spindles with round tenons in drilled rails (chosen):
   every piece is narrow, so the wood's seasonal movement (a flatsawn board moves about 2% of its width) is a few
   millimetres a spindle and nothing splits. (b) A frame-and-panel: a solid panel 1.5m wide with the grain upright
   would move about 30mm across the room it is given, so it needs two or three boards in separate grooves, more
   joints and more risk; refused.
3. What carries the slats. (a) A ledger along each side rail and a centre beam on two legs (chosen). (b) Ledgers only,
   the slats spanning the full 1544mm: modelled as options/slat_bed_no_beam.py and compared:
   `aicad compare parts/slat_bed.py --option "no_beam options/slat_bed_no_beam.py"`. Result: with the beam
   every one of 190 checks passes (a slat sags 1.0mm over its 753mm span under 1kPa, the beam 0.1mm); without it 169
   of 170 pass and the one that fails is the slat, which sags 16.2mm over 1506mm, ten times the 1.7mm per metre limit;
   the beam, its two cleats and two legs add 6.1kg (144.4kg against 138.3kg with the mattress) and five parts. The
   beam is what keeps the middle from sagging, as the user asked, so it is chosen.

Pieces (a cutting list; all oak unless said, all process none):
- 2 head posts (turned, 1440mm, 90mm square blocks) and 2 foot posts (turned, 900mm);
- head lower rail and top rail, foot lower rail and top rail: 45mm thick, tenoned into the posts, glued: the head
  unit and the foot unit are each glued up from two posts, two rails and 12 spindles (assumed: the conventional way;
  each unit is one piece 1.72m wide that goes through a door on edge, see `checks()`);
- 24 turned spindles (12 head, 12 foot), 32mm across, round 16mm tenons 20mm into drilled holes, glued;
- 2 side rails, 45 x 140mm, 2052mm between the posts, tenoned into them and bolted: the only joints that come apart;
- 2 ledgers, 38mm square, glued and screwed to the side rails' inside faces, the slats' seat;
- 14 slats, 19 x 89 x 1540mm, 59mm apart, each screwed to the beam at its middle (one screw, pilot drilled);
- 1 centre beam, 38 x 89mm on edge, 2052mm, its ends on 2 cleats (63 x 38 x 38mm, glued and screwed to the head and
  foot lower rails) and its middle on 2 legs 51mm square, which reach the floor (the beam is screwed down to the legs);
- the mattress (foam, context only); 4 bed bolts and 4 barrel nuts (steel).
Bill of materials, bought in and not modelled: 4 x 3/8in x 5in bed bolts with 4 x 3/8in barrel (cross-dowel) nuts
and 4 oak plugs for the heads' recesses; 14 x #8 x 1-1/4in wood screws for the slats; about 24 x #8 x 2in wood
screws for ledgers, cleats and legs; PVA glue; four felt pads under the posts' feet (aicad has no wood screw or
glide in its catalog: the holes for the screws are not modelled, the bed-bolt holes are, from a `Bolt` with the
bolt's own numbers).

Geometry. x runs across the bed, y from the head (-y) to the foot (+y), z up; the floor is z = 0. The mattress sits
on the slats, centred on x = y = 0, its top 556mm up. The side rails' inside faces are 1544mm apart and the head
and foot units' inside faces 2052mm: 10mm of play each side of a 1524 x 2032mm mattress. The posts' inside faces
are flush with the rails' inside faces, so the posts stand out of the mattress's way; each rail is therefore not
centred in its post, and the mortise for it is 13mm from the post's inside face. The side rails (z 245 to 385)
join the posts above the head and foot lower rails (z 122 to 242) so the two mortises in one post, which cross, are
in different heights and never meet.

Joints, from the making-joints skill: the kit has no mortise and tenon, so it is written out as the skill allows,
`meeting(post, rail)` and `Cut(post, by=meeting)`: the rail carries a tenon (19mm thick, 35mm long, 100mm tall; a
bed bolt goes through it, so it is 3/4in, thicker than the third a plain tenon gets), the post is cut where the
tenon is. The spindles' holes are drilled with a `Tool` (a close fit, 1.5mm deeper than the tenon for the glue).
The 3/8in bed bolt goes through a recess in the post's back face (an oak plug fills it), the post and the tenon,
into a barrel nut set across the rail 40mm in from its shoulder. The ledgers, cleats and beam are `wood.butt` with
reasons: they are long-grain faces glued and screwed together, not corners.

Loads. The floor holds up the four feet and the two legs (`load="up"` on the feet's flat bottoms); the slats'
tops carry the mattress (`"down"`) and their undersides rest on the ledgers and the beam (`"up"`); the ledgers',
beam's, cleats' and legs' tops carry what rests on them (`"down"`). No port hangs on a wall.

Sizes the user gave, measured (see the report): the mattress is 1524 x 2032 x 254mm; the headboard's posts are
taller than the footboard's.

Departures from a skill's convention, and why: making-joints has no kit call for a mortise and tenon or a bed
bolt, so both are written out with `Cut` and a `Tool`; its Check on bottoms, shelves, backs, lids and rails does not
apply (the bed has none). The mattress is a context part the user owns, not a piece to make. aicad has no sag
check, so each member's sag is a check() with a plain beam formula (5wL^4/384EI, oak at 12GPa, typical) and the
skill's acceptable sag of 1.7mm per metre; the load of 1kPa is mine."""
from itertools import product
from math import sqrt

from aicad import (
    Assembly, Bolt, Box, Cut, Cylinder, Datum, Length, Part, Revolve, Sketch, Tool, check, clearance, deg, fit, gap, meeting,
    mm, no_interference,
)
from aicad.kits import wood

IN = 25.4 * mm

# ---- the user's sizes (given): a 60 x 80in mattress, 10in thick ----
MATT_W, MATT_L, MATT_T = 60 * IN, 80 * IN, 10 * IN

# ---- the frame's sizes (assumed, conventional) ----
PLAY = 10 * mm  # mattress to the frame, each side
W_IN = MATT_W + 2 * PLAY  # between the side rails' inside faces
L_IN = MATT_L + 2 * PLAY  # between the head and foot units' inside faces
POST = 90 * mm  # the posts' square blocks, 3.5in
RAIL_T = 45 * mm  # every rail's thickness, 1.75in
TENON_L, TENON_T = 35 * mm, 19 * mm  # 3/4in thick (a bed bolt goes through it), 35mm into a 90mm post

SIDE_Z, SIDE_H, SIDE_TENON_H = 245 * mm, 140 * mm, 100 * mm  # side rails: 5.5in, bottom 245mm off the floor
LEDGER = 38 * mm  # the ledger's square section, glued and screwed to the side rail's inside face
SLAT_Z = SIDE_Z + LEDGER  # the ledgers' and the beam's top: the slats lie on it
SLAT_W, SLAT_T, SLAT_N, SLAT_PITCH = 89 * mm, 19 * mm, 14, 148 * mm  # 1 x 4in oak slats, 59mm apart
SLAT_L = W_IN - 4 * mm
SLAT_TOP = SLAT_Z + SLAT_T
BEAM_T, BEAM_H = 38 * mm, 89 * mm  # the centre beam, on edge: 1.5 x 3.5in
LEG = 51 * mm  # its two legs, 2in square
CLEAT_H = 38 * mm

LOW_Z, LOW_H, LOW_TENON_H = 122 * mm, 120 * mm, 100 * mm  # the head's and foot's lower rails
HEAD_UP_Z, HEAD_UP_H, HEAD_UP_TENON = 1230 * mm, 100 * mm, 70 * mm  # the headboard's top rail
FOOT_UP_Z, FOOT_UP_H, FOOT_UP_TENON = 700 * mm, 100 * mm, 70 * mm  # the footboard's top rail
HEAD_POST, FOOT_POST = 1440 * mm, 900 * mm  # post heights: 56.7in and 35.4in
BLOCK_Z, BLOCK_H = 100 * mm, 300 * mm  # the lower square block: lower rails, side rails
SPINDLES = 12
SPINDLE_TENON = 20 * mm
SPINDLE_R = 8 * mm  # the tenon's radius

# the bed bolt: 3/8in, 5in under its head, with a barrel (cross-dowel) nut in the side rail
BED_BOLT = Bolt(name="3/8in bed bolt", d=9.5 * mm, head_d=20 * mm, head_h=4 * mm, nut_af=15 * mm, nut_h=24 * mm,
                clearances={"close": 9.8 * mm, "normal": 10.3 * mm, "loose": 11 * mm})
BOLT_L = 127 * mm
SEAT_DEPTH = 14 * mm  # the head's recess in the post's outside face
NUT_AT = 40 * mm  # the barrel nut's axis, from the rail's shoulder
BOLT_Z = SIDE_Z + SIDE_H / 2


E_OAK = 12000.0  # N/mm2 (assumed: oak's modulus of elasticity, typical 11 to 12 GPa)
LOAD = 1.0e-3  # N/mm2: 1kPa over the mattress, two sleepers and a mattress, generous (assumed)
SAG_PER_M = 1.7  # mm per metre of span, acceptable sag (making-joints numbers, typical)


def sag(w, span, width, depth):
    """Mid-span deflection (a Length) of a simply supported board under a uniform load of w N/mm (plain numbers in mm)."""
    w, span, width, depth = w, span / mm, width / mm, depth / mm
    return 5 * w * span**4 / (384 * E_OAK * width * depth**3 / 12) * mm


def ball(sk, r, top, radius=32.0):
    """The turned ball finial: from a neck of radius r up to the axis at top (plain mm)."""
    zc = top - radius
    sk = sk.line_to((r * mm, (zc - sqrt(radius**2 - r**2)) * mm))
    return sk.arc_to((0 * mm, top * mm), center=(0 * mm, zc * mm))


def bead(sk, r, z, half=18.0, swell=7.0):
    """A bead on a turning of radius r at height z: out and back in (plain mm)."""
    return sk.line_to((r * mm, (z - half) * mm)).arc_to((r * mm, (z + half) * mm), through=((r + swell) * mm, z * mm))


class Post(Part):
    """A turned post with square blocks where the rails join, standing on its foot at z = 0."""

    height: Length = HEAD_POST
    block_z: Length = HEAD_UP_Z - 40 * mm  # the upper block's bottom
    block_h: Length = 160 * mm

    def build(self):
        h, u0 = self.height / mm, self.block_z / mm
        u1 = u0 + self.block_h / mm
        sk = Sketch.path(start=(0 * mm, 0 * mm)).line_to((24 * mm, 0 * mm), key="base")
        sk = sk.arc_to((28 * mm, 50 * mm), through=(31 * mm, 22 * mm))
        sk = bead(sk, 28, 430)  # a ring above the lower block
        mid = (500 + u0 - 90) / 2
        sk = sk.line_to((28 * mm, 500 * mm)).arc_to((28 * mm, (u0 - 90) * mm), through=(36 * mm, mid * mm))
        sk = bead(sk, 28, u0 - 30)  # and one under the upper block
        sk = sk.line_to((28 * mm, u1 * mm)).line_to((22 * mm, (u1 + 6) * mm))
        sk = ball(sk, 22, h).close()
        self.axis = Datum.axial("+z")
        self.turned = Revolve(sk.on(self.axis))
        self.lower = Box(POST, POST, BLOCK_H).at(0 * mm, 0 * mm, BLOCK_Z)
        self.upper = Box(POST, POST, self.block_h).at(0 * mm, 0 * mm, self.block_z)
        self.port("floor", self.turned.side["base"], load="up")  # the floor holds the post up


class Rail(Part):
    """A rail along x, RAIL_T thick, `length` between its shoulders, with a tenon at each end."""

    length: Length = W_IN
    height: Length = LOW_H
    tenon_h: Length = LOW_TENON_H
    INNER = ""  # which face (front -y or back +y, in the rail's own axes) is the inside, if it is ported

    def build(self):
        self.board = Box(self.length, RAIL_T, self.height)
        self.tenon = Box(self.length + 2 * TENON_L, TENON_T, self.tenon_h).at(0 * mm, 0 * mm, (self.height - self.tenon_h) / 2)
        if self.INNER == "front":  # the face toward the mattress, for a gap() to it (a rail turned to face -x or +y)
            self.port("inner", self.board.front)
        elif self.INNER == "back":
            self.port("inner", self.board.back)


class SideRail(Rail):
    """A side rail: modelled along x, turned to run along y with its front (-y) face toward the mattress."""

    length: Length = L_IN
    height: Length = SIDE_H
    tenon_h: Length = SIDE_TENON_H
    INNER = "front"


class LowerRail(Rail):
    """A head or foot lower rail: the beam's end meets its back (+y) face, turned toward the bed at the foot."""

    INNER = "back"


class Spindle(Part):
    """A turned spindle with a 16mm round tenon at each end, standing on its lower tenon."""

    length: Length = 900 * mm

    def build(self):
        top = self.length / mm
        t = SPINDLE_TENON / mm
        sk = Sketch.path(start=(0 * mm, 0 * mm)).line_to((8 * mm, 0 * mm)).line_to((8 * mm, t * mm))
        sk = sk.line_to((13 * mm, t * mm)).line_to((13 * mm, (t + 28) * mm))
        sk = bead(sk, 13, t + 58, half=14, swell=4)
        sk = sk.line_to((13 * mm, (top / 2 - 110) * mm), key="shaft").arc_to((13 * mm, (top / 2 + 110) * mm), through=(16.5 * mm, top / 2 * mm))
        sk = bead(sk, 13, top - t - 58, half=14, swell=4)
        sk = sk.line_to((13 * mm, (top - t) * mm)).line_to((8 * mm, (top - t) * mm)).line_to((8 * mm, top * mm))
        sk = sk.close()
        self.axis = Datum.axial("+z")
        self.turned = Revolve(sk.on(self.axis))


class GaugeSpindle(Spindle):
    """The spindle a gap() measures the mattress's clearance to: its shaft is ported."""

    def build(self):
        super().build()
        self.port("shaft", self.turned.side["shaft"])


class Drill(Tool):
    """The twelve holes a row of spindles' round tenons go in: a 16mm tenon and the project's close fit. Its z = 0
    is the rail's face the holes open through; x runs along the rail. `sign` +1mm drills down into a face that
    points up (the lower rail's top), -1mm up into one that points down (the top rail's underside). The holes
    stand 2mm out of the face and are joined by a thin bar out in the air, so the tool is one solid."""

    sign: Length = 1 * mm

    def build(self):
        s = 1 if self.sign > 0 * mm else -1
        pitch = W_IN / (SPINDLES + 1)
        xs = [-W_IN / 2 + pitch * (i + 1) for i in range(SPINDLES)]
        relief = 1.5 * mm  # drilled deeper than the tenon, so the glue has somewhere to go
        depth = SPINDLE_TENON + relief + 2 * mm
        base = -(SPINDLE_TENON + relief) if s > 0 else -2 * mm
        self.bar = Box(W_IN, 4 * mm, 2 * mm).at(0 * mm, 0 * mm, 1 * mm if s > 0 else -3 * mm)
        self.holes = Cylinder(fit(2 * SPINDLE_R, "close") / 2, depth).at_each([(x, 0 * mm, base) for x in xs])


class Ledger(Part):
    length: Length = L_IN

    def build(self):
        self.strip = Box(LEDGER, self.length, LEDGER)
        self.port("seat", self.strip.top, load="down")  # the slats rest on it


class Slat(Part):
    def build(self):
        self.board = Box(SLAT_L, SLAT_W, SLAT_T)
        self.port("top", self.board.top, load="down")  # the mattress rests on it
        self.port("underside", self.board.bottom, load="up")  # it lies on the ledgers and the beam


class Beam(Part):
    length: Length = L_IN

    def build(self):
        self.board = Box(BEAM_T, self.length, BEAM_H)  # on edge
        self.port("top", self.board.top, load="down")  # the slats rest on it
        self.port("head_end", self.board.front)  # n -y
        self.port("foot_end", self.board.back)  # n +y


class Leg(Part):
    height: Length = 100 * mm

    def build(self):
        self.stile = Box(LEG, LEG, self.height)
        self.port("floor", self.stile.bottom, load="up")
        self.port("seat", self.stile.top, load="down")  # the beam rests on it


class Cleat(Part):
    """A block under a beam's end, screwed to the head's or foot's lower rail."""

    def build(self):
        self.block = Box(63 * mm, 38 * mm, CLEAT_H)
        self.port("seat", self.block.top, load="down")


class Mattress(Part):
    """The user's 60 x 80in foam mattress, 10in thick: a bought-in context part."""

    process = "none"
    material = "foam"

    def build(self):
        self.foam = Box(MATT_W, MATT_L, MATT_T)
        self.port("left", self.foam.left)
        self.port("right", self.foam.right)
        self.port("head", self.foam.front)  # -y
        self.port("foot", self.foam.back)  # +y


class BedBolt(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.head = Cylinder(BED_BOLT.head_d / 2, BED_BOLT.head_h).at(0 * mm, 0 * mm, -BED_BOLT.head_h)
        self.shank = Cylinder(BED_BOLT.d / 2, BOLT_L)


class BarrelNut(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.barrel = Cylinder(BED_BOLT.nut_af / 2, BED_BOLT.nut_h)


class BoltHole(Tool):
    """What a bed bolt and its barrel nut cut: a recess for the head, the shank's hole and the nut's cross hole.
    Its z runs along the bolt from the head's seat; the nut's hole runs along +x (or -x, hand = -1) from just
    past the bolt's axis out through the rail's outside face."""

    hand: Length = 1 * mm  # sign only: +1mm or -1mm

    def build(self):
        s = 1 if self.hand > 0 * mm else -1
        allow = clearance(BED_BOLT) - BED_BOLT.d  # the hole's allowance over the bolt
        self.recess = Cylinder(BED_BOLT.head_d / 2 + allow, SEAT_DEPTH + 4 * mm).at(0 * mm, 0 * mm, -SEAT_DEPTH - 4 * mm)
        self.shank = Cylinder(clearance(BED_BOLT) / 2, BOLT_L + 3 * mm)
        back = BED_BOLT.nut_h / 2 + 2 * mm  # the hole starts a little behind the nut's inner end
        self.cross_plane = Datum.frame(at=(-s * back, 0 * mm, POST - SEAT_DEPTH + NUT_AT), normal="+x" if s > 0 else "-x")
        self.cross = Cylinder(BED_BOLT.nut_af / 2 + allow, back + RAIL_T / 2 + 4 * mm).on(self.cross_plane)


class SlatBed(Assembly):
    centre_beam = True  # a centre beam on two legs under the slats (False: the option compared in options/)

    def build(self):
        half_w, half_l = W_IN / 2, L_IN / 2
        post_x, post_y = half_w + POST / 2, half_l + POST / 2
        rail_x, rail_y = half_w + RAIL_T / 2, half_l + RAIL_T / 2

        # the four posts: head posts tall, foot posts short
        self.head_l = Post().at(-post_x, -post_y)
        self.head_r = Post().at(post_x, -post_y)
        self.foot_l = Post(height=FOOT_POST, block_z=FOOT_UP_Z - 40 * mm, block_h=140 * mm).at(-post_x, post_y)
        self.foot_r = Post(height=FOOT_POST, block_z=FOOT_UP_Z - 40 * mm, block_h=140 * mm).at(post_x, post_y)

        # the head unit and the foot unit: two rails and a row of spindles
        self.head_low = LowerRail().at(0 * mm, -rail_y, LOW_Z)
        self.head_top = Rail(height=HEAD_UP_H, tenon_h=HEAD_UP_TENON).at(0 * mm, -rail_y, HEAD_UP_Z)
        self.foot_low = LowerRail().at(0 * mm, rail_y, LOW_Z, turn=180 * deg)
        self.foot_top = Rail(height=FOOT_UP_H, tenon_h=FOOT_UP_TENON).at(0 * mm, rail_y, FOOT_UP_Z, turn=180 * deg)
        pitch = W_IN / (SPINDLES + 1)
        xs = [-half_w + pitch * (i + 1) for i in range(SPINDLES)]
        head_len = HEAD_UP_Z - (LOW_Z + LOW_H) + 2 * SPINDLE_TENON
        foot_len = FOOT_UP_Z - (LOW_Z + LOW_H) + 2 * SPINDLE_TENON
        z0 = LOW_Z + LOW_H - SPINDLE_TENON
        for i, x in enumerate(xs):  # the sixth of each row is the gauge
            kind = GaugeSpindle if i == 5 else Spindle
            self.add(f"head_spindle_{i}", kind(length=head_len).at(x, -rail_y, z0))
            self.add(f"foot_spindle_{i}", kind(length=foot_len).at(x, rail_y, z0))

        # the side rails, bolted to the posts
        self.side_l = SideRail().at(-rail_x, 0 * mm, SIDE_Z, turn=90 * deg)
        self.side_r = SideRail().at(rail_x, 0 * mm, SIDE_Z, turn=-90 * deg)

        # ledgers, beam, cleats, legs, slats, mattress
        self.ledger_l = Ledger().at(-(half_w - LEDGER / 2), 0 * mm, SIDE_Z)
        self.ledger_r = Ledger().at(half_w - LEDGER / 2, 0 * mm, SIDE_Z)
        if self.centre_beam:
            self.beam = Beam().at(0 * mm, 0 * mm, SLAT_Z - BEAM_H)
            self.cleat_head = Cleat().at(0 * mm, -half_l + CLEAT_H / 2, SLAT_Z - BEAM_H - CLEAT_H)
            self.cleat_foot = Cleat().at(0 * mm, half_l - CLEAT_H / 2, SLAT_Z - BEAM_H - CLEAT_H)
            self.legs = Leg(height=SLAT_Z - BEAM_H).at_each([(0 * mm, -half_l / 3), (0 * mm, half_l / 3)])
        ys = [(i - (SLAT_N - 1) / 2) * SLAT_PITCH for i in range(SLAT_N)]
        self.slats = Slat().at_each([(0 * mm, y, SLAT_Z) for y in ys])
        self.mattress = Mattress().at(0 * mm, 0 * mm, SLAT_TOP)

        # mortise and tenon: each rail's tenon is cut into the post it enters
        for post, rail, nm in [
            (self.head_l, self.head_low, "hll"), (self.head_r, self.head_low, "hrl"),
            (self.head_l, self.head_top, "hlt"), (self.head_r, self.head_top, "hrt"),
            (self.foot_l, self.foot_low, "fll"), (self.foot_r, self.foot_low, "frl"),
            (self.foot_l, self.foot_top, "flt"), (self.foot_r, self.foot_top, "frt"),
            (self.head_l, self.side_l, "hls"), (self.head_r, self.side_r, "hrs"),
            (self.foot_l, self.side_l, "fls"), (self.foot_r, self.side_r, "frs"),
        ]:
            m = meeting(post, rail)
            setattr(self, f"m_{nm}", m)
            setattr(self, f"mortise_{nm}", Cut(post, by=m))

        # the spindles' round tenons go in holes drilled in both rails
        low_top = LOW_Z + LOW_H
        self.drill_hl = Drill(sign=1 * mm).at(0 * mm, -rail_y, low_top)  # down from the lower rail's top
        self.drill_ht = Drill(sign=-1 * mm).at(0 * mm, -rail_y, HEAD_UP_Z)  # up from the top rail's underside
        self.drill_fl = Drill(sign=1 * mm).at(0 * mm, rail_y, low_top)
        self.drill_ft = Drill(sign=-1 * mm).at(0 * mm, rail_y, FOOT_UP_Z)
        self.holes_hl = Cut(self.head_low, by=self.drill_hl)
        self.holes_ht = Cut(self.head_top, by=self.drill_ht)
        self.holes_fl = Cut(self.foot_low, by=self.drill_fl)
        self.holes_ft = Cut(self.foot_top, by=self.drill_ft)

        # the four bed bolts
        for nm, sx, ny, post, rail in [
            ("hl", -1, 1, self.head_l, self.side_l), ("hr", 1, 1, self.head_r, self.side_r),
            ("fl", -1, -1, self.foot_l, self.side_l), ("fr", 1, -1, self.foot_r, self.side_r),
        ]:
            shoulder = -ny * half_l
            seat_y = shoulder - ny * (POST - SEAT_DEPTH)
            x = sx * rail_x
            normal = "+y" if ny > 0 else "-y"
            frame = Datum.frame(at=(x, seat_y, BOLT_Z), normal=normal)
            setattr(self, f"bolt_frame_{nm}", frame)
            hole = BoltHole(hand=(-sx * ny) * mm).on(frame)
            setattr(self, f"hole_{nm}", hole)
            setattr(self, f"bolt_{nm}", BedBolt().on(frame))
            setattr(self, f"cut_post_{nm}", Cut(post, by=hole))
            setattr(self, f"cut_rail_{nm}", Cut(rail, by=hole))
            nut_frame = Datum.frame(at=(x, shoulder + ny * NUT_AT, BOLT_Z), normal="+x" if sx > 0 else "-x")
            setattr(self, f"nut_frame_{nm}", nut_frame)
            setattr(self, f"nut_{nm}", BarrelNut().on(nut_frame, offset=(0 * mm, 0 * mm), lift=-BED_BOLT.nut_h / 2))

        # the plain joints: boards that touch and are glued and screwed (not cut)
        self.j_ledger_l = wood.butt(self.side_l, self.ledger_l, reason="the ledger is glued and screwed along the rail")
        self.j_ledger_r = wood.butt(self.side_r, self.ledger_r, reason="the ledger is glued and screwed along the rail")
        if self.centre_beam:
            self.j_cleat_h = wood.butt(self.head_low, self.cleat_head, reason="the cleat is glued and screwed to the rail")
            self.j_cleat_f = wood.butt(self.foot_low, self.cleat_foot, reason="the cleat is glued and screwed to the rail")
            self.j_beam_h = wood.butt(self.head_low, self.beam, reason="the beam's end butts the rail, resting on its cleat")
            self.j_beam_f = wood.butt(self.foot_low, self.beam, reason="the beam's end butts the rail, resting on its cleat")
            self.j_leg_0 = wood.butt(self.beam, self.legs[0], reason="the beam rests on the leg, screwed down through it")
            self.j_leg_1 = wood.butt(self.beam, self.legs[1], reason="the beam rests on the leg, screwed down through it")

    def checks(self):
        half_w = W_IN / 2
        # ---- the sizes the user gave, and the rules a bed has
        yield check("the headboard is taller than the footboard (given): posts " f"{HEAD_POST / mm:.0f}mm against {FOOT_POST / mm:.0f}mm",
                    HEAD_POST > FOOT_POST)
        yield check("the footboard's top is 300mm or more above the mattress top (typical, so it keeps the mattress in)",
                    FOOT_POST - SLAT_TOP - MATT_T >= 300 * mm)
        yield check("the mattress sits inside the side rails: their tops are above the slats' (typical: it cannot slide off)",
                    SIDE_Z + SIDE_H > SLAT_TOP)
        yield gap(self.mattress.left, self.side_l.inner, at_least=5 * mm, at_most=15 * mm,
                  name="the mattress clears the left rail by 5 to 15mm")
        yield gap(self.mattress.right, self.side_r.inner, at_least=5 * mm, at_most=15 * mm,
                  name="the mattress clears the right rail by 5 to 15mm")
        yield gap(self.mattress.head, self.head_spindle_5.shaft, at_least=5 * mm, name="the mattress clears the headboard")
        yield gap(self.mattress.foot, self.foot_spindle_5.shaft, at_least=5 * mm, name="the mattress clears the footboard")
        yield check("the head unit goes through a 30in (762mm) door on edge: 90mm thick, 1440mm tall, door 80in (assumed)",
                    POST <= 762 * mm and HEAD_POST <= 2032 * mm)

        # ---- no creak, no sag: slats, beam and rails against sag_limit (typical: 1.7mm per metre of span)
        w_slat = LOAD * SLAT_PITCH / mm  # N per mm of a slat's length
        span = (half_w - LEDGER / 2) if self.centre_beam else (W_IN - LEDGER)  # ledger centre to beam centre, or to ledger
        slat_sag = sag(w_slat, span, SLAT_W, SLAT_T)
        yield check(f"a slat sags {slat_sag / mm:.2f}mm over its {span / mm:.0f}mm span under 1kPa, at most 1.7mm per metre (typical)",
                    slat_sag <= SAG_PER_M * span / 1000)
        yield check("slats are 3in (76mm) or less apart, so the foam is held up (typical)", SLAT_PITCH - SLAT_W <= 76 * mm)
        yield check("a slat bears 25mm or more on a ledger (typical)", LEDGER - 2 * mm >= 25 * mm)
        rail_load = (0.375 * LOAD * span if self.centre_beam else 0.5 * LOAD * W_IN / 2) / mm
        rail_sag = sag(rail_load, L_IN, RAIL_T, SIDE_H)
        yield check(f"a side rail sags {rail_sag / mm:.2f}mm between the posts under 1kPa, at most 1.7mm per metre (typical)",
                    rail_sag <= SAG_PER_M * L_IN / 1000)
        if self.centre_beam:
            beam_span = L_IN / 3  # the cleats and the two legs divide it in three
            beam_sag = sag(1.25 * LOAD * span / mm, beam_span, BEAM_T, BEAM_H)
            yield check(f"the centre beam sags {beam_sag / mm:.2f}mm between its supports under 1kPa, at most 1.7mm per metre (typical)",
                        beam_sag <= SAG_PER_M * beam_span / 1000)
            yield gap(self.slats[7].underside, self.ledger_l.seat, at_most=0.1 * mm, name="a slat lies on the left ledger")
            yield gap(self.slats[7].underside, self.beam.top, at_most=0.1 * mm, name="a slat lies on the beam")
            yield gap(self.head_low.inner, self.beam.head_end, at_most=0.1 * mm, name="the beam's end meets the head rail")
            yield gap(self.foot_low.inner, self.beam.foot_end, at_most=0.1 * mm, name="the beam's end meets the foot rail")

        # ---- nothing passes through anything else
        posts = [self.head_l, self.head_r, self.foot_l, self.foot_r]
        rails = [self.head_low, self.head_top, self.foot_low, self.foot_top, self.side_l, self.side_r]
        for post, rail in product(posts, rails):
            yield no_interference(post, rail)
        for bolt in (self.bolt_hl, self.bolt_hr, self.bolt_fl, self.bolt_fr):
            for part in (*posts, self.side_l, self.side_r):
                yield no_interference(bolt, part)
        for nut in (self.nut_hl, self.nut_hr, self.nut_fl, self.nut_fr):
            yield no_interference(nut, self.side_l)
            yield no_interference(nut, self.side_r)
        for i in range(SPINDLES):
            for row, low, top in (("head", self.head_low, self.head_top), ("foot", self.foot_low, self.foot_top)):
                spindle = getattr(self, f"{row}_spindle_{i}")
                yield no_interference(spindle, low)
                yield no_interference(spindle, top)
        for part in (*posts, *rails, self.ledger_l, self.ledger_r):
            yield no_interference(self.mattress, part)
        for slat in self.slats.instances:
            yield no_interference(slat, self.side_l)
            yield no_interference(slat, self.side_r)
            yield no_interference(slat, self.mattress)
        if self.centre_beam:
            yield no_interference(self.beam, self.mattress)
            for slat in self.slats.instances:
                yield no_interference(slat, self.beam)


__main_part__ = SlatBed
