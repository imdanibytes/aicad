"""A machined aluminium adapter plate: it bolts down to a frame by two
counterbored M5 cap screws and carries a small gearbox on four M4 screws,
its foot sitting in a shallow recess.

Intake:
- purpose: mount a gearbox with a 50 x 30mm foot, its corners 5mm round, on
  four M4 holes 40 x 20mm apart, onto a frame drilled for two M5 screws 74mm
  apart (given);
- what it carries: the gearbox, about 1kg, sitting in the recess (assumed);
- plain or fancy: plain, a functional machined part (given);
- constraints: 6061 aluminium, a small CNC mill, a 6mm end mill for the
  recess (given); the M5 heads below the top face, so the plate sits flat
  under the frame's other parts (given).

Options considered:
1. milled from 10mm plate, every feature from the top: one setup (chosen);
2. bent from 3mm sheet with the holes punched: cheaper in numbers, but no
   recess and no room for the M5 heads below the surface.

The design for machining (machining-parts), rule by rule:
- stock: 10mm 6061 plate, a stock thickness, so the thickness is not
  machined; the outline is profiled from it;
- one setup, and how it is held: the plate's underside (the stock's own
  face) sits on parallels in a vice and is the datum for every depth; the
  vice grips the stock's long sides before the outline is profiled (or the
  outline is left on tabs); the recess, the counterbores and every hole open
  to the top, so nothing needs the underside;
- the recess's vertical inside corners are 4mm round: 1.3 times the 6mm
  cutter's 3mm radius (typical), and more than a third of its 4mm depth; the
  foot's own corners are 5mm round (given), no tighter than the recess's, so
  the foot seats without dog-bones; the floor's own corners stay sharp (a
  flat end mill leaves them so);
- the recess is 4mm deep and 31mm wide, far under 4 times its width;
- the M4 holes are tapped through the 6mm floor: the tap drill is the
  screw's diameter less its pitch (3.3mm, ISO coarse), and 6mm of thread is
  1.5 times the screw's diameter, within the 1.5 to 2 times that aluminium
  wants (typical); each entry is chamfered 0.5mm so the tap starts square
  and the first thread does not burr; the thread stays cosmetic on a machined
  part (hole.tapped), so it is named here and on the port;
- the M5 holes are counterbored for ISO 4762 cap screws to DIN 974-1's 10mm
  (typical shop value), 0.4mm deeper than the head, over 4.6mm of plate;
- the top's edges are broken with a 0.5mm chamfer;
- no fits: every size is at the shop's default, about +-0.1mm (typical).
  The recess is a clearance recess, not a locating pocket: it clears the
  foot by 0.5mm a side, and the four M4 screws locate the gearbox."""
from aicad import (M4, M5, Bolt, Chamfer, Extrude, Holes, Length, Part, SignedLength, Sketch, check, clearance, min_wall, mm)


def rounded_rect(w, h, r):
    """A w x h rectangle about the origin, its corners r round: a recess's
    outline, as the cutter leaves it."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class AdapterPlate(Part):
    length: Length = 90 * mm
    width: Length = 60 * mm
    stock: Length = 10 * mm  # a stock plate thickness: not machined
    foot_l: Length = 50 * mm  # the gearbox's foot (given)
    foot_w: Length = 30 * mm
    foot_corner: Length = 5 * mm  # the foot's corner radius (given)
    clear: SignedLength = 0.5 * mm  # the recess clears the foot by this much a side
    recess_d: Length = 4 * mm
    cutter: Length = 6 * mm  # the end mill that cuts the recess
    corner: Length = 4 * mm  # the recess's inside corners: about 1.3 times the cutter's radius (typical)
    tapped_dx: Length = 40 * mm  # the gearbox's M4 holes
    tapped_dy: Length = 20 * mm
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    mount: Length = 74 * mm  # the frame's M5 holes, centre to centre
    cbore_d: Length = 10 * mm  # DIN 974-1's counterbore for an ISO 4762 M5 cap screw (typical shop value)
    tapped: Bolt = M4
    screw: Bolt = M5

    def build(self):
        self.plate = Extrude(rounded_rect(self.length, self.width, 5 * mm), self.stock)
        self.recess = Extrude(rounded_rect(self.foot_l + 2 * self.clear, self.foot_w + 2 * self.clear, self.corner)
                              .on(self.plate.end), self.recess_d, cut=True)
        floor = self.recess.end  # the recess's floor, facing up
        corners = [(u, v) for u in (-self.tapped_dx / 2, self.tapped_dx / 2)
                   for v in (-self.tapped_dy / 2, self.tapped_dy / 2)]
        self.tapped_holes = Holes(self.tapped.d - self.pitch, at=corners).through(floor)  # the tap drill
        self.tap_entry = Chamfer(0.5 * mm, edges_between=(floor, self.tapped_holes.wall))
        ends = [(-self.mount / 2, 0 * mm), (self.mount / 2, 0 * mm)]
        # a counterbore is two Holes at the same at=: the head's, then the clearance hole through
        self.counterbores = Holes(self.cbore_d, self.screw.head_h + 0.4 * mm, at=ends).through(self.plate.end)
        self.mount_holes = Holes(clearance(self.screw), at=ends).through(self.plate.end)
        self.edge_break = Chamfer(0.5 * mm, edges_of=self.plate.end)
        self.port("seat", floor, load="down")  # the gearbox sits on the recess's floor
        self.port("gearbox", self.tapped_holes, hardware=self.tapped)  # M4 x 0.7, tapped through
        self.port("frame", self.mount_holes, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("recess corners: at least 1.3 times the cutter's radius and a third of the depth (typical)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= self.recess_d / 3)
        yield check("the foot seats without dog-bones: its corners no tighter than the recess's",
                    self.foot_corner >= self.corner)
        yield check("recess no deeper than 4 times its width (typical)",
                    self.recess_d <= 4 * (self.foot_w + 2 * self.clear))
        yield check("the tapped holes get 1.5 to 2 times the screw's diameter of thread (aluminium, typical)",
                    1.5 * self.tapped.d <= self.stock - self.recess_d <= 2 * self.tapped.d)
        yield check("the counterbores take the M5 heads below the top, over at least 3mm of plate",
                    self.cbore_d > self.screw.head_d and self.stock - (self.screw.head_h + 0.4 * mm) >= 3 * mm)
        yield check("the thickness is a stock plate size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.stock == t * mm for t in (6, 8, 10, 12, 15, 20)))


__main_part__ = AdapterPlate
