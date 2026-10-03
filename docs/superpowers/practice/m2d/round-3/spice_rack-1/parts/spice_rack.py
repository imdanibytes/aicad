"""A wall-hung pine spice rack: twelve jars, two shelves of six, a rail along
the front of each shelf, hung on a French cleat.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a spice rack on the kitchen wall (given);
- what it holds: twelve round jars, 45mm across and 90mm tall, about 150g
  each when full, two shelves of six (given); about 1.8kg of jars, and with
  the rack itself about 4kg (assumed from the jars' mass);
- the rail: a rail along the front of each shelf so the jars cannot fall off
  (given);
- the wall: plasterboard, in the kitchen (given); no stud position known, so
  the cleat is fixed with named plasterboard anchors (assumed);
- material: pine (given); the thin back is 6mm plywood (assumed: the
  conventional carcass back);
- tools: a saw, a drill and a router (given): every joint is sawn or routed
  (a dado, a rebate), no table-saw jig is needed;
- plain or fancy: plain, but tidy enough for the kitchen (given): square
  boards, flush rails and top, nothing applied (assumed finish: sanded and
  oiled or varnished, wipeable);
- sizes the jars decide (assumed): a 50mm pitch (5mm of finger room between
  jars), 120mm between a shelf and the board above it, 52mm of free depth
  behind the rail; the rest follows.

Options considered:
1. Sides, two shelves and a top in dados and rebates, a rail on each shelf,
   a 6mm back in rebates, hung on a French cleat. A carcass: it will not
   rack, every joint is long grain on long grain, the router cuts all of it.
2. The same, but the rails are dowels or a brass rod through the sides:
   fiddlier in the wall of a 12mm side, and a rod gives no stop to a small
   jar; no stronger.
3. Open shelves butt-jointed and screwed, hung by two screws through the
   back (the shortcut): end grain screwed, a loaded shelf carried by
   screws, the carcass hanging from a 6mm back. Not the design.
Chosen: 1, for the conventional carcass joints and for a hanging that does
not rest on a thin back. Hanging: a French cleat (a 45deg strip on the wall,
a mating strip behind the carcass) rather than a hanging rail or screws
through the back (`mounting-and-bracing`).

Pieces and joints (every board its own Part, `process = "none"`):
- two sides, 12mm pine, 70mm deep, 291mm tall; their feet run 15mm below the
  bottom shelf (a skirt);
- two shelves, 12mm pine, each in a `wood.dado` in each side, a third of the
  side deep (4mm), so the sides carry the jars; the bottom shelf is a fixed
  shelf in dados, the sides 15mm past it, not in an end rebate;
- a top, 12mm pine, in a `wood.rebate` across each side's top end (it
  carries nothing);
- two front rails, 12mm pine, 28mm tall, each flush with the sides' front
  edges in a `wood.rebate` on the front edge of each side, and glued on its
  shelf's top; a quarter to a third of a 90mm jar (22.5 to 30mm);
- a back, 6mm plywood, in a `wood.rebate` along each side's back edge, glued
  and pinned to every shelf's back edge: it stops racking;
- the cabinet strip of the cleat, 12mm pine, glued to the back's rear face
  at the top and screwed through the back into the top board's back edge
  (glue and screws) so the weight goes into the carcass's top, not into the
  6mm back alone;
- the wall strip of the cleat, 12mm pine, screwed to the wall through three
  clearance holes;
- twelve jars (bought in, glass and spice), stood on the shelves.
The pieces are glued in their joints, and the back is glued and pinned. Grain runs along every board's length.

Bill of materials (named, not checked):
- 3 x 4 x 40mm wood screws and 3 x rated plasterboard cavity anchors (a
  spring toggle or a self-drilling cavity anchor rated 10kg or more each in
  12.5mm plasterboard), through the wall strip into the wall, in M4
  clearance holes; into a stud instead if one is found behind the cleat;
- 3 x 3.5 x 30mm wood screws, countersunk, through the cabinet strip and the
  back into the top board's back edge, with glue (assumed);
- 12 x 1.2mm panel pins for the back, and PVA glue;
- 12 x spice jars, 45mm across, 90mm tall, about 150g full (given).
Not modelled: grain, glue, finish, the anchors' and screws' ratings, stud
position. The rack is hung level with a spirit level and the cabinet strip
is lowered onto the wall strip.

Departures from a skill's convention, and why: `making-joints` asks for a
back in rebates (done) and says the carcass layout is a later skill, so the
sides, depth and shelf spacing are the jars'; `mounting-and-bracing` has no
bracket here (a rack hangs on a cleat); its Check item on the arm is not
applicable. The cleat's cabinet strip screws into the top board's back edge,
through the back, rather than to every shelf: stated here, not hidden.

    uv run aicad build parts/spice_rack.py --root docs/superpowers/practice/m2d/round-3/spice_rack-1"""
from aicad import (Assembly, Box, Datum, Extrude, Holes, Length, M4, Part, Sketch, check, clearance, deg, gap,
                   mm, no_interference)
from aicad.kits import wood

T = 12 * mm  # the pine boards
BACK_T = 6 * mm  # the plywood back
JAR_D, JAR_H = 45 * mm, 90 * mm  # given
CLEAT = 12 * mm  # the cleat strips' thickness: the 45deg bevel rises this much
STRIP_H = 45 * mm  # the cleat strips' height at their tall side
WALL_FIXINGS = (-100 * mm, 0 * mm, 100 * mm)  # the wall strip's screws, along x


class Side(Part):
    material = "pine"
    depth: Length = 70 * mm  # front to back, along y
    height: Length = 291 * mm

    def build(self):
        self.panel = Box(T, self.depth, self.height)
        self.port("inside", self.panel.right)  # the face the shelves are housed in (n +x in its own axes)


class Top(Part):
    """The top board, 12mm, its grain along x; it carries nothing."""

    material = "pine"
    width: Length = 300 * mm
    depth: Length = 64 * mm

    def build(self):
        self.board = Box(self.width, self.depth, T)
        self.port("underside", self.board.bottom)  # what a jar's crown lifts toward


class Shelf(Top):
    """A shelf: the top board's shape, carrying jars."""

    def build(self):
        super().build()
        self.port("top", self.board.top, load="down")  # what stands on it (the jars) pushes down


class Rail(Part):
    material = "pine"
    width: Length = 312 * mm
    height: Length = 28 * mm

    def build(self):
        self.bar = Box(self.width, T, self.height)
        self.port("inner", self.bar.back)  # the face the jars stand against (n +y)


class Back(Part):
    material = "plywood"
    width: Length = 312 * mm
    height: Length = 291 * mm

    def build(self):
        self.sheet = Box(self.width, BACK_T, self.height)
        # the rear face, against the wall side: the cabinet strip holds the rack up through it
        self.port("rear", self.sheet.back, load="up")
        self.port("front", self.sheet.front)  # the face the jars stand against


class WallStrip(Part):
    """The cleat's wall strip: low at the wall, high at the front, its 45deg bevel up and toward the wall.
    Modelled in the rack's own axes: the wall face at y = 0, the body in -y, the foot on z = 0."""

    material = "pine"
    length: Length = 300 * mm
    height: Length = STRIP_H  # at the front; the wall face is CLEAT lower
    fix_z: Length = 22 * mm  # the screws' height above the foot (11mm under the wall face's top)

    def build(self):
        t, h = CLEAT, self.height
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((-t, 0 * mm), key="foot")
            .line_to((-t, h), key="front")
            .line_to((0 * mm, h - t), key="bevel")
            .close(key="wall")
            .on(self.plane), self.length)
        # three screws through the strip, on the front face (n -y, u +x, v +z), centred at mid-height
        mid = h / 2
        self.screws = Holes(clearance(M4), at=[(x, self.fix_z - mid) for x in WALL_FIXINGS]).through(
            self.profile.side["front"])
        self.port("wall", self.profile.side["wall"], load="up")  # the wall holds it up, through the screws
        self.port("bevel", self.profile.side["bevel"])  # no load stated on a bevel; only measured against its mate


class CabinetStrip(Part):
    """The cleat's cabinet strip: the same profile turned over, its bevel down and away from the wall.
    Modelled in the rack's own axes: the flat face on the cabinet at y = 0, the body in +y, the wall-side
    bottom on z = 0."""

    material = "pine"
    length: Length = 300 * mm
    height: Length = STRIP_H  # at the wall side; the flat face is CLEAT lower

    def build(self):
        t, h = CLEAT, self.height
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.profile = Extrude(
            Sketch.path(start=(t, 0 * mm))
            .line_to((0 * mm, t), key="bevel")
            .line_to((0 * mm, h), key="flat")
            .line_to((t, h), key="top")
            .close(key="wall_side")
            .on(self.plane), self.length)
        self.port("flat", self.profile.side["flat"], load="down")  # the cabinet hangs from it, pressing down
        self.port("bevel", self.profile.side["bevel"])  # no load stated on a bevel; only measured against its mate


class Jar(Part):
    """A bought-in spice jar with its spice, 45mm across and 90mm tall, about 150g."""

    material = "full_jar"
    process = "none"

    def build(self):
        self.body = Extrude(Sketch.circle(JAR_D / 2), JAR_H)
        self.port("foot", self.body.start, load="up")  # it rests on the shelf: the shelf pushes up on its foot
        self.port("side", self.body.side)
        self.port("crown", self.body.end)


class SpiceRack(Assembly):
    width: Length = 324 * mm  # outside
    depth: Length = 70 * mm
    foot: Length = 15 * mm  # the sides below the bottom shelf's underside: a skirt (10 to 20mm)
    clear: Length = 120 * mm  # a shelf's top to the underside of the board above: a 90mm jar and 30mm to lift it
    rail: Length = 28 * mm  # 22.5 to 30mm: a quarter to a third of the jar
    pitch: Length = 50 * mm  # one jar's width, with 5mm of room
    jars: int = 6  # per shelf

    def build(self):
        w, d = self.width, self.depth
        span = w - 2 * T  # inside, between the sides: 300mm
        dado, rebate = wood.dado_depth(T), wood.rebate_depth(T)  # 4mm and 6mm into a side
        z1 = self.foot  # the bottom shelf's underside
        z2 = z1 + T + self.clear  # the upper shelf's underside
        z3 = z2 + T + self.clear  # the top's underside
        height = z3 + T  # the sides' height
        self.levels = Datum.offsets(self.origin, [z1, z2, z3])
        x = w / 2 - T / 2
        back_y = d / 2 - BACK_T / 2
        in_front = (0 * mm, -BACK_T / 2)  # on a level, v is +y: the boards stop at the back
        board_d = d - BACK_T
        self.left = Side(depth=d, height=height).at(-x, 0 * mm)
        self.right = Side(depth=d, height=height).at(x, 0 * mm, turn=180 * deg)  # its inside face turns to -x
        self.shelf_low = Shelf(width=span + 2 * dado, depth=board_d).on(self.levels[0], offset=in_front)
        self.shelf_high = Shelf(width=span + 2 * dado, depth=board_d).on(self.levels[1], offset=in_front)
        self.top = Top(width=span + 2 * rebate, depth=board_d).on(self.levels[2], offset=in_front)
        # a rail stands on its shelf's top, flush with the sides' front edge
        rail_y = -d / 2 + T / 2
        self.rail_low = Rail(width=span + 2 * rebate, height=self.rail).at(0 * mm, rail_y, z1 + T)
        self.rail_high = Rail(width=span + 2 * rebate, height=self.rail).at(0 * mm, rail_y, z2 + T)
        self.back = Back(width=span + 2 * rebate, height=height).at(0 * mm, back_y, 0 * mm)

        # the cleat: wall at y = d/2 + CLEAT; the cabinet strip behind the back at the top (flat face
        # CLEAT-lower than the strip's wall side), the wall strip below it, bevels nesting
        wall_y = d / 2 + CLEAT
        strip_h = STRIP_H
        cab_z = height - strip_h  # the cabinet strip's wall-side bottom
        self.cabinet_strip = CabinetStrip(length=span, height=strip_h).at(0 * mm, d / 2, cab_z)
        self.wall_strip = WallStrip(length=span, height=strip_h).at(0 * mm, wall_y, cab_z - (strip_h - CLEAT))

        # the jars: six on each shelf, centred in the depth behind the rail
        free_y = (-d / 2 + T + (d / 2 - BACK_T)) / 2  # between the rail's back and the back's front
        jar_v = free_y - (-BACK_T / 2)  # relative to the shelf's centre
        self.jars_low, self.jars_high = [], []
        for k in range(self.jars):
            u = (k - (self.jars - 1) / 2) * self.pitch
            for shelf, name, store in ((self.shelf_low, "low", self.jars_low), (self.shelf_high, "high", self.jars_high)):
                jar = Jar().on(shelf.top, offset=(u, jar_v))
                setattr(self, f"jar_{name}_{k}", jar)
                store.append(jar)

        housing = "a fixed shelf is housed in a dado in each side, so the sides carry the jars (the bottom one too, with a skirt below it)"
        for hand, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"dado_low_{hand}", wood.dado(side, self.shelf_low, reason=housing))
            setattr(self, f"dado_high_{hand}", wood.dado(side, self.shelf_high, reason=housing))
            setattr(self, f"top_{hand}", wood.rebate(side, self.top, reason="the top sits in a rebate across the side's end: it carries nothing"))
            setattr(self, f"rail_low_{hand}", wood.rebate(side, self.rail_low, reason="a front rail flush with the side's front edge sits in a rebate on it"))
            setattr(self, f"rail_high_{hand}", wood.rebate(side, self.rail_high, reason="a front rail flush with the side's front edge sits in a rebate on it"))
            setattr(self, f"back_{hand}", wood.rebate(side, self.back, reason="the back sits in a rebate on the side's back edge: it stops racking"))

    def checks(self):
        jar = JAR_H
        yield check("a front rail is a quarter to a third of the jar's height (typical, 22.5 to 30mm)",
                    jar / 4 <= self.rail <= jar / 3)
        yield check("a fixed bottom shelf has the sides 10 to 20mm past it (a skirt, typical)",
                    10 * mm <= self.foot <= 20 * mm)
        yield check("shelf span for books or jars: 18mm pine up to about 750mm (typical); here 12mm pine, far less",
                    self.width - 2 * T <= 750 * mm)
        yield check("six jars at the pitch fit between the sides (given: 45mm jars)",
                    self.jars * self.pitch <= self.width - 2 * T and self.pitch > JAR_D)
        yield check("two or more fixings in the wall strip (typical)", len(WALL_FIXINGS) >= 2)
        yield check("the top wall fixing is within 15mm of the wall strip's top, the wall face (typical)",
                    (STRIP_H - CLEAT) - self.wall_strip.fix_z <= 15 * mm)
        for name, shelf, board in (("low", self.shelf_low, self.shelf_high), ("high", self.shelf_high, self.top)):
            for k in (0, self.jars - 1):
                jar_ = getattr(self, f"jar_{name}_{k}")
                # jar lift: the headroom above the jar's crown, measured, is at least the rail's height
                yield gap(jar_.crown, board.underside, at_least=self.rail)
                yield gap(jar_.side, getattr(self, f"rail_{name}").inner, at_least=2 * mm)
                yield gap(jar_.side, self.back.front, at_least=2 * mm)
            for k in range(self.jars - 1):
                yield gap(getattr(self, f"jar_{name}_{k}").side, getattr(self, f"jar_{name}_{k + 1}").side, at_least=3 * mm)
        yield gap(self.cabinet_strip.bevel, self.wall_strip.bevel, at_most=0.5 * mm)
        boards = [self.shelf_low, self.shelf_high, self.top, self.rail_low, self.rail_high, self.back]
        for side in (self.left, self.right):
            for board in boards:
                yield no_interference(board, side)
        yield no_interference(self.cabinet_strip, self.wall_strip)
        yield no_interference(self.cabinet_strip, self.back)
        yield no_interference(self.wall_strip, self.back)
        yield gap(self.left.inside, self.right.inside, at_least=self.jars * self.pitch, at_most=self.jars * self.pitch + 10 * mm)


__main_part__ = SpiceRack
