"""The router's own parts: everything that is neither the generic stage (lib/stage.py) nor a bought part from
`aicad.parts` (the spindle, the cutter, the drag chain, the feet and the controller board are catalogue parts)."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import C3D_201, FERRULE_05, FERRULE_15, JST_XH, MKS_DLC32, EndMill, collet, drag_chain, stickout

from lib.electrics import JST_XH3, TRAY_PWR

from lib.stage import CARRIAGE_TOP, TOP, Plate, tap

GRID = [-125 * mm, -75 * mm, -25 * mm, 25 * mm, 75 * mm, 125 * mm]   # the table's M6 tapped grid, 50mm pitch
FIX = 160 * mm                                                       # the spoilboard's four M5 screws, in its margin
TABLE = 340 * mm            # the table and the spoilboard: the 300 x 300 working area and a 20mm margin
SPOIL_T = 12 * mm
CRADLE_H = 31 * mm          # the spindle's cradle on the Z plate: the bore's centre 31mm over the plate's top
CRADLE_L = 106 * mm         # along the spindle
BORE_Z = TOP + CRADLE_H     # 56mm: the spindle's axis over the Z rails' plane
CAP_X = 35 * mm             # the two clamp caps, ± this along the spindle from the cradle's centre
COLLET = collet("ERM11")    # the DC52's collet
DESIGN_STICKOUT = stickout(C3D_201, COLLET)   # 45.5mm: the #201 the layout's heights are set for (X_Z, the tip)
CLAMP_Y = 34 * mm           # each cap's two M5, ± this across the spindle
BRACKET_Y = (125 * mm, 235 * mm)   # the foot brackets along y, on each upright


class Table(Plate):
    """The Y table: the moving plate, 340 x 340 x 12, with a 6 x 6 grid of M6 taps (50mm pitch, 8mm deep) for work
    clamps and four M5 taps in its margin for the spoilboard. Stock 62mm plate (it carries the nut's boss)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.grid = Holes(*tap(M6, 8 * mm), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
        self.fix = Holes(*tap(M5, 10 * mm),
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)
        # R2 fix F2: the spoilboard's screws are short-engagement allowed in YStage, which drives them, not here


class Spoilboard(Part):
    """The sacrificial MDF spoilboard, 340 x 340 x 12: work is cut into it and clamps go through it, 36 Ø6.6 holes
    over the table's M6 grid; four M5 countersunk screws in the margin outside the 300 x 300 working area; four Ø10
    holes over the Y rails' screws the table's own access holes uncover. Cut on the machine itself, as its first job."""

    process = "cnc"
    material = "mdf"
    shop = "self"  # R2: cut on the machine as its first job: the CNC lints' recommended line is its error line

    def build(self):
        self.board = Box(TABLE, TABLE, SPOIL_T)
        self.clamp = Holes(hole.clearance(M6), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.board.top)
        self.fix = Holes(hole.clearance(M5_FLAT, seat="countersink"),
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.board.top)
        self.access = Holes(10 * mm, at=[xyz(x=sx * 12.5 * mm, y=sy * 110 * mm) for sx in (-1, 1)
                                         for sy in (-1, 1)]).through(self.board.top)


def cradle_x(cutter, insert=None) -> Length:
    """Where the spindle's cradle sits along Z's plate (its centre, + up the plate) for `cutter` in the ERM11: an
    EndMillSpec, held as deep as the collet holds it or `insert` deep (EndMill(insert=): how deep its shank sits), or
    an EndMill (its own spec, collet and insert); its stickout less the #201's, so the tip ends where the layout puts
    a #201's (1mm into the spoilboard at Z's low end) whichever cutter is chosen. A #102 (20.1mm out) brings it 25.4mm
    down the plate (its lower end 3.4mm past the plate's), a C3D_211 (57mm) 11.5mm up. R1 batch 9: the three
    after-probes each moved it by hand; R2 H2 (the R2 after-probe's stuck point 3): a deeper grip moved nothing."""
    if isinstance(cutter, EndMill):
        return cutter.stickout - DESIGN_STICKOUT
    held = None if insert is None or insert.value == 0 else insert
    return stickout(cutter, COLLET, held) - DESIGN_STICKOUT


class ZPlate(Plate):
    """The Z plate: the moving plate with a cradle for the spindle, one piece (stock 100mm: the nut's boss 50, the
    plate 12, the cradle 31). The cradle is a 106 x 84 x 31 block with a Ø52 groove (the spindle's clamp band) in its
    top, along the travel, its centre `cradle_x` along the plate (`cradle_x(cutter)`: it follows the cutter's
    stickout); two caps clamp the spindle down with M5 into the cradle (taps at ±35 along the spindle from the
    cradle's centre, ±34 across). Its `saddle` is the cradle's lower face on the groove's axis, n down the spindle:
    the spindle's clamp band's lower edge sits there (`joint(self.plate.saddle, self.spindle.clamp)`)."""

    ACCESS_XS = (12.5 * mm, 37.5 * mm, 62.5 * mm)
    cradle_x: Length = 0 * mm

    def build(self):
        super().build()
        cx = self.cradle_x
        self.cradle = Box(CRADLE_L, 84 * mm, CRADLE_H).at(cx, 0 * mm, TOP)
        self.saddle_frame = Datum.frame(at=(cx - CRADLE_L / 2, 0 * mm, BORE_Z), normal="-x")
        self.groove = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=BORE_Z)]).through(self.saddle_frame)
        self.cap_plane = Datum.frame(at=(0 * mm, 0 * mm, BORE_Z), normal="+z")
        for tag, sx in (("a", -1), ("b", 1)):
            setattr(self, f"cap_taps_{tag}", Holes(*tap(M5, 20 * mm),
                                                  at=[xyz(x=cx + sx * CAP_X, y=-CLAMP_Y),
                                                      xyz(x=cx + sx * CAP_X, y=CLAMP_Y)]).through(self.cap_plane))
        self.port("saddle", self.saddle_frame)


class ClampCap(Part):
    """A spindle clamp cap, 36 x 84 x 31 6061, a Ø52 half-bore in its underside, two M5 counterbored (±34 across)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(36 * mm, 84 * mm, CRADLE_H)
        self.face = Datum.frame(at=(-18 * mm, 0 * mm, 0 * mm), normal="-x")
        self.half = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=0 * mm)]).through(self.face)
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=0 * mm, y=-CLAMP_Y), xyz(x=0 * mm, y=CLAMP_Y)]).through(self.body.top)


class XPlate(Plate):
    """The X plate: the moving plate, 245 tall, with four M5 taps for the Z bed's floor (±24 across, ±112 along).
    W1 Task 9b: in its back face, two M4 taps for the chain's riser and two for the cable mast."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        # R2 fix F: tapped through the 12mm plate (was a 7mm thread over a 2.5mm skin): Z's M5x16 engage 9.5mm, its
        # short-engagement allowed in XStage, which drives them (R2 fix F2: a variant reusing this plate drives its own)
        self.z_taps = Holes(hole.tapped(M5), at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1)
                                                 for sy in (-1, 1)]).through(self.plane)
        self.back = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
        # R2 fix F: tapped through, so the riser's M4x16 engage 10mm, 2·d
        self.riser_taps = Holes(hole.tapped(M4), at=[xyz(x=x, y=RISER_TAPS_Y) for x in RISER_TAPS_X]
                                ).through(self.back)
        self.mast_taps = Holes(*tap(M4, 10 * mm), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)


CHAIN_SPEC = "IGUS_08_30_R48"  # X's chain: R48 for the spindle cable's 5 x 9mm, 30mm wide for both cables
CHAIN = drag_chain(CHAIN_SPEC)
SLOT_ZS = 0 * mm            # electrical probe: the limit switch's cable's slot, between the other two
SLOT_Z = 11 * mm            # the Z cable's slot across the chain from its middle (cables_ok(x.chain): stack's layout,
                            # | CF10_4G15C | sep | CF10_4X05C |: it moves if the chain or its cables change)
BACK_TAPS = (100 * mm, 115 * mm)   # X's plate's back-face taps for the mast, up X's y (its top edge at 122.5)
RISER_TAPS_Y = 107.5 * mm   # and for the riser, 15mm under the top edge
RISER_TAPS_X = (-52 * mm, -14 * mm)  # along X from the plate's centre (the riser's: its port at the plate's place)
MAST_X = 52.5 * mm          # the mast's post along X from the plate's centre


class ChainRiser(Part):
    """W1 Task 9b: the 6061 riser under X's chain's moving bracket, jointed to it (`seat` on `chain.moving`: the
    chain's mount, which turns proves clear of the chain's whole sweep once): a 6mm shelf under the bracket's 66mm,
    from the plate's back face to the chain's far side, on a 6mm leg down the plate's back face with two M4 into it
    (their heads on the leg's face toward the beam: the key comes in between the chain's runs), and a pad 60mm
    behind the bracket with the junction for Z's motor cable on it (`z_join`, a JST_XH pair, n along the run: the
    stock lead ends there, the chain cable goes on straight into the bracket on its slot). The igus bracket on the
    shelf is bought, not modelled. In the chain's frame at its moving port: u along the runs, v across (+v toward
    the beam's back), w up off the beam. `plate_v` is the plate's back face across, `screw_w` the screws' height
    (XStage derives both from its layout)."""

    process = "cnc"
    material = "aluminium_6061"
    plate_v: Length = -39.5 * mm
    screw_w: Length = -58.15 * mm

    def build(self):
        h, w = CHAIN.outer_h.value * mm, CHAIN.outer_w.value * mm
        under = -h / 2  # the run's underside, the port at its section's middle
        far = w / 2  # the chain's far side
        self.shelf = Box(66 * mm, far - self.plate_v, 6 * mm).at(-33 * mm, (far + self.plate_v) / 2, under - 6 * mm)
        leg_w = under - 6 * mm - (self.screw_w - 14 * mm)
        self.leg = Box(66 * mm, 6 * mm, leg_w).at(-33 * mm, self.plate_v + 3 * mm, self.screw_w - 14 * mm)
        self.pad = Box(12 * mm, 12 * mm, 4.5 * mm).at(-60 * mm, SLOT_Z, under)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("seat", self.seat_frame)
        self.back = Datum.frame(at=(0 * mm, self.plate_v + 6 * mm, 0 * mm), normal="+y")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=x, z=self.screw_w) for x in RISER_TAPS_X]
                            ).through(self.back)
        self.z_join_frame = Datum.frame(at=(-60 * mm, SLOT_Z, 0 * mm), normal="+x")
        self.port("z_join", self.z_join_frame, hardware=JST_XH)
        # electrical probe: a second pad, 100mm behind the bracket, and the junction for Z's limit switch's cable on it
        # (a JST_XH 3-pin: the switch's cable lands here, a chain cable goes on through the bracket on its own slot)
        # on a tongue off the shelf's far end (x -66 to -116, 24 across), past the plate's left edge (x -75), so the
        # switch's cable reaches it around the plate and not through the riser
        self.tongue = Box(51 * mm, 24 * mm, 6 * mm).at(-91.5 * mm, SLOT_ZS, under - 6 * mm)
        self.pad2 = Box(12 * mm, 12 * mm, 4.5 * mm).at(-100 * mm, SLOT_ZS, under)
        self.zs_join_frame = Datum.frame(at=(-100 * mm, SLOT_ZS, 0 * mm), normal="+x")
        self.port("zs_join", self.zs_join_frame, hardware=JST_XH3)


class CableMast(Part):
    """W1: a 6061 post up X's plate's back face beside Z's motor (two M4 into the plate, their heads toward the
    beam) and a shelf over the motor, 112mm deep, the spindle cable's clip under it (W2: an HT_MB4A screwed into its
    underside, XStage's `sp_clip`, 40mm off the spindle's axis, not over it: see the shelf below; its span rises and
    falls with Z, a straight line). In X's frame, placed at the plate's place."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.post = Box(15 * mm, 182.5 * mm, 12 * mm).at(MAST_X, 183.75 * mm, 1 * mm)  # X's y 92.5 to 275
        # W2: 14.5mm higher and 40mm further along -x than W1's, for the clip 40mm off the spindle's axis (XStage's
        # `sp_clip`, whose 28mm footprint must lie on the shelf: the shelf ends 55mm off the axis, so 41mm at most):
        # the cable turns its R49.5 up from the spindle into the clip's 28mm straight and on to the chain at every Z
        self.shelf = Box(115 * mm, 8 * mm, 112 * mm).at(2.5 * mm, 271 * mm, 1 * mm)
        self.back = Datum.frame(at=(0 * mm, 0 * mm, 1 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)


class Upright(Part):
    """The left gantry upright, a 15 x 160 plate as tall as the beam's top (stock 15mm plate, one setup and a flip):
    four M5 counterbored from its outside into the beam's end, four M5 taps on its outside for the two foot brackets.
    Its outer face at x = `x`; the beam's axis `axis_z` over the base. W2: the chain cables' clip on its inner face
    behind the beam is the router's (`drop`, an HT_MB4A screwed into it)."""

    process = "cnc"
    material = "aluminium_6061"
    x: Length = -250 * mm
    axis_z: Length = 272.5 * mm
    height: Length = 342.5 * mm

    def build(self):
        self.body = Box(15 * mm, 160 * mm, self.height).at(self.x + 7.5 * mm, 180 * mm, 0 * mm)
        self.face = Datum.frame(at=(self.x, 0 * mm, 0 * mm), normal="-x")
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                at=[xyz(y=y, z=self.axis_z + dz) for y in (144 * mm, 164 * mm)
                                    for dz in (-46 * mm, 46 * mm)]).through(self.face)
        for tag, y in zip("ab", BRACKET_Y):
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5),  # R2 fix F: through, the M5x16 engage 2·d
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))


class FootBracket(Part):
    """A foot bracket, 6061 angle 40 x 45 x 8, 50 wide: two M5 through the upright (horizontal), two down into the
    base. Local x outward from the upright, z up."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.foot = Box(40 * mm, 50 * mm, 8 * mm).at(20 * mm, 0 * mm, 0 * mm)
        self.leg = Box(8 * mm, 50 * mm, 45 * mm).at(4 * mm, 0 * mm, 0 * mm)
        self.down = Holes(hole.clearance(M5, seat="counterbore"),
                          at=[xyz(x=26 * mm, y=-12 * mm), xyz(x=26 * mm, y=12 * mm)]).through(self.foot.top)
        self.across = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(y=-12 * mm, z=24 * mm), xyz(y=12 * mm, z=24 * mm)]).through(self.leg.right)


CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm,
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 "
                            "pattern, kept)")


class ControllerTray(Part):
    """The controller's tray: 120 x 95 x 6 PETG, four 8mm standoffs (M3 heat-set inserts) under the 100 x 75 board,
    four M4 counterbored holes in its margin into the base. Printed flat (standoffs up)."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(120 * mm, 95 * mm, 6 * mm)
        pts = [xyz(x=sx * 41 * mm, y=sy * 31 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        self.posts = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each(pts)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        self.screws = Holes(hole.clearance(M4, seat="counterbore"),
                            at=[xyz(x=sx * 55 * mm, y=sy * 42 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plate.top)
        self.port("standoffs", self.inserts)
        # W1: the board's terminals (Decision 18: a board's connectors are no ports; its screw terminals are this
        # example's, no drawing places them) for the chain cables, at its back edge (the tray's +x: its holes 82mm
        # apart from 4mm in at its front, on a 100mm board, so 55mm from the tray's middle), 2mm off the edge and 2.4mm
        # over the board, as the plotter's; each n back along its cable (the tray's +x, the world's +y)
        pcb = 12 * mm + CONTROLLER.thickness.value * mm  # the tray's plate and standoffs, 6 + 6, then the board
        # electrical probe: the spindle's ferrule terminal is gone (its cable goes to the speed controller, not the board);
        # the limit switches' three JST_XH 3-pin on the back edge and the east edge, the spindle's PWM and the driver bus
        # on the back edge's west end
        for name, x, y, n, kind in (("z_motor", 57 * mm, -13 * mm, "+x", FERRULE_05),
                                    ("y_motor", 57 * mm, -22 * mm, "+x", FERRULE_05),  # W1 Step 7: Y's, beside them
                                    ("x_limit", 57 * mm, -4 * mm, "+x", JST_XH3),
                                    ("z_limit", 57 * mm, 5 * mm, "+x", JST_XH3),
                                    ("pwm", 57 * mm, 14 * mm, "+x", JST_XH3),
                                    ("drv_pwr", 57 * mm, 25 * mm, "+x", TRAY_PWR),
                                    ("y_limit", 40 * mm, -39.5 * mm, "-y", JST_XH3),  # the east edge, toward Y's switch
                                    ("x_motor", -47 * mm, -21 * mm, "-x", FERRULE_05)):  # X's, at the front edge
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, pcb + 2.4 * mm), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=kind)
