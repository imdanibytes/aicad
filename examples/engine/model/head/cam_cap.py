"""A camshaft bearing cap: aluminium (EN AC-42100 T6), cast, its body grown from what it must do (`Grow`, grown bodies
spec §7 proof 2) rather than drawn as a box. Two M6 bolts into the saddle under it. Its own axes: the joint face at z
0 on the cam's axis, the cap above it, the bore along x. A front cap (`nose` over 0) runs on through the head's front
wall: its nose fills the wall's slot over the shaft to the cam cover's face (`rise` over the cap), holding the bore's
top half where the shaft passes out to its pulley, so the shaft lifts out with the caps off. The nose is drawn as it
was (a block in the wall's slot, machined all over); only the cap's body over its saddle is grown.

The brief, in the cap's cross-section (the plane x = -width/2, u along y, v along z; the body swept `width` along x):

- **space**: the box the cap has always had over its saddle, y -22..22 by z 0..20 (`SADDLE_HALF`, `CAP_H`): the
  saddle's width, the bolts' heads seated at z 20 (their 35mm length is fixed by it).
- **keep**: each bolt's column, y 12.5..22 over the full height: the M6 clearance hole (6.6mm, 3.3 radius) at y 17.5
  with the saddle's own 1.2mm to its outside and as much to the finished bore, the head's seat over it and the joint face under it. Kept rigid by the
  layout.
- **avoid**: the journal's bore, Ø26 (`JOURNAL_D`), drawn 0.5mm under on its radius: the body is grown round it and
  the bore cut to size after (line bored with the head, H7), so the bore keeps its own role and fit.
- **loads**: the valve springs' load through the cam at full lift, pushing the shaft up into the cap along the valves'
  axes (17.6deg off the bore's, `VALVE_ANGLE`, leaning out to the cap's side: one case leaning each way, since the one
  cap is used on both shafts), as its part square to the joint (784N, a bearing's cosine over the cap's half) and
  its part along it (250N, on the bore 30deg over the joint, `_loads`). The spring (`model/valvetrain/dims.py` `SPRING`: 24.9N/mm, 44mm free, installed at
  36mm) at the intake's full lift, 8.5mm at the valve (`INTAKE_CURVE`'s 8.7mm lobe less the 0.2mm lash, the larger
  of the two cams'), pushes 411N; a cylinder's two valves of a side lift together, 822N, all of it on one cap
  (conservative, as the main caps take the whole rod load on one main: a cap between two cylinders shares each's with
  its neighbour). Static: the followers' inertia is not added (it unloads the cam at the nose, where the spring is
  strongest, and loads it on the flanks at lower lift); the margin covers it.
- **supports**: one-sided contacts (`Grow.contact`): each bolt's head down on its seat (axial only: a clearance hole
  takes no shear), the joint face up under each column's two edges; and across, the joint's friction under the bolts'
  clamp (`Grow.guided(at, "v")` at the face's outer edges, holding along it: two M6 at their preload, about 8kN each at 0.15, hold
  2.4kN, against the springs' 250N across).
- **margin**: 3 on the alloy's 0.2% proof stress (190MPa, EN 1706 S T6 minimum: the built-in `aluminium_a356`), the
  engine's practice for its strength checks (`model/bottom_end.py`: the rods' buckling at 3).
- **form**: "soft", a modern casting.

Drawn from the parting plane at x -width/2 (`pull_direction` +x, the grown sides drafted by [cast] draft). As cast
everywhere but where it meets something: the columns' faces (the joint face and the bolt seats, drawn square) and the bore, line
bored with the head; the nose's faces against the wall's slot and under the cover's gasket."""
import math

from aicad import (
    M6,
    Box,
    Datum,
    Extrude,
    Holes,
    Length,
    N,
    Part,
    Sketch,
    hole,
    mm,
)
from aicad.kits.grown import Grow
from model.dims import VALVE_ANGLE
from model.head.dims import CAP_BOLT_DY, CAP_H, SADDLE_HALF
from model.valvetrain.dims import (
    INTAKE_CURVE,
    INTAKE_LASH,
    JOURNAL_D,
    JOURNAL_FIT,
    SPRING,
    SPRING_INSTALLED,
)

BORE_STOCK = 0.5     # the brief's bore under the finished one: the line bore cuts it to size after (its fit)
COLUMN_IN = JOURNAL_D / 2 - BORE_STOCK  # the bolt column's inside (y), at the brief's bore: once bored, 1.2mm to the
#                                         M6 clearance hole, as outside
MARGIN = 3           # the engine's strength margin (`model/bottom_end.py`: the rods' buckling at 3)
LIFT = INTAKE_CURVE.lift_max.value - INTAKE_LASH                      # 8.5mm at the valve
VALVES = 2           # a cylinder's two valves of a side, on one lobe pair, lift together
CAM_LOAD = VALVES * SPRING.force((SPRING_INSTALLED - LIFT) * mm).value  # N, 822


def _loads(r: float, lean: int) -> list:
    """The cam's push on the cap leaning `lean` (+1 toward +y, -1 -y): along the valves' axis up, as its part
    square to the joint (a bearing's cosine over the cap's half of the bore) and its part along the joint (a force on
    the bore 30deg over the joint on the side it leans to, where the cap's half of the bore meets it; the saddle's
    half takes the rest of that side)."""
    a = math.radians(VALVE_ANGLE)
    up, across = CAM_LOAD * math.cos(a), CAM_LOAD * math.sin(a)
    at = (lean * r * math.cos(math.radians(30)) * mm, r * math.sin(math.radians(30)) * mm)
    return [Grow.bearing((0 * mm, 0 * mm), r * mm, up * N, toward="+v"), Grow.force(at, (lean * across * N, 0 * N))]


class CamCap(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)  # the pattern draws out along the cam's axis: the profile is the cap's section
    width: Length = 18 * mm
    nose: Length = 0 * mm  # how far it runs on ahead (-x) of its saddle, through the front wall
    rise: Length = 0 * mm  # how far its nose stands over the cap's top (up to the cam cover's face)

    def build(self):
        r = JOURNAL_D / 2
        half, height = SADDLE_HALF, CAP_H
        column = half - COLUMN_IN
        self.plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Grow(
            self.plane, thickness=self.width,
            space=Sketch.rect(2 * half * mm, height * mm).at(0 * mm, height / 2 * mm),
            keep=[Grow.boss((s * (COLUMN_IN + column / 2) * mm, height / 2 * mm), Sketch.rect(column * mm, height * mm))
                  for s in (1, -1)],
            avoid=[Sketch.circle((r - BORE_STOCK) * mm)],
            loads=[_loads(r, lean) for lean in (1, -1)],
            supports=[*(Grow.contact((s * CAP_BOLT_DY * mm, height * mm), "-v") for s in (1, -1)),
                      *(Grow.contact((s * y * mm, 0 * mm), "+v") for s in (1, -1) for y in (COLUMN_IN, half)),
                      *(Grow.guided((s * half * mm, 0 * mm), "v") for s in (1, -1))],
            form="soft", margin=MARGIN)
        if self.nose.value > 0:
            self.front = Box(self.nose, 2 * SADDLE_HALF * mm, CAP_H * mm + self.rise).at(
                -(self.width + self.nose) / 2, 0 * mm, 0 * mm)
        self.bore_at = Datum.frame(at=(self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(r * mm).on(self.bore_at), self.width + self.nose, cut=True)
        self.fit(self.bore, JOURNAL_FIT[1])
        self.seat_at = Datum.frame(at=(0 * mm, 0 * mm, height * mm), normal="+z")
        self.bolts = Holes(hole.clearance(M6), depth=height * mm,
                           at=[(0 * mm, CAP_BOLT_DY * mm), (0 * mm, -CAP_BOLT_DY * mm)]).through(self.seat_at)
        faces = [self.body.keep[0], self.body.keep[1], self.bore]  # the columns' faces (joint, seats) and the bore
        if self.nose.value > 0:  # the nose's faces against the wall's slot and under the cover's gasket
            faces += [self.front.top, self.front.bottom, self.front.side["-u"], self.front.side["+u"],
                      self.front.side["+v"], self.front.side["-v"]]
        self.machined(*faces)
