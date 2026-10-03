"""A shelf bracket for a pine book shelf, sintered in nylon (PA12). Make two.

Intake (given = from the user, assumed = by the designer):
- purpose: carry a shelf of books on a wall (given);
- what it carries: paperback and hardback books, a full row, on a pine shelf
  200mm deep, 18mm thick, about 800mm long (given); about 15kg a bracket
  (assumed: a full row of hardbacks, shared by two brackets);
- the wall: a stud wall, studs 400mm apart, so two brackets (given);
- fixings: 5mm wood screws into the stud, and up through the arm into the
  shelf (given); two in the leg, two in the arm (assumed);
- process and material: SLS, nylon PA12, from an online service (given);
- plain or fancy: plain (given).

Options considered:
1. an L with a solid gusset web below the arm: the conventional printed
   bracket (mounting-and-bracing);
2. a bare L: fewer features, but a 200mm shelf with books bends it at its
   corner;
3. a slim diagonal strut: lighter, but a strut is the wrong shape for powder
   printing and loading.
Chosen: 1, because the shelf is deeper than 150mm and carries books.

Pieces: one part (sls, nylon): a wall leg, an arm under the shelf and a
gusset web. The shelf port is the arm's flat top (load="-y": the shelf
presses down; +y is up in use). The wall port is the leg's back (load="+y":
the wall holds it up through the screws). The bracket is modelled with its
L in the x-y plane and its width along z; SLS is near-isotropic, so the
service decides how it is packed and orients it (not chosen here).

The arm is 145mm, 0.725 of the 200mm shelf (2/3 to 3/4). Spacing: two
brackets at the studs, 400mm apart; the shelf's ends overhang 200mm each,
a quarter of the 800mm length (assumed shelf cut to suit).

    uv run aicad build parts/shelf_bracket.py --root docs/superpowers/practice/m2d/round-1/shelf_bracket-1"""
from aicad import M5, Bolt, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class ShelfBracket(Part):
    shelf_depth: Length = 200 * mm  # given
    shelf_thick: Length = 18 * mm  # given
    arm: Length = 145 * mm  # wall to the arm's tip: 0.725 of the shelf's depth
    height: Length = 120 * mm  # the wall leg, up the wall
    width: Length = 40 * mm  # across the bracket, along z
    leg: Length = 6 * mm  # the wall leg's thickness
    thick: Length = 8 * mm  # the arm's thickness
    rib: Length = 8 * mm  # the gusset web, on one side face
    run: Length = 100 * mm  # the gusset along the arm, from the wall
    rise: Length = 90 * mm  # the gusset down the leg, from the arm
    corner: Length = 4 * mm  # the inside corner's fillet
    screw: Bolt = M5  # a 5mm wood screw fits an M5 clearance hole (given: 5mm screws)

    def build(self):
        under = self.height - self.thick  # the arm's underside
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.leg, 0 * mm), key="foot")
            .line_to((self.leg, under), key="inside").fillet(self.corner)
            .line_to((self.arm, under), key="under")
            .line_to((self.arm, self.height), key="tip")
            .line_to((0 * mm, self.height), key="top")
            .close(key="back"),
            self.width)
        # the gusset: a triangle in the corner below the arm, on one side face, off the screws
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)]), self.rib)
        # the leg's back, side[back]: n -x, u -y, v +z, origin at its centre; the screws beside the web
        beside = (self.rib + self.width) / 2 - self.width / 2
        self.wall_screws = Holes(clearance(self.screw), at=[
            (self.height / 2 - self.top_screw_y(), beside), (self.height / 2 - 30 * mm, beside)]).through(
            self.profile.side["back"])
        # the arm's top, side[top]: n +y, u -x, v +z; the shelf's screws come up through it
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (self.arm / 2 - x, beside) for x in (self.leg + self.run / 2, self.arm - 15 * mm)]).through(
            self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="-y")  # the shelf presses down
        self.port("wall", self.profile.side["back"], load="+y")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)

    def top_screw_y(self):
        """The top wall screw's height up the leg: 14mm below the arm's top."""
        return self.height - 14 * mm

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the brace meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the top wall screw is within 15mm of the arm's top (typical)",
                    self.height - self.top_screw_y() <= 15 * mm)
        yield check("the top screw's head clears the arm's underside",
                    self.top_screw_y() + self.screw.head_d / 2 < self.height - self.thick)
        yield check("the screw heads clear the gusset web",
                    (self.rib + self.width) / 2 - self.screw.head_d / 2 > self.rib)
        yield check("the arm is thicker than the shelf's screws need (arm >= 6mm)", self.thick >= 6 * mm)


__main_part__ = ShelfBracket
