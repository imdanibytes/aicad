"""Sawhorses: a pair, from ordinary 2x4 pine, bolted together.

The user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the driveway.
They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold under me."

Intake (each line marked given, from the user, or assumed, by the designer):
- purpose: a pair of sawhorses to carry sheets of plywood while cutting them, outside on a driveway (given);
- timber: ordinary 2x4 pine, planed, 38 x 89mm (given as "2x4"; the size is assumed: the finished size of a nominal
  2x4, the same as US 1 1/2 x 3 1/2in stock to the millimetre);
- height: about 700mm to the top (given); the beam's top is 700mm (assumed exactly: the user said "about");
- what it carries: a person's weight leaning on a board laid across two horses (given); taken as 100kg with a 1.5
  dynamic factor, all of it on one horse's beam at mid-span, 1.5kN (assumed); a 2440 x 1220mm sheet of 18mm plywood
  is about 30kg (assumed) and weighs less than that;
- must not wobble or fold (given): so a rigid frame, feet standing wide both ways, no leg that can swing on a pin
  (below);
- plain or fancy: plain, a carpenter's sawhorse (assumed);
- made with: a saw, a drill with a 26mm spot-facing bit, a chisel and a spanner, no machines; bolted and screwed, not
  glued, so a broken leg is replaced (assumed);
- a beam 1000mm long (assumed: a board across two horses spans 600 to 900mm of it); the horses stand 1000mm apart,
  centre to centre, under a sheet (assumed).

Options considered:
1. four legs splayed both ways and bolted to the sides of a beam on edge, each leg's top housed in the beam and each
   end's two legs tied by a spreader (chosen);
2. two A-frame ends with the beam laid on the legs' tops and screwed down into their end grain
   (`parts/sawhorse_trestle.py`, modelled, compared below);
3. a hinged, folding horse: rejected at once, since the user asked for one that does not fold.
Compared with `aicad compare parts/sawhorse.py:Horse parts/sawhorse_trestle.py` (the sheet is
`out/compare/compare.md`): option 1 stands 1130 x 453 x 700mm, 8345g, 19 parts (the beam, 4 legs, 2 spreaders, 4 bolts,
8 screws); option 2 stands 1000 x 406 x 700mm, 7326g, 7 parts (its screws are listed, not modelled). Option 2 is fewer
pieces and 12% lighter, and `decisions.md` prefers that only where two options carry the load equally. They do not:
option 2's legs stand upright along the beam, so each end is a frame as thick as one leg (`aicad measure
parts/sawhorse_trestle.py "bbox(trestle.leg_en)"`: 89mm along the beam, against 211mm for option 1's leg,
`"bbox(pair.a.leg_en)"` in `parts/sawhorse.py`), and nothing but screws in end grain stops the horse racking along the
beam, which is how a trestle folds. Option 1's feet stand 1130mm apart along the beam and 453mm across, and each of
its legs is held by two bolts in a housing. Chosen: option 1, the one that does not wobble or fold.

Pieces (one `Part` each, per horse; a pair is two horses; the driveway is context and is not made):
- beam: 1 x 2x4 on edge, 1000mm, pine; its 38mm top edge is what the board rests on (port `top`, `load="down"`);
- legs: 4 x 2x4, pine; splayed 15deg across and 10deg along the beam, so the feet stand wider than the top both ways.
  Each leg's top is cut level (its `seat` port, `load="down"`: it bears up on the roof of a housing in the beam's side)
  and its foot is cut level on the floor (`foot` ports, `load="up"`);
- spreaders: 2 x 2x4, pine, laid flat between each end's two legs 230mm up, the ties that keep the legs from spreading;
  each end is bevelled to the leg's slope and housed 12.7mm (a third of the leg's thickness) in it;
- bolts: 4 x M8 x 120 hex bolts (ISO 4014) with a washer each end and a nut, steel, through both legs of an end and the
  beam, two per end, side by side;
- screws: 8 x 5 x 70 wood screws, steel, through each leg into the end grain of the spreader, two per leg, square to
  the leg's face;
- the driveway: concrete, 2.4m square, its top the floor (port `top`, `load="down"`).

Joints, and the load path: the board's weight goes down into the beam and along it to the housings in its sides, where
each leg's level top bears up on the housing's roof (pine across the grain, a 12.7mm strip 89mm wide: `housing`), then
down each leg to the floor. The legs push their feet apart; the spreader holds them (in tension, held by two screws
into its end grain, the way an A-frame is tied). A leg is held to the beam by two bolts side by side, 44mm apart along
its width, so it cannot swing on one (a splayed horse on single pins folds); the washers sit on level seats cut across
each leg's sloping face (a 26mm spot face), and the beam and both legs of an end are bored once, together. The wood
kit's joints refuse a leg that meets a board at 15deg (`bad-joinery`: "need a square corner"), so the housings are
written out as a `Cut` of the beam by the finished leg, and of the leg by the spreader, as the kit's error says.

Bill of materials, per horse (a pair is two): 1 x 1000mm 2x4 beam; 4 legs, each 709mm along every edge (both ends cut level, a
compound bevel); 2 x 288mm spreaders (longest edge), ends bevelled; 4 x M8 x 120 hex bolts (ISO 4014,
head AF 13 x 5.3mm), 8 x M8 washers 24 x 2 (ISO 7093-1), 4 x M8 nuts (ISO 4032, 6.8mm); 8 x 5 x 70 partly threaded
wood screws (exterior grade, zinc-plated or stainless). The aicad catalog has no M8 (`aicad catalog M8`), so those sizes
are the ISO tables' and the 9mm hole is ISO 273 medium. Pine outdoors: paint or seal the end grain.

Departures from a skill's convention, and why: `making-joints` names a kit joint at every corner of a box or carcass;
this is a frame of slanting legs, not a box, and the kit refuses every angle but a right one, so the housings are
written out. It has no plywood, box bottom, back, lid, shelf or rail. `mounting-and-bracing` is about a bracket or a
hanger on a wall; this stands on the floor, and the build lists that skill only because its foot and seat ports are on
cut faces ("load across"), so all but its first item are not applicable.

Review (reviewing-a-design, done before calling it finished):
1. intake: the user's words beside this docstring: a pair (the `Pair`), 2x4 timber (all pine, 38 x 89), about 700mm (700mm
   measured), weight leaning on a board across them (1.5kN at mid-span, bending 6.0MPa against 7, housing bearing
   0.67MPa against 1.0), no wobble or fold (feet 453mm across and 1130mm along, two bolts a leg, tie). The option
   compared is one their words leave open. Bought parts name their datasheet (ISO 4014, 4032, 7093-1, 273), the
   catalog having no M8.
2. views: `aicad render parts/sawhorse.py --views iso,front` (the pair on its driveway); `--part pair.a --views
   from+x-y+z,right` (one horse, from a corner and from its end, the A of the legs); `--part pair.a --views iso
   --section` xy:643 (the bolts through legs and beam), xy:240 (the spreaders and their screws), xz:-490 (the housings
   in the beam's face), yz:384 (a bolt through both legs, the beam and the housing roofs), yz:455 (a spreader end in
   its housing).
3. sizes: `"distance(pair.a.beam.top, pair.ground.top)"`: 700mm; `"bbox(pair.a.beam)"`: 1000 x 38 x 89mm; `"bbox(pair.a)"`:
   1130 x 453 x 700mm. Walls, between features: a bolt's shank to the beam's lower edge 28mm, to its top 53mm, to its
   end 68.7mm, to a leg's top 28mm, to a leg's nearer edge 18.4mm; the screw pilots to the spreader's top and
   underside 10.9mm and 10.8mm; the beam between a leg's two housings 12.7mm.
4. evidence: every item answered in the report that goes with this model, by check name, measure or render; each
   fastener followed end to end: head seat (washer on a 26mm spot face, `gap` 0), clearance (9mm bore round an 8mm
   shank, `no_interference`), nut (on its washer, 7.7mm of thread past it), length (120mm covers washer, 101.5mm of
   legs and beam, washer, nut), far end (nothing nearer than the spreader, 393mm); screws: clearance hole through the leg,
   pilot into the spreader, tip 11.6mm from its underside.
5. break-checks: `-o pair.a.across=5deg` fails both feet-spread gaps (131mm, expected >= 350mm); `-o pair.a.bolt_end=20mm`
   the bolts' edge gaps; `-o pair.a.bolt_off=35mm` the leg-edge gaps; `-o pair.a.housing=17mm` the core between housings
   (4mm) and `-o pair.a.housing=5mm` the bearing check; `-o pair.a.beam.depth=60mm` the bending check;
   `-o pair.a.height=750mm` the height; `-o pair.a.spreader_z=420mm` the tie's height; `-o pair.a.floor.thick=500mm` the
   feet on the floor; `-o spacing=300mm` the pair's clearance; `-o pair.a.bolthole_e0.hole_d=7mm`, `-o
   pair.a.screwhole_en0.clear_d=4mm` and `.pilot_d=2mm` the fastener `no_interference` checks. The leg-to-beam, leg-to-spreader
   and leg-to-leg `no_interference` cannot fail by a param: a `Cut` removes the overlap by construction; they guard a
   later edit that drops a cut.
6. objections: "Is the 38mm top steady for a board?" It is the usual 2x4 on edge, and the board lies across two. "Do the
   bolts weaken the beam?" The 9mm holes are at the legs, where the moment is near zero, and 28mm from the lower edge.
   "Can it be made?" Each leg is cut level at both ends (top at 675mm, foot at the floor) and the beam's housing is a
   12.7mm wedge chiselled to the leg's face; the 9mm hole is drilled from one side through both legs and the beam in
   one pass along y, clear of every other part (`"distance(pair.a.bolt_e0, pair.a.spreader_e)"`: 385mm); the screws go
   in square to the leg, from outside. "Can it be taken apart?" Yes: the nuts stand 6.8mm proud of their washers on the
   outside, the screws are plain wood screws. "Will it tip?" Its outer feet stand 226mm either side of the beam and
   it is 700mm tall: about 18deg across before it goes over. "Will the spreader's end-grain screws pull?" They are
   the weak joint, two 5mm screws a leg in end grain, which carry only the spreading thrust (about a quarter of the
   load on a leg, tan 15deg), and the user can swap them for dowels or a bolt; flagged, not hidden."""
import math

from aicad import (Angle, Assembly, Box, Cut, Datum, Extrude, Length, Part, Sketch, Tool, check, deg, gap, mm,
                   no_interference)
from aicad.kits import wood


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return tuple(c / n for c in a)


class Timber(Part):
    material = "pine"
    process = "none"


class Beam(Timber):
    """The top: a 2x4 on edge, its length along x, its 38mm thickness along y."""
    length: Length = 1000 * mm
    thick: Length = 38 * mm
    depth: Length = 89 * mm

    def build(self):
        self.board = Box(self.length, self.thick, self.depth)
        self.port("top", self.board.top, load="down")  # the board and the person lean on this edge
        self.port("underside", self.board.bottom)


class Leg(Timber):
    """A 2x4 standing along z, long enough to be cut level at the top and at the floor."""
    thick: Length = 38 * mm
    width: Length = 89 * mm
    length: Length = 900 * mm

    def build(self):
        self.board = Box(self.width, self.thick, self.length)
        self.port("edge_a", self.board.left)  # the two 38mm edges, which a bolt's edge distance is measured to
        self.port("edge_b", self.board.right)


class Spreader(Timber):
    """A 2x4 laid flat between a leg pair: its ends bevelled to the legs' slope, x along the beam."""
    width: Length = 89 * mm
    thick: Length = 38 * mm
    half_bottom: Length = 140 * mm  # half the length at its underside
    half_top: Length = 130 * mm  # half the length at its upper face

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        outline = Sketch.polygon(points=[(-self.half_bottom, 0 * mm), (self.half_bottom, 0 * mm),
                                         (self.half_top, self.thick), (-self.half_top, self.thick)])
        self.board = Extrude(outline.on(self.plane), self.width)
        self.port("underside", self.board.side[0])
        self.port("top", self.board.side[2])  # the two faces a screw hole's wall is measured to


class Slab(Tool):
    """A big block that only cuts: the floor, and the level plane the legs' tops are cut to."""
    size: Length = 3000 * mm
    thick: Length = 400 * mm

    def build(self):
        self.slab = Box(self.size, self.size, self.thick)


class Steel(Part):
    material = "steel"
    process = "none"


class HexBolt(Steel):
    """An M8 x 120 hex bolt (ISO 4014) with a washer under its head, a washer and a nut (ISO 4032) at the far end.
    z runs from the head's outer end along the shank."""
    shank: Length = 8 * mm
    length: Length = 120 * mm  # under the head
    head_af: Length = 13 * mm
    head_h: Length = 5.3 * mm
    seat_gap: Length = 107 * mm  # the head's washer seat to the nut's washer seat: through both legs and the beam
    washer_d: Length = 24 * mm  # a 24 x 2 penny washer, each end
    washer_t: Length = 2 * mm
    nut_af: Length = 13 * mm
    nut_h: Length = 6.8 * mm

    def build(self):
        self.head = Extrude(Sketch.polygon(6, across_flats=self.head_af), self.head_h)
        self.stem = Extrude(Sketch.circle(self.shank / 2), self.head_h + self.length)
        self.w1z = Datum.offset(self.origin, self.head_h)
        self.washer_head = Extrude(Sketch.circle(self.washer_d / 2).on(self.w1z), self.washer_t)
        self.w2z = Datum.offset(self.origin, self.head_h + self.washer_t + self.seat_gap)
        self.washer_nut = Extrude(Sketch.circle(self.washer_d / 2).on(self.w2z), self.washer_t)
        self.nz = Datum.offset(self.origin, self.head_h + 2 * self.washer_t + self.seat_gap)
        self.nut = Extrude(Sketch.polygon(6, across_flats=self.nut_af).on(self.nz), self.nut_h)
        self.port("shaft", self.stem.side)
        self.port("seat_head", self.washer_head.end)  # the washers' flat faces, which sit on the spot faces
        self.port("seat_nut", self.washer_nut.start)


class BoltHole(Tool):
    """What the bolt's two legs and the beam are bored with: a 9mm hole, and a 26mm spot face at each end."""
    hole_d: Length = 9 * mm  # ISO 273 medium clearance for M8
    spot_d: Length = 26 * mm
    length: Length = 160 * mm
    spot_h: Length = 20 * mm

    def build(self):
        self.bore = Extrude(Sketch.circle(self.hole_d / 2), self.length)
        self.spot_a = Extrude(Sketch.circle(self.spot_d / 2), self.spot_h)
        self.zb = Datum.offset(self.origin, self.length - self.spot_h)
        self.spot_b = Extrude(Sketch.circle(self.spot_d / 2).on(self.zb), self.spot_h)


class Screw(Steel):
    """A 5 x 70 wood screw, partly threaded: z runs from the head's outer end. Its smooth shank, as long as the leg is
    thick where the spreader is housed, passes the leg's clearance hole; its thread, modelled at the 3.4mm root, runs in the spreader's pilot hole."""
    shank: Length = 5 * mm
    smooth: Length = 28 * mm
    length: Length = 70 * mm
    root: Length = 3.4 * mm
    head_d: Length = 10 * mm
    head_h: Length = 4 * mm

    def build(self):
        self.head = Extrude(Sketch.circle(self.head_d / 2), self.head_h)
        self.stem = Extrude(Sketch.circle(self.shank / 2), self.head_h + self.smooth)
        self.zt = Datum.offset(self.origin, self.head_h + self.smooth)
        self.thread = Extrude(Sketch.circle(self.root / 2).on(self.zt), self.length - self.smooth)


class ScrewHole(Tool):
    """A clearance hole through the leg, then a pilot into the spreader's end grain."""
    clear_d: Length = 5.5 * mm  # a 5mm screw's clearance
    pilot_d: Length = 3.5 * mm  # a pilot in softwood
    outside: Length = 5 * mm
    clear_len: Length = 28 * mm
    pilot_len: Length = 54 * mm

    def build(self):
        self.clearance = Extrude(Sketch.circle(self.clear_d / 2), self.outside + self.clear_len)
        self.zp = Datum.offset(self.origin, self.outside + self.clear_len)
        self.pilot = Extrude(Sketch.circle(self.pilot_d / 2).on(self.zp), self.pilot_len)


def leg_geometry(sx, sy, tx, ty, T, roof, corner, x_leg):
    """One leg's frame, in mm. sx, sy are its end and side (+-1); tx, ty the tangents of its splay along and across;
    the leg's top is cut level at `roof` and its inner top corner stands `corner` from the beam's centre, at x_leg."""
    d = _unit((-sx * tx, -sy * ty, 1.0))  # up the leg: toward the middle as it rises
    w = _unit((1 - d[0] * d[0], -d[0] * d[1], -d[0] * d[2]))  # across its width, along the beam
    u = _unit(_cross((0.0, 1.0, 0.0), d))  # aicad's frame on a datum this upright
    v = _cross(d, u)
    alpha = math.degrees(math.atan2(_dot(w, v), _dot(w, u)))  # the turn that lays the leg's width along w
    t = _cross(d, w)  # its thickness direction, toward +y
    n = tuple(sy * c for c in t)  # out of the leg's outer face
    A = (sx * x_leg, corner + sy * (T / 2) / abs(n[1]), roof)  # the leg's axis where its top is cut
    s_roof = (roof + 40) / d[2]
    foot = tuple(A[i] - d[i] * s_roof for i in range(3))  # 40mm below the floor: cut off by the floor
    return dict(sx=sx, sy=sy, d=d, w=w, n=n, A=A, alpha=alpha, foot=foot, length=(roof + 80) / d[2], roof=roof, T=T)


def axis_x(g, z):
    """x of the leg's centre line at height z."""
    return g["A"][0] + (z - g["roof"]) * g["d"][0] / g["d"][2]


def face_y(g, side, z):
    """y of the leg's outer (side=1) or inner (side=-1) face at height z: the faces tilt about x."""
    n = g["n"]
    return g["A"][1] + (side * g["T"] / 2 - n[2] * (z - g["roof"])) / n[1]


class Horse(Assembly):
    height: Length = 700 * mm  # floor to the beam's top (given: about 700mm)
    beam_len: Length = 1000 * mm
    stock_t: Length = 38 * mm
    stock_w: Length = 89 * mm
    roof_drop: Length = 25 * mm  # the legs' tops are cut level this far below the beam's top
    leg_x: Length = 400 * mm  # a leg's centre line, at its top, from the beam's middle
    housing: Length = wood.dado_depth(38 * mm)  # how deep a leg's top is housed: a third of the board
    spreader_z: Length = 230 * mm  # the spreader's centre above the floor
    bolt_off: Length = 22 * mm  # a leg's two bolts, either side of its centre line
    bolt_end: Length = 32 * mm  # the bolts' axes above the beam's lower edge: 4 bolt diameters
    across: Angle = 15 * deg
    along: Angle = 10 * deg

    def build(self):
        T, W = self.stock_t / mm, self.stock_w / mm
        H = self.height / mm
        roof = H - self.roof_drop / mm
        beam_z0 = H - W
        hous = self.housing / mm
        tx, ty = math.tan(self.along / deg * math.pi / 180), math.tan(self.across / deg * math.pi / 180)
        self.beam = Beam(length=self.beam_len, thick=self.stock_t, depth=self.stock_w).at(0 * mm, 0 * mm, beam_z0 * mm)
        self.floor = Slab().at(0 * mm, 0 * mm, -400 * mm)
        self.cap = Slab().at(0 * mm, 0 * mm, roof * mm)  # the plane the legs' tops are cut to, the housing's roof
        geo = {}
        for sx, e in ((1, "e"), (-1, "w")):
            for sy, s in ((1, "n"), (-1, "s")):
                name = e + s
                g = leg_geometry(sx, sy, tx, ty, T, roof, sy * (T / 2 - hous), self.leg_x / mm)
                foot = g["foot"]
                setattr(self, f"p_{name}", Datum.frame(at=tuple(c * mm for c in foot), normal=g["d"],
                                                       turn=g["alpha"] * deg))
                setattr(self, f"leg_{name}", Leg(width=self.stock_w, thick=self.stock_t, length=g["length"] * mm).on(
                    getattr(self, f"p_{name}")))
                geo[name] = g

        # a spreader between each end's two legs, its ends bevelled to the legs' faces and housed in them
        z_s = self.spreader_z / mm
        spreaders = {}
        for e in ("e", "w"):
            g = geo[e + "n"]
            n = g["n"]

            def end_y(z):
                # the plane parallel to the leg's inner face, `hous` deeper into the leg
                return abs(g["A"][1] + (-T / 2 + hous - n[2] * (z - roof)) / n[1])

            spr = Spreader(width=self.stock_w, thick=self.stock_t, half_bottom=end_y(z_s - T / 2) * mm,
                           half_top=end_y(z_s + T / 2) * mm).at((axis_x(g, z_s) - W / 2) * mm, 0 * mm, (z_s - T / 2) * mm)
            setattr(self, f"spreader_{e}", spr)
            spreaders[e] = spr

        # hex bolts: two through each end, through both its legs and the beam
        z_b = beam_z0 + self.bolt_end / mm
        bolts = []
        for e in ("e", "w"):
            g = geo[e + "n"]
            y_o = face_y(g, 1, z_b)
            y_f = y_o - 13 * g["n"][2] / g["n"][1]  # the spot face's floor, level where the 26mm circle's top edge meets the face
            for k, side in enumerate((-1, 1)):
                xb = axis_x(g, z_b) + side * self.bolt_off / mm * g["w"][0]
                setattr(self, f"pb_hole_{e}{k}", Datum.frame(at=(xb * mm, -(y_f + 20) * mm, z_b * mm), normal="+y"))
                hole = BoltHole(length=2 * (y_f + 20) * mm).on(getattr(self, f"pb_hole_{e}{k}"))
                setattr(self, f"bolthole_{e}{k}", hole)
                setattr(self, f"pb_bolt_{e}{k}", Datum.frame(at=(xb * mm, -(y_f + 7.3) * mm, z_b * mm), normal="+y"))
                setattr(self, f"bolt_{e}{k}", HexBolt(seat_gap=2 * y_f * mm).on(getattr(self, f"pb_bolt_{e}{k}")))
                bolts.append((e, hole))

        # wood screws: two through each leg, square to its face, into the spreader's end grain
        screws = []
        for name, g in geo.items():
            e, sy, n = name[0], g["sy"], g["n"]
            ev = tuple(-c for c in n)  # the screw's direction: into the leg
            for k, side in enumerate((-1, 1)):
                z_c = z_s + 5.8  # where it meets the spreader's end: a little high, since it runs down
                y_c = sy * abs(g["A"][1] + (-T / 2 + hous - n[2] * (z_c - roof)) / n[1])
                C = (axis_x(g, z_c) + side * self.bolt_off / mm * g["w"][0], y_c, z_c)
                O = tuple(C[i] + n[i] * (T - hous) for i in range(3))  # the leg's outer face, where the head seats
                head = tuple(O[i] + n[i] * 4 for i in range(3))
                start = tuple(O[i] + n[i] * 5 for i in range(3))
                setattr(self, f"ps_screw_{name}{k}", Datum.frame(at=tuple(c * mm for c in head), normal=ev))
                setattr(self, f"screw_{name}{k}", Screw(smooth=(T - hous) * mm).on(getattr(self, f"ps_screw_{name}{k}")))
                setattr(self, f"ps_hole_{name}{k}", Datum.frame(at=tuple(c * mm for c in start), normal=ev))
                sh = ScrewHole(clear_len=(T - hous) * mm, pilot_len=(70 - (T - hous) + 3) * mm).on(
                    getattr(self, f"ps_hole_{name}{k}"))
                setattr(self, f"screwhole_{name}{k}", sh)
                screws.append((name, k, e, sh))

        # the cuts, in the order a maker works: the leg's ends, then its housings, then the bolts and screws
        for name in geo:
            leg = getattr(self, f"leg_{name}")
            setattr(self, f"c_floor_{name}", Cut(leg, by=self.floor))
            setattr(self, f"c_cap_{name}", Cut(leg, by=self.cap))
            setattr(self, f"c_tie_{name}", Cut(leg, by=spreaders[name[0]]))
            setattr(self, f"c_beam_{name}", Cut(self.beam, by=leg))
        for i, (e, hole) in enumerate(bolts):
            for name in (e + "n", e + "s"):
                setattr(self, f"c_bolt_{name}_{i}", Cut(getattr(self, f"leg_{name}"), by=hole))
            setattr(self, f"c_bolt_beam_{i}", Cut(self.beam, by=hole))
        for name, k, e, sh in screws:
            setattr(self, f"c_screw_leg_{name}{k}", Cut(getattr(self, f"leg_{name}"), by=sh))
            setattr(self, f"c_screw_spr_{name}{k}", Cut(spreaders[e], by=sh))

        self.port("top", self.beam.top, load="down")  # the board and the person lean on the beam
        self.port("tie_e", self.spreader_e.underside)  # where the spreaders sit above the floor is measured from these
        self.port("tie_w", self.spreader_w.underside)
        for name in geo:
            self.port(f"foot_{name}", getattr(self, f"c_floor_{name}").faces, load="up")  # the floor holds each leg up
            self.port(f"seat_{name}", getattr(self, f"c_cap_{name}").faces, load="down")  # the beam rests on each leg's top
    def checks(self):
        T, W = self.stock_t, self.stock_w
        spreaders = {"e": self.spreader_e, "w": self.spreader_w}
        names = ("en", "es", "wn", "ws")
        legs = {n: getattr(self, f"leg_{n}") for n in names}
        # nothing is built through anything else: every leg, spreader, bolt and screw is clear of what it passes
        for n, leg in legs.items():
            yield no_interference(leg, self.beam)
            yield no_interference(leg, spreaders[n[0]])
            for k in (0, 1):
                yield no_interference(getattr(self, f"bolt_{n[0]}{k}"), leg)
                yield no_interference(getattr(self, f"screw_{n}{k}"), leg)
                yield no_interference(getattr(self, f"screw_{n}{k}"), spreaders[n[0]])
        for e in ("e", "w"):
            yield no_interference(legs[e + "n"], legs[e + "s"])
            for k in (0, 1):
                yield no_interference(getattr(self, f"bolt_{e}{k}"), self.beam)
        # it does not tip: the feet stand at least half the height apart across (typical for a trestle)
        yield gap(self.foot_en, self.foot_es, at_least=self.height / 2)
        yield gap(self.foot_wn, self.foot_ws, at_least=self.height / 2)
        # the bolts' edge distances, measured from the shank to the nearest edge: 3 bolt diameters at the beam's
        # lower edge and the leg's top, 2 at the leg's sides (typical)
        d = 8 * mm
        for e, base in (("e", 0), ("w", 2)):
            for k in (0, 1):
                i = base + k  # the bolt's index, as its cuts are named
                bolt = getattr(self, f"bolt_{e}{k}")
                yield gap(bolt.shaft, self.beam.underside, at_least=3 * d)
                yield gap(bolt.seat_head, getattr(self, f"c_bolt_{e}s_{i}").faces, at_most=0.1 * mm)  # the washers sit on the spot faces
                yield gap(bolt.seat_nut, getattr(self, f"c_bolt_{e}n_{i}").faces, at_most=0.1 * mm)
                for s in ("n", "s"):
                    yield gap(bolt.shaft, getattr(self, f"seat_{e}{s}"), at_least=3 * d)
                    yield gap(bolt.shaft, getattr(self, f"leg_{e}{s}").edge_a, at_least=2 * d)
                    yield gap(bolt.shaft, getattr(self, f"leg_{e}{s}").edge_b, at_least=2 * d)
        # the screws' pilot holes keep two screw diameters of spreader above and below (typical, 2 x 5mm)
        for n in names:
            for k in (0, 1):
                hole = getattr(self, f"c_screw_spr_{n}{k}").faces
                yield gap(hole, spreaders[n[0]].top, at_least=2 * 5 * mm)
                yield gap(hole, spreaders[n[0]].underside, at_least=2 * 5 * mm)
        # a housing leaves the beam a third of its thickness between a leg and its mate
        yield gap(self.c_beam_en.faces, self.c_beam_es.faces, at_least=T / 3 - 1 * mm)
        yield gap(self.c_beam_wn.faces, self.c_beam_ws.faces, at_least=T / 3 - 1 * mm)
        # the beam under 1.5kN at mid-span between the legs (100kg, 1.5 dynamic factor): under 7MPa (typical:
        # EN 338 C16 f_m,k 16MPa x k_mod 0.6 / gamma_M 1.3, about 7.4MPa)
        load, span = 1500, 2 * self.leg_x / mm  # between the two ends' legs
        modulus = (self.beam.thick / mm) * (self.beam.depth / mm) ** 2 / 6  # the beam's own section
        yield check("beam bending under 1.5kN at mid-span: under 7MPa (EN 338 C16, k_mod 0.6, gamma_M 1.3: typical)",
                    load * span / 4 / modulus < 7)
        # a leg's top bears up on a strip of the beam's housing, across the grain: 750N (half the load on one end's
        # two legs) under 1.0MPa (EN 338 C16 f_c,90,k 2.2MPa x 0.6 / 1.3: typical)
        yield check("housing bearing under 750N: under 1.0MPa across the grain (EN 338 C16, typical)",
                    750 / ((self.housing / mm) * (W / mm)) < 1.0)


class Driveway(Part):
    """Context, not made: the concrete the horses stand on, its top at z=0."""
    material = "concrete"
    process = "none"
    size: Length = 2400 * mm
    thick: Length = 50 * mm

    def build(self):
        self.slab = Box(self.size, self.size, self.thick)
        self.port("top", self.slab.top, load="down")  # the horses press down on it


class Pair(Assembly):
    """Two sawhorses a metre apart, centre to centre, on a driveway: a sheet of plywood lies across them."""
    spacing: Length = 1000 * mm

    def build(self):
        self.ground = Driveway().at(0 * mm, 0 * mm, -50 * mm)
        self.a = Horse().at(0 * mm, -self.spacing / 2)
        self.b = Horse().at(0 * mm, self.spacing / 2)

    def checks(self):
        yield no_interference(self.a, self.b)
        for horse in (self.a, self.b):
            # about 700mm high (given), measured from the floor to the beam's top
            yield gap(horse.top, self.ground.top, at_least=690 * mm, at_most=710 * mm)
            # the spreaders sit a quarter to two fifths of the height up, 175 to 280mm (a trestle's tie, typical)
            yield gap(horse.tie_e, self.ground.top, at_least=0.25 * self.a.height, at_most=0.4 * self.a.height)
            yield gap(horse.tie_w, self.ground.top, at_least=0.25 * self.a.height, at_most=0.4 * self.a.height)
            # each foot stands on the floor
            for foot in (horse.foot_en, horse.foot_es, horse.foot_wn, horse.foot_ws):
                yield gap(foot, self.ground.top, at_most=0.1 * mm)


__main_part__ = Pair
