"""A tool tote in pine: an open-top carrier, 500 x 200 x 286mm, with a dowel handle along its middle.

Intake:
- purpose: carry hand tools around the house (given); an open-top tote with a handle along the middle (given);
- what it carries: about 10kg, and it gets knocked about (given); I design the handle for 10kg x3 for knocks
  (assumed), and the tools stand up into the open top, so the handle stands 100mm and more clear of the rim (assumed);
- plain or fancy: plain, square cut, no decoration, edges left as sawn and sanded by hand (assumed);
- material and process: pine (given), hand-made furniture-style joinery, process none (assumed); the dowel is
  pine too (assumed; a beech dowel would be stiffer, the check below passes with pine);
- sizes given: about 500mm long (given: 500mm overall, measured below);
- sizes assumed: 200mm wide, 18mm planed pine boards (the Woodcraft and Common Woodworking totes use 3/4in = 19mm), the
  sides 110mm high above an 18mm base (rim 128mm above the floor), the ends rising to 286mm with a 32mm dowel centred
  248mm above the floor, 120mm above the rim (the Art of Manliness tote has 4.75in = 120mm); 32mm sits in the
  30 to 45mm comfortable grip range (CCOHS, https://www.ccohs.ca/oshanswers/ergonomics/handtools/tooldesign.html);
- tools: a saw, a drill and clamps (given): so rebates are hand-sawn (a shoulder cut and a cheek cut, no router),
  the handle hole is bored with a 32mm spade or Forstner bit, and nothing needs a table saw, a router or a chisel;
- fixings: glue and screws, no hardware beyond that (assumed); it does not come apart (assumed).

Structure (the conventional six-board tote: a base, two sides, two shaped ends and a dowel, as in
https://www.artofmanliness.com/skills/how-to/how-to-make-a-wooden-tool-carrier/,
https://www.construct101.com/tool-tote-plans/ and https://www.thisoldhouse.com/gardening/how-to-make-a-garden-tool-tote):
- the two ends are gables, 182mm wide at the foot, vertical to the rim and then sloping to a 70mm top, the grain
  running up them; each is bored for the handle; the 38mm of wood over the centre of the hole leaves 22mm above the
  32mm hole;
- each side is a long board, 500mm, with a hand-sawn rebate on each end's inner face, half its thickness deep
  (`wood.rebate_depth`, 9mm): the end sits in the step, its edge (long grain) glued to the rebate's cheek, and three
  no. 8 x 40mm screws go from the side's outside face through the 9mm lip into the end's edge;
- the base is an 18mm board the full 500 x 200mm; the sides and ends stand on it, so the base is also the tote's
  foot. The sides' lower edges are long grain on the base's face, glued, and five no. 8 x 50mm screws each go up
  through the base into each side; the ends stand on end grain, which does not glue, so each end has two
  screws up into it and nothing depends on those two alone (the load path from the handle is the end, its
  rebate and screws into the sides, and the sides' glued and screwed feet). Screws into end grain hold about
  half as well as into long grain (woodgears.ca/shop-tricks/endgrain_screw.html), hence the longer 50mm screw;
- the handle is a 32mm round, 500mm long, glued into the two bored holes (0.15mm clearance, `fit(..., "close")`), its
  ends level with the ends' outside faces. Grain and wood movement: the sides and base run along x, so they move
  together; the ends' grain runs up, so their width moves across y the same as the base's width does; nothing is
  glued across a movement difference, except the end's foot, which is screwed and not glued;
- the screw holes are modelled: a clearance hole (11/64in = 4.4mm for a no. 8, countersunk) in the piece the head
  sits on, and a 2.8mm pilot (7/64in, a no. 8 in softwood: https://whatdrillbit.com/pilot-hole-size-for-8-screw)
  in the piece that holds the point; a screw's penetration into the holding piece is at least half its length
  (the 2/3 rule of woodworkingadvisor.com/how-far-should-a-screw-go-into-wood is met by the corner screws, 78%,
  and relaxed to the 50% lower bound by the foot screws, 64%, which go into end grain at the ends).

Options (`aicad compare parts/tool_tote.py --option "grooved options/tote_grooved.py"`):
- A, chosen: rebated corners, the walls standing on a screwed 18mm pine base. 3029g, 6 parts, 25/25 checks, no lints.
  Every cut is a straight hand-saw cut and every hole is a drill.
- B, modelled and not chosen (options/tote_grooved.py): the same rebated corners, with a 6mm plywood bottom
  floating in a groove in all four walls (the making-joints convention for a box). 2556g, 6 parts, 16/16 checks, no
  lints: 473g lighter (16%), and the plywood does not move across its width. But the groove is cut with a router or
  a table saw, which the user does not have (a hand saw cannot cut a 6mm-wide, 6mm-deep stopped groove across four
  walls), so B cannot be made with a saw, a drill and clamps. A finger joint at the corners was tried and refused by
  the kit (`bad-joinery`: the gabled end is taller than the side where they meet); a butt corner with nails was
  rejected as a beginner's corner (end grain does not glue).
The base-under-the-walls structure is also what the three plans above do, so I chose A for the user's tools. It
departs from making-joints' `bottom-groove` for that reason, and it fixes the bottom with glue and screws, where
the skill says unglued: the base is the foot, so it is glued only to the sides' long grain, where the movement agrees.

Loads: the floor holds the base up (`base.foot`, "up"), the tools press down on its top (`base.tools`, "down", a
payload), and the hand lifts the handle (`handle.grip`, "up"). The handle's hole faces are curved and are not ported.

Bill of materials (bought-in):
- 12 x no. 8 (4.2mm) x 40mm countersunk wood screws, the corners (3 per corner);
- 14 x no. 8 (4.2mm) x 50mm countersunk wood screws, the foot (5 per side, 2 per end);
- 1 x 32mm pine dowel, 500mm long (a beech dowel works too);
- PVA wood glue (D3 for the odd damp garage).
Cutting list, 18mm planed pine (assumed): 2 sides 500 x 110; 2 ends 182 wide, 268 high, shaped to the gable; 1 base
500 x 200; and the dowel.

    uv run aicad build parts/tool_tote.py --root <this project>
"""
import math
from itertools import combinations

from aicad import (Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, fit,
                   mm, no_interference)
from aicad.kits import wood

T = 18 * mm  # planed pine board
BASE_T = 18 * mm
# a no. 8 x 40mm countersunk wood screw: 4.2mm thread, 8.2mm head (a clearance hole 11/64in = 4.4mm)
SCREW = Bolt(name="WOOD_SCREW_8", d=4.2 * mm, head_d=8.2 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.4 * mm, "normal": 4.4 * mm, "loose": 4.8 * mm})
CORNER_L = 40 * mm  # through a 9mm rebate lip, 31mm into the end's edge
FOOT_L = 50 * mm  # up through the 18mm base, 32mm into the wall that stands on it
PILOT = 2.8 * mm  # 7/64in, a no. 8 pilot in softwood (whatdrillbit.com/pilot-hole-size-for-8-screw)

REBATE = "a hand-saw rebate: the end sits in a step in the side, glued on long grain and screwed through the lip"
BASE_SIDE = "the side stands on the base, long grain on long grain, glued and screwed up from below"
BASE_END = "the end stands on the base on end grain, which does not glue: screws only, no load path depends on them alone"


def countersink(face, holes):
    return Chamfer((SCREW.head_d - clearance(SCREW)) / 2, edges_between=(face, holes.wall))


class Side(Part):
    """A long side, modelled upright; its outer face is `front` (-y)."""
    process = "none"
    material = "pine"
    length: Length = 500 * mm
    height: Length = 110 * mm
    SCREW_ROWS = (25 * mm, 55 * mm, 85 * mm)  # corner screw heights above the base
    FEET = (-200 * mm, -100 * mm, 0 * mm, 100 * mm, 200 * mm)  # base screws, along x
    SCREWS = True

    def build(self):
        self.board = Box(self.length, T, self.height)
        x = self.length / 2 - T / 2
        at = [(s * x, z - self.height / 2) for s in (-1, 1) for z in self.SCREW_ROWS]
        if self.SCREWS:
            self.corner_holes = Holes(clearance(SCREW), at=at).through(self.board.front)
            self.corner_sink = countersink(self.board.front, self.corner_holes)
            self.foot_pilots = Holes(PILOT, depth=FOOT_L - BASE_T, at=[(f, 0 * mm) for f in self.FEET]).through(self.board.bottom)


class End(Part):
    process = "none"
    material = "pine"
    width: Length = 182 * mm
    shoulder: Length = 110 * mm
    peak: Length = 268 * mm
    top_w: Length = 70 * mm
    handle_d: Length = 32 * mm
    hole_z: Length = 230 * mm
    SCREW_ROWS = (25 * mm, 55 * mm, 85 * mm)
    SCREWS = True

    def build(self):
        self.plane = Datum.frame(at=(-T / 2, 0 * mm, 0 * mm), normal="+x")
        w, t = self.width / 2, self.top_w / 2
        prof = (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="bottom").line_to((w, self.shoulder), key="right")
                .line_to((t, self.peak)).line_to((-t, self.peak), key="top").line_to((-w, self.shoulder))
                .line_to((-w, 0 * mm), key="left").close())
        self.board = Extrude(prof.on(self.plane), T)
        self.outer = Datum.frame(at=(T / 2, 0 * mm, 0 * mm), normal="+x")  # a cut runs against n
        self.hole = Extrude(Sketch.circle(fit(self.handle_d, "close") / 2).on(self.outer, offset=(0 * mm, self.hole_z)), T, cut=True)
        # pilots for the corner screws, into the long-grain edges, and for the base screws, up into the end grain
        if self.SCREWS:
            at = [(0 * mm, z - self.shoulder / 2) for z in self.SCREW_ROWS]
            self.edge_r = Holes(PILOT, depth=CORNER_L - (T - wood.rebate_depth(T)), at=at).through(self.board.side["right"])
            self.edge_l = Holes(PILOT, depth=CORNER_L - (T - wood.rebate_depth(T)), at=at).through(self.board.side["left"])
            self.foot_pilots = Holes(PILOT, depth=FOOT_L - BASE_T, at=[(0 * mm, -40 * mm), (0 * mm, 40 * mm)]).through(self.board.side["bottom"])


class Base(Part):
    process = "none"
    material = "pine"
    length: Length = 500 * mm
    width: Length = 200 * mm

    def build(self):
        self.board = Box(self.length, self.width, BASE_T)
        x = self.length / 2 - T / 2
        y = self.width / 2 - T / 2
        at = [(f, s * y) for f in Side.FEET for s in (-1, 1)] + [(s * x, v) for s in (-1, 1) for v in (-40 * mm, 40 * mm)]
        self.screws = Holes(clearance(SCREW), at=at).through(self.board.bottom)
        self.sink = countersink(self.board.bottom, self.screws)
        self.port("foot", self.board.bottom, load="up")
        self.port("tools", self.board.top, load="down")


class Handle(Part):
    process = "none"
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 32 * mm

    def build(self):
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(self.diameter / 2).on(self.plane), self.length)
        self.port("grip", self.rod.side, load="up")


class ToolTote(Assembly):
    length: Length = 500 * mm  # outside, along x (given)
    width: Length = 200 * mm  # outside, along y (assumed)
    wall: Length = 110 * mm  # the sides' height above the base (assumed)
    rise: Length = 120 * mm  # the handle's centre above the rim (the Art of Manliness tote: 4.75in)
    web: Length = 38 * mm  # the end's wood from its top edge to the handle's centre
    handle_d: Length = 32 * mm  # the dowel; the ends are bored to it (assumed: a 1.25in pine dowel)

    def build(self):
        L, W = self.length, self.width
        self.base = Base(length=L, width=W)
        self.front = Side(length=L, height=self.wall).at(0 * mm, -(W / 2 - T / 2), BASE_T)
        self.back = Side(length=L, height=self.wall).at(0 * mm, W / 2 - T / 2, BASE_T, turn=180 * deg)
        ends = dict(width=W - 2 * (T - wood.rebate_depth(T)), shoulder=self.wall, hole_z=self.wall + self.rise,
                    peak=self.wall + self.rise + self.web, handle_d=self.handle_d)
        self.left = End(**ends).at(-(L / 2 - T / 2), 0 * mm, BASE_T)
        self.right = End(**ends).at(L / 2 - T / 2, 0 * mm, BASE_T)
        self.handle = Handle(length=L, diameter=self.handle_d).at(0 * mm, 0 * mm, BASE_T + self.wall + self.rise)
        for s in ("front", "back"):
            for e in ("left", "right"):
                setattr(self, f"c_{s}_{e}", wood.rebate(getattr(self, s), getattr(self, e), reason=REBATE))
            setattr(self, f"b_{s}", wood.butt(self.base, getattr(self, s), reason=BASE_SIDE))
        for e in ("left", "right"):
            setattr(self, f"b_{e}", wood.butt(self.base, getattr(self, e), reason=BASE_END))

    def checks(self):
        parts = [self.base, self.front, self.back, self.left, self.right, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        d = self.handle.diameter / mm
        yield check("the handle is 30 to 45mm across, a comfortable power grip (CCOHS)", 30 <= d <= 45)
        # a 10kg load (given) x3 for knocks (assumed) at the middle of the handle's free span, a pine round
        force = 10 * 9.81 * 3  # N
        span = (self.length - 2 * T) / mm
        stress = force * span / 4 / (math.pi * d ** 3 / 32)  # MPa
        yield check(f"handle bending {stress:.1f}MPa under 10kg x3 stays under C16 pine's 16MPa (EN 338)", stress <= 16)
        yield check("the wood over the handle hole is at least a board thick",
                    self.web - self.handle.diameter / 2 >= T)
        gap_d = fit(self.handle.diameter, "close") - self.handle.diameter
        yield check("the bored hole is 0 to 0.3mm over the dowel: a glued, hand-pushed fit", 0 * mm < gap_d <= 0.3 * mm)
        yield check("the handle's underside clears the rim by 100mm or more (tools stand up, a hand fits)",
                    self.rise - self.handle.diameter / 2 >= 100 * mm)
        yield check("the end's shoulder is level with the sides' rim", self.left.shoulder == self.front.height)
        yield check("corner screws: at least half their length in the end's edge",
                    (CORNER_L - (T - wood.rebate_depth(T))) / CORNER_L >= 0.5)
        yield check("foot screws: at least half their length in the wall above the base", (FOOT_L - BASE_T) / FOOT_L >= 0.5)
        yield check("pilot holes are about two thirds of the thread (softwood)", 0.6 <= PILOT / SCREW.d <= 0.75)
        yield check("clearance hole passes the thread", clearance(SCREW) > SCREW.d)


__main_part__ = ToolTote
