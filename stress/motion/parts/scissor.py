"""A scissor lift of n stages: 2n bars, a deck and two shoes in closed loops. Its deck stands at n L sin(angle)."""
import math

from aicad import Angle, Assembly, Box, Holes, Length, Part, SignedLength, deg, mm
from aicad.kits import mech

__main_part__ = None

EXPECT = {
    "Lift1": dict(ok=True, measure={"distance(lift1.floor.body.back, lift1.deck.body.front)": (110, 1e-6)}),
    "Lift1 -o raise_by=20deg": dict(ok=True, measure={"distance(lift1.floor.body.back, lift1.deck.body.front)": (163.2088886, 1e-5)}, note="200 sin 50, and 10 between the faces"),
    "Lift3": dict(ok=True, timeout=300, measure={"distance(lift3.floor.body.back, lift3.deck.body.front)": (310, 1e-6)}),
    "Lift8": dict(ok=True, timeout=500, note="19 links: does the solve and the sweep scale?"),
    "Pegged": dict(ok=False, note="a peg that only the middle of the stroke hits: clear at both ends"),
}
L = 200


class Bar(Part):
    z: SignedLength = 0 * mm

    def build(self):
        self.body = Box((L + 20) * mm, 18 * mm, 5 * mm).at(0 * mm, 0 * mm, self.z)
        self.holes = Holes(8 * mm, at=[(-L / 2 * mm, 0 * mm), (0 * mm, 0 * mm), (L / 2 * mm, 0 * mm)]).through(self.body.top)


class Deck(Part):
    y: SignedLength = 5 * mm

    def build(self):
        self.body = Box(260 * mm, 10 * mm, 60 * mm).at(100 * mm, self.y, -80 * mm)


class Shoe(Part):
    def build(self):
        self.body = Box(12 * mm, 8 * mm, 4 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Peg(Part):
    def build(self):
        self.body = Box(8 * mm, 8 * mm, 5 * mm)


class Lift(Assembly):
    n = 1
    start = 30
    low, high = -10, 30
    raise_by: Angle = 0 * deg

    def build(self):
        t = math.radians(self.start)
        c, s = L * math.cos(t), L * math.sin(t)
        self.floor = Deck(y=-15 * mm)
        self.a = [Bar() for _ in range(self.n)]
        self.b = [Bar(z=6 * mm) for _ in range(self.n)]
        self.deck = Deck()
        self.low_shoe, self.high_shoe = Shoe(), Shoe()
        guess = {self.low_shoe: (c, 0, 0 * deg), self.high_shoe: (c, self.n * s, 0 * deg), self.deck: (0, self.n * s, 0 * deg)}
        pins = []
        for i in range(self.n):
            guess[self.a[i]] = (c / 2, (i + 0.5) * s, self.start * deg)
            guess[self.b[i]] = (c / 2, (i + 0.5) * s, -self.start * deg)
            pins.append(mech.LinkPin(f"mid{i}", self.a[i], (0, 0), self.b[i], (0, 0)))
            if i:
                pins.append(mech.LinkPin(f"right{i}", self.a[i - 1], (L / 2, 0), self.b[i], (L / 2, 0)))
                pins.append(mech.LinkPin(f"left{i}", self.b[i - 1], (-L / 2, 0), self.a[i], (-L / 2, 0)))
        pins += [mech.LinkPin("foot", self.floor, (0, 0), self.a[0], (-L / 2, 0)),
                 mech.LinkPin("roll", self.b[0], (L / 2, 0), self.low_shoe, (0, 0)),
                 mech.LinkPin("top", self.deck, (0, 0), self.b[-1], (-L / 2, 0)),
                 mech.LinkPin("top roll", self.a[-1], (L / 2, 0), self.high_shoe, (0, 0))]
        self.lift = mech.Linkage(self.floor, pins, drive="foot", range=(self.low * deg, self.high * deg), at=self.raise_by,
                                 guess=guess, slides=[
            mech.LinkSlide("floor track", self.low_shoe, (0, 0), self.floor, (0, 0), along=(1, 0)),
            mech.LinkSlide("deck track", self.high_shoe, (0, 0), self.deck, (0, 0), along=(1, 0))])
        self.lift.place()

    def checks(self):
        yield mech.turns_ok(self, self.lift)


class Lift1(Lift):
    pass


class Lift3(Lift):
    n = 3


class Lift8(Lift):
    n = 8


class Pegged(Lift):
    def build(self):
        super().build()
        t = math.radians(40)
        self.peg = Peg().at(L * math.cos(t) * mm, L * math.sin(t) * mm, 0 * mm)
