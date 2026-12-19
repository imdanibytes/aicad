"""A plywood box with a sliding lid: a front wall low enough for the lid to
slide over, a back wall and two sides grooved for the lid, a bottom in a groove
all round, and a finger notch in the lid's front edge."""
from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, fits, gap, mm, no_interference


def lid_groove_z(height, lid_below, groove):
    """The lid groove's bottom edge, measured up from the box's bottom."""
    return height - lid_below - groove


class Side(Part):
    """A side wall, depth `depth`, its inner face +x. Grooved for the lid and the bottom."""

    depth: Length = 98 * mm
    height: Length = 60 * mm
    wall: Length = 12 * mm
    lid_groove: Length = 6.3 * mm  # width of the lid groove
    lid_depth: Length = 4 * mm  # a third of the wall
    lid_below: Length = 6 * mm  # rim to the lid groove's top edge
    bottom_groove: Length = 6.3 * mm
    bottom_depth: Length = 3 * mm
    bottom_above: Length = 6 * mm  # floor edge to the bottom groove's lower edge

    def build(self):
        self.panel = Extrude(Sketch.rect(self.wall, self.depth), self.height)
        # a datum on the inner face's plane (n +x, u +y, v +z) at z = 0: both grooves are placed on it,
        # since the first cut would split the face itself
        inner = Datum.frame(at=(self.wall / 2, 0 * mm, 0 * mm), normal="+x")
        self.inner = inner
        zl = lid_groove_z(self.height, self.lid_below, self.lid_groove) + self.lid_groove / 2
        self.lid_slot = Extrude(
            Sketch.rect(self.depth + 4 * mm, self.lid_groove).on(inner, offset=(0 * mm, zl)),
            self.lid_depth, cut=True)
        zb = self.bottom_above + self.bottom_groove / 2
        self.bottom_slot = Extrude(
            Sketch.rect(self.depth + 4 * mm, self.bottom_groove).on(inner, offset=(0 * mm, zb)),
            self.bottom_depth, cut=True)
        self.port("lid_floor", self.lid_slot.end)
        self.port("bottom_floor", self.bottom_slot.end)

    def checks(self):
        yield check("lid groove is at most a third of the wall (typical)", self.lid_depth <= self.wall / 3 + 0.01 * mm)
        yield check("bottom groove is at most a third of the wall (typical)", self.bottom_depth <= self.wall / 3 + 0.01 * mm)


class Front(Part):
    """The front wall: it ends at the lid groove's lower edge, so the lid slides over it."""

    width: Length = 136 * mm
    wall: Length = 12 * mm
    height: Length = 47.7 * mm
    bottom_groove: Length = 6.3 * mm
    bottom_depth: Length = 3 * mm
    bottom_above: Length = 6 * mm

    def build(self):
        self.panel = Extrude(Sketch.rect(self.width, self.wall), self.height)
        inner = self.panel.side["+v"]  # n +y, u -x, v +z
        zb = self.bottom_above + self.bottom_groove / 2
        self.bottom_slot = Extrude(
            Sketch.rect(self.width + 4 * mm, self.bottom_groove).on(inner, offset=(0 * mm, zb - self.height / 2)),
            self.bottom_depth, cut=True)
        self.port("bottom_floor", self.bottom_slot.end)
        self.port("top", self.panel.end)


class Back(Part):
    """The back wall, full width and full height, grooved for the lid and the bottom (both stopped)."""

    width: Length = 160 * mm
    wall: Length = 12 * mm
    height: Length = 60 * mm
    lid_groove: Length = 6.3 * mm
    lid_depth: Length = 4 * mm
    lid_below: Length = 6 * mm
    lid_span: Length = 144 * mm  # inner width plus the side grooves
    bottom_groove: Length = 6.3 * mm
    bottom_depth: Length = 3 * mm
    bottom_above: Length = 6 * mm
    bottom_span: Length = 142 * mm

    def build(self):
        self.panel = Extrude(Sketch.rect(self.width, self.wall), self.height)
        inner = Datum.frame(at=(0 * mm, -self.wall / 2, 0 * mm), normal="-y")  # the inner face's plane: n -y, u +x, v +z
        self.inner = inner
        zl = lid_groove_z(self.height, self.lid_below, self.lid_groove) + self.lid_groove / 2
        self.lid_slot = Extrude(
            Sketch.rect(self.lid_span, self.lid_groove).on(inner, offset=(0 * mm, zl)),
            self.lid_depth, cut=True)
        zb = self.bottom_above + self.bottom_groove / 2
        self.bottom_slot = Extrude(
            Sketch.rect(self.bottom_span, self.bottom_groove).on(inner, offset=(0 * mm, zb)),
            self.bottom_depth, cut=True)
        self.port("lid_floor", self.lid_slot.end)
        self.port("bottom_floor", self.bottom_slot.end)

    def checks(self):
        yield check("lid groove is at most a third of the wall (typical)", self.lid_depth <= self.wall / 3 + 0.01 * mm)
        yield check("lid groove stays inside the back's ends", self.lid_span < self.width)


class Bottom(Part):
    width: Length = 140 * mm
    depth: Length = 90 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.panel = Box(self.width, self.depth, self.thickness)
        self.port("right_edge", self.panel.right)
        self.port("back_edge", self.panel.back)


class Lid(Part):
    width: Length = 141 * mm
    depth: Length = 90.5 * mm
    thickness: Length = 6 * mm
    notch: Length = 10 * mm  # radius of the finger notch

    def build(self):
        self.panel = Box(self.width, self.depth, self.thickness)
        # a half-round notch in the front edge; the cut overshoots the lid's thickness
        self.finger = Extrude(
            Sketch.circle(self.notch).on(self.panel.top, offset=(0 * mm, -self.depth / 2)),
            self.thickness + 2 * mm, cut=True)
        self.port("right_edge", self.panel.right)
        self.port("back_edge", self.panel.back)


class SlidingBox(Assembly):
    width: Length = 160 * mm
    depth: Length = 110 * mm
    height: Length = 60 * mm
    wall: Length = 12 * mm
    lid_thickness: Length = 6 * mm
    lid_clearance: Length = 0.3 * mm  # groove width less the lid's thickness
    lid_depth: Length = 4 * mm  # groove depth into the wall
    lid_below: Length = 6 * mm  # rim to the lid groove
    lid_play: Length = 1.5 * mm  # the lid stops this far short of each groove floor
    bottom_thickness: Length = 6 * mm
    bottom_clearance: Length = 0.3 * mm
    bottom_depth: Length = 3 * mm
    bottom_above: Length = 6 * mm
    bottom_play: Length = 1 * mm

    def build(self):
        w, t = self.wall, self.wall
        inner_w = self.width - 2 * w
        lg = self.lid_thickness + self.lid_clearance
        bg = self.bottom_thickness + self.bottom_clearance
        groove_bottom = lid_groove_z(self.height, self.lid_below, lg)
        side_depth = self.depth - t
        common = dict(height=self.height, wall=w, lid_groove=lg, lid_depth=self.lid_depth, lid_below=self.lid_below,
                      bottom_groove=bg, bottom_depth=self.bottom_depth, bottom_above=self.bottom_above)
        x = (self.width - w) / 2
        self.left = Side(depth=side_depth, **common).at(-x, side_depth / 2)
        self.right = Side(depth=side_depth, **common).at(x, side_depth / 2, turn=180 * deg)
        self.front = Front(width=inner_w, wall=w, height=groove_bottom, bottom_groove=bg,
                           bottom_depth=self.bottom_depth, bottom_above=self.bottom_above).at(0 * mm, w / 2)
        self.back = Back(width=self.width, wall=w, lid_span=inner_w + 2 * self.lid_depth,
                         bottom_span=inner_w + 2 * self.bottom_depth, **{k: v for k, v in common.items() if k != "wall"}
                         ).at(0 * mm, self.depth - w / 2)
        bw = inner_w + 2 * (self.bottom_depth - self.bottom_play)
        bd = self.depth - 2 * w + 2 * (self.bottom_depth - self.bottom_play)
        self.bottom = Bottom(width=bw, depth=bd, thickness=self.bottom_thickness).at(
            0 * mm, self.depth / 2, self.bottom_above + (bg - self.bottom_thickness) / 2)
        lw = inner_w + 2 * (self.lid_depth - self.lid_play)
        ld = self.depth - w + self.lid_depth - self.lid_play
        self.lid = Lid(width=lw, depth=ld, thickness=self.lid_thickness).at(
            0 * mm, ld / 2, groove_bottom + self.lid_clearance / 2)

    def checks(self):
        for wall in (self.left, self.right, self.front, self.back):
            yield no_interference(self.lid, wall)
            yield no_interference(self.bottom, wall)
        yield gap(self.lid.right_edge, self.right.lid_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.lid.back_edge, self.back.lid_floor, at_least=1 * mm, at_most=2 * mm)
        yield gap(self.bottom.right_edge, self.right.bottom_floor, at_least=0.5 * mm, at_most=1.5 * mm)
        yield gap(self.bottom.back_edge, self.back.bottom_floor, at_least=0.5 * mm, at_most=1.5 * mm)
        slack = (self.lid_thickness + self.lid_clearance) - self.lid_thickness
        yield check("sliding lid: tongue 0.2-0.4mm thinner than the groove (typical)",
                    0.2 * mm <= slack <= 0.4 * mm + 0.001 * mm)
        yield check("lid slides over the front wall (front ends at the groove's lower edge)",
                    self.front.height <= self.height - self.lid_below - self.lid_thickness - self.lid_clearance + 0.01 * mm)


__main_part__ = SlidingBox
