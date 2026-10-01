"""An oak picture frame for a 5 x 7 in print (Tier 2 practice, redone in
M2b): four mitred rails, each its own part, with the rebate for the glass,
mat, print and backing cut along its back inner edge.

A rail is a trapezoid in plan, its outer edge the full length and both ends
cut at 45deg; the two long and the two short rails are each a part pattern
of one `Rail`, turned so every rail's outer edge faces out and its mitres
meet its neighbours'. The frame lies face down: its back, with the rebate,
on z = 0."""
from aicad import Assembly, Extrude, Length, Part, Pose, Sketch, check, deg, inch, mm, no_interference


class Rail(Part):
    """One rail, modelled with its outer edge along +x at y = 0 and its inner
    edge at y = width. Edges: 0 the outer edge, 1 and 3 the mitres, 2 the
    inner edge."""

    process = "none"
    material = "oak"
    length: Length = 200 * mm  # along the outer edge, mitre tip to mitre tip
    width: Length = 20 * mm
    thickness: Length = 15 * mm
    rebate_width: Length = 8 * mm
    rebate_depth: Length = 6 * mm

    def build(self):
        l, b = self.length, self.width
        self.body = Extrude(Sketch.polygon(points=[(-l / 2, 0 * mm), (l / 2, 0 * mm), (l / 2 - b, b), (-l / 2 + b, b)]),
                            self.thickness)
        # body.start is the back: n -z, u -x, v +y. The rebate runs the length along the inner edge, the rect
        # overshooting that edge and both mitre tips by 2mm so no face of the cut lies on a face of the rail.
        dv = self.rebate_width + 2 * mm
        self.rebate = Extrude(
            Sketch.rect(l + 4 * mm, dv).on(self.body.start, offset=(0 * mm, b - self.rebate_width + dv / 2)),
            self.rebate_depth, cut=True,
        )

    def checks(self):
        yield check("the rebate leaves the face of the rail", self.rebate_depth < self.thickness)
        yield check("the rebate leaves a lip in front", self.rebate_width < self.width)


class PictureFrame(Assembly):
    picture_width: Length = 5 * inch
    picture_height: Length = 7 * inch
    play: Length = 1 * mm  # glass and backing to rebate wall, overall
    rail: Length = 20 * mm
    rebate: Length = 8 * mm

    def build(self):
        # the rebate walls hold the glass, so the outside is the glass plus each rail's width outside the rebate
        margin = 2 * (self.rail - self.rebate)
        length = self.picture_height + self.play + margin  # along x
        width = self.picture_width + self.play + margin  # along y
        self.long = Rail(length=length, width=self.rail, rebate_width=self.rebate).at_each([
            Pose(0 * mm, -width / 2), Pose(0 * mm, width / 2, turn=180 * deg),
        ])
        self.short = Rail(length=width, width=self.rail, rebate_width=self.rebate).at_each([
            Pose(length / 2, 0 * mm, turn=90 * deg), Pose(-length / 2, 0 * mm, turn=270 * deg),
        ])

    def checks(self):
        yield no_interference(self.long, self.short)
        yield check("the rails leave a sight opening", self.picture_width + self.play > 2 * self.rebate)


__main_part__ = PictureFrame
