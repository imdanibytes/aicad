"""A cover plate for one ordinary US toggle light switch: a flat printed plate
with a toggle slot and two screw holes, screwed over the switch's yoke with
the two screws from the old plate.

Intake:
- purpose: cover the switch's wall box and yoke, leave the toggle lever
  through the slot (given: "a cover plate for an ordinary single light
  switch", "the standard toggle kind", US house);
- what it carries: nothing but its own weight; the only load is the two
  screws pulling it onto the wall, and a finger brushing it (assumed);
- plain or fancy: plain, a flat plate with a small bevel on its front edge,
  no rim, no logo (assumed: "ordinary");
- size: the US standard single-gang "standard" plate, 2.75 x 4.5 in
  (69.85 x 114.3mm) (assumed: NEMA WD 6 / the usual retail size; the user
  gave no size); the screw holes 3.281in (83.3mm) apart, centred on the
  plate, one above and one below the slot (assumed: the standard yoke's
  mounting-screw spacing, the same as on the old plate); the toggle slot
  about 0.41 x 0.94 in (10.4 x 24mm) (assumed: the usual toggle opening);
  the plate 4mm thick (assumed: stiff enough to bridge the screw pull,
  thicker than a retail plate's ~2.5mm skin because there is no moulded
  rim to stiffen it);
- screws: the old plate's two #6-32 screws, 3.5mm (given: "the two screws
  from the old plate"; assumed #6-32, the standard switch-plate screw, pan
  or round head about 6.9mm across, its head a little beveled; neither
  is in the catalog, so it is a custom Bolt and its holes come from
  clearance() of it);
- fitting: the yoke's face is flush with the wall around the box, so the
  plate's back is dead flat against the wall (assumed: a switch is set
  flush); the wall is flat and painted drywall (assumed);
- process / material / colour: FDM, PETG (given process and material), white
  (given; a filament colour, not modelled).

Bill of materials (bought in, not modelled): the switch, its wall box, the
two #6-32 screws.

Options considered:
- A, a flat plate with each screw seated in a 45deg countersink (chosen);
- B, a flat plate with each screw in a flat-bottomed counterbore
  (parts/switch_plate_counterbore.py), compared with `aicad compare`;
- C, a plate with a moulded rim standing off the wall (the retail plastic
  design): rejected, a rim round the back would hold the plate away from
  the wall and the user wants it flat against it.
Why A: a counterbore at the bed face puts a flat 7.6mm roof over the screw
seat (a bridge that droops, and a ledge that makes a stress corner right at
the hole); a countersink prints without support at 45deg, and its sloping
seat spreads a pan head's pull into the plate instead of loading a sharp
inside corner. This is the conventional switch plate's screw seat too.
`aicad compare parts/switch_plate.py --option "counterbore
parts/switch_plate_counterbore.py"`: same size (69.85 x 114.3 x 4mm), A
38.9949g against B 38.9292g (a difference of 0.07g, no reason to choose
either on weight), both 8/8 checks; the difference is the lint column: A
has none, B has the flat-roof potential-overhang x2 allowed on its seat
(a 7.5mm bridge), and one more hole feature in place of one more chamfer.

Orientation: front face (the one the room sees) on the bed, z = 0, the back
(the wall side) up at z = thickness. Reason: the bed's face is the
smoothest, the front is the one that must look good, and the plate is a flat
slab, so no support. The screw load (pull through the thickness, onto the
wall) runs through every layer's plane edge-on, but the plate is not
bending, only compressed against the wall, so the layers do not matter; the
perimeters round each hole carry the screw (a screw's head pressing on a
45deg seat compresses the plastic). The front face's edge has a 0.5mm
chamfer against the first layer's flare; the back face (up) is plain, so the
back sits dead flat on the wall. The hole's countersink is 45deg, at the
overhang limit, so it needs no support.

Not cracking when tightened: (1) a 4mm slab, 2.4mm of it under each screw's
seat, more than the 2mm a screw load wants; (2) the screw seat is a cone, a
head bearing on a slope, not a flat ledge with an inside corner; (3) the
holes are clearance holes (the screw never bites the plastic) a little loose
along the plate's length, so a screw cannot be forced sideways; (4) the slot
corners and the plate's outer corners are rounded, so there is no sharp
inside corner for a crack to start at; (5) the holes are 13mm from
the plate's end and 27mm from the slot's end; (6) PETG, tougher than PLA.
"""
from aicad import (
    Bolt,
    Chamfer,
    Extrude,
    Holes,
    Length,
    Part,
    Sketch,
    build,
    check,
    gap,
    clearance,
    inch,
    min_wall,
    mm,
)

# #6-32 machine screw, the standard switch-plate screw (ASME B18.6.3):
# major diameter 0.138in; clearance hole 0.1495in (No. 25 drill, close fit),
# 0.1590in (No. 21, free fit) from the Machinery's Handbook; a pan head
# ~0.27in across. Neither is in the catalog, so a custom Bolt.
SCREW_6_32 = Bolt(
    name="#6-32",
    d=0.138 * inch,
    head_d=6.9 * mm,  # pan head, typical (the old screw's own head is not known)
    head_h=2.4 * mm,
    nut_af=11.1 * mm,
    nut_h=2.4 * mm,
    clearances={"close": 3.8 * mm, "normal": 4.0 * mm, "loose": 4.3 * mm},
)

# the US single-gang standard plate and yoke, in inches as drawn
PLATE_W = 2.75 * inch  # typical: the usual retail "standard" plate
PLATE_H = 4.5 * inch  # typical
YOKE_SCREWS = 3.281 * inch  # typical: the standard device yoke's mounting-hole spacing
TOGGLE_W = 0.41 * inch  # typical toggle opening width (the lever is 0.4in thick or so)
TOGGLE_H = 0.94 * inch  # typical toggle opening height (the lever's travel)


class SwitchPlate(Part):
    process = "fdm"
    material = "petg"
    width: Length = PLATE_W
    height: Length = PLATE_H
    thick: Length = 4 * mm
    corner: Length = 3 * mm  # the plate's outside corners (typical)
    slot_w: Length = TOGGLE_W
    slot_h: Length = TOGGLE_H
    slot_corner: Length = 1.5 * mm  # the slot's rounded corners; also what a crack would start from
    spacing: Length = YOKE_SCREWS
    bevel: Length = 0.5 * mm  # the bed face's chamfer (elephant's foot) and the front's bevel
    seat_gap: Length = 0.3 * mm  # the countersink's mouth wider than the screw head, per side
    screw: Bolt = SCREW_6_32

    def build(self):
        x, y, r = self.width / 2, self.height / 2, self.corner
        self.body = Extrude(
            Sketch.path(start=(-x, -y))
            .line_to((x, -y)).fillet(r)
            .line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r)
            .close(fillet=r),
            self.thick)
        sx, sy, sr = self.slot_w / 2, self.slot_h / 2, self.slot_corner
        self.opening = Extrude(
            Sketch.path(start=(-sx, -sy))
            .line_to((sx, -sy)).fillet(sr)
            .line_to((sx, sy)).fillet(sr)
            .line_to((-sx, sy)).fillet(sr)
            .close(fillet=sr).on(self.body.end),
            self.thick, cut=True)
        # the front face is the bed face: bevel its outside edge and the slot's edge
        self.edge = Chamfer(self.bevel, edges_of=self.body.start)
        # the old plate's screws, one above and one below the slot, on the plate's centre line
        self.screw_holes = Holes(clearance(self.screw), at=[
            (0 * mm, self.spacing / 2), (0 * mm, -self.spacing / 2)]).through(self.body.start)
        self.make_seats()
        # the back is flat on the wall, the front faces the room
        self.port("wall", self.body.end, load="-z")  # the wall holds the plate: pushes into the back face, -z
        self.port("fixings", self.screw_holes, hardware=self.screw)

    def make_seats(self):
        """Countersink each hole's mouth on the front: a 45deg cone, the head's seat."""
        mouth = self.screw.head_d + 2 * self.seat_gap
        self.seat = Chamfer((mouth - clearance(self.screw)) / 2,
                            edges_between=(self.body.start, self.screw_holes.wall))

    def seat_depth(self):
        """How deep the head's seat goes from the front: the 45deg cone's depth."""
        return (self.screw.head_d + 2 * self.seat_gap - clearance(self.screw)) / 2

    def screw_holes_to_slot(self):
        return self.spacing / 2 - self.slot_h / 2 - clearance(self.screw) / 2

    def checks(self):
        yield min_wall()
        yield check("the screw holes sit on the yoke's 3.281in spacing, measured from the model's hole faces to the slot",
                    abs(2 * (self.screw_holes_to_slot() + self.slot_h / 2 + clearance(self.screw) / 2)
                        - 3.281 * inch) < 0.01 * mm)
        yield check("2mm or more of plate under each screw's seat (a screw load, typical)",
                    self.thick - self.seat_depth() >= 2 * mm)
        yield gap(self.screw_holes.wall, self.opening.side, at_least=8 * mm)  # web between hole and slot (typical, against cracking)
        yield gap(self.screw_holes.wall, self.body.side, at_least=12 * mm)  # edge distance to the plate's end (typical, against cracking)
        yield check("the slot's corners are rounded 1mm or more (typical, against cracking)",
                    self.slot_corner >= 1 * mm)
        yield check("the screw head fits its countersink with 0.2mm or more a side",
                    self.seat_gap >= 0.2 * mm)
        yield check("the plate is 3.5mm or thicker (typical, so it spans the pull without cracking)",
                    self.thick >= 3.5 * mm)


if __name__ == "__main__":
    print(build(SwitchPlate()))
