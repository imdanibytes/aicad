"""A small branded box for the brand kit's tests: a 1.5mm steel front panel (its sides returned back by two flanges)
with a 120 x 100 opening, a door in the opening with a window and its glass, an orange handle, and a badge on the
panel's front fixed by a screw into a boss behind it. Each fault the tests seed is one parameter away from the good
box."""
from aicad import (
    M3,
    Assembly,
    Box,
    Extrude,
    Holes,
    Length,
    Part,
    Sketch,
    hole,
    mm,
)
from aicad.kits.sheet import Flange
from aicad.kits import brand

GRAPHITE, CHALK, ORANGE, SMOKE = "graphite #2E3135", "chalk #E8E6E1", "signal orange #F05A1A", "smoke #6B7682"


class Panel(Part):
    """The front panel: 200 x 1.5 x 150 (y 0 to 1.5, z 0 to 150), its two sides bent back 40mm at `bend`, a 120 x
    100 opening at its middle, an M3 clearance hole for the badge's screw at x 80, z 75."""

    process = "sheet"
    material = "steel"
    bend: Length = 3 * mm

    def build(self):
        self.body = Box(200 * mm, 1.5 * mm, 150 * mm).at(0 * mm, 0.75 * mm, 0 * mm)
        self.left_side = Flange(self.body.left, height=40 * mm, toward=self.body.back, radius=self.bend)
        self.right_side = Flange(self.body.right, height=40 * mm, toward=self.body.back, radius=self.bend)
        self.opening = Extrude(Sketch.rect(120 * mm, 100 * mm).on(self.body.front), cut=True)
        self.badge_hole = Holes(hole.clearance(M3), at=[(80 * mm, 0 * mm)]).through(self.body.front)
        self.port("front", self.body.front)


class Door(Part):
    """A door 10mm thick in the opening (y 0 to 10), `width` x `height`, centred on it, with a window cut through."""

    process = "cnc"
    material = "aluminium_6061"
    width: Length = 114 * mm
    height: Length = 94 * mm
    win_w: Length = 80 * mm
    win_h: Length = 70 * mm

    def build(self):
        self.body = Box(self.width, 10 * mm, self.height).at(0 * mm, 5 * mm, 75 * mm - self.height / 2)
        self.window_cut = Extrude(Sketch.rect(self.win_w, self.win_h).on(self.body.front), cut=True)
        self.allow("cnc-inside-corner", reason="a test's door: its corners are not the point")
        self.port("front", self.body.front)


class Glass(Part):
    """The window's glazing, 4mm thick in the door's cut (y 3 to 7)."""

    process = "cnc"
    material = "aluminium_6061"
    w: Length = 80 * mm
    h: Length = 70 * mm

    def build(self):
        self.body = Box(self.w, 4 * mm, self.h).at(0 * mm, 5 * mm, 75 * mm - self.h / 2)


class Handle(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(8 * mm, 12 * mm, 40 * mm).at(48 * mm, -6 * mm, 55 * mm)


class Badge(Part):
    """A 20 x 4 x 20 badge on the panel's front (y -4 to 0) at x 80, z 75: a clearance hole from its front for a
    screw from outside, or a tapped blind hole from its back for one from inside."""

    process = "cnc"
    material = "aluminium_6061"
    from_front = True

    def build(self):
        self.body = Box(20 * mm, 4 * mm, 20 * mm).at(80 * mm, -2 * mm, 65 * mm)
        if self.from_front:
            self.hole = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm)]).through(self.body.front)
        else:
            self.hole = Holes(hole.tapped(M3), 3 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.back)


class Boss(Part):
    """A 20 x 10 x 20 boss behind the panel (y 1.5 to 11.5) under the badge."""

    process = "cnc"
    material = "aluminium_6061"
    from_front = True

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 20 * mm).at(80 * mm, 6.5 * mm, 65 * mm)
        if self.from_front:
            self.hole = Holes(hole.tapped(M3), 8 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.front)
        else:
            self.hole = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm)]).through(self.body.back)


class InsideBadge(Badge):
    from_front = False


class InsideBoss(Boss):
    from_front = False


class Cabinet(Assembly):
    """The good box, unless a parameter seeds a fault: `handle_colour`, `bend` the panel's bends, `door_w` the door's
    width (114: a 3mm reveal), `win_w` x `win_h` the window, `from_front` the badge's screw from outside. `order`
    turns the order the parts are made in."""

    handle_colour = ORANGE
    panel_colour = GRAPHITE
    glass_type = None  # a Glass subclass in place of Glass (`PaneBehind`)
    from_front = False
    order = 0
    bend: Length = 3 * mm
    door_w: Length = 114 * mm
    win_w: Length = 80 * mm
    win_h: Length = 70 * mm

    def build(self):
        makers = [
            ("panel", lambda: Panel(bend=self.bend, colour=self.panel_colour)),
            ("door", lambda: Door(width=self.door_w, win_w=self.win_w, win_h=self.win_h, colour=CHALK)),
            ("glass", lambda: self.glass_type(colour=SMOKE) if self.glass_type else
             Glass(w=self.win_w, h=self.win_h, colour=SMOKE)),
            ("handle", lambda: Handle(colour=self.handle_colour)),
            ("badge", lambda: (Badge if self.from_front else InsideBadge)(colour=CHALK)),
            ("boss", lambda: (Boss if self.from_front else InsideBoss)(colour=GRAPHITE)),
        ]
        k = self.order % len(makers)
        turned = makers[k:] + makers[:k]
        for name, make in (turned[::-1] if self.order >= len(makers) else turned):
            setattr(self, name, make())

    def checks(self):
        yield brand.style_ok(self, brand.GRAPHITE, reveals=[brand.reveal(self.door, self.panel)],
                             windows=[brand.window(self.glass, self.door)])


class FrontScrewed(Cabinet):
    """The badge screwed on from outside: a screw head on the front."""

    from_front = True


class RedHandle(Cabinet):
    """The handle in plain red: no colour of the palette's."""

    handle_colour = "red"


class TwoFaults(Cabinet):
    """A red handle and a screw head on the front, both at once."""

    handle_colour = "red"
    from_front = True


def ordered(base, k: int):
    """`base` with its parts made in the `k`th order (a turn of the list, reversed for k of 6 and over)."""
    return type(base.__name__, (base,), {"order": k, "__module__": base.__module__})


def painted(colour: str):
    """The good box with its handle in `colour`, spelt as given."""
    return type("Cabinet", (Cabinet,), {"handle_colour": colour, "__module__": Cabinet.__module__})


class Exempted(RedHandle):
    """The red handle taken out of the palette rule."""

    def checks(self):
        yield brand.style_ok(self, brand.GRAPHITE, exempt=[self.handle])


class FaceReveal(Cabinet):
    """The reveal given as two faces: the door's front and the panel's front, side by side in one plane."""

    nominal: Length = 3 * mm

    def checks(self):
        yield brand.style_ok(self, brand.GRAPHITE,
                             reveals=[brand.reveal(self.door.front, self.panel.front, nominal=self.nominal)])


class Plate(Part):
    """A plate closing the box behind the panel: `size` (x, y, z) mm, its centre's x and y and its bottom's z."""

    process = "cnc"
    material = "aluminium_6061"
    size = (206.0, 1.5, 150.0)
    at = (0.0, 40.75, 0.0)

    def build(self):
        self.body = Box(*(s * mm for s in self.size)).at(*(a * mm for a in self.at))


class Back(Plate):
    size, at = (206.0, 1.5, 153.0), (0.0, 40.75, -1.5)


class Roof(Plate):
    size, at = (206.0, 40.0, 1.5), (0.0, 20.0, 150.0)


class Floor(Plate):
    size, at = (206.0, 40.0, 1.5), (0.0, 20.0, -1.5)


class Block(Plate):
    """A block behind the panel's solid part, left of the opening (x -90 to -70, y 15 to 35, z 60 to 80)."""

    size, at = (20.0, 20.0, 20.0), (-80.0, 25.0, 60.0)


class Closed(Cabinet):
    """The box closed behind (a back, a roof and a floor), with a red block inside it that no sight line meets."""

    def build(self):
        super().build()
        self.back = Back(colour=GRAPHITE)
        self.roof = Roof(colour=GRAPHITE)
        self.floor = Floor(colour=GRAPHITE)
        self.block = Block(colour="red")


class ClosedShown(Closed):
    """The closed box with its red block held exterior."""

    def checks(self):
        yield brand.style_ok(self, brand.GRAPHITE, exterior=[self.block])


class Repainted(Cabinet):
    """The good box, its handle's colour set by the cache test."""


class Pane(Glass):
    """A pane 100 x 84 behind the door (y 10 to 14), larger than its 80 x 70 window: its margin clamped behind the
    door's face, only the window's 80 x 70 seen."""

    w: Length = 100 * mm
    h: Length = 84 * mm

    def build(self):
        self.body = Box(self.w, 4 * mm, self.h).at(0 * mm, 12 * mm, 75 * mm - self.h / 2)


class PaneBehind(Cabinet):
    """The good box with its glass a pane behind the door, larger than the window it shows through."""

    glass_type = Pane


class SafetyPanel(Cabinet):
    """The panel painted safety yellow: a safety colour on a part that is no safety device."""

    panel_colour = "safety yellow #FFD100"


class SafetyHandle(Cabinet):
    """The handle in safety red, named a safety device (a stop's head, say): its colour is allowed there."""

    handle_colour = "safety red #C8102E"

    def checks(self):
        yield brand.style_ok(self, brand.GRAPHITE, reveals=[brand.reveal(self.door, self.panel)],
                             windows=[brand.window(self.glass, self.door)], safety=[self.handle])
