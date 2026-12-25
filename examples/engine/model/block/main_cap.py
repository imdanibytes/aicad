"""A main bearing cap: grey iron (EN-GJL-250), sand cast, its body grown from what it must do (`Grow`, grown bodies
spec §7 proof 1) rather than drawn as a box. Held by two M10 bolts into the bulkhead, registered sideways in the
bulkhead's slot. In the engine's axes about its own middle: the joint face at z 0, the cap below it, the crank's axis
along x.

The brief, in the cap's cross-section (the plane x = -width/2, u along y, v along z; the body swept `width` along x):

- **space**: the box in the block's register slot, y -48..48 by z -50..0 (`CAP_SEAT_Y`, `CAP_H`): the slot's sides
  at y +-48, the bolts' heads seated at z -50 (their 70mm length is fixed by it); the rear cap's in spot faces
  `spot` (`CAP_SPOT`, 2mm) up into it, its heads clear of the sump's rear flange under it. 50 deep, not the box cap's 40: the
  plane-stress read (`grown_ok`, spec §5c) found the cap bending under the bore, which the frame read did not see; 40
  left 13mm under the bore, where even a solid cap reached a margin of 2.1.
- **keep**: each bolt's column, y 28.5..48 over the full depth: the M10 clearance hole (5.5 radius) with a 4mm wall
  inside it, the hex head's seat under it, the register side outside it and the joint face over it. Kept rigid by the
  layout (grown bodies spec §4), so the column is one interface, not a structure to be grown.
- **avoid**: the main bore, Ø54 (`MAIN_BORE`), drawn 1mm under on its radius: the body is grown round it and the
  bore then cut to size after (line bored), so the bore keeps its own role. No ring is kept round it: a keep is rigid
  to the layout, and a half ring joined to both columns would carry the whole load at no cost (one rigid keep from
  bolt to bolt) and grow nothing; the lower shell's seat is what the members leave round the bore.
- **loads**: the peak main bearing load on the cap, down: the whole peak gas force, 33.9kN (`PEAK_GAS_FORCE`, 7MPa on
  the 78.5mm bore) on one main, spread as a bearing's cosine over the lower half. That is the engine's own practice
  (`model/bottom_end.py`: the mains' `PlainBearing` and the cap bolts' clamp both put the whole rod load on one main,
  conservative: a middle main shares it with its neighbour, and the rods' inertia at the top of the exhaust stroke
  pulls the crank up into the block, not the cap).
- **supports**: one-sided contacts (`Grow.contact`), each pushing the cap only the way it can: each bolt's head up
  under its seat (axial only: a clearance hole takes no shear), each register side in from the slot's wall, and the
  joint face down at each column's two edges (the bolts' preload holds it closed, `bottom_end.py`'s clamp check), so
  each column is clamped as a beam's built-in end.
- **margin**: 3 on grey iron's 0.1% proof stress (165MPa in tension, 3.36 times that in compression: EN 1561), the
  engine's practice for its strength checks (the rods' buckling at 3 on the peak gas force).
- **form**: "soft", a modern casting: the members drawn as strips, the inside corners closed to the [cast] fillet.
- **section**: flanged, the cast process's default (grown bodies spec §5d): the outline's rims at the full 20mm, the
  columns solid, a drafted pocket in each face down to a centred web, its floor filleted at the [cast] fillet. The
  sizer picked a web 8mm and rims 4mm (the [cast] min_wall): 433g, against 467g drawn flat (the same brief; the 26mm
  end caps a web 12mm, 563g against 603g). The box
  cap it replaced (40 deep, 333g with its holes) reads a margin of 2.1 under the same plane-stress read, under 3; a
  solid box at the margin would be about 43.5 deep (render results `grown-bodies/v3/results.md`).

What grows: an arch of struts in compression from the bore's lower half down and out to the columns' feet, the
iron's strength in compression used, the thrust taken by the register sides; the bottom middle left open.

Drawn from the parting plane at x -width/2 (`pull_direction` +x: the pattern draws out along the crank's axis, the
grown sides drafted by [cast] draft). As cast everywhere but where it meets something: the columns' faces (the joint
face, the register sides and the bolt seats, drawn square: undrafted) and the bore, line bored with the block."""
from aicad import M10, Datum, Extrude, Holes, Length, N, Part, Sketch, hole, mm
from aicad.kits.grown import Grow
from model.block.dims import CAP_BOLT_Y, CAP_H, CAP_SEAT_Y
from model.dims import BORE_FIT, GRADES, MAIN_BORE, PEAK_GAS_FORCE

COLUMN_IN = 28.5     # the bolt column's inside (y): the M10 clearance hole's 5.5 radius and a 4mm wall in from the bolt
BORE_STOCK = 1.0     # the brief's bore under the finished one: the line bore cuts it to size after (the bore's role)
MARGIN = 3           # the engine's strength margin (`model/bottom_end.py`: the rods' buckling at 3)
SPOT_D = 19.0        # the bolt heads' spot faces: an M10 hex head's 17.8 across corners, inside the register side


class MainCap(Part):
    process = "cast"
    material = "grey_iron"
    pull_direction = (1, 0, 0)  # the pattern draws out along the crank's axis: the profile is the cap's section
    width: Length = 20 * mm
    spot: Length = 0 * mm  # each bolt's spot face up into the foot (the rear cap's, over the sump's rear flange)

    def build(self):
        r = MAIN_BORE / 2
        seat, depth = CAP_SEAT_Y, CAP_H
        column = seat - COLUMN_IN
        self.plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Grow(
            self.plane, thickness=self.width,
            space=Sketch.rect(2 * seat * mm, depth * mm).at(0 * mm, -depth / 2 * mm),
            keep=[Grow.boss(((COLUMN_IN + column / 2) * mm, -depth / 2 * mm), Sketch.rect(column * mm, depth * mm)),
                  Grow.boss((-(COLUMN_IN + column / 2) * mm, -depth / 2 * mm), Sketch.rect(column * mm, depth * mm))],
            avoid=[Sketch.circle((r - BORE_STOCK) * mm)],
            loads=[Grow.bearing((0 * mm, 0 * mm), r * mm, PEAK_GAS_FORCE * N, toward="-v")],
            supports=[*(Grow.contact((s * CAP_BOLT_Y * mm, -depth * mm), "+v") for s in (1, -1)),
                      *(Grow.contact((s * seat * mm, -depth / 2 * mm), "-u" if s > 0 else "+u") for s in (1, -1)),
                      *(Grow.contact((s * y * mm, 0 * mm), "-v") for s in (1, -1) for y in (COLUMN_IN, seat))],
            form="soft", margin=MARGIN)
        self.bore_at = Datum.frame(at=(self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(r * mm).on(self.bore_at), self.width, cut=True)
        bolts_at = [(0 * mm, CAP_BOLT_Y * mm), (0 * mm, -CAP_BOLT_Y * mm)]
        spot = self.spot.value
        if spot > 0:  # each bolt's spot face up into the column's foot; the bolt's hole from its floor
            self.foot_at = Datum.frame(at=(0 * mm, 0 * mm, -depth * mm), normal="-z")
            self.spots = Holes(SPOT_D * mm, depth=spot * mm, at=bolts_at).through(self.foot_at)
            self.machined(self.spots)
        self.fit(self.bore, BORE_FIT, grades=GRADES)  # line bored with the block's saddles
        self.seat_at = Datum.frame(at=(0 * mm, 0 * mm, -(depth - spot) * mm), normal="-z")
        self.bolts = Holes(hole.clearance(M10), depth=(depth - spot) * mm, at=bolts_at).through(self.seat_at)
        # the columns' faces (the joint, the register sides, the bolt seats) and the bore
        self.machined(self.body.keep[0], self.body.keep[1], self.bore)
