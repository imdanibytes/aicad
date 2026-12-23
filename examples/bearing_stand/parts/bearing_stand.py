"""A 240 x 140 x 140mm bearing stand welded from S355 plate, its foot and its two bores machined after welding:
aicad's example of a part made by one process and finished by another.

Intake:
- Purpose: carry a shaft in two bearings 120mm apart, bolted to a machine's bed (assumed; the bolt holes are left out).
- Process: plate cut to size, MIG welded with 6mm fillets, then machined (assumed).
- Welding pulls plate out of place, so the foot and both bores are cut after it, from 3mm of stock that may be 2mm out
  (assumed).

Options considered:
1. All four plates tacked and welded in one step. The torch can't get to the cheeks' inner seams beside the rib.
2. The cheeks first, then the rib. The torch reaches the cheeks, but not into the corners where three plates meet.
3. The cheeks first, then a rib with its lower corners cut back 25mm. Every seam is reached. Chosen.

How it is made (`route`): the two weld steps; op10 stands it on the cheeks' tops and faces the foot; op20 stands it on
the foot's left edge, the vise closed on the foot, and bores both cheeks in one pass, so the bores are in line.

What aicad checks (`making.route_ok`): the torch reaches every seam with the plates that are there at that step, and the
machining as in `examples/housing`. What it does not check: how far the welds pull the plates, the welds' strength
(`aicad help weld`), and how much the boring bar bends.

    uv run aicad build examples/bearing_stand/parts/bearing_stand.py --level heavy
"""
from aicad import Assembly, Box, Chamfer, Holes, N, Part, kN, mm
from aicad.kits import making

ER32 = ((50 * mm, 45 * mm), (63 * mm, 60 * mm))
FACE = making.mill("50mm face mill", d=50 * mm, flute=8 * mm, out=60 * mm, holder=ER32, force=900 * N, of="steel")
BAR = making.twist_drill("60mm boring head", d=60 * mm, flute=20 * mm, out=20 * mm,
                         holder=((50 * mm, 140 * mm), (80 * mm, 60 * mm)), force=300 * N)


class Foot(Part):
    """The base plate: its underside is machined after welding."""

    def build(self):
        self.plate = Box(240 * mm, 140 * mm, 20 * mm)


class Cheek(Part):
    """An upright plate welded to the foot, its bore cut after welding."""

    def build(self):
        self.plate = Box(20 * mm, 100 * mm, 120 * mm)
        self.bore = Holes(60 * mm, at=[(0 * mm, 20 * mm)]).through(self.plate.right)


class Rib(Part):
    """The plate that ties the cheeks. Its lower corners are cut back 25mm, so the torch gets into the corners where three plates meet."""

    def build(self):
        self.plate = Box(100 * mm, 12 * mm, 40 * mm)
        self.snipes = Chamfer(25 * mm, edges_between=(self.plate.bottom, self.plate.left))
        self.snipes_right = Chamfer(25 * mm, edges_between=(self.plate.bottom, self.plate.right))


class BearingStand(Assembly):
    """The foot, two cheeks and a rib, welded."""

    def build(self):
        self.foot = Foot()
        self.left = Cheek().at(-60 * mm, 0 * mm, 20 * mm)
        self.right = Cheek().at(60 * mm, 0 * mm, 20 * mm)
        self.rib = Rib().at(0 * mm, 0 * mm, 20 * mm)
        # after welding
        self.machined(self.foot.plate.bottom, allowance=3 * mm, varies=2 * mm)
        self.machined(self.left.bore, self.right.bore)

    def checks(self):
        yield from making.route_ok(self, route(self))


def seam(a, b):
    """A 6mm fillet weld where `a` meets `b`."""
    return making.fillet(a, b, leg=6 * mm)


def route(s):
    """How the stand `s` is made: its two weld steps, then its two setups."""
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
        making.as_welded(welding),
        making.setup("op10", up="-z", tools=FACE, gives=0.05 * mm,
                     hold=making.vise(foot.front, foot.back, rest=(left.top, right.top), width=200 * mm,
                                      grip=130 * mm, height=150 * mm, force=25 * kN, friction=0.2)),
        making.setup("op20", up="+x", tools=BAR,
                     hold=making.vise(foot.bottom, foot.top, rest=foot.left, width=120 * mm, grip=40 * mm,
                                      height=60 * mm, force=25 * kN, friction=0.2)),
        fine=1 * mm)


__main_part__ = BearingStand
