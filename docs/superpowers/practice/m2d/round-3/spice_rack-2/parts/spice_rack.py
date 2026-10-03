"""A pine spice rack for a kitchen wall: twelve jars, two shelves of six, a
rail along each shelf's front so the jars cannot fall off.

Intake (given = from the user's request or answers, assumed = my choice):
- purpose: hold twelve spice jars on a kitchen wall, in two shelves of six,
  a rail across the front of each shelf so a jar cannot fall off (given);
- what it carries: round jars 45mm across and 90mm tall, about 150g each
  full: 0.9kg a shelf, 1.8kg in all, resting on the shelves (given);
- the wall: plasterboard, in a kitchen (given); stud positions are not known
  (assumed), so it hangs on rated plasterboard anchors, not on studs;
- material: pine (given): 18mm boards for the carcass, a 6mm plywood back
  (assumed: the conventional back);
- tools: a saw, a drill and a router (given): dados, rebates and the rails'
  rebates are all router work, the cleat's 45deg bevel a saw cut (assumed);
- plain or fancy: plain, but tidy enough for the kitchen (given): square
  joints, no overhang, nothing decorative; a clear finish (assumed);
- sizes: one jar deep, six across; 5mm of room round each jar (assumed).

Options considered:
1. a nailed-up open frame: two ends, two shelves, butt joints, hung by two
   screws through the back into plasterboard: quickest, but end grain does not
   glue, and screws through a thin back and into plasterboard alone pull out;
2. a carcass of two sides, a bottom shelf and a middle shelf in dados, a top
   and a 6mm back in rebates, a rail in a rebate in each side's front edge,
   hung on a pine French cleat (chosen): joints a router makes, glue on long
   grain, and the cleat spreads the weight over three anchors;
3. a rack of dowels and a plank for the rail: no joinery, but the rail has
   nothing to stop a jar sliding sideways and it is not what a woodworker
   would call a rack.
Chosen: 2, because the user has a router, and it is the casework convention
(`making-joints`, `mounting-and-bracing`).

The layout, from the user's numbers: six jars at 50mm centres is a 300mm
span between the sides; one 45mm jar plus 7mm of room is a 52mm depth between
the rail and the back. The shelf is a fixed carcass bottom that carries the
load, so it is in a dado in each side with the sides running 15mm past it as
a skirt (`making-joints`: 10 to 20mm); the top carries nothing and is in a
rebate across each side's end. Each shelf's rail is 25mm tall (a quarter to a
third of 90mm), and the headroom over a jar (30mm) is more than the rail, so a
jar lifts straight out over it.

Hanging (`mounting-and-bracing`, a rack on a wall: a French cleat): a 12mm
pine wall strip with a 45deg bevel, screwed to the plasterboard (low at the
wall, high at the front), and a matching strip glued to the back of the rack
and screwed through the back into the top's back edge. The rack's back stands
the strip's thickness (12mm) off the wall. The rack and its jars weigh about
3.4kg (measured); the cleat takes three screws and three anchors, so each carries
about 1.1kg, well inside a cavity anchor's rating.

Bill of materials (named, not modelled; `check(..., True)` would prove nothing):
- 2 x 18 x 70 x 309mm pine sides;
- 2 x 18 x 64mm pine shelves, 312mm long (the bottom shelf and the middle one);
- 1 x 18 x 64 x 318mm pine top;
- 2 x 12 x 25 x 318mm pine front rails;
- 1 x 6mm plywood back, 318 x 294mm;
- 2 x 12mm pine cleat strips, 300mm long (one on the wall, one on the rack);
- glue (PVA) in every joint; shelves, top and back also pinned; the rails glued
  to the shelves' edges and into the sides' rebates;
- 3 x 4 x 40mm wood screws and 3 cavity anchors for plasterboard, rated at 10kg
  or more each, through the wall strip (heads countersunk);
- 3 x 4 x 50mm wood screws through the rack's strip and the back into the
  top's back edge;
- 12 x jars (45mm across, 90mm tall, 150g full), the user's own.

Not modelled: grain, glue, the finish, the screw heads' countersinks.
Departures from a skill's convention: `making-joints` has no box bottom in a
groove here (the bottom is a loaded shelf, so a dado, as it asks); a French
cleat's bevel is a saw cut at the stated rise, there is no kit call for it.

    uv run aicad build parts/spice_rack.py --root docs/superpowers/practice/m2d/round-3/spice_rack-2
"""
from aicad import (M4, Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap,
                   mm, no_interference)
from aicad.kits import wood

BOARD = 18 * mm  # the carcass pine
BACK = 6 * mm  # the plywood back
JAR_D = 45 * mm  # given
JAR_H = 90 * mm  # given


class Side(Part):
    """A side: its thickness along x, its depth along y, running floor to top."""

    material = "pine"
    depth: Length = 70 * mm
    height: Length = 309 * mm

    def build(self):
        self.panel = Box(BOARD, self.depth, self.height)


class Shelf(Part):
    """A shelf, or the top: the grain runs along x. Its top face is where the jars rest."""

    material = "pine"
    width: Length = 312 * mm
    depth: Length = 64 * mm

    carries = True  # the top carries nothing, so no seat

    def build(self):
        self.board = Box(self.width, self.depth, BOARD)
        if self.carries:
            self.port("seat", self.board.top, load="down")  # what rests on it presses down on it


class Top(Shelf):
    carries = False


class Rail(Part):
    """A rail across a shelf's front, flush with the sides' front edges."""

    material = "pine"
    length: Length = 318 * mm
    thick: Length = 12 * mm
    height: Length = 25 * mm

    def build(self):
        self.bar = Box(self.length, self.thick, self.height)


class BackPanel(Part):
    material = "plywood"
    width: Length = 318 * mm
    height: Length = 294 * mm

    def build(self):
        self.sheet = Box(self.width, BACK, self.height)


class Cleat(Part):
    """A French cleat strip, a section of height h and thickness t drawn on a plane square to its length
    (u out of the wall, so -y; v up) and extruded along -x from the strip's +x end. The wall strip is low at the
    wall (its top at h - rise) and high at the front (h); the rack's strip is the mating wedge above that bevel.
    Its origin is the wall plane, the middle of its length, the strip's lowest point at the wall (z = 0)."""

    material = "pine"
    length: Length = 300 * mm
    thick: Length = 12 * mm  # t: along u
    rise: Length = 12 * mm  # the bevel's rise over t; 45deg when equal to t
    height: Length = 40 * mm  # the front's height (wall strip), or the wedge's height at the wall (rack strip)
    on_rack = False  # the wall strip; RackCleat is the mating wedge
    screw: Bolt = M4

    def build(self):
        t, r, h = self.thick, self.rise, self.height
        self.plane = Datum.frame(at=(self.length / 2, 0 * mm, 0 * mm), normal="-x")
        if not self.on_rack:
            path = (Sketch.path(start=(0 * mm, 0 * mm))
                    .line_to((t, 0 * mm), key="foot")
                    .line_to((t, h), key="front")
                    .line_to((0 * mm, h - r), key="bevel")  # up, and toward the wall
                    .close(key="wall"))
        else:
            path = (Sketch.path(start=(0 * mm, 0 * mm))
                    .line_to((t, r), key="bevel")  # down and away from the wall, on the wall strip's
                    .line_to((t, h), key="cabinet")  # the flat face on the rack's back
                    .line_to((0 * mm, h), key="top")
                    .close(key="wall_side"))
        self.strip = Extrude(path.on(self.plane), self.length)
        if not self.on_rack:
            # three screws through the front face into the wall, 100mm apart
            self.screws = Holes(clearance(self.screw), at=[(-100 * mm, 0 * mm), (0 * mm, 0 * mm), (100 * mm, 0 * mm)]
                                ).through(self.strip.side["front"])
            self.port("wall", self.strip.side["wall"], load="up")  # the wall holds it up, through the screws
        else:
            # three screws through the strip and the back into the top's back edge (the face is h - r tall)
            self.screws = Holes(clearance(self.screw), at=[(-100 * mm, 5 * mm), (0 * mm, 5 * mm), (100 * mm, 5 * mm)]
                                ).through(self.strip.side["cabinet"])
            self.port("on_rack", self.strip.side["cabinet"], load="down")  # the rack hangs from it


class RackCleat(Cleat):
    on_rack = True


class Jar(Part):
    """A full spice jar as a solid cylinder, standing on its foot: 150g at the project's full_jar density."""

    material = "full_jar"
    diameter: Length = JAR_D
    height: Length = JAR_H

    def build(self):
        self.body = Extrude(Sketch.circle(self.diameter / 2), self.height)


class SpiceRack(Assembly):
    width: Length = 336 * mm  # outside
    depth: Length = 70 * mm  # the sides' depth, front to back
    skirt: Length = 15 * mm  # the sides below the bottom shelf's underside
    clear: Length = 120 * mm  # shelf top to the next board's underside
    rail_h: Length = 25 * mm
    rail_t: Length = 12 * mm
    pitch: Length = 50 * mm  # one jar's width on the shelf, centre to centre
    JARS = 6  # per shelf

    @property
    def height(self) -> Length:
        return self.skirt + 3 * BOARD + 2 * self.clear

    def build(self):
        span = self.width - 2 * BOARD
        dado, rebate = wood.dado_depth(BOARD), wood.rebate_depth(BOARD)  # 6mm and 9mm into a side
        back_y = self.depth / 2 - BACK  # the back's front face
        x = self.width / 2 - BOARD / 2
        self.left = Side(depth=self.depth, height=self.height).at(-x, 0 * mm)
        self.right = Side(depth=self.depth, height=self.height).at(x, 0 * mm)
        shelf_depth = self.depth - BACK  # the boards stop at the back
        in_front = (0 * mm, -BACK / 2)  # on a level, v is +y, toward the back
        self.levels = Datum.offsets(self.origin, [self.skirt, self.skirt + BOARD + self.clear,
                                                  self.skirt + 2 * BOARD + 2 * self.clear])
        self.bottom = Shelf(width=span + 2 * dado, depth=shelf_depth).on(self.levels[0], offset=in_front)
        self.middle = Shelf(width=span + 2 * dado, depth=shelf_depth).on(self.levels[1], offset=in_front)
        self.top = Top(width=span + 2 * rebate, depth=shelf_depth).on(self.levels[2], offset=in_front)
        self.back = BackPanel(width=span + 2 * rebate, height=self.height - self.skirt).at(
            0 * mm, back_y + BACK / 2, self.skirt)
        # the rails: flush with the sides' front edges, standing on their shelves, their ends in rebates
        rail_len = span + 2 * wood.rebate_depth(BOARD)
        front_y = -self.depth / 2 + self.rail_t / 2
        self.rail_bottom = Rail(length=rail_len, thick=self.rail_t, height=self.rail_h).at(
            0 * mm, front_y, self.skirt + BOARD)
        self.rail_middle = Rail(length=rail_len, thick=self.rail_t, height=self.rail_h).at(
            0 * mm, front_y, self.skirt + 2 * BOARD + self.clear)
        # the joints, each named
        housed = "a loaded shelf is housed in a dado: the side carries it, and it braces the carcass"
        for name, board in (("bottom", self.bottom), ("middle", self.middle)):
            setattr(self, f"dado_{name}_l", wood.dado(self.left, board, reason=housed))
            setattr(self, f"dado_{name}_r", wood.dado(self.right, board, reason=housed))
        for hand, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"top_{hand}", wood.rebate(side, self.top, reason="the top sits in a rebate across the side's end"))
            setattr(self, f"back_{hand}", wood.rebate(side, self.back, reason="the back sits in a rebate: it stops racking"))
            setattr(self, f"rail_b_{hand}", wood.rebate(
                side, self.rail_bottom, reason="the rail is flush with the side's front edge: a rebate in that edge"))
            setattr(self, f"rail_m_{hand}", wood.rebate(
                side, self.rail_middle, reason="the rail is flush with the side's front edge: a rebate in that edge"))
        # the jars: six on each shelf, on the shelf's seat port, between the rail and the back
        room = shelf_depth - self.rail_t  # the shelf's depth less the rail: the jar's room front to back
        jar_v = (self.rail_t + room / 2) - shelf_depth / 2  # from the shelf's middle (v +y, toward the back)
        for s, shelf in (("a", self.bottom), ("b", self.middle)):
            for i in range(self.JARS):
                u = (i - (self.JARS - 1) / 2) * self.pitch
                setattr(self, f"jar_{s}{i}", Jar().on(shelf.seat, offset=(u, jar_v)))
        # the cleat: the rack's strip below the top, the wall strip behind it, bevels together
        t = 12 * mm
        wall_y = self.depth / 2 + t  # the wall plane
        h = 40 * mm
        top_z = self.height
        self.rack_cleat = RackCleat(height=h).at(0 * mm, wall_y, top_z - h)
        self.wall_cleat = Cleat(height=h).at(0 * mm, wall_y, top_z - h - (h - t))

    def checks(self):
        jar_h, rail = JAR_H, self.rail_h
        boards = [self.bottom, self.middle, self.top, self.back, self.rail_bottom, self.rail_middle]
        for side in (self.left, self.right):
            for board in boards:
                yield no_interference(board, side)
        yield no_interference(self.rack_cleat, self.wall_cleat)
        yield no_interference(self.rack_cleat, self.back)
        yield no_interference(self.wall_cleat, self.back)
        for board in (self.bottom, self.middle, self.top, self.back, self.rail_bottom, self.rail_middle):
            yield no_interference(self.wall_cleat, board)
        for s, rail_part, above in (("a", self.rail_bottom, self.middle), ("b", self.rail_middle, self.top)):
            row = [getattr(self, f"jar_{s}{i}") for i in range(self.JARS)]
            for jar in row:
                for other in (rail_part, self.back, above):
                    yield no_interference(jar, other)
            for a, b in zip(row, row[1:]):
                yield no_interference(a, b)
            yield no_interference(row[0], self.left)
            yield no_interference(row[-1], self.right)
        yield check("the sides run 10 to 20mm past the bottom shelf (a skirt, typical)",
                    10 * mm <= self.skirt <= 20 * mm)
        yield check("the rail is a quarter to a third of the jar's height (typical)",
                    jar_h / 4 <= rail <= jar_h / 3)
        yield check("jar lift: the headroom over a jar is at least the rail's height (typical)",
                    self.clear - jar_h >= rail)
        yield check("each shelf's six jars fit between the sides at their pitch",
                    self.JARS * self.pitch <= self.width - 2 * BOARD and self.pitch > JAR_D)
        yield check("a jar fits between the rail and the back, with room to lift",
                    self.depth - BACK - self.rail_t > JAR_D)
        yield check("a dado is no deeper than half the side (a third is typical)",
                    wood.dado_depth(BOARD) <= BOARD / 2)
        yield check("the bevel's rise equals its thickness: 45deg (typical)",
                    self.rack_cleat.rise == self.rack_cleat.thick)


__main_part__ = SpiceRack
