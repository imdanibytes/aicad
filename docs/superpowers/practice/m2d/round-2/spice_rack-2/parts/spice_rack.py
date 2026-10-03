"""A wall-hung pine spice rack for twelve jars: two shelves of six, a rail along
the front of each shelf so the jars cannot fall off, hung on a French cleat.

Intake (given = from the user, assumed = by the designer):
- purpose: a spice rack on a kitchen wall (given);
- what it holds: twelve round jars, 45mm across and 90mm tall, about 150g each
  full: two shelves of six, with a rail along the front of each (given);
  so about 1.8kg of jars on the wall plus the rack's own weight (derived);
- the wall: plasterboard, in the kitchen (given); no stud position given, so
  the cleat goes on rated plasterboard anchors (assumed);
- material: pine (given); a 6mm plywood back (assumed: the conventional back);
- tools: a saw, a drill and a router (given): so dados and rebates, no jig
  joints;
- plain or fancy: plain, but tidy enough for the kitchen (given): square
  clean lines, the rails flush with the sides' front edges (assumed);
- size: 15mm pine boards (assumed); each jar 3.3mm of room along the shelf and
  4mm in front of it (assumed), so a jar does not have to be wriggled in.

Options considered:
1. an open frame: sides and shelves butt-joined with screws, the rail a dowel
   between the sides; quickest, but screws into end grain and a dowel that
   loosens, and nothing to stop racking;
2. a carcass with a bevelled French cleat: sides, two shelves in dados, a top
   and a plywood back in rebates, a flat pine rail on each shelf in a rebate
   in the sides' front edges, hung on a cleat; more cuts, all of them the
   saw, drill and router the user has;
3. the same, hung by two screws through the back into the wall: simple, but
   screws through a thin back pull out of plasterboard.
Chosen: 2. The joints are the convention for a carcass in solid wood, and the
cleat spreads 1.8kg of jars over the length of the strip instead of two screws.

Pieces (every one its own Part): 2 sides, 2 shelves, a top, 2 front rails, a
back, a wall cleat strip, a cabinet cleat strip, and 12 jars (bought in, here
to prove the fit).
- sides: pine, shelves in dados (`wood.dado`), the top and the back in rebates
  (`wood.rebate`), each front rail in a rebate on the front edge
  (`wood.rebate`);
- shelves: housed in the sides, glued; the back is glued and pinned to their
  back edges and the top's;
- front rails: each sits on a shelf's top at its front, glued face to face
  (`wood.butt`, long grain to long grain), flush with the sides' front edges;
- back: 6mm plywood in rebates (it stops the rack racking);
- cabinet cleat strip: against the back's rear face, glued, and screwed
  through the back into the top board's back edge, not into the plywood alone;
- wall cleat strip: on the wall, with plasterboard anchors;
- jars: the user's jars, 12 of them, each standing on a shelf's `seat` port.

Bill of materials (named, not checked):
- about 1.6m of 15 x 65mm pine (two sides 300mm; two shelves and the top, 305mm);
- 2 x 10 x 25mm pine rail, 305mm; 2 x 12 x 40mm pine, 280mm, for the cleat;
- 1 x 6mm plywood, 305 x 285mm;
- 4 x 4 x 45mm countersunk wood screws, cabinet strip to the top's back edge;
- 3 x 4mm screws and 3 x rated plasterboard anchors (self-drilling, 10kg or
  more each), wall strip to the wall;
- PVA glue, 4 x 20mm panel pins for the back.

Departures from a skill's convention, and why:
- making-joints: the dados and the top's and the back's rebates are the
  kit's through cuts, so a dado shows at each side's front edge. A stopped dado
  is tidier, but the kit cuts through only; not modelled.
- making-joints: the front rails are in rebates on the sides' front edges, as
  the skill's table gives for a rail flush with the front edge. The side's
  front edge is notched 7.5mm above each shelf, hidden by the rail.
- mounting-and-bracing: the cleat is a hanging convention, not a shelf
  bracket, so the arm-length, brace, shelf-fixing and print-orientation
  items do not apply.
- the sides run 15mm below the lowest shelf, as a skirt: the rack hangs, it
  does not stand (assumed, for looks)."""
from itertools import combinations, product

from aicad import (M4, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap,
                   joint, mm, no_interference)
from aicad.kits import wood

SPICE_RACK_BOARD = 15 * mm


class Wood(Part):
    """Every wooden board here: furniture, no printing process."""

    process = "none"
    material = "pine"


class Side(Wood):
    """A side, its thickness along x, its depth along y, from the floor up (a foot below the lowest shelf)."""

    board: Length = SPICE_RACK_BOARD
    depth: Length = 65 * mm
    height: Length = 300 * mm

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)


class Shelf(Wood):
    """A shelf or the top: the grain runs along x. A shelf has a seat port, its top, where the jars stand."""

    width: Length = 300 * mm
    depth: Length = 59 * mm
    thickness: Length = SPICE_RACK_BOARD

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.port("seat", self.board.top, load="down")  # the jars press down on it


class UpperShelf(Shelf):
    """The upper shelf: it also has an underside port, where the headroom above the lower jars is measured to."""

    def build(self):
        super().build()
        self.port("underside", self.board.bottom)


class Top(Wood):
    """The top board, in a rebate across each side's top end: it carries nothing."""

    width: Length = 305 * mm
    depth: Length = 59 * mm
    thickness: Length = SPICE_RACK_BOARD

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.port("underside", self.board.bottom)  # the headroom above the upper jars is measured to it


class Rail(Wood):
    """A flat rail along the front of a shelf: width along x, its thickness along y, its height up z."""

    width: Length = 305 * mm
    thickness: Length = 10 * mm
    height: Length = 25 * mm

    def build(self):
        self.bar = Box(self.width, self.thickness, self.height)
        self.port("inside", self.bar.back)  # the face the jars stand behind


class Back(Wood):
    """The 6mm plywood back, modelled flat: its +y ends up vertical."""

    material = "plywood"
    width: Length = 305 * mm
    height: Length = 285 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)
        self.port("face", self.sheet.bottom)  # n -z, u -x, v +y


class WallCleat(Wood):
    """The wall strip: low at the wall, high at the front, its top a 45deg bevel rising its own thickness.
    Modelled with the wall at y = 0 and the strip out along +y, its length along x."""

    length: Length = 280 * mm
    thick: Length = 12 * mm
    height: Length = 40 * mm  # its front face's height
    fixing_x: Length = 100 * mm  # the end screws' distance from the middle

    def build(self):
        t, h = self.thick, self.height
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.strip = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="foot")
            .line_to((t, h), key="front")
            .line_to((0 * mm, h - t), key="bevel")  # up and toward the wall
            .close(key="wall")
            .on(self.plane),
            self.length)
        # the front's frame: n +y, u -x, v +z, at its middle; three screws through into the wall at the strip's
        # half height, below the wall face's top (h - t)
        self.screws = Holes(clearance(M4), at=[(-self.fixing_x, 0 * mm), (0 * mm, 0 * mm), (self.fixing_x, 0 * mm)]
                            ).through(self.strip.side["front"])
        self.port("wall", self.strip.side["wall"], load="up")  # the wall holds it up, through the anchors
        fixings = self.port("fixings", self.screws, hardware=M4)
        self.allow("unused-port", on=fixings, reason="the screws go in by hand; the anchors are in the bill of materials")


class CabinetCleat(Wood):
    """The cabinet strip: the wall strip turned over, its bevel facing down and away from the wall. Modelled with
    the wall at y = 0, its flat face on the cabinet at y = thick."""

    length: Length = 280 * mm
    thick: Length = 12 * mm
    height: Length = 40 * mm
    screw_rise: Length = 32.5 * mm  # the screws' height above the strip's foot
    screw_x: Length = 120 * mm  # the end screws' distance from the middle

    def build(self):
        t, h = self.thick, self.height
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.strip = Extrude(
            Sketch.path(start=(t, h))
            .line_to((0 * mm, h), key="top")
            .line_to((0 * mm, 0 * mm), key="wall_face")  # the face against the wall
            .line_to((t, t), key="bevel")  # down and away from the wall
            .close(key="back")  # the flat face on the cabinet
            .on(self.plane),
            self.length)
        # the wall face's frame: n -y, u +x, v +z, at its middle (height h / 2): screws through into the top board
        v = self.screw_rise - h / 2
        self.screws = Holes(clearance(M4), at=[(-self.screw_x, v), (-self.screw_x / 3, v), (self.screw_x / 3, v),
                                               (self.screw_x, v)]).through(self.strip.side["wall_face"])
        self.port("hanging", self.strip.side["back"], load="down")  # the cabinet hangs from it, on the cabinet
        fixings = self.port("fixings", self.screws, hardware=M4)
        self.allow("unused-port", on=fixings, reason="the screws go in by hand; the anchors are in the bill of materials")

    def z_screw(self, foot):
        """The screws' height in the rack, given the strip's foot there."""
        return foot + self.screw_rise


class Jar(Part):
    """A full spice jar, 45mm across, 90mm tall, about 150g: bought in, here to prove the fit."""

    process = "none"
    material = "spice_jar"
    diameter: Length = 45 * mm
    height: Length = 90 * mm

    def build(self):
        self.body = Cylinder(self.diameter / 2, self.height)
        self.port("foot", self.body.bottom)
        self.port("top", self.body.top)
        self.port("side", self.body.side)


class SpiceRack(Assembly):
    board: Length = SPICE_RACK_BOARD
    depth: Length = 65 * mm  # the sides, front to back, the back's plywood included
    back: Length = 6 * mm  # the back's plywood
    rail_t: Length = 10 * mm
    rail_h: Length = 25 * mm  # above the shelf
    foot: Length = 15 * mm  # the floor to the lowest shelf's underside
    jar_gap: Length = 120 * mm  # a shelf's top to the next shelf's or the top's underside: a 90mm jar and 30mm to lift it
    span: Length = 290 * mm  # between the sides: six jars and room to take them
    cleat_t: Length = 12 * mm
    cleat_h: Length = 40 * mm
    JARS = 6
    jar_d: Length = 45 * mm
    jar_h: Length = 90 * mm

    def height(self) -> Length:
        return self.foot + 2 * (self.board + self.jar_gap) + self.board

    def undersides(self) -> list[Length]:
        step = self.board + self.jar_gap
        return [self.foot, self.foot + step, self.foot + 2 * step]  # the lower shelf, the upper, the top

    def build(self):
        b, h, depth, back = self.board, self.height(), self.depth, self.back
        x = self.span / 2 + b / 2
        dado, rebate = wood.dado_depth(b), wood.rebate_depth(b)  # 5mm and 7.5mm into a side
        self.left = Side(board=b, depth=depth, height=h).at(-x, 0 * mm)
        self.right = Side(board=b, depth=depth, height=h).at(x, 0 * mm, turn=180 * deg)
        self.levels = Datum.offsets(self.origin, self.undersides())
        boards = dict(depth=depth - back, thickness=b)  # the boards stop at the back
        in_front = (0 * mm, -back / 2)  # on a level, v is +y: toward the back
        self.low = Shelf(width=self.span + 2 * dado, **boards).on(self.levels[0], offset=in_front)
        self.high = UpperShelf(width=self.span + 2 * dado, **boards).on(self.levels[1], offset=in_front)
        self.top = Top(width=self.span + 2 * rebate, **boards).on(self.levels[2], offset=in_front)
        # the rails stand on the shelves' tops, at the front, flush with the sides' front edges
        self.rail_levels = Datum.offsets(self.origin, [u + b for u in self.undersides()[:2]])
        at_front = (0 * mm, -depth / 2 + self.rail_t / 2)
        rail = dict(width=self.span + 2 * rebate, thickness=self.rail_t, height=self.rail_h)
        self.rail_low = Rail(**rail).on(self.rail_levels[0], offset=at_front)
        self.rail_high = Rail(**rail).on(self.rail_levels[1], offset=at_front)
        # the back, in a rebate along each side's back edge, from the lowest shelf's underside to the top
        self.back_plane = Datum.frame(at=(0 * mm, depth / 2 - back, 0 * mm), normal="+y")  # u -x, v +z
        back_h = h - self.foot
        self.back_panel = Back(width=self.span + 2 * rebate, height=back_h, thickness=back)
        joint(self.back_plane, self.back_panel.face, offset=(0 * mm, self.foot + back_h / 2, 0 * mm))
        # the cleat: the cabinet strip behind the back at the top, the wall strip beneath it, bevels together
        t, ch = self.cleat_t, self.cleat_h
        wall_y = depth / 2 + t  # the wall's plane
        z_cab = h - ch  # the cabinet strip's foot; its top is flush with the sides' top
        self.cab_cleat = CabinetCleat(thick=t, height=ch, screw_rise=h - b / 2 - z_cab).at(
            0 * mm, wall_y, z_cab, turn=180 * deg)
        self.wall_cleat = WallCleat(thick=t, height=ch).at(0 * mm, wall_y, z_cab - (ch - t), turn=180 * deg)
        # the jars: six on each shelf, against the back, their feet on the shelves' seats
        pitch = self.span / self.JARS
        for name, shelf in (("low", self.low), ("high", self.high)):
            for i in range(self.JARS):
                jar = Jar(diameter=self.jar_d, height=self.jar_h)
                setattr(self, f"jar_{name}{i}", jar)
                # the seat's frame: u +x, v +y, at the shelf's middle; the jar's back against the back's inner face
                joint(shelf.seat, jar.foot, offset=(-self.span / 2 + pitch * (i + 0.5),
                                                    depth / 2 - back - self.jar_d / 2 + back / 2, 0 * mm))
        # the joints
        housing = "a fixed shelf is housed in a dado, so the side carries it and it braces the rack"
        for (name, shelf), (hand, side) in product((("low", self.low), ("high", self.high)),
                                                   (("l", self.left), ("r", self.right))):
            setattr(self, f"dado_{name}{hand}", wood.dado(side, shelf, reason=housing))
        for hand, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"top_{hand}", wood.rebate(side, self.top,
                                                     reason="the top sits in a rebate across the side's end"))
            setattr(self, f"back_{hand}", wood.rebate(side, self.back_panel,
                                                      reason="the back sits in a rebate: it stops racking"))
            setattr(self, f"rail_low_{hand}", wood.rebate(side, self.rail_low,
                                                          reason="the rail is flush with the front edge"))
            setattr(self, f"rail_high_{hand}", wood.rebate(side, self.rail_high,
                                                           reason="the rail is flush with the front edge"))
        self.glue_low = wood.butt(self.low, self.rail_low, reason="the rail is glued along its length to the shelf's top")
        self.glue_high = wood.butt(self.high, self.rail_high, reason="the rail is glued along its length to the shelf's top")

    def checks(self):
        boards = [self.low, self.high, self.top, self.back_panel, self.rail_low, self.rail_high]
        for side in (self.left, self.right):
            for board in boards:
                yield no_interference(board, side)
        for a, b in combinations(boards, 2):
            yield no_interference(a, b)
        yield no_interference(self.cab_cleat, self.wall_cleat)
        yield no_interference(self.cab_cleat, self.back_panel)
        yield no_interference(self.wall_cleat, self.back_panel)
        for name, rail, above in (("low", self.rail_low, self.high), ("high", self.rail_high, self.top)):
            jars = [getattr(self, f"jar_{name}{i}") for i in range(self.JARS)]
            for jar in jars:
                yield no_interference(jar, rail)
                yield no_interference(jar, self.back_panel)
                yield gap(jar.side, rail.inside, at_least=2 * mm)  # a jar is not wedged behind the rail
                # a jar lifts straight over the rail: the headroom above it is at least the rail's height
                yield gap(jar.top, above.underside, at_least=self.rail_h)
            for a, b in zip(jars, jars[1:]):
                yield no_interference(a, b)
            yield no_interference(jars[0], self.left)
            yield no_interference(jars[-1], self.right)
        yield check("six jars fit between the sides, with 2mm or more to spare each (assumed room)",
                    self.span / self.JARS - self.jar_d >= 2 * mm)
        yield check("the rail is 25mm: about a quarter of a 90mm jar, so it stops it sliding off (typical)",
                    self.rail_h >= 20 * mm and self.rail_h <= self.jar_gap - self.jar_h)
        yield check("the top wall screw is within 15mm of the wall strip's top at the wall (typical)",
                    (self.cleat_h - self.cleat_t) - self.cleat_h / 2 <= 15 * mm)
        yield check("the cabinet strip's screws land in the top board's back edge, not the plywood alone",
                    self.height() - self.board + clearance(M4) / 2 <= self.cab_cleat.z_screw(self.height() - self.cleat_h)
                    <= self.height() - clearance(M4) / 2)


__main_part__ = SpiceRack
