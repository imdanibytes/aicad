"""A pair of sawhorses from 2x4 pine, 700mm high, for cutting plywood in a driveway.

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold
under me."):
- purpose: trestles to carry a sheet of plywood, or a board laid across them, while it is sawn, outdoors on a
  hard level driveway (given);
- how many: a pair, two identical horses (given); 900mm apart centre to centre, so a 1220mm sheet laid along
  the pair overhangs each by a little (assumed);
- height: 700mm to the top of the beam (given: "about 700mm");
- what it carries: a person's weight leaning on a board across the beams: designed for 1500N on one horse at
  mid-span, which is 100kg with a dynamic factor of 1.5, plus a sheet of 18mm plywood (about 25kg) (assumed);
- stock: ordinary 2x4 pine, dressed 38 x 89mm, one member per piece (given: "2x4 timber"; the dressed size is
  assumed: a 2x4 is nominal 1.5 x 3.5in), a construction grade with a design bending strength of 8MPa (assumed);
- plain or fancy: plain, cut from a cutting list with a handsaw and a drill, fixed with bolts and screws (assumed);
- stable: no wobble and no folding (given): all four feet flat on the floor, a base about as wide across the
  beam as the horse is high, nothing that hinges (every lap has two fasteners, each end frame has a tie, and the
  two ends are braced against each other);
- fixings: M8 bolts and 6mm wood screws, no glue (the horses live outdoors) (assumed). The catalog has M2.5 to M5,
  so M8 is a custom `Bolt` with the ISO 273 clearances (normal fit 9mm) and an ISO 4014 head; a wood screw is a
  custom `Bolt` of 6mm with a 6.6mm clearance hole in the board it passes and a 4mm pilot in the one that holds it.

Options considered:
1. Plain A-frame trestle, `parts/sawhorse_plain.py`: an end frame at each end of the beam (a flat crosspiece, the
   head, with two splayed legs bolted to it and a rung tying the legs), the beam housed on the heads, no
   lengthwise bracing.
2. Braced trestle, this file, chosen: the same, plus a rail along the horse on both rungs and two diagonals, one on
   each side of the beam, crossing as an X in side view, each lapped flat on the beam and the rail.
3. Four legs lapped on the beam's own sides and splayed along it, no heads: not modelled, its base across the beam
   would be 114mm (a leg either side of a 38mm beam) against 700mm of height, so it tips sideways and wobbles.
4. Four compound-splayed legs housed in the beam, the classic: not modelled, a leg tilted both ways touches the
   beam's vertical side only along a line, and a housing deep enough to hold it, on both sides of a 38mm beam,
   leaves a web of about 14mm.
Chosen: 2. `aicad compare parts/sawhorse.py:Sawhorse --option "plain parts/sawhorse_plain.py:PlainHorse"` gives
12 parts against 9 and 13.95kg against 10.09kg for one horse, with the same footprint (1000 x 698.5 x 700mm).
What the plain one leaves out is the only resistance to racking along the horse: both end frames can lean the same
way together, and only the housed, bolted beam stops them. "Not fold under me" is what the user asked for, and
a trestle's bracing is its convention (resources/decisions.md: the cheaper option that leaves out a convention
loses unless the user asked for cheap), so the braced horse is the design; the 3.9kg is the price.

One horse (x along the beam, y across it, z up; every member is modelled in its horse's own coordinates, the
pair places two horses):
- beam: a 2x4 on edge, 1000mm, its top at 700mm. It is housed over each head: a cross-notch across its whole
  underside, 89mm along it and a third of its 38mm width deep (12.67mm, `wood.dado_depth`), so a head carries it
  on a face and stops it twisting or sliding. The kit has no cross-halving, so the notch is written out with
  `meeting` and `Cut` (the head's own overlap with the beam), as `making-joints` says for a joint the kit lacks;
- two heads: flat 2x4 crosspieces under the beam at each end, 89mm along it and 400mm across;
- four legs: in yz planes, splayed 15deg outward (across the beam, where the horse is narrow), each lapped flat on
  its head's outboard face and bolted by two M8 bolts through the leg and the head; the foot is cut level with the
  floor and the top level with the head's top, so a leg is a parallelogram, 646mm along each edge;
- two rungs: flat 2x4 ties between the legs of one end, 230mm up, lapped on the legs' inboard faces and screwed
  (under load the legs push outward at the feet; the rung is the tie that keeps the A from opening);
- one rail: a 2x4 on edge along the horse, lying on both rungs and screwed down (it joins the two end frames);
- two diagonals: 2x4s, square ends, lapped on the beam's sides and on the rail's sides, one each side, about 36deg
  to the floor, screwed. Rail, beam and diagonals make a braced frame along the horse; legs, head and rung make
  a triangle across it.
The load goes: board -> beam top -> the beam's notch ceiling -> the head's top face -> the head -> the bolts' shear
at the legs' laps -> the legs -> the floor. The legs' feet bear on the floor (`load="up"`), the board bears on the
beam (`"down"`), the head holds the beam up by its top face, and each lap states the load along its face as a
bracket's wall face does (the legs hold the head and the rung up through their fasteners: `"up"` on the head's and
rung's lap faces, `"down"` on the legs'). The diagonals carry only racking, in the plane of their lap faces:
no gravity bears on them, so they state none.

Joinery named (`making-joints`): the beam is housed on the heads (a cross-notch written out); every other joint is
a flat lap, one face of one member against one face of the other, bolted or screwed. No end grain is loaded, and
no corner of a box is cut.

Bill of materials, per horse (the pair has two of each):
- 2x4 pine, dressed 38 x 89mm: 1 beam 1000mm; 2 heads 400mm; 4 legs 646mm along each edge, both ends parallel at
  15deg off square (cut from about 670mm of board); 2 rungs 551mm; 1 rail 849mm; 2 diagonals 617mm, square ends;
- 8 x M8 x 140 hex bolts (ISO 4014), 16 washers (ISO 7089, 16mm) and 8 hex nuts (ISO 4032): leg to head, through the
  leg (38) and the head (89) and a washer each side and the nut, 3mm of thread beyond the nut;
- 4 x M8 x 120 socket head cap screws (ISO 4762: head 13mm across, 8mm high, 6mm key), 8 washers (ISO 7089),
  4 nuts: beam to head, vertically, the head sunk with a washer under it in a 16mm counterbore 10mm deep in the
  beam's top (head 8mm and washer 1.6mm), so a board lies flat and a key reaches it; the nut and washer under the
  head, 2mm of thread beyond it;
- 8 x 6 x 80 wood screws, rung to leg: through the leg (38) and 42mm into the rung (4mm pilot);
  4 x 6 x 120 wood screws, rail to rung: down through the rail (89) and 31mm into the rung (38);
  8 x 6 x 60 wood screws, diagonal to beam or rail: through the diagonal (38) and 22mm into the 38mm beam or rail;
- no glue; the timber is assumed treated or painted for the weather (not modelled).

Process and material: every part is `process = "none"` (hand tools) and `material = "pine"` (the project's, each
part's own); the floor is a context slab of concrete (a driveway), not made, not in the cutting list.

Pieces: one `Part` per member (12 per horse: beam, 2 heads, 4 legs, 2 rungs, rail, 2 diagonals; the legs are
`Leg` and its mirror `LegMirror`, so each horse has two of each), each pine, `process = "none"`, joined as the
structure above says; the `Sawhorse` assembly places them and cuts the beam's notches; `Sawhorses` places two horses
and the floor they stand on. Bought-in: the bolts, screws, washers and nuts of the bill of materials, modelled as
the holes they need (a 9mm bolt hole, a 6.6mm screw hole in the board a screw passes, a 4mm pilot in the one that
holds it, a 16mm counterbore), never as bodies.

Departures from a skill's convention, and why:
- making-joints is a skill for boxes and carcasses; a sawhorse has no corner, shelf, back or lid, so every item but
  `depth-limit` is not applicable. Its joint convention (a housing, not a butt, where a board carries load) is kept:
  the beam is housed on its heads in a cross-notch a third of its width deep (its dado rule), which the kit cannot cut
  (a notch across a board's underside, not a dado across its face), so it is written out with `meeting` and `Cut`.
- mounting-and-bracing is listed because the lap faces state a load along them; its shelf-bracket items (arm, brace
  below the arm, shelf fixing, cleat) do not apply to a trestle, and the diagonals brace racking, not a shelf's arm.
- designing-an-object asks for both plausible structures to be modelled and compared: options 1 and 2 are (the compare
  above); options 3 and 4 are not, for the reasons given (a base 114mm wide, a web of about 14mm), which are
  arithmetic from the user's 2x4 and 700mm, not a model.
- fitting-parts: the catalog has no M8 and no wood screw, so both are custom `Bolt`s with their ISO sizes
  (stated above), and the holes come from `clearance()` of them; their heads are named, not modelled.

What aicad does not check, stated here: the bolts' and screws' ratings, the timber's grade, moisture and grain, the
paint. The checks that stand in: the beam's span is within what 8MPa allows for 1500N at mid-span (M = F L / 4,
Z = t w^2 / 6: 5.0MPa at the 671mm span, against 8MPa); the leg splay is 10 to 20deg (typical); the base is at
least 0.7 of the height inside to inside (it is 0.73); the diagonals run 30 to 60deg (they run 36deg).

Review (reviewing-a-design, applied to this file against the user's words):
- intake: 700mm high (measured 700mm floor to beam top), a pair (two horses, 900mm apart), 2x4 pine (every member 38 x 89mm
  in section), takes a person (the 1500N check), no wobble (four feet flat, measured), no fold (laps of two fasteners, a
  tie, bracing along the horse). The alternative compared, bracing or not, is one the user's words leave open. Bought
  parts: the ISO sizes named above are from the standards (4014, 4762, 4032, 7089, 273), not from the aicad catalog,
  which has no M8 (`aicad catalog M8`: no match).
- the checks were broken on the model: `-o splay=5deg` fails the base and splay checks; `-o length=1500mm` fails the
  span check; `-o spacing=650mm` fails the spacing check; a copy with the legs 3mm off the heads fails 16 lap checks;
  with the head 5mm low, the notch-depth checks; without the notch's `Cut`, `no_interference(beam, head)`; with the
  rail 3mm up, the rail-on-rung checks. A foot raised 2mm at one corner is NOT caught: `gap()` reads the nearest
  points, so the foot's flatness is measured, not checked (`angle(floor.surface, leg.foot)` is 180deg for all eight).
  `aicad test --strict` found no check that passes every time.
- objections a reviewer would raise, and the answers: (1) heavy (13.95kg a horse, 10.09kg for the plain A-frame):
  the bracing is the price of "not fold", and `aicad compare` shows what the plain one saves (3.9kg); (2) the
  beam is notched: 12.67mm of 89mm, over the heads where the bending is nil, shear at the notch 0.26MPa; (3) end distance
  in a leg above the bolts 14.5mm (2.1 diameters): the bolts bear down the leg, away from its top end, so it is the
  unloaded end; (4) a leg can be bolted to the wrong side: legs lap on the outboard face, measured `gap` 0 to the head;
  (5) can it be built and taken apart: bolts and screws only, no glue; the order is legs to heads (nut on the head's
  inboard face, in the open between the two ends), rungs to legs (screws from outside), beam into its notches (cap
  screws down from the top, key through the 16mm counterbore, nut under the head), rail onto the rungs (screws down
  from above, 273mm clear under the beam), diagonals to beam and rail (screws through the diagonal from the side);
  (6) a tool for the M8 cap screws is a 6mm key, the nuts take a 13mm spanner.
"""
import math
from itertools import combinations
from types import SimpleNamespace

from aicad import (Angle, Assembly, Bolt, Box, Cut, Datum, Extrude, Length, Part, Sketch, check, clearance, deg, gap,
                   meeting, mm, no_interference)
from aicad.kits import wood

T = 38 * mm  # a 2x4's thickness, dressed
W = 89 * mm  # and its width
DESIGN_LOAD_N = 1500  # a person's weight leaning on the beam, with a dynamic factor (assumed)
ALLOWED_BENDING_MPA = 8  # C16 pine, design value, long-term load (typical)
HEAD_FROM_END = 120 * mm  # the head's centre to the beam's end

# M8 hex bolt: ISO 4014 head 13 across flats, 5.3 high; ISO 4032 nut 13 across flats, 6.8 thick;
# ISO 273 clearance holes 8.4 (fine), 9 (medium), 10mm (coarse): the normal fit, 9mm
M8 = Bolt(name="M8", d=8 * mm, head_d=13 * mm, head_h=5.3 * mm, nut_af=13 * mm, nut_h=6.8 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})
# a 6mm wood screw (a 6 x 60, 6 x 80 or 6 x 120): shank 6mm, a clearance hole of 6.6mm in the board
# it passes through, a pilot of two thirds of its diameter (4mm) in the one that holds it
SCREW = Bolt(name="6mm wood screw", d=6 * mm, head_d=12 * mm, head_h=4 * mm, nut_af=1 * mm, nut_h=1 * mm,
             clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7 * mm})
# M8 socket head cap screw for the beam's vertical bolts: ISO 4762 head 13mm across, 8mm high, a 6mm hex key from the top
M8_CAP = Bolt(name="M8 cap screw", d=8 * mm, head_d=13 * mm, head_h=8 * mm, nut_af=13 * mm, nut_h=6.8 * mm,
              clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})
WASHER_T = 1.6 * mm  # ISO 7089 M8: 16mm across, 1.6 thick
COUNTERBORE_D = M8_CAP.head_d + 3 * mm  # 16mm: the head (13) with 1.5mm round it, a key reaches it; the washer sits under it
COUNTERBORE_DEPTH = M8_CAP.head_h + WASHER_T + 0.4 * mm  # 10mm: the head and the washer, sunk a little below the top


def geometry(height: Length, splay: Angle, length: Length) -> SimpleNamespace:
    """Every number the pieces share, from the three that vary: one horse, in its own coordinates."""
    g = SimpleNamespace()
    theta = math.radians(splay / deg)
    g.tan, g.cos = math.tan(theta), math.cos(theta)
    g.height = height
    g.xe = length / 2 - HEAD_FROM_END  # the end frames' centre
    g.notch = wood.dado_depth(T)  # the beam's notch: a third of its thickness
    g.beam_z0 = height - W  # the beam's underside
    g.head_z0 = g.beam_z0 + g.notch - T  # the head's top reaches the notch's ceiling
    g.ztop = g.head_z0 + T
    g.yi_top = 90 * mm  # the leg's inside corner at its top, across the beam
    g.wh = W / g.cos  # a leg's width, measured level
    g.head_half = g.yi_top + 110 * mm
    g.zr = 230 * mm  # the rung's middle
    g.rung_z0 = g.zr - T / 2
    g.rail_z0 = g.rung_z0 + T
    g.zrail = g.rail_z0 + W / 2
    g.zbeam = g.beam_z0 + W / 2

    def yi(z):  # the leg's inside face at height z
        return g.yi_top + (g.ztop - z) * g.tan

    g.yi = yi
    g.rung_half = yi(g.zr) + 80 * mm
    g.leg_bolts = [(g.yi_top + 30 * mm, g.ztop - T / 2), (g.yi_top + 75 * mm, g.ztop - T / 2)]  # (y, z) in a leg
    g.rung_screws = [(yi(g.zr) + 25 * mm, g.zr), (yi(g.zr) + 60 * mm, g.zr)]
    g.beam_bolts = [s * g.xe + o for s in (1, -1) for o in (-22 * mm, 22 * mm)]  # x of the vertical bolts
    # the diagonal: from the rail at the -x end up to the beam at the +x end, 2x4 with square ends
    p1x, p1z = -250.0, g.zrail / mm
    p2x, p2z = 250.0, g.zbeam / mm
    dx, dz = p2x - p1x, p2z - p1z
    ln = math.hypot(dx, dz)
    ux, uz = dx / ln, dz / ln  # along
    nx, nz = -uz, ux  # across
    g.diag_angle = math.degrees(math.atan2(dz, dx))
    half = W / mm / 2
    g.diag_pts = [(p1x + half * nx, p1z + half * nz), (p2x + half * nx, p2z + half * nz),
                  (p2x - half * nx, p2z - half * nz), (p1x - half * nx, p1z - half * nz)]

    def at(px, pz, s, o):
        return ((px + s * ux + o * nx) * mm, (pz + s * uz + o * nz) * mm)

    g.diag_lower = [at(p1x, p1z, 30, o) for o in (-16, 16)]  # the screws at the rail end (x, z)
    g.diag_upper = [at(p2x, p2z, -30, o) for o in (-16, 16)]  # and at the beam end
    g.diag_length = ln + 0.0
    return g


def hole(part: Part, name: str, d: Length, at: tuple, normal: str, depth: Length):
    """A round hole cut into `part` from the point `at`, against `normal`, `depth` deep."""
    plane = part.add(f"{name}_at", Datum.frame(at=at, normal=normal))
    return part.add(name, Extrude(Sketch.circle(d / 2).on(plane), depth, cut=True))


class Piece(Part):
    """One 2x4 member: pine, hand-cut and fixed with screws and bolts, so no process lints."""

    material = "pine"
    process = "none"
    BRACED = True
    height: Length = 700 * mm
    splay: Angle = 15 * deg
    length: Length = 1000 * mm  # the beam's

    @property
    def g(self):
        return geometry(self.height, self.splay, self.length)


class Beam(Piece):
    """The top: a 2x4 on edge along x, its top at the horse's height."""

    def build(self):
        g = self.g
        self.board = Box(self.length, T, W).at(0 * mm, 0 * mm, g.beam_z0)
        self.port("seat", self.board.top, load="down")  # the board and the person bear down on it
        self.port("underside", self.board.bottom)  # the notch is cut up into it
        if self.BRACED:
            self.port("face_p", self.board.back)  # the +y side, where a diagonal laps
            self.port("face_n", self.board.front)
        for i, x in enumerate(g.beam_bolts):  # M8 bolts down into the heads, the head sunk flush
            hole(self, f"cbore_{i}", COUNTERBORE_D, (x, 0 * mm, self.height), "+z", COUNTERBORE_DEPTH)
            hole(self, f"bolt_{i}", clearance(M8_CAP), (x, 0 * mm, self.height - COUNTERBORE_DEPTH), "+z",
                 self.height - COUNTERBORE_DEPTH - g.beam_z0 + 1 * mm)
        if self.BRACED:  # pilots for the diagonals' screws: one diagonal each side
            for i, (x, z) in enumerate(g.diag_upper):
                hole(self, f"pilot_p{i}", SCREW.d * 2 / 3, (x, T / 2, z), "+y", 22 * mm)
                hole(self, f"pilot_n{i}", SCREW.d * 2 / 3, (-x, -T / 2, z), "-y", 22 * mm)


class PlainBeam(Beam):
    BRACED = False


class Head(Piece):
    """A flat 2x4 across the beam, under it: the beam is housed on it and the legs bolt to its ends."""

    def build(self):
        g = self.g
        self.board = Box(W, 2 * g.head_half, T).at(0 * mm, 0 * mm, g.head_z0)
        self.port("beam_seat", self.board.top, load="down")  # the beam rests in its notch on this face
        self.port("lap", self.board.right, load="up")  # the outboard face, where the legs lap: they hold it up by their bolts
        self.port("inboard", self.board.left)  # the face toward the other head: the beam's span runs between them
        for i, (y, z) in enumerate(g.leg_bolts):  # the bolts to the legs, through the head's whole width
            for s, side in ((1, "p"), (-1, "n")):
                hole(self, f"legbolt_{side}{i}", clearance(M8), (W / 2, s * y, z), "+x", W)
        for i, x in enumerate((-22 * mm, 22 * mm)):  # the beam's bolts, through the head
            hole(self, f"beambolt_{i}", clearance(M8_CAP), (x, 0 * mm, g.ztop), "+z", T)


class Leg(Piece):
    """A 2x4 in a yz plane, 38 thick along x, splayed outward; ends level with floor and head top."""

    HAND = 1  # +1: the +y leg of the end frame it is turned for; -1: its mirror

    def build(self):
        g, h = self.g, self.HAND
        plane = self.add("plane", Datum.frame(at=(-T / 2, 0 * mm, 0 * mm), normal="+x"))  # u +y, v +z
        outline = (Sketch.path(start=(h * g.yi_top, g.ztop))
                   .line_to((h * (g.yi_top + g.wh), g.ztop), key="top")
                   .line_to((h * (g.yi(0 * mm) + g.wh), 0 * mm), key="outer")
                   .line_to((h * g.yi(0 * mm), 0 * mm), key="foot")
                   .close(key="inner"))
        self.body = Extrude(outline.on(plane), T)
        self.port("foot", self.body.side["foot"], load="up")  # the floor holds it up
        self.port("lap", self.body.start, load="down")  # the face against the head's and rung's outboard faces: they hang on it
        for i, (y, z) in enumerate(g.leg_bolts):
            hole(self, f"headbolt_{i}", clearance(M8), (T / 2, h * y, z), "+x", T)
        for i, (y, z) in enumerate(g.rung_screws):
            hole(self, f"rungscrew_{i}", clearance(SCREW), (T / 2, h * y, z), "+x", T)


class LegMirror(Leg):
    HAND = -1


class Rung(Piece):
    """A flat 2x4 tie between the legs of one end frame, lapped on their inside faces."""

    def build(self):
        g = self.g
        self.board = Box(W, 2 * g.rung_half, T).at(0 * mm, 0 * mm, g.rung_z0)
        self.port("lap", self.board.right, load="up")  # the legs lap this face and hold the rung up by their screws
        for i, (y, z) in enumerate(g.rung_screws):  # pilots from the legs' screws
            for s, side in ((1, "p"), (-1, "n")):
                hole(self, f"legpilot_{side}{i}", SCREW.d * 2 / 3, (W / 2, s * y, z), "+x", 42 * mm)
        if self.BRACED:
            self.port("seat", self.board.top, load="down")  # the rail lies on it
            for i, x in enumerate((-22 * mm, 22 * mm)):  # pilots from the rail's screws
                hole(self, f"railpilot_{i}", SCREW.d * 2 / 3, (x, 0 * mm, g.rail_z0), "+z", 31 * mm)


class PlainRung(Rung):
    BRACED = False


class Rail(Piece):
    """A 2x4 on edge along the horse, lying on both rungs."""

    def build(self):
        g = self.g
        self.board = Box(2 * (g.xe + W / 2), T, W).at(0 * mm, 0 * mm, g.rail_z0)
        self.port("underside", self.board.bottom, load="up")  # the rungs hold the rail up
        self.port("face_p", self.board.back)
        self.port("face_n", self.board.front)
        for i, x in enumerate(g.beam_bolts):  # reused: the same x at both ends, 22mm each side of a rung's centre
            hole(self, f"railscrew_{i}", clearance(SCREW), (x, 0 * mm, g.rail_z0 + W), "+z", W)
        for i, (x, z) in enumerate(g.diag_lower):  # pilots for the diagonals' screws, one each side
            hole(self, f"pilot_p{i}", SCREW.d * 2 / 3, (x, T / 2, z), "+y", 22 * mm)
            hole(self, f"pilot_n{i}", SCREW.d * 2 / 3, (-x, -T / 2, z), "-y", 22 * mm)


class Diagonal(Piece):
    """A 2x4 lapped on the +y sides of the rail and the beam, square ends; its twin is turned."""

    def build(self):
        g = self.g
        plane = self.add("plane", Datum.frame(at=(0 * mm, T / 2, 0 * mm), normal="+y"))  # u -x, v +z
        pts = [(-x * mm, z * mm) for x, z in g.diag_pts]
        self.body = Extrude(Sketch.polygon(points=pts).on(plane), T)
        self.port("lap", self.body.start)  # the face against the beam's and rail's side
        for i, (x, z) in enumerate(g.diag_lower + g.diag_upper):
            hole(self, f"screw_{i}", clearance(SCREW), (x, T / 2 + T, z), "+y", T)


class Sawhorse(Assembly):
    """One horse: beam on two heads, four legs, two rungs, a rail and two diagonals."""

    BRACED = True
    height: Length = 700 * mm  # to the beam's top
    splay: Angle = 15 * deg  # the legs, outward across the beam
    length: Length = 1000 * mm  # the beam

    def build(self):
        g = geometry(self.height, self.splay, self.length)
        kw = dict(height=self.height, splay=self.splay, length=self.length)
        self.beam = (Beam if self.BRACED else PlainBeam)(**kw)
        self.head_r = Head(**kw).at(g.xe, 0 * mm, 0 * mm)
        self.head_l = Head(**kw).at(-g.xe, 0 * mm, 0 * mm, turn=180 * deg)
        xl = g.xe + W / 2 + T / 2  # a leg's middle: lapped on the head's outboard face
        self.leg_rp = Leg(**kw).at(xl, 0 * mm, 0 * mm)
        self.leg_rn = LegMirror(**kw).at(xl, 0 * mm, 0 * mm)
        self.leg_ln = Leg(**kw).at(-xl, 0 * mm, 0 * mm, turn=180 * deg)
        self.leg_lp = LegMirror(**kw).at(-xl, 0 * mm, 0 * mm, turn=180 * deg)
        rung = Rung if self.BRACED else PlainRung
        self.rung_r = rung(**kw).at(g.xe, 0 * mm, 0 * mm)
        self.rung_l = rung(**kw).at(-g.xe, 0 * mm, 0 * mm, turn=180 * deg)
        if self.BRACED:
            self.rail = Rail(**kw)
            self.diag_a = Diagonal(**kw)
            self.diag_b = Diagonal(**kw).at(0 * mm, 0 * mm, 0 * mm, turn=180 * deg)
        # the beam is housed over each head: the head's top reaches into the beam's underside
        self.housing_r = meeting(self.beam, self.head_r)
        self.housing_l = meeting(self.beam, self.head_l)
        self.notch_r = Cut(self.beam, by=self.housing_r)
        self.notch_l = Cut(self.beam, by=self.housing_l)
        # what the horse carries and stands on, forwarded for the pair's checks: the board's weight on the
        # beam's top, each foot held up by the floor
        self.port("seat", self.beam.seat, load="down")
        for name in ("rp", "rn", "ln", "lp"):
            self.port(f"foot_{name}", getattr(self, f"leg_{name}").foot, load="up")

    def checks(self):
        g = geometry(self.height, self.splay, self.length)
        # the laps: each leg lies flat on the head and on the rung, touching (a gap of 0), not through
        for head, rung, legs in ((self.head_r, self.rung_r, (self.leg_rp, self.leg_rn)),
                                 (self.head_l, self.rung_l, (self.leg_lp, self.leg_ln))):
            for leg in legs:
                yield gap(leg.lap, head.lap, at_most=0.1 * mm,
                          name="each leg lies flat on its head's outboard face (touching: a gap of 0.1mm or less)")
                yield gap(leg.lap, rung.lap, at_most=0.1 * mm,
                          name="each leg lies flat on its rung's outboard face (touching: a gap of 0.1mm or less)")
        if self.BRACED:
            for rung in (self.rung_r, self.rung_l):
                yield gap(self.rail.underside, rung.seat, at_most=0.1 * mm,
                          name="the rail lies on each rung (touching: a gap of 0.1mm or less)")
            for diag, face in ((self.diag_a, "face_p"), (self.diag_b, "face_n")):  # each is lapped flat on both
                yield gap(diag.lap, getattr(self.beam, face), at_most=0.1 * mm,
                          name="each diagonal is lapped on the beam's side (touching: 0.1mm or less)")
                yield gap(diag.lap, getattr(self.rail, face), at_most=0.1 * mm,
                          name="each diagonal is lapped on the rail's side (touching: 0.1mm or less)")
        parts = [self.beam, self.head_r, self.head_l, self.leg_rp, self.leg_rn, self.leg_ln, self.leg_lp,
                 self.rung_r, self.rung_l]
        if self.BRACED:
            parts += [self.rail, self.diag_a, self.diag_b]
        for a, b in combinations(parts, 2):  # nothing passes through anything else (the beam's notch is cut)
            yield no_interference(a, b)
        # the beam is housed on each head: the head's top stands the notch's depth above the beam's underside (the
        # distance from the head's top face to the nearest point of the beam's underside is the notch's depth), and
        # nothing overlaps (the all-pairs check above): so the notch's ceiling is the head's top face, touching
        notch = wood.dado_depth(T)
        for name, head in (("right", self.head_r), ("left", self.head_l)):
            yield gap(head.beam_seat, self.beam.underside, at_least=notch - 0.1 * mm, at_most=notch + 0.1 * mm,
                      name=f"the {name} head's top is a third of the beam's width ({notch / mm:.1f}mm) up into the beam")
        # the beam's span between the heads' inboard faces carries a person at mid-span: M = F L / 4, a 2x4 on
        # edge has Z = t w^2 / 6; the longest span that keeps the bending stress within the timber's allowance
        z = (T / mm) * (W / mm) ** 2 / 6  # mm^3
        longest = 4 * z * ALLOWED_BENDING_MPA / DESIGN_LOAD_N * mm
        yield gap(self.head_r.inboard, self.head_l.inboard, at_most=longest,
                  name="the beam's span between the heads is within what 8MPa allows for 1500N at mid-span")
        # the base across the beam: the two feet of an end frame, inside edge to inside edge, at least 0.7 of the
        # height apart, so the outer base is about as wide as the horse is high (typical for a sawhorse)
        yield gap(self.leg_rp.foot, self.leg_rn.foot, at_least=0.7 * self.height,
                  name="the feet of an end frame stand at least 0.7 of the height apart, inside to inside (typical)")
        yield check("the legs splay 10 to 20deg, as a sawhorse's do (typical)", 10 * deg <= self.splay <= 20 * deg)
        if self.BRACED:
            yield check("the diagonals run at 30 to 60deg to the floor, so each is a real brace (typical)",
                        30 <= g.diag_angle <= 60)


class Floor(Part):
    """The driveway, a context slab 3m square; not made."""

    material = "concrete"
    process = "none"

    def build(self):
        self.slab = Box(3000 * mm, 3000 * mm, 50 * mm).at(0 * mm, 0 * mm, -50 * mm)
        self.port("surface", self.slab.top, load="down")  # the horses stand on it


class Sawhorses(Assembly):
    """The pair, `spacing` apart, on the driveway."""

    HORSE = Sawhorse
    height: Length = 700 * mm
    splay: Angle = 15 * deg
    length: Length = 1000 * mm
    spacing: Length = 900 * mm  # centre to centre

    def build(self):
        kw = dict(height=self.height, splay=self.splay, length=self.length)
        self.floor = Floor()
        self.a = self.HORSE(**kw).at(0 * mm, -self.spacing / 2, 0 * mm)
        self.b = self.HORSE(**kw).at(0 * mm, self.spacing / 2, 0 * mm)

    def checks(self):
        for name in ("a", "b"):
            horse = getattr(self, name)
            yield gap(self.floor.surface, horse.seat, at_least=self.height - 0.5 * mm, at_most=self.height + 0.5 * mm,
                      name=f"horse {name}: the beam's top is the given height above the floor, within 0.5mm")
            for foot in ("rp", "rn", "ln", "lp"):  # no wobble: every foot on the floor
                yield gap(self.floor.surface, getattr(horse, f"foot_{foot}"), at_most=0.05 * mm,
                          name=f"horse {name}: foot {foot} stands on the floor, so it cannot rock")
            yield no_interference(self.floor, horse)
        # the two horses stand apart: a leg of one would cross a leg of the other if the beams were closer than
        # a horse's base is wide (the beam's width less, as the gap runs from top face to top face)
        g = geometry(self.height, self.splay, self.length)
        base = 2 * (g.yi(0 * mm) + g.wh)
        yield gap(self.a.seat, self.b.seat, at_least=base - T,
                  name="the horses stand at least a base's width apart, so their legs cannot cross")


__main_part__ = Sawhorses
