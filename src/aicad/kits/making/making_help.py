"""`aicad help making`: the kit's page."""

TEXT = """making: whether a part can really be made (from aicad.kits import making)

The design states how it is made: what it starts from, each setup, its tools with their holders, and what holds the
part. aicad carries that out on the part's body and checks it. G-code for a route: aicad help toolpath.

    def checks(self):
        yield from making.route_ok(self, making.route(
            making.as_formed(),
            making.setup("op10", up="-z", tools=(FACE,), makes=self.base.bottom, gives=0.05*mm,
                         hold=making.vise(self.base.front, self.base.back, rest=self.barrel.end, width=150*mm,
                                          grip=84*mm, height=100*mm, force=20*kN, friction=0.2)),
            making.setup("op20", up="+z", tools=(FACE, BORE, DRILL), hold=making.straps(...))))

What it starts from
  making.as_formed()                      cast, forged, bent or printed: what its later steps take off still on it
  making.as_welded(making.welding(...))   an assembly's parts welded, what the assembly's own steps take off still on it
  making.block(3*mm, below=10*mm)         a sawn block, that much past the part
The later steps are said where the part is: self.machined(self.base.bottom, allowance=3*mm, varies=1*mm), `varies`
being how far the first process may leave the face from nominal (aicad help Part.machined).

Tools (d, flute, out: how far it stands from its holder; holder: its steps from there up; force: the most it pushes)
  making.mill(...)  corner=: its end's radius    making.twist_drill(...)  a drill, reamer or boring head of its size
  making.tap(...)   making.chamfer_mill(...)  angle=: its whole cone's, 90deg for a 45deg edge; tip=: its end's width

What holds it: making.vise(fixed, moving, rest=, ...), making.straps(point, ..., rest=, away=, ...),
  making.bolted(point, ..., rest=, washer=, seat=, ...): a screw through a hole it has by then, its outside left free (a gear).

Welding: making.welding(making.torch("MIG torch"), making.weld_step("cheeks", adds=(...), seams=(
  making.fillet(self.left.plate.right, self.foot.plate.top, leg=6*mm), ...)), ...), in order.

What is checked
  <step> can be welded     the torch gets to each seam past the parts there by then; every part ends up joined
  every face is made       each face is cut by some setup's tool, with shank and holder clear of the part, the stock
                           still standing and the clamps; inside corners against the cutter's radius; each hole by a
                           drill of its size (then its tap) or a mill. From a block, a plain round hole through the part
                           counts however it was modelled; on a formed blank only Holes are drilled
  <setup> holds the part   the clamps balance `safety` (2) x the cut's force, any way it points, by friction; warns
                           (rough-datum) of a later setup placed by a face never cut
  <setup> is stiff enough  (heavy) with gives=: the part as it stands then and the tool move apart by no more

How far to trust it
- fine= (0.5mm) is the spacing it is read at. Tools are read a little fat as obstacles and a little thin as cutters, so
  what passes does not collide by the reading's error. What it can't decide is never passed in silence: it is
  `route-unread`, or a failure that says "too close to tell".
- Material may be left within slack= (4 x fine) of a wall without being seen, corners apart.
- Halving fine= takes about eight times as long.

Not read: turning, five-axis moves (a tool comes straight down in each setup), chatter, tool wear and finish, chips,
springback of the part when the clamps let go, stress let out by the cut, weld distortion (varies= is yours to give),
the welds' own strength, a swan-neck torch (read as straight), and a finishing pass apart from its roughing."""


def making_text() -> str:
    return TEXT
