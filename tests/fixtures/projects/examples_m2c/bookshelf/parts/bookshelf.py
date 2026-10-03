"""An example project, furniture: a bookshelf of four pine posts, each
tapering into its foot on its two inner faces, five pine shelves on named
levels, and a plywood back panel against racking, with a cord hole in the
bottom shelf.

Every piece is its own part, so each has its own material, mass and cut
size. `height` is the one number the levels, the posts and the back panel
all follow. It shows a part pattern (`at_each` with turns), `Datum.offsets`
for the levels, `Split` and `Draft` for the tapered feet, and a `joint()`
to a datum. It follows the woodwork-casework guide (`aicad guide
woodwork-casework`); the guide's bookcase goes further, with the shelves
housed in dados and the back in rebates, checked with `gap()`. Here the
shelves rest on their levels between the posts.

    uv run aicad build parts/bookshelf.py --root examples/bookshelf"""
from aicad import (Angle, Assembly, Box, Datum, Draft, Extrude, Length, Part, Pose, Sketch, Split, check, deg, joint, mm,
                   no_interference)


class Post(Part):
    """A square post, floor to top. Its +u and +v faces taper over the foot;
    the assembly turns each post so they face inward."""

    material = "pine"
    height: Length = 1600 * mm
    section: Length = 40 * mm
    foot: Length = 150 * mm  # the length of the taper
    taper: Angle = 2 * deg

    def build(self):
        self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)
        self.knee = Datum.offset(self.origin, self.foot)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, self.taper, neutral=self.knee)


class Shelf(Part):
    material = "pine"
    width: Length = 720 * mm
    depth: Length = 300 * mm
    thickness: Length = 18 * mm
    cord_hole: Length = 0 * mm  # 0: no cord hole
    cord_inset: Length = 30 * mm  # back edge to the hole's centre

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        if self.cord_hole > 0 * mm:  # on top, v = +y is toward the back
            at = (0 * mm, self.depth / 2 - self.cord_inset)
            self.cord = Extrude(Sketch.circle(self.cord_hole / 2).on(self.board.top, offset=at), cut=True)


class BackPanel(Part):
    material = "plywood"
    width: Length = 800 * mm
    height: Length = 1450 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)  # n -z, u -x, v +y


class Bookshelf(Assembly):
    width: Length = 800 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm  # floor to the top of the top shelf
    board: Length = 18 * mm
    post: Length = 40 * mm
    foot: Length = 150 * mm  # floor to the bottom shelf's underside
    SHELVES = 5

    def undersides(self) -> list[Length]:
        gap = (self.height - self.foot - self.SHELVES * self.board) / (self.SHELVES - 1)
        return [self.foot + i * (gap + self.board) for i in range(self.SHELVES)]

    def build(self):
        u, v = self.width / 2 - self.post / 2, self.depth / 2 - self.post / 2
        self.posts = Post(height=self.height, section=self.post, foot=self.foot).at_each([
            Pose(-u, -v, turn=0 * deg), Pose(u, -v, turn=90 * deg),  # +u, +v faces turned to the middle
            Pose(u, v, turn=180 * deg), Pose(-u, v, turn=270 * deg),
        ])
        self.levels = Datum.offsets(self.origin, self.undersides())
        between = self.width - 2 * self.post
        self.bottom = Shelf(width=between, depth=self.depth, thickness=self.board, cord_hole=35 * mm).on(self.levels[0])
        self.shelves = Shelf(width=between, depth=self.depth, thickness=self.board).on(self.levels[1:])
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2, 0 * mm), normal="+y")  # n +y, u -x, v +z
        span = self.height - self.foot
        self.back = BackPanel(width=self.width, height=span)
        joint(self.back_plane, self.back.face, offset=(0 * mm, self.foot + span / 2, 0 * mm))

    def checks(self):
        gap = self.undersides()[1] - self.undersides()[0] - self.board
        yield check("a shelf gap takes a 300mm book", gap >= 300 * mm)
        yield no_interference(self.back, self.posts)


__main_part__ = Bookshelf
