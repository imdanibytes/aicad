"""The M2b perception scene (Task 7). Build one class with
`parts/scene.py:<Class>`:

- `Post`: the spec §3.8 post, an `Extrude` whose +u and +v sides are split
  at the knee and drafted 2deg below it;
- `Pin`: a tapered `Extrude` of a circle;
- `Knob`: a full `Revolve` of a 10 x 20 rect on its axis (`side[3]` lies on
  the axis, so it makes no face);
- `Tray`: a keyed rect -> rect `Loft`;
- `Funnel`: an unkeyed rect -> circle `Loft`;
- `Bookshelf`: an Assembly of four posts, a part pattern turned so each
  post's +u and +v faces face the middle."""
from aicad import (Angle, Assembly, Datum, Draft, Extrude, Length, Loft, Part, Pose, Revolve, Sketch, Split, deg,
                   mm)


class Post(Part):
    height: Length = 1600 * mm
    section: Length = 40 * mm
    foot: Length = 150 * mm
    taper: Angle = 2 * deg

    def build(self):
        self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)
        self.knee = Datum.offset(self.origin, self.foot)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, self.taper, neutral=self.knee)


class Pin(Part):
    def build(self):
        self.shank = Extrude(Sketch.circle(5 * mm), 20 * mm, taper=5 * deg)


class Knob(Part):
    def build(self):
        self.axial = Datum.frame(normal="-y")
        self.body = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 20 * mm),
                                                   (0 * mm, 20 * mm)]).on(self.axial))


class Tray(Part):
    def build(self):
        self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)])


class Funnel(Part):
    def build(self):
        self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])


class Bookshelf(Assembly):
    def build(self):
        u, v = 380 * mm, 130 * mm
        self.posts = Post().at_each([
            Pose(-u, -v, turn=0 * deg), Pose(u, -v, turn=90 * deg),
            Pose(u, v, turn=180 * deg), Pose(-u, v, turn=270 * deg),
        ])
