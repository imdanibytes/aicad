"""A cover plate for one US toggle light switch: a flat printed plate with a
toggle slot and two screw holes, screwed on with the two screws from the old
plate.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the switch's yoke and the cut-out in the wall round a single
  standard toggle switch in a US house (given);
- what it carries: nothing but its own weight; the two screws clamp it to the
  switch's yoke, a light clamping load that must not crack the plate (given:
  "not crack when I tighten it");
- plain or fancy: plain, a flat plate with a small rounded edge (assumed);
- sits flat against the wall: the back is one flat face, nothing stands
  proud of it (given);
- process and material: FDM, PETG (given by the project); printed in white,
  so a white filament, no paint (given);
- size: the standard single-gang "standard" plate, 4.5in x 2.75in (114.3 x
  69.85mm), 3mm thick, corners rounded 4mm (assumed: NEMA WD 6 standard size;
  the thickness is mine, a bought plate is about 2.5mm);
- the toggle's opening: 0.413in x 0.945in (10.5 x 24mm), the usual toggle
  slot, corners rounded 1.5mm so the opening does not start a crack
  (assumed);
- the screws: two #6-32 plate screws, 3.281in (83.34mm) apart, either side of
  the slot, on the plate's centre line (given: "the two screws from the old
  plate"; spacing assumed from the standard yoke: 3.281in = 83.34mm centre to
  centre); #6-32 is 0.138in (3.5mm), a pan head about 7.5mm across and 2.5mm
  high (assumed); the screw holes are loose clearance holes (4.4mm) so the
  screws find the yoke's tapped holes without bending the plate;
- fixings: two screws, as in the bill of materials below (given).

Bill of materials (bought in, not modelled as parts):
- 2 x #6-32 pan-head plate screws, the old plate's, about 1/2in long into the
  switch yoke's tapped ears.

Options considered:
1. a flat plate, 3mm, with plain loose through holes: the screw's pan head
   bears on the plate's flat front face in a ring round the hole, through
   the plate's full 3mm;
2. a flat plate with a shallow counterbore (a recess) round each hole, to
   centre the head: it leaves only 2mm of plastic under the head, and the
   recess's floor is a flat face whose lint (load-across-layers) misfires
   on the screw's own hole, so it needs an allow(); built in
   `options/recessed.py`;
3. a thicker plate (4mm) with plain holes: stiffer, but it stands further
   off the wall, and the hole's edge is loaded the same way.
`aicad compare` of the three: option 2 and 1 weigh 29.02g and 29.14g (the
recess removes 0.12g), option 3 38.90g (a third more plastic); only option 2
raises a lint (one allowed warning), and its 2mm under the head is the weaker
section where the screw's clamp bears: so it is no help against cracking.
Chosen: 1, the conventional plate: the least plastic, no lint, and the full
3mm under the head.

Why it does not crack: it prints flat on its back, so the plate's layers run
parallel to the wall, the screw's clamping force is a compression across the
layers (strong), and any bending of the plate is along the layers (strong);
the screw sits in a loose hole, so it is not wedged or bent; a hole's edge is 13mm
from the plate's end and 27mm from the slot (measured); every inside corner is
rounded (the slot's 1.5mm, the outline's 4mm); PETG is tough, not brittle like
PLA; the plate is 3mm, over the 2mm where a screw load goes through.

Orientation: printed on its back face, the face that sits on the wall, on the
bed (z = 0): it is the flat, large face, no feature reaches below it, there
is no overhang (the counterbores open upward, the slot is a straight cut),
and the front face, the one seen, is the last layer. The bed face's edges
have a 0.4mm chamfer against the first layer's flare, so the plate sits flat
against the wall; the front's edge is rounded 1mm (an edge facing up may be).
The screws' heads press down on the front face: a column of plastic in
compression, through to the bed, which is why the load is on the front face
(`seat`) and not on the back: the wall's reaction on the back, `up`, would
read as a pull across the layers, when it is the same compression.

Pieces: one Part, the plate (fdm, PETG). Its front, `seat`, is the face the
screws' heads press on (`load="down"`, in its own axes, toward the wall);
`fixings` is the hole pattern for the screws, which the catalog lacks
(#6-32), so the Bolt is declared here. `hole_wall`, `slot_wall` and `end` are
unloaded ports, there so gap() can measure a hole's edge to the slot and to
the plate's end.

Departures from a skill's convention: mounting-and-bracing states a wall
object's load "up" on the face against the wall; here the load is stated on
the front face the screws press on ("down"), the same clamp seen from the
other side, because the lint reads the back's "up" as a pull across the
layers. No standard's dimensions are modelled beyond the plate's outline and
the screw spacing, taken from the common US plate (NEMA WD 6)."""
from aicad import Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, gap, min_wall, mm

# #6-32 (0.138in = 3.5mm), a pan head about 7.5mm across, 2.5mm high: the old plate's screw
SCREW6 = Bolt(name="#6-32", d=3.5 * mm, head_d=7.5 * mm, head_h=2.5 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
              clearances={"close": 3.8 * mm, "normal": 4.1 * mm, "loose": 4.4 * mm})


def rounded(width, height, r):
    """A width x height rectangle about the origin, corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    process = "fdm"
    material = "petg"
    width: Length = 69.85 * mm  # 2.75in, across
    height: Length = 114.3 * mm  # 4.5in, up the wall
    thickness: Length = 3 * mm
    corner: Length = 4 * mm  # the outline's corner radius
    edge: Length = 1 * mm  # the front edge's round
    slot_w: Length = 10.5 * mm  # the toggle's opening, across
    slot_h: Length = 24 * mm  # and up the wall
    slot_r: Length = 1.5 * mm  # the opening's corner radius
    spacing: Length = 83.34 * mm  # 3.281in, screw to screw (the yoke's ears)
    screw: Bolt = SCREW6
    bed_chamfer: Length = 0.4 * mm  # the back's edges, against elephant's foot

    def build(self):
        # the plate: z = 0 is its back, on the bed and on the wall; its front is the top, +z
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.thickness)
        self.round = Fillet(self.edge, edges_of=self.body.end)
        # the toggle's opening, through the plate, on the centre
        self.slot = Extrude(rounded(self.slot_w, self.slot_h, self.slot_r).on(self.body.end), self.thickness, cut=True)
        # the screws: a loose clearance hole each, through the plate; the front's frame is n +z, u +x, v +y at
        # the plate's centre
        self.screw_holes = Holes(clearance(self.screw, "loose"), at=[
            (0 * mm, -self.spacing / 2), (0 * mm, self.spacing / 2)]).through(self.body.end)
        # the bed face's edges, chamfered against the first layer's flare
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        # the screw heads clamp the plate: each presses down (-z, toward the bed and the wall) on the front face
        self.port("seat", self.body.end, load="down")
        self.port("fixings", self.screw_holes, hardware=self.screw)
        # faces named for the gap() checks below: the holes' wall, the slot's wall, the plate's end
        self.port("hole_wall", self.screw_holes.wall)
        self.port("slot_wall", self.slot.side)
        self.port("end", self.body.side[2])  # the +y end, up the wall

    def checks(self):
        hole = clearance(self.screw, "loose")
        yield min_wall()
        yield check("the plate is the 4.5in x 2.75in standard single-gang size (the wall box's)",
                    abs(self.height - 114.3 * mm) < 0.1 * mm and abs(self.width - 69.85 * mm) < 0.1 * mm)
        yield check("the screws are 3.281in apart (the yoke's ears)", abs(self.spacing - 83.34 * mm) < 0.1 * mm)
        yield check("2mm or more of plate under a screw head, where its load goes through (typical)",
                    self.thickness >= 2 * mm)
        yield check("the head overlaps the hole's edge by 1.25mm or more all round, so it seats",
                    (self.screw.head_d - hole) / 2 >= 1.25 * mm)
        yield check("the loose hole is 1mm or more bigger than the screw, so the plate takes no bending",
                    hole >= self.screw.d + 1 * mm)
        yield gap(self.hole_wall, self.end, at_least=1.5 * hole)  # a hole's edge to the plate's end, measured
        yield gap(self.hole_wall, self.slot_wall, at_least=2 * hole)  # a hole's edge to the toggle slot, measured
        yield check("the slot's corners are rounded 1mm or more, so it starts no crack (typical)",
                    self.slot_r >= 1 * mm)
        yield check("the bed chamfer is 0.4 to 0.5mm (typical)", 0.4 * mm <= self.bed_chamfer <= 0.5 * mm)


__main_part__ = SwitchPlate
