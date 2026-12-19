"""Two printed shelf brackets, hanging a pine shelf on a stud wall.

Intake (each line marked given, from the user, or assumed, by the designer):
- purpose: carry a shelf of books, a full row of paperbacks and hardbacks (given);
- the shelf: pine, 200mm deep, 18mm thick, about 800mm long (given);
- the wall: a stud wall, studs 400mm apart, so two brackets, one on each of
  two neighbouring studs (given); the studs are 38mm wide (assumed: common
  38 x 63 timber);
- fixings: 5mm wood screws, into the studs and up into the shelf (given);
- process and material: SLS, nylon (PA12), from an online service (given);
- plain or fancy: plain, nothing decorative (given);
- the load: books weigh about 20kg per metre of shelf, so about 16kg on an
  800mm shelf, 8kg a bracket; rated here for 10kg a bracket, pressing down on
  the arm's top (assumed); the strength of PA12 and of the screws is not
  modelled, this is the rule-of-thumb geometry the mounting skill gives;
- the shelf is not to come off: screwed down to each arm from below (assumed,
  the conventional fixing).

Bill of materials:
- 2 x printed brackets, SLS nylon PA12 (this part);
- 6 x 5 x 50mm pan-head wood screws into the studs, three a bracket (the leg
  is 8mm: about 42mm into the stud);
- 4 x 5 x 20mm pan-head wood screws up through the arms into the shelf (an arm
  is 8mm thick: 12mm into the 18mm board, 6mm short of breaking through);
- 1 x 18 x 200 x 800mm pine shelf (a bought-in board, `Shelf` below, only to
  show the brackets carry it and clear it).

Options considered:
1. an L with a solid gusset web below the arm, one printed piece (chosen): the
   conventional shelf bracket (mounting-and-bracing), and what SLS does well:
   a solid web costs nothing in support and nothing in strength;
2. a bare L with a thick arm and a big corner fillet: one fewer feature, but
   for a 200mm shelf of books a bare L bends at its corner, and the skill asks
   for a brace beyond 150mm;
3. a floating-shelf rod bracket, hidden inside the shelf: neater, but it needs
   a bored shelf and the user asked for printed brackets under it.
Chosen: 1.

Pieces: `Bracket` (SLS, nylon) twice, and `Shelf` (pine, bought-in, process
none) in a `ShelfOnBrackets` assembly. The brackets are jointed to the shelf's
two seats, so they hang from it; each arm's top is the `shelf` port with
`load="down"`, the leg's back the `wall` port with `load="up"`, and the screws
are hole-pattern ports (`fixings`, `shelf_fixings`).

Orientation: SLS parts are near-isotropic and the service nests them in the
powder bed as it likes, so there is no printing orientation to choose (and no
`print_direction`); the bracket is modelled as mounted.

Departures from a skill's convention, and why:
- the shelf overhangs the end brackets by 200mm each, half the 400mm span;
  mounting-and-bracing says about a quarter or less. Two brackets on two
  studs 400mm apart and an 800mm shelf were given, so the model keeps them;
  the user may like to shorten the shelf to 600mm or add a third bracket on a
  third stud (this is stated in the report, not checked);
- the wall screws are staggered beside the web (two high, one low), not on the
  bracket's centre line, so the screw heads clear the web."""
from aicad import (M5, Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, gap, joint,
                   min_wall, mm, no_interference)


class Bracket(Part):
    process = "sls"
    material = "nylon"
    shelf_depth: Length = 200 * mm  # the shelf it carries (given)
    arm: Length = 145 * mm  # wall to the arm's tip: 72.5% of the shelf's depth (typical 2/3 to 3/4)
    height: Length = 120 * mm  # the wall leg, up the wall, to the arm's top
    width: Length = 40 * mm  # across the bracket, along y: sits within a 38mm stud's centre line
    leg: Length = 8 * mm  # the wall leg's thickness, along x
    thick: Length = 8 * mm  # the arm's thickness
    rib: Length = 8 * mm  # the gusset web's thickness, centred on the width
    run: Length = 90 * mm  # the gusset along the arm, from the leg
    drop: Length = 80 * mm  # the gusset down the leg, from the arm's underside
    corner: Length = 2 * mm  # the inside corner's fillet (typical: 2mm or more)
    screw: Bolt = M5  # 5mm wood screws: the M5 clearance hole fits them
    stagger: Length = 11 * mm  # the screws' offset from the centre line, beside the web
    top_drop: Length = 14.5 * mm  # the top wall screws, below the arm's top (typical: within 15mm)
    foot_rise: Length = 14 * mm  # the low wall screw, above the leg's foot
    stud: Length = 38 * mm  # a timber stud's face (assumed)

    def build(self):
        under = self.height - self.thick  # the arm's underside, up the wall
        # drawn on a plane square to y (n -y, u +x, v +z), moved half the width to +y: the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.leg, 0 * mm), key="foot")
            .line_to((self.leg, under), key="inside").fillet(self.corner)
            .line_to((self.arm, under), key="under")
            .line_to((self.arm, self.height), key="tip")
            .line_to((0 * mm, self.height), key="top")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        # the gusset web: a solid triangle below the arm, in the corner, centred on the width
        self.web_plane = Datum.frame(at=(0 * mm, self.rib / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.drop), (self.leg + self.run, under)]).on(self.web_plane),
            self.rib)
        # the leg's back, side[back]: n -x, u -y, v +z, at its centre (x 0, y 0, z height/2)
        mid = self.height / 2
        top_v = self.height - self.top_drop - mid
        low_v = self.foot_rise - mid
        self.wall_screws = Holes(clearance(self.screw), at=[
            (self.stagger, top_v), (-self.stagger, top_v), (0 * mm, low_v)]).through(self.profile.side["back"])
        # the arm's top, side[top]: n +z, u +x, v +y, at its centre; shelf screws up through the arm, beside the web
        # and past its end
        c = self.arm / 2
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (55 * mm - c, self.stagger), (125 * mm - c, 0 * mm)]).through(self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf rests on the arm's flat top
        self.port("wall", self.profile.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("shelf_fixings", self.shelf_screws, hardware=self.screw)

    def checks(self):
        under = self.height - self.thick
        yield min_wall(3 * mm)
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the brace meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the brace is about 45deg (typical): 1 to 1.25 along for 1 down, from the leg",
                    1.0 <= self.run / self.drop <= 1.25)
        yield check("the top wall screws are within 15mm of the arm's top (typical)", self.top_drop <= 15 * mm)
        yield check("the top screws' heads clear the arm's underside and the inside fillet",
                    self.top_drop - self.screw.head_d / 2 > self.thick + self.corner)
        yield check("the low screw's head clears the gusset's lower tip",
                    self.foot_rise + self.screw.head_d / 2 < under - self.drop)
        yield check("the staggered screws' heads clear the web (rib half-width)",
                    self.stagger - self.screw.head_d / 2 > self.rib / 2)
        yield check("the screws sit inside a 38mm stud's face when the bracket is centred on it",
                    self.stagger + self.screw.head_d / 2 <= self.stud / 2 + 1 * mm)
        yield check("the shelf screw past the web's end clears it",
                    125 * mm - self.screw.head_d / 2 > self.leg + self.run)
        yield check("a 5 x 20 screw up through the arm leaves 6mm of the 18mm shelf unbroken",
                    20 * mm - self.thick <= 18 * mm - 6 * mm)


class Shelf(Part):
    """The pine board the brackets carry (bought in, no printing): two seats on its underside."""

    process = "none"
    material = "pine"
    depth: Length = 200 * mm  # front to back (given)
    long: Length = 800 * mm  # about 800mm (given)
    thick: Length = 18 * mm  # (given)
    stud_pitch: Length = 400 * mm  # the studs, so the brackets (given)
    seat_x: Length = 64.5 * mm  # the arm's middle, from the shelf's back: half the 145mm arm less the leg's 8mm

    def build(self):
        self.board = Box(self.depth, self.long, self.thick)
        # the board's underside, centred: seats where the arms touch it (n -z, u -x, v +y)
        x = -self.depth / 2 + self.seat_x
        self.seat_l = Datum.frame(at=(x, -self.stud_pitch / 2, 0 * mm), normal="-z")
        self.seat_r = Datum.frame(at=(x, self.stud_pitch / 2, 0 * mm), normal="-z")
        self.port("left_seat", self.seat_l, load="up")  # it rests on the left arm
        self.port("right_seat", self.seat_r, load="up")  # and on the right
        self.port("wall_edge", self.board.left)  # the board's back edge, which stands against the legs (n -x)

    def checks(self):
        yield check("the brackets stand on studs 400mm apart, no more than 800mm (typical)",
                    self.stud_pitch <= 800 * mm)


class ShelfOnBrackets(Assembly):
    def build(self):
        self.shelf = Shelf()
        self.left = Bracket()
        self.right = Bracket()
        joint(self.shelf.left_seat, self.left.shelf)
        joint(self.shelf.right_seat, self.right.shelf)

    def checks(self):
        # the wall's plane is each leg's back; the board's back edge is one leg's thickness (8mm) in front of it
        yield gap(self.shelf.wall_edge, self.left.wall, at_least=7.9 * mm, at_most=8.1 * mm)
        yield gap(self.shelf.wall_edge, self.right.wall, at_least=7.9 * mm, at_most=8.1 * mm)
        yield no_interference(self.shelf, self.left)
        yield no_interference(self.shelf, self.right)


__main_part__ = ShelfOnBrackets
