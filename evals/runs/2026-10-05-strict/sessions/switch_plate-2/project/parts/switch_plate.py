"""A cover plate for one US single-gang toggle switch, printed in PETG.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the switch's device and the wall box round it, leaving only the
  toggle showing; a standard single toggle switch in a US house (given);
- what it carries: nothing but its own weight and the clamp of two screws; the
  force that matters is the screws' tightening, pulling the plate to the wall
  (assumed: the plate is never leant on);
- plain or fancy: plain, a flat plate, no rim (assumed: "ordinary", "standard");
- fixings: the two screws from the old plate, into the switch's mounting strap
  (given); a US wall-plate screw is a 6-32 machine screw, a pan or round head
  about 6.4mm across and 2.4mm high (assumed, typical);
- process, material: FDM, PETG (given), white (given: a filament colour, not
  modelled); a 0.4mm nozzle, the project's [fdm] settings (assumed);
- sits flat against the wall (given): the back is one flat face and the plate
  is stiff enough not to cup; it will not rock on the wall box;
- does not crack when the screws are tightened (given): see below;
- sizes: the plate is the "standard" single-gang size, 2.75in x 4.5in (assumed:
  the usual size at a US hardware store; "midsize" and "jumbo" are bigger), the
  long side up the wall; the screws are 3.281in (3-9/32in) apart, centre to
  centre, up and down the plate's long axis, the spacing of every US switch and
  outlet strap (assumed: NEMA WD 6, typical); the toggle's opening is 0.406in x
  0.935in (assumed, typical of the standard toggle plate; the toggle itself is
  about 0.31in x 0.55in, so the opening already has room all round and gets no
  extra printer clearance).
  The figures above are the designer's knowledge of the common US plate; they
  were not read from the standard's document, so they are marked typical, and
  the user should hold the old plate against the print.

Bill of materials: 2 x 6-32 pan-head screws (the old plate's, given), one
single-gang toggle switch (the user's, in the wall). The screws are modelled as
their holes (a custom Bolt and clearance(), fitting-parts).

Options considered:
1. a flat 4mm slab, each screw in a flat-floored counterbore (chosen): the head
   presses on a flat shelf straight down into 2.2mm of plastic, in compression;
   the plate prints back down, so the counterbore opens upward and needs no
   support;
2. the same slab with a countersink under each head (a cone, the way a flat-head
   screw sits): modelled in options/countersunk.py and compared (`aicad compare
   parts/switch_plate.py --option "countersunk options/countersunk.py"`). A cone
   wedges: tightening pushes the plastic outward round the hole, a hoop stress
   that splits a printed plate along its layers; it also leaves a knife edge
   of plastic at the cone's rim, and a pan head does not seat in it;
3. a thin shell (2mm) with a raised rim and ribs, as a moulded plate has: it
   saves plastic but needs a Shell and ribs, prints with more perimeters than
   walls, and a 2mm skin has no margin under a screw (2mm wherever a screw load
   goes through, designing-for-fdm). Not modelled: a solid slab at this size is
   a few grams more and stiffer against cupping.
Compare (`out/compare/compare.md`): both 69.85 x 114.3 x 4mm; option 1 weighs
38.98g, option 2 39.05g (the cone leaves more than the flat shelf); both pass
5/5 checks; option 2 raises a load-across-layers warning on its sloped seat (the
load runs along the cone, within 45deg of the layers), option 1 none. The
differences: one Chamfer more in 2, one Holes more in 1.
Chosen: 1.

Orientation (designing-for-fdm): the back face, the one against the wall, lies
on the bed. Why: it is the face that must be flat (the plate must sit flat on
the wall), and the bed gives the flattest face; the counterbores open upward, so
no hole roof is a bridge; nothing reaches below the back. The screws' clamp runs
through the thickness (along z) as compression, down onto the plate's back; the
layers lie flat in the plate, along its face, where it is stiff. The plate does
not bend in use. It can warp as it cools (a big flat PETG plate lifts at the
corners): its corners are rounded (3mm), the bed face has a 0.4mm chamfer, and a
brim is the user's slicer setting; the plate is 4mm, not thicker, so it cools
evenly. The 0.4mm bed chamfer is round the back's outline only (not the hole and
opening edges: the wall-side edge of a screw hole under a head is a place the
head's load must pass, and a chamfer there leaves too little column under the
shelf, which load-across-layers reads); the back stays flat against the wall
except for a 0.4mm bevel at its outer edge, so elephant's foot does not leave a
lip that rocks the plate.

Not cracking (the loads decide the shape): the screw heads press down on a flat
shelf with 2.2mm of PETG beneath it (over the 2mm rule where a screw goes
through), each screw is 15.5mm from the plate's end (more than twice the
counterbore's width), and nothing inside the plate is a sharp inside corner on
the load path except the counterbore's own floor, which stays square on purpose
(a fillet there would shrink the shelf the head bears on).

Departures from a skill's convention: designing-for-fdm's corners item asks for
a fillet of 1mm or more on inside corners on the load path: the opening's four
corners are 1.5mm; the counterbore floor's corner is square, for the reason
above. working-to-a-standard has no table for a US switch plate: the numbers are
typical, marked as such."""
from aicad import (
    Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, inch, min_wall, mm,
)

# A 6-32 machine screw (ASME B18.6.3), the wall plate's screw: major diameter 0.138in; #6 clearance holes run
# 3.8 to 4.4mm (ASME B18.2.8, the clearance table); a pan head is typically 0.25in across (6.4mm), 0.1in (2.4mm)
# high. All typical: the old screw sets the truth.
SCREW_6_32 = Bolt(name="6-32", d=3.5 * mm, head_d=6.4 * mm, head_h=2.4 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.8 * mm, "normal": 4.1 * mm, "loose": 4.4 * mm})
STRAP_SPACING = 3.281 * inch  # the screw holes of a US switch's strap, centre to centre (NEMA WD 6; typical)
PLATE_W = 2.75 * inch  # a standard single-gang plate (typical)
PLATE_H = 4.5 * inch
TOGGLE_W = 0.406 * inch  # the toggle's opening in a standard plate (typical)
TOGGLE_H = 0.935 * inch
LEVER_W = 0.31 * inch  # the toggle lever itself, about (typical)
LEVER_H = 0.55 * inch
BOX_W = 2.25 * inch  # the widest wall cut-out a single-gang box needs (a 2-1/4 x 4 in cut, typical): the plate must
BOX_H = 4.0 * inch  # cover it with a margin all round


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = PLATE_W
    height: Length = PLATE_H  # up the wall
    thick: Length = 4 * mm  # the slab: 2.2mm stays under the screw heads (assumed)
    corner: Length = 3 * mm  # the plate's corners (assumed)
    spacing: Length = STRAP_SPACING
    toggle_w: Length = TOGGLE_W
    toggle_h: Length = TOGGLE_H
    toggle_corner: Length = 1.5 * mm  # the opening's inside corners: a stress relief, over the 1mm rule
    head_gap: Length = 0.4 * mm  # the counterbore's radial clearance round the screw's head (typical)
    seat: Length = 1.8 * mm  # the counterbore's depth: the head stands 0.6mm proud, the driver reaches it
    bed_chamfer: Length = 0.4 * mm  # round the bed face, against elephant's foot
    screw: Bolt = SCREW_6_32

    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.thick)
        self.opening = Extrude(rounded(self.toggle_w, self.toggle_h, self.toggle_corner).on(self.body.end),
                               self.thick, cut=True)
        pos = [(0 * mm, -self.spacing / 2), (0 * mm, self.spacing / 2)]  # on the front face: u +x, v +y
        self.screws = Holes(clearance(self.screw), at=pos).through(self.body.end)
        self.seats = self.seat_cut(pos)  # after the holes, so each shelf is the ring round its hole
        self.bed_edge = Chamfer(self.bed_chamfer, edges_between=(self.body.start, self.body.side))  # the back's outline
        # the screw heads press down on the shelf (-z, toward the bed): a column of plastic in compression to the wall
        self.port("head_seat", self.seat_face(), load="down")
        self.port("fixings", self.screws, hardware=self.screw)

    def seat_cut(self, pos):
        """The flat shelf each screw head presses on: a counterbore from the front face."""
        return Holes(self.screw.head_d + 2 * self.head_gap, depth=self.seat, at=pos).through(self.body.end)

    def seat_face(self):
        """The face the screw heads press on."""
        return self.seats.bottom

    def checks(self):
        yield min_wall()
        yield check("2mm or more of plastic under a screw head (designing-for-fdm, typical)",
                    self.thick - self.seat >= 2 * mm)
        yield check("the plate covers a 2-1/4 x 4in wall cut-out by 6mm or more all round (typical)",
                    (self.width - BOX_W) / 2 >= 6 * mm and (self.height - BOX_H) / 2 >= 6 * mm)
        yield check("a screw's centre is at least twice its counterbore's width from the plate's end, so the "
                    "edge does not split (edge distance 2d, typical)",
                    (self.height - self.spacing) / 2 >= 2 * (self.screw.head_d + 2 * self.head_gap))
        yield check("the opening leaves 1mm or more each side of a 0.31 x 0.55in toggle (typical)",
                    (self.toggle_w - LEVER_W) / 2 >= 1 * mm and (self.toggle_h - LEVER_H) / 2 >= 1 * mm)


__main_part__ = SwitchPlate
