"""A box with a sliding lid, in plywood: a bottom, two sides, a back and a lower front,
and a lid that slides in grooves cut in the two sides and the back. Follows the
woodwork-casework guide: grooves a third of the wall deep, a tongue 0.3mm thinner than
the groove is wide, and the lid stops 1.5mm short of each groove's bottom.

Pieces (all plywood): bottom 140 x 90 x 6; two sides 9 x 90 x 54 grooved on the inside;
back 122 x 9 x 54 grooved on the inside; front 122 x 9 x 45.7, low so the lid slides over
it; lid 125 x 82.5 x 4 with a finger notch. The walls are glued onto the bottom panel."""
from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference


class Side(Part):
    """The left side: its inner face +x (side["+u"]: n +x, u +y toward the back, v +z).
    RightSide is its mirror image."""

    HAND = 1
    material = "plywood"
    depth: Length = 90 * mm
    height: Length = 54 * mm
    board: Length = 9 * mm
    groove_depth: Length = 3 * mm  # a third of the board
    groove_width: Length = 4.3 * mm
    groove_height: Length = 45.7 * mm  # to the groove's lower wall, up the side
    groove_end: Length = 84 * mm  # from the front edge to the groove's closed end

    def build(self):
        self.panel = Extrude(Sketch.rect(self.board, self.depth), self.height)
        inner = self.panel.side["+u"]
        length = self.groove_end + 2 * mm  # overshoots the front edge by 2mm
        u = self.HAND * (-self.depth / 2 - 2 * mm + length / 2)
        v = self.groove_height + self.groove_width / 2 - self.height / 2
        self.groove = Extrude(Sketch.rect(length, self.groove_width).on(inner, offset=(u, v)),
                              self.groove_depth, cut=True)
        # the groove's closed end is a flat face, so the lid has an end to stop short of
        self.port("groove_floor", self.groove.end)


class RightSide(Side):
    HAND = -1


class Back(Part):
    material = "plywood"
    width: Length = 122 * mm
    height: Length = 54 * mm
    board: Length = 9 * mm
    groove_depth: Length = 3 * mm
    groove_width: Length = 4.3 * mm
    groove_height: Length = 45.7 * mm

    def build(self):
        self.panel = Box(self.width, self.board, self.height)  # modelled upright: z up
        inner = self.panel.front  # n -y, u +x, v +z
        v = self.groove_height + self.groove_width / 2 - self.height / 2
        self.groove = Extrude(Sketch.rect(self.width + 4 * mm, self.groove_width).on(inner, offset=(0 * mm, v)),
                              self.groove_depth, cut=True)
        self.port("groove_floor", self.groove.end)


class Front(Part):
    material = "plywood"
    width: Length = 122 * mm
    height: Length = 45.7 * mm  # up to the groove's lower wall
    board: Length = 9 * mm

    def build(self):
        self.panel = Box(self.width, self.board, self.height)


class Bottom(Part):
    material = "plywood"
    width: Length = 140 * mm
    depth: Length = 90 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.panel = Box(self.width, self.depth, self.thickness)


class Lid(Part):
    material = "plywood"
    width: Length = 125 * mm  # across, tongues included
    length: Length = 82.5 * mm  # front to back
    thickness: Length = 4 * mm
    notch_d: Length = 16 * mm

    def build(self):
        self.panel = Box(self.width, self.length, self.thickness)
        # the finger notch: a half circle in the front edge (top face: n +z, u +x, v +y)
        self.notch = Extrude(Sketch.circle(self.notch_d / 2).on(self.panel.top, offset=(0 * mm, -self.length / 2)),
                             self.thickness + 2 * mm, cut=True)
        self.port("rear", self.panel.back)
        self.port("tongue_left", self.panel.left)
        self.port("tongue_right", self.panel.right)


class SlidingBox(Assembly):
    width: Length = 140 * mm
    depth: Length = 90 * mm
    height: Length = 60 * mm
    board: Length = 9 * mm
    floor: Length = 6 * mm
    lid_thickness: Length = 4 * mm
    clearance: Length = 0.3 * mm  # groove width over the lid's thickness
    groove_depth: Length = 3 * mm
    lid_setback: Length = 4 * mm  # the lid's top below the sides' tops
    stop: Length = 1.5 * mm  # the lid short of each groove bottom

    def build(self):
        h = self.height - self.floor  # the walls' height above the bottom panel
        groove_w = self.lid_thickness + self.clearance
        groove_h = h - self.lid_setback - self.lid_thickness - self.clearance / 2  # the groove's lower wall
        span = self.width - 2 * self.board
        back_face = self.depth / 2 - self.board  # y of the back wall's inner face
        sides = dict(depth=self.depth, height=h, board=self.board, groove_depth=self.groove_depth,
                     groove_width=groove_w, groove_height=groove_h, groove_end=self.depth - self.board + self.groove_depth)
        x = self.width / 2 - self.board / 2
        self.bottom = Bottom(width=self.width, depth=self.depth, thickness=self.floor)
        self.left = Side(**sides).at(-x, 0 * mm, self.floor)
        self.right = RightSide(**sides).at(x, 0 * mm, self.floor, turn=180 * deg)
        self.back = Back(width=span, height=h, board=self.board, groove_depth=self.groove_depth,
                         groove_width=groove_w, groove_height=groove_h).at(0 * mm, self.depth / 2 - self.board / 2, self.floor)
        self.front = Front(width=span, height=groove_h, board=self.board).at(0 * mm, -self.depth / 2 + self.board / 2, self.floor)
        # the lid: tongues go groove_depth - stop into each side; its back end stops short of the back groove's bottom
        lid_w = span + 2 * (self.groove_depth - self.stop)
        y_back = back_face + self.groove_depth - self.stop
        y_front = -self.depth / 2
        self.lid = Lid(width=lid_w, length=y_back - y_front, thickness=self.lid_thickness).at(
            0 * mm, (y_back + y_front) / 2, self.floor + groove_h + self.clearance / 2)

    def checks(self):
        for wall in (self.left, self.right, self.back, self.front, self.bottom):
            yield no_interference(self.lid, wall)
        yield no_interference(self.left, self.front)
        yield no_interference(self.bottom, self.left)
        play = self.left.groove_width - self.lid.thickness
        yield gap(self.lid.tongue_left, self.left.groove_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.lid.tongue_right, self.right.groove_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.lid.rear, self.back.groove_floor, at_least=1 * mm, at_most=2 * mm)
        yield check("lid is 0.2 to 0.4mm thinner than its grooves (sliding fit)", 0.2 * mm <= play <= 0.4 * mm)
        yield check("grooves a third of the board deep", self.left.groove_depth * 3 <= self.board + 0.01 * mm)
        yield check("lid stops short of the groove bottom", self.stop > 0 * mm)
        yield check("lid sits below the sides' top", self.lid_setback > 0 * mm)


__main_part__ = SlidingBox
