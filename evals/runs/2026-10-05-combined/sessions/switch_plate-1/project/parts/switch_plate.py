"""A cover plate for one US toggle light switch: a shallow printed tray, its
face screwed to the switch with the two screws from the old plate, its rim
standing on the wall.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover a single ordinary toggle switch in a US house, leaving only
  the toggle through the plate (given);
- what it carries: nothing but itself; the only load is the two screws
  clamping it against the wall (assumed: no one leans on a switch plate);
- plain or fancy: plain, white (given: white; the filament's colour, not
  modelled), so no decoration;
- sits flat against the wall (given): the rim's end is one flat ring on the
  wall, and the recess behind the face clears the switch's yoke and the
  ears' screw heads;
- does not crack when tightened (given): a 3mm face under each screw head
  (2mm is the typical minimum where a screw load goes through), every inside
  corner filleted (1mm and over), the toggle opening's corners rounded, a
  4.1mm clearance hole (`clearance()` of the #6-32) that never grips the
  screw, a 1.05mm ring of face under the screw head's edge, and the plate
  printed with its layers parallel to the face, so the clamping force is
  compression across the layers and tension only along them, never a peel;
- process and material: FDM, PETG (given: the user's brief); white PETG;
  0.4mm nozzle (assumed);
- fixings: the two screws from the old plate (given): #6-32 wall-plate
  screws, assumed 1/2in long (assumed: the usual size, to be checked
  against the old ones);
- size: a standard single-gang plate, 2.75in x 4.5in (assumed: "ordinary",
  the standard size, not the mid-size or jumbo plates).

Standard values used (typical, from NEMA WD 6 / common wall-plate drawings,
quoted from memory, no source file in aicad for them; measure the old plate
before a long print run): plate 2.75in x 4.5in; screws 3.281in (83.3mm)
apart, centred on the plate; toggle opening about 0.406in x 0.936in; switch
yoke 1.31in x 4.19in; wall plate screw #6-32 (0.138in, 3.5mm). The standard
says nothing about a printed plate's thickness, rim or fillets: those are
the designer's (assumed).

Options considered:
1. a flat slab, 3mm thick, a toggle opening and two holes, its whole back
   against the wall (`variants/flat_plate.py`);
2. a shallow tray: a 3mm face with a 2.4mm rim round its edge, the back
   hollowed 3mm deep inside the rim (this file).
Chosen: 2. `aicad compare parts/switch_plate.py --option "flat
variants/flat_plate.py"` gives the numbers: the tray is 6mm tall against the
slab's 3mm and weighs 32.6g against 29.3g, 3.3g more (the rim and the
recess's fillet), both 69.85 x 114.3mm. The extra 3.3g buys the wall contact:
a switch's yoke ears and screw heads stand a millimetre or two above the
wall, so the flat slab would rest on them and rock, with a gap at its edges;
the tray's recess lets the rim land on the wall, and the rim stiffens the
face, so tightening the screws does not bend the face (the slab has no rim to
take the clamping load away from the screws).

Orientation: printed face down, the print direction -z in the model's axes
(`[fdm] print_direction = [0, 0, -1]`). The face is the large flat face (about
70 x 114mm) on the bed, so the visible side is the smooth one, and the rim
stands up from it with no overhang and no support: the recess is open at the
top of the print, its ceiling the top of the face's own layers, so there is
no bridge. A 0.4mm chamfer round the face's edges hides the first layer's
flare. The screws' clamping force goes through the face and the rim: the face
bends in its own plane (along its layers) between the rim and the screws,
never peeling a layer, so `load-across-layers` on the seat is allowed
narrowly (see the allow() below), not by turning the plate.

Bill of materials:
- 2 x #6-32 wall-plate screws, 1/2in (the old plate's), pan or oval head
  about 7mm across (assumed), into the switch yoke's tapped holes;
- the switch (a toggle switch, 1.31in x 4.19in yoke): bought in, not
  modelled.

Margins (named for `aicad test --strict`): the face is 3mm against the 2mm
typical minimum, the recess 3mm against 2mm, the old screws 12.7mm against the
8mm needed (face + recess + 2mm), and the head's bearing ring 1.05mm against
1mm, because each is a limit the maker should not have to measure: a printed
plate that cracks is the user's complaint, and a 10% change in a length param
is not what breaks it. The head's ring depends on the screw's own sizes, not
on a length param, so no 10% change of one moves it.

Departures from a skill's convention, and why: the working-to-a-standard
skill wants every standard dimension named with its source; the plate's
sizes are from memory of NEMA WD 6 (marked typical above), because aicad's
reference has no wall-plate table. designing-for-fdm's `bed-chamfer` item
asks for a chamfer round the bed face; here it is on the face's edges too,
the toggle opening's and the screw holes' (a lead-in for the screw head's
seat)."""
from aicad import Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, inch, min_wall, mm

# the standard's sizes (typical; see the docstring)
PLATE_W = 2.75 * inch  # a standard single-gang plate, across (assumed: the usual size)
PLATE_H = 4.5 * inch  # and tall
SCREW_PITCH = 3.281 * inch  # the plate screws' centre to centre, up the plate (typical, NEMA WD 6)
TOGGLE_W = 0.406 * inch  # the toggle's opening, across (typical)
TOGGLE_H = 0.936 * inch  # and tall (typical)
YOKE_H = 4.19 * inch  # the switch's yoke, ears included, tall (typical): the recess clears it
YOKE_W = 1.31 * inch  # and wide (typical)
SCREW_LEN = 0.5 * inch  # the old plate's screws (assumed: 1/2in)

# #6-32 (0.138in = 3.5mm), a wall-plate screw; head about 7mm across (typical, assumed)
SCREW_6_32 = Bolt(name="#6-32", d=3.5 * mm, head_d=7.0 * mm, head_h=2.3 * mm, nut_af=8.7 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.6 * mm, "normal": 3.8 * mm, "loose": 4.0 * mm})


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    process = "fdm"
    material = "petg"
    width: Length = PLATE_W
    height: Length = PLATE_H
    face: Length = 3 * mm  # the face's thickness: 2mm or more where a screw load goes through (typical)
    rim: Length = 2.4 * mm  # the rim's width, six lines of 0.4mm
    depth: Length = 3 * mm  # the recess behind the face: clears the yoke's ears and screw heads (assumed)
    corner: Length = 4 * mm  # the plate's outside corner radius (assumed)
    fillet: Length = 1 * mm  # the recess's inside corners and the toggle opening's corners (typical, 1mm or more)
    pitch: Length = SCREW_PITCH
    toggle_w: Length = TOGGLE_W
    toggle_h: Length = TOGGLE_H
    edge: Length = 0.4 * mm  # the bed chamfer
    screw: Bolt = SCREW_6_32
    screw_len: Length = SCREW_LEN  # the old plate's screws (assumed 1/2in): must pass the plate and the yoke's strap

    def build(self):
        total = self.face + self.depth
        # the body: the whole plate, wall at z = 0, face at z = total (its top, the bed face when printed)
        self.body = Extrude(rounded(self.width, self.height, self.corner), total)
        # the recess: cut up into the back from the wall, leaving the rim and the face
        self.recess = Extrude(
            rounded(self.width - 2 * self.rim, self.height - 2 * self.rim, self.corner - self.rim)
            .on(self.body.start), self.depth, cut=True)
        # the recess's inside edge, floor to wall: a fillet where the clamping load turns the corner (typical, 1mm+)
        self.recess_round = Fillet(self.fillet, edges_between=(self.recess.end, self.recess.side))
        # the toggle's opening: through the face, its corners rounded
        self.toggle = Extrude(rounded(self.toggle_w, self.toggle_h, self.fillet).on(self.body.end), None, cut=True)
        # the two screw holes, from the face: the old plate's screws, up the plate
        self.screws = Holes(clearance(self.screw), at=[(0 * mm, -self.pitch / 2), (0 * mm, self.pitch / 2)]).through(
            self.body.end)
        # the bed edge, last, round the face's outline, the toggle opening and the holes, against the first layer's flare
        self.bed_edge = Chamfer(self.edge, edges_of=self.body.end)
        # the load: the screw heads press the face toward the wall; the wall holds the rim up
        self.port("seat", self.body.end, load="down")
        self.port("wall", self.body.start, load="up")
        self.port("fixings", self.screws, hardware=self.screw)
        # the heads press the face toward the wall, which is away from the bed (-z, the build direction); the lint
        # reads that as pulling layers apart, but the face's layers lie in its plane, the wall's reaction comes back
        # through the rim, and the face bends in-plane between them: tension along the layers, compression across
        self.allow("load-across-layers", on=self.seat, reason="the screw heads clamp the face toward the wall: the "
                   "face's layers lie in its plane and it bends in-plane between the screws and the rim, so the "
                   "clamping force is compression across the layers and tension along them")

    def checks(self):
        yield min_wall()
        yield check("the face is 2mm or more where a screw load goes through it (typical)", self.face >= 2 * mm)
        yield check("the recess clears the switch yoke, 1.31in x 4.19in, by 1mm or more a side (typical)",
                    self.width - 2 * self.rim >= YOKE_W + 2 * mm and self.height - 2 * self.rim >= YOKE_H + 2 * mm)
        yield check("the recess is deeper than the yoke's ears and screw heads, 2mm or more (assumed)",
                    self.depth >= 2 * mm)
        yield check("the head bears on 1mm or more of face all round its hole, past the bed chamfer "
                    "(the head's radius less the hole's)",
                    (self.screw.head_d - clearance(self.screw)) / 2 - self.edge >= 1 * mm)
        yield check("the old 1/2in screws (assumed) pass the plate's depth and the yoke's strap with 2mm to spare",
                    self.screw_len >= self.face + self.depth + 2 * mm)
        yield check("the toggle opening's corners are rounded 1mm or more: no crack starts in a sharp corner (typical)",
                    self.fillet >= 1 * mm)


__main_part__ = SwitchPlate
