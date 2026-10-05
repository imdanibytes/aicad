"""A pair of sawhorses from 2x4 pine, about 700mm high, for cutting sheets of plywood on in a driveway: an
on-edge beam on four legs that splay across and along it, a rail housed between each pair of legs, and a leg
pair bolted through the beam. Each horse is one `Horse`; `SawhorsePair` stands two of them side by side.

    uv run aicad build parts/sawhorse.py --root <this project>

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or
fold under me."):
- purpose: a pair of sawhorses to cut sheets of plywood on, outdoors (given);
- what they hold: a person's weight leaning on a board across them: 100kg, times 1.5 for a shove, 1.5kN, all of
  it on one horse's beam at mid-span or at its end (assumed; `LEAN`), and a sheet of plywood, 25kg or so;
- plain or fancy: plain, a workshop horse (assumed);
- deck height: about 700mm, the beam's top above the feet (given: 700mm; measured below);
- stock: ordinary 2x4 timber, pine, 38 x 89mm planed section (given: 2x4; the actual size assumed, as sold);
- one horse: a 1000mm beam (assumed), 15deg across and 8deg along (assumed), a pair 1200mm apart, centre to
  centre (assumed, so a 2440mm sheet overhangs 620mm each end);
- constraints: must not wobble: a stance across of 0.6 of the height or more (assumed) and the feet near the
  beam's ends; must not fold: nothing hinged, every joint fixed (given);
- made with: a handsaw or circular saw, a chisel, a drill and a spanner (assumed); weatherproof glue (D3 PVA) and
  galvanised or stainless fixings for the weather (assumed); process `none`, material pine.

Options (`aicad compare --option "chosen parts/sawhorse.py:Horse" --option "across_only options/across_only.py"
--option "flat_beam parts/sawhorse.py:Horse -o beam_w=89mm -o beam_h=38mm -o bolt_rise=19mm -o top_drop=5mm"`,
written to out/compare/compare.md):
- chosen: the beam on edge (38 wide, 89 high), four legs splayed 15deg across and 8deg along, each with a bird's
  mouth round the beam's lower corner, a rail housed between each pair, two M8 bolts through each leg pair and the
  beam: 1000 x 428 x 700mm, 7.72kg a horse, 25 of 25 checks;
- across only (`options/across_only.py`): the legs splay across only, a plain A-frame at each end, their
  faces square along the beam: 1000 x 428 x 700mm, 7.67kg, 25 of 25 checks. aicad's numbers cannot tell it from the
  chosen one; chosen because the legs' splay along the beam makes a trapezoid of each side, so the beam cannot rack
  lengthwise on a pair of bolts, which a plain A-frame leaves to the bolts alone (aicad has no racking check: a
  judgement, said so in the answer);
- flat beam (the beam laid flat, 89 wide and 38 high): 1000 x 506 x 700mm, 8.29kg, and three checks fail: the
  beam bends at 11.7MPa against the chosen one's 5.1MPa (limit 6.9MPa), and the bolts do not fit the stack
  (the compare sheet names each). Rejected: weaker, heavier, wider;
- ready-made sawhorse brackets (bought-in steel) and folding legs on hinges: not modelled. The user said "from
  ordinary 2x4 timber" and "not fold", which rules both out.

The load, and the joints it decides:
- the board across the horses rests on each beam's top (`deck`, load down); the beam rests on its four legs'
  ledges (the beam's `underside`, load up), through the legs to the floor (each leg's `foot`, load up). Nothing
  hangs: the beam's weight and the load press the beam onto the ledges, so the load is carried by the wood in
  bearing, and the bolts only hold the joint together and carry the sideways push;
- the legs lean out at their feet, so the A-frame's feet want to spread. A rail housed in each pair (a dado, one
  third of a leg deep, and glued and screwed) ties them low, and the bird's mouth takes the spreading at the top;
- each leg's bird's mouth is `wood.rebate(leg, beam)`: the beam's lower corner housed in the leg's upper inside
  edge, a ledge under the beam's underside `ledge` wide, and a heel against the beam's side. The kit reads a
  leg's thickness from its bounding box, so a splayed leg is read too thick: the depth limit (a rebate at most
  two thirds of the leg's 38mm) is checked in `checks()` from the model's own numbers instead;
- each rail's housing is `wood.dado(leg, rail)`, the rail's end 12mm into the leg's inner face, at its deepest
  17mm (a leg's thickness is 39mm cut square across the splay).

Orientation: the beam is on edge, its 89mm height vertical, because the beam bends under the lean and a 2x4's
stiff direction is its 89mm one (flat it bends at 11.7MPa against 5.1MPa on edge, see above). The legs are 2x4s
with their 89mm face along the beam, so a leg bends least along the beam, the way the horse is pushed.

Bill of materials, per horse (the pair doubles it; about 8.9m of 2x4, four 2.4m lengths):
- 1 x 2x4 beam, 1000mm, planed 38 x 89mm, pine;
- 4 x 2x4 legs, each about 735mm long before its ends are cut square to the floor and the beam (675mm high),
  pine; the ends are compound: 15deg across and 8deg along, so the foot lies flat on the floor;
- 2 x 2x4 rails, 250mm, laid flat (38mm thick), pine, housed in the legs;
- 4 x M8 x 100 hex bolts, 8 x 24mm (M8, large) washers and 4 nuts, galvanised or A2 stainless: two per leg
  pair, through leg, beam and leg; the washers sit in a flat spot-face cut in each leg (a 25mm round, square to
  the bolt) because the leg's face leans 15deg (the catalog has no M8: its own `Bolt` here, holes ISO 273 medium,
  9mm; the washer and bolt sizes are the maker's);
- 8 x 5 x 70mm countersunk wood screws, A2 stainless or galvanised: two through each leg into a rail's end, driven
  horizontally (a countersunk head seats itself in the leg's leaning face; the countersink is not modelled);
- exterior (D3) PVA for the rail housings;
- the screw holes are modelled as holes (a 5.5mm clearance hole in the leg, a 3.5mm pilot, 70% of the screw,
  in the rail's end grain), the bolts as 9mm holes through all three pieces; the screws and bolts themselves are not
  parts.

Wood: the grain runs along every piece. The rails' end grain is glued and screwed in a housing, so it is held by
the housing and the screws, not the glue alone. Wood movement, the weather and glue are not modelled; the pair is
for outdoor use: coat it, and keep the feet off wet ground.

What aicad does not check here: the structure's racking and its strength (the checks below are hand calculations
from the model's numbers: a beam's bending stress, a ledge's bearing), and the timber's grade. The pine's allowable
stresses are a typical No.2 spruce-pine-fir's, not a standard to design to: check your timber."""
import math
from itertools import product
from types import SimpleNamespace

from aicad import (Angle, Assembly, Bolt, Box, Datum, Extrude, Length, Loft, Part, Sketch, check, clearance, deg, gap,
                   mm, no_interference)
from aicad.kits import wood

T = 38 * mm  # a 2x4's actual section
W = 89 * mm
M8 = Bolt(name="M8", d=8 * mm, head_d=13 * mm, head_h=5.3 * mm, nut_af=13 * mm, nut_h=6.8 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})
SCREW = Bolt(name="5x70", d=5 * mm, head_d=10 * mm, head_h=4 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})
BOLT_PITCH = 50 * mm  # the two bolts of a leg pair, along the beam
SCREW_PITCH = 44 * mm
WASHER = 24 * mm
PILOT = 0.7 * SCREW.d
LEAN = 1.5  # kN: a 100kg person leaning on the board, times 1.5 for a shove (assumed); all of it on one horse
BENDING = 6.9  # MPa allowed in bending for No.2 spruce-pine-fir, 1000psi (typical; check your timber)
CROSS_GRAIN = 2.0  # MPa allowed in compression across the grain, under the beam's ledge (typical)
DECK = 700 * mm  # the height the user gave: about 700mm
BOLT_LENGTH = 100 * mm  # a standard M8 x 100 hex bolt, with a 24mm washer under head and nut


def tan(a):
    return math.tan(math.radians(a / deg))


def cos(a):
    return math.cos(math.radians(a / deg))


def bore(part, name, d, x, y_from, z, depth, out):
    """A round cut along y, from y_from inward (out is +1 when y_from lies on the +y side)."""
    frame = part.add(name + "_at", Datum.frame(at=(x, y_from, z), normal="+y" if out > 0 else "-y"))
    return part.add(name, Extrude(Sketch.circle(d / 2).on(frame), depth, cut=True))


class Beam(Part):
    process = "none"
    material = "pine"
    length: Length = 1000 * mm
    width: Length = 38 * mm   # across the horse (on edge)
    height: Length = 89 * mm
    bolt_x: Length = 335 * mm  # the bolt pairs' centre from the middle
    bolt_z: Length = 32 * mm   # above the underside

    def build(self):
        self.board = Box(self.length, self.width, self.height)
        i = 0
        for sx in (1, -1):
            for dx in (-BOLT_PITCH / 2, BOLT_PITCH / 2):
                bore(self, f"bolt_{i}", clearance(M8), sx * self.bolt_x + dx, self.width / 2 + 3 * mm, self.bolt_z,
                     self.width + 6 * mm, 1)
                i += 1
        self.port("deck", self.board.top, load="down")
        self.port("underside", self.board.bottom, load="up")


class Leg(Part):
    process = "none"
    material = "pine"
    rise: Length = 680 * mm
    ox: Length = 50 * mm  # the top's centre from the foot's centre, along the beam
    oy: Length = 100 * mm  # and across it
    wx: Length = 89 * mm
    wy: Length = 39 * mm
    bolt_z: Length = 640 * mm
    screw_z: Length = 230 * mm

    def build(self):
        self.base = Datum.offset(self.origin, 0 * mm)
        self.topd = Datum.offset(self.origin, self.rise)
        self.body = Loft([Sketch.rect(self.wx, self.wy).on(self.base),
                          Sketch.rect(self.wx, self.wy).on(self.topd, offset=(self.ox, self.oy))])
        out = -1 if self.oy > 0 * mm else 1  # the outside face looks away from the beam

        def cx(z):
            return self.ox * (z / self.rise)

        def face(z):  # the outside face's y at height z
            return self.oy * (z / self.rise) + out * self.wy / 2

        k = 0
        for dx in (-BOLT_PITCH / 2, BOLT_PITCH / 2):
            x = cx(self.bolt_z) + dx
            bore(self, f"bolt_{k}", clearance(M8), x, face(self.bolt_z) + out * 3 * mm, self.bolt_z,
                 self.wy + 6 * mm, out)
            far = face(self.bolt_z - WASHER / 2) + out * 3 * mm
            floor = face(self.bolt_z + WASHER / 2) - out * 0.5 * mm
            bore(self, f"spot_{k}", WASHER + 1 * mm, x, far, self.bolt_z, abs(far - floor), out)
            k += 1
        k = 0
        for dx in (-SCREW_PITCH / 2, SCREW_PITCH / 2):
            bore(self, f"screw_{k}", clearance(SCREW), cx(self.screw_z) + dx, face(self.screw_z) + out * 3 * mm,
                 self.screw_z, self.wy + 6 * mm, out)
            k += 1
        self.port("foot", self.body.start, load="up")


class Rail(Part):
    process = "none"
    material = "pine"
    length: Length = 250 * mm

    def build(self):
        self.board = Box(W, self.length, T)  # flat: 38 thick, 89 along the beam
        k = 0
        for sy in (1, -1):
            for dx in (-SCREW_PITCH / 2, SCREW_PITCH / 2):
                bore(self, f"pilot_{k}", PILOT, dx, sy * (self.length / 2 + 3 * mm), T / 2, 48 * mm, sy)
                k += 1


class Horse(Assembly):
    height: Length = 700 * mm  # the deck: the beam's top, above the floor
    length: Length = 1000 * mm
    beam_w: Length = 38 * mm  # the beam's section: on edge, 38 wide and 89 high
    beam_h: Length = 89 * mm
    splay_across: Angle = 15 * deg  # the legs lean out across the horse
    splay_along: Angle = 8 * deg  # and out along it, toward the beam's ends
    ledge: Length = 8 * mm  # the bird's mouth's seat under the beam
    top_drop: Length = 25 * mm  # the legs' tops stop this far under the beam's top
    leg_x: Length = 330 * mm  # a leg pair's top, from the beam's middle
    rail_h: Length = 230 * mm  # the rail's middle above the floor
    housing: Length = 12 * mm  # how far the rail's end reaches into a leg
    bolt_rise: Length = 32 * mm  # the bolts above the beam's underside

    def geometry(self):
        """The numbers the legs, rails and checks share."""
        g = SimpleNamespace()
        g.ta, g.tl = tan(self.splay_across), tan(self.splay_along)
        g.wy, g.wx = T / cos(self.splay_across), W / cos(self.splay_along)  # a leg's section, cut square to the floor
        g.z_top = self.height - self.top_drop
        g.z_bb = self.height - self.beam_h
        g.z_bolt = g.z_bb + self.bolt_rise
        g.inner_top = self.beam_w / 2 - self.ledge - (g.z_top - g.z_bb) * g.ta  # a leg's inner face at its top
        g.yc_top = g.inner_top + g.wy / 2
        g.xc = lambda z: self.leg_x + (g.z_top - z) * g.tl  # the leg's middle along the beam at height z
        g.yc = lambda z: g.yc_top + (g.z_top - z) * g.ta  # and across it
        g.rail_len = 2 * (g.yc(self.rail_h) - g.wy / 2 + self.housing)
        return g

    def seat(self, leg):
        """The leg's bird's mouth: the beam rests on its ledge and against its heel."""
        return wood.rebate(leg, self.beam, reason="the leg's bird's mouth: the beam rests on its ledge, against its heel")

    def seat_cuts(self):
        """The cut each leg's bird's mouth makes in it (the kit's own name for it)."""
        return [self.seat_pp_leg_pp, self.seat_pm_leg_pm, self.seat_mp_leg_mp, self.seat_mm_leg_mm]

    def house(self, leg, rail):
        """The rail's end housed in the leg."""
        return wood.dado(leg, rail, reason="the rail is housed in the leg, glued and screwed")

    def build(self):
        g = self.geometry()
        self.beam = Beam(length=self.length, width=self.beam_w, height=self.beam_h, bolt_x=g.xc(g.z_bolt),
                         bolt_z=self.bolt_rise).at(0 * mm, 0 * mm, g.z_bb)
        legs = {}
        for sx, sy in product((1, -1), (1, -1)):
            name = f"leg_{'p' if sx > 0 else 'm'}{'p' if sy > 0 else 'm'}"
            leg = Leg(rise=g.z_top, ox=-sx * g.z_top * g.tl, oy=-sy * g.z_top * g.ta, wx=g.wx, wy=g.wy,
                      bolt_z=g.z_bolt, screw_z=self.rail_h).at(sx * g.xc(0 * mm), sy * g.yc(0 * mm), 0 * mm)
            setattr(self, name, leg)
            legs[(sx, sy)] = leg
        rails = {}
        for sx in (1, -1):
            rail = Rail(length=g.rail_len).at(sx * g.xc(self.rail_h), 0 * mm, self.rail_h - T / 2)
            setattr(self, f"rail_{'p' if sx > 0 else 'm'}", rail)
            rails[sx] = rail
        for (sx, sy), leg in legs.items():
            tag = f"{'p' if sx > 0 else 'm'}{'p' if sy > 0 else 'm'}"
            setattr(self, f"seat_{tag}", self.seat(leg))
            setattr(self, f"housing_{tag}", self.house(leg, rails[sx]))
        self.port("deck", self.beam.deck, load="down")

    def checks(self):
        g = self.geometry()
        legs = [self.leg_pp, self.leg_pm, self.leg_mp, self.leg_mm]
        for leg in legs:
            yield no_interference(self.beam, leg)
        for leg in (self.leg_pp, self.leg_pm):
            yield no_interference(self.rail_p, leg)
        for leg in (self.leg_mp, self.leg_mm):
            yield no_interference(self.rail_m, leg)
        for seat in self.seat_cuts():
            yield gap(self.beam.underside, seat.faces, at_most=0.1 * mm)  # the beam rests on every leg's ledge
        # the deck is 700mm (given) above the floor the feet stand on: the feet's bottoms lie on z = 0, so the nearest
        # distance from the deck to a foot is the slant from the deck's edge to the foot's inner edge
        aside = g.yc(0 * mm) - g.wy / 2 - self.beam_w / 2
        slant = math.hypot(DECK / mm, aside / mm) * mm
        yield gap(self.beam.deck, self.leg_pp.foot, at_least=slant - 5 * mm, at_most=slant + 5 * mm)
        # the lean: the worst of the load at mid-span between the ledges and at the beam's end beyond a leg
        # (kN.mm / mm3 = kN/mm2 = 1000 MPa)
        span = 2 * g.xc(g.z_bb)
        moment = LEAN * max(span / mm / 4, self.length / mm / 2 - g.xc(g.z_bb) / mm)
        stress = 1000 * moment / (self.beam_w / mm * (self.beam_h / mm) ** 2 / 6)
        yield check(f"the beam takes a 1.5kN lean at mid-span or at its end within {BENDING}MPa in bending "
                    f"(typical, SPF No.2): {stress:.1f}MPa", stress <= BENDING)
        bearing = 1000 * LEAN / 4 / (self.ledge / mm * g.wx / mm)
        yield check(f"each ledge takes a quarter of the lean within {CROSS_GRAIN}MPa across the grain (typical): "
                    f"{bearing:.2f}MPa", bearing <= CROSS_GRAIN)
        yield check("the heel above the bird's mouth is 12mm or more at the leg's top, so it does not split "
                    "(typical)", g.inner_top + g.wy - self.beam_w / 2 >= 12 * mm)
        yield check("the bird's mouth is at most 2/3 of the leg's thickness deep at the leg's top (a rebate's limit; "
                    "the kit reads a splayed leg's bounding box, not its 38mm)",
                    self.beam_w / 2 - g.inner_top <= 2 / 3 * g.wy)
        yield check("a rail's housing, at its deepest, is at most half the leg's thickness (a dado's limit)",
                    self.housing + T / 2 * g.ta <= g.wy / 2)
        yield check("each bolt is 4 diameters or more from the leg's top and from the beam's underside, the "
                    "loaded edges (timber bolts, typical)",
                    min(g.z_top - g.z_bolt, self.bolt_rise) >= 4 * M8.d)
        clamp = 2 * (g.yc(g.z_bolt) + g.wy / 2)  # outside face to outside face across the pair, at the bolt
        need = clamp + 2 * 2 * mm + M8.nut_h + 2.5 * mm  # two 2mm washers, the nut, two threads past it
        yield check(f"an M8 x 100 bolt clamps the pair: it is long enough ({need / mm:.1f}mm with its washers "
                    f"and nut) and not more than 10mm too long", need <= BOLT_LENGTH <= need + 10 * mm)
        stance = 2 * g.yc(0 * mm) + g.wy  # across, outside to outside
        yield check(f"the feet stand 0.6 of the height or more apart across, so a push to the side must tip it "
                    f"17deg or more (assumed): {stance / mm:.0f}mm", stance >= 0.6 * self.height)
        foot_end = g.xc(0 * mm) + g.wx / 2
        yield check("the feet stand within 50mm of the beam's ends along it, so a lean at the end does not tip "
                    "it (assumed)", self.length / 2 - foot_end <= 50 * mm)


class SawhorsePair(Assembly):
    spacing: Length = 1200 * mm

    def build(self):
        self.horse_a = Horse().at(0 * mm, -self.spacing / 2, 0 * mm)
        self.horse_b = Horse().at(0 * mm, self.spacing / 2, 0 * mm)

    def checks(self):
        yield no_interference(self.horse_a, self.horse_b)


__main_part__ = SawhorsePair
