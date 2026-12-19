"""A pair of SLS nylon shelf brackets for a pine book shelf, screwed to studs.

Intake (given = from the user, assumed = the designer's):
- purpose: carry a shelf of books on a wall (given);
- what it holds: paperbacks and hardbacks, a full row (given); about 25kg
  over the shelf, i.e. roughly 12kg a bracket (assumed, a full row of hardbacks);
- the shelf: pine, 200mm deep, 18mm thick, about 800mm long (given);
- the wall: stud wall, studs 400mm apart, so two brackets, one per stud (given);
- fixings: 5mm wood screws into the studs and up into the shelf (given);
- process and material: SLS, nylon (PA12), from an online service (given);
- looks: plain, nothing decorative (given); a solid, squared L with a web;
- orientation in use: wall leg vertical, arm out under the shelf (assumed);
- SLS wall minimum about 1mm, 2mm corner rounds typical (assumed).

Options considered:
1. an L bracket with a solid gusset web below the arm (chosen): the
   mounting-and-bracing convention; a 200mm shelf with books is deeper than
   150mm and loaded beyond light decor, so a bare L is not enough;
2. a bare L, or a thin diagonal strut: less powder, but the arm bends at the
   inside corner under a row of books, and a slim strut is the weak option.
The web is one 8mm rib in the middle of the width, so the screws sit
either side of it with room for the head and the driver.

Pieces:
- ShelfBracket: SLS nylon, one part, two of them. The wall leg is screwed to a
  stud (port `wall`, load up; screws are the `fixings` port); the arm's flat
  top carries the shelf (port `shelf`, load down) and the shelf is fixed
  to it with two screws up through the arm (port `shelf_fixings`).
- Shelf: pine board, bought in (process none); resting on the two arms.
- Shelving: the assembly, the shelf on the two brackets 400mm apart (one per stud).

SLS is near-isotropic: the print service nests the part in its powder bed
and decides the orientation, so there is no print direction and no
load-across-layers concern; the part is modelled as mounted (z up).

Bill of materials (named, not checked):
- 8 x 5 x 40mm wood screws, countersunk or pan head, into the studs (4 a bracket;
  at least 30mm into the stud through the 8mm leg);
- 4 x 5 x 25mm wood screws, up through the arm into the shelf (2 a bracket;
  8mm through the arm, 17mm into the 18mm board: they do not break out);
- 1 x pine board 800 x 200 x 18mm.

Departures from a skill's convention, and why:
- the shelf is about 800mm long and the studs 400mm apart, so the two
  brackets are 400mm apart and each end overhangs 200mm, more than the
  typical 1/4 of the span (research §5). The user fixed the shelf length and
  the stud spacing; a shorter board (600mm) would meet the rule, and
  is the thing to propose to the user. Not checked, as it is a given.
- the 5mm wood screw is not in the catalog, so it is a custom Bolt (d 5mm, 9mm
  countersunk head); its 5.5mm hole is a clearance hole for the thread."""
from aicad import (Assembly, Bolt, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, gap, joint, min_wall, mm,
                   no_interference)
from aicad import Box

# a 5mm wood screw: not in the catalog, so a custom size; hole d is the clearance for the thread
WOOD5 = Bolt(name="WOOD5", d=5 * mm, head_d=9 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 6 * mm})


class ShelfBracket(Part):
    shelf_depth: Length = 200 * mm  # given
    arm: Length = 140 * mm  # wall to the arm's tip: 0.7 of the shelf's depth (typical 2/3 to 3/4)
    height: Length = 110 * mm  # the wall leg, up the wall
    width: Length = 40 * mm  # across the bracket, along y
    leg: Length = 8 * mm  # the wall leg's thickness, along x
    thick: Length = 8 * mm  # the arm's thickness
    rib: Length = 8 * mm  # the gusset web's width, in the middle of the width
    run: Length = 100 * mm  # the web along the arm from the wall
    rise: Length = 80 * mm  # the web down the leg from the arm
    corner: Length = 3 * mm  # the inside corner's round (typical 2mm or more)
    screw: Bolt = WOOD5
    side: Length = 12 * mm  # the screws' offset either side of the middle

    def build(self):
        under = self.height - self.thick  # the arm's underside
        # drawn on a plane square to y (n -y, u +x, v +z), moved half the width to +y so the extrude is centred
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
        # the gusset: a solid web in the corner below the arm, in the middle of the width
        self.web_plane = Datum.frame(at=(0 * mm, self.rib / 2, 0 * mm), normal="-y")
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)])
            .on(self.web_plane), self.rib)
        # the leg's back, side[back]: n -x, u -y, v +z, at its centre: two rows of two screws, either side of the web
        mid = self.height / 2
        at = [(s, self.top_screw() - mid) for s in (-self.side, self.side)]
        at += [(s, 15 * mm - mid) for s in (-self.side, self.side)]
        self.wall_screws = Holes(clearance(self.screw), at=at).through(self.profile.side["back"])
        # the arm's top, side[top]: n +z, u +x, v +y, at its centre: the shelf's screws up through it, beside the web
        cx = self.arm / 2
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (x - cx, s) for x in (60 * mm, self.arm - 25 * mm) for s in (-self.side, self.side)]).through(
            self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="down")  # the shelf presses down on the arm
        self.port("wall", self.profile.side["back"], load="up")  # the stud holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("shelf_fixings", self.shelf_screws, hardware=self.screw)

    def top_screw(self):
        """The top wall screw's height: its head clear of the arm's underside, and within 15mm of the arm's top."""
        return self.height - self.thick - 2 * mm - self.screw.head_d / 2

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the web meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the top wall screw is within 15mm of the arm's top (typical)",
                    self.height - self.top_screw() <= 15 * mm)
        yield check("the screw heads clear the web",
                    self.side - self.screw.head_d / 2 > self.rib / 2)
        yield check("the shelf screws up through the arm clear the web",
                    self.side - self.screw.d / 2 > self.rib / 2)
        yield check("a 25mm shelf screw stops short of the shelf's top (18mm board)",
                    25 * mm - self.thick < 18 * mm)


class Shelf(Part):
    process = "none"  # bought in, cut to length
    material = "pine"
    depth: Length = 200 * mm  # given
    length: Length = 800 * mm  # given (about)
    thick: Length = 18 * mm  # given

    def build(self):
        self.board = Box(self.depth, self.length, self.thick)
        self.port("underside", self.board.bottom)


class Shelving(Assembly):
    """The shelf resting on two brackets, 400mm apart, one per stud."""

    def build(self):
        self.shelf = Shelf()
        self.left = ShelfBracket()
        self.right = ShelfBracket()
        joint(self.left.shelf, self.shelf.underside, offset=(30 * mm, 200 * mm, 0 * mm))
        joint(self.shelf.underside, self.right.shelf, offset=(30 * mm, 200 * mm, 0 * mm))

    def checks(self):
        yield no_interference(self.shelf, self.left)
        yield no_interference(self.shelf, self.right)
        yield no_interference(self.left, self.right)
        yield gap(self.left.shelf, self.shelf.underside, at_most=0.01 * mm)
        yield gap(self.right.shelf, self.shelf.underside, at_most=0.01 * mm)


__main_part__ = Shelving
