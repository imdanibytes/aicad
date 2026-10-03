"""A pine book shelf on two SLS nylon brackets, screwed to the wall's studs.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a shelf for books, brackets of my own making (given);
- what it holds: paperback and hardback books, a full row of them on a shelf
  200mm deep, 800mm long (given); about 25kg over the 800mm, so about 12kg a
  bracket, books being dense (assumed: a full run of hardbacks is about
  30kg/m);
- the shelf: pine, 200mm deep, 18mm thick, about 800mm long (given);
- the wall: a stud wall, studs 400mm apart, so two brackets, one on each of
  two neighbouring studs (given); the studs are 45mm wide (assumed);
- fixings: 5mm wood screws into the studs and up into the shelf (given);
- process and material: SLS, nylon (PA12), from an online service (given);
- looks: plain, nothing decorative (given).

Options considered:
1. an L with a solid gusset web below the arm (a right-angled triangle below
   the shelf), 140mm arm, SLS, upright as it hangs (chosen): it is the
   conventional shelf bracket, and for a 200mm shelf with books on it a bare L
   bends at its inside corner;
2. a bare L (a leg and an arm, no web): the least powder and the cheapest, but
   a 200mm shelf with a full row of books is beyond "light decor", and the
   inside corner carries all the bending alone;
3. a slim diagonal strut under the arm: lighter, but it is a long thin
   column in compression, and the skill says a printed brace is a solid web.
Chosen: 1.

Where the load goes: the shelf (and the books on it) press down on the arm's
flat top, the `shelf` port, `load="down"`; the load runs through the arm and
the gusset web into the leg; the top screws are pulled out of the studs, the
leg's foot presses on the wall; the leg's back, the `wall` port, is held up by
the screws (`load="up"`).

Print orientation: SLS powder is sintered in layers but is near-isotropic
(typical), and the service nests the part and decides its orientation; so the
bracket is modelled as it hangs and no print direction is given.

Pieces (one Part each):
- `Bracket` x 2: sls, nylon (PA12); screws to the stud through four holes in
  the leg, and takes the shelf on screws up through two holes in the arm;
- `Shelf`: none (bought, a board), pine; screwed to the arms from below;
- `Stud` x 2: none, pine; the wall's frame, 400mm apart, the brackets' backs
  against them.

Bill of materials (bought in, not checked):
- 1 x pine board, 800 x 200 x 18mm;
- 8 x 5 x 40mm wood screws, brackets to studs (four per bracket; 40mm gives
  about 32mm in the stud after 8mm of nylon);
- 4 x 5 x 25mm wood screws, brackets up into the shelf (two per bracket;
  25mm through the 8mm arm leaves 17mm in the 18mm board, not through);
- nothing else: the studs carry the load, so no plasterboard anchors.

Departures from a skill's convention, and why: the rule of thumb for an end
overhang is about 1/4 of the span or less. The user asked for two brackets on
two studs 400mm apart under a shelf of about 800mm, so the overhang is 200mm
at each end, half the span. I kept the user's layout and say so; a rule is
not a check here (the shelf's overhang is the one thing the user's answers
fix). `Shelf.length` is a parameter if they would rather shorten it to
about 600mm (a quarter-span overhang: 100mm at each end)."""
from aicad import (M5, Assembly, Bolt, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap, min_wall,
                   mm, no_interference)


class Bracket(Part):
    process = "sls"
    material = "nylon"
    shelf_depth: Length = 200 * mm  # the shelf it carries (given)
    arm: Length = 140 * mm  # wall to the arm's tip: 0.7 of the shelf's depth (typical: 2/3 to 3/4)
    height: Length = 130 * mm  # the leg, up the wall
    width: Length = 40 * mm  # across the bracket, along y; the stud is 45mm wide, so it sits on one
    leg: Length = 8 * mm  # the leg's thickness, along x
    thick: Length = 8 * mm  # the arm's thickness
    rib: Length = 8 * mm  # the gusset web, in the middle of the width
    run: Length = 100 * mm  # the gusset along the arm, from the leg
    rise: Length = 90 * mm  # the gusset down the leg, from the arm
    corner: Length = 4 * mm  # the inside corner's fillet (typical: 2mm or more)
    off: Length = 13 * mm  # the screws' offset either side of the web, along y
    shelf_screw_x: Length = 100 * mm  # the shelf screws' distance from the wall
    shelf_thick: Length = 18 * mm  # the shelf's thickness (given)
    shelf_screw_len: Length = 25 * mm  # the 5mm wood screws up into the shelf (bought in)
    screw: Bolt = M5  # 5mm wood screws fit an M5 clearance hole

    def build(self):
        under = self.height - self.thick  # the arm's underside
        # drawn on a plane square to y (n -y, u +x, v +z: `aicad help frames`) through the middle of the width,
        # moved half the width to +y, so the extrude along -y is centred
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
        # the gusset: a solid triangle in the corner below the arm, as wide as the web, in the middle of the width
        self.web_plane = Datum.frame(at=(0 * mm, self.rib / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)]).on(self.web_plane),
            self.rib)
        # the leg's back, side[back]: n -x, u -y, v +z, at its centre: two screws up high (pulled out of the stud),
        # two lower (the foot presses on the stud), either side of the web
        mid = self.height / 2
        at = [(s * self.off, z - mid) for z in (self.top_screw(), 25 * mm) for s in (-1, 1)]
        self.wall_screws = Holes(clearance(self.screw), at=at).through(self.profile.side["back"])
        # the arm's top, side[top]: n +z, u +x, v +y, at its centre; the shelf's screws come up through it
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (self.shelf_screw_x - self.arm / 2, s * self.off) for s in (-1, 1)]).through(self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf presses down on the arm's flat top
        self.port("wall", self.profile.side["back"], load="up")  # the stud holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("shelf_fixings", self.shelf_screws, hardware=self.screw)
        self.allow("unused-port", reason="the screws are bought in, so no part is jointed to the holes", on=self.fixings)
        self.allow("unused-port", reason="the screws are bought in, so no part is jointed to the holes",
                   on=self.shelf_fixings)

    def top_screw(self):
        """The top screws' height: their heads clear of the arm's underside by 2.5mm."""
        return self.height - self.thick - 2.5 * mm - self.screw.head_d / 2

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the brace meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the brace is about 45deg to the arm (typical: within 10deg)",
                    abs(self.rise - self.run) / self.run < 0.2)
        yield check("the top wall screws are within 15mm of the arm's top (typical)",
                    self.height - self.top_screw() <= 15 * mm)
        yield check("the screw heads clear the gusset web, at the wall and under the arm",
                    self.off - self.screw.head_d / 2 > self.rib / 2)
        yield check("the shelf screws sit between the leg and the arm's tip, 15mm clear of it",
                    self.leg < self.shelf_screw_x < self.arm - 15 * mm)
        yield check("the shelf screws (arm + shelf) do not break through the shelf's top",
                    self.shelf_screw_len - self.thick < self.shelf_thick)
        yield check("the shelf screws bite 12mm or more into the shelf",
                    self.shelf_screw_len - self.thick >= 12 * mm)
        yield check("the bracket sits on one 45mm stud (width 40mm, holes within it)",
                    self.width <= 45 * mm and self.off + self.screw.head_d / 2 < self.width / 2)


class Shelf(Part):
    process = "none"  # a board, cut to length
    material = "pine"
    depth: Length = 200 * mm  # front to back, along x (given)
    length: Length = 800 * mm  # along y (given: about 800)
    thick: Length = 18 * mm  # (given)

    def build(self):
        self.board = Extrude(Sketch.rect(self.depth, self.length), self.thick)
        self.port("underside", self.board.start, load="up")  # the arms hold it up
        self.port("books", self.board.end, load="down")  # the books press down on its top


class Stud(Part):
    process = "none"
    material = "pine"
    face_w: Length = 45 * mm  # across the wall, along y (assumed)
    stud_d: Length = 95 * mm  # into the wall, along x (assumed)
    stud_h: Length = 400 * mm  # a length of it, up z

    def build(self):
        self.timber = Extrude(Sketch.rect(self.stud_d, self.face_w), self.stud_h)
        self.port("face", self.timber.side["+u"], load="down")  # the bracket hangs on it through the screws


class ShelfOnBrackets(Assembly):
    spacing: Length = 400 * mm  # between the studs (given)

    def build(self):
        s = self.spacing / 2
        # the wall at x = 0; the studs' fronts at x = 0, their middles at y = +-s, up z
        self.stud_a = Stud().at(-47.5 * mm, -s, -150 * mm)
        self.stud_b = Stud().at(-47.5 * mm, s, -150 * mm)
        self.bracket_a = Bracket().at(0 * mm, -s, 0 * mm)
        self.bracket_b = Bracket().at(0 * mm, s, 0 * mm)
        # the shelf's underside on the arm's top at z = 130mm, its back at the wall, its middle between the brackets
        self.shelf = Shelf().at(100 * mm, 0 * mm, 130 * mm)

    def checks(self):
        yield no_interference(self.bracket_a, self.shelf)
        yield no_interference(self.bracket_b, self.shelf)
        yield no_interference(self.bracket_a, self.stud_a)
        yield no_interference(self.bracket_b, self.stud_b)
        yield gap(self.bracket_a.shelf, self.shelf.underside, at_most=0.1 * mm)
        yield gap(self.bracket_b.shelf, self.shelf.underside, at_most=0.1 * mm)
        yield gap(self.bracket_a.wall, self.stud_a.face, at_most=0.1 * mm)
        yield gap(self.bracket_b.wall, self.stud_b.face, at_most=0.1 * mm)
        yield check("the brackets are 800mm or less apart, at stud centres (typical)", self.spacing <= 800 * mm)
        yield check("the studs are 400mm apart, as the user said (given)", self.spacing == 400 * mm)


__main_part__ = ShelfOnBrackets
