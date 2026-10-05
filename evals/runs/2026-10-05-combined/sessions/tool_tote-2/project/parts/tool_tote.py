"""A tool tote: an open-top pine carrier with a round handle along its middle,
500mm long, for hand tools about the house.

Intake (each line marked given, from the user, or assumed, by the designer):
- purpose: carry hand tools (a saw, a drill, clamps) around the house (given);
- length: about 500mm (given): 500mm outside, end to end;
- shape: open top, with a handle along the middle (given): the two end panels
  rise into handle posts and a round handle spans between them;
- what it carries: about 10kg of tools resting on the bottom (given); lifted
  by the handle, so the 10kg, the tote's own 3.4kg and some swing hang from
  the handle (assumed: 3 times the static load for a swinging tote, 400N);
- knocked about (given): 18mm solid pine, glued and screwed corners, the
  bottom held in grooves (assumed from "knocked about");
- plain or fancy: plain (assumed): square-edged boards, no finish modelled;
- width and height: 250mm wide, walls 160mm high, handle 280mm above the
  floor (assumed: a drill in its case or a saw lies in it, the clamps stand
  in it; the inside is 464 x 214 x 160mm, so a 450mm saw or level fits);
- tools to make it: a saw, a drill and clamps (given): no table saw, router
  or jig, so no finger joints; only what a hand saw and a bit make (rebates,
  grooves, bored holes);
- process and material: a woodworker's job, `process = "none"`; pine for the
  sides, ends and handle (given: pine), plywood for the bottom (assumed);
- how it is held together: PVA glue and 4 x 40mm countersunk wood screws
  (assumed, the usual way); it does not come apart.

Options considered:
1. rebated corners: the sides run the full 500mm and each end panel sits in a
   rebate in the end of each side, glued and screwed through the side's outer
   lip (`wood.rebate`): the chosen design;
2. end panels housed in a dado across each side, set in an 18mm from the
   sides' ends (`wood.dado`, `options/tote_dado.py`, a subclass of `Tote`):
   `aicad compare parts/tool_tote.py --option "dado options/tote_dado.py"`
   gives both at 500 x 250 x 330mm; the rebate is 3409.5g against 3346.3g,
   and its inside is 464mm long against 428mm, so the rebate takes a 450mm
   saw or level and the dado does not; the dado leaves 18mm of the sides
   sticking out past each end, to catch on things;
3. finger joints: the kit refuses them (`bad-joinery`: a finger joint needs
   both boards to end level, and the end panel rises into the handle post),
   and they need a table saw and a jig, which the user does not have;
4. a plain glued butt: rejected, end grain does not glue.
The handle is a 35mm pine dowel, 500mm long, glued through a hole in each post
and trimmed flush with the posts' outside faces: the hole is the dowel's own
size, right through the 18mm (`Cut` of each post by the handle), so the dowel
is pushed in along x after the box is glued up (blind holes would not let it
in: the posts are 464mm apart and the dowel would have to go 24mm into one
before it could enter the other). A flat rail screwed across the posts was the
other way, rejected: a round grip is the convention and needs no screws.

The load: tools press down on the bottom (a port, `load="down"`); the bottom
floats in a groove in all four walls, unglued, 10mm up, so the walls carry
it. Carried by the handle, the tote hangs from the dowel: the weight goes
bottom, grooves, sides and ends, corner screws and glue, up each post, into
the dowel's ends, and the hand lifts the grip at its middle (a port,
`load="up"`). The tote stands on its walls' bottom edges (ports, `load="up"`).
The dowel as a beam: 400N at its middle over the 464mm between the posts is
46.4N.m, about 11MPa in a 35mm dowel, against 40MPa that clear pine breaks at
(typical); each post's 100mm neck keeps 32.5mm of wood either side of and
above the hole.

Pieces (a cutting list), all `process = "none"`:
- 2 x side (pine, 500 x 160 x 18): rebated at each end, 3 screw holes at each end;
- 2 x end (pine, 232 x 18, 160 high, rising in a 100mm neck to 330mm): the
  rebates' tongues, 3 pilot holes in each edge, the handle's hole, a groove;
- 1 x bottom (plywood, 9mm, 476 x 226): in a groove in all four walls, with
  0.2mm of play a face (a param, measured by `gap()`);
- 1 x handle (pine dowel, 35mm, 500mm): glued through the two ends' holes, flush.
Bill of materials, bought in: 12 x 4 x 40mm countersunk wood screws, PVA wood
glue, a 35mm pine dowel 500mm long (cut to length), 9mm plywood 480 x 230mm, 18mm pine boards
for the sides and ends. A screw is modelled as its holes: a 4.5mm clearance
hole through the lip, countersunk (head 8mm), and a 2.8mm pilot hole (0.7 of
the screw's diameter, typical for pine) 31mm deep in the end's edge, to the
screw's tip: a 4 x 40 is the 9mm lip plus the 31mm pilot.

Departures from a skill's convention, and why:
- making-joints: the corners are rebates in solid pine, not finger joints
  (the example's corner): the user has no table saw, and the kit refuses a
  finger joint against a raised post.
- making-joints, `bottom-groove`: followed (all four walls, unglued); the
  groove is 9mm wide in 18mm walls, 6mm deep (a third), 10mm up.
- fitting-parts: the handle's hole has no clearance, it is the dowel's own
  size, right through: it is glued, a glue line, not a sliding fit. The pilot holes are
  0.7 of the screw's diameter, a woodworker's rule, not clearance() or fit().
- mounting-and-bracing: nothing is hung on a wall; its loads are the tools
  on the bottom, the hand on the grip, and the floor under the walls.

    uv run aicad build parts/tool_tote.py --root <project>"""
import math
from itertools import combinations

from aicad import (
    Assembly, Bolt, Box, Chamfer, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap, mm,
    no_interference,
)
from aicad.kits import wood

T = 18 * mm  # the walls' and ends' pine
BOTTOM_T = 9 * mm  # the bottom's plywood
SCREW = Bolt(name="WOOD_4x40", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=0 * mm, nut_h=0 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 5 * mm})  # a 4 x 40 countersunk wood screw
SCREW_LENGTH = 40 * mm
PILOT_D = 0.7 * SCREW.d  # a pine pilot hole: 0.7 of the screw's diameter, typical
SCREW_ZS = (30 * mm, 80 * mm, 130 * mm)  # up each corner, from the floor
GRIP_DEPTH = T  # the dowel goes right through each post and ends flush with its outside face
LIFT = 400  # N: 10kg of tools and the tote, swung, 3 times the static load (assumed)
PINE_ALLOWED = 20  # MPa: half of the 40MPa clear pine breaks at (typical)


class Wall(Part):
    """A long side, along x, T thick along y, standing on z = 0, its inner face +y."""

    process = "none"
    material = "pine"
    length: Length = 500 * mm
    height: Length = 160 * mm
    setback: Length = 0 * mm  # how far the end's outer face is in from the wall's end
    screwed = True  # the corner screws go through the lip left by the rebate

    def build(self):
        self.board = Box(self.length, T, self.height)
        if self.screwed:
            at = [(sign * (self.length / 2 - self.setback - T / 2), z - self.height / 2) for sign in (-1, 1) for z in SCREW_ZS]
            self.screws = Holes(clearance(SCREW), at=at).through(self.board.front)
            self.sink = Chamfer((SCREW.head_d - clearance(SCREW)) / 2, edges_between=(self.board.front, self.screws.wall))
            self.port("fixings", self.screws, hardware=SCREW)
        self.port("outside", self.board.front)  # n -y: the wall's outside face
        self.port("end_l", self.board.left)  # the wall's two end faces: its length, end to end
        self.port("end_r", self.board.right)
        self.port("foot", self.board.bottom, load="up")  # the floor holds the tote up here


class End(Part):
    """An end panel, drawn in the xz plane and T thick along y; its post's top is round."""

    process = "none"
    material = "pine"
    width: Length = 232 * mm  # across the tote, to the middle of each side's lip
    height: Length = 160 * mm  # the walls' height: where the shoulders start
    neck: Length = 100 * mm  # the post's width
    hole_z: Length = 280 * mm  # the dowel's axis above the floor
    lip: Length = 9 * mm  # the wall's thickness left outside this end's edge by the joint
    screwed = True

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, -T / 2, 0 * mm), normal="+y")  # u -x, v +z
        w, n, h = self.width / 2, self.neck / 2, self.height
        profile = (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="foot")
                   .line_to((w, h), key="edge_p").line_to((n, h + 40 * mm), key="shoulder_p")
                   .line_to((n, self.hole_z), key="post_p").arc_to((-n, self.hole_z), through=(0 * mm, self.hole_z + n), key="crown")
                   .line_to((-n, h + 40 * mm), key="post_m").line_to((-w, h), key="shoulder_m")
                   .close(key="edge_m"))
        self.panel = Extrude(profile.on(self.plane), T)
        if self.screwed:
            at = [(0 * mm, z - h / 2) for z in SCREW_ZS]
            reach = SCREW_LENGTH - self.lip  # a 4 x 40: the lip, and the rest in the end, a pilot to the tip
            self.pilot_p = Holes(PILOT_D, depth=reach, at=at).through(self.panel.side["edge_p"])
            self.pilot_m = Holes(PILOT_D, depth=reach, at=at).through(self.panel.side["edge_m"])
        self.port("outside", self.panel.end)  # the outside face, after the turn into place
        self.port("neck_p", self.panel.side["post_p"])  # the post's two sides and its crown: the wood round the hole
        self.port("neck_m", self.panel.side["post_m"])
        self.port("crown", self.panel.side["crown"])
        self.port("foot", self.panel.side["foot"], load="up")  # the floor holds the tote up here


class Bottom(Part):
    process = "none"
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 226 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("tools", self.board.top, load="down")  # the tools rest here
        self.port("underside", self.board.bottom)


class Handle(Part):
    """A round grip, modelled along x about the origin."""

    process = "none"
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 35 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length)
        self.port("grip", self.rod.side, load="up")  # the hand lifts the grip
        self.port("tip_l", self.rod.start)
        self.port("tip_r", self.rod.end)


class Tote(Assembly):
    length: Length = 500 * mm  # outside, end to end
    width: Length = 250 * mm  # outside, side to side
    height: Length = 160 * mm  # the sides' height
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    hole_z: Length = 280 * mm  # the handle's axis above the floor
    play: Length = 0.2 * mm  # the bottom's clearance in each groove, per face

    wall_cls = Wall
    end_cls = End
    setback = 0 * mm  # the ends' outer faces are flush with the sides' ends

    def reach(self):
        """How far each end goes into a side: a rebate's depth, half the side's thickness."""
        return wood.rebate_depth(T)

    def corners(self):
        """Four rebated corners: the side is cut, the end sits in it."""
        for side, wall in (("f", self.front), ("b", self.back)):
            for hand, end in (("l", self.left), ("r", self.right)):
                setattr(self, f"c{side}{hand}", wood.rebate(
                    wall, end, reason="a rebate for a hand saw: the end sits in the side's end, under its lip"))

    def build(self):
        l, w, h, back = self.length, self.width, self.height, self.setback
        self.front = self.wall_cls(length=l, height=h, setback=back).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = self.wall_cls(length=l, height=h, setback=back).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        post = dict(width=w - 2 * T + 2 * self.reach(), height=h, hole_z=self.hole_z, lip=T - self.reach())
        x = l / 2 - back - T / 2  # the ends' middle
        self.left = self.end_cls(**post).at(-x, 0 * mm, 0 * mm, turn=90 * deg)
        self.right = self.end_cls(**post).at(x, 0 * mm, 0 * mm, turn=-90 * deg)
        inside = l - 2 * (back + T)  # between the ends
        groove = wood.groove_depth(T)  # 6mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=inside + 2 * groove, width=w - 2 * T + 2 * groove).at(0 * mm, 0 * mm, self.raised)
        self.handle = Handle(length=inside + 2 * GRIP_DEPTH).at(0 * mm, 0 * mm, self.hole_z)
        self.corners()
        for name, wall in (("f", self.front), ("b", self.back), ("l", self.left), ("r", self.right)):
            setattr(self, f"g{name}", wood.groove(wall, self.bottom, clearance=self.play,
                                                  reason="the bottom floats in a groove, unglued"))
        self.hole_l = Cut(self.left, by=self.handle)
        self.hole_r = Cut(self.right, by=self.handle)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        for wall in (self.front, self.back):
            yield gap(wall.end_l, wall.end_r, at_least=499.5 * mm, at_most=500.5 * mm)
        yield gap(self.front.outside, self.back.outside, at_least=249.5 * mm, at_most=250.5 * mm)
        for end in (self.left, self.right):
            for wood_round in (end.neck_p, end.neck_m, end.crown):
                yield gap(self.handle.grip, wood_round, at_least=20 * mm)  # the hole's radius and more, typical
        yield gap(self.handle.tip_l, self.left.outside, at_most=0.5 * mm)  # flush with the posts' outside faces
        yield gap(self.handle.tip_r, self.right.outside, at_most=0.5 * mm)
        yield gap(self.bottom.underside, self.front.foot, at_least=4 * mm)
        span = self.handle.length - 2 * GRIP_DEPTH  # between the posts' inside faces
        d = self.handle.diameter / mm
        stress = LIFT * (span / mm) / 4 / (math.pi * d ** 3 / 32)  # N.mm over mm3: a point load at the middle, in MPa
        yield check(f"the handle's bending stress under a {LIFT}N lift is {PINE_ALLOWED}MPa or less, half of what clear pine breaks at (typical)",
                    stress <= PINE_ALLOWED)
        for groove in (self.gf_front, self.gb_back, self.gl_left, self.gr_right):  # the bottom drops in: 0.1 to 0.25mm a face
            for face in (self.bottom.underside, self.bottom.tools):
                yield gap(face, groove.faces, at_least=0.1 * mm, at_most=0.25 * mm)


__main_part__ = Tote
