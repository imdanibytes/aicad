"""The moving-gantry router's own pieces (parts/router.py): the Y beds and the gantry's foot plates (the stage's Bed and
Plate, adapted), the gantry's left upright, X's motor plate as the right upright, the Z plate's cradle and caps, the
spoilboard and the printed controller tray. Machine frame: x across (the beam), y front (-) to back (+), z up, the
base frame's underside at z = 0."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import MKS_DLC32

from lib.stage import CARRIAGE_TOP, PLATE_T, TOP, Bed, MotorPlate, Plate

# --- the machine's layout (mm, machine frame) ---
CROSS_T = 20 * mm           # the base frame: three HFS5-2080 lying flat, z 0 to 20
Y_Z = CROSS_T + 53 * mm     # the Y rails' plane: the Y beds (53 deep: the stage's DEPTH) on the cross members
XS = 235 * mm               # the Y beds' (and the foot plates') centre lines, x = ±XS
YC = 160 * mm               # the Y beds' centre (mid-stroke) in y; the gantry's foot plates sit there at y_pos 0
FOOT_W = 145 * mm           # a foot plate across (the stage Plate's width: MGN12H x 2 on rails 92 apart)
UP_IN = XS + FOOT_W / 2     # 307.5: the uprights' inner faces, the X beam's ends, the foot plates' outer edges
X_Y = 134 * mm              # the X rails' plane in y (gantry frame): X TOP 25 + Z DEPTH 53 + Z TOP 25 + cradle 31
SLAT_H = 40 * mm            # HFS5-2040 slats on edge
SPOIL_T = 18 * mm           # an 18mm MDF spoilboard (a stock sheet thickness)
SPOIL_TOP = CROSS_T + SLAT_H + SPOIL_T   # 78
SPOIL = 340 * mm            # the spoilboard square: the 300 x 300 working area and a 20mm margin
X_Z = SPOIL_TOP + 191 * mm  # the X rails' centre height: the tip 1mm into the spoilboard at Z's low end (measured)
FOOT_Z = CARRIAGE_TOP + PLATE_T / 2      # a foot plate's mid-thickness over the Y rails' plane (stage frame z)
EDGE_X = (-20 * mm, 20 * mm)             # the foot plates' edge taps along the travel (between the carriage screws)
UP_Z0 = 80 * mm             # the uprights' lower edge
SLATS = [-120 * mm, -40 * mm, 40 * mm, 120 * mm]   # the slats' centres in x (80 pitch: a hand between them)
CLAMP_YS = [-125 * mm, -75 * mm, -25 * mm, 25 * mm, 75 * mm, 125 * mm]  # the clamp holes along each slat
FIX_Y = 160 * mm
BRACKET_YS = (-130 * mm, 120 * mm)  # each slat's two brackets, over the front cross member's slot 0 and the mid's 3


def bracket_plan(i):
    """Slat i's brackets: the side they stand on (+1 its +x face) and, on the front and mid cross members, (y, slot).
    One bracket in each 60mm gap between slats at a y, so a hand reaches each: the last slat's on its -x side, moved
    to the other slots (its neighbour's stand in the same gap)."""
    if i == len(SLATS) - 1:
        return -1, ((-170 * mm, 2), (160 * mm, 1))
    return 1, ((-130 * mm, 0), (120 * mm, 3))            # the spoilboard's four countersunk M5, in its margin, on the outer slats
CRADLE_H = 31 * mm
CRADLE_L = 106 * mm
CRADLE_X = -22 * mm         # the cradle's centre along Z's plate: its lower face at the plate's lower end (-75)
BORE_Z = TOP + CRADLE_H     # 56: the spindle's axis over the Z rails' plane
CAP_X = 35 * mm
CLAMP_Y = 34 * mm


class YBed(Bed):
    """A Y bed: the stage's machined 6061 bed (a 14mm floor, two 28mm ribs, the screw's trench), 593mm long, lying
    along y on the three cross members; its floor's M5 counterbored holes (in the trench, ±24 across) go down into
    HNTT5-5 T-nuts in the cross members' top slots, at the local x in MOUNTS (the slots' y less YC)."""

    MOUNTS = (-330 * mm, -310 * mm, -40 * mm, -20 * mm, 205 * mm, 225 * mm)

    def build(self):
        super().build()
        for i, x in enumerate(self.MOUNTS):      # one Holes a screw: each meets its own T-nut (screw_fits pairs them)
            for j, sy in enumerate((-1, 1)):
                setattr(self, f"mounts{i}{j}", Holes(hole.clearance(M5, seat="counterbore", recess=2.4 * mm),
                                                     at=[xyz(x=x, y=sy * self.mount_y)]).through(self.floor_plane))


class FootPlate(Plate):
    """A gantry foot plate: the stage's moving plate (145 x 150 x 12 on four MGN12H, the SFU1204 nut's boss under it),
    with two M5 taps 12 deep in its outer edge for its upright's screws. SIDE +1: the outer edge is the local +y face
    (the left side, turned 90deg), -1 the -y face (the right)."""

    SIDE = 1

    def build(self):
        super().build()
        edge = self.SIDE * self.width / 2
        self.edge = Datum.frame(at=(0 * mm, edge, FOOT_Z), normal="+y" if self.SIDE > 0 else "-y")
        self.edge_taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=x, y=edge, z=FOOT_Z) for x in EDGE_X]
                               ).through(self.edge)


class RightFootPlate(FootPlate):
    """The right foot plate: its edge taps in the local -y face."""

    SIDE = -1


class Upright(Part):
    """The gantry's left upright, a 15mm 6061 plate 150 wide (y 85 to 235, gantry frame) from z 80 to the beam's top
    + 10: four M5 counterbored from its outside into the X beam's -x end, two M5 into the left foot plate's outer edge.
    Stock 15mm plate, one setup and a flip."""

    process = "cnc"
    material = "aluminium_6061"
    x_in: Length = -307.5 * mm
    axis_z: Length = 269 * mm

    def build(self):
        top = self.axis_z + 70 * mm
        self.body = Box(15 * mm, 150 * mm, top - UP_Z0).at(self.x_in - 7.5 * mm, YC, UP_Z0)
        self.face = Datum.frame(at=(self.x_in - 15 * mm, 0 * mm, 0 * mm), normal="-x")
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                at=[xyz(y=y, z=self.axis_z + dz) for y in (144 * mm, 164 * mm)
                                    for dz in (-46 * mm, 46 * mm)]).through(self.face)
        self.foot_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                 at=[xyz(y=YC + x, z=Y_Z + FOOT_Z) for x in EDGE_X]).through(self.face)


class XMotorPlate(MotorPlate):
    """X's motor plate, the gantry's right upright: the stage's NEMA 23 plate (card-made), 15mm, from z 80 to the beam's
    top + 70, with two M5 counterbored from its motor side into the right foot plate's outer edge."""

    foot_ya: Length = 0 * mm     # the foot screws in the stage's frame: y (machine z less X_Z), z (X_Y less machine y)
    foot_za: Length = 0 * mm
    foot_zb: Length = 0 * mm

    def build(self):
        super().build()
        self.foot_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                 at=[xyz(y=self.foot_ya, z=self.foot_za), xyz(y=self.foot_ya, z=self.foot_zb)]
                                 ).through(self.motor_face)


class XPlate(Plate):
    """The X plate: the moving plate, 245 tall, with four M5 taps for the Z bed's floor (±24 across, ±112 along)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)


class ZPlate(Plate):
    """The Z plate with the spindle's cradle (from the example, the cradle moved 22mm down the plate so its lower face
    is the plate's lower end: the spindle 22mm lower, so the Z bed's lower end clears 70mm of work). A 106 x 84 x 31
    block with a Ø52 groove; two caps clamp the spindle with M5 into it."""

    ACCESS_XS = (12.5 * mm, 37.5 * mm, 62.5 * mm)

    def build(self):
        super().build()
        self.cradle = Box(CRADLE_L, 84 * mm, CRADLE_H).at(CRADLE_X, 0 * mm, TOP)
        self.saddle_frame = Datum.frame(at=(CRADLE_X - CRADLE_L / 2, 0 * mm, BORE_Z), normal="-x")
        self.groove = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=BORE_Z)]).through(self.saddle_frame)
        self.cap_plane = Datum.frame(at=(0 * mm, 0 * mm, BORE_Z), normal="+z")
        for tag, sx in (("a", -1), ("b", 1)):
            setattr(self, f"cap_taps_{tag}", Holes(hole.tapped(M5), 20 * mm,
                                                  at=[xyz(x=CRADLE_X + sx * CAP_X, y=-CLAMP_Y),
                                                      xyz(x=CRADLE_X + sx * CAP_X, y=CLAMP_Y)]
                                                  ).through(self.cap_plane))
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


class Spoilboard(Part):
    """The sacrificial 18mm MDF spoilboard, 340 x 340, on six HFS5-2040 slats: work is clamped with M5 step clamps
    into T-nuts slid in the slats' top slots, through a 4 x 6 grid of Ø5.5 holes over the slots (50mm along each
    slat, the slats 80 apart); four M5 countersunk screws in its margin into T-nuts in the outer slats. Cut on the
    machine itself, as its first job (surfaced flat)."""

    process = "cnc"
    material = "mdf"

    def build(self):
        self.board = Box(SPOIL, SPOIL, SPOIL_T)
        self.clamp = Holes(hole.clearance(M5), at=[xyz(x=x, y=y) for x in SLATS for y in CLAMP_YS]
                           ).through(self.board.top)
        for i, (sx, sy) in enumerate([(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]):
            setattr(self, f"fix{i}", Holes(hole.clearance(M5_FLAT, seat="countersink", recess=3.5 * mm),
                                           at=[xyz(x=sx * SLATS[-1], y=sy * FIX_Y)]).through(self.board.top))
        # Ø8 access holes over the slats' bracket screws (each slat's +x side, on the front and mid cross members)
        self.access = Holes(8 * mm, at=[xyz(x=x + bracket_plan(i)[0] * 22 * mm, y=y) for i, x in enumerate(SLATS)
                                        for y, _ in bracket_plan(i)[1]]
                            ).through(self.board.top)


CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm,
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 "
                            "pattern, kept)")
TRAY_X = 62 * mm            # the tray's M4 along its length, outside the board's 100
TRAY_Y = 30 * mm            # and across: on the back cross member's outer slots (±30)


class ControllerTray(Part):
    """The controller's tray: 140 x 95 x 6 PETG, four 6mm standoffs (M3 heat-set inserts) under the 100 x 75 board,
    four M4 counterbored holes beside the board into HNTT5-4 T-nuts in the back cross member's outer slots. Printed
    flat, standoffs up (fits the 220 x 220 bed whole)."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(140 * mm, 95 * mm, 6 * mm)
        pts = [xyz(x=sx * 41 * mm, y=sy * 31 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        self.posts = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each(pts)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        for k, (sx, sy) in enumerate([(sx, sy) for sx in (-1, 1) for sy in (1, -1)]):   # one Holes a T-nut
            setattr(self, f"screws{k}", Holes(hole.clearance(M4, seat="counterbore"),
                                              at=[xyz(x=sx * TRAY_X, y=sy * TRAY_Y)]).through(self.plate.top))
        self.port("standoffs", self.inserts)
