"""A pair of sawhorses from ordinary 2x4 pine, 700mm high, for cutting sheets of
plywood on a driveway.

Intake:
- purpose: a pair of sawhorses to cut plywood sheets on, outdoors on a
  driveway, with a hand or circular saw (given);
- what they carry: a person leaning on a board laid across the pair: assumed
  100kg, taken as 1500N at the middle of one beam (a 1.5 dynamic factor for
  sawing and leaning), plus a sheet of plywood (assumed);
- stability: they must not wobble or fold (given): so rigid, never hinged, four
  feet on a wide base, legs that lean across and along the beam (assumed);
- height: about 700mm, taken as exactly 700mm to the beam's top (given);
- timber: ordinary 2x4, sold as 38 x 89mm (assumed, the usual size); pine
  (given); joined with glue and carriage bolts, a maker's tools only: a saw
  that cuts compound angles, a drill, spanners (assumed);
- plain or fancy: plain, the pair identical (assumed); the sheets are
  1220mm wide, so the beams stand 1000mm apart (assumed); the beam 1000mm
  long (assumed); outdoors, so the pine is sealed with exterior paint or
  preservative (assumed, not modelled).

Options considered: (1) the trestle modelled here: a 2x4 beam on edge, two
pairs of legs that straddle it and lean both across it and along it (compound
angles), each leg's top notched over the beam's side and bearing on a seat
under it (a birdsmouth), an end rail across each pair; (2) "A" end frames that
lean across only (rake 0) with a long 2x4 stretcher between the rails
(`options/sawhorse_aframe.py`, kept out of parts/). Both are modelled and
compared: `aicad compare parts/sawhorse.py:Sawhorse --option "aframe
options/sawhorse_aframe.py:AFrame"` gives, for one sawhorse, (1) 1070 x 481 x
700mm, 8316g, 7 parts, and (2) 1000 x 477 x 700mm, 9648g, 8 parts, both with
every check passing and no lint; the differences are the stretcher (only in
2), the rake (8deg against 0deg) and so the leg lengths. Chosen: (1). It
is 1.3kg lighter and a part fewer, its feet spread 35mm past the beam's ends
along its length (a footprint of 1070mm against the beam's 1000mm) so it does
not fold or rock lengthways, and it has no loose stretcher to knock out;
(2) is simpler to saw (square cuts across the legs' width, no rake) but
needs the stretcher and its end-grain screws to keep the ends upright.

The load path: the board across the pair rests on the beam's top, the beam
bears on the legs' seats (the birdsmouths) and is held by a 10mm carriage
bolt through both legs of each end and the beam. Each leg pair is tied by a
rail lapped and bolted across the inner faces of the legs (two 8mm bolts a
leg), which stops the legs spreading under load. Beam, legs and rails are
glued where they touch.

Modelling: the legs are long blanks; the floor and the plane over the leg
tops are saw cuts (`Slab` tools), the beam's side and underside are the
birdsmouth (`Cut(leg, by=beam)`), written out because the wood kit's joints
are for boards that meet square (a compound-angle leg on a beam is none of
them), and each bolt is a `Hole` tool sized from a custom `Bolt` with
`clearance()`. A leg's 89mm width lies in the plane of its end frame; that
plane leans along the beam by `rake`, and the leg leans across by `splay`
inside it. The grain runs along every board; glue, grain and wood movement
are not modelled.

Bill of materials, for the pair (per sawhorse: 1 beam, 4 legs, 2 rails):
- 2 x 38 x 89mm pine beams, 1000mm long;
- 8 x 38 x 89mm pine legs, each about 710mm long on its edges, both ends
  sawn to the compound angles;
- 4 x 38 x 89mm pine rails, each about 370mm long, square cut;
- 4 x M10 x 200mm galvanised carriage bolts with washers and nuts (one through
  each end's legs and beam);
- 16 x M8 x 100mm galvanised carriage bolts with washers and nuts (two for
  each leg and its rail);
- exterior wood glue, and exterior paint or preservative.
"""
import math

from aicad import (Angle, Assembly, Bolt, Box, Cut, Cylinder, Datum, Length, Part, Tool, check, clearance, deg, gap,
                   mm, no_interference)

T, W = 38 * mm, 89 * mm  # an ordinary 2x4's actual section

M8 = Bolt(name="M8", d=8 * mm, head_d=13 * mm, head_h=5.3 * mm, nut_af=13 * mm, nut_h=6.8 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})
M10 = Bolt(name="M10", d=10 * mm, head_d=16 * mm, head_h=6.4 * mm, nut_af=17 * mm, nut_h=8.4 * mm,
           clearances={"close": 10.5 * mm, "normal": 11 * mm, "loose": 12 * mm})


class Beam(Part):
    process = "none"
    material = "pine"
    length: Length = 1000 * mm

    def build(self):
        self.board = Box(self.length, T, W)  # on edge: 38mm across, 89mm deep
        self.port("top", self.board.top, load="down")  # the board across the pair rests on it
        self.port("underside", self.board.bottom, load="up")  # it rests on the legs' seats


class Leg(Part):
    process = "none"
    material = "pine"
    length: Length = 800 * mm

    def build(self):
        self.board = Box(T, W, self.length)  # 38 thick along x, 89 wide along y, standing along z


class Rail(Part):
    process = "none"
    material = "pine"
    length: Length = 380 * mm

    def build(self):
        self.board = Box(self.length, W, T)  # flat against the legs' faces


class Slab(Tool):
    """A saw cut: the floor under the feet, a plane over the leg tops."""

    def build(self):
        self.block = Box(3000 * mm, 3000 * mm, 300 * mm)


class Hole(Tool):
    """A drilled hole for a bolt."""

    d: Length = 9 * mm
    length: Length = 100 * mm

    def build(self):
        self.drill = Cylinder(self.d / 2, self.length)


def unit(v):
    m = math.sqrt(sum(c * c for c in v))
    return tuple(c / m for c in v)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def add(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def at(p):
    return tuple(c * mm for c in p)


class Sawhorse(Assembly):
    height: Length = 700 * mm  # to the beam's top
    length: Length = 1000 * mm  # the beam
    splay: Angle = 13 * deg  # the legs lean out across the beam
    rake: Angle = 8 * deg  # and along it
    seat_y: Length = 52 * mm  # where a leg's axis meets the beam's underside, from the beam's middle
    rail_z: Length = 220 * mm  # the rails' middle above the floor
    person: float = 1500.0  # the point load at the beam's middle, newtons (100kg, x1.5)

    def build(self):
        H, zs = self.height / mm, (self.height - W) / mm
        g, b = self.rake / deg * math.pi / 180, self.splay / deg * math.pi / 180
        end_x = self.length / mm / 2 - 70  # the legs' axes at the seat, from the beam's middle
        self.beam = Beam(length=self.length).at(0 * mm, 0 * mm, zs * mm)
        self.floor = Slab().at(0 * mm, 0 * mm, -300 * mm)
        self.cap = Slab().at(0 * mm, 0 * mm, (H - 20) * mm)  # the legs stop 20mm under the beam's top
        legs, rails, holes = [], [], []
        feet = []
        for e, sx in enumerate((1, -1)):
            d = (-sx * math.sin(g), 0.0, math.cos(g))  # up the plane of the end frame
            N = (-sx * math.cos(g), 0.0, -math.sin(g))  # that plane's normal, toward the beam's middle
            for sy in (1, -1):
                n = unit((d[0] * math.cos(b), -sy * math.sin(b), d[2] * math.cos(b)))  # up the leg
                seat = (sx * end_x, sy * self.seat_y / mm, zs)
                start = add(seat, n, -(zs + 30) / n[2])  # the blank starts 30mm under the floor
                v0 = unit(add((0.0, 0.0, 1.0), n, -n[2]))
                turn = math.atan2(dot(n, cross(cross(v0, n), N)), dot(cross(v0, n), N))  # section's 38 along N
                k = len(legs)
                datum = Datum.frame(at=at(start), normal=n)
                setattr(self, f"leg_datum{k}", datum)
                leg = Leg(length=(H + 60) / n[2] * mm).on(datum, turn=0 * deg)
                setattr(self, f"leg{k}", leg)
                legs.append(leg)
                q_seat = cross(N, n)
                feet.append(abs(add(seat, n, -zs / n[2])[1]) + 44.5 / abs(q_seat[1]))  # the foot's outer edge
                seat_depth = 19 - (self.seat_y / mm - 44.5 / abs(q_seat[1]))  # the leg's reach under the beam
                axis = add(seat, n, (self.rail_z / mm - zs) / n[2])  # the leg's axis at the rail's height
                for j, off in enumerate((-22, 22)):  # two bolts through leg and rail, along N
                    spot = add(add(axis, (0.0, 1.0, 0.0), off), N, -(T / mm / 2 + 12))
                    datum_b = Datum.frame(at=at(spot), normal=N)
                    setattr(self, f"rail_bolt_datum{k}{j}", datum_b)
                    hole = Hole(d=clearance(M8), length=2 * T + 24 * mm).on(datum_b)
                    setattr(self, f"rail_bolt{k}{j}", hole)
                    holes.append((k, e, j, hole))
            # the rail: flat on the legs' inner faces, spanning to their outer edges
            q = cross(N, n)
            half_y = 44.5 / abs(q[1])
            rail_datum = Datum.frame(at=at(add((axis[0], 0.0, axis[2]), N, T / mm / 2)), normal=N)
            setattr(self, f"rail_datum{e}", rail_datum)
            rail = Rail(length=2 * (abs(axis[1]) + half_y - 4) * mm).on(rail_datum)
            setattr(self, f"rail{e}", rail)
            rails.append(rail)
            # the beam's bolt: through both legs and the beam, level, 39mm above the seat
            bolt_z = zs + 39  # near the beam's middle height, where the legs' lips are thickest
            bolt_x = sx * end_x + d[0] / d[2] * (bolt_z - zs)
            beam_datum = Datum.frame(at=(bolt_x * mm, -100 * mm, bolt_z * mm), normal="+y")
            setattr(self, f"beam_bolt_datum{e}", beam_datum)
            beam_hole = Hole(d=clearance(M10), length=200 * mm).on(beam_datum)
            setattr(self, f"beam_bolt{e}", beam_hole)
            holes.append((2 * e, e, None, beam_hole))
        # the cuts: the birdsmouth on the beam, the saw cuts, the bolt holes
        for k, leg in enumerate(legs):
            setattr(self, f"birdsmouth{k}", Cut(leg, by=self.beam))
            setattr(self, f"foot_cut{k}", Cut(leg, by=self.floor))
            setattr(self, f"top_cut{k}", Cut(leg, by=self.cap))
        for k, e, j, hole in holes:
            if j is None:
                setattr(self, f"bolt_beam{e}", Cut(self.beam, by=hole))
                setattr(self, f"bolt_leg{k}", Cut(legs[2 * e], by=hole))
                setattr(self, f"bolt_leg{k + 1}", Cut(legs[2 * e + 1], by=hole))
            else:
                setattr(self, f"bolt_leg{k}_{j}", Cut(legs[k], by=hole))
                setattr(self, f"bolt_rail{k}_{j}", Cut(rails[e], by=hole))
        self.legs, self.rails = legs, rails
        self.port("board", self.beam.top, load="down")  # what is laid across the beam
        for k in range(4):
            self.port(f"foot{k}", getattr(self, f"foot_cut{k}").faces, load="up")  # the floor holds the leg up
            self.port(f"seat{k}", getattr(self, f"birdsmouth{k}").face("+z"), load="down")  # the beam bears on it
        self.feet_y, self.seat_depth, self.zs = max(feet), seat_depth, zs

    def checks(self):
        span = self.length - 140 * mm  # between the legs' axes at the seat (the legs sit 70mm in from the ends)
        sigma = self.person * (span / mm) / 4 / (T / mm * (W / mm) ** 2 / 6)  # N/mm2, point load at the middle
        yield check(f"the beam's top is 700mm above the floor (given)", abs(self.zs + W / mm - 700) < 1)
        yield check("beam on edge: a 1500N (100kg x1.5) load at its middle stresses it at most 7N/mm2 "
                    "(softwood, typical)", sigma <= 7)
        yield check("the feet stand at least 2/3 of the height apart across the beam (a stable stance, typical)",
                    2 * self.feet_y >= 2 / 3 * self.height / mm)
        yield check("each birdsmouth seat is 8mm or more wide and at most a third of the leg's 89mm (typical)",
                    8 <= self.seat_depth <= W / mm / 3)
        yield no_interference(self.leg0, self.leg1)
        yield no_interference(self.leg2, self.leg3)
        for e, rail in enumerate(self.rails):
            for leg in self.legs[2 * e:2 * e + 2]:
                yield no_interference(rail, leg)


class Pair(Assembly):
    spacing: Length = 1000 * mm

    def build(self):
        self.near = Sawhorse().at(0 * mm, -self.spacing / 2)
        self.far = Sawhorse().at(0 * mm, self.spacing / 2)

    def checks(self):
        yield no_interference(self.near, self.far)
        yield check("a 1220mm sheet laid across the beams overhangs each by at least 100mm (typical)",
                    (1220 * mm - self.spacing) / 2 >= 100 * mm)


__main_part__ = Pair
