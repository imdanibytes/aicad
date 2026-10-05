"""A pair of sawhorses from ordinary 2x4 pine, for cutting sheets of plywood in the driveway.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a pair of sawhorses to carry sheets of plywood while they are cut, outdoors on a driveway (given); the
  sheet lies across both beams (assumed: sheets 1220mm wide, so the horses stand 1000mm apart);
- what it carries: the user's weight leaning on a board across them, no wobble and no folding (given); assumed a 100kg
  person, x1.5 for leaning and bumping = 150kg (1.47kN) on the middle of one beam, the worst case for the beam;
- how high: about 700mm (given): the top of the beam, where the board rests, is 700mm above the floor;
- timber: ordinary 2x4 (given), pine (given); assumed metric finished size 38 x 89mm (the user thinks in mm);
- how plain: plain, a working tool (assumed); not folding (given): every joint is fixed;
- how it is made: hand tools, a saw, a drill and a spanner (assumed), so process "none"; bolted so a leg can be
  replaced, no glue (assumed); kept outdoors, so galvanised bolts (assumed);
- fixed sizes: only the 700mm. Assumed: beam 1000mm long, legs splayed 14deg across and 8deg along the beam.

Options considered (aicad compare of the three, run from the project root:
`aicad compare parts/sawhorse.py --option "untied options/sawhorse_untied.py" --option "plumb parts/sawhorse.py -o
sawhorse_pair.near.beta=0deg -o sawhorse_pair.far.beta=0deg"`):
1. four splayed legs bolted to the sides of a 2x4 beam on edge, each let against the beam's underside by a seat,
   and a flat 2x4 tie rail across each pair of legs on a threaded rod. Chosen.
2. the same without the tie rails (`options/sawhorse_untied.py`): compare says 18 parts and 13.9kg against 26 parts
   and 15.9kg, and it fails the check that each leg pair is tied (60 of 62 checks pass against 94 of 94): the legs of a
   pair can spread under the load, held only by the leg-to-beam bolts; the 2kg saved is not worth it.
3. the same with the legs plumb along the beam (`-o` beta=0deg): compare says the footprint is 1000 long against 1162
   (a bit handier to store) at the same mass, but it fails the splay check (92 of 94): nothing but the bolts stops
   it racking along its length.
4. a hinged, folding trestle: rejected, "not fold under me" (given). Plywood-gusseted ends: not all 2x4, so no.
Chosen: 1, the conventional compound-splay horse with a tie: the splay (14deg across, 8deg along) puts every
leg load into the leg's length and gives the feet a stance 395mm wide and 1162mm long; the tie keeps each pair of legs
from spreading, and the seat under the beam carries the weight in bearing so the bolts only clamp.

Pieces (one Part each; a cutting and parts list). Timber is pine, process none (hand-cut), as project.toml says:
- beam: 1 x 38 x 89 x 1000mm, on edge. Its top is the port `top` (load "down", the board's weight); its underside is the
  port `seat` (load "up", the legs hold it up);
- legs: 4 x 38 x 89, about 715mm long at the longest edge, each end cut to a horizontal plane (the foot flat on the
  floor, the top 25mm below the beam's top). Each leg stands on the outside of the beam, its inner edge let into
  the beam's side by a seat 13mm wide under the beam (a joint written out with meeting() and Cut: the kit's joints need
  a square corner and the leg leans); two bolts through the leg pair and the beam clamp it. Each leg has a port
  `foot`, load up, on the floor;
- tie rails: 2 x 89 x 38 x 225mm, flat, one across each leg pair at 230mm, in a dado in each leg (about a third of its thickness,
  11.4mm at the rail's middle and 17.6mm at its deepest corner because the leg leans), threaded-rod tied;
- hardware, bought in, steel, modelled as its holes (clearance(M8): 9mm) and the bolt standing in them: per horse 4 x M8 x 100
  carriage bolts (two through each leg pair and the beam), 2 x M8 x 300 threaded rods (through each leg pair and
  its rail); with 8 washers and 8 nuts for the bolts and 4 washers and 4 nuts for the rods, all galvanised. The
  heads, nuts and washers are not modelled.
Bill of materials for the pair: 2 beams, 8 legs, 4 rails (2x4 pine, about 8.5m in all), 8 M8x100 carriage bolts,
4 M8x300 threaded rods, 24 M8 nuts and 24 M8 washers.

Loads: the board's weight bears down on the beam's top, the beam bears on each leg's seat, and each leg's foot bears
on the floor (a free-standing object: every stated load is where a part meets another or the floor). Each leg is
mainly in compression along its length; the tie rail takes the spread (tension) between each pair.

Departures from a skill's convention, and why:
- making-joints is for boxes and carcasses: this has no box corner, shelf, bottom, back or lid, so those items do not
  apply. Its rule that a joint is a kit joint other than a plain butt is met with joints written out (the seat, the dado
  for the rails): the kit refuses them, "the wood kit's joints need a square corner", because the legs lean in two
  planes, so they are meeting() and Cut, as the skill says to do.
- the skill's joints are glued; these are bolted and not glued, so a leg can be replaced and no end grain depends on glue.
- the leg's seat is only 13mm wide (a shallow seat bearing on the beam's underside) and the cheek that stays beside the
  beam is 16mm thick where the bolts pass; the bolts clamp it, the seat bears. That is thin timber: a heavier design
  would use a 2x6 beam, and the user asked for 2x4.
"""
import math

from aicad import (Angle, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Length, Part, Sketch, Tool, check,
                   clearance, deg, meeting, mm, no_interference)
from aicad.kits import wood

M8 = Bolt(name="M8", d=8 * mm, head_d=13 * mm, head_h=5 * mm, nut_af=13 * mm, nut_h=6.5 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})  # ISO 273 fine, medium, coarse


def leg_axis(alpha_deg, beta_deg):
    """The leg's axis d (top to foot) in the horse's axes, and the world's up as the leg sees it.

    A frame whose normal is near the z axis has v = +y projected on it, u = v x n (aicad help frames)."""
    ta, tb = math.tan(math.radians(alpha_deg)), math.tan(math.radians(beta_deg))
    n = math.sqrt(ta * ta + tb * tb + 1)
    d = (tb / n, ta / n, -1 / n)
    v = (-d[1] * d[0], 1 - d[1] * d[1], -d[1] * d[2])
    ln = math.sqrt(sum(t * t for t in v))
    v = tuple(t / ln for t in v)
    u = (v[1] * d[2] - v[2] * d[1], v[2] * d[0] - v[0] * d[2], v[0] * d[1] - v[1] * d[0])
    return d, (u[2], v[2], d[2])


class Leg(Part):
    """A 2x4 leg, the 89mm face across the beam's length (x), the 38mm across it (y), leaning outward along its
    length by alpha (across the beam) and beta (along it); its top and its foot are cut to horizontal planes."""

    width: Length = 89 * mm
    thickness: Length = 38 * mm
    alpha: Angle = 14 * deg
    beta: Angle = 8 * deg
    start_z: Length = 730 * mm  # the blank starts here, above the top
    top_z: Length = 675 * mm  # where the top is cut (the foot is cut at 0)

    def build(self):
        d, up = leg_axis(self.alpha / deg, self.beta / deg)
        c = -d[2]
        s_top = (self.start_z - self.top_z) / c
        s_foot = self.start_z / c
        self.stock = Box(self.width, self.thickness, s_foot + 60 * mm)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, s_top), normal=(-up[0], -up[1], -up[2]))
        self.top_trim = Extrude(Sketch.rect(400 * mm, 400 * mm).on(self.top_plane), 200 * mm, cut=True)
        self.foot_plane = Datum.frame(at=(0 * mm, 0 * mm, s_foot), normal=up)
        self.foot_trim = Extrude(Sketch.rect(400 * mm, 400 * mm).on(self.foot_plane), 200 * mm, cut=True)
        self.port("foot", self.foot_trim.start, load=up)  # the floor holds the leg up, along its horizontal foot


class Beam(Part):
    length: Length = 1000 * mm
    width: Length = 38 * mm
    depth: Length = 89 * mm

    def build(self):
        self.stock = Box(self.length, self.width, self.depth)
        self.port("top", self.stock.top, load="down")  # the board and the person bear down on it
        self.port("seat", self.stock.bottom, load="up")  # the legs hold it up


class Rail(Part):
    width: Length = 89 * mm
    length: Length = 200 * mm
    thickness: Length = 38 * mm

    def build(self):
        self.stock = Box(self.width, self.length, self.thickness)
        # each leg's dado floor presses on the rail's end, toward its middle: the rod clamps it there
        self.port("end_n", self.stock.back, load="-y")
        self.port("end_s", self.stock.front, load="+y")


class BoltHole(Tool):
    diameter: Length = 9 * mm
    length: Length = 100 * mm

    def build(self):
        self.body = Cylinder(self.diameter / 2, self.length)


class SteelBolt(Part):
    process = "none"
    material = "steel"
    diameter: Length = 8 * mm
    length: Length = 100 * mm

    def build(self):
        self.shank = Cylinder(self.diameter / 2, self.length)


class Sawhorse(Assembly):
    TIE = True  # a tie rail and rod across each pair of legs
    height: Length = 700 * mm  # floor to the beam's top (given)
    beam_length: Length = 1000 * mm
    stock_w: Length = 89 * mm  # a 2x4's finished size
    stock_t: Length = 38 * mm
    alpha: Angle = 14 * deg  # the legs' lean across the beam
    beta: Angle = 8 * deg  # and along it
    leg_in: Length = 450 * mm  # the legs' centre lines at the beam's underside, from its middle
    seat_gap: Length = 6 * mm  # the two legs of a pair at the beam's underside: this each side of the beam's middle
    crown: Length = 25 * mm  # the legs stop this far below the beam's top
    rail_z: Length = 230 * mm  # the tie rails' middle

    def build(self):
        al, be = math.radians(self.alpha / deg), math.radians(self.beta / deg)
        ta, tb = math.tan(al), math.tan(be)
        t, w = self.stock_t, self.stock_w
        under = self.height - w  # the beam's underside: the legs' seat
        dado = 0.9 * wood.dado_depth(t)  # at the rail's middle; the leg's lean makes it deeper above, shallower below
        self.beam = Beam(length=self.beam_length, width=t, depth=w).at(0 * mm, 0 * mm, under)
        half = t / 2 / math.cos(al)  # half a leg's thickness along y, in a horizontal slice
        top = self.height + 30 * mm  # the leg blanks start here and are cut back to the crown
        legs, rails = {}, {}

        def leg_x(sx, z):  # the leg's centre line at height z
            return sx * (self.leg_in + tb * (under - z))

        def outer_y(z):  # the legs' outer face at height z
            return self.seat_gap + 2 * half + ta * (under - z)

        if self.TIE:
            y_in = self.seat_gap + ta * (under - self.rail_z)  # the legs' inner faces at the rail's middle
            for sx, tag in ((1, "e"), (-1, "w")):
                rail = Rail(width=w, length=2 * (y_in + dado), thickness=t).at(leg_x(sx, self.rail_z), 0 * mm,
                                                                               self.rail_z - t / 2)
                setattr(self, f"rail_{tag}", rail)
                rails[tag] = rail
        for sx in (1, -1):
            for sy in (1, -1):
                tag = "e" if sx > 0 else "w"
                name = f"leg_{tag}{'n' if sy > 0 else 's'}"
                d, up = leg_axis(sy * math.degrees(al), sx * math.degrees(be))
                cx, cy = sx * self.leg_in, sy * (self.seat_gap + half)
                rise = top - under
                p = (cx - d[0] * rise / -d[2], cy - d[1] * rise / -d[2], top)
                setattr(self, name + "_plane", Datum.frame(at=p, normal=d))
                leg = Leg(width=w, thickness=t, alpha=sy * self.alpha, beta=sx * self.beta, start_z=top,
                          top_z=self.height - self.crown).on(getattr(self, name + "_plane"))
                setattr(self, name, leg)
                legs[name] = leg
                # the seat: the leg's inner edge let into the beam's side, resting under it
                setattr(self, f"seat_meets_{name}", meeting(self.beam, leg))
                setattr(self, f"seat_{name}", Cut(leg, by=getattr(self, f"seat_meets_{name}")))
                if self.TIE:  # the rail housed across the leg's inner face
                    setattr(self, f"dado_meets_{name}", meeting(rails[tag], leg))
                    setattr(self, f"dado_{name}", Cut(leg, by=getattr(self, f"dado_meets_{name}")))
        self.legs, self.rails = legs, rails
        # the hardware: two carriage bolts through each pair of legs and the beam, a threaded rod through each pair
        # of legs and its rail; each is its hole (cut in what it passes through) and the bolt standing in it
        self.hardware = {}
        fixings = []
        bolt_z = self.height - 50 * mm
        for sx in (1, -1):
            tag = "e" if sx > 0 else "w"
            for k, dx in enumerate((-22 * mm, 22 * mm)):
                fixings.append((f"bolt_{tag}{k}", tag, leg_x(sx, bolt_z) + dx, bolt_z, 100 * mm, [self.beam]))
            if self.TIE:
                fixings.append((f"rod_{tag}", tag, leg_x(sx, self.rail_z), self.rail_z,
                                2 * outer_y(self.rail_z) + 20 * mm, [rails[tag]]))
        for name, tag, x, z, length, extra in fixings:
            setattr(self, name + "_plane", Datum.frame(at=(x, -length / 2, z), normal="+y"))
            plane = getattr(self, name + "_plane")
            hole = BoltHole(diameter=clearance(M8), length=length).on(plane)
            setattr(self, name + "_hole", hole)
            targets = [leg for lname, leg in legs.items() if lname[4] == tag] + extra
            for i, target in enumerate(targets):
                setattr(self, f"{name}_cut{i}", Cut(target, by=hole))
            bolt = SteelBolt(diameter=M8.d, length=length).on(plane)
            setattr(self, name, bolt)
            self.hardware[name] = bolt

    def checks(self):
        t, w = self.stock_t / mm, self.stock_w / mm
        al, be = math.radians(self.alpha / deg), math.radians(self.beta / deg)
        ta = math.tan(al)
        height, under = self.height / mm, (self.height - self.stock_w) / mm
        for leg in self.legs.values():
            yield no_interference(leg, self.beam)
            for rail in self.rails.values():
                yield no_interference(leg, rail)
            for bolt in self.hardware.values():
                yield no_interference(bolt, leg)
        yield check("each pair of legs is tied across by a rail on a rod, so it cannot spread under the load",
                    len(self.rails) == 2)
        yield check("legs splay 10 to 20deg across and 5 to 12deg along the beam (typical sawhorse)",
                    10 <= self.alpha / deg <= 20 and 5 <= self.beta / deg <= 12)
        # not tipping: the feet's outer edge against the height
        foot_half = self.seat_gap / mm + t / math.cos(al) + ta * under
        yield check("it tips sideways only past 14deg (the feet's reach over the height; typical sawhorse stance)",
                    math.degrees(math.atan(foot_half / height)) >= 14)
        # the weight: a 100kg person, x1.5 for leaning and bumping, all on the middle of one beam
        load = 150 * 9.81  # N
        span = 2 * self.leg_in / mm
        stress = load * span / 4 / (t * w * w / 6)  # MPa
        sag = load * span ** 3 / (48 * 8000 * t * w ** 3 / 12)  # mm, E = 8000 MPa
        yield check("beam bends under 150kg at mid-span (100kg x1.5) at 8 MPa or less (typical softwood design)",
                    stress <= 8)
        yield check("beam sags under 150kg at mid-span by at most span/200 (typical)", sag <= span / 200)
        seat = (t / 2 - self.seat_gap / mm) * w / math.cos(be)  # each leg's bearing under the beam, mm2
        yield check("each seat carries a quarter of 150kg at 2.5 MPa or less across the grain (typical softwood)",
                    load / 4 / seat <= 2.5)
        # the housings and the bolts' edges
        mean = 0.9 * wood.dado_depth(self.stock_t) / mm
        lean = ta * t / 2 + ta * math.tan(be) * w / 2  # the leg's inner face moves this far across the rail's corners
        yield check("the rail's housing is between 5mm and half the leg's thickness at its corners (a dado a third, "
                    "at most half: kit limit)", 5 <= mean - lean and mean + lean <= t / 2)
        bolt_z = height - 50
        outer = self.seat_gap / mm + t / math.cos(al) + ta * (under - bolt_z)
        yield check("the cheek beside the beam is 12mm or more where the bolts pass (typical)", outer - t / 2 >= 12)
        yield check("the bolts are 3 diameters (24mm) or more from the beam's edges and the leg's top",
                    min(bolt_z - under, height - bolt_z, (height - self.crown / mm) - bolt_z) >= 3 * 8)
        yield check("the bolts are 2 diameters (16mm) or more from the leg's edges", self.stock_w / mm / 2 - 22 >= 2 * 8)


class SawhorsePair(Assembly):
    HORSE = Sawhorse
    spacing: Length = 1000 * mm  # beam to beam

    def build(self):
        self.near = self.HORSE().at(0 * mm, -self.spacing / 2)
        self.far = self.HORSE().at(0 * mm, self.spacing / 2)

    def checks(self):
        yield no_interference(self.near, self.far)
        yield check("a 1220mm sheet laid across rests on both beams (spacing + beam < 1220; assumed sheet width)",
                    self.spacing + 38 * mm < 1220 * mm)


__main_part__ = SawhorsePair
