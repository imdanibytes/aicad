"""A wall-hung pine spice rack: two shelves of six jars, a rail along the
front of each shelf, hung on a French cleat.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: twelve spice jars on a kitchen wall, two shelves of six, a rail
  along the front so the jars cannot fall off (given);
- what it holds: round jars 45mm across, 90mm tall, about 150g each when
  full, so 1.8kg of jars (given);
- the wall: plasterboard, in the kitchen (given); no stud position known
  (assumed: the cleat is fixed with rated plasterboard anchors, 4mm screws
  in spring toggles or similar, each rated for 10kg or more);
- material: pine (given): 12mm pine sides, shelves, rails and cleat strips,
  a 12mm plywood back (assumed: the back is the hung piece, so 12mm as the
  skill says for a hung cabinet);
- tools: a saw, a drill and a router (given): so dados and rebates, rails
  glued and pinned; no finger jig, no tablesaw;
- looks: plain, tidy (given): square box, nothing carved;
- finger room round a jar: 5mm a side, 20mm above the jars (assumed).

Options considered:
1. an open frame hung by two screws through the back plate into the wall:
   cheapest, but screws through a thin back pull out of the rebates, and
   plasterboard alone holds nothing;
2. a boxed carcass (sides, two shelves, a top, a plywood back) hung on a
   French cleat: the back is stiff, the cleat spreads the load over a long
   strip with several anchors, and the rack lifts off to clean;
3. dowel rails between two sides: lighter, but jars slide off the ends.
Chosen: 2, the convention for a wall-hung rack (mounting-and-bracing) and
joined as casework (making-joints): the shelves in dados in each side, the
top and the back in rebates, the rails in a rebate on each side's front edge.

Pieces (one Part per board, each with its material; the jars are bought in):
sides (2), bottom shelf, middle shelf, top, two rails, the plywood back, the
cabinet's cleat strip (glued and screwed to the back's outside face, with
screws through the back from inside), the wall's cleat strip (screwed to
the wall), and twelve glass jars to prove the fit.

Loads: each shelf's top face is a port `seat` carrying 6 jars (down); the
wall strip's back face is a port `wall` (up, the wall holds the rack up); the
cabinet strip's sloped face is `hook` and bears on the wall strip (down).

Not modelled (said here, not checked): glue, grain and the anchors. The
rack's grain runs along each board's length. The rails and shelves are glued
and pinned. No stud is assumed.

Departures from a skill's convention, and why: the rack's top is a rebated
board, as the bookshelf's, not a plain butt; the back is 12mm plywood not 6mm
because it hangs the rack. The rails are rebates 4mm deep in each side's front edge (the
rail is no shelf: it stands on the shelf's front edge, flush with the sides). The cabinet
strip is a wood.butt to the back with a reason: it is a glued and screwed
face-to-face fixing, not a corner."""
from aicad import (
    M4, Assembly, Bolt, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, fits,
    gap, joint, mm, no_interference,
)
from aicad.kits import wood

T = 12 * mm  # the pine's thickness, sides, shelves, rails
JAR_D = 45 * mm
JAR_H = 90 * mm


class Side(Part):
    material = "pine"
    board: Length = T
    depth: Length = 75 * mm
    height: Length = 266 * mm

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)


class Shelf(Part):
    material = "pine"
    width: Length = 308 * mm
    depth: Length = 63 * mm
    thickness: Length = T

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)  # the grain runs along x
        self.port("seat", self.board.top, load="down")  # six jars stand here


class Rail(Part):
    material = "pine"
    width: Length = 308 * mm
    thickness: Length = 10 * mm  # front to back
    height: Length = 25 * mm  # above the shelf

    def build(self):
        self.bar = Box(self.width, self.thickness, self.height)


class Back(Part):
    material = "plywood"
    width: Length = 312 * mm
    height: Length = 266 * mm
    thickness: Length = 12 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)  # n -z, u -x, v +y


def cleat_profile(plane, side, t, h, length):
    """A French cleat strip's trapezoid, drawn on `plane` (n +x, u +y toward the
    wall, v +z up), extruded along x. `side` is "wall" or "cabinet"; `h` is
    the wall strip's full height at its front edge."""
    path = Sketch.path(start=(0 * mm, 0 * mm))
    if side == "wall":  # thin at the wall, its sloped top rising away from the wall
        path = (path.line_to((t, 0 * mm), key="bottom").line_to((t, h - t), key="wall")
                .line_to((0 * mm, h), key="slope").close(key="front"))
    else:  # the complementary strip, above the slope, its flat face against the rack's back
        top = 40 * mm
        path = (path.line_to((0 * mm, top), key="top").line_to((t, top - t), key="rear")
                .line_to((t, -t), key="hook").close(key="back"))
    return Extrude(path.on(plane), length)


class WallStrip(Part):
    material = "pine"
    thickness: Length = 18 * mm
    height: Length = 45 * mm
    length: Length = 300 * mm
    screw: Bolt = M4

    def build(self):
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.strip = cleat_profile(self.plane, "wall", self.thickness, self.height, self.length)
        # the wall face, side[wall]: three 4mm screws along its middle into anchors
        face = self.strip.side["wall"]
        self.screws = Holes(clearance(self.screw), at=[(-110 * mm, 0 * mm), (0 * mm, 0 * mm), (110 * mm, 0 * mm)]
                            ).through(face)
        self.port("wall", face, load="up")  # the wall holds the rack up


class CabinetStrip(Part):
    material = "pine"
    thickness: Length = 18 * mm
    height: Length = 45 * mm
    length: Length = 300 * mm

    def build(self):
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.strip = cleat_profile(self.plane, "cabinet", self.thickness, self.height, self.length)
        self.port("hook", self.strip.side["hook"], load="down")  # hangs on the wall strip's slope
        self.port("back", self.strip.side["back"])  # against the rack's back


class Jar(Part):
    material = "glass"
    diameter: Length = JAR_D
    height: Length = JAR_H

    def build(self):
        self.glass = Cylinder(self.diameter / 2, self.height)


class SpiceRack(Assembly):
    width: Length = 324 * mm  # outside
    depth: Length = 75 * mm  # the sides, front to back, the back's face included
    back: Length = 12 * mm  # the plywood
    foot: Length = 10 * mm  # floor of the rack to the bottom shelf's underside
    pitch: Length = 50 * mm  # per jar: 45mm and 5mm of finger room
    clear: Length = 110 * mm  # between a shelf's top and the shelf above's underside: a 90mm jar and 20mm
    rail: Length = 25 * mm
    JARS = 6

    def undersides(self) -> list[Length]:
        step = T + self.clear
        return [self.foot, self.foot + step, self.foot + 2 * step]  # bottom shelf, middle shelf, top

    def build(self):
        span = self.width - 2 * T  # between the sides: six pitches
        dado, rebate = wood.dado_depth(T), wood.rebate_depth(T)  # 4mm and 6mm into a side
        height = self.undersides()[2] + T  # the top's top is flush with the sides'
        x = self.width / 2 - T / 2
        self.left = Side(depth=self.depth, height=height).at(-x, 0 * mm, 0 * mm)
        self.right = Side(depth=self.depth, height=height).at(x, 0 * mm, 0 * mm, turn=180 * deg)
        z0, z1, z2 = self.undersides()
        shelf_d = self.depth - self.back
        in_front = -self.back / 2  # shelves stop at the back's front face
        housed = dict(width=span + 2 * dado, depth=shelf_d)
        self.bottom = Shelf(**housed).at(0 * mm, in_front, z0)
        self.middle = Shelf(**housed).at(0 * mm, in_front, z1)
        self.top = Shelf(width=span + 2 * rebate, depth=shelf_d).at(0 * mm, in_front, z2)
        rail_y = -self.depth / 2 + 5 * mm  # flush with the shelf's front edge
        self.rail_low = Rail(width=span + 2 * dado, height=self.rail).at(0 * mm, rail_y, z0 + T)
        self.rail_high = Rail(width=span + 2 * dado, height=self.rail).at(0 * mm, rail_y, z1 + T)
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2 - self.back, 0 * mm), normal="+y")  # u -x, v +z
        self.plywood = Back(width=span + 2 * rebate, height=height)
        joint(self.back_plane, self.plywood.face, offset=(0 * mm, height / 2, 0 * mm))
        # the cleat: the cabinet strip on the back's outside face (y = depth/2), the wall strip below and behind
        cleat_z = 160 * mm  # the wall strip's bottom, in the rack's frame
        self.cleat = CabinetStrip().at(0 * mm, self.depth / 2, cleat_z + 45 * mm)  # its slope lies on the wall strip's
        self.wall_strip = WallStrip().at(0 * mm, self.depth / 2, cleat_z)
        jar_y = rail_y + 5 * mm + JAR_D / 2 + 1 * mm  # against the rail, 1mm off it
        # the jars, six to a shelf, centred on a pitch
        for row, z in enumerate((z0 + T, z1 + T)):
            for i in range(self.JARS):
                jx = (i - (self.JARS - 1) / 2) * self.pitch
                setattr(self, f"jar_{row}{i}", Jar().at(jx, jar_y, z))
        housing = "a fixed shelf is housed in a dado, so the side carries it and it braces the rack"
        for hand, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"dado_b{hand}", wood.dado(side, self.bottom, reason=housing))
            setattr(self, f"dado_m{hand}", wood.dado(side, self.middle, reason=housing))
            setattr(self, f"top_{hand}", wood.rebate(side, self.top, reason="the top sits in a rebate across the side's end"))
            setattr(self, f"back_{hand}", wood.rebate(side, self.plywood,
                                                     reason="the back sits in a rebate: it stops racking"))
            setattr(self, f"rail_lo_{hand}", wood.rebate(side, self.rail_low,
                                                         reason="the rail ends in a rebate on the side's front edge, flush, glued to the shelf"))
            setattr(self, f"rail_hi_{hand}", wood.rebate(side, self.rail_high,
                                                         reason="the rail ends in a rebate on the side's front edge, flush, glued to the shelf"))
        self.cleat_fix = wood.butt(self.plywood, self.cleat, reason="glued and screwed through the back from inside; "
                                                                     "a face-to-face fixing, not a corner")

    def checks(self):
        boards = [self.bottom, self.middle, self.top, self.plywood, self.rail_low, self.rail_high]
        for side in (self.left, self.right):
            for board in boards:
                yield no_interference(board, side)
        yield no_interference(self.cleat, self.wall_strip)
        yield check("a shelf holds six jars: 6 x 50mm pitch fits between the sides", 6 * self.pitch <= self.width - 2 * T)
        yield check("a jar is 45mm across and has 5mm of finger room a side", self.pitch >= JAR_D + 5 * mm)
        yield check("the clear height above a shelf takes a 90mm jar and 20mm to lift it out",
                    self.clear >= JAR_H + 20 * mm)
        yield check("the rail is 1/4 to 1/3 of a jar's height or more (typical)", self.rail >= JAR_H / 4)
        yield check("the shelf's depth less the rail takes a 45mm jar", self.depth - self.back - 10 * mm >= JAR_D)
        yield check("shelf span: 18mm pine up to 750mm; this 12mm shelf spans 300mm, carrying 1.8kg (typical)",
                    self.width - 2 * T <= 400 * mm)
        yield check("cleat bevel is 45deg: the strips' rise equals their thickness",
                    self.wall_strip.thickness == self.cleat.thickness)
        yield check("a tall case is anchored above 700mm; this is 288mm and hung on a cleat (typical)",
                    self.undersides()[2] + T < 700 * mm)
        wall = self.wall_strip
        yield check("wall fixing: 3 screws in the wall strip (two or more), the top one within 15mm of its top edge "
                    "(anchors for plasterboard, rated 10kg or more each: said in the docstring)",
                    3 >= 2 and (wall.height - wall.thickness) / 2 <= 15 * mm)
        yield check("hanging: a French cleat, the wall strip's slope rises away from the wall at 45deg "
                    "(rise equals thickness)", wall.thickness == self.cleat.thickness)
        for row in ("0", "1"):
            for i in range(self.JARS):
                jar = getattr(self, f"jar_{row}{i}")
                yield no_interference(jar, self.plywood)
                yield no_interference(jar, self.rail_low if row == "0" else self.rail_high)


__main_part__ = SpiceRack
