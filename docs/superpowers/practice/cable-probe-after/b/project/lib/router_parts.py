"""The router's own parts: everything that is neither the generic stage (lib/stage.py) nor a bought part from
`aicad.parts` (the spindle, the cutter, the drag chain, the feet and the controller board are catalogue parts)."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import C3D_201, FERRULE_05, FERRULE_15, JST_XH, MKS_DLC32, collet, stickout

from lib.stage import TOP, Plate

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
    """The X plate: the moving plate, 245 tall, with four M5 taps for the Z bed's floor (±24 across, ±112 along)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)


class Upright(Part):
    """The left gantry upright, a 15 x 160 plate as tall as the beam's top (stock 15mm plate, one setup and a flip):
    four M5 counterbored from its outside into the beam's end, four M5 taps on its outside for the two foot brackets.
    Its outer face at x = `x`; the beam's axis `axis_z` over the base."""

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


SPEED = replace(CONTROLLER, name="SPEED_100x75", parts_h=35 * mm,
                source="assumed: a 48V 500W PWM speed controller for the DC52, 100 x 75mm with its heat sink 35mm tall, "
                       "on the controller's 82 x 62 hole pattern (no maker's drawing: the kit's is sold bare)")


class _Tray(Part):
    """A board's tray: 120 x 95 x 6 PETG, four 8mm standoffs (M3 heat-set inserts) under a 100 x 75 board, four M4
    counterbored holes in its margin into the base. Printed flat (standoffs up)."""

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


class ControllerTray(_Tray):
    """The controller's tray. Its board's six cable terminals are its ports (a board's connectors are not ports): along
    the board's +x edge (55mm out), each 2.5mm off it (57.5) and 19.6mm up (6mm over the board), n +x, the cable arriving
    against it: a cable ending on the board's edge touches the board, which turns reads as a collision: a ferrule into a screw terminal for each motor and a
    3-pin JST XH header for each limit switch. Where on the board they stand is assumed (the brief's board has no
    drawing): 12mm apart across the edge, in this order from the +y side."""

    TERMINALS = (("y_lim", 36, JST_XH), ("y_motor", 24, FERRULE_05), ("z_lim", 12, JST_XH),
                 ("z_motor", 0, FERRULE_05), ("x_lim", -12, JST_XH), ("x_motor", -24, FERRULE_05))

    def build(self):
        super().build()
        for name, y, hw in self.TERMINALS:
            setattr(self, f"{name}_frame", Datum.frame(at=(57.5 * mm, y * mm, 19.6 * mm), normal="+x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class SpeedTray(_Tray):
    """The speed controller's tray: the same 120 x 95 x 6, its one terminal the spindle's: a ferrule (FERRULE_15) into
    the controller's screw terminal, on the board's +y edge (40mm out), 2.5mm off it, n +y."""

    def build(self):
        super().build()
        self.spindle_frame = Datum.frame(at=(-30 * mm, 42.5 * mm, 19.6 * mm), normal="+y")
        self.port("spindle", self.spindle_frame, hardware=FERRULE_15)
