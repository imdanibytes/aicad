"""Bars and brackets with a textbook answer: each is asked with a load that holds and one that does not."""
from aicad import (Assembly, Box, Cylinder, Force, Holes, Length, N, Part, mm)
from aicad.kits.structure import Load, Support, holds_ok

__main_part__ = None

EXPECT = {
    # tip deflection F L^3 / 3 E I = 1000 * 200^3 / (3 * 210000 * 20 * 10^3 / 12) = 7.62mm at 1000N; at 100N 0.762mm
    "Cantilever -o force=100N -o most=0.78mm": dict(ok=True, note="0.762mm by hand, limit 0.78"),
    "Cantilever -o force=100N -o most=0.74mm": dict(ok=False, note="0.762mm by hand, limit 0.74"),
    # M c / I = F * 200 * 5 / 1666.7 = 0.6 F MPa
    "Cantilever -o force=100N": dict(ok=True, note="60MPa in a 355MPa steel"),
    "Cantilever -o force=1000N": dict(ok=False, note="600MPa in a 355MPa steel: it bends for good"),
    # a 60x4 strip, 30 hole: net section F / 120, Kt 2.16 on it
    "Strip -o force=10000N": dict(ok=True, note="83MPa net, about 180 at the hole"),
    "Strip -o force=60000N": dict(ok=False, note="500MPa on the net section alone"),
    # Euler, fixed-free, 10x10x1000: pi^2 E I / 4L^2 = 432N
    "Strut -o force=60N": dict(ok=True, note="1/7 of Euler's load"),
    "Strut -o force=800N": dict(ok=False, note="1.85 times Euler's load, only 8MPa"),
    # a 25mm lug 20 long: not a beam
    "Lug -o force=2000N": dict(ok=True, note="a stub: a few MPa"),
    "Lug -o force=300000N": dict(ok=False, note="600MPa mean shear on 20x25"),
    # two arms 20x10 meeting in a sharp corner, one down 100, one out 100
    "Bracket -o force=200N": dict(ok=True, note="60MPa nominal"),
    "Bracket -o force=1500N": dict(ok=False, note="450MPa nominal at the corner"),
    # torsion of a round bar d10: T c / J = 16 T / pi d^3 = 5.09 T(N*m) MPa
    "Shaft -o force=80N": dict(ok=True, note="8N*m: 41MPa shear, 71 von Mises, under a quarter of yield"),
    "Shaft -o force=900N": dict(ok=False, note="90N*m: 458MPa shear, 794 von Mises"),
    # a 300x300x3 plate held on its edges with 0.1MPa on it = 9000N: sigma = 0.3078 p b^2/t^2 = 308MPa clamped
    "Lid -o force=900N": dict(ok=True, note="31MPa"),
    "Lid -o force=20000N": dict(ok=False, note="680MPa and 10mm of sag: a plate, not a beam"),
}


class Bar(Part):
    length: Length = 200 * mm
    width: Length = 20 * mm
    height: Length = 10 * mm

    def build(self):
        self.body = Box(self.length, self.width, self.height)
        self.port("root", self.body.left)
        self.port("tip", self.body.right)
        self.port("top", self.body.top)


class Cantilever(Assembly):
    force: Force = 100 * N
    most: Length = 100 * mm

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -self.force)),
                       supports=Support(self.bar.root), deflection=self.most)


class HoledBar(Bar):
    def build(self):
        super().build()
        self.hole = Holes(30 * mm).through(self.body.top)


class Strip(Assembly):
    force: Force = 100 * N

    def build(self):
        self.bar = HoledBar(width=60 * mm, height=4 * mm)

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (self.force, 0 * N, 0 * N)), supports=Support(self.bar.root))


class Strut(Assembly):
    force: Force = 100 * N

    def build(self):
        self.bar = Bar(length=1000 * mm, width=10 * mm)

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (-self.force, 0 * N, 0 * N)), supports=Support(self.bar.root))


class Lug(Assembly):
    force: Force = 100 * N

    def build(self):
        self.bar = Bar(length=20 * mm, width=20 * mm, height=25 * mm)

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -self.force)), supports=Support(self.bar.root))


class Ell(Part):
    def build(self):
        self.post = Box(10 * mm, 20 * mm, 100 * mm)
        self.arm = Box(100 * mm, 20 * mm, 10 * mm).at(45 * mm, 0 * mm, 90 * mm)
        self.port("root", self.post.bottom)
        self.port("tip", self.arm.right)


class Bracket(Assembly):
    force: Force = 100 * N

    def build(self):
        self.ell = Ell()

    def checks(self):
        yield holds_ok(self.ell, loads=Load(self.ell.tip, (0 * N, 0 * N, -self.force)), supports=Support(self.ell.root))


class Rod(Part):
    def build(self):
        self.body = Cylinder(5 * mm, 200 * mm)
        self.port("root", self.body.bottom)
        self.port("tip", self.body.top)


class Shaft(Assembly):
    force: Force = 100 * N  # at a 100mm arm

    def build(self):
        self.rod = Rod()

    def checks(self):
        arm = 100 * mm
        yield holds_ok(self.rod, loads=Load(self.rod.tip, (0 * N, 0 * N, 0 * N), moment=(0 * N * mm, 0 * N * mm, self.force * arm)),
                       supports=Support(self.rod.root))


class Lid(Assembly):
    force: Force = 100 * N

    def build(self):
        self.bar = Bar(length=300 * mm, width=300 * mm, height=3 * mm)

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.top, (0 * N, 0 * N, -self.force)),
                       supports=[Support(self.bar.root), Support(self.bar.tip)])
