"""An Arca-Swiss camera plate: a 90mm aluminium plate with a 38mm dovetail
that clicks into a tripod head's Arca-Swiss clamp, screwed to the camera's
1/4-20 tripod socket, with an anti-twist pin so it cannot turn on the camera.

Intake:
- purpose: a quick-release plate; the camera screws to one face, the dovetail
  slides into the tripod head's clamp (given);
- standard it mates with: the Arca-Swiss dovetail (given: "the usual Arca-Swiss
  plates"). It is a de facto standard with no published drawing: 38mm across
  the widest part, 45deg bevels (typical, from the makers' plates; marked
  typical on each constant below); the 2mm land, 5mm bevel and 10mm plate
  thickness are assumed;
- what it carries: the camera, about 1.5kg (assumed), through the plate's
  two bevels into the clamp's jaws; the clamp holds the bevels, the camera
  screw holds the camera;
- must not twist: it screws into the camera's tripod socket and "mustn't twist
  on the camera when I tilt the lens up or down" (given). Tilted, the camera's
  weight acts about the screw's axis: the camera's centre of mass sits about
  60mm from the screw (assumed); the screw alone is a pivot, so the plate
  needs a second contact with the camera (an anti-twist pin, below);
- length: "about 90mm, the length of the camera's base" (given): 90mm, along
  the lens axis (assumed), the screw at its middle (assumed: the tripod socket
  is on the camera's centre line, mid-length);
- process and material: "machined aluminium" (given), CNC milled, 6061 (given);
- fixing: one 1/4-20 UNC cap screw into the camera's tripod socket (the
  tripod thread, assumed: nearly every camera has one), its head below the
  clamp face so the clamp does not touch it (assumed);
- plain or fancy: plain, a functional machined part (assumed); edges broken.

Bill of materials (bought in, not modelled as parts):
- 1 x 1/4-20 UNC socket cap screw, 8mm long under the head (ISO 4762's
  inch cousin; 3.25mm of plate under the counterbore, so about 4.75mm into
  the camera's socket, within the 5.5mm typical socket depth), assumed;
- 1 x 3mm dowel pin, ISO 2338, 12mm long, pressed flush with the clamp face
  so 2mm stands out of the camera face, into the camera's anti-twist hole
  (assumed: a 3mm hole 20mm from the tripod socket, along the base; a camera
  without one needs the lip option, parts/arca_plate_lip.py).

Options considered:
1. a plain plate, the one screw only: the screw is a pivot, the camera turns
   on it when tilted (rejected: it is the failure the user named);
2. screw and an anti-twist dowel pin, 20mm from the screw, reaching the
   camera's hole: milled from 10mm bar, every feature from the clamp side
   (chosen);
3. screw and a lip, a rib standing up from the camera face along one edge that
   the camera's body edge butts against (parts/arca_plate_lip.py): no
   camera hole needed, but the lip stands out of the camera face, so the bar is
   thicker, the camera face is machined, and the plate is a second setup.
   aicad compare parts/arca_plate.py parts/arca_plate_lip.py: the pin option is
   38 x 90 x 10mm, 76.56g, 14 checks, no lint; the lip option is 38 x 90 x
   13mm, 79.67g (+3.11g), 11 checks, one allowed lint (port-obstructed on the
   camera face, the lip stands there on purpose); the lip is a second Extrude
   and a 13mm bar (stock_t 13mm against 10mm), and one Holes feature fewer.
   The pin option wins: flat on its camera face, one setup (the stock's own
   face is the datum, never machined), lighter, and the pin hole is a 3mm drill.
   Its cost is the camera's hole, said in the bill of materials.

Orientation: modelled as it is machined, not as it is used. The camera face
(the stock's underside) is at z=0 and the clamp face (the dovetail's narrow
side) on top at z=10; in use the plate is turned over, camera on top. The
dovetail is wide at the camera face (38mm) and narrows by 45deg bevels, so
the clamp's jaws grip the bevels from below the camera, and the bevels face
up-and-out here: the cutter reaches them from above, no undercut.

The design for machining (machining-parts), rule by rule:
- stock: 6061 flat bar 50 x 10mm, sawn 95mm long. The 10mm thickness is the
  stock's, so neither face is machined; the 38mm width, the bevels and the
  90mm length are profiled from it;
- one setup: the bar lies camera face down on parallels (the stock's own
  face is the datum, every depth is measured from it); the vice grips the
  two long edges in the 6mm margin outside the 38mm profile, below the
  cutter's reach; the plate is profiled on two 6mm tabs; the 45deg bevels
  are cut with a 45deg chamfer mill and the rest with a 10mm end mill, from
  above; the screw hole, its counterbore and the pin hole are drilled from
  above; the tabs are then sawn off and the ends dressed by hand. Nothing is
  cut through a clamped face (the jaws hold the margin, which the profile
  leaves out), and no feature reaches the camera face's side;
- there is no pocket and no tapped hole in the plate (the thread is in the
  camera), so no vertical inside corner: the profile's corners are all
  outside corners, and the counterbore's floor corner is as the end mill leaves
  it;
- the screw hole is 6.6mm (clearance, ISO 273 medium for a 6.35mm screw), 10mm
  deep, 1.5 times its diameter; the counterbore is 11mm (DIN 974-1's M6 table,
  typical shop value, over the 9.5mm head), 0.4mm deeper than the 6.35mm
  head, 6.75mm deep, 3.25mm of plate under it (3mm or more, typical);
- the pin hole is H7: 3.01mm (the project's [fits] close, 0 to +10um for a
  3mm hole, ISO 286), the one fit in the part; every other size is at the
  shop's default, about +-0.1mm (typical), and the dovetail's 38mm is not
  tighter (the clamp opens to 38mm and moves to the plate);
- the outside edges are chamfered 0.5mm, the holes' mouths 0.3mm.

Departs from a skill convention: machining-parts "tolerances" says a locating
face may carry a tolerance; the dovetail's 38mm (the clamp's locating faces)
is left at the default. The clamp has a screw to take up the play, and no
published tolerance exists for the Arca-Swiss width (a finding, not a choice)."""
from aicad import Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, min_wall, mm

# the Arca-Swiss dovetail, a de facto standard: no published document (typical, from makers' plates)
CLAMP_WIDTH = 38 * mm  # the widest part, across the plate: the clamp's opening (typical)
# a 1/4-20 UNC socket cap screw, ASME B18.3 head: 3/8in across, 1/4in high; the clearance hole
# is ISO 273's medium for 6mm screws, 6.6mm, and the counterbore DIN 974-1's M6 11mm (typical)
UNC_1_4 = Bolt(name="UNC_1_4_20", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})


STOCK_W, STOCK_L = 50 * mm, 95 * mm  # the flat bar the plate is cut from


class ArcaPlate(Part):
    length: Length = 90 * mm  # the camera's base (given)
    thick: Length = 10 * mm  # the plate's thickness: the bar's, a stock size, not machined (assumed)
    lip: Length = 0 * mm  # a rib standing out of the camera face: none here (the lip option has one)
    stock_t: Length = 10 * mm  # the flat bar's thickness: the plate's, and the lip's if it has one
    land: Length = 2 * mm  # the vertical band at the camera face, the widest part (assumed)
    bevel: Length = 5 * mm  # the bevel's run, horizontal and vertical: 45deg (typical)
    screw: Bolt = UNC_1_4
    cbore_d: Length = 11 * mm  # DIN 974-1, M6/1-4 cap screw (typical shop value)
    pin_d: Length = 3 * mm  # the anti-twist dowel (assumed)
    pin_offset: Length = 20 * mm  # from the screw, along the length: the lever against twist (assumed)
    edge: Length = 0.5 * mm  # the outside edges' chamfer (0.2 to 0.5mm, typical)
    mouth: Length = 0.3 * mm  # the holes' mouths' chamfer (typical)
    pin_len: Length = 12 * mm  # ISO 2338, flush on the clamp face, so it stands out of the camera face (assumed)
    camera_kg: float = 1.5  # the camera's mass (assumed)
    com: Length = 60 * mm  # the camera's centre of mass, from the screw's axis (assumed)

    def build(self):
        half = CLAMP_WIDTH / 2
        inner = half - self.bevel
        top = self.thick
        bevel_top = self.land + self.bevel
        # the cross-section (u = -x, v = z): camera face at v=0, widest; land, 45deg bevel, flank, clamp face
        self.section = Datum.frame(at=(0 * mm, -self.length / 2, 0 * mm), normal="+y")
        profile = (Sketch.path(start=(-half, 0 * mm))
                   .line_to((half, 0 * mm), key="camera")
                   .line_to((half, self.land), key="land_a")
                   .line_to((inner, bevel_top), key="bevel_a")
                   .line_to((inner, top), key="flank_a")
                   .line_to((-inner, top), key="clamp")
                   .line_to((-inner, bevel_top), key="flank_b")
                   .line_to((-half, self.land), key="bevel_b")
                   .close(key="land_b"))
        self.body = Extrude(profile.on(self.section), self.length)
        self.anti_twist()
        # the camera screw, centred: its counterbore (the head's, below the clamp face) then the clearance hole through
        self.counterbore = Holes(self.cbore_d, self.screw.head_h + 0.4 * mm, at=[(0 * mm, 0 * mm)]).through(
            self.body.side["clamp"])
        self.screw_hole = Holes(clearance(self.screw), at=[(0 * mm, 0 * mm)]).through(self.body.side["clamp"])
        keys = ("camera", "land_a", "bevel_a", "flank_a", "clamp", "flank_b", "bevel_b", "land_b")
        side = self.body.side
        # the outside edges: the two ends' outlines, then the six long edges between the profile's faces
        self.end_break_a = Chamfer(self.edge, edges_of=self.body.start)
        self.end_break_b = Chamfer(self.edge, edges_of=self.body.end)
        for a, b in zip(keys, keys[1:] + keys[:1]):
            self.add(f"long_break_{a}_{b}", Chamfer(self.edge, edges_between=(side[a], side[b])))
        # the holes' mouths: the counterbore's and the pin hole's on the clamp face, the screw hole's and the pin's on the camera face
        self.cbore_mouth = Chamfer(self.mouth, edges_between=(side["clamp"], self.counterbore.wall))
        self.screw_mouth = Chamfer(self.mouth, edges_between=(side["camera"], self.screw_hole.wall))
        self.anti_twist_mouths()
        self.port("camera", self.body.side["camera"], load="up")  # the camera presses into its face: up, in the machined axes
        self.port("tripod_screw", self.screw_hole, hardware=self.screw)  # 1/4-20 UNC, into the camera's socket
        self.port("clamp_a", self.body.side["bevel_a"], load=(1, 0, -1))  # the jaw presses in and toward the camera
        self.port("clamp_b", self.body.side["bevel_b"], load=(-1, 0, -1))

    def anti_twist(self):
        """The anti-twist pin's hole, H7: the pin is pressed in flush with the clamp face."""
        self.pin_hole = Holes(fit(self.pin_d, "close"), at=[(0 * mm, self.pin_offset)]).through(
            self.body.side["clamp"])
        self.port("pin", self.pin_hole, hardware=self.pin_bolt())

    def anti_twist_mouths(self):
        side = self.body.side
        self.pin_mouth_clamp = Chamfer(self.mouth, edges_between=(side["clamp"], self.pin_hole.wall))
        self.pin_mouth_camera = Chamfer(self.mouth, edges_between=(side["camera"], self.pin_hole.wall))

    def pin_bolt(self):
        return Bolt(name="DOWEL_3", d=self.pin_d, head_d=self.pin_d, head_h=0 * mm, nut_af=self.pin_d, nut_h=0 * mm)

    def pin_shear(self):
        """The anti-twist pin's shear stress in MPa when the camera's weight turns it about the screw
        (the plate tilted square: the whole weight at the centre of mass)."""
        torque = self.camera_kg * 9.81 * (self.com / mm) / 1000  # N m
        force = torque / (self.pin_offset / mm * 1e-3)  # N, at the pin
        return force / (3.14159265 / 4 * (self.pin_d / mm) ** 2)  # N/mm2

    def checks(self):
        head_h = self.screw.head_h + 0.4 * mm
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("Arca-Swiss: 45deg bevels (run = rise), a land of 2mm or more under them, a flat of 3mm or more above",
                    self.land >= 2 * mm and self.thick - self.land - self.bevel >= 3 * mm)
        yield check("stock: a 50mm wide, 95mm long flat bar of the plate's thickness (and the lip's) holds the plate, 5mm or more of margin a side to clamp, the thickness its own",
                    CLAMP_WIDTH + 2 * 5 * mm <= STOCK_W and self.stock_t == self.thick + self.lip
                    and self.length + 4 * mm <= STOCK_L)
        yield check("setups: one or two (three at most, typical)", 1 <= (1 + (self.lip > 0 * mm)) <= 2)
        yield check("the counterbore and its screw sit inside the clamp face's flat (28mm), 3mm of flat or more each side",
                    self.cbore_d <= CLAMP_WIDTH - 2 * self.bevel - 2 * 3 * mm)
        yield check("the counterbore takes the 1/4-20 head below the clamp face, 3mm of plate or more left under it",
                    self.cbore_d == 11 * mm and self.cbore_d > self.screw.head_d and self.thick - head_h >= 3 * mm)
        yield check("the screw hole is ISO 273 medium for 6mm screws (6.6mm), clear of the 6.35mm screw",
                    clearance(self.screw) == 6.6 * mm and clearance(self.screw) > self.screw.d)
        yield check("pocket depth: the counterbore and the screw hole each at most 4 times their diameter (typical)",
                    head_h <= 4 * self.cbore_d and self.thick <= 4 * clearance(self.screw))
        yield check("edges broken 0.2 to 0.5mm, the holes' mouths 0.2 to 0.5mm",
                    0.2 * mm <= self.edge <= 0.5 * mm and 0.2 * mm <= self.mouth <= 0.5 * mm)
        yield from self.anti_twist_checks()

    def anti_twist_checks(self):
        yield check("pocket depth: the pin hole at most 4 times its diameter (typical)",
                    self.thick <= 4 * fit(self.pin_d, "close"))
        yield check("pin hole is H7 for a 3mm dowel: 0 to +10um over 3mm (ISO 286, [fits] close = 0.01mm)",
                    0 * mm <= fit(self.pin_d, "close") - self.pin_d <= 0.010 * mm + 1e-9 * mm)
        yield check("the pin stands 1 to 3mm out of the camera face, flush on the clamp face (a camera's hole is 3mm deep, assumed)",
                    1 * mm <= self.pin_len - self.thick <= 3 * mm)
        yield check("the pin's 20mm lever clears the counterbore: 3mm of plate or more between the two holes",
                    self.pin_offset - self.cbore_d / 2 - self.pin_d / 2 >= 3 * mm)
        yield check("anti-twist: the pin's shear stress, a 1.5kg camera tilted square, 60mm from the screw, is under 20 MPa",
                    self.pin_shear() < 20)
