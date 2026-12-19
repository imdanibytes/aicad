"""A 5 x 7 in (127 x 178mm) oak picture frame: four rails mitred at 45deg, a rebate
along each rail's back inner edge for glass, print and backing, and a keyhole-style
hanging slot in the back of the top rail. Follows the woodwork-casework guide."""
from aicad import Assembly, Datum, Extrude, Length, Part, Pose, Sketch, check, deg, mm, no_interference


class Rail(Part):
    """One rail, outer edge along +x at y = 0, inner edge at y = width, both ends mitred.
    It lies face down: its back, with the rebate, on z = 0 (the back's frame has n -z)."""

    material = "oak"
    length: Length = 210 * mm  # along the outer edge, mitre tip to mitre tip
    width: Length = 25 * mm
    thickness: Length = 18 * mm
    rebate_width: Length = 10 * mm
    rebate_depth: Length = 10 * mm

    def build(self):
        l, b = self.length, self.width
        self.body = Extrude(Sketch.polygon(points=[(-l / 2, 0 * mm), (l / 2, 0 * mm), (l / 2 - b, b), (-l / 2 + b, b)]),
                            self.thickness)
        dv = self.rebate_width + 2 * mm
        self.rebate = Extrude(
            Sketch.rect(l + 4 * mm, dv).on(self.body.start, offset=(0 * mm, b - self.rebate_width + dv / 2)),
            self.rebate_depth, cut=True)

    def checks(self):
        yield check("the rebate leaves a lip in front", self.rebate_depth < self.thickness)


class TopRail(Rail):
    """The rail the frame hangs by: a slot in its back for a nail or screw head, in the
    outer land beside the rebate."""

    slot_length: Length = 8 * mm  # across the rail
    slot_width: Length = 5 * mm
    slot_depth: Length = 6 * mm

    def build(self):
        super().build()
        land = self.width - self.rebate_width  # the rail's back that the rebate leaves
        self.hang_plane = Datum.frame(at=(0 * mm, land / 2, 0 * mm), normal="-z")
        self.hang = Extrude(Sketch.slot(self.slot_length, self.slot_width).on(self.hang_plane, turn=90 * deg), self.slot_depth, cut=True)

    def checks(self):
        yield from super().checks()
        yield check("hanging slot fits in the land", self.slot_length <= self.width - self.rebate_width - 4 * mm)
        yield check("hanging slot leaves wood in front", self.slot_depth < self.thickness - 6 * mm)


class PictureFrame(Assembly):
    picture_width: Length = 127 * mm  # 5in
    picture_height: Length = 178 * mm  # 7in
    play: Length = 2 * mm  # glass to rebate walls, overall
    rail: Length = 25 * mm
    rebate: Length = 10 * mm
    thickness: Length = 18 * mm
    rebate_depth: Length = 10 * mm
    pack: Length = 7 * mm  # glass 2 + print 1 + backing 4

    def build(self):
        margin = 2 * (self.rail - self.rebate)
        length = self.picture_height + self.play + margin
        width = self.picture_width + self.play + margin
        common = dict(width=self.rail, thickness=self.thickness, rebate_width=self.rebate, rebate_depth=self.rebate_depth)
        self.long = Rail(length=length, **common).at_each([
            Pose(0 * mm, -width / 2), Pose(0 * mm, width / 2, turn=180 * deg)])
        # the short rails: the top, with the hanging slot, at +x
        self.top = TopRail(length=width, **common).at(length / 2, 0 * mm, turn=90 * deg)
        self.bottom = Rail(length=width, **common).at(-length / 2, 0 * mm, turn=270 * deg)

    def checks(self):
        yield no_interference(self.long, self.top)
        yield no_interference(self.long, self.bottom)
        yield check("the rebate is narrower than the rail", self.rebate < self.rail)
        yield check("the rebate holds glass, print and backing", self.rebate_depth >= self.pack)
        yield check("the rebate leaves a front lip at least 6mm", self.thickness - self.rebate_depth >= 6 * mm)


__main_part__ = PictureFrame
