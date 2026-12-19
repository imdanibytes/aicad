"""A plywood box with a sliding lid: four 12mm walls, a 6mm bottom in grooves
all round, and a 6mm lid sliding in grooves in the two sides and the back.
The front wall is cut down to the grooves' lower edge so the lid slides out the
front; a finger notch in the lid's front edge pulls it. Follows
woodwork-casework (a box with a sliding lid)."""
from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference


class Side(Part):
    """The left side, its inner face +u. The right side is this part turned 180deg about z, so
    its front is at local +y: HAND = -1 puts the lid groove's open end there."""

    HAND = 1
    depth: Length = 140 * mm
    height: Length = 80 * mm
    board: Length = 12 * mm
    groove: Length = 4 * mm  # a third of the wall
    slot: Length = 6.3 * mm  # the groove's width: the panel plus 0.3mm
    lid_z: Length = 68.7 * mm  # the lid groove's lower edge
    bottom_z: Length = 4 * mm  # the bottom groove's lower edge

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)
        # one datum on the inner face (x = +board/2), n +x out of the wall (the cut goes the other way): u +y, v +z
        self.inner = Datum.frame(at=(self.board / 2, 0 * mm, 0 * mm), normal="+x")
        inner = self.inner
        back_end = self.depth / 2 - self.board + self.groove  # both grooves stop at the end walls' groove floors
        # the lid groove: open at the front edge (overshoots it by 2mm)
        length = back_end + self.depth / 2 + 2 * mm
        cy = self.HAND * (back_end - length / 2)  # u is +y
        cz = self.lid_z + self.slot / 2
        self.lid_groove = Extrude(Sketch.rect(length, self.slot).on(inner, offset=(cy, cz)), self.groove, cut=True)
        # the bottom groove: stopped, symmetric
        bz = self.bottom_z + self.slot / 2
        self.bottom_groove = Extrude(Sketch.rect(2 * back_end, self.slot).on(inner, offset=(0 * mm, bz)),
                                     self.groove, cut=True)
        self.port("lid_floor", self.lid_groove.end)
        self.port("bottom_floor", self.bottom_groove.end)

    def checks(self):
        yield check("a groove is about a third of the wall (typical)", self.board / 3 - 1 * mm <= self.groove <= self.board / 3 + 1 * mm)


class RightSide(Side):
    HAND = -1


class EndWall(Part):
    """A front or back wall, its inner face the front (-y). A flag cuts the lid groove."""

    length: Length = 176 * mm
    height: Length = 80 * mm
    board: Length = 12 * mm
    groove: Length = 4 * mm
    slot: Length = 6.3 * mm
    lid_z: Length = 68.7 * mm
    bottom_z: Length = 4 * mm
    LID_GROOVE = True  # a plain class flag; the front wall turns it off

    def build(self):
        self.panel = Box(self.length, self.board, self.height)
        self.inner = Datum.frame(at=(0 * mm, -self.board / 2, 0 * mm), normal="-y")
        inner = self.inner  # the inner face, n -y out of the wall: u +x, v +z
        bz = self.bottom_z + self.slot / 2
        self.bottom_groove = Extrude(Sketch.rect(self.length + 4 * mm, self.slot).on(inner, offset=(0 * mm, bz)),
                                     self.groove, cut=True)
        self.port("bottom_floor", self.bottom_groove.end)
        if self.LID_GROOVE:
            cz = self.lid_z + self.slot / 2
            self.lid_groove = Extrude(Sketch.rect(self.length + 4 * mm, self.slot).on(inner, offset=(0 * mm, cz)),
                                      self.groove, cut=True)
            self.port("lid_floor", self.lid_groove.end)


class FrontWall(EndWall):
    LID_GROOVE = False


class Panel(Part):
    """A flat panel, plywood: the lid or the bottom."""

    width: Length = 100 * mm
    length: Length = 100 * mm
    thickness: Length = 6 * mm
    notch: Length = 0 * mm  # a finger notch's radius in the front edge; 0 for none

    def build(self):
        self.board = Box(self.width, self.length, self.thickness)
        if self.notch > 0 * mm:  # on the top, v +y: the notch centred on the front edge
            self.finger = Extrude(Sketch.circle(self.notch).on(self.board.top, offset=(0 * mm, -self.length / 2)),
                                  cut=True)
        self.port("left_end", self.board.left)
        self.port("right_end", self.board.right)
        self.port("back_end", self.board.back)
        self.port("front_end", self.board.front)


class SlidingBox(Assembly):
    width: Length = 200 * mm  # outside
    depth: Length = 140 * mm
    height: Length = 80 * mm
    board: Length = 12 * mm  # the walls
    panel: Length = 6 * mm  # the lid and the bottom
    play: Length = 0.3 * mm  # groove width minus panel thickness
    lip: Length = 5 * mm  # the walls above the lid groove
    float_: Length = 1.5 * mm  # the lid's and bottom's edge short of the groove floors

    def build(self):
        g = self.board / 3
        slot = self.panel + self.play
        lid_z = self.height - self.lip - slot
        bottom_z = 4 * mm
        common = dict(board=self.board, groove=g, slot=slot, lid_z=lid_z, bottom_z=bottom_z, height=self.height)
        inner_w = self.width - 2 * self.board
        x = self.width / 2 - self.board / 2
        y = self.depth / 2 - self.board / 2
        self.left = Side(depth=self.depth, **common).at(-x, 0 * mm)
        self.right = RightSide(depth=self.depth, **common).at(x, 0 * mm, turn=180 * deg)
        self.back = EndWall(length=inner_w, **common).at(0 * mm, y, turn=0 * deg)
        ends = dict(common, height=lid_z)  # the front wall stops at the lid groove's lower edge
        self.front = FrontWall(length=inner_w, **ends).at(0 * mm, -y, turn=180 * deg)
        back_end = self.depth / 2 - self.board + g  # the groove floors, front and back
        side_floor = self.width / 2 - self.board + g
        lw = 2 * (side_floor - self.float_)
        self.bottom = Panel(width=lw, length=2 * (back_end - self.float_), thickness=self.panel).at(
            0 * mm, 0 * mm, bottom_z + self.play / 2)
        ll = (back_end - self.float_) + self.depth / 2  # front edge flush with the front wall's outside
        self.lid = Panel(width=lw, length=ll, thickness=self.panel, notch=10 * mm).at(
            0 * mm, (back_end - self.float_ - self.depth / 2) / 2, lid_z + self.play / 2)

    def checks(self):
        for wall in (self.left, self.right, self.back, self.front):
            yield no_interference(self.lid, wall)
            yield no_interference(self.bottom, wall)
        yield no_interference(self.left, self.back)
        yield no_interference(self.left, self.front)
        yield no_interference(self.right, self.back)
        yield no_interference(self.right, self.front)
        # the lid and bottom float 1.5mm short of each groove floor
        yield gap(self.lid.left_end, self.left.lid_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.lid.right_end, self.right.lid_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.lid.back_end, self.back.lid_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.bottom.left_end, self.left.bottom_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.bottom.right_end, self.right.bottom_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.bottom.back_end, self.back.bottom_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.bottom.front_end, self.front.bottom_floor, at_least=1 * mm, at_most=2 * mm)
        yield check("the tongue is 0.2-0.4mm thinner than the groove", 0.2 * mm <= self.play <= 0.4 * mm)
        yield check("the lid groove leaves a lip above it", self.lip >= 3 * mm)
        yield check("the walls are 12mm and the grooves a third of that", 4 * mm - 0.01 * mm < self.board / 3 < 4 * mm + 0.01 * mm)


__main_part__ = SlidingBox
