"""Two SLS nylon shelf brackets for a 200mm-deep pine book shelf on a stud wall.

Intake (the user's words and answers are `given`; the rest `assumed`):
- purpose: carry a shelf of books on a wall, with brackets the user has
  printed by an online SLS service (given);
- what it holds: paperbacks and hardbacks, a full row (given); about 30kg
  over the shelf's 0.8m, so 15kg a bracket at worst (assumed: a full row of
  hardbacks is about 20 to 40kg per metre of shelf at this depth, so a
  braced bracket, not a bare L);
- the shelf: pine, 200mm deep, 18mm thick, about 800mm long (given);
- the wall: a stud wall, studs 400mm apart, so two brackets, one on each of
  two studs (given); 12.5mm plasterboard over 45mm wide studs (assumed);
- fixings: 5mm wood screws into the studs and up into the shelf (given);
- process and material: SLS, nylon (PA12), from an online service (given);
  the service decides how it is stood in the powder bed: SLS is near-isotropic,
  so no print direction is chosen and none is needed (assumed from the skill);
- looks: plain, nothing decorative (given); it is a plain triangle and web.

Options considered:
1. a bare L (leg and arm, no brace): the fewest pieces, but a 200mm shelf
   with books bends it at the corner (the skill: a brace above 150mm);
2. an L with a diagonal strut below the arm: lighter, but a slim strut is
   what the skill warns against (a printed bracket takes a solid web);
3. an L with a solid gusset web below the arm, in the middle of the width,
   at 45 degrees (chosen): the conventional right-angled triangle below the
   shelf, SLS makes the web as easily as the leg; the web leaves a strip of
   the leg's face each side of it for the screw heads.

The load: the shelf and its books press down on the arm's flat top (the
`shelf` port, `load="down"`); the arm and web carry it to the leg; the wall
holds the leg up through its three screws (the `wall` port, `load="up"`): the
two upper screws are pulled out of the studs, the leg's foot presses on the wall.
The bracket is modelled as it hangs: x out of the wall, z up, y across.

Bill of materials:
- 2 x SLS nylon (PA12) shelf brackets (these parts), 40mm wide;
- 6 x 5mm wood screws, 60mm, pan head: three per bracket through the leg and
  12.5mm plasterboard, 40mm into the stud (typical: 30mm or more into the
  stud); the hole is `clearance(M5)`, a 5.8mm clearance hole for a 5mm shank;
- 4 x 5mm wood screws, 20mm, up through the arm into the shelf (6mm of arm,
  14mm into the 18mm shelf; short of coming through the top);
- the pine shelf, 800 x 200 x 18mm, and two pine studs and the plasterboard
  are modelled as the context only: the user supplies them.

A departure, stated: the skill's typical rule is an overhang past the end
bracket of no more than a quarter of the span. Two brackets at 400mm and a shelf
of about 800mm (all given) leave 200mm each end, half the span. The model keeps
what the user gave (`Shelf.length` is a parameter: 600mm meets the rule); the
brackets' arm and web are sized for it (a 15kg load at 200mm beyond the bracket
is a question for the user, and a third bracket on a middle stud is the fix).

Not modelled (state, do not check): the screws' rating, creep of the nylon,
the shelf's span and sag, the studs' real position (found with a stud finder;
the model puts them at 400mm centres, as given), the pilot holes in the stud.
"""
from aicad import (M5, Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap,
                   min_wall, mm, no_interference)


class Bracket(Part):
    process = "sls"  # printed in a powder bed: no support, near-isotropic; the service chooses its orientation
    material = "pa12"  # nylon; the same entry as `nylon`
    shelf_depth: Length = 200 * mm  # the shelf it carries (given)
    arm: Length = 140 * mm  # the wall to the arm's tip: 0.7 of the depth (typical: 2/3 to 3/4)
    height: Length = 110 * mm  # the leg, up the wall, to the arm's top
    width: Length = 40 * mm  # across, along y
    leg: Length = 6 * mm  # the leg's thickness
    thick: Length = 6 * mm  # the arm's thickness
    web: Length = 8 * mm  # the gusset web's thickness, in the middle of the width
    run: Length = 80 * mm  # the web along the arm, from the leg
    drop: Length = 80 * mm  # the web down the leg, from the arm: 45 degrees with run
    corner: Length = 3 * mm  # the inside corner's fillet (typical: 2mm or more)
    off: Length = 12 * mm  # the screws' distance either side of the web's middle plane
    shelf_thick: Length = 18 * mm  # the shelf's thickness (given)
    shelf_screw: Length = 20 * mm  # the wood screws up through the arm into the shelf
    screw: Bolt = M5  # a 5mm wood screw: M5's hole is the clearance for its 5mm shank

    def build(self):
        under = self.height - self.thick  # the arm's underside
        # drawn on a plane square to y (n -y, u +x, v +z), moved half the width to +y, so the extrude along -y is centred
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
        # the gusset web: a triangle in the corner below the arm, a solid web in the middle of the width
        self.web_plane = Datum.frame(at=(0 * mm, self.web / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.drop), (self.leg + self.run, under)]).on(self.web_plane),
            self.web)
        # the leg's back, side[back]: n -x, u -y, v +z, at its centre (z = height/2). Two screws beside the web, just
        # under the arm, and one centred below the web's foot
        mid = self.height / 2
        self.wall_screws = Holes(clearance(self.screw), at=[
            (self.off, self.top_screw() - mid), (-self.off, self.top_screw() - mid),
            (0 * mm, self.low_screw() - mid)]).through(self.profile.side["back"])
        # the arm's top, side[top]: n +z, u +x, v +y, at its centre (x = arm/2): the shelf's screws come up through it
        at = [(x - self.arm / 2, y) for x in (45 * mm, 115 * mm) for y in (self.off, -self.off)]
        self.shelf_screws = Holes(clearance(self.screw), at=at).through(self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf presses down on the arm's flat top
        self.port("wall", self.profile.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("shelf_fixings", self.shelf_screws, hardware=self.screw)

    def top_screw(self):
        """The upper screws' height: the head under the arm's underside, 1.5mm to spare."""
        return self.height - self.thick - 1.5 * mm - self.screw.head_d / 2

    def low_screw(self):
        """The lower screw's height: its head 3mm clear of the web's foot, the foot and the screw's head
        both above the leg's bottom."""
        return self.height - self.thick - self.drop - 3 * mm - self.screw.head_d / 2

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the web meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the web is about 45 degrees (run equals drop, typical for a brace)", self.run == self.drop)
        yield check("the top wall screw is within 15mm of the arm's top (typical)",
                    self.height - self.top_screw() <= 15 * mm)
        yield check("two or more wall screws in the leg", len(self.wall_screws.at) >= 2)
        yield check("the screw heads clear the web (beside it, not under it)",
                    self.off - self.screw.head_d / 2 > self.web / 2)
        yield check("the screws stay inside the bracket's width (a 2mm rim)",
                    self.off + self.screw.head_d / 2 <= self.width / 2 - 2 * mm)
        yield check("the lowest screw's head clears the web's foot and the leg's bottom",
                    self.low_screw() - self.screw.head_d / 2 >= 2 * mm
                    and self.low_screw() + self.screw.head_d / 2 < self.height - self.thick - self.drop)
        yield check("the shelf's screws stop short of the shelf's top: the screw less the arm is under the shelf's thickness",
                    self.shelf_screw - self.thick < self.shelf_thick - 2 * mm)
        yield check("the shelf's screws bite 10mm or more into the shelf (typical)",
                    self.shelf_screw - self.thick >= 10 * mm)


class Shelf(Part):
    """The pine board the brackets carry: 800 x 200 x 18mm, 200mm deep along x, long along y."""

    process = "none"
    material = "pine"
    length: Length = 800 * mm
    depth: Length = 200 * mm
    thick: Length = 18 * mm

    def build(self):
        self.board = Box(self.depth, self.length, self.thick)
        self.port("underside", self.board.bottom, load="up")  # it rests on the arms


class Stud(Part):
    """One stud of the wall, 45 wide (along y) and 70 deep (along x), standing 500mm."""

    process = "none"
    material = "pine"
    width: Length = 45 * mm
    depth: Length = 70 * mm
    height: Length = 500 * mm

    def build(self):
        self.timber = Box(self.depth, self.width, self.height)


class Plasterboard(Part):
    """The wall's lining, 12.5mm, on the studs; its front face is the wall (x = 0)."""

    process = "none"
    material = "plasterboard"
    thick: Length = 12.5 * mm

    def build(self):
        self.sheet = Box(self.thick, 1000 * mm, 500 * mm)
        self.port("front", self.sheet.right, load="up")  # the wall: it holds the brackets up through the screws


class ShelfOnBrackets(Assembly):
    """Wall behind (x < 0), two brackets, one on each stud, the shelf on their arms.
    World: x out of the wall, y along it, z up; the wall's front face is x = 0."""

    spacing: Length = 400 * mm  # the studs' centres (given)
    seat: Length = 200 * mm  # the brackets' feet above the floor

    def build(self):
        pitch = self.spacing / 2
        self.board = Plasterboard().at(-6.25 * mm, 0 * mm, 0 * mm)
        self.stud_l = Stud().at(-12.5 * mm - 35 * mm, -pitch, 0 * mm)
        self.stud_r = Stud().at(-12.5 * mm - 35 * mm, pitch, 0 * mm)
        self.left = Bracket().at(0 * mm, -pitch, self.seat)
        self.right = Bracket().at(0 * mm, pitch, self.seat)
        self.shelf = Shelf().at(100 * mm, 0 * mm, self.seat + 110 * mm)

    def checks(self):
        for b in (self.left, self.right):
            yield gap(b.shelf, self.shelf.underside, at_least=0 * mm, at_most=0.01 * mm)
            yield gap(b.wall, self.board.front, at_least=0 * mm, at_most=0.01 * mm)
            yield no_interference(b, self.shelf)
            yield no_interference(b, self.board)
        yield check("the brackets stand at the studs' centres, 400mm apart (given)",
                    self.spacing == 400 * mm)
        yield check("every wall screw lands in its stud (the screws' offset plus a shank radius inside the stud's width)",
                    self.left.off + self.left.screw.d / 2 <= self.stud_l.width / 2)
        yield check("the bracket's width fits the stud's face (40 on 45)", self.left.width <= self.stud_l.width)
        yield check("the 60mm wall screws reach 30mm or more into the stud (typical): 60 - leg - plasterboard",
                    60 * mm - self.left.leg - self.board.thick >= 30 * mm)


__main_part__ = ShelfOnBrackets
