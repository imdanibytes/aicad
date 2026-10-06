"""A garage workbench of 2x4s and plywood, all screwed together: 1200 x 600mm, its top 900mm off the floor, a plywood
shelf under it, braced so it does not wobble side to side.

Intake (the user's words: "a simple workbench for my garage, built from 2x4s with a sheet of plywood for the top, all
screwed together, nothing fancy. About 1200mm long and 600mm deep, at a comfortable standing height for me (I'm
1.75m). It has to stay solid when I'm hammering on it, not wobble side to side, and have a shelf underneath for
storage"):
- purpose: a garage workbench, for hammering, sawing and clamping work (given);
- what it carries: hammering and a vise on the top, say a 100kg point load on one top rail; stored things on the
  shelf, 100kg as a point load on one shelf rail, 40kg as the usual stock (assumed);
- plain or fancy: plain, nothing fancy (given): plain screwed joints, no glue, no joinery (given: "all screwed");
- length 1200mm and depth 600mm: the footprint of the top and the shelf (given);
- height: the top at 900mm for a user 1.75m tall: about half the user's height, the knuckle-to-wrist height of a
  bench for heavy work (assumed; 0.51 of 1750mm);
- stiffness: no wobble side to side, solid under a hammer (given): it is braced in both planes, below;
- a shelf underneath for storage (given): its underside 150mm off the floor on lower rails, its top 257mm up (assumed);
- stock: 2x4 SPF (or pine) for the legs, rails and braces; its actual size 38.1 x 88.9mm, PS 20 (given: 2x4s; the
  size assumed from the standard). Plywood 3/4in, 23/32 CAT, 18.26mm, PS 1, for the top and the shelf, both cut from
  one 1219.2 x 2438.4mm sheet (given: a plywood top; the shelf's plywood assumed);
- process: none, a saw and a drill by hand (assumed); no finish (assumed); #8 countersunk wood screws, piloted (assumed);
- stands on the floor, not anchored to a wall (assumed).

Standards (working-to-a-standard): the cards `timber` (US dimensional lumber PS 20: the 2x4's 38.1 x 88.9mm and
its bending value Fb; PS 1 plywood 3/4in, 18.2563mm) and `wood_screws` (ASME B18.6.1 #8; the Wood Handbook's
embedment, pilot and countersink): every size of the stock and every hole comes from the card with its source, and
each board and screw group is followed with `follows()`, so the build checks the card's rules.

The structure (two legs to a side, a frame of rails round them, plywood on the frame):
- four 2x4 legs stand in the corners, inside the frame, their wide face to the front, from the floor to the top's
  underside;
- two frames of four 2x4 rails on edge, one at the top, one low (the shelf's): the long rails run front and back, the
  end rails run the full depth outside the legs. Each rail is screwed through its face into the leg's side grain
  (2 screws a joint, in shear, none into end grain): a screwed lap, written out as a `meeting()`; the long rail's
  end butts the end rail's face (`wood.butt`, a reason: the leg behind holds them);
- the top, 3/4in plywood 1200 x 600mm, lies on the four legs' ends and the top rails' edges, screwed down into
  the rails (20 screws); the shelf, the same sheet, lies on the lower rails' top edges, notched round the four legs
  and the two braces, screwed down likewise;
- two knee braces, 2x4s laid flat in the back legs' plane, run from near each back leg up to the middle of the back,
  lapped on the back rails' inner faces and screwed to them (a screw at each end of each brace, 2 a rail): an
  inverted V that stops the frame racking side to side, in both directions.

Load path (timber card, bearing): the top's weight and a hammer's blow go from the plywood into the legs' ends and the
top rails' edges that it lies on (the top bears on wood, not on screws), down the four legs to the floor. The
shelf's load goes into the four lower rails' edges that it lies on, and from them into the legs through the rails'
screws in shear (2 screws a joint, a 100kg load is 245N a joint end). That last step is a departure from the card's
bearing convention (a beam in a notch or housing, never hung on screws alone): the model has no notch in the legs;
the lower rails' screws are the named support, and the shelf's edges screwed down to the rails keep them from
rolling. The legs' feet bear on the floor (`foot`, load up).

Bracing (timber card): the end frames: each pair of legs has two rails across it (top and low), screwed to both
legs; lengthwise: the long rails at the top and low tie the ends together, the two knee braces at the back stop the
front and back frames racking, and the top and shelf plywood, screwed all round, hold the two frames square and make
them rack together, so the back's braces brace the front too.

Options considered (aicad compare parts/workbench.py --option "plyback options/workbench_plyback.py"):
A. the two knee braces (chosen): 16 parts, 33.06kg, 206 checks pass;
B. a 1/2in plywood back panel in the back legs' plane instead: 15 parts, 35.57kg (2.5kg more, its screws not
   modelled: 178 checks pass), and the shelf slotted
   along its whole back edge (946mm) to let the panel through; it braces by shear, a stiffer panel than two braces,
   but it needs a second plywood part and a slot weakening the shelf's back edge, and the user asked for 2x4s and a
   sheet for the top;
C. unbraced, rails and plywood only (not modelled): it racks, since screwed corners alone are not stiff enough.
A was chosen for the plainer parts (2x4s the build already buys: the braces come from the same three boards) and an
unslotted shelf. Not modelled either: 4x4 or doubled 2x4 legs (stiffer legs, heavier, dearer) and a wall anchor.

Bill of materials (the cut list, timber card: pieces on the lengths sold, kerf 3.2mm, 10mm trim an end):
- 3 x 2x4 SPF (or pine), 14ft (4267.2mm), cut as: board 1: 3 x 1123.8 (long rails) and 1 x 820.0 (a brace); board 2:
  1 x 1123.8 and 3 x 881.7 (legs); board 3: 1 x 881.7, 1 x 820.0 and 4 x 600 (end rails). Or 6 x 8ft (2438.4mm):
  dearer in length (14.6m against 12.8m), but a car carries them. Four legs 881.7mm, four long rails 1123.8mm, four end
  rails 600mm, two braces 820.0mm along their long edge (63 degrees, level cuts);
- 1 x plywood sheet 1219.2 x 2438.4mm, 3/4in (18.26mm, 23/32 CAT, PS 1): the top and the shelf 1200 x 600mm, cut
  across the sheet (600 + 600 + kerf in the 2438.4mm); the shelf's four leg notches and two brace slots cut with a
  jigsaw, each 1mm clear all round;
- 40 x #8 x 70mm (2-3/4in) countersunk wood screws: 32 through the rails into the legs (2 a joint, 16 joints), 8
  through the braces into the back rails (4 a brace): shank hole 4.37mm, pilot 2.78mm 31.9mm deep in softwood,
  countersunk from the face;
- 40 x #8 x 2in (50.8mm) countersunk wood screws: 20 through the top and 20 through the shelf into the rails, 32.5mm
  into them: shank hole 4.37mm, pilot 2.78mm, countersunk; each holds about 2.6kN in pull-out from the rail's edge
  (Wood Handbook, 108.25 G^2 D L, G 0.42), the twenty of the top 52kN against a clamp lifting it;
- no glue (given: "all screwed together"), no finish.
The screws themselves are bought hardware: the model has their holes (shank, pilot, countersink), not the screws.

Where it departs from a convention, and why:
- timber card, bearing: the shelf's rails hang on screws in shear into the legs (above). The user asked for plain
  screws; the load is small (245N a joint end at 100kg) against what a #8 screw takes in shear (several hundred
  newtons; the card gives no lateral value, so this is the author's judgement, typical).
- timber card, tipping: the empty bench tips at 95N pushed at the top's edge (about 10kgf), 209N with 40kg on the shelf;
  the push assumed is 150N, so only a loaded shelf, or two screws through the back rail into a wall stud, keeps a hard
  fore-aft push from walking it over (the wall anchor is bought, not modelled).
- making-joints: the corners are screwed laps and butts, not dados, rebates or finger joints (given: all screwed,
  nothing fancy); the shelf sits on rails, a named support, not in a dado; there is no box, drawer or lid.
- wood_screws, pilot-ends: the braces' screws are 25mm along the board from its ends (less than the 38.1mm the card
  asks); every screw is piloted, which the card gives as the alternative. All the rail screws are 44.5mm or more from
  the rail's end and 22.2mm from its edges.
- aicad does not check racking stiffness, a screw's strength in shear or glue: the bracing and the screws are
  argued here, not measured.
"""
import math

from aicad import (Assembly, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap,
                   inch, meeting, mm, no_interference)
from aicad.cards import timber, wood_screws
from aicad.catalog import WOOD_8
from aicad.kits import wood

STOCK = timber.dimensional("2x4")  # NIST PS 20-25 table 3: a 2x4 is 38.1 x 88.9mm; Fb, stock lengths from the card
PLY = timber.plywood("3/4")  # NIST PS 1-22 table 10: a 3/4in sheet is 23/32 CAT, 18.2563mm; 1219.2 x 2438.4mm
T = STOCK.thickness  # 38.1mm, PS 20
W = STOCK.width  # 88.9mm, PS 20
P = PLY.thickness  # 18.2563mm, PS 1

FRAME_SCREW = wood_screws.screw(WOOD_8, 70 * mm)  # ASME B18.6.1 #8: through a 38.1mm rail, 31.9mm into the leg
SHEET_SCREW = wood_screws.screw(WOOD_8, 2 * inch)  # #8 x 2in: through 18.26mm of plywood, 32.5mm into a rail
ROWS = (-W / 4, W / 4)  # typical: two screws up a 2x4 on edge, a quarter of its width from the middle each way
SINK = 2.5 * mm  # typical: the countersink's chamfer (head 8.43mm across, hole 4.37mm); the card's rule checks it

USER_HEIGHT = 1750 * mm  # given: the user is 1.75m
G = 9.81  # m/s2
SPF = 0.43  # g/cm3, spruce-pine-fir, typical: the same as project.toml's [materials.spf]
PLYWOOD = 0.6  # g/cm3, the built-in plywood
SPF_G = 0.42  # specific gravity of SPF, typical (Wood Handbook table 5-3b): the screws' pull-out
CLAMP_KG = 100  # assumed: a clamp or a vise pulling up on the top
SHELF_KG = 100  # assumed: a heavy shelf load, as a point load on one rail
TOP_KG = 100  # assumed: a vise and a workpiece, as a point load on one rail
STORAGE_KG = 40  # assumed: what stands on the shelf (tools, paint tins, a box of screws)
PUSH_N = 150  # assumed: a sideways push at the top's edge, about 15kgf (planing, leaning on the bench)
KERF = 3.2 * mm  # a saw kerf, 1/8in (typical)
TRIM = 10 * mm  # squared off each end of a board (typical)
BUY_BOARDS = 3  # the docstring's buy list: three 2x4s of 14ft (4267.2mm)


def sunk(part, holes, face, name):
    """Countersink a group of clearance holes on the face the heads bear on."""
    setattr(part, name, Chamfer(SINK, edges_between=(face, holes.wall)))


def cut_list(pieces):
    """Fit the pieces on boards of one length sold, the length that buys the least wood (first fit, longest first):
    (the number of boards, their length)."""
    best = None
    for stock in STOCK.stock_lengths:
        boards = []
        for piece in sorted(pieces, reverse=True):
            for used in boards:
                if sum(used, 0 * mm) + KERF * len(used) + piece + 2 * TRIM <= stock:
                    used.append(piece)
                    break
            else:
                boards.append([piece])
        cost = len(boards) * float(stock / mm)
        if best is None or cost < best[0]:
            best = (cost, len(boards), stock)
    return best[1], best[2]


def knee_brace(hand, height, low, inner, run):
    """The back's knee brace, a 2x4 laid flat with level cuts: its corners (x, z) from the leg's inner face (`inner`
    from the middle) up to the top rail, hand -1 on the left and +1 on the right; the screws' (x, z) at its two ends."""
    rise = height - low
    w = W / math.sin(math.atan2(float(rise / mm), float(run / mm)))  # the level cut across a 2x4 on the slant
    x = lambda v: -hand * v  # noqa: E731
    corners = [(x(-inner), low), (x(-inner + w), low), (x(-inner + run + w), height), (x(-inner + run), height)]

    def centre(z):  # the middle of the brace's width at height z
        return x(-inner + (z - low) * (run / rise) + w / 2)

    lo = [(centre(low + W / 2 + r), low + W / 2 + r) for r in ROWS]
    hi = [(centre(height - W / 2 + r), height - W / 2 + r) for r in ROWS]
    return corners, lo, hi, w


class Leg(Part):
    material = "spf"
    height: Length = 880 * mm
    top_z: Length = 790 * mm  # the underside of the top rails
    low_z: Length = 150 * mm  # the underside of the lower rails
    long_face = "front"
    end_face = "left"

    def build(self):
        self.board = Box(W, T, self.height)
        embed = FRAME_SCREW.length - T
        for tag, z in (("top", self.top_z), ("low", self.low_z)):
            at = [(0 * mm, z + W / 2 + r - self.height / 2) for r in ROWS]
            for kind, face in (("long", self.long_face), ("end", self.end_face)):
                pilots = self.add(f"pilot_{kind}_{tag}", Holes(FRAME_SCREW.pilot_softwood, depth=embed, at=at).through(
                    getattr(self.board, face)))
                self.port(f"screws_{kind}_{tag}", pilots, hardware=WOOD_8)
        self.port("top", self.board.top, load="down")  # the top bears on the leg's end
        self.port("foot", self.board.bottom, load="up")  # the floor
        # the rails' screws hold them up against these two faces: the rail's weight and load press down on them
        self.port("lap_long", getattr(self.board, self.long_face), load="down")
        self.port("lap_end", getattr(self.board, self.end_face), load="down")


class LegFL(Leg):
    long_face, end_face = "front", "left"


class LegFR(Leg):
    long_face, end_face = "front", "right"


class LegBL(Leg):
    long_face, end_face = "back", "left"


class LegBR(Leg):
    long_face, end_face = "back", "right"


class LongRail(Part):
    """A 2x4 on edge, its two ends screwed through to the legs, its top edge taking the plywood's screws."""
    material = "spf"
    length: Length = 1100 * mm
    sheet_xs = (-450 * mm, -300 * mm, -150 * mm, 0 * mm, 150 * mm, 300 * mm, 450 * mm)

    def build(self):
        self.board = Box(self.length, T, W)
        x = self.length / 2 - W / 2
        for end, sx in (("a", -1), ("b", 1)):
            holes = self.add(f"holes_{end}", Holes(clearance(WOOD_8), at=[(sx * x, r) for r in ROWS]).through(
                self.board.front))
            sunk(self, holes, self.board.front, f"sink_{end}")
            self.port(f"legscrews_{end}", holes, hardware=WOOD_8)
        pilots = self.add("ply_pilots", Holes(SHEET_SCREW.pilot_softwood, depth=SHEET_SCREW.length - P,
                                               at=[(sx, 0 * mm) for sx in self.sheet_xs]).through(self.board.top))
        self.port("sheet_screws", pilots, hardware=WOOD_8)
        self.port("top", self.board.top, load="down")
        self.port("outer", self.board.front)  # the face the screws' heads bear on
        self.port("lap", self.board.back, load="up")  # the legs hold the rail up by its screws, through this face
        self.allow("unused-port", on=self.outer, reason="follows(seat=) reads it for the card's countersink rule; "
                                                        "no part is jointed to it")


class BackRail(LongRail):
    """The back's rail: it also takes the knee braces' screws on its inner face (the part's own back)."""
    height: Length = 880 * mm  # the legs' height, where the top rail ends
    low_z: Length = 150 * mm
    inner: Length = 473 * mm  # the legs' inner faces, from the middle
    run: Length = 370 * mm
    level = "low"  # "low" or "top"

    def build(self):
        super().build()
        z0 = self.low_z if self.level == "low" else self.height - W
        for hand, name in ((-1, "l"), (1, "r")):
            corners, lo, hi, w = knee_brace(hand, self.height, self.low_z, self.inner, self.run)
            pts = lo if self.level == "low" else hi
            # the rail is turned half a turn: on its own back face u is the world's x, v up
            at = [(x, z - (z0 + W / 2)) for x, z in pts]
            pilots = self.add(f"brace_pilots_{name}", Holes(FRAME_SCREW.pilot_softwood, depth=FRAME_SCREW.length - T,
                                                            at=at).through(self.board.back))
            self.port(f"brace_screws_{name}", pilots, hardware=WOOD_8)


class BackRailTop(BackRail):
    level = "top"


class EndRail(Part):
    material = "spf"
    length: Length = 600 * mm
    sheet_ys = (-150 * mm, 0 * mm, 150 * mm)

    def build(self):
        self.board = Box(T, self.length, W)
        y = self.length / 2 - T - T / 2
        for end, sy in (("a", -1), ("b", 1)):
            holes = self.add(f"holes_{end}", Holes(clearance(WOOD_8), at=[(sy * y, r) for r in ROWS]).through(
                self.board.left))
            sunk(self, holes, self.board.left, f"sink_{end}")
            self.port(f"legscrews_{end}", holes, hardware=WOOD_8)
        pilots = self.add("ply_pilots", Holes(SHEET_SCREW.pilot_softwood, depth=SHEET_SCREW.length - P,
                                              at=[(0 * mm, sy) for sy in self.sheet_ys]).through(self.board.top))
        self.port("sheet_screws", pilots, hardware=WOOD_8)
        self.port("top", self.board.top, load="down")
        self.port("outer", self.board.left)  # the face the screws' heads bear on
        self.port("lap", self.board.right, load="up")  # the legs hold the rail up by its screws, through this face
        self.allow("unused-port", on=self.outer, reason="follows(seat=) reads it for the card's countersink rule; "
                                                        "no part is jointed to it")


class Brace(Part):
    """A knee brace of the back frame: a 2x4 laid flat in the legs' plane, lapped on the back rails' inner faces."""
    material = "spf"
    hand = -1
    height: Length = 880 * mm
    low_z: Length = 150 * mm
    inner: Length = 473 * mm
    run: Length = 370 * mm

    def build(self):
        corners, lo, hi, w = knee_brace(self.hand, self.height, self.low_z, self.inner, self.run)
        # the sketch lies on a plane facing +y whose u is the world's -x and v is up
        self.plane = Datum.frame(at=(0 * mm, -T / 2, 0 * mm), normal="+y")
        points = [(-x, z) for x, z in corners]
        if self.hand < 0:
            points.reverse()  # mirrored into (u, v), the left brace's corners run clockwise: turn them counterclockwise
        self.board = Extrude(Sketch.polygon(points=points).on(self.plane), T)
        # on the face that looks into the room (-y) u is the world's x, v up, from the part's origin
        for name, pts in (("lo", lo), ("hi", hi)):
            holes = self.add(f"holes_{name}", Holes(clearance(WOOD_8), at=pts).through(
                self.board.start))
            sunk(self, holes, self.board.start, f"sink_{name}")
            self.port(f"screws_{name}", holes, hardware=WOOD_8)
        self.port("face", self.board.start)  # the face that looks into the room
        self.port("lap", self.board.end, load="up")  # the back rails hold the brace by its screws, through this face


class BraceR(Brace):
    hand = 1


class Sheet(Part):
    """A plywood sheet screwed down onto the rails round its edge."""
    material = "plywood"
    length: Length = 1200 * mm
    depth: Length = 600 * mm

    def build(self):
        self.board = Box(self.length, self.depth, P)
        ly = self.depth / 2 - T / 2
        lx = self.length / 2 - T / 2
        for tag, at in (("front", [(x, -ly) for x in LongRail.sheet_xs]),
                        ("back", [(x, ly) for x in LongRail.sheet_xs]),
                        ("left", [(-lx, y) for y in EndRail.sheet_ys]),
                        ("right", [(lx, y) for y in EndRail.sheet_ys])):
            holes = self.add(f"holes_{tag}", Holes(clearance(WOOD_8), at=at).through(self.board.top))
            sunk(self, holes, self.board.top, f"sink_{tag}")
            self.port(f"screws_{tag}", holes, hardware=WOOD_8)
        self.port("face", self.board.top, load="down")
        self.port("underside", self.board.bottom, load="up")


class Shelf(Sheet):
    """The shelf: the sheet, notched round the four legs and (braced) the two knee braces that pass through it."""
    height: Length = 880 * mm
    low_z: Length = 150 * mm
    run: Length = 370 * mm
    play: Length = 1 * mm  # typical: the notches' clearance round a leg or a brace
    back_slot: Length = 0 * mm  # a plywood back's thickness: the shelf is slotted across its inner face (0: no back)
    braced = True

    def build(self):
        super().build()
        lx = self.length / 2 - T - W / 2
        ly = self.depth / 2 - T - T / 2
        inner = lx - W / 2
        slots = [(sx * lx, sy * ly, W, T) for sx in (-1, 1) for sy in (-1, 1)]
        if self.braced:
            z_lo, z_hi = self.low_z + W, self.low_z + W + P  # the shelf's underside and top
            slant = self.run / (self.height - self.low_z)
            for hand in (-1, 1):
                corners, lo, hi, w = knee_brace(hand, self.height, self.low_z, inner, self.run)
                near = lambda z: -inner + (z - self.low_z) * slant  # noqa: E731  the left brace's lower-left edge
                left_x = (near(z_lo), near(z_hi) + w)  # the left brace's span over the shelf's thickness
                x0, x1 = left_x if hand < 0 else (-left_x[1], -left_x[0])
                slots.append(((x0 + x1) / 2, ly, x1 - x0, T))
        if self.back_slot > 0 * mm:
            slots.append((0 * mm, ly + T / 2 - self.back_slot / 2, 2 * inner, self.back_slot))
        for i, (cx, cy, dx, dy) in enumerate(slots):
            notch = self.add(f"notch_{i}", Extrude(Sketch.rect(dx + 2 * self.play, dy + 2 * self.play).on(
                self.board.top, offset=(cx, cy)), P, cut=True))
            if i < 4:  # a leg's notch: its wall that faces the leg's end face, for the clearance gap() measures
                self.port(f"leg_wall_{i}", notch.side["-u" if slots[i][0] < 0 * mm else "+u"])


class Workbench(Assembly):
    length: Length = 1200 * mm
    depth: Length = 600 * mm
    height: Length = 900 * mm
    low: Length = 150 * mm
    run: Length = 370 * mm
    SHELF = Shelf

    def build(self):
        L, D = self.length, self.depth
        h = self.height - P
        top_z = h - W
        lx = L / 2 - T - W / 2
        ly = D / 2 - T - T / 2
        inner = lx - W / 2
        legs = {"fl": (LegFL, -1, -1), "fr": (LegFR, 1, -1), "bl": (LegBL, -1, 1), "br": (LegBR, 1, 1)}
        legs_ = {}
        for key, (cls, sx, sy) in legs.items():
            leg = cls(height=h, top_z=top_z, low_z=self.low).at(sx * lx, sy * ly)
            setattr(self, f"leg_{key}", leg)
            legs_[key] = leg
        rails = {}
        for tag, z in (("top", top_z), ("low", self.low)):
            front = LongRail(length=L - 2 * T).at(0 * mm, -(D / 2 - T / 2), z)
            back = (BackRailTop if tag == "top" else BackRail)(
                length=L - 2 * T, height=h, low_z=self.low, inner=inner, run=self.run).at(
                0 * mm, D / 2 - T / 2, z, turn=180 * deg)
            left = EndRail(length=D).at(-(L / 2 - T / 2), 0 * mm, z)
            right = EndRail(length=D).at(L / 2 - T / 2, 0 * mm, z, turn=180 * deg)
            for name, r in (("front", front), ("back", back), ("left", left), ("right", right)):
                setattr(self, f"{name}_{tag}", r)
                rails[name, tag] = r
            # screws through each rail's end into a leg (the rail's "a" end is its -u side)
            joints = [(front, "a", "fl", "long"), (front, "b", "fr", "long"),
                      (back, "a", "br", "long"), (back, "b", "bl", "long"),
                      (left, "a", "bl", "end"), (left, "b", "fl", "end"),
                      (right, "a", "fr", "end"), (right, "b", "br", "end")]
            for rail, end, key, kind in joints:
                self.follows(FRAME_SCREW, clearance_hole=getattr(rail, f"legscrews_{end}"),
                             pilot_hole=getattr(legs_[key], f"screws_{kind}_{tag}"), holding_piece=legs_[key],
                             seat=rail.outer)
                # the screwed lap, written out: the rail's inner face lies on the leg's face (a contact, nothing cut)
                setattr(self, f"lap_{kind}_{key}_{tag}", meeting(legs_[key], rail))
        extra = self.bracing(h, inner, ly, rails)
        self.top = Sheet(length=L, depth=D).at(0 * mm, 0 * mm, h)
        self.shelf = self.SHELF(length=L, depth=D, height=h, low_z=self.low, run=self.run, **self.shelf_params()).at(
            0 * mm, 0 * mm, self.low + W)
        for sheet, tag in ((self.top, "top"), (self.shelf, "low")):
            for side in ("front", "back", "left", "right"):
                rail = rails[side, tag]
                self.follows(SHEET_SCREW, clearance_hole=getattr(sheet, f"screws_{side}"),
                             pilot_hole=rail.sheet_screws, holding_piece=rail, seat=sheet.face)
        for lumber in (*legs_.values(), *rails.values(), *extra):
            self.follows(STOCK, board=lumber)
        for sheet in (self.top, self.shelf):
            self.follows(PLY, board=sheet)
        # the joints, named: each rail's end butts the end rail's face (a screwed butt: held by the legs behind it)
        for tag in ("top", "low"):
            for side in ("front", "back"):
                for end in ("left", "right"):
                    setattr(self, f"butt_{side}_{end}_{tag}", wood.butt(
                        rails[end, tag], rails[side, tag],
                        reason="a 2x4 frame's corner: both boards are screwed to the leg behind the corner, which holds "
                               "them; the butt joint itself carries no load"))

    def shelf_params(self):
        return {}

    def bracing(self, h, inner, ly, rails):
        """The back's two knee braces, laid flat in the legs' plane and screwed to the back rails' inner faces."""
        braces = []
        for cls, name in ((Brace, "l"), (BraceR, "r")):
            brace = cls(height=h, low_z=self.low, inner=inner, run=self.run).at(0 * mm, ly, 0 * mm)
            setattr(self, f"brace_{name}", brace)
            braces.append(brace)
            for tag, end in (("top", "hi"), ("low", "lo")):
                back = rails["back", tag]
                self.follows(FRAME_SCREW, clearance_hole=getattr(brace, f"screws_{end}"),
                             pilot_hole=getattr(back, f"brace_screws_{name}"), holding_piece=back, seat=brace.face)
        return braces

    def bracing_checks(self):
        h = self.height - P
        angle = math.degrees(math.atan2(float((h - self.low) / mm), float(self.run / mm)))
        yield check(f"knee braces slope between 45 and 65 degrees from the horizontal (typical): {angle:.0f}deg",
                    45 <= angle <= 65)
        yield gap(self.brace_l.face, self.brace_r.face, at_least=1 * mm,
                  name="the two knee braces stop short of one another at the middle")
        for brace in (self.brace_l, self.brace_r):
            for other in (self.back_top, self.back_low, self.shelf, self.top, self.leg_bl, self.leg_br):
                yield no_interference(brace, other)

    def checks(self):
        L, D = self.length, self.depth
        h = self.height - P
        lx = L / 2 - T - W / 2
        legs = [self.leg_fl, self.leg_fr, self.leg_bl, self.leg_br]
        top_rails = [self.front_top, self.back_top, self.left_top, self.right_top]
        low_rails = [self.front_low, self.back_low, self.left_low, self.right_low]

        # nothing overlaps: every leg against every rail and both sheets, what braces the back against what it passes
        for leg in legs:
            for rail in (*top_rails, *low_rails):
                yield no_interference(leg, rail)
            yield no_interference(leg, self.shelf)
            yield no_interference(leg, self.top)
        yield from self.bracing_checks()

        # the load path bears on wood: the top on the legs' ends and the rails' top edges, the shelf on its rails
        for name, part in zip(("front left leg's", "front right leg's", "back left leg's", "back right leg's"), legs):
            yield gap(self.top.underside, part.top, at_most=0.1 * mm,
                      name=f"the top rests on the {name} end, not on its screws")
        for name, part in zip(("front", "back", "left", "right"), top_rails):
            yield gap(self.top.underside, part.top, at_most=0.1 * mm,
                      name=f"the top rests on the {name} rail's top edge, not on its screws")
        for name, part in zip(("front", "back", "left", "right"), low_rails):
            yield gap(self.shelf.underside, part.top, at_most=0.1 * mm,
                      name=f"the shelf rests on the {name} lower rail's top edge, not on its screws")

        # the shelf drops round each leg with its notch's play (the Shelf's `play` param): measured, not the constant
        for i, leg in enumerate((self.leg_fl, self.leg_bl, self.leg_fr, self.leg_br)):
            yield gap(getattr(self.shelf, f"leg_wall_{i}"), leg.lap_end, at_least=0.5 * mm, at_most=1.5 * mm,
                      name=f"the shelf clears leg {i + 1} by its notch's play (self.shelf.play), measured")

        # sizes: the standing height, the plywood's spans
        yield check("the top is at about half the user's height, 0.48 to 0.55 of it (knuckle to wrist height, typical)",
                    0.48 <= float((h + P) / USER_HEIGHT) <= 0.55)
        yield check("plywood spans between its rails: the top at most 600mm, the shelf at most 800mm (typical)",
                    D - 2 * T <= 600 * mm and D - 2 * T <= 800 * mm)

        # bending, by allowable stress (timber card: unfactored load, the board on edge, S = t w^2 / 6, spec.fb)
        span = float(2 * lx / mm)  # a rail between its two legs' screws
        modulus = float(T / mm) * float(W / mm) ** 2 / 6  # mm^3
        for label, kg in (("shelf", SHELF_KG), ("top", TOP_KG)):
            moment = kg * G * span / 4  # N.mm: the whole load at the middle of one rail, the worst
            stress = moment / modulus  # MPa
            yield check(f"a {kg}kg point load at the middle of one {label} rail bends it to {stress:.1f}MPa, within "
                        f"the 2x4's allowable {STOCK.fb.value:.1f}MPa (SPF No.2, size factor)", stress <= STOCK.fb.value)

        # withdrawal (wood_screws card): what one sheet screw holds in the rail's edge, and the twenty of the top
        pull = SHEET_SCREW.withdrawal(SPF_G, SHEET_SCREW.length - P)
        yield check(f"the top's 20 screws hold {20 * pull.value / 1000:.0f}kN against lifting ({pull.value:.0f}N each, "
                    f"the Wood Handbook's 108.25 G^2 D L), at least twice an assumed {CLAMP_KG}kg clamp pulling it up",
                    20 * pull.value >= 2 * CLAMP_KG * G)

        # tipping: the push at the top's edge that tips it about its front feet, with and without the shelf's load
        yield check(f"tipping (timber card): empty it tips at {self.tip_force(0):.0f}N pushed at the top's edge, "
                    f"with {STORAGE_KG}kg on the shelf at {self.tip_force(STORAGE_KG):.0f}N, at least the "
                    f"{PUSH_N}N push assumed", self.tip_force(STORAGE_KG) >= PUSH_N)

        # the cut list (timber card): every piece on boards of the lengths sold
        boards, stock = cut_list(self.pieces())
        yield check(f"cut list: {len(self.pieces())} pieces fit on {boards} boards of {float(stock / mm):.0f}mm, "
                    f"kerf {float(KERF / mm)}mm and {float(TRIM / mm)}mm trim an end counted: the docstring buys "
                    f"{BUY_BOARDS}", boards == BUY_BOARDS)
        sheets_fit = L <= PLY.sheet_w and 2 * D + KERF <= PLY.sheet_l
        yield check("the top and the shelf (1200 x 600mm each) are cut from one 1219.2 x 2438.4mm sheet", sheets_fit)

    def pieces(self):
        """The cut list: each board's length, from the model's own numbers."""
        L, D = self.length, self.depth
        h = self.height - P
        brace = math.hypot(float(self.run / mm), float((h - self.low) / mm)) * mm
        return [h] * 4 + [L - 2 * T] * 4 + [D] * 4 + [brace] * 2

    def mass_kg(self, storage_kg=0):
        """The bench's weight from its pieces' sizes and the materials' densities (the build's mass() agrees)."""
        L, D = self.length, self.depth
        section = float(T / mm) * float(W / mm)  # mm^2
        lumber = sum(float(x / mm) for x in self.pieces()) * section  # mm^3, a brace as its long edge's length
        sheets = 2 * float(L / mm) * float(D / mm) * float(P / mm)
        return lumber * SPF / 1e6 + sheets * PLYWOOD / 1e6 + storage_kg

    def tip_force(self, storage_kg):
        """The side push at the top that tips the bench about its front feet: weight x half the stance over the height."""
        half_stance = float((self.depth / 2 - T) / mm)  # the feet's outer faces
        return self.mass_kg(storage_kg) * G * half_stance / float(self.height / mm)


__main_part__ = Workbench
