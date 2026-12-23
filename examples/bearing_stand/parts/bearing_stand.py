"""A bearing stand welded from plate, then its foot and its two bores machined in line."""
from aicad import Assembly, Box, Chamfer, Holes, N, Part, kN, mm
from aicad.kits import making

ER32 = ((50 * mm, 45 * mm), (63 * mm, 60 * mm))
FACE = making.mill("50mm face mill", d=50 * mm, flute=8 * mm, out=60 * mm, holder=ER32, force=900 * N, of="steel")
BAR = making.twist_drill("60mm boring head", d=60 * mm, flute=20 * mm, out=20 * mm,
                         holder=((50 * mm, 140 * mm), (80 * mm, 60 * mm)), force=300 * N)


class Foot(Part):
    def build(self):
        self.plate = Box(240 * mm, 140 * mm, 20 * mm)


class Cheek(Part):
    def build(self):
        self.plate = Box(20 * mm, 100 * mm, 120 * mm)
        self.bore = Holes(60 * mm, at=[(0 * mm, 20 * mm)]).through(self.plate.right)


class Rib(Part):
    """Its lower corners are cut back 25mm, so the torch gets into the corners where three plates meet."""

    def build(self):
        self.plate = Box(100 * mm, 12 * mm, 40 * mm)
        self.snipes = Chamfer(25 * mm, edges_between=(self.plate.bottom, self.plate.left))
        self.snipes_right = Chamfer(25 * mm, edges_between=(self.plate.bottom, self.plate.right))


class BearingStand(Assembly):
    def build(self):
        self.foot = Foot()
        self.left = Cheek().at(-60 * mm, 0 * mm, 20 * mm)
        self.right = Cheek().at(60 * mm, 0 * mm, 20 * mm)
        self.rib = Rib().at(0 * mm, 0 * mm, 20 * mm)

    def checks(self):
        yield from making.route_ok(self, route(self))


def seam(a, b):
    return making.fillet(a, b, leg=6 * mm)


def route(s):
    foot, left, right, rib = s.foot.plate, s.left.plate, s.right.plate, s.rib.plate
    welding = making.welding(
        making.torch("MIG torch"),
        making.weld_step("the cheeks", adds=(s.foot, s.left, s.right), seams=(
            seam(left.left, foot.top), seam(left.right, foot.top), seam(right.left, foot.top),
            seam(right.right, foot.top))),
        making.weld_step("the rib", adds=s.rib, seams=(
            seam(rib.front, foot.top), seam(rib.back, foot.top), seam(rib.front, left.right),
            seam(rib.back, left.right), seam(rib.front, right.left), seam(rib.back, right.left))))
    return making.route(
        making.as_welded(welding, foot.bottom, s.left.bore, s.right.bore, allowance=3 * mm, varies=2 * mm),
        making.setup("op10", up="-z", tools=FACE, gives=0.05 * mm,
                     hold=making.vise(foot.front, foot.back, rest=(left.top, right.top), width=200 * mm,
                                      grip=130 * mm, height=150 * mm, force=25 * kN, friction=0.2)),
        making.setup("op20", up="+x", tools=BAR,
                     hold=making.vise(foot.bottom, foot.top, rest=foot.left, width=120 * mm, grip=40 * mm,
                                      height=60 * mm, force=25 * kN, friction=0.2)),
        fine=1 * mm)


__main_part__ = BearingStand
