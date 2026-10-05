"""A pair of sawhorses from ordinary 2x4 pine, 700mm high, for cutting sheets of plywood in the driveway: a
2x4 beam on edge housed in the heads of two leaning A-frame ends, the pair standing 1000mm apart.

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or
fold under me."):
- purpose: a pair of work supports; a board or a sheet lies across both beams while it is cut (given);
- what it carries: a person's weight leaning on a board across them: 100kg plus the push, 1.5kN, taken as all on
  one horse's beam at mid-span, the worst case (assumed; the user gave "my weight", not a number);
- height: about 700mm, floor to the top of the beam (given: 700mm);
- timber: ordinary 2x4, taken as planed softwood 38 x 89mm (assumed, the usual size of "2x4" in metric: the nominal
  2 x 4in is sold as 38 x 89mm), pine (given: the brief's material), process "none" (joinery);
- must not wobble or fold: four feet cut flat in one plane, a wide stance and a rung across each A-frame; it is
  fixed, not hinged (given);
- plain or fancy: plain, a workshop horse, screwed and glued, no finish (assumed);
- fixings: wood screws, 5 x 70mm to lap one board on another, 5 x 120mm for the beam; PVA glue on the laps and
  in the beam's seats (assumed: the user named none);
- beam length 1000mm and horses 1000mm apart, so a 1220mm-wide sheet lies across both with a little overhang
  (assumed);
- tools: a hand or mitre saw, a drill, a screwdriver (assumed).

Options considered:
- A. Trestle: each end an A-frame of a head, two splayed legs and a rung; the beam on edge housed in the heads;
  the frames leaning outward along the horse (8deg), so the legs splay in both directions (chosen).
- B. The same with the frames upright (lean 0deg): a plain flat A at each end. Both A and B are modelled, B by
  `-o lean=0deg`, and `aicad compare parts/sawhorse.py --option "vertical parts/sawhorse.py -o lean=0deg"`
  gives, per horse: the inner feet 920mm apart along the beam in A against 740mm in B; mass 9644g against
  9555g (+0.9%); the same 18 parts in the pair and 43 of 43 checks in both; B's legs are square to the beam and
  simpler to cut, A's lean puts the feet wider than the heads and makes each end an A in the side view as well
  as in the end view, so the horse cannot be pushed over lengthways or racked along the beam with only the
  seats and screws resisting. A is chosen for the stance, for 90g.
- C. Four legs screwed to the beam's two faces (no frames): rejected, the feet would stand 38 + 2 x 38mm apart
  across the horse: it rocks sideways. Not modelled.
- D. A folding horse on hinges or a pinned scissor leg: rejected, the user said it must not fold.
- E. A plywood gusset in place of the head and rung: rejected, the user asked for 2x4.
Chosen A for wobble first: a 656mm stance across (0.94 of the height) and 958mm along it, feet outer edge to outer edge.

The pieces (one Part each; every part is pine, process none, from `project.toml` and its own class):
- Beam: a 2x4 on edge, 1000 x 38 x 89mm. The board bears on its top (the `board` port, load down).
- Head x 2 per horse: a 2x4 on edge across the top of the end frame, its ends cut parallel to the legs. It carries
  the beam in a housing 28mm deep, a third of the head's depth at most (written out as Cut(head, by=meeting(head,
  beam)), the kit has no joint for a beam seated across a board that is not square to it).
- Leg x 4 per horse: a 2x4 splayed 18deg across the horse, both ends cut parallel (horizontal in the frame's
  plane); the foot is sawn long and cut flat to the floor by the `Ground` tool, so all four feet are level.
- Rung x 2 per horse: a 2x4 across the legs at 230mm up the slope, ends cut to the legs' slope.
How they join: head, leg and rung are three boards in one frame: the head on the leg's inner face, the rung on its
outer face, the leg sandwiched between them, each lap glued and screwed with two 5 x 70 screws per leg per lap
(a 5.5mm shank hole through the head or rung, a 3.5mm pilot 32mm deep in the leg). The beam sits in the heads'
seats, glued, with one 5 x 120 screw down through it into each head (a 5.5mm shank hole in the beam, a 3.5mm pilot
31mm deep in the head).

Loads: the board puts the person's weight down on the beam's top (`board`, load down); the beam carries it
to the two heads' seats; the legs carry it to the floor in compression, the rung holds the legs from spreading
(a tie); each foot's cut face is a port with load up (the floor holds it up).

Bill of materials (per pair):
- 6 x 2.4m lengths of 38 x 89mm planed pine (2x4), cut: per horse a beam 1000mm and two legs 685mm from one
  length, two legs and two rungs 507mm from a second, two heads 295mm from a third;
- 32 x 5 x 70mm wood screws (the laps: per horse 2 frames x 2 legs x 2 laps x 2 screws = 16);
- 2 x 5 x 120mm wood screws (the beams, one into each head: 4);
- PVA wood glue for the laps and the beams' seats.

What aicad cannot do here, and what is built: aicad has no thread, so the screws are their holes (a shank hole in
the board over, a pilot in the board under) and no screw head or countersink is modelled; the housing is written
out with meeting() and Cut because the kit's joints need a square corner and the frames lean; no model of
bearing, shear, glue or timber strength: the beam's bending and deflection, a leg's buckling, the rung's pull,
the tip-over and the screws' capacity are `check()`s by hand formula in `checks()`, with the assumed load and the
typical values named.

Departures: the skill `making-joints` is for boxes and carcasses; nothing here is a box, a drawer, a shelf or a
lid, so its items answer "not applicable". The trestle's laps are screwed face to face and its beam seat is a
housing, as a maker would cut them; the kit's `wood.butt` is for an end on a board, and refuses a face lap.
`mounting-and-bracing` is listed for the load on each foot; nothing is hung on a wall.

    uv run aicad build parts/sawhorse.py --root <project>"""
import math

from aicad import (Angle, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Tool, check,
                   clearance, deg, gap, meeting, mm, no_interference)

T = 38 * mm  # a 2x4's real thickness
W = 89 * mm  # its real width
SCREW_LEN = 70 * mm  # the 5 x 70 wood screws that lap one board on another
LONG_SCREW_LEN = 120 * mm  # the 5 x 120 that holds the beam down into a head
# a 5mm wood screw has no catalog entry: its own Bolt gives clearance() the shank hole (5.5mm)
WOOD_SCREW = Bolt(name="5x70", d=5 * mm, head_d=10 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
                  clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 6 * mm})
PILOT = 3.5 * mm  # the pilot in the receiving board: 0.7 of the screw's diameter (softwood, typical)


def deg_of(a):
    return float(a / deg) * math.pi / 180


def pts(*p):
    """a polygon from its corners, in whichever order: aicad wants them counterclockwise"""
    area = sum(float(a[0] / mm) * float(b[1] / mm) - float(b[0] / mm) * float(a[1] / mm) for a, b in zip(p, p[1:] + p[:1]))
    return Sketch.polygon(points=list(p) if area > 0 else list(reversed(p)))


class Plank(Part):
    """Common to every member of an end frame: drawn flat in the frame's plane (u across, v up the slope),
    38mm thick along n."""
    process = "none"
    material = "pine"
    top: Length = 647 * mm  # v of the head's top, up the slope from the floor line
    spread: Angle = 18 * deg  # each leg's splay from the slope, across the horse
    gap: Length = 25 * mm  # the legs' inner top corners stand this far off the centre line
    low: Length = 230 * mm  # the rung's lower edge
    HAND = 1

    def slope(self):
        return math.tan(deg_of(self.spread))

    def leg_width(self):
        return W / math.cos(deg_of(self.spread))

    def edge(self, v):
        """u of the legs' outer edge at height v"""
        return self.gap + self.leg_width() + (self.top - v) * self.slope()

    def centre(self, v):
        """u of a leg's centre line at height v"""
        return self.gap + self.leg_width() / 2 + (self.top - v) * self.slope()

    def head_screws(self):
        """where the head's two screws per leg go, (u, v)"""
        vs = (self.top - 25 * mm, self.top - 65 * mm)
        return [(s * self.centre(v), v) for v in vs for s in (1, -1)]

    def rung_screws(self):
        vs = (self.low + 22 * mm, self.low + 67 * mm)
        return [(s * self.centre(v), v) for v in vs for s in (1, -1)]


class Leg(Plank):
    drop: Length = 6 * mm  # sawn long: the horse cuts the foot flat to the floor, which a leaning frame meets at a slant

    def build(self):
        h = self.HAND
        d = (self.top + self.drop) * self.slope()
        w = self.leg_width()
        self.body = Extrude(pts((h * self.gap, self.top), (h * (self.gap + w), self.top),
                                (h * (self.gap + w + d), -self.drop), (h * (self.gap + d), -self.drop)), T)
        # pilots, blind in the leg: the head's screws enter its inner face, the rung's its outer face
        self.inner = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")  # u -x, v +y
        self.outer = Datum.frame(at=(0 * mm, 0 * mm, T), normal="+z")
        depth = SCREW_LEN - T
        mine = lambda pts_: [(p, v) for p, v in pts_ if p * h > 0 * mm]
        for i, (u, v) in enumerate(mine(self.head_screws())):
            self.add(f"head_pilot_{i}", Extrude(Sketch.circle(PILOT / 2).on(self.inner, offset=(-u, v)), depth, cut=True))
        for i, (u, v) in enumerate(mine(self.rung_screws())):
            self.add(f"rung_pilot_{i}", Extrude(Sketch.circle(PILOT / 2).on(self.outer, offset=(u, v)), depth, cut=True))


class LegLeft(Leg):
    HAND = -1


class Head(Plank):
    def build(self):
        v0 = self.top - W
        self.body = Extrude(pts((-self.edge(self.top), self.top), (self.edge(self.top), self.top),
                                (self.edge(v0), v0), (-self.edge(v0), v0)), T)
        self.outer = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        for i, (u, v) in enumerate(self.head_screws()):
            self.add(f"shank_{i}", Extrude(Sketch.circle(clearance(WOOD_SCREW) / 2).on(self.outer, offset=(-u, v)), T, cut=True))


class Rung(Plank):
    def build(self):
        v1 = self.low + W
        self.body = Extrude(pts((-self.edge(v1), v1), (self.edge(v1), v1),
                                (self.edge(self.low), self.low), (-self.edge(self.low), self.low)), T)
        self.outer = Datum.frame(at=(0 * mm, 0 * mm, T), normal="+z")
        for i, (u, v) in enumerate(self.rung_screws()):
            self.add(f"shank_{i}", Extrude(Sketch.circle(clearance(WOOD_SCREW) / 2).on(self.outer, offset=(u, v)), T, cut=True))


class Beam(Part):
    process = "none"
    material = "pine"
    length: Length = 1000 * mm

    def build(self):
        self.body = Box(self.length, T, W)  # a 2x4 on edge
        self.port("top", self.body.top, load="down")  # the board lies across it


class Ground(Tool):
    """the floor: legs are sawn long and cut by it, so every foot is flat and level"""

    def build(self):
        self.body = Box(3000 * mm, 3000 * mm, 100 * mm)


class Drill(Tool):
    """a hole's volume, to cut it where a part meets its neighbour"""
    diameter: Length = 5.5 * mm
    length: Length = 100 * mm

    def build(self):
        self.body = Cylinder(self.diameter / 2, self.length)


class Horse(Assembly):
    """One sawhorse: a beam, and an end frame (head, two legs, rung) at each end."""
    lean: Angle = 8 * deg  # each end frame leans outward from the beam's ends by this, so the feet reach past the heads
    spread: Angle = 18 * deg  # each leg's splay across the horse
    height: Length = 700 * mm  # floor to the top of the beam
    notch: Length = 28 * mm  # how far the beam sinks into each head
    overhang: Length = 130 * mm  # the beam's end past the head's top
    PERSON = 1500.0  # N, assumed: a 100kg person leaning, with the push, on one horse's beam at mid-span
    SIGMA = 8.0  # N/mm2, assumed allowable bending stress: C16 softwood, about 16 characteristic, with the load-duration and safety factors
    E_PINE = 8000.0  # N/mm2, assumed: C16's mean modulus
    SIDE_PUSH = 0.2  # of PERSON, assumed: a sideways shove at the beam's top
    SCREW_SHEAR = 600.0  # N, assumed: lateral capacity of one 5mm wood screw in softwood, typical

    def geometry(self):
        phi = deg_of(self.lean)
        c, s = math.cos(phi), math.sin(phi)
        bottom = self.height - W
        vt = (bottom + self.notch) / c
        x0 = 500 * mm - self.overhang + vt * s
        return phi, c, s, bottom, vt, x0

    def build(self):
        phi, c, s, bottom, vt, x0 = self.geometry()
        self.beam = Beam().at(0 * mm, 0 * mm, bottom)
        self.floor = Ground().at(0 * mm, 0 * mm, -100 * mm)
        self.board = self.port("board", self.beam.top, load="down")  # restated in the horse's axes: the board bears down
        for e, name in ((1, "r"), (-1, "l")):
            fr = Datum.frame(at=(e * x0, 0 * mm, 0 * mm), normal=(e * c, 0.0, s))
            setattr(self, f"frame_{name}", fr)
            kw = dict(top=vt, spread=self.spread)
            head = Head(**kw).on(fr, lift=-T)
            setattr(self, f"head_{name}", head)
            kl = dict(kw, drop=T * math.tan(phi) + 1 * mm)
            legs = (Leg(**kl).on(fr), LegLeft(**kl).on(fr))
            setattr(self, f"leg_{name}1", legs[0])
            setattr(self, f"leg_{name}2", legs[1])
            rung = Rung(**kw).on(fr, lift=T)
            setattr(self, f"rung_{name}", rung)
            # the beam sits in a housing in the head: the head is cut by the beam's overlap with it
            m = meeting(head, self.beam)
            setattr(self, f"seat_{name}", m)
            setattr(self, f"notch_{name}", Cut(head, by=m))
            # each leg laps the head's inner face and the rung's: screwed, nothing cut but the screws' holes
            for k, leg in enumerate(legs, 1):
                setattr(self, f"hl_{name}{k}", meeting(head, leg))
                setattr(self, f"rl_{name}{k}", meeting(rung, leg))
            # the long screw: down through the beam, into the head below its seat
            xs = e * (x0 - bottom * math.tan(phi) - T / (2 * c))
            shank = Drill(diameter=clearance(WOOD_SCREW), length=W + 2 * mm).at(xs, 0 * mm, bottom - 1 * mm)
            pilot = Drill(diameter=PILOT, length=LONG_SCREW_LEN - W).at(xs, 0 * mm, bottom - (LONG_SCREW_LEN - W))
            setattr(self, f"shank_{name}", shank)
            setattr(self, f"pilot_{name}", pilot)
            setattr(self, f"beam_shank_{name}", Cut(self.beam, by=shank))
            setattr(self, f"head_pilot_{name}", Cut(head, by=pilot))
            for k, leg in enumerate(legs, 1):  # the feet: cut flat by the floor, the floor holds them up
                cut = Cut(leg, by=self.floor)
                setattr(self, f"flat_{name}{k}", cut)
                self.port(f"foot_{name}{k}", cut.faces, load="up")

    # numbers the checks read, in mm and N
    def span(self):
        phi, c, s, bottom, vt, x0 = self.geometry()
        return 2 * float((x0 - bottom * math.tan(phi) - T / (2 * c)) / mm)  # between the two seats' middles

    def leg_len(self):
        """a leg's length as sawn, along its edges (long by the drop the floor cuts away)"""
        phi, c, s, bottom, vt, x0 = self.geometry()
        drop = float((T * math.tan(phi) + 1 * mm) / mm)
        return (float(vt / mm) + drop) / math.cos(deg_of(self.spread))

    def rung_len(self):
        """the rung's longest edge"""
        phi, c, s, bottom, vt, x0 = self.geometry()
        return 2 * (25 + float(W / math.cos(deg_of(self.spread)) / mm)
                    + (float(vt / mm) - 230) * math.tan(deg_of(self.spread)))

    def foot_across(self):
        """the feet's outer edges, across the horse"""
        phi, c, s, bottom, vt, x0 = self.geometry()
        t = math.tan(deg_of(self.spread))
        w = float(W / math.cos(deg_of(self.spread)) / mm)
        return 2 * (25 + w + float(vt / mm) * t)

    def foot_along(self):
        phi, c, s, bottom, vt, x0 = self.geometry()
        return 2 * float(x0 / mm) + float(T / mm) / c  # the feet's outer edges, along the beam

    def checks(self):
        h = float(self.height / mm)
        w, t = float(W / mm), float(T / mm)
        span = self.span()
        z_mod = t * w * w / 6  # mm3
        i_mod = t * w ** 3 / 12  # mm4
        m = self.PERSON * span / 4  # N.mm, a point load at mid-span
        legs = [self.leg_r1, self.leg_r2, self.leg_l1, self.leg_l2]
        for leg in legs:
            yield no_interference(self.beam, leg)
        for name in "rl":
            yield no_interference(getattr(self, f"leg_{name}1"), getattr(self, f"leg_{name}2"))
            yield no_interference(getattr(self, f"head_{name}"), getattr(self, f"rung_{name}"))
        yield check(f"beam bending: a {self.PERSON:.0f}N person (assumed) at mid-span of the {span:.0f}mm between the seats "
                    f"stays under {self.SIGMA:.0f}N/mm2 (C16, typical)", m / z_mod <= self.SIGMA)
        yield check(f"beam deflection: under {self.PERSON:.0f}N at mid-span is at most span/300 (typical)",
                    self.PERSON * span ** 3 / (48 * self.E_PINE * i_mod) <= span / 300)
        # a leg takes a quarter of the load along its length; Euler buckling about its thin axis, pinned at both ends
        axial = self.PERSON / 4 / math.cos(deg_of(self.spread))
        euler = math.pi ** 2 * self.E_PINE * (w * t ** 3 / 12) / self.leg_len() ** 2
        yield check(f"leg buckling: Euler load of a {self.leg_len():.0f}mm leg is at least 10x its {axial:.0f}N (typical factor)",
                    euler >= 10 * axial)
        # the rung ties the leg pair: the A-frame's thrust at the rung, from moments about the head
        q = self.PERSON / 2  # one frame's share
        t_rung = q / 2 * math.tan(deg_of(self.spread)) * float(self.geometry()[4] / mm) / (float(self.geometry()[4] / mm) - 230 - w / 2)
        yield check(f"rung tie: its {t_rung:.0f}N pull is taken by the 2 screws a leg has in it (600N each, typical)",
                    t_rung <= 2 * self.SCREW_SHEAR)
        yield check("legs splay 15 to 20deg across the horse (typical)", 15 <= float(self.spread / deg) <= 20)
        yield check("the frames lean 10deg or less along the horse (typical): more and the legs overhang the beam's ends", float(self.lean / deg) <= 10)
        across, along = self.foot_across(), self.foot_along()
        yield check(f"stance across the horse, {across:.0f}mm, is at least 3/4 of its height (typical)", across >= 0.75 * h)
        yield check(f"stance along the horse, {along:.0f}mm, is at least 3/4 of its height (typical)", along >= 0.75 * h)
        # tipping sideways about a foot's outer edge: weight of the person's share against a push at the beam's top
        yield check("tip-over: a sideways push of 20% of the load at the top (assumed) is held with a factor of 2 by "
                    "the weight on the feet's half stance", self.PERSON * across / 2 >= 2 * self.SIDE_PUSH * self.PERSON * h)
        yield check(f"the notch ({float(self.notch / mm):.0f}mm) is at most a third of the head's {w:.0f}mm depth (typical)",
                    self.notch <= W / 3)
        yield check("a 5 x 70 screw goes through a 38mm board and 25mm or more (5 diameters, typical) into the leg, "
                    "and stays 5mm short of its far face",
                    25 <= float((SCREW_LEN - T) / mm) <= t - 5)
        yield check("the beam is fixed by a 5 x 120 screw that reaches 25mm or more into the head", float((LONG_SCREW_LEN - W) / mm) >= 25)
        kerf = 3  # mm a cut
        yield check(f"every piece is cut from a 2.4m length, with 3mm kerfs: a horse's beam and 2 legs ({1000 + 2 * self.leg_len() + 3 * kerf:.0f}mm) "
                    f"from one, 2 legs and 2 rungs ({2 * self.leg_len() + 2 * self.rung_len() + 4 * kerf:.0f}mm) from another",
                    1000 + 2 * self.leg_len() + 3 * kerf <= 2400 and 2 * self.leg_len() + 2 * self.rung_len() + 4 * kerf <= 2400)


class Sawhorses(Assembly):
    """The pair, standing side by side with the beams parallel; the user's board (or sheet) lies across them."""
    lean: Angle = 8 * deg
    spread: Angle = 18 * deg
    pitch: Length = 1000 * mm  # beam to beam, assumed: a sheet of plywood 1220mm wide overhangs a little each side

    def build(self):
        self.a = Horse(lean=self.lean, spread=self.spread).at(0 * mm, -self.pitch / 2)
        self.b = Horse(lean=self.lean, spread=self.spread).at(0 * mm, self.pitch / 2)

    def checks(self):
        yield no_interference(self.a, self.b)


__main_part__ = Sawhorses
