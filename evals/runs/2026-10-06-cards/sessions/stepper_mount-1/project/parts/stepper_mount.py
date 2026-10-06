"""A printed bracket that holds a NEMA 17 stepper motor at the end of a 2020
aluminium extrusion, so the GT2 pulley on the motor's shaft drives a belt
running along the rail. The assembly shows the bracket with the bought-in
pieces it carries or sits on: a stub of the rail, the motor, the pulley and
a stretch of belt (none printed).

Intake (given = the user's words, assumed = the conventional answer):
- purpose: hold a NEMA 17 stepper at the end of a 2020 aluminium extrusion,
  its shaft across the rail, a GT2 pulley on it driving a belt along the
  rail, for a camera slider (given);
- what it carries: the motor, about 0.28kg (assumed), and the belt's pull on
  the pulley: a GT2 6mm belt tight enough to drive a slider, taken as 50N in
  each run, so 100N on the shaft along the rail toward the carriage
  (assumed). The bracket must not flex under it (given: "shouldn't flex when
  the belt is tight");
- plain or fancy: plain, one printed bracket (assumed);
- constraints: printed in PETG (given: fdm, PETG) on a 0.4mm printer
  (assumed); a 2020 profile, 20mm square, with the 6mm T-slot (given); a
  NEMA 17 motor, NEMA ICS 16 frame 17, M3 screws (given "NEMA 17", M3
  assumed: most hobby motors); a GT2 20-tooth pulley on the 5mm shaft
  (given "GT2 pulley", 20 teeth assumed: the usual); the bracket bolts to the
  rail's side T-slot with two M5 screws into slot nuts, the usual 2020
  fixing (assumed); the belt is tensioned at the carriage end, not here
  (assumed); the motor's shaft is horizontal across the rail, the belt in
  a plane above the plate (assumed).

The standard (working-to-a-standard): NEMA ICS 16, frame size 17, the motor's
mounting face, followed through aicad's spec card (`aicad card nema_motor`,
`nema_motor.face(17)`): flange 42.3mm square at most, pilot boss 22.0mm across
and 2.0mm proud, the screws on a 31.0mm square centred on the pilot, M3, shaft
5mm. Each value comes from the card with its source; the plate adds only the
printer's allowance, on the side that makes it fit: the pilot's hole the
project's 0.3mm larger (`MOTOR.pilot_hole()`), the screws' holes from
`clearance(M3)`. The card's conventions are answered below: the pilot's hole
goes through the plate; nothing stands on the motor's side of the plate
(the bed face is flat from end to end); the screws come in from the top, M3 x
10 into a 6mm plate (6 + 4mm of thread, under the 4.5mm the motor's tapped
holes allow); the shaft and pulley clear the plate.
The 2020 profile and the GT2 sizes are the makers' usual ones (typical): the
slot's 6.2mm opening, the profile's 20mm, the pulley's 16mm hub and flanges
and its 12.2mm across the teeth's tips (a 12.73mm pitch circle, 20 teeth x 2mm
/ pi). Check them against the
parts you buy; the motor's body length (40mm) and shaft length (24mm) are
typical too, and only the clearances between the pieces depend on them.

Which way it prints (designing-for-fdm): the bed face is the face against the
rail and the motor's flange, a single flat plane from end to end. The bracket
prints on it, lying flat, as modelled: the plate in x-y, the ribs standing up
from its top. The belt's pull and the motor's weight both act in the plate's
plane (along x and y), so they run along the layers; the only load across the
layers is the small moment of the belt pulling at the pulley, 14mm above the
section's neutral axis, which bends the overhang beyond the rail's end about y: the
stress that bending causes runs along x, in the layers, and the two ribs at
the plate's edges stand on the bed face and add the stiffness (see
`deflects`). Every hole is upright in the print (its axis along z), so none
needs a teardrop, and the counterbores for the M5 heads open upward, so they
have no roof. The bed face's edges have the 0.5mm bed chamfer (elephant's
foot); the rail and the motor's flange meet the face inside it, which is flat.

The frame: the part is modelled as it prints. In use the bed face is against
the rail's side with the rail's end at x = 0 (the rail runs along -x), +y is
up, and +z points away from the rail, toward the pulley; the belt runs above
the plate (z), 9mm above its top, alongside the rail's side. The rail's side
holds the bracket against the belt's pull (+x, the port `rail_face`) and the
motor pulls on its seat (-x, the port `motor_face`). The weight (0.28kg, 2.7N,
-y) is under 3% of the belt's pull and is not stated separately.

Options considered (`aicad compare parts/stepper_mount.py --option "plain
options/plain_plate.py" --root .`; both modelled, one in `options/` because
`aicad test` builds every file in `parts/`):
1. a plate with two edge ribs (chosen): a 6mm plate, 50mm wide, with a 2.4mm
   (six lines of 0.4mm) rib along each long edge, 10mm above the plate,
   outside the motor's 42.3mm flange and its screws' heads. Its section's
   second moment is 3948mm^4, the pulley moves 0.07mm under the 100N
   (`deflects()`), and the bracket weighs 36.0g (`mass(bracket)`); the whole
   assembly builds with 26 of 26 checks passing;
2. a plain plate, 10mm thick, no ribs (options/plain_plate.py), stiff by its
   thickness: the same second moment (4167mm^4, the pulley moves 0.11mm), but
   50.7g, 41% more plastic, and it fails a check: its 10mm plate takes up so
   much of the motor's 24mm shaft that the pulley (16mm long) is left 1mm
   short of the shaft's tip, not the 2mm the check asks for (compare: 24 of 25
   checks, `the shaft stands 2mm or more beyond the pulley's top`); it needs
   M3 x 14 screws and deeper pockets for the M5 heads too. The ribs are the
   conventional way to stiffen a printed plate ("ribs, not thickness":
   designing-for-fdm) and print as upright walls on the plate;
3. an L bracket, the motor on a second flange standing at the rail's end:
   rejected, not modelled: the shaft would run along the rail, not across it,
   where the belt needs it, and the rail's end has only the 4.2mm centre bore
   to hold it by (typical). It is not a second plausible structure, so it is
   not modelled.

Bill of materials (bought in, not modelled but as the pieces below):
- 1 x NEMA 17 stepper motor, 42.3mm frame, 40mm body, 5mm shaft with a 24mm
  length, M3 tapped holes on a 31mm square (typical);
- 4 x M3 x 10 socket head cap screws (ISO 4762), from the top into the motor;
- 2 x M5 x 10 socket head cap screws (ISO 4762) and 2 x M5 slot nuts for the
  2020 profile's 6mm T-slot (drop-in or roll-in), into the rail's side slot;
- 1 x GT2 20-tooth pulley, 5mm bore, with its grub screw on the shaft's
  flat or round as the motor has it;
- 1 x GT2 belt, 6mm wide.

Departures from a skill's convention: the bracket is not an L with a brace,
the shelf-bracket form of mounting-and-bracing: the motor hangs by its
face on a plate and the force runs in the plate's plane, so the plate's ribs
take the place of a brace and none is needed. The belt's pull and the
motor's weight are along the bed face, not into it, so the ports state their
loads along the face, as a wall bracket's `wall` port does.

    aicad build parts/stepper_mount.py --root <the project>"""
from aicad import (
    M3, M5, Assembly, Bolt, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, fit,
    gap, min_wall, mm, no_interference,
)
from aicad.cards import nema_motor

MOTOR = nema_motor.face(17)  # NEMA ICS 16, frame 17: the card's values, each with its source

# the 2020 profile and the GT2 pulley, the makers' usual sizes (typical)
RAIL = 20 * mm  # 2020: the profile's width and height
GT2_TIP_R = 6.1 * mm  # the teeth's tip radius (typical, 12.2mm across)
GT2_FLANGE_R = 8 * mm  # the pulley's hub and flange radius (16mm across, typical)
GT2_HUB = 8 * mm  # the hub below the teeth
GT2_TEETH = 6.5 * mm  # the toothed part between the hub and the flange
GT2_FLANGE = 1.5 * mm
GT2_BELT_W = 6 * mm
GT2_BELT_T = 1.4 * mm
RAIL_LEN = 100 * mm  # the stub of rail shown
MOTOR_BODY = 40 * mm  # a "40mm" NEMA 17 (typical)
MOTOR_SHAFT = 24 * mm  # the shaft beyond the pilot boss (typical)
BELT_TENSION = 50 * 1.0  # N in each run (assumed); two runs pull on the shaft
PETG_E = 1500.0  # N/mm2, PETG in the layer plane (typical, conservative)
PETG_BEARING = 8.0  # N/mm2, a bearing stress a PETG hole is held to (typical: a fifth of its ~40N/mm2 strength)


class Bracket(Part):
    """The printed bracket: a plate on the rail's side with the motor's face
    beyond the rail's end, and a rib along each long edge. Modelled as it
    prints: the bed face (against the rail and the motor) on z = 0."""

    process = "fdm"
    material = "petg"
    t: Length = 6 * mm  # the plate, thicker than the 2.0mm pilot boss is tall
    height: Length = 50 * mm  # y: across the plate, in use up the rail's side
    rail_len: Length = 44 * mm  # x: the plate along the rail
    rib_t: Length = 2.4 * mm  # six lines of 0.4mm
    rib_h: Length = 10 * mm  # above the plate's top
    corner: Length = 2 * mm  # the fillet where a rib meets the plate (typical: 2mm on printed brackets)
    flange_gap: Length = 1 * mm  # the rail's end to the motor's flange
    end_margin: Length = 3 * mm  # the motor's flange to the plate's end
    screw_pitch: Length = 20 * mm  # the rail screws, centre to centre (the slot nuts slide: any pitch)
    rail_bolt: Bolt = M5
    motor_screw_len: Length = 10 * mm  # M3 x 10: the plate and 4mm of thread
    cb_depth: Length = 4 * mm  # the M5 heads' pockets: the head's 5mm stands 1mm proud
    bed_chamfer: Length = 0.5 * mm
    pulley_lift: Length = 1 * mm  # the pulley's base above the plate's top (the belt's plane follows)

    def width(self):
        """The plate's length along x: the rail's part and the motor's overhang."""
        return self.rail_len + self.flange_gap + MOTOR.flange + self.end_margin

    def motor_x(self):
        """The shaft's x: from the rail's end (x = 0), past the gap and half the flange."""
        return self.flange_gap + MOTOR.flange / 2

    def section(self):
        """The plate's cross-section in (y, z): the floor and the two edge ribs, the inside corners filleted."""
        w = self.height / 2
        r = self.rib_t
        h = self.t + self.rib_h
        return (Sketch.path(start=(-w, 0 * mm))
                .line_to((w, 0 * mm), key="bed")
                .line_to((w, h), key="rib_out_r")
                .line_to((w - r, h), key="rib_top_r")
                .line_to((w - r, self.t), key="rib_in_r").fillet(self.corner)
                .line_to((-(w - r), self.t), key="floor").fillet(self.corner)
                .line_to((-(w - r), h), key="rib_in_l")
                .line_to((-w, h), key="rib_top_l")
                .close(key="rib_out_l"))

    def build(self):
        x0 = -self.rail_len  # the plate's end over the rail
        # the section is drawn on a plane square to x (u = +y, v = +z) at the plate's end and runs along +x
        self.end_plane = Datum.frame(at=(x0, 0 * mm, 0 * mm), normal="+x")
        self.plate = Extrude(self.section().on(self.end_plane), self.width())
        # the holes go through the plate's top, whose frame is at its centre (n +z, u +x, v +y): offsets from there
        top = self.plate.side["floor"]
        cx = x0 + self.width() / 2  # the top's middle along x
        mx = self.motor_x() - cx  # the shaft's offset from it
        # the motor: the pilot's hole through, the screws' holes on the 31mm square, centred on the pilot
        self.pilot = Holes(MOTOR.pilot_hole(), at=[(mx, 0 * mm)]).through(top)
        self.motor_holes = Holes(clearance(MOTOR.screw), at=[(mx + u, v) for u, v in MOTOR.pattern()]).through(top)
        # the rail: two M5 clearance holes along the middle of the side, each with a pocket for the cap's head
        rx = -self.rail_len / 2 - cx  # the middle of the two
        at = [(rx - self.screw_pitch / 2, 0 * mm), (rx + self.screw_pitch / 2, 0 * mm)]
        self.rail_holes = Holes(clearance(self.rail_bolt), at=at).through(top)
        self.rail_heads = Holes(fit(self.rail_bolt.head_d, "clearance"), self.cb_depth, at=at).through(top)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.plate.side["bed"])  # against the first layer's flare
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_holes)  # the build checks the pilot and the square
        # the bed face's two uses, as datums on it (n -z, out of the plate): the rail's holds it, the motor's hangs on it
        self.rail_seat = Datum.frame(at=(-self.rail_len / 2, 0 * mm, 0 * mm), normal="-z")
        self.motor_seat = Datum.frame(at=(self.motor_x(), 0 * mm, 0 * mm), normal="-z")
        self.port("rail_face", self.rail_seat, load="+x")  # the rail holds the bracket against the belt's pull, along the face
        self.port("motor_face", self.motor_seat, load="-x")  # the motor pulls on it toward the rail, along the face
        self.port("rail_screws", self.rail_holes, hardware=self.rail_bolt)
        self.port("motor_screws", self.motor_holes, hardware=MOTOR.screw)
        self.port("floor", self.plate.side["floor"])  # the plate's top: the pulley stands clear above it
        self.port("pilot_wall", self.pilot.wall)  # the pilot's hole: the motor's boss drops in it

    # -- the section's numbers, for the checks (plain mm, in the layers' plane) --

    def section_numbers(self):
        """Area, neutral axis height and second moment (about y) of the cross-section, in mm."""
        w, t = self.height.value, self.t.value
        rt, rh = self.rib_t.value, self.rib_h.value
        floor_a, rib_a = w * t, 2 * rt * rh
        z_floor, z_rib = t / 2, t + rh / 2
        area = floor_a + rib_a
        z_na = (floor_a * z_floor + rib_a * z_rib) / area
        i = (w * t ** 3 / 12 + floor_a * (z_floor - z_na) ** 2
             + 2 * (rt * rh ** 3 / 12 + rt * rh * (z_rib - z_na) ** 2))
        return area, z_na, i

    def belt_plane(self):
        """The belt's middle above the bed, from the pulley's: its base 1mm over the plate, the belt on the teeth."""
        return (self.t + self.pulley_lift + GT2_HUB + GT2_TEETH / 2).value

    def deflects(self, pull=2 * BELT_TENSION):
        """How far the pulley moves along x under the belt's pull (mm): the pull acts at the belt's height, above
        the section's neutral axis, a moment on the overhang from the rail's end to the motor, which turns it."""
        _, z_na, i = self.section_numbers()
        lever = self.belt_plane() - z_na
        turn = pull * lever * self.motor_x().value / (PETG_E * i)
        return turn * lever

    def checks(self):
        yield min_wall()
        # between the ribs the plate is one plane, so the motor's flange seats flat on it and nothing stands under it
        yield check("the plate between the ribs is wider than the motor's 42.3mm flange (the card's flange-seat)",
                    self.height - 2 * self.rib_t >= MOTOR.flange)
        # the M3 heads stand on the plate's flat top, clear of the ribs' fillets
        flat = self.height - 2 * (self.rib_t + self.corner)
        yield check("the four M3 heads (5.5mm across) stand on the flat top, clear of the ribs' fillets",
                    flat >= 2 * (MOTOR.bolts / 2 + M3.head_d / 2))
        yield check("each M3 hole's edge is 2mm or more from the plate's end",
                    self.end_margin + (MOTOR.flange - MOTOR.bolts) / 2 - clearance(MOTOR.screw) / 2 >= 2 * mm)
        yield check("the plate is thicker than the 2.0mm pilot boss is tall", self.t > MOTOR.pilot_h)
        yield check("the M3 screws are as long as the plate plus at most the 4.5mm the motor's threads take",
                    self.t < self.motor_screw_len <= self.t + MOTOR.tapped)
        yield check("the M3 screws bite 3mm or more (1 x d) into the motor",
                    self.motor_screw_len - self.t >= 1 * M3.d)
        yield check("the M5 heads' pockets leave 2mm or more under the head (a screw's load goes through it)",
                    self.t - self.cb_depth >= 2 * mm)
        yield check("the M5 heads' pockets are wide enough for the cap's head (ISO 4762, 8.5mm) with the allowance",
                    fit(self.rail_bolt.head_d, "clearance") >= self.rail_bolt.head_d + 0.2 * mm)
        yield check("the M5 holes are 20mm or more apart (a slot nut each, typical) and each 7mm or more from the "
                    "plate's end",
                    self.screw_pitch >= 20 * mm and (self.rail_len - self.screw_pitch) / 2 >= 7 * mm)
        yield check("under the belt's 100N (2 x 50N, assumed) the pulley moves 0.2mm or less (PETG 1500N/mm2, "
                    "typical)", self.deflects() <= 0.2)
        # the pull through the two M5 holes: the bearing stress on the PETG
        bearing = 2 * BELT_TENSION / (2 * clearance(self.rail_bolt).value * self.t.value)
        yield check("the belt's pull on the two M5 holes bears on the PETG at 8N/mm2 or less (a fifth of its "
                    "strength, typical)", bearing <= PETG_BEARING)
        if self.rib_h > 0 * mm:
            yield check("a rib is 0.8mm or more thick, no thicker than the plate, and at most 5 times its thickness "
                        "tall (a printed wall's slenderness, typical)",
                        0.8 * mm <= self.rib_t <= self.t and self.rib_h <= 5 * self.rib_t)


class Rail(Part):
    """A stub of 2020 aluminium extrusion, 20mm square, with its end at x = 0 along -x. A bought-in bar, shown as a
    solid (the T-slots' shape does not matter here: the bracket's M5 screws sit in the middle of one)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.bar = Box(RAIL_LEN, RAIL, RAIL)
        self.port("side", self.bar.top, load="-x")  # the face the bracket lies on: the bracket's pull on it, along the face


class Motor(Part):
    """A NEMA 17 stepper: its flange face on z = 0, the body below it (-z), the pilot boss and the shaft above."""

    process = "none"
    material = "stepper"  # defined in project.toml: about 0.28kg for the body's volume (typical)

    def build(self):
        self.body = Box(MOTOR.flange, MOTOR.flange, MOTOR_BODY).at(0 * mm, 0 * mm, -MOTOR_BODY)
        self.boss = Cylinder(MOTOR.pilot / 2, MOTOR.pilot_h).on(self.body.top)
        self.shaft = Cylinder(MOTOR.shaft / 2, MOTOR_SHAFT).on(self.boss.top)
        self.port("boss_side", self.boss.side)  # the pilot boss: it drops in the bracket's pilot hole
        self.port("shaft_side", self.shaft.side)  # the pulley's bore slides on it
        self.port("flange", self.body.top, load="+x")  # the plate holds the motor against the belt's pull, along the face


class Pulley(Part):
    """A GT2 20-tooth pulley on the 5mm shaft: the hub below, the teeth, the top flange; its base on z = 0."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.hub = Cylinder(GT2_FLANGE_R, GT2_HUB)
        self.teeth = Cylinder(GT2_TIP_R, GT2_TEETH).on(self.hub.top)
        self.flange = Cylinder(GT2_FLANGE_R, GT2_FLANGE).on(self.teeth.top)
        self.bore = Holes(fit(MOTOR.shaft, "clearance")).through(self.flange.top)
        self.port("base", self.hub.bottom)
        self.port("bore_wall", self.bore.wall)  # the bore the shaft goes in


class Belt(Part):
    """A GT2 6mm belt: a band round the pulley's teeth, its two runs leaving along -x, 100mm of each. Its axis (the
    pulley's) on x = y = 0, its lower edge on z = 0."""

    process = "none"
    material = "rubber"  # defined in project.toml
    length: Length = 100 * mm

    def build(self):
        r, ro, n = GT2_TIP_R, GT2_TIP_R + GT2_BELT_T, self.length
        origin = (0 * mm, 0 * mm)
        self.band = Extrude(
            Sketch.path(start=(-n, r)).line_to((0 * mm, r)).arc_to((0 * mm, -r), center=origin, ccw=False)
            .line_to((-n, -r)).line_to((-n, -ro)).line_to((0 * mm, -ro))
            .arc_to((0 * mm, ro), center=origin, ccw=True).line_to((-n, ro)).close(),
            GT2_BELT_W)


class StepperMount(Assembly):
    """The bracket on a stub of rail with the motor, pulley and belt it carries. The bracket is at the origin, the
    rail's end at x = 0 and the rail below the bed face (-z), the motor's face on the bed face."""

    bracket_cls = Bracket  # an option can change the bracket (options/plain_plate.py)

    def build(self):
        self.bracket = self.bracket_cls()
        x_motor = self.bracket.motor_x()
        self.rail = Rail().at(-RAIL_LEN / 2, 0 * mm, -RAIL)  # its top face on z = 0, its end at x = 0
        self.motor = Motor().at(x_motor, 0 * mm, 0 * mm)
        base = self.bracket.t + self.bracket.pulley_lift
        self.pulley = Pulley().at(x_motor, 0 * mm, base)
        self.belt = Belt().at(x_motor, 0 * mm, base + GT2_HUB + (GT2_TEETH - GT2_BELT_W) / 2)

    def checks(self):
        yield no_interference(self.motor, self.bracket)  # the pilot boss drops in its hole
        yield no_interference(self.rail, self.bracket)
        yield no_interference(self.pulley, self.bracket)
        yield no_interference(self.belt, self.bracket)
        yield no_interference(self.belt, self.rail)
        yield no_interference(self.motor, self.rail)
        yield no_interference(self.pulley, self.motor)  # the shaft goes through the bore
        # the pilot boss drops in its hole with the printer's allowance each side: the project's 0.3mm across, so
        # 0.15mm a side, and at most 0.2mm more across (the card's pilot-fit rule)
        yield gap(self.motor.boss_side, self.bracket.pilot_wall, at_least=0.1 * mm, at_most=0.2 * mm,
                  name="the pilot boss is 0.1 to 0.2mm a side from the hole's wall (0.15mm: the 0.3mm allowance across)")
        yield gap(self.motor.shaft_side, self.pulley.bore_wall, at_least=0.1 * mm, at_most=0.2 * mm,
                  name="the pulley's bore is 0.1 to 0.2mm a side from the 5mm shaft (fit(5mm, clearance))")
        yield gap(self.pulley.base, self.bracket.floor, at_least=1 * mm,
                  name="the pulley's base clears the plate's top by 1mm or more")
        # the shaft's tip above the bed: the boss's height and the shaft's length; the pulley's top: its base and length
        tip = MOTOR.pilot_h + MOTOR_SHAFT
        top = self.bracket.t + self.bracket.pulley_lift + GT2_HUB + GT2_TEETH + GT2_FLANGE
        yield check("the shaft stands 2mm or more beyond the pulley's top (the pulley is on the shaft's whole length)",
                    tip - top >= 2 * mm)


__main_part__ = StepperMount
