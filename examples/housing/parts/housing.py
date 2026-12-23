"""A bearing housing sand cast in A356 aluminium and machined in three setups: aicad's process-chain example."""
from aicad import Box, Cylinder, Holes, M8, N, Part, hole, kN, mm
from aicad.kits import making

ER32 = ((50 * mm, 45 * mm), (63 * mm, 60 * mm))  # a collet nut, then the holder's flange
SLIM = ((28 * mm, 60 * mm), (50 * mm, 60 * mm))  # a slim ER16 extension

FACE = making.mill("40mm face mill", d=40 * mm, flute=12 * mm, out=50 * mm, holder=ER32, force=500 * N, of="steel")
BORE = making.mill("25mm end mill", d=25 * mm, flute=45 * mm, out=95 * mm, holder=ER32, force=500 * N)
BOLT_DRILL = making.twist_drill("11mm drill", d=11 * mm, flute=95 * mm, out=100 * mm, holder=SLIM, force=900 * N)
TAP_DRILL = making.twist_drill("6.8mm drill", d=6.8 * mm, flute=60 * mm, out=70 * mm, holder=SLIM, force=500 * N)
TAP = making.tap("M8 tap", d=8 * mm, flute=20 * mm, out=60 * mm, holder=SLIM, force=100 * N)


class Housing(Part):
    def build(self):
        self.base = Box(160 * mm, 120 * mm, 14 * mm)
        self.barrel = Cylinder(42 * mm, 76 * mm).on(self.base.top)
        self.pad = Box(50 * mm, 40 * mm, 44 * mm).at(37 * mm, 0 * mm, 26 * mm)
        self.bore = Holes(52 * mm, 70 * mm).through(self.barrel.end)
        self.seat = Holes(62 * mm, 20 * mm).through(self.barrel.end)
        self.shaft = Holes(30 * mm).through(self.base.bottom)
        self.bolts = Holes(11 * mm, at=[(66 * mm, 46 * mm), (-66 * mm, 46 * mm), (66 * mm, -46 * mm),
                                        (-66 * mm, -46 * mm)]).through(self.base.top)
        self.taps = Holes(hole.tapped(M8, thread_length=12 * mm), 16 * mm,
                          at=[(13 * mm, 15 * mm), (-13 * mm, 15 * mm), (13 * mm, -15 * mm), (-13 * mm, -15 * mm)],
                          ).through(self.pad.right)
        self.machined(self.base.bottom, self.base.left, self.barrel.end, self.pad.right)

    def checks(self):
        yield from making.route_ok(self, ROUTE(self))


def ROUTE(h):
    return making.route(
        making.as_cast(allowance=3 * mm, varies=1 * mm),
        making.setup("op10", up="-z", tools=FACE, makes=h.base.bottom, gives=0.05 * mm,
                     hold=making.vise(h.base.front, h.base.back, rest=h.barrel.end, width=150 * mm, grip=84 * mm,
                                      height=100 * mm, force=20 * kN, friction=0.2)),
        making.setup("op20", up="+z", tools=(FACE, BORE, BOLT_DRILL), gives=0.05 * mm,
                     makes=(h.barrel.end, h.bore, h.seat, h.shaft, h.bolts, h.base.left),
                     hold=making.straps((0 * mm, 54 * mm, 14 * mm), (0 * mm, -54 * mm, 14 * mm), rest=h.base.bottom,
                                        away=("+y", "-y"), force=15 * kN, friction=0.2, raised=25 * mm)),
        making.setup("op30", up="+x", tools=(FACE, TAP_DRILL, TAP), gives=0.05 * mm, makes=(h.pad.right, h.taps),
                     hold=making.vise(h.base.bottom, h.barrel.end, rest=h.base.left, width=120 * mm, grip=60 * mm,
                                      height=80 * mm, force=15 * kN, friction=0.2)),
    )


__main_part__ = Housing
