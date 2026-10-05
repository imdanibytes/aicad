"""A pine tool tote: an open-top box 500mm long with a round handle along its
middle, between two tall ends.

Intake:
- purpose: carry hand tools around the house (given);
- what it carries: about 10kg (given); I design for three times that on the
  handle, because a tote is swung, set down hard and knocked about (given:
  "knocked about"; the factor 3 is assumed);
- length: about 500mm (given), taken as the outside length of the sides;
- width, height: 240mm wide and 160mm to the rim (assumed: room for a
  hammer, a drill, a saw's length laid across, a few clamps);
- handle: a round pine rail along the middle, its axis 90mm above the rim
  (assumed: the conventional open-top tote has a tall end board at each end
  and a dowel between them; a hand needs 50mm or more below the rail);
- plain or fancy: plain (assumed); the ends are shaped as an upright for the
  handle, with 45deg shoulders;
- material: pine (given), 18mm boards (assumed, the common thickness); the
  bottom is 9mm pine plywood (assumed: pine-faced plywood does not move, so
  it can float in its grooves; a solid-pine panel would need room for 4mm
  of swelling across its width, which the kit's groove cannot model);
- tools: a saw, a drill and clamps (given): so a hand-sawn corner (rebate,
  not a finger joint that needs a jig), grooves sawn and chiselled, a hole
  bored for the handle, and a glue-up held in clamps;
- finish: none stated; sanded, oiled (assumed, not modelled).

Options considered (modelled in `options/`, compared with
`aicad compare parts/tool_tote.py options/tool_tote_divider.py
options/tool_tote_divider_finger.py`, which wrote out/compare/compare.md):
1. Handle: a round pine rail between two tall end boards (chosen:
   `parts/tool_tote.py`, 500 x 240 x 292.5mm, 3271g, 6 parts) against a
   board along the middle with a hand hole, housed in a dado in each end
   (`options/tool_tote_divider.py`, 500 x 240 x 230mm, 3680g, 6 parts). The
   divider weighs 410g more (12%), cuts the box into two 93mm-wide
   compartments (a saw or a drill will not lie across), and needs a hand
   hole sawn out; the rail leaves the box open and is a drill and a saw.
   The rail also gives a round grip, 30 to 40mm being comfortable (typical).
2. Corners: a rebate (the end board sits in a step sawn in each side's end),
   glued and pinned (chosen) against a finger (box) joint
   (`options/tool_tote_divider_finger.py`, same size and mass as the
   rebated divider; the corners differ, and the ends run the full 240mm).
   A finger joint is the stronger corner but needs a table saw and a jig, and
   the user has a hand saw. It also cannot join the chosen layout:
   `wood.finger_joint(front, left)` is refused (`bad-joinery`) when the end
   board stands 132mm above the side, because a finger joint needs both boards
   to end level along the corner. So the finger option is modelled on the
   divider box, whose ends stop at the rim. A plain glued butt is out: a
   tote's ends hang from the handle, and end grain does not glue.
3. Bottom: a 9mm pine plywood panel floating in a groove in all four walls
   (chosen, the box-bottom convention, unglued) against screwing it under the
   walls' edges: the groove keeps the underside clean and the weight in the
   walls' lips.

The load path: the hand lifts the rail, the rail's ends bear in blind holes
in the two end boards (the rail is glued 12mm into each, 2/3 of their
thickness), each end board hangs from its upright and is held to the sides by
its rebates (glue on long grain), and the bottom, floating in its grooves,
rests on the lips below them. The box stands on the walls' bottom edges.

Bought-in and consumables (bill of materials):
- 1 x 35mm pine dowel (a handle rail), 488mm long, straight-grained, no knots;
- 8 x 1.6 x 40mm brads, to pin each corner while the glue sets (2 per
  corner, driven by hand: no holes modelled);
- PVA wood glue (not on the bottom panel: it floats in its grooves);
- sandpaper and oil or wax.

Departures from a skill's convention: none that the user did not choose.
Axes: the tote's length is x, its width y, its height z, standing on z=0.
"""
from itertools import combinations
from math import pi

from aicad import Assembly, Box, Cut, Datum, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

LOAD_KG = 10  # what it carries (given)
DYNAMIC = 3  # the handle is designed for this many times the load (swung, set down hard): assumed
SOFTWOOD_BENDING = 10  # N/mm2: a typical design bending stress for clear pine in a short lift
G = 9.81


class Side(Part):
    """A long wall, along x, `wall` thick along y, its inner face +y."""
    material = "pine"
    length: Length = 500 * mm
    height: Length = 160 * mm
    wall: Length = 18 * mm

    def build(self):
        self.board = Box(self.length, self.wall, self.height)
        self.port("inside", self.board.back)  # the inner face, n +y
        self.port("foot", self.board.bottom, load="up")  # the tote stands on this edge: the floor pushes up


class End(Part):
    """An end board, `wall` thick along y, its inner face +y: a rectangle to the
    sides' height, then 45deg shoulders up to an upright that carries the
    handle. A box with its two top corners sawn away."""
    material = "pine"
    width: Length = 222 * mm  # across the box, between the sides' rebates
    height: Length = 160 * mm  # up to the shoulders: the sides' height
    upright: Length = 76 * mm  # the upright's width
    top: Length = 290 * mm  # the end board's full height
    wall: Length = 18 * mm

    def build(self):
        w, u = self.width / 2, self.upright / 2
        h1 = self.height
        h2 = h1 + (w - u)  # the 45deg shoulder meets the upright here
        self.blank = Box(self.width, self.wall, self.top)  # the whole board, then the two corners cut away
        self.plane = Datum.frame(at=(0 * mm, self.wall / 2, 0 * mm), normal="+y")  # the inner face's plane, n +y, u -x, v +z
        away = 10 * mm  # the cut reaches past the board, so no face is shared
        for sign, name in ((1, "shoulder_a"), (-1, "shoulder_b")) if self.top > h1 else ():  # no upright: a plain board
            notch = (Sketch.path(start=(sign * (w + away), h1 - away))  # on the 45deg line through (w, h1)
                     .line_to((sign * u, h2))
                     .line_to((sign * u, self.top + away))
                     .line_to((sign * (w + away), self.top + away))
                     .close())
            self.add(name, Extrude(notch.on(self.plane), self.wall, cut=True))
        self.port("inside", self.blank.back)  # the inner face, n +y
        self.port("foot", self.blank.bottom, load="up")  # the tote stands on this edge: the floor pushes up


class Bottom(Part):
    """The bottom panel, floating in a groove in all four walls."""
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 216 * mm
    thickness: Length = 9 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)
        self.port("tools", self.board.top, load="down")  # the tools rest here: they push down


class Handle(Part):
    """A round rail along x, glued into a blind hole in each end board."""
    material = "pine"
    length: Length = 488 * mm
    diameter: Length = 35 * mm

    def build(self):
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # the rail's -x end
        self.rail = Extrude(Sketch.circle(self.diameter / 2).on(self.plane), self.length)
        self.port("grip", self.rail.side, load="up")  # the hand lifts the rail


class ToolTote(Assembly):
    length: Length = 500 * mm  # outside, along x (given)
    width: Length = 240 * mm  # outside, along y
    height: Length = 160 * mm  # to the rim
    wall: Length = 18 * mm  # the walls' pine
    bottom_t: Length = 9 * mm  # the bottom's plywood
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    grip_rise: Length = 90 * mm  # the handle's axis above the rim
    handle_d: Length = 35 * mm
    handle_depth: Length = 12 * mm  # how far the rail is glued into each end board
    top_margin: Length = 25 * mm  # the upright's wood above the handle's hole
    upright: Length = 76 * mm  # the end boards' upright, which carries the handle

    def build(self):
        self.axis = self.height + self.grip_rise  # the handle's height above the floor
        self.inner_l = self.length - 2 * self.wall  # between the ends
        self.make_box()
        self.make_handle()

    def end_top(self):
        """The end boards' full height: the upright reaches past the handle's hole."""
        return self.axis + self.handle_d / 2 + self.top_margin

    def end_width(self):
        """An end board is `wall` less than the width: it sits in a rebate in each side, reaching half its thickness in."""
        return self.width - 2 * (self.wall - wood.rebate_depth(self.wall))

    def make_box(self):
        l, w, h, t = self.length, self.width, self.height, self.wall
        self.front = Side(length=l, height=h, wall=t).at(0 * mm, -w / 2 + t / 2, 0 * mm)
        self.back = Side(length=l, height=h, wall=t).at(0 * mm, w / 2 - t / 2, 0 * mm, turn=180 * deg)
        end = dict(width=self.end_width(), height=h, upright=self.upright, top=self.end_top(), wall=t)
        self.left = End(**end).at(-l / 2 + t / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = End(**end).at(l / 2 - t / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(t)  # how far the bottom reaches into each wall
        self.bottom = Bottom(length=self.inner_l + 2 * depth, width=w - 2 * t + 2 * depth, thickness=self.bottom_t
                             ).at(0 * mm, 0 * mm, self.raised)
        self.corners()
        for name in ("front", "back", "left", "right"):
            setattr(self, f"g_{name}", wood.groove(getattr(self, name), self.bottom, clearance=0.2 * mm,
                                                   reason="the bottom floats in a groove, unglued"))

    def corners(self):
        self.c_fl = wood.rebate(self.front, self.left, reason="hand-sawn corner, glued and pinned")
        self.c_fr = wood.rebate(self.front, self.right, reason="hand-sawn corner, glued and pinned")
        self.c_bl = wood.rebate(self.back, self.left, reason="hand-sawn corner, glued and pinned")
        self.c_br = wood.rebate(self.back, self.right, reason="hand-sawn corner, glued and pinned")

    def make_handle(self):
        self.handle = Handle(length=self.inner_l + 2 * self.handle_depth, diameter=self.handle_d).at(0 * mm, 0 * mm, self.axis)
        self.hole_left = Cut(self.left, by=self.handle)
        self.hole_right = Cut(self.right, by=self.handle)

    def checks(self):
        yield from self.box_checks([self.front, self.back, self.left, self.right, self.bottom, self.handle])
        yield from self.handle_checks()

    def box_checks(self, parts):
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield gap(self.left.inside, self.right.inside, at_least=self.inner_l - 0.1 * mm, at_most=self.inner_l + 0.1 * mm)
        inner_w = self.width - 2 * self.wall
        yield gap(self.front.inside, self.back.inside, at_least=inner_w - 0.1 * mm, at_most=inner_w + 0.1 * mm)
        yield check("the bottom's groove starts 4mm or more above the walls' bottom edge (typical)", self.raised >= 4 * mm)

    def handle_checks(self):
        t, d = self.wall / mm, self.handle_d / mm
        force = LOAD_KG * G * DYNAMIC  # N
        stress = (force * (self.inner_l / mm) / 4) / (pi * d ** 3 / 32)  # N/mm2, a point load at midspan
        yield check(f"the rail bends under {DYNAMIC} x {LOAD_KG}kg at midspan with less than {SOFTWOOD_BENDING}N/mm2 (typical design stress, pine)",
                    stress <= SOFTWOOD_BENDING)
        yield check("the rail is 30 to 40mm across, a comfortable grip (typical)", 30 <= d <= 40)
        clear = (self.grip_rise - self.handle_d / 2) / mm  # the rail's underside above the rim
        yield check("fingers pass under the rail: 50mm or more between the rim and the rail (typical)", clear >= 50)
        yield check("the rail enters each end board by at most 2/3 of its thickness, so the outer face stays whole (typical)",
                    self.handle_depth / mm <= 2 / 3 * t)
        left = (self.upright - self.handle_d) / self.upright  # the share of the upright's width the hole leaves
        yield check("the rail's hole leaves at least half of the upright's width (a hole takes no more than half a member, typical)",
                    left >= 0.5)


__main_part__ = ToolTote
