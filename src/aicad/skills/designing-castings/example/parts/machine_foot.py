"""A cast iron machine foot: a machine's corner stands on its round seat, and one M10 screw holds it to the floor.

Intake:
- purpose: carry a corner of a bench machine, 60mm off the floor (given);
- what it carries: about 500N straight down (assumed);
- plain or fancy: it should look like an old machine's foot (given);
- constraints: grey iron, a small foundry, a drill press and a mill (given).

Options considered:
1. a drafted cone on a round base, hollow from below (chosen): one wall, no core, and it draws straight out;
2. a box with pockets: the foundry can pour it, and it looks sawn.

The design for casting (designing-castings), rule by rule:
- pull +z; the mould parts at the base's underside, so the whole foot is in one half and the hollow is green sand
  standing up from the other;
- every wall leans 5deg, for the look as much as for the pattern;
- one wall, 8mm, all over: the hollow follows the outside;
- the edges are 4mm round (half the wall) and the root of the cone 8mm (the wall);
- machined: the base's underside and the seat, which stands 3mm proud; the screw's hole is drilled;
- the renders were looked at from above and from below: round, one wall, a crisp seat on a soft body."""
from aicad import Cylinder, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, check, deg, mm


class MachineFoot(Part):
    height: Length = 60 * mm
    base_r: Length = 45 * mm
    neck_r: Length = 28 * mm  # the cone's foot
    seat_r: Length = 16 * mm
    wall: Length = 8 * mm
    pull_direction = (0, 0, 1)

    def build(self):
        w, lean = self.wall, 5 * deg
        self.base = Extrude(Sketch.circle(self.base_r), w, taper=lean)
        self.cone = Extrude(Sketch.circle(self.neck_r).at(0 * mm, 0 * mm, w), self.height - w - 3 * mm, taper=lean)
        self.seat = Cylinder(self.seat_r, 3 * mm).at(0 * mm, 0 * mm, self.height - 3 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.hollow = Extrude(Sketch.circle(self.neck_r - w).on(self.under), self.height - 3 * mm - w, taper=lean, cut=True)
        self.root = Fillet(w, edges_between=(self.base.end, self.cone.side))
        self.rim = Fillet(w / 2, edges_of=self.base.end)
        self.shoulder = Fillet(w / 2, edges_between=(self.cone.end, self.cone.side))
        self.crown = Fillet(w / 2, edges_of=self.hollow.end)
        self.screw = Holes(11 * mm).through(self.seat.top)
        self.machined(self.base.start, self.seat)
        self.port("floor", self.base.start, load="up")
        self.port("machine", self.seat.top, load="down")

    def checks(self):
        yield check("the seat stands proud of the cone, so the cutter stops in air", self.seat_r < self.neck_r)
        yield check("the wall is at least twice grey iron's least (4mm, typical)", self.wall >= 8 * mm)


__main_part__ = MachineFoot
