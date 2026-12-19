"""A pine bookshelf on two SLS nylon brackets.

Intake (given = from the user, assumed = the designer's):
- purpose: a wall shelf for a full row of paperback and hardback books (given);
- what it carries: books, about 25kg spread over the shelf, so about 12kg per
  bracket pressing down on the arm's flat top (assumed: a full row of
  hardbacks in 800mm is 15-25kg);
- the shelf: pine, 200mm deep, 18mm thick, about 800mm long (given);
- the wall: a stud wall, studs 400mm apart, so two brackets, one on each stud
  (given); the brackets are 400mm apart, 200mm from each shelf end, which is
  1/4 of the span of overhang (assumed: shelf centred on the pair);
- fixings: 5mm wood screws into the studs and up into the shelf (given);
- process and material: SLS, nylon PA12, from an online service (given);
- looks: plain, nothing decorative (given); bracket width, thicknesses and
  screw length are assumed.

Options considered:
1. an L bracket, a leg on the wall and an arm under the shelf, with a solid
   gusset web below the arm (chosen): a 200mm shelf of books is beyond the
   150mm / light-decor limit for a bare L;
2. a bare L: less nylon, but it bends at its corner under a full row of books;
3. a floating-shelf rod bracket: hides the fixing, but it is not a printed
   bracket and the shelf would need drilling; not what was asked.
Chosen: 1.

Pieces: two identical brackets (SLS, PA12), one pine shelf (bought in,
process none). Each bracket's `shelf` port is the arm's flat top, load="down";
the shelf rests on it and is screwed down to it from below. Each bracket's
`wall` port is its leg's back, load="up" (the wall holds it up through the
screws). The brackets are modelled as mounted: z up, x out of the wall, y
along the shelf. The gusset is a centred web the leg's front stands behind;
the screw heads are beside it, in the rest of the width.

Print orientation: SLS is near-isotropic, so the service decides how to nest
the part in the powder; no print_direction is given and none is needed.

Not modelled: the studs' positions and the screws' pull-out rating; the screws
are 5mm wood screws, 50mm into the studs, 20mm up into the shelf (an 8mm arm
plus 12 of the 18mm board, so the point does not come through the top)."""
from aicad import M5, Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, gap, joint, min_wall, mm, no_interference


class Bracket(Part):
    process = "sls"
    material = "pa12"
    shelf_depth: Length = 200 * mm  # given
    arm: Length = 140 * mm  # wall to the arm's tip: 70% of the shelf's depth (typical 2/3 to 3/4)
    height: Length = 140 * mm  # the leg, up the wall
    width: Length = 46 * mm  # across the bracket, along y
    leg: Length = 8 * mm  # the leg's thickness
    thick: Length = 8 * mm  # the arm's thickness
    web: Length = 10 * mm  # the gusset's thickness, centred on the width
    run: Length = 100 * mm  # the gusset along the arm, from the wall
    rise: Length = 100 * mm  # the gusset down the leg, from the arm: 45deg
    corner: Length = 2 * mm  # the inside corner's fillet
    screw: Bolt = M5  # a 5mm wood screw passes an M5 clearance hole (5.8mm)

    def build(self):
        under = self.height - self.thick  # the arm's underside
        # drawn on a plane square to y (n -y, u +x, v +z), half the width to +y, so the extrude along -y is centred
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
        # the gusset: a solid triangle in the corner below the arm, on the centre of the width
        self.mid_plane = Datum.frame(at=(0 * mm, self.web / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)])
            .on(self.mid_plane), self.web)
        # the leg's back, side[back]: n -x, u -y, v +z, at its centre: two screws, each beside the web
        mid = self.height / 2
        self.wall_screws = Holes(clearance(self.screw), at=[
            (-self.side(), self.top_screw() - mid), (self.side(), 25 * mm - mid)]).through(self.profile.side["back"])
        # the arm's top, side[top]: n +z, u -x, v +y; shelf screws up through it, beside the web, either side
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (self.arm / 2 - 45 * mm, self.side()), (self.arm / 2 - 120 * mm, -self.side())]).through(
            self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf's books press down on the arm's top
        self.port("wall", self.profile.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)

    def side(self):
        """The screws' offset from the centre: halfway between the web and the bracket's edge."""
        return (self.web / 2 + self.width / 2) / 2

    def top_screw(self):
        """The top wall screw's height: its head clear of the arm's underside and the inside corner's fillet."""
        return self.height - self.thick - self.corner - self.screw.head_d / 2 - 0.75 * mm

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the gusset meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the top wall screw is within 15mm of the arm's top (typical)",
                    self.height - self.top_screw() <= 15 * mm)
        yield check("the wall screws are two or more, one high and one low",
                    self.top_screw() - 25 * mm > 50 * mm)
        yield check("the top screw's head clears the arm's underside",
                    self.height - self.thick - self.top_screw() > self.screw.head_d / 2 + self.corner)
        yield check("the screw heads clear the gusset web",
                    self.side() - self.screw.head_d / 2 > self.web / 2)
        yield check("the shelf's screws are 20mm long and stay within the arm and the 18mm board",
                    self.thick < 20 * mm < self.thick + 18 * mm)


class Shelf(Part):
    process = "none"  # sawn from a board, bought in
    material = "pine"
    length: Length = 800 * mm
    depth: Length = 200 * mm
    thick: Length = 18 * mm

    def build(self):
        self.board = Box(self.depth, self.length, self.thick)  # x out of the wall, y along it
        self.port("underside", self.board.bottom)


class Shelving(Assembly):
    studs: Length = 400 * mm  # given: stud centres

    def build(self):
        self.left = Bracket().at(0 * mm, -self.studs / 2, 0 * mm)  # leg's back on the wall plane x=0, on a stud
        self.right = Bracket().at(0 * mm, self.studs / 2, 0 * mm)
        self.shelf = Shelf()
        # the shelf's underside centre goes onto the left arm's top centre, then slides along the frames
        joint(self.left.shelf, self.shelf.underside, offset=(30 * mm, 200 * mm, 0 * mm))

    def checks(self):
        yield gap(self.right.shelf, self.shelf.underside, at_most=0.01 * mm)  # the shelf rests on both arms
        yield no_interference(self.left, self.shelf)
        yield no_interference(self.right, self.shelf)


__main_part__ = Shelving
