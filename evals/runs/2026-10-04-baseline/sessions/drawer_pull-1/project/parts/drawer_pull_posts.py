"""Option 2 for the drawer pull, kept for `aicad compare`: the same 160mm bar
on two separate posts, each post joined to the bar by an M4 double-ended stud
(bought in, 16mm long, 8mm into the bar and 8mm into the post) and screwed
to the drawer front by the same M4 x 25 screw as the one-piece pull. Three
pieces and two more fixings than the chosen design (drawer_pull.py). Not
chosen: see that file's options.

Every size not given here is the one-piece pull's (12 x 12mm bar 160mm long,
posts 128mm apart, 38mm off the drawer front)."""
from aicad import M4, Assembly, Bolt, Box, Holes, Length, Part, check, gap, min_wall, mm


class Bar(Part):
    length: Length = 160 * mm
    section: Length = 12 * mm
    spacing: Length = 128 * mm
    screw: Bolt = M4  # the stud
    pitch: Length = 0.7 * mm
    thread: Length = 8 * mm  # 2 times the stud's diameter in aluminium (typical)

    def build(self):
        self.rod = Box(self.length, self.section, self.section)
        at = [(-self.spacing / 2, 0 * mm), (self.spacing / 2, 0 * mm)]
        self.stud_holes = Holes(self.screw.d - self.pitch, self.thread + 2 * mm, at=at).through(self.rod.front)
        self.port("studs", self.stud_holes, hardware=self.screw)
        self.port("underside", self.rod.front)

    def checks(self):
        yield min_wall(0.8 * mm)


class Post(Part):
    width: Length = 12 * mm
    height: Length = 26 * mm  # the gap behind the bar
    screw: Bolt = M4
    pitch: Length = 0.7 * mm
    thread: Length = 8 * mm  # stud end, and the drawer screw's 7mm in the foot

    def build(self):
        self.block = Box(self.width, self.height, self.width)
        self.foot_holes = Holes(self.screw.d - self.pitch, self.thread + 2 * mm).through(self.block.front)
        self.top_holes = Holes(self.screw.d - self.pitch, self.thread + 2 * mm).through(self.block.back)
        self.port("drawer", self.foot_holes, hardware=self.screw)
        self.port("stud", self.top_holes, hardware=self.screw)
        self.port("top", self.block.back)

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("the two blind holes do not meet (foot 10mm, top 10mm, in 26mm)",
                    2 * (self.thread + 2 * mm) < self.height)


class PostedPull(Assembly):
    def build(self):
        self.bar = Bar().at(0 * mm, 26 * mm + 6 * mm)  # the bar's underside at 26mm off the front
        self.post_l = Post().at(-64 * mm, 13 * mm)
        self.post_r = Post().at(64 * mm, 13 * mm)

    def checks(self):
        yield check("fingers get in behind the bar: 26mm or more from the bar's underside to the feet (typical)",
                    self.post_l.height >= 25 * mm)
        yield gap(self.bar.underside, self.post_l.top, at_most=0.01 * mm)
        yield gap(self.bar.underside, self.post_r.top, at_most=0.01 * mm)


__main_part__ = PostedPull
