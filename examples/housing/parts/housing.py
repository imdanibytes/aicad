"""A 160 x 120 x 90mm bearing housing, sand cast in A356 aluminium and machined in three setups: aicad's example of a
route, the setups, tools and clamps a part is made with.

Intake:
- Purpose: carry one shaft's bearing in a Ø62mm seat, bolted down through its base, with a cover or a sensor on its
  flat end (assumed).
- Process: sand cast, then milled, drilled and tapped on a three-axis machine (assumed).
- Casting: 3mm of stock on every machined face, which the foundry holds to 1mm either way (assumed). The bores and
  holes are cast solid.
- Limit: no cut may push the part or the tool more than 0.05mm, in every setup (assumed: half of a 0.1mm tolerance).

Options considered:
1. The pad stands 18mm back from the base's end. The face mill then has to stop level with the root's rounding, and
   aicad can't tell whether it cuts the pad's last edge.
2. The pad runs out flush with the base's end, so one pass of the face mill cuts both. Chosen.
3. A 16mm end mill for the bore. It reaches, but bends more than the limit; the 25mm one does not.

How it is made (`ROUTE`):
- op10 stands it upside down in a vise and faces the base. It rests on a raw face, which is all there is at the start.
- op20 stands it on that machined base under two straps, and cuts the top, the bore, the seat, the base's left edge
  and the bolt holes in one setup, so they are true to each other and to the base.
- op30 stands it on the machined left edge, the vise closed on the base and the top, and cuts and taps the right end.

What aicad checks (`making.route_ok`): the tools and their holders reach every machined face and hole clear of the
part and the clamps, nothing the drawing keeps is cut, the clamps hold against the worst cut, and the part and tool
give less than the limit. What it does not check: chatter, heat, the clamps' marks, how flat the part springs back
when it is let go, and the tolerance from one setup to the next. The cutting forces are typed in, not worked out from
the feed.

    uv run aicad build examples/housing/parts/housing.py --level heavy
"""
from aicad import Box, Cylinder, Draft, Fillet, Holes, M8, N, Part, deg, hole, kN, mm
from aicad.kits import making

ER32 = ((50 * mm, 45 * mm), (63 * mm, 60 * mm))  # a collet nut, then the holder's flange
SLIM = ((28 * mm, 60 * mm), (50 * mm, 60 * mm))  # a slim ER16 extension

FACE = making.mill("40mm face mill", d=40 * mm, flute=12 * mm, out=50 * mm, holder=ER32, force=500 * N, of="steel")
BORE = making.mill("25mm end mill", d=25 * mm, flute=45 * mm, out=95 * mm, holder=ER32, force=500 * N)
BOLT_DRILL = making.twist_drill("11mm drill", d=11 * mm, flute=95 * mm, out=100 * mm, holder=SLIM, force=900 * N)
TAP_DRILL = making.twist_drill("6.8mm drill", d=6.8 * mm, flute=60 * mm, out=70 * mm, holder=SLIM, force=500 * N)
TAP = making.tap("M8 tap", d=8 * mm, flute=20 * mm, out=60 * mm, holder=SLIM, force=100 * N)


class Housing(Part):
    """The casting with its machined faces marked: a base, a barrel round the bore, and a pad to the right end."""

    def build(self):
        self.base = Box(160 * mm, 120 * mm, 14 * mm)
        self.barrel = Cylinder(42 * mm, 76 * mm).on(self.base.top)
        self.pad = Box(68 * mm, 40 * mm, 76 * mm).at(46 * mm, 0 * mm, 14 * mm)
        self.taper = Draft([self.base.front, self.base.back, self.barrel.side, self.pad.front,
                            self.pad.back], 1 * deg, neutral=self.base.top)
        self.root = Fillet(4 * mm, edges_of=self.base.top)
        self.neck = Fillet(3 * mm, edges_between=(self.pad.front, self.barrel.side))
        self.neck_back = Fillet(3 * mm, edges_between=(self.pad.back, self.barrel.side))
        self.bore = Holes(52 * mm, 70 * mm).through(self.barrel.end)
        self.seat = Holes(62 * mm, 20 * mm).through(self.barrel.end)
        self.shaft = Holes(30 * mm).through(self.base.bottom)
        self.bolts = Holes(11 * mm, at=[(66 * mm, 46 * mm), (-66 * mm, 46 * mm), (66 * mm, -46 * mm),
                                        (-66 * mm, -46 * mm)]).through(self.base.top)
        self.taps = Holes(hole.tapped(M8, thread_length=12 * mm), 16 * mm,
                          at=[(13 * mm, 5 * mm), (-13 * mm, 5 * mm), (13 * mm, -25 * mm), (-13 * mm, -25 * mm)],
                          ).through(self.pad.right)
        self.machined(self.base.bottom, self.base.left, self.barrel.end, self.base.right, self.pad.right,
                      allowance=3 * mm, varies=1 * mm)
        self.allow("cast-inside-corner", on=self.root, reason="only where the root's rounding runs out into the rim's, at "
                   "four points: the pattern shop blends them by hand")

    def checks(self):
        yield from making.route_ok(self, ROUTE(self))


def ROUTE(h):
    """How the housing `h` is made: its casting, then the three setups in order."""
    return making.route(
        making.as_formed(),
        making.setup("op10", up="-z", tools=FACE, makes=h.base.bottom, gives=0.05 * mm,
                     hold=making.vise(h.base.front, h.base.back, rest=h.barrel.end, width=150 * mm, grip=84 * mm,
                                      height=100 * mm, force=20 * kN, friction=0.2)),
        making.setup("op20", up="+z", tools=(FACE, BORE, BOLT_DRILL), gives=0.05 * mm,
                     makes=(h.barrel.end, h.bore, h.seat, h.shaft, h.bolts, h.base.left),
                     hold=making.straps((0 * mm, 54 * mm, 14 * mm), (0 * mm, -54 * mm, 14 * mm), rest=h.base.bottom,
                                        away=("+y", "-y"), force=15 * kN, friction=0.2, raised=25 * mm)),
        making.setup("op30", up="+x", tools=(FACE, TAP_DRILL, TAP), gives=0.05 * mm, makes=(h.base.right, h.pad.right, h.taps),
                     hold=making.vise(h.base.bottom, h.barrel.end, rest=h.base.left, width=120 * mm, grip=60 * mm,
                                      height=80 * mm, force=15 * kN, friction=0.2)),
    )


__main_part__ = Housing
