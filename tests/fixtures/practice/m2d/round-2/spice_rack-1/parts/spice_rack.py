"""A wall-hung pine spice rack: two shelves of six jars, a rail along each
shelf's front, hung on a French cleat.

Intake (given = from the user, assumed = the designer's):
- purpose: a spice rack for the kitchen wall (given);
- what it holds: twelve round jars, 45mm across and 90mm tall, about 150g
  each when full, two shelves of six (given); about 1.8kg of jars in all, so
  about 0.9kg per shelf (computed from the given);
- the rail: along the front of each shelf, so the jars cannot fall off (given);
- the wall: plasterboard, in the kitchen (given); stud positions unknown
  (assumed: so rated plasterboard anchors, not studs);
- material: pine (given); the back is 12mm plywood (assumed: a hung cabinet's
  back, resources/numbers.md);
- tools: a saw, a drill and a router (given): so rebates, dados and a bevelled
  cleat, no finger-joint jig;
- looks: plain, but tidy (given): rail flush with the sides' front edges, no
  visible fixings from the front (assumed);
- sizes (assumed): 12mm pine, jars 48mm apart (3mm to spare per jar), 20mm
  headroom above each jar.

Options considered:
1. a carcass of two sides, a top, a middle shelf and a bottom, a plywood back
   rebated into the sides, a front rail on each shelf, hung on a French cleat;
2. an open frame of two sides and two shelves, butt-jointed and screwed to the
   wall through a thin back: screws through a back into plasterboard alone
   pull out, and butt corners are weak;
3. a hanging rail (a pine strip) across the back, screwed to the wall.
Chosen: 1 (and its cleat). The sides carry the shelves in dados and rebates
(long grain, glued), the 12mm back stops racking and takes the cleat strip,
and a French cleat spreads the load over several wall fixings and lets the
rack lift off.

Joints (making-joints; all cut with a saw, a drill and a router):
- the top and bottom boards sit in a rebate across each side's end
  (`wood.rebate`), the middle shelf in a dado in each side (`wood.dado`);
- the 12mm plywood back sits in a rebate along each side's back edge;
- each rail is flush with the sides' front edges: a rebate across each side's
  front edge (`wood.rebate(side, rail)`), the rail glued down onto its shelf.

Wall fixing: a French cleat, two pine strips 12mm thick, 200mm long, 40mm high
at the front. The wall strip is screwed through its front face to the wall with
four 4mm screws into rated plasterboard anchors (assumed: four spring toggles,
10kg each); the cabinet strip is glued and screwed to the back's rear face.
No stud finder was used (not given); if a stud is behind the cleat, screw into
it instead.

Bill of materials (bought-in: not checked): 4mm x 40mm screws, 4 rated
plasterboard anchors (spring toggles, 10kg each or more), 4mm x 25mm screws
for the cabinet cleat strip into the back, PVA glue, 12 jars.

Not modelled: grain direction, glue, wood movement (the sides' grain runs up,
the shelves' along the width, not modelled); the plywood back is glued and
screwed to every shelf's back edge (not modelled).

Departures from a skill's convention, and why: mounting-and-bracing's bracket
rules (arm length, brace, shelf fixing) are for shelf brackets; the rack hangs
on a cleat, so they are not applicable. making-joints puts a box bottom in a
groove: this has no unglued bottom, its bottom board is a shelf carried in
rebates."""
from itertools import combinations

from aicad import (M4, Assembly, Bolt, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   deg, gap, mm, no_interference)
from aicad.kits import wood

T = 12 * mm  # the pine for the sides, shelves and rails
BACK = 12 * mm  # the plywood back
CLEAT = 12 * mm  # the cleat strips' thickness: the rack stands this far off the wall
JAR_D, JAR_H = 45 * mm, 90 * mm
PER_SHELF = 6


class Side(Part):
    material = "pine"
    depth: Length = 75 * mm
    height: Length = 256 * mm

    def build(self):
        self.panel = Box(T, self.depth, self.height)
        self.port("inside", self.panel.side["+u"])  # n +x: toward the jars (the right side is turned round)


class Shelf(Part):
    material = "pine"
    width: Length = 302 * mm
    depth: Length = 63 * mm

    def build(self):
        self.board = Box(self.width, self.depth, T)
        self.port("top", self.board.top, load="down")  # six jars stand here: 6 x 150g


class UpperShelf(Shelf):
    """The middle shelf and the top: their underside is the headroom above the jars below."""

    def build(self):
        super().build()
        self.port("underside", self.board.bottom)


class Rail(Part):
    material = "pine"
    width: Length = 302 * mm
    height: Length = 15 * mm

    def build(self):
        self.bar = Box(self.width, T, self.height)
        self.port("inside", self.bar.back)  # the face the jars lean on: n +y, toward the wall


class BackPanel(Part):
    material = "plywood"
    width: Length = 302 * mm
    height: Length = 256 * mm

    def build(self):
        self.sheet = Box(self.width, BACK, self.height)


class Jar(Part):
    """A bought-in jar (not made): 45mm across, 90mm tall."""

    process = "none"
    material = "glass"

    def build(self):
        self.glass = Cylinder(JAR_D / 2, JAR_H)
        self.port("crown", self.glass.top)
        self.port("wall", self.glass.side)


class WallStrip(Part):
    """The wall strip of the French cleat: low at the wall, high at the front; its top is the 45deg bevel."""

    material = "pine"
    length: Length = 200 * mm
    h: Length = 40 * mm
    screw: Bolt = M4

    def build(self):
        t, h = CLEAT, self.h
        # a plane square to the strip's length: u out of the wall (-y), v up; extruded along -x from +length/2
        self.plane = Datum.frame(at=(self.length / 2, 0 * mm, 0 * mm), normal="-x")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="foot")
            .line_to((t, h), key="front")
            .line_to((0 * mm, h - t), key="bevel")  # up and toward the wall: rises t over t
            .close(key="wall")
            .on(self.plane),
            self.length)
        # four screws through the front face (n -y, u +x, v +z, centre 20mm up), under the bevel (28mm high at the wall)
        mid = h / 2
        self.screws = Holes(clearance(self.screw), at=[(x, v - mid) for x in (-70 * mm, 70 * mm)
                                                      for v in (8 * mm, 22 * mm)]).through(self.body.side["front"])
        self.port("wall", self.body.side["wall"], load="up")  # the wall holds it up, through the screws


class CabinetStrip(Part):
    """The wall strip turned over: bevel down and away from the wall, its flat face on the cabinet's back."""

    material = "pine"
    length: Length = 200 * mm
    h: Length = 40 * mm

    def build(self):
        t, h = CLEAT, self.h
        self.plane = Datum.frame(at=(self.length / 2, 0 * mm, 0 * mm), normal="-x")
        self.body = Extrude(
            Sketch.path(start=(t, t))
            .line_to((t, h), key="cabinet")  # the flat face on the cabinet's back
            .line_to((0 * mm, h), key="top")
            .line_to((0 * mm, 0 * mm), key="wall_side")
            .close(key="bevel")  # from (0, 0) up to (t, t): lies on the wall strip's bevel
            .on(self.plane),
            self.length)
        self.port("cabinet", self.body.side["cabinet"], load="down")  # the rack hangs from this face


class SpiceRack(Assembly):
    inner: Length = 290 * mm  # between the sides: six 45mm jars at 48mm
    depth: Length = 75 * mm  # the sides, front edge to back edge
    gap_h: Length = 110 * mm  # shelf top to the next board's underside: a 90mm jar and 20mm of headroom
    rail_h: Length = 15 * mm
    strip_h: Length = 40 * mm
    strip_z: Length = 168 * mm  # the wall strip's bottom above the rack's bottom

    def build(self):
        inner, depth, g = self.inner, self.depth, self.gap_h
        board_d = depth - BACK  # the boards and rails stop at the back
        rebate, dado = wood.rebate_depth(T), wood.dado_depth(T)  # 6mm and 4mm into a side
        height = 3 * T + 2 * g
        self.total_height = height
        x = inner / 2 + T / 2
        front = -CLEAT - depth  # y of the sides' front edge: the wall is y = 0, the back's rear face -CLEAT
        self.left = Side(depth=depth, height=height).at(-x, front + depth / 2)
        self.right = Side(depth=depth, height=height).at(x, front + depth / 2, turn=180 * deg)
        yb = front + board_d / 2  # the boards' front face is flush with the sides' front edge
        self.bottom = Shelf(width=inner + 2 * rebate, depth=board_d).at(0 * mm, yb, 0 * mm)
        self.middle = UpperShelf(width=inner + 2 * dado, depth=board_d).at(0 * mm, yb, T + g)
        self.top = UpperShelf(width=inner + 2 * rebate, depth=board_d).at(0 * mm, yb, 2 * (T + g))
        yr = front + T / 2  # the rails' front face is flush with the sides' front edge
        self.rail_low = Rail(width=inner + 2 * rebate, height=self.rail_h).at(0 * mm, yr, T)
        self.rail_high = Rail(width=inner + 2 * rebate, height=self.rail_h).at(0 * mm, yr, 2 * T + g)
        self.back = BackPanel(width=inner + 2 * rebate, height=height).at(0 * mm, -CLEAT - BACK / 2, 0 * mm)

        # the cleat: the wall strip on the wall plane (y = 0), the cabinet strip nested on its bevel
        h = self.strip_h
        self.wall_strip = WallStrip(h=h).at(0 * mm, 0 * mm, self.strip_z)
        self.cab_strip = CabinetStrip(h=h).at(0 * mm, 0 * mm, self.strip_z + h - CLEAT)

        # twelve jars: each shelf's six, against the rail, 48mm apart
        pitch = inner / PER_SHELF
        yj = front + T + JAR_D / 2 + 1.5 * mm  # 1.5mm behind the rail
        self.low_jars, self.high_jars = [], []
        for row, (z, bucket) in enumerate([(T, self.low_jars), (2 * T + g, self.high_jars)]):
            for i in range(PER_SHELF):
                jar = Jar().at(-inner / 2 + pitch * (i + 0.5), yj, z)
                setattr(self, f"jar_{row}_{i}", jar)
                bucket.append(jar)

        # joints, each named
        cabinet = "the cabinet's corner: a rebate across each side's end, glued and pinned"
        self.bottom_l = wood.rebate(self.left, self.bottom, reason=cabinet)
        self.bottom_r = wood.rebate(self.right, self.bottom, reason=cabinet)
        self.top_l = wood.rebate(self.left, self.top, reason=cabinet)
        self.top_r = wood.rebate(self.right, self.top, reason=cabinet)
        housed = "a fixed shelf is housed in a dado, so the side carries it and it braces the case"
        self.mid_l = wood.dado(self.left, self.middle, reason=housed)
        self.mid_r = wood.dado(self.right, self.middle, reason=housed)
        rail = "the rail is flush with the sides' front edges: a rebate in each, glued down onto its shelf"
        self.rl_l = wood.rebate(self.left, self.rail_low, reason=rail)
        self.rl_r = wood.rebate(self.right, self.rail_low, reason=rail)
        self.rh_l = wood.rebate(self.left, self.rail_high, reason=rail)
        self.rh_r = wood.rebate(self.right, self.rail_high, reason=rail)
        back = "the back sits in a rebate on each side's back edge: it stops racking and takes the cleat"
        self.back_l = wood.rebate(self.left, self.back, reason=back)
        self.back_r = wood.rebate(self.right, self.back, reason=back)

    def checks(self):
        boards = [self.bottom, self.middle, self.top, self.rail_low, self.rail_high, self.back]
        for side in (self.left, self.right):
            for b in boards:
                yield no_interference(b, side)
        for a, b in combinations([self.bottom, self.middle, self.top, self.back, self.rail_low, self.rail_high], 2):
            yield no_interference(a, b)
        yield no_interference(self.wall_strip, self.cab_strip)
        yield no_interference(self.cab_strip, self.back)
        for jar in (*self.low_jars, *self.high_jars):
            yield no_interference(jar, self.rail_low)
            yield no_interference(jar, self.rail_high)
        # jars: 3mm to spare each, and the end jars clear the sides
        yield gap(self.low_jars[0].wall, self.left.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        yield gap(self.low_jars[-1].wall, self.right.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        yield gap(self.high_jars[0].wall, self.left.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        yield gap(self.high_jars[-1].wall, self.right.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        for jar in self.low_jars:  # jar lift: the headroom above a jar is at least the rail's height
            yield gap(jar.crown, self.middle.underside, at_least=self.rail_h, at_most=40 * mm)
            yield gap(jar.wall, self.rail_low.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        for jar in self.high_jars:
            yield gap(jar.crown, self.top.underside, at_least=self.rail_h, at_most=40 * mm)
            yield gap(jar.wall, self.rail_high.inside, at_least=1 * mm, at_most=6 * mm, nearest=True)
        yield check("each shelf is wide enough for six jars (6 x 45mm, 2mm to spare each)",
                    self.inner >= PER_SHELF * (JAR_D + 2 * mm))
        yield check("a shelf holds 6 x 150g jars: 18mm pine spans up to about 750mm (typical); this spans 290mm",
                    self.inner <= 750 * mm)
        yield check("the cleat's wall strip top screw is within 15mm of its wall face's top (typical)",
                    self.strip_h - CLEAT - 22 * mm <= 15 * mm)
        yield check("the nested cleat's top edge is within the rack's height (cabinet strip on the back)",
                    self.strip_z + 2 * self.strip_h - CLEAT <= self.total_height)


__main_part__ = SpiceRack
