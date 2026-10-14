"""The router's own parts: everything that is neither the generic stage (lib/stage.py) nor a bought part from
`aicad.parts` (the spindle, the cutter, the drag chain, the feet and the controller board are catalogue parts)."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import C3D_201, FERRULE_05, FERRULE_15, JST_XH, MKS_DLC32, collet, drag_chain, stickout

from lib.stage import CARRIAGE_TOP, TOP, Plate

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
        self.grid = Holes(hole.tapped(M6), 8 * mm, at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
        self.fix = Holes(hole.tapped(M5), 10 * mm,
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)


class Spoilboard(Part):
    """The sacrificial MDF spoilboard, 340 x 340 x 12: work is cut into it and clamps go through it, 36 Ø6.6 holes
    over the table's M6 grid; four M5 countersunk screws in the margin outside the 300 x 300 working area; four Ø10
    holes over the Y rails' screws the table's own access holes uncover. Cut on the machine itself, as its first job."""

    process = "cnc"
    material = "mdf"

    def build(self):
        self.board = Box(TABLE, TABLE, SPOIL_T)
        self.clamp = Holes(hole.clearance(M6), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.board.top)
        self.fix = Holes(hole.clearance(M5_FLAT, seat="countersink"),
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.board.top)
        self.access = Holes(10 * mm, at=[xyz(x=sx * 12.5 * mm, y=sy * 110 * mm) for sx in (-1, 1)
                                         for sy in (-1, 1)]).through(self.board.top)


def cradle_x(cutter) -> Length:
    """Where the spindle's cradle sits along Z's plate (its centre, + up the plate) for `cutter` (an EndMillSpec) in
    the ERM11: its stickout less the #201's, so the tip ends where the layout puts a #201's (1mm into the spoilboard
    at Z's low end) whichever cutter is chosen. A #102 (20.1mm out) brings it 25.4mm down the plate (its lower end
    3.4mm past the plate's), a C3D_211 (57mm) 11.5mm up. R1 batch 9: the three after-probes each moved it by hand."""
    return stickout(cutter, COLLET) - DESIGN_STICKOUT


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
            setattr(self, f"cap_taps_{tag}", Holes(hole.tapped(M5), 20 * mm,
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
        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)
        self.back = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
        self.riser_taps = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=x, y=RISER_TAPS_Y) for x in RISER_TAPS_X]
                                ).through(self.back)
        self.mast_taps = Holes(hole.tapped(M4), 10 * mm, at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)


CHAIN_SPEC = "IGUS_08_30_R48"  # X's chain: R48 for the spindle cable's 5 x 9mm, 30mm wide for both cables
CHAIN = drag_chain(CHAIN_SPEC)
SLOT_Z = 11 * mm            # the Z cable's slot across the chain from its middle (cables_ok(x.chain): stack's layout,
                            # | CF10_4G15C | sep | CF9_3X014 | sep | CF10_4X05C |: it moves if the chain or its cables
                            # change)
SLOT_L = 1 * mm             # the Z limit switch's cable's slot, between them (a first guess: cables_ok's layout says)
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
        # cable probe: the Z limit switch's cable's clip, on a taller pad in its slot (the cable's centre 3mm over it: its last arc dips toward it)
        self.pad_l = Box(6 * mm, 8 * mm, under * -1 - 3 * mm).at(-60 * mm, SLOT_L, under)
        self.zl_frame = Datum.frame(at=(-60 * mm, SLOT_L, 0 * mm), normal="+x")
        self.port("zl", self.zl_frame)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("seat", self.seat_frame)
        self.back = Datum.frame(at=(0 * mm, self.plate_v + 6 * mm, 0 * mm), normal="+y")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=x, z=self.screw_w) for x in RISER_TAPS_X]
                            ).through(self.back)
        self.z_join_frame = Datum.frame(at=(-60 * mm, SLOT_Z, 0 * mm), normal="+x")
        self.port("z_join", self.z_join_frame, hardware=JST_XH)


class CableMast(Part):
    """W1: a 6061 post up X's plate's back face beside Z's motor (two M4 into the plate, their heads toward the
    beam) and a shelf over the motor, the spindle cable's clip under the shelf straight over the spindle (its span
    rises and falls with Z, a straight line: 80mm of slack). In X's frame, placed at the plate's place."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.post = Box(15 * mm, 165 * mm, 12 * mm).at(MAST_X, 175 * mm, 1 * mm)  # X's y 92.5 to 257.5
        self.shelf = Box(75 * mm, 8 * mm, 98 * mm).at(22.5 * mm, 256.5 * mm, 1 * mm)
        self.back = Datum.frame(at=(0 * mm, 0 * mm, 1 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)
        self.clip_frame = Datum.frame(at=(0 * mm, 247.5 * mm, 89 * mm), normal="-z")
        self.port("clip", self.clip_frame)


UPRIGHT_CLIPS = {"sp_top": (4.5 * mm, 205 * mm), "z_top": (3.5 * mm, 245 * mm)}  # each cable's radius and its y on
# the upright's inner face: behind the beam (its back face at y 187: X_Y + the stage's DEPTH), 20 to 40mm apart
# cable probe: the X limit's cable comes off the beam's underside (the beam ends on this face) and drops from
# (radius, y, z) under it
UPRIGHT_LOW = {"xl_face": (2 * mm, 154 * mm, 150 * mm),
               # the Z limit's: R20 is tighter than the others, so its span sinks into the beam's back edge if the clip
               # is far below it: just under the beam's top, where the cable's level run meets its first bend
               "zl_top": (2 * mm, 225 * mm, 322 * mm)}


class Upright(Part):
    """The left gantry upright, a 15 x 160 plate as tall as the beam's top (stock 15mm plate, one setup and a flip):
    four M5 counterbored from its outside into the beam's end, four M5 taps on its outside for the two foot brackets.
    Its outer face at x = `x`; the beam's axis `axis_z` over the base. W1 Task 9b: a clip for each chain cable on its
    inner face behind the beam (`UPRIGHT_CLIPS`: the cable's centre its radius off the face, n down the face: the
    cable comes off the beam's top and drops down the face to the base)."""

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
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))
        for name, (r, y) in UPRIGHT_CLIPS.items():
            setattr(self, f"{name}_frame", Datum.frame(at=(self.x + 15 * mm + r, y, self.height - 42.5 * mm),
                                                       normal="-z"))
            self.port(name, getattr(self, f"{name}_frame"))
        for name, (r, y, z) in UPRIGHT_LOW.items():
            setattr(self, f"{name}_frame", Datum.frame(at=(self.x + 15 * mm + r, y, z), normal="-z"))
            self.port(name, getattr(self, f"{name}_frame"))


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
        for name, x, y, n, kind in (("z_motor", 57 * mm, -13 * mm, "+x", FERRULE_05),
                                    ("z_limit", 57 * mm, -20.5 * mm, "+x", JST_XH),   # cable probe: the limits' 3-pin XH
                                    ("x_limit", 57 * mm, -25.5 * mm, "+x", JST_XH),
                                    ("y_motor", 57 * mm, -32 * mm, "+x", FERRULE_05),  # W1 Step 7: Y's, by them
                                    ("y_limit", 40 * mm, -39.5 * mm, "-y", JST_XH),    # the right edge, toward the table
                                    ("x_motor", -47 * mm, -21 * mm, "-x", FERRULE_05)):  # X's, at the front edge
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, pcb + 2.4 * mm), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=kind)
