"""The router's own parts: everything that is not the generic stage (lib/stage.py) and not a bought-in catalog part."""

from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import MKS_DLC32

from lib.stage import AXIS_Z, CARRIAGE_TOP, DEPTH, PLATE_T, Plate

GRID = [-125 * mm, -75 * mm, -25 * mm, 25 * mm, 75 * mm, 125 * mm]   # the table's M6 tapped grid, 50mm pitch
FIX = 160 * mm                                                       # the spoilboard's four M5 screws, in the margin
TABLE = 340 * mm
SPOIL_T = 12 * mm
CRADLE_H = 31 * mm      # the spindle cradle on the Z plate: the bore's centre is 31mm above the plate's top
BORE_Z = CARRIAGE_TOP + PLATE_T + CRADLE_H     # 56mm: the spindle's axis over the Z rails' plane
BRACKET_Y = (125 * mm, 235 * mm)
UP_R = 254.2 * mm          # the right upright's outer face
UP_L = -250 * mm           # the left upright's outer face (15mm thick: inner face at -235, the beam's end)
CAP_X = 35 * mm         # the two clamp caps, ± this along the spindle


class Table(Plate):
    """The Y table: the moving plate, 340 x 340 x 12, with a 6 x 6 grid of M6 taps (50mm pitch, 8mm deep) for work
    clamps and four M5 taps in its margin for the spoilboard. Stock 60mm plate (it carries the nut boss)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP + PLATE_T), normal="+z")
        self.grid = Holes(hole.tapped(M6), 8 * mm, at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
        self.fix = Holes(hole.tapped(M5), 10 * mm,
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)
        self.port("work", self.plane)


class Spoilboard(Part):
    """The sacrificial MDF spoilboard, 340 x 340 x 12 (the brief's: work is cut into it, clamps go through it): 36
    Ø6.6 holes over the table's M6 grid (a clamp's M6 screw goes through it into the table), four M5 countersunk
    screws in the margin outside the 300 x 300 working area. Cut on the machine itself, as its first job."""

    process = "cnc"
    material = "mdf"

    def build(self):
        self.board = Box(TABLE, TABLE, SPOIL_T)
        self.clamp = Holes(hole.clearance(M6), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.board.top)
        self.fix = Holes(hole.clearance(M5_FLAT, seat="countersink"),
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.board.top)
        self.access = Holes(10 * mm, at=[xyz(x=sx * 12.5 * mm, y=sy * 110 * mm) for sx in (-1, 1) for sy in (-1, 1)]).through(self.board.top)
        self.port("top", self.board.top)


class Workpiece(Part):
    """A block of work on the spoilboard, 300 x 300 x `height`: what the tool must clear (an envelope, not a design)."""

    process = "none"
    material = "mdf"
    height: Length = 50 * mm

    def build(self):
        self.block = Box(300 * mm, 300 * mm, self.height)
        self.port("top", self.block.top)


class ZPlate(Plate):
    """The Z plate: the moving plate with a cradle for the spindle, one piece (stock 100mm: nut boss 50 + plate 12 + cradle
    31). The cradle is a 106 x 84 x 31 block with a Ø52 groove (the spindle's clamp diameter) in its top; two caps
    clamp the spindle down with M5 screws into the cradle (the taps at ±35 along the spindle, ±34 across)."""

    ACCESS_XS = (12.5 * mm, 37.5 * mm, 62.5 * mm)

    def build(self):
        super().build()
        top = CARRIAGE_TOP + PLATE_T
        self.cradle = Box(106 * mm, 84 * mm, CRADLE_H).at(0 * mm, 0 * mm, top)
        self.groove_face = Datum.frame(at=(-53 * mm, 0 * mm, BORE_Z), normal="-x")
        self.groove = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=BORE_Z)]).through(self.groove_face)
        self.cap_plane = Datum.frame(at=(0 * mm, 0 * mm, BORE_Z), normal="+z")
        for tag, sx in (("a", -1), ("b", 1)):
            setattr(self, f"cap_taps_{tag}", Holes(hole.tapped(M5), 20 * mm,
                                                  at=[xyz(x=sx * CAP_X, y=-34 * mm), xyz(x=sx * CAP_X, y=34 * mm)]
                                                  ).through(self.cap_plane))
        self.port("saddle", self.cradle.top)


class ClampCap(Part):
    """A spindle clamp cap, 36 x 84 x 31 with a Ø52 half-bore in its underside and two M5 counterbored screws (±34 across)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(36 * mm, 84 * mm, CRADLE_H)
        self.face = Datum.frame(at=(-18 * mm, 0 * mm, 0 * mm), normal="-x")
        self.half = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=0 * mm)]).through(self.face)
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=0 * mm, y=-34 * mm), xyz(x=0 * mm, y=34 * mm)]).through(self.body.top)


class Spindle(Part):
    """A 500W 52mm DC spindle with an ER11 collet nut (a bought part; sizes ASSUMED from vendor listings, not a datasheet):
    a Ø52 x 150mm body, nose at z = 0, the ER11 nut Ø19 x 17 below it with a Ø6 collet bore. The tool's tip is 52mm
    below the nose (nut 17 + 35 stick-out). The real spindle weighs about 1.1 to 1.2kg; this solid weighs less."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Cylinder(26 * mm, 150 * mm)
        self.nut = Cylinder(9.5 * mm, 17 * mm).at(0 * mm, 0 * mm, -17 * mm)
        self.collet = Holes(hole.bore(6.1 * mm, fit="slide"), 30 * mm).through(self.nut.bottom)


class EndMill(Part):
    """A 6mm end mill, 50mm long (assumed: a 1/8 inch shank would also fit the ER11): tip at z = 0, shank up to z = 50."""

    process = "none"
    material = "steel"

    def build(self):
        self.shank = Cylinder(3 * mm, 50 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("tip", self.tip_frame)


class ChainEnvelope(Part):
    """The drag chain's swept envelope, not a chain: a mini 10 x 15mm chain (bend radius 18, assumed) lying flat on the beam's
    top, fixed at the middle of the travel, its far end on the X plate; its loop swings ±(150 + 18) along the beam."""

    process = "none"
    material = "petg"

    def build(self):
        self.box = Box(340 * mm, 14 * mm, 51 * mm)


class XPlate(Plate):
    """The X plate: the moving plate, 245 tall with four M5 taps for the Z bed's floor (±24 across, ±112 along)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP + PLATE_T), normal="+z")
        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)


class Upright(Part):
    """The left gantry upright, a 15 x 160 x 345 plate (stock 15mm plate, one setup plus a flip): four M5 counterbored
    holes from its outside into the beam's end, eight M5 taps on its outside for the two foot brackets."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(15 * mm, 160 * mm, 345 * mm).at(UP_L + 7.5 * mm, 180 * mm, 0 * mm)
        self.face = Datum.frame(at=(UP_L, 0 * mm, 0 * mm), normal="-x")
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                at=[xyz(y=y, z=z) for y in (144 * mm, 164 * mm) for z in (229.5 * mm, 321.5 * mm)]
                                ).through(self.face)
        self.bracket_taps_a = Holes(hole.tapped(M5), 12 * mm,
                                    at=[xyz(y=137 * mm, z=24 * mm), xyz(y=113 * mm, z=24 * mm)]).through(self.face)
        self.bracket_taps_b = Holes(hole.tapped(M5), 12 * mm,
                                    at=[xyz(y=247 * mm, z=24 * mm), xyz(y=223 * mm, z=24 * mm)]).through(self.face)


class Bracket(Part):
    """A foot bracket, 6061 angle 40 x 45 x 8, 50 wide: two M5 screws through the upright (horizontal), two down into the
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




class Base(Part):
    """The base plate, 590 x 532 x 12 (stock 12mm plate; the biggest piece sent out): eight M5 taps for the Y bed's floor, eight
    for the foot brackets, four M4 taps for the controller tray. On six stick-on feet."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(590 * mm, 532 * mm, 12 * mm).at(5 * mm, 6 * mm, -12 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.y_taps = Holes(hole.tapped(M5), 10 * mm,
                            at=[xyz(x=sx * 60 * mm, y=sy * y) for y in (120 * mm, 230 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.top)
        for tag, side, x in (("r", 1, UP_R + 26 * mm), ("l", -1, UP_L - 26 * mm)):
            for i, y in enumerate(BRACKET_Y):
                setattr(self, f"bracket_taps_{tag}{i}", Holes(hole.tapped(M5), 10 * mm,
                                                             at=[xyz(x=x, y=y - 12 * mm), xyz(x=x, y=y + 12 * mm)]).through(self.top))
        self.tray_taps = Holes(hole.tapped(M4), 8 * mm,
                               at=[xyz(x=-235 * mm + sx * 42 * mm, y=-100 * mm + sy * 55 * mm)
                                   for sx in (-1, 1) for sy in (-1, 1)]).through(self.top)


CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm,
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 pattern, kept)")


class ControllerTray(Part):
    """The controller's tray: 120 x 95 x 6 PETG, four 8mm standoffs (M3 heat-set inserts) under the 100 x 75 board,
    four M4 counterbored holes in the margin into the base. Printed flat (standoffs up); fits the 220 x 220 bed."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(120 * mm, 95 * mm, 6 * mm)
        pts = [xyz(x=sx * 41 * mm, y=sy * 31 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        self.posts = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each(pts)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        self.screws = Holes(hole.clearance(M4, seat="counterbore"),
                            at=[xyz(x=sx * 55 * mm, y=sy * 42 * mm) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plate.top)
        self.port("standoffs", self.inserts)
