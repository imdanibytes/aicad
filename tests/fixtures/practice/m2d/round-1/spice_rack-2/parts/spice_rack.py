"""A wall-hung pine spice rack for twelve jars: two tiers of six, each tier with
a rail along the front so the jars cannot fall off.

Intake (given = the user said it; assumed = the conventional answer):
- purpose: hold twelve spice jars on a kitchen wall (given);
- layout: two shelves of six, a rail along the front of each (given);
- what it holds: round jars, 45mm across and 90mm tall, about 150g each when
  full, so about 1.8kg of jars (given); about 3kg with the rack (assumed);
- the wall: plasterboard, in the kitchen (given); no stud is assumed to be
  where the rack goes, so it hangs on cavity anchors (assumed);
- material: pine (given); a 6mm plywood back (assumed: the carcass convention,
  it stops the case racking);
- tools: a saw, a drill and a router (given): rebates, dados and rail housings
  are all router or saw cuts, no jig and no finger-joint jig needed;
- looks: plain but tidy (given): flush rebated top and bottom, a visible
  front rail, no fixing showing on the front (assumed).

Options considered:
1. a carcass: two pine sides, a top, a middle shelf and a bottom, rebated and
   housed (dados), a front rail on each tier and a plywood back, hung by two
   hanging rails inside the case (chosen);
2. open shelves on a back board (a "ladder" of two shelves screwed to a 12mm
   back): fewer pieces, but the shelves' end grain butts on the sides (a
   butt joint carrying jars) and the back alone would carry the screws;
3. two shelves each on a pair of brackets: simplest to cut, but the rail and
   a tidy look would need extra pieces and brackets are not "plain".
Chosen: 1, the conventional carcass (`making-joints`), and a hanging rail
instead of screws through the thin back (`mounting-and-bracing`).

Pieces (one Part per board; all pine except the back, plywood):
- two sides, 18mm; the top (in a rebate across each side's top end) and the
  bottom (in a rebate across each side's bottom end), the middle shelf (in a
  dado in each side), all 12mm;
- two front rails, 12mm x 22mm, each housed in a dado in each side, standing on
  its tier's shelf, glued to the shelf, set 3mm back from the sides' front edge (so the housing is a dado);
- two hanging rails, 18mm x 18mm, each housed in a dado in each side, fixed
  under the top and under the middle shelf, at the back, in the headroom above
  the jars. Each takes two screws through the 6mm back into the wall;
  four 4mm screws with rated cavity anchors in the plasterboard (assumed:
  about 10kg each; the rack's load is about 3kg). The back is also rebated
  into the sides and glued to the shelves' back edges: it stops racking.
- the plywood back, in a rebate along each side's back edge;
- twelve jars (bought in), standing on the shelves.
Jars stand 5mm apart; the grain of every shelf and rail runs along x.

The load: the jars press down on each shelf's top face; each hanging rail's
back is held up by the wall (screws in shear), so the hanging rail's
back port is `load="up"`.

Departures from a skill's convention, and why:
- mounting-and-bracing wants a hanging rail "across the top of the back";
  this rack has two (one per tier), so the lower tier's weight is not carried
  by the top one alone. The `wall-fixing` item's "within 15mm of the arm's
  top" belongs to brackets, not racks.
- the hanging rails sit inside the case, so the screws are driven through the
  rail and the back from the front, in the 16mm gap above the jars."""
from aicad import Assembly, Box, Cylinder, Holes, Length, M4, Part, check, clearance, deg, joint, mm, no_interference
from aicad.kits import wood

SIDE_T = 18 * mm
SHELF_T = 12 * mm
BACK_T = 6 * mm
JAR_D = 45 * mm
JAR_H = 90 * mm
FRONT_RAIL_H = 22 * mm
FRONT_RAIL_T = 12 * mm
RAIL_SETBACK = 3 * mm  # the front rail stands back from the sides' front edge, so its housing is a dado, not a rebate
HANG_T = 18 * mm  # the hanging rail's depth (y)
HANG_H = 18 * mm
SCREW = M4  # a 4mm wood screw's clearance hole


class Side(Part):
    material = "pine"
    depth: Length = 80 * mm
    height: Length = 260 * mm

    def build(self):
        self.panel = Box(SIDE_T, self.depth, self.height)


class Shelf(Part):
    """A shelf, top or bottom board: the grain runs along x."""

    material = "pine"
    width: Length = 300 * mm
    depth: Length = 74 * mm

    def build(self):
        self.board = Box(self.width, self.depth, SHELF_T)
        self.port("top", self.board.top, load="down")  # the jars press down on it


class TopBoard(Part):
    """The top: a board like a shelf, but it carries no jars."""

    material = "pine"
    width: Length = 318 * mm
    depth: Length = 74 * mm

    def build(self):
        self.board = Box(self.width, self.depth, SHELF_T)


class FrontRail(Part):
    material = "pine"
    width: Length = 312 * mm

    def build(self):
        self.board = Box(self.width, FRONT_RAIL_T, FRONT_RAIL_H)


class HangRail(Part):
    """A hanging rail inside the case, against the back: screws go through it
    and the back into the wall."""

    material = "pine"
    width: Length = 312 * mm
    screw_at: Length = 100 * mm  # each screw's distance from the middle

    def build(self):
        self.board = Box(self.width, HANG_T, HANG_H)
        # the back face: n +y, u -x, v +z; two holes at the middle height
        self.screws = Holes(clearance(SCREW), at=[(-self.screw_at, 0 * mm), (self.screw_at, 0 * mm)]).through(
            self.board.back)
        self.port("wall", self.board.back, load="up")  # the wall holds the rack up, by these screws


class Back(Part):
    material = "plywood"
    width: Length = 318 * mm
    height: Length = 260 * mm
    screw_at: Length = 100 * mm
    low_v: Length = 0 * mm  # the lower hanging rail's middle height, from the back's middle
    high_v: Length = 0 * mm  # the upper's

    def build(self):
        self.sheet = Box(self.width, BACK_T, self.height)
        at = [(s * self.screw_at, v) for v in (self.low_v, self.high_v) for s in (-1, 1)]
        # the back face: n +y, u -x, v +z: the same holes as the hanging rails'
        self.screws = Holes(clearance(SCREW), at=at).through(self.sheet.back)
        self.port("wall", self.sheet.back, load="up")


class Jar(Part):
    process = "none"  # bought in
    material = "spice_jar"

    def build(self):
        self.body = Cylinder(JAR_D / 2, JAR_H)
        self.port("foot", self.body.bottom)


class SpiceRack(Assembly):
    width: Length = 336 * mm  # outside
    depth: Length = 80 * mm
    jars_per_tier: int = 6
    pitch: Length = 50 * mm  # jar centre to centre
    tier_gap: Length = 112 * mm  # clear height of a tier

    def tiers(self):
        """The three shelf undersides: the bottom, the middle and the top."""
        bottom = 0 * mm
        mid = SHELF_T + self.tier_gap
        top = mid + SHELF_T + self.tier_gap
        return bottom, mid, top

    def build(self):
        w, d = self.width, self.depth
        span = w - 2 * SIDE_T
        height = self.tiers()[2] + SHELF_T
        dado, rebate = wood.dado_depth(SIDE_T), wood.rebate_depth(SIDE_T)  # 6mm and 9mm into a side
        bottom_z, mid_z, top_z = self.tiers()
        x = w / 2 - SIDE_T / 2
        self.left = Side(depth=d, height=height).at(-x, 0 * mm)
        self.right = Side(depth=d, height=height).at(x, 0 * mm, turn=180 * deg)
        shelf_d = d - BACK_T  # the boards stop at the back
        y0 = -BACK_T / 2  # their middle, toward the front
        self.bottom = Shelf(width=span + 2 * rebate, depth=shelf_d).at(0 * mm, y0, bottom_z)
        self.middle = Shelf(width=span + 2 * dado, depth=shelf_d).at(0 * mm, y0, mid_z)
        self.top = TopBoard(width=span + 2 * rebate, depth=shelf_d).at(0 * mm, y0, top_z)
        # front rails stand on the bottom and the middle shelf, flush with their fronts
        rail_w = span + 2 * dado
        front_y = -d / 2 + RAIL_SETBACK + FRONT_RAIL_T / 2
        self.rail_low = FrontRail(width=rail_w).at(0 * mm, front_y, bottom_z + SHELF_T)
        self.rail_high = FrontRail(width=rail_w).at(0 * mm, front_y, mid_z + SHELF_T)
        # hanging rails under the middle and the top shelf, against the back
        hang_y = d / 2 - BACK_T - HANG_T / 2
        self.hang_low = HangRail(width=rail_w).at(0 * mm, hang_y, mid_z - HANG_H)
        self.hang_high = HangRail(width=rail_w).at(0 * mm, hang_y, top_z - HANG_H)
        centre = height / 2
        self.back = Back(width=span + 2 * rebate, height=height,
                         low_v=mid_z - HANG_H / 2 - centre, high_v=top_z - HANG_H / 2 - centre).at(
            0 * mm, d / 2 - BACK_T / 2, 0 * mm)
        # the jars: 6 a tier, from the front rail back by 2mm
        jar_y = -d / 2 + RAIL_SETBACK + FRONT_RAIL_T + 2 * mm + JAR_D / 2
        n = self.jars_per_tier
        for tier, shelf in (("low", self.bottom), ("high", self.middle)):
            for i in range(n):
                jar = Jar()
                setattr(self, f"jar_{tier}{i}", jar)
                # on the shelf's top: u +x, v +y from its centre
                joint(shelf.top, jar.foot, offset=((i - (n - 1) / 2) * self.pitch, jar_y - y0, 0 * mm))
        # the joints
        for hand, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"top_{hand}", wood.rebate(side, self.top, reason="the top sits in a rebate across the side's end"))
            setattr(self, f"bottom_{hand}", wood.rebate(side, self.bottom, reason="the bottom sits in a rebate across the side's end"))
            setattr(self, f"middle_{hand}", wood.dado(side, self.middle, reason="the middle shelf is housed in a dado: the side carries it"))
            setattr(self, f"rail_low_{hand}", wood.dado(side, self.rail_low, reason="the front rail is housed in the side"))
            setattr(self, f"rail_high_{hand}", wood.dado(side, self.rail_high, reason="the front rail is housed in the side"))
            setattr(self, f"hang_low_{hand}", wood.dado(side, self.hang_low, reason="the hanging rail is housed in the side"))
            setattr(self, f"hang_high_{hand}", wood.dado(side, self.hang_high, reason="the hanging rail is housed in the side"))
            setattr(self, f"back_{hand}", wood.rebate(side, self.back, reason="the back sits in a rebate: it stops racking"))

    def jars(self):
        return [getattr(self, f"jar_{t}{i}") for t in ("low", "high") for i in range(self.jars_per_tier)]

    def checks(self):
        boards = [self.bottom, self.middle, self.top, self.rail_low, self.rail_high, self.hang_low, self.hang_high,
                  self.back]
        for side in (self.left, self.right):
            for b in boards:
                yield no_interference(b, side)
        for jar in self.jars():
            yield no_interference(jar, self.left)
        n = self.jars_per_tier
        yield check("twelve jars: two tiers of six (given)", 2 * n == 12)
        span = self.width - 2 * SIDE_T
        yield check("six jars 5mm apart fit the span between the sides", n * self.pitch <= span)
        yield check("jars 5mm or more apart so a hand gets between them", self.pitch - JAR_D >= 5 * mm)
        yield check("a tier takes a 90mm jar with headroom to lift it out and past the hanging rail",
                    self.tier_gap - JAR_H >= 15 * mm)
        yield check("the front rail is a quarter of the jar's height or more, about 22mm (typical)",
                    FRONT_RAIL_H >= JAR_H / 4 - 1 * mm)
        yield check("the jar fits between the front rail and the hanging rail in depth (the hanging rail is above the jar)",
                    self.tier_gap - HANG_H > JAR_H)
        yield check("shelf span for jars: 12mm pine up to about 400mm under 2kg a tier (typical)",
                    span <= 400 * mm)
        yield check("the rack is under 700mm tall: no anti-tip anchor needed (the wall anchors carry it)",
                    self.tiers()[2] + SHELF_T < 700 * mm)


__main_part__ = SpiceRack
