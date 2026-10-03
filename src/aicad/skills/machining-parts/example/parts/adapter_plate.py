"""A machined aluminium adapter plate: it bolts down to a frame by two
counterbored M5 cap screws and carries a small gearbox on four M4 screws in
a locating pocket.

Intake:
- purpose: mount a gearbox with a 50 x 30mm foot on four M4 holes, 40 x 20mm
  apart, onto a frame drilled for two M5 screws 74mm apart (given);
- what it carries: the gearbox, about 1kg, sitting in the pocket (assumed);
- plain or fancy: plain, a functional machined part (given);
- constraints: 6061 aluminium, a small CNC mill, a 6mm end mill for the
  pocket (given); the M5 heads below the top face, so the plate sits flat
  under the frame's other parts (given).

Options considered:
1. milled from 10mm plate, every feature from the top: one setup (chosen);
2. bent from 3mm sheet with the holes punched: cheaper in numbers, but no
   locating pocket and no room for the M5 heads below the surface.

The design for machining (machining-parts), rule by rule:
- stock: 10mm 6061 plate, a stock thickness, so the thickness is not
  machined; the outline is profiled from it;
- one setup: the pocket, the counterbores and every hole open to the top,
  so the part is clamped once; nothing needs the underside;
- the pocket's vertical inside corners are 4mm round: 1.3 times the 6mm
  cutter's 3mm radius (typical), and more than a third of its 4mm depth; the
  floor's own corners stay sharp (a flat end mill leaves them so);
- the pocket is 4mm deep and 30mm wide, far under 4 times its width;
- the M4 holes are tapped through the 6mm floor: the tap drill is the
  screw's diameter less its pitch (3.3mm, ISO coarse), and 6mm of thread is
  1.5 times the screw's diameter, the least a tapped hole should have
  (typical); aicad has no threads, so the thread is named here and on the port;
- the M5 holes are counterbored for ISO 4762 cap screws, the heads 0.2mm
  below the top;
- the top's edges are broken with a 0.5mm chamfer;
- no fits: every size is at the shop's default, about ±0.1mm (typical);
  the pocket locates the gearbox's foot with 0.5mm a side, so it needs none."""
from aicad import (M4, M5, Bolt, Box, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm)


def rounded_rect(w, h, r):
    """A w x h rectangle about the origin, its corners r round: a pocket's
    outline, as the cutter leaves it."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class AdapterPlate(Part):
    length: Length = 90 * mm
    width: Length = 60 * mm
    stock: Length = 10 * mm  # a stock plate thickness: not machined
    pocket_l: Length = 51 * mm  # the gearbox's 50 x 30mm foot, 0.5mm clear a side
    pocket_w: Length = 31 * mm
    pocket_d: Length = 4 * mm
    cutter: Length = 6 * mm  # the end mill that cuts the pocket
    corner: Length = 4 * mm  # the pocket's inside corners: about 1.3 times the cutter's radius (typical)
    tapped_dx: Length = 40 * mm  # the gearbox's M4 holes
    tapped_dy: Length = 20 * mm
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    mount: Length = 74 * mm  # the frame's M5 holes, centre to centre
    tapped: Bolt = M4
    screw: Bolt = M5

    def build(self):
        self.plate = Extrude(rounded_rect(self.length, self.width, 5 * mm), self.stock)
        self.pocket = Extrude(rounded_rect(self.pocket_l, self.pocket_w, self.corner).on(self.plate.end),
                              self.pocket_d, cut=True)
        floor = self.pocket.end  # the pocket's floor, facing up
        corners = [(u, v) for u in (-self.tapped_dx / 2, self.tapped_dx / 2)
                   for v in (-self.tapped_dy / 2, self.tapped_dy / 2)]
        self.tapped_holes = Holes(self.tapped.d - self.pitch, at=corners).through(floor)  # the tap drill
        ends = [(-self.mount / 2, 0 * mm), (self.mount / 2, 0 * mm)]
        # a counterbore is two Holes at the same at=: the head's, then the clearance hole through
        self.counterbores = Holes(self.screw.head_d + 0.4 * mm, self.screw.head_h + 0.2 * mm, at=ends).through(
            self.plate.end)
        self.mount_holes = Holes(clearance(self.screw), at=ends).through(self.plate.end)
        self.edge_break = Chamfer(0.5 * mm, edges_of=self.plate.end)
        self.port("seat", floor, load="down")  # the gearbox sits on the pocket's floor
        self.port("gearbox", self.tapped_holes, hardware=self.tapped)  # M4 x 0.7, tapped through
        self.port("frame", self.mount_holes, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("pocket corners: at least 1.3 times the cutter's radius and a third of the depth (typical)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= self.pocket_d / 3)
        yield check("pocket no deeper than 4 times its width (typical)", self.pocket_d <= 4 * self.pocket_w)
        yield check("the tapped holes get at least 1.5 times the screw's diameter of thread (typical)",
                    self.stock - self.pocket_d >= 1.5 * self.tapped.d)
        yield check("the M5 heads sit below the top, over at least 3mm of plate",
                    self.stock - (self.screw.head_h + 0.2 * mm) >= 3 * mm)
        yield check("the thickness is a stock plate size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.stock == t * mm for t in (6, 8, 10, 12, 15, 20)))


__main_part__ = AdapterPlate
