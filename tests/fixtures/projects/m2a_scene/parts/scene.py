"""The M2a perception scene (Task 11). Build one class with
`parts/scene.py:<Class>`:

- `Post`: one `Extrude` of a rect (keyed sides `stock.side[+u]` ...);
- `Case`: a shelled box with four standoffs (a feature pattern) and an
  insert in each (`Holes` through the pattern), `board` a hole-pattern port;
- `Board`: a board with four clearance holes, `mount` a hole-pattern port on
  its underside;
- `Bracket`: a post with a Box on its end and a cap on that, for selectors
  and aliases;
- `Bookshelf`: an Assembly with a datum pattern (`levels`), a frame datum
  (`back_plane`), a part pattern (`posts`), a child `.on()` a datum, one
  `.at()`, one unplaced, and a case and board joined by their hole patterns."""
from aicad import Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Shell, Sketch, deg, joint, mm


def corners(dx, dy) -> list:
    return [(-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)]


class Post(Part):
    height: Length = 300 * mm

    def build(self):
        self.stock = Extrude(Sketch.rect(30 * mm, 30 * mm), self.height)


class Shelf(Part):
    def build(self):
        self.board = Box(600 * mm, 200 * mm, 18 * mm)


class Case(Part):
    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm

    def build(self):
        self.body = Box(70 * mm, 50 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(3 * mm, 6 * mm).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
        self.inserts = Holes(4 * mm, 4 * mm).through(self.standoffs.top)
        self.port("board", self.inserts)


class Board(Part):
    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm

    def build(self):
        self.body = Box(55 * mm, 35 * mm, 1.6 * mm)
        self.drill = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)


class Bracket(Part):
    def build(self):
        self.post = Extrude(Sketch.rect(10 * mm, 10 * mm), 30 * mm)
        self.base = Box(40 * mm, 40 * mm, 5 * mm).on(self.post.end)
        self.cap = Box(6 * mm, 6 * mm, 2 * mm).on(self.base.top)
        self.port("foot", self.post.face("-z"))


class Bookshelf(Assembly):
    def build(self):
        self.levels = Datum.offsets(self.origin, [0 * mm, 204 * mm, 408 * mm, 612 * mm])
        self.back_plane = Datum.frame(at=(0 * mm, 200 * mm, 0 * mm), normal="+y")
        self.posts = Post().at_each([(0 * mm, 0 * mm), (570 * mm, 0 * mm), (0 * mm, 170 * mm), (570 * mm, 170 * mm)])
        self.shelf = Shelf().on(self.levels[2])
        self.side = Shelf().at(600 * mm, 0 * mm, 0 * mm)
        self.spare = Shelf()
        self.case = Case()
        self.pcb = Board()
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        self.port("mid", self.levels[2])
        self.port("back", self.back_plane)


class Loose(Assembly):
    """A case and board joined by their hole patterns with no turn=: a
    rectangle joins at 0deg or 180deg, so the build is `ambiguous-joint`."""

    def build(self):
        self.case = Case()
        self.pcb = Board()
        joint(self.case.board, self.pcb.mount)
