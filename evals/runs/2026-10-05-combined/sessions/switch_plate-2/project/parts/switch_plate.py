"""A cover plate for one US toggle light switch, screwed to the switch with its
two plate screws.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the wall box and the switch's yoke of an ordinary single
  light switch in a US house, the standard toggle kind (given);
- what it carries: nothing but its own weight; a finger bumps the toggle, which
  stands through the opening (assumed); the only load is the two screws
  clamping it to the switch's yoke, held off the wall by the wall (assumed);
- plain or fancy: plain, a flat plate with a small edge chamfer (assumed);
- sizes: the plate is the standard single-gang toggle plate, 2.75in x 4.5in
  (69.85 x 114.3mm), assumed (the usual size when someone says "ordinary");
  the toggle opening 0.406in x 0.920in (10.3 x 23.4mm; NEMA WD 6, the figure
  on commercial plates), assumed; the two screws 3.281in (83.3mm) apart, one
  above and one below the opening, centred on it (the US device-box spacing,
  assumed); the screws are the old plate's: #6-32, 3.5mm major diameter, pan
  head about 6.9mm across, 2.5mm high (given: "the two screws from the old
  plate"; the head figures assumed);
- process and material: FDM, PETG (given), white (given; colour is the
  filament, aicad does not model it), 0.4mm nozzle (assumed);
- fixing: the two #6-32 plate screws into the switch yoke's threaded ears
  (given); the wall is flat and the yoke's face is level with it (assumed);
- sits flat on the wall: the back face is one flat face on the print bed, so
  it prints flat to the wall (given);
- does not crack when tightened (given): see "Cracking" below.

Sources of the bought-in sizes: aicad's catalog has no US switch plate, no
switch and no #6-32 screw (`aicad catalog "light switch"`, `"#6-32"`: no
match), so the plate, opening and screw figures above are the common US
figures (NEMA WD 6 for the device and opening, 6-32 for the screw), written
from memory and not checked against a datasheet here: a test print on the
real switch is still due.

Bill of materials (bought in; not part of the model):
- 2 x #6-32 pan-head plate screws, the old plate's (given).

Options considered:
1. a flat solid plate, 3.5mm thick, with a shallow counterbore round each screw
   head: one piece, printed on its back, the layers lie in the plate's plane;
2. a hollow-back plate, a 1.5mm face on a 5mm deep, 4mm wide rim like a
   moulded commercial plate (`options/switch_plate_rimmed.py`, a subclass,
   kept out of parts/): `aicad compare parts/switch_plate.py --option "rimmed
   options/switch_plate_rimmed.py"` gives 34.1g and 3.5mm thick for option 1
   against 23.5g and 6.5mm for option 2, and option 2 alone warns
   potential-overhang (its pocket's roof, 90deg from vertical, a 62 x 106mm
   bridge from a bed-face print) and load-across-layers on the screw seat
   ("0% of its face has material under it": the clamp goes through a 1.5mm
   unsupported face, a thin bridge that cracks when tightened).
Chosen: 1: the user's "not crack when I tighten it" and "sit flat" are both
met by a solid plate whose clamp load is a column of plastic down to the bed
(the lint finds 100% under the head: no head_seat warning); option 2 saves
11g but prints a big bridge and clamps through a thin face.

Cracking: the screw's clamp force goes through the plate's thickness, which is
compression, across the layers (the strong direction of a printed part in
compression); the risk is the plate bending when one screw is tighter than the
other, and a stress riser at the hole. So: the plate is 3.5mm thick, 2.3mm
under each head (the 2mm screw-load wall of designing-for-fdm); the screw hole
is the clearance hole (4.1mm), so the screw does not wedge in the plastic; the
counterbore has a flat floor the head's full underside bears on, so the
force spreads over a ring, not a point; the plate's corners and the opening's
corners are rounded (stress concentrators); each counterbore is 11.7mm from the plate's
edge (measured), each hole 13.4mm.

Orientation: printed on its back, the face that lies against the wall is on
the bed, flat and large, so the plate is as flat as the printer's bed and sits
flat on the wall; the front faces up, the counterbores open upward (no
overhang, no bridge) and the opening is a straight cut. The plate is modelled
as used and as printed, z up out of the wall.

Departures from a skill's convention, and why: designing-for-fdm and
mounting-and-bracing ask for a printed part under load to lie so the load runs
along the layers (a part on its side); a flat plate cannot, so it lies on its
back and the clamp load runs through the layers in compression, allowed on the
`wall` port alone with that reason (load-across-layers reads the direction of a
load, not that it is a clamp). The bed face's edge has the 0.4mm chamfer the
skill asks for; it is small enough that the plate still sits flat on the wall.

Review (reviewing-a-design), the objections and their answers: the switch's
yoke ears may stand proud of the wall, so the plate rocks (assumed flush; a
shim or a 0.5mm relief would be a next step, not modelled: no switch part);
the old screws' length is not known (the plate under a head is 2.3mm, no
more than the old plate's, so they reach the yoke thread as before; checked
by gap(seats.bottom, plate.start) 2 to 3mm); the screw's far end is the
yoke's threaded ear, nothing of this plate in its path (the plate is 3.5mm,
the hole through it clear); a tightened screw cannot split the plate: 2.3mm
under the head, 11.7mm of plate between the counterbore and the edge; the
plate comes off by backing out the two screws."""
from aicad import (
    Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, gap, inch, min_wall, mm,
)

# #6-32 plate screw (the old plate's): major diameter 0.138in; the clearance
# figures are a normal fit for it, #6 free fit 0.1495in = 3.8mm before the
# printer's allowance
SCREW = Bolt(name="#6-32", d=3.5 * mm, head_d=6.9 * mm, head_h=2.5 * mm, nut_af=8 * mm, nut_h=3 * mm,
             clearances={"close": 3.6 * mm, "normal": 3.8 * mm, "loose": 4.0 * mm})


class SwitchPlate(Part):
    process = "fdm"
    material = "petg"

    width: Length = 2.75 * inch  # standard single-gang plate, across the wall
    height: Length = 4.5 * inch  # up the wall
    thick: Length = 3.5 * mm  # the plate: 2.3mm under each screw head
    corner: Length = 4 * mm  # the plate's corner radius
    opening_w: Length = 0.406 * inch  # the toggle's opening, across
    opening_h: Length = 0.920 * inch  # the toggle's opening, up
    opening_r: Length = 1 * mm  # the opening's corner radius
    pitch: Length = 3.281 * inch  # the screws' centre distance, up the plate
    seat: Length = 1.2 * mm  # the counterbore's depth
    head_room: Length = 0.6 * mm  # the counterbore's diameter over the head's
    edge_chamfer: Length = 0.4 * mm  # the back's outer edge, against elephant's foot

    def build(self):
        w, h, r = self.width, self.height, self.corner
        # the back on the bed at z=0, the front at z=thick: the plate with rounded corners
        self.plate = Extrude(
            Sketch.path(start=(-w / 2 + r, -h / 2))
            .line_to((w / 2 - r, -h / 2), key="bottom_edge").arc_to((w / 2, -h / 2 + r), radius=r)
            .line_to((w / 2, h / 2 - r), key="right_edge").arc_to((w / 2 - r, h / 2), radius=r)
            .line_to((-w / 2 + r, h / 2), key="top_edge").arc_to((-w / 2, h / 2 - r), radius=r)
            .line_to((-w / 2, -h / 2 + r), key="left_edge").arc_to((-w / 2 + r, -h / 2), radius=r)
            .close(),
            self.thick)
        # the toggle's opening, through the plate, from the front face down
        ow, oh, orad = self.opening_w, self.opening_h, self.opening_r
        self.opening = Extrude(
            Sketch.path(start=(-ow / 2 + orad, -oh / 2))
            .line_to((ow / 2 - orad, -oh / 2), key="bottom").arc_to((ow / 2, -oh / 2 + orad), radius=orad)
            .line_to((ow / 2, oh / 2 - orad), key="right").arc_to((ow / 2 - orad, oh / 2), radius=orad)
            .line_to((-ow / 2 + orad, oh / 2), key="top").arc_to((-ow / 2, oh / 2 - orad), radius=orad)
            .line_to((-ow / 2, -oh / 2 + orad), key="left").arc_to((-ow / 2 + orad, -oh / 2), radius=orad)
            .close()
            .on(self.plate.end),
            self.thick, cut=True)
        # the two screws, one above and one below the opening, on the plate's front face (n +z, u +x, v +y)
        spots = [(0 * mm, self.pitch / 2), (0 * mm, -self.pitch / 2)]
        self.seats = Holes(SCREW.head_d + self.head_room, self.seat, at=spots).through(self.plate.end)
        self.screws = Holes(clearance(SCREW), at=spots).through(self.plate.end)
        self.back_edge = Chamfer(self.edge_chamfer, edges_of=self.plate.start)
        self.port("wall", self.plate.start, load="up")  # the wall holds the plate up (along z) over its whole back
        self.port("head_seat", self.seats.bottom, load="down")  # the screw heads press down on the counterbore floors
        self.port("fixings", self.screws, hardware=SCREW)
        # the lint reads the load's direction (+z, the print direction), not what it does: the wall presses the whole
        # back, 69.85 x 114.3mm, against the plate, and the screws clamp it: compression through the layers, nothing
        # pulls them apart (the plate carries no bending or pull); a plate stood on its 3.5mm edge would not print
        self.allow("load-across-layers", on=self.wall,
                   reason="the wall's load is a clamp: compression through the layers over the whole back, not a pull")

    def checks(self):
        yield min_wall()
        yield check("the screws are the standard 3.281in (83.3mm) apart (US device box)",
                    abs(self.pitch - 3.281 * inch) < 0.2 * mm)
        yield check("the toggle opening is the standard 0.406in x 0.920in, within 0.3mm",
                    abs(self.opening_w - 0.406 * inch) < 0.3 * mm and abs(self.opening_h - 0.920 * inch) < 0.3 * mm)
        yield check("the plate is the standard 2.75in x 4.5in single-gang size, within 0.5mm",
                    abs(self.width - 2.75 * inch) < 0.5 * mm and abs(self.height - 4.5 * inch) < 0.5 * mm)
        # the wall under a screw head, measured from the counterbore floor to the back: 2mm for the clamp load, and
        # no more than 3mm so the old plate's screws (about 2.5mm of plate under the head) still reach the yoke's thread
        yield gap(self.seats.bottom, self.plate.start, at_least=2 * mm, at_most=3 * mm)
        yield check("the counterbore is the head plus 0.6mm (0.3mm a side, the printer's allowance) or more, so it sits flat in it",
                    SCREW.head_d + self.head_room >= SCREW.head_d + 0.6 * mm)
        # the counterbore's rim to the plate's top and bottom edges: 10mm or more of plate, so the edge does not split
        yield gap(self.seats.wall, self.plate.side["bottom_edge"], at_least=10 * mm)
        yield gap(self.seats.wall, self.plate.side["top_edge"], at_least=10 * mm)


__main_part__ = SwitchPlate
