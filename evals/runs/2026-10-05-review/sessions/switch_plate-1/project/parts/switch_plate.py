"""A cover plate for a US single-gang toggle light switch, printed in PETG.

Intake:
- purpose: cover the switch's box and yoke on a wall, with the toggle poking
  through, in a house in the US (given: "an ordinary single light switch ...
  the standard toggle kind");
- what it carries: nothing but itself; the two screws clamp it to the switch's
  yoke, whose ears sit at the wall (assumed: yoke ears flush with the wall to
  within about 0.5mm, the plate then lies on both);
- plain or fancy: plain, a flat plate (assumed; the user asked for nothing
  more, "white" is the filament's colour, not modelled);
- constraints: printed in PETG (given), white (given, not modelled); screwed
  on with the two screws of the old plate (given): the 6-32 machine screws
  every US switch yoke takes, with pan or binding heads (assumed); it must
  sit flat against the wall (given) and not crack when the screws are
  tightened (given); the standard size, 1-gang "standard" plate, not a
  midi or jumbo one (assumed); an opening for the toggle type, not a Decora
  rocker (given: "toggle").

The standard (working-to-a-standard): the plate's sizes are NEMA WD 6's
single-gang wall plate and the yoke's: marked typical where I take them from
the makers' drawings of the standard plate (from memory, not a document I
could read here); each is a named constant below.

Bill of materials:
- 1 x PETG plate, printed (this part);
- 2 x 6-32 UNC x 1/2in pan or binding head screws, from the old plate;
- not modelled: the switch, its yoke and the wall box.

Options considered:
1. a flat plate, 3mm thick, back face on the bed (chosen): the whole back
   is one flat face that lies on the wall and the yoke's ears; nothing
   overhangs and nothing bridges; tightening the screws loads the plate
   through its thickness, along the layers' stacking direction in
   compression, and bends it only about axes in the layers' plane, where
   the layers are strongest (in-plane tension along the lines of plastic);
2. a plate with a perimeter skirt (the injection-moulded plate's shape),
   modelled in options/switch_plate_skirt.py: 1.6mm wide and 2mm tall round
   the edge, printed front face down with the skirt standing up. `aicad
   compare parts/switch_plate.py --option "skirt options/switch_plate_skirt.py"`
   gives: flat 69.85 x 114.3 x 3mm, 29.258g, 8/8 checks, no lints; skirt
   69.85 x 114.3 x 5mm, 30.706g (1.4g more), 8/8 checks, no lints. Both
   print clean, so the numbers do not separate them; the structure does: the
   skirt stands the plate's middle 2mm off whatever is under it, so the
   screws would bend the plate down to the yoke's ears as they pull, the very
   load that cracks a printed plate, and the back would no longer lie flat
   on the wall, which the user asked for. The flat plate is also the
   plainer one (assumed);
3. a plate printed on its edge: no. A plate is thin and wide: edge-on it has
   the layers across its bending and a 114mm tall tower of a 3mm wall.

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the back, the face against the wall, lies on the bed. It is
  the face that must be flat (the bed's face is the flattest) and it is a
  large one (70 x 114mm); the front is the top surface and prints smooth
  too. The load, the screws' clamping, is through the thickness and along
  the plate, in the layers' plane: no load-across-layers;
- no overhang or bridge: every wall is vertical; the toggle opening and the
  screw holes are cut straight through (the hole is 4.3mm: under the 5mm a
  round hole may be, and the opening is a rounded rectangle whose short
  sides are vertical walls, not a roof);
- the plate is 3mm throughout: 2mm or more where a screw's load goes
  through (typical), and about uniform;
- inside corners of the opening are filleted 1.5mm (load path, 1mm or more
  typical) and the outline's corners 4mm;
- a 0.5mm chamfer round the bed face's edges, against the first layer's
  flare, which would otherwise stand proud at the plate's edge and rock it
  on the wall (here the face mates the wall flat, so the chamfer matters
  more than usual).

Not cracking when tightened, rule by rule: a generous 3mm of PETG (a tough
plastic: PETG, not PLA, which is brittle); the screw's head bears on a flat
ring at least 1mm wide all round the hole; the hole's edge is over twice
its diameter from the plate's edge and from the opening; the opening's
corners are filleted; and the plate lies flat on the wall, so the screws
clamp it rather than bend it. The user should snug the screws, not crank
them: the wall's flatness is the plate's, not aicad's, to guarantee.
"""
from aicad import (M3, Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, inch, min_wall, mm)

# the standard plate and yoke (NEMA WD 6 wall plate, single-gang; sizes typical, from makers' drawings)
PLATE_W = 2.75 * inch  # standard-size 1-gang plate, wide (typical)
PLATE_H = 4.5 * inch  # and tall (typical)
SCREW_PITCH = 3.281 * inch  # yoke screw centre to centre, 83.3mm: the same on every US switch and outlet (NEMA WD 6)
TOGGLE_W = 0.406 * inch  # the toggle opening, across (typical)
TOGGLE_H = 0.935 * inch  # and along (typical)
# a #6-32 machine screw: 0.138in major diameter, pan/binding head about 0.26in across and 0.09in tall (typical);
# the ISO-273-style clearance steps are a #6's clearance drills (close #27, normal #22, loose #18 bits)
SCREW_6_32 = Bolt(name="6-32", d=0.138 * inch, head_d=0.26 * inch, head_h=0.09 * inch, nut_af=0.3125 * inch,
                  nut_h=0.109 * inch, clearances={"close": 0.144 * inch, "normal": 0.157 * inch, "loose": 0.1695 * inch})


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    thickness: Length = 3 * mm  # flat plate; 2mm or more under a screw (typical), PETG
    corner: Length = 4 * mm  # outline's corner radius (typical)
    opening_corner: Length = 1.5 * mm  # the toggle opening's inside corners (1mm or more on a load path)
    bed_chamfer: Length = 0.5 * mm  # 0.4 to 0.5mm round the bed face

    def build(self):
        # modelled as it prints and as it hangs: back (against the wall) on z = 0, x across, y up the wall
        self.body = Extrude(rounded(PLATE_W, PLATE_H, self.corner), self.thickness)
        self.toggle = Extrude(rounded(TOGGLE_W, TOGGLE_H, self.opening_corner).on(self.body.end),
                              self.thickness, cut=True)
        self.screws = Holes(clearance(SCREW_6_32), at=[(0 * mm, SCREW_PITCH / 2), (0 * mm, -SCREW_PITCH / 2)]
                            ).through(self.body.end)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        self.extras()
        # the plate hangs from its screws and rests on the wall: in use the wall's face is the x-y plane (y up the
        # wall), so the plate's weight is carried up along that face, by the screws' shear and the face's friction
        # (+y in the part's axes). The clamping is square to the face (through the layers' stacking, in
        # compression): that is not a load a printed plate fails by, and stating it "up" (+z) would be the
        # wrong load, a pull on the layers, which it is not
        self.port("wall", self.wall_face(), load="+y")
        self.port("fixings", self.screws, hardware=SCREW_6_32)

    def extras(self):
        """Nothing more on a flat plate; the skirt option (options/) adds its rim here."""

    def wall_face(self):
        """The face that lies on the wall: the plate's back."""
        return self.body.start

    def checks(self):
        yield min_wall()
        head_ring = (SCREW_6_32.head_d - clearance(SCREW_6_32)) / 2
        yield check("a screw head bears on a flat ring at least 1mm wide all round its hole (typical), no sharp rim",
                    head_ring >= 1 * mm)
        yield check("plate at least 2mm thick where a screw clamps it (fdm wall rule, typical)",
                    self.thickness >= 2 * mm)
        edge = PLATE_W / 2 - clearance(SCREW_6_32) / 2
        yield check("a screw hole's edge is at least twice its diameter from the plate's side (typical)",
                    edge >= 2 * clearance(SCREW_6_32))
        top = PLATE_H / 2 - SCREW_PITCH / 2 - clearance(SCREW_6_32) / 2
        yield check("a screw hole's edge is at least twice its diameter from the plate's end (typical)",
                    top >= 2 * clearance(SCREW_6_32))
        ligament = SCREW_PITCH / 2 - TOGGLE_H / 2 - clearance(SCREW_6_32) / 2
        yield check("a screw hole's edge is at least twice its diameter from the toggle opening (typical)",
                    ligament >= 2 * clearance(SCREW_6_32))
        yield check("the opening's corners are filleted 1mm or more (inside corners, typical)",
                    self.opening_corner >= 1 * mm)
        yield check("the bed chamfer is 0.4 to 0.5mm (typical)", 0.4 * mm <= self.bed_chamfer <= 0.5 * mm)


__main_part__ = SwitchPlate
