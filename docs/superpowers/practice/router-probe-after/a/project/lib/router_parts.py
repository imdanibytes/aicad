"""The router's own parts: everything that is neither the generic ball-screw stage (lib/stage.py, copied from aicad's
examples/router) nor a bought part from `aicad.parts`. ZPlate, ClampCap, XPlate, ControllerTray and CONTROLLER follow
examples/router/lib/router_parts.py; the Y sides, the gantry's uprights and brackets, the frame's foot blocks and the
fixed spoilboard are this design's.

Machine frame (parts/router.py): the frame's 4040 cross members' top at z = 0, the spindle's axis at x = 0 and, with
the gantry mid-travel, y = 0; X along +x, Y along +y (the motors at the back, +y), Z up.
"""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import MKS_DLC32

from lib.stage import CARRIAGE_TOP, TOP, Bed, MotorPlate, Plate, Stage

# --- heights (machine frame, mm) ---
DEPTH = 53 * mm             # a stage's bed: the rails' plane over its floor (lib/stage.py's DEPTH)
Y_RAIL_Z = DEPTH            # the Y beds' floors on the cross members' top (z 0): their rails' plane
Y_TOP = Y_RAIL_Z + TOP      # 78mm: the Y plates' top, where the gantry's uprights stand
SPOIL_T = 25 * mm           # the MDF spoilboard (25mm sheet, a common stock size: assumed); 18mm put X's plate's
                            # lower edge into the left Y plate at X's -x end (turns)
SPOIL_TOP = SPOIL_T         # on the cross members' top
SPOIL = 360 * mm            # the spoilboard: the 300 x 300 working area and a 30mm margin

# --- the gantry (y relative to the spindle's axis, which the gantry carries) ---
YC = 180 * mm               # the Y plates' centre behind the spindle: under the uprights (y 100..260)
UP_Y0, UP_Y1 = 100 * mm, 260 * mm   # the uprights' extent in y (the X motor plate's, examples/router)
BRK_Y = 180 * mm            # the four foot brackets, one each side of each upright, at the plates' centre
OUT_HS, IN_HS = 20 * mm, 8 * mm     # an outer bracket's screws ± this along y, an inner one's (offset: the
                                    # outer and inner taps share the 15mm upright, 12mm deep each)
XB = 255 * mm               # the Y beds' axes at x = ±XB
UP_L = -250 * mm            # the left upright's outer face (inner -235: the X beam's end)
UP_R = 244.7 * mm           # the X motor plate's outer face (its inner 229.7), the right upright

# --- the frame ---
MEMBER_Y = (-120 * mm, 20 * mm, 165 * mm, 330 * mm)  # the 4040 cross members' axes, clear of the BK10s and BF10s;
                                                     # the front one 120 in: the six feet share the load (feet_ok)
MEM_X0, MEM_X1 = -400 * mm, 325 * mm                 # their ends (the left reaches under the Y chain's tray)
CHAIN_X = -355 * mm         # the Y drag chain's centre line (outside the left Y plate's edge, -327.5)
CTRAY_X0, CTRAY_X1 = -395 * mm, -336 * mm            # the chain's printed tray on the members' top
CTRAY_Y0, CTRAY_Y1 = -180 * mm, 500 * mm
CTRAY_T = 8 * mm            # a 60 x 8 6061 flat bar (a printed, fdm.split tray is refused as a DragChain's tray=)
MEM_Z = -20 * mm                                     # their axis: tops at z 0
TNUT_HALF = 10 * mm         # a 4040's two top slots, ±10 from its axis

# --- the Z plate's cradle and caps (examples/router) ---
CRADLE_H = 31 * mm
CRADLE_L = 106 * mm
CRADLE_X = -22 * mm         # the cradle's centre along Z's travel, 22mm down the Z plate from examples/router's: the
                            # spindle sits 22mm lower, so X's beam (and Z's bed under it) rise 22mm over the work
BORE_Z = TOP + CRADLE_H
CAP_X = 35 * mm
CLAMP_Y = 34 * mm

def one_each(part, name, spec, pts, face):
    """One Holes per point (name0, name1, ...): each screw into its own T-nut. screw_fits pairs one through hole with
    one into hole, and a T-nut is a part of its own, so a pattern of 16 holes cannot go into 16 nuts at once."""
    for k, p in enumerate(pts):
        setattr(part, f"{name}{k}", Holes(spec, at=[p]).through(face))
    return len(pts)


GRID = [-125 * mm, -75 * mm, -25 * mm, 25 * mm, 75 * mm, 125 * mm]   # the spoilboard's M6 insert grid

# An M6 knife-thread insert for MDF (E-Z Lok style): aicad's catalogue has heat-set inserts only. Assumed: an 8mm
# hole, 12mm long, a 2mm wall (typical of M6 wood inserts; check yours).
M6_WOOD = Insert(name="M6_WOOD", bolt=M6, hole_d=8 * mm, depth=12 * mm, min_wall=2 * mm)


class YBed(Bed):
    """A Y side's bed (lib/stage.py's Bed), lengthened 95mm to the front so it rests on all four cross members, with
    four M5 counterbored holes over each member (two along the member's top slots, ±16 across the trench, clear of
    the screw) down into T-nuts. MOUNT_XS: the members' positions along the bed (its centre at y = YC)."""

    MOUNT_XS = tuple(y - YC for y in MEMBER_Y)

    def build(self):
        super().build()
        pts = [xyz(x=x + sx * TNUT_HALF, y=sy * 16 * mm) for x in self.MOUNT_XS for sx in (-1, 1) for sy in (-1, 1)]
        # a deep counterbore (7.2 of the 14mm floor): an M5x12 then takes 5.2mm of a T-nut's 6mm (no stock length
        # fits a standard 5.2mm counterbore: x12 engages 3.2, x16 bottoms out in the slot)
        one_each(self, "fs", hole.clearance(M5, cbore=(10 * mm, 7.2 * mm)), pts, self.floor_plane)


class GantryPlate(Plate):
    """A Y side's moving plate, 160 long: the gantry's foot. Two pairs of M5 taps for the foot brackets of the upright
    standing on it: the outer bracket's at local y = `out_y` (±OUT_HS along), the inner's at `in_y` (±IN_HS)."""

    out_y: Length = 21 * mm
    in_y: Length = -46 * mm
    chain_taps: Length = 0 * mm     # > 0: two M4 taps this deep in the outer side (+y) for the Y chain's mount

    def build(self):
        super().build()
        if self.chain_taps > 0 * mm:
            self.side = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="+y")
            self.side_taps = Holes(hole.tapped(M4), self.chain_taps, at=[xyz(x=x, z=CARRIAGE_TOP + 6 * mm)
                                                                         for x in (45 * mm, 65 * mm)]
                                   ).through(self.side)
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.out_taps = Holes(hole.tapped(M5), 10 * mm, at=[xyz(x=sx * OUT_HS, y=self.out_y) for sx in (-1, 1)]
                              ).through(self.plane)
        self.in_taps = Holes(hole.tapped(M5), 10 * mm, at=[xyz(x=sx * IN_HS, y=self.in_y) for sx in (-1, 1)]
                             ).through(self.plane)


class YSide(Stage):
    """One side of the gantry's Y: the stage's fixed parts (lib/stage.py, own_slide=False): bed, rails, screw on its
    BK10/BF10, coupler, motor and its plate. The machine places two, and places the moving plates, carriages and nuts
    itself, so that one Slide moves both plates and the gantry (aicad refuses a Slide made outside the sub-assembly
    holding its part)."""

    own_slide = False
    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 160 * mm
    plate_width: Length = 145 * mm
    left_ext = 95 * mm
    out_y: Length = 21 * mm
    in_y: Length = -46 * mm

    def make_bed(self, lay):
        return YBed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                    bk_x=lay["x_bk"], bf_x=lay["x_bf"])

    def make_plate(self):
        return GantryPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y,
                           out_y=self.out_y, in_y=self.in_y)


class ZPlate(Plate):
    """The Z plate (examples/router): the moving plate with a cradle for the spindle (a Ø52 groove, the clamp band),
    two caps clamping it with M5. Its `saddle` is the cradle's lower face on the groove's axis."""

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


class XPlate(Plate):
    """The X plate: the moving plate, 245 tall, with four M5 taps for the Z bed's floor (±24 across, ±112 along)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)


class XMotorPlate(MotorPlate):
    """X's motor plate, which is also the gantry's right upright (15mm 6061): down to the right Y plate, two M5 taps
    in its outer face and two in its inner face for the foot brackets. In X's stage frame: y is the machine's z less
    X_Z, z is X_Y less the machine's y. `foot_y`: the brackets' height (stage y); `brk_z`: their centre (stage z)."""

    foot_y: Length = 0 * mm
    brk_z: Length = 0 * mm

    def build(self):
        super().build()
        self.out_taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.foot_y, z=self.brk_z + s * OUT_HS)
                                                            for s in (-1, 1)]).through(self.motor_face)
        self.inner_face = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="-x")
        self.in_taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.foot_y, z=self.brk_z + s * IN_HS)
                                                           for s in (-1, 1)]).through(self.inner_face)


class Upright(Part):
    """The gantry's left upright, a 15 x 160 6061 plate (stock 15mm plate) from the left Y plate's top to over the X
    beam: four M5 counterbored from its outside into the beam's end, two M5 taps in each face for its foot brackets.
    Built in the gantry's frame (y from the spindle's axis), its outer face at x = `x`."""

    process = "cnc"
    material = "aluminium_6061"
    x: Length = UP_L
    axis_z: Length = 225.9 * mm
    z0: Length = Y_TOP

    def build(self):
        top = self.axis_z + 70 * mm
        self.body = Box(15 * mm, UP_Y1 - UP_Y0, top - self.z0).at(self.x + 7.5 * mm, (UP_Y0 + UP_Y1) / 2, self.z0)
        self.face = Datum.frame(at=(self.x, 0 * mm, 0 * mm), normal="-x")
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                at=[xyz(y=y, z=self.axis_z + dz) for y in (144 * mm, 164 * mm)
                                    for dz in (-46 * mm, 46 * mm)]).through(self.face)
        zb = self.z0 + 24 * mm
        self.out_taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=BRK_Y + s * OUT_HS, z=zb) for s in (-1, 1)]
                              ).through(self.face)
        self.inner_face = Datum.frame(at=(self.x + 15 * mm, 0 * mm, 0 * mm), normal="+x")
        self.in_taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=BRK_Y + s * IN_HS, z=zb) for s in (-1, 1)]
                             ).through(self.inner_face)


class FootBracket(Part):
    """A gantry foot bracket, 6061 angle 40 x 45 x 8, 60 wide: two M5 across into the upright, two down into the Y
    plate (± `hs` along it). Local x outward from the upright, z up."""

    process = "cnc"
    material = "aluminium_6061"
    hs: Length = OUT_HS

    def build(self):
        self.foot = Box(40 * mm, 60 * mm, 8 * mm).at(20 * mm, 0 * mm, 0 * mm)
        self.leg = Box(8 * mm, 60 * mm, 45 * mm).at(4 * mm, 0 * mm, 0 * mm)
        self.down = Holes(hole.clearance(M5, seat="counterbore"),
                          at=[xyz(x=26 * mm, y=-self.hs), xyz(x=26 * mm, y=self.hs)]).through(self.foot.top)
        self.across = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(y=-self.hs, z=24 * mm), xyz(y=self.hs, z=24 * mm)]).through(self.leg.right)


class FootBlock(Part):
    """A foot block on a cross member's end, 25 (along the member) x 40 x 40 6061: four M5 counterbored from its outer
    face into the 4040's four end taps; a Sorbothane hemisphere (PSA) stuck under it. Local: its inner face (on the
    member's end) at x = 0, the block toward -x, centred on the member's axis."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(25 * mm, 40 * mm, 40 * mm).at(-12.5 * mm, 0 * mm, -20 * mm)
        self.outer = Datum.frame(at=(-25 * mm, 0 * mm, 0 * mm), normal="-x")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(y=sy * 10 * mm, z=sz * 10 * mm) for sy in (-1, 1) for sz in (-1, 1)]
                            ).through(self.outer)


class Spoilboard(Part):
    """The sacrificial MDF spoilboard, 360 x 360 x 25, fixed to the frame (the gantry moves over it): a 6 x 6 grid of
    M6 knife-thread inserts (50mm pitch) for hold-down clamps, six M5 socket screws (counterbored 14.5mm) into T-nuts in the cross
    members' top slots (outside the 300 x 300 working area on x, ±165). Its first job: facing itself flat."""

    process = "cnc"
    material = "mdf"

    def build(self):
        self.board = Box(SPOIL, SPOIL, SPOIL_T)
        self.clamp = Holes(hole.insert(M6_WOOD), at=[xyz(x=x, y=y) for x in GRID for y in GRID]
                           ).through(self.board.top)
        # counterbored to 10.5mm over the board's underside (no countersunk length fits the MDF and a T-nut): an M5x16
        # takes 5.5mm of the nut
        one_each(self, "fix", hole.clearance(M5, cbore=(10 * mm, SPOIL_T - 10.5 * mm)),
                 [xyz(x=sx * 165 * mm, y=y + TNUT_HALF) for sx in (-1, 1) for y in MEMBER_Y[:3]], self.board.top)


class ChainTray(Part):
    """The Y drag chain's tray: 59 x 680 x 8 6061 flat bar on the cross members' top, outside the left Y bed; the chain's
    lower run lies on it. An M5 counterbored hole over each member's outer top slot, outside the chain (x -387).
    (First drawn printed and fdm.split in five: DragChain(tray=) takes one part, not a split, so it is a bar.)"""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(CTRAY_X1 - CTRAY_X0, CTRAY_Y1 - CTRAY_Y0, CTRAY_T).at(
            (CTRAY_X0 + CTRAY_X1) / 2, (CTRAY_Y0 + CTRAY_Y1) / 2, 0 * mm)
        one_each(self, "screws", hole.clearance(M5, seat="counterbore"),
                 [xyz(x=-387 * mm, y=y + TNUT_HALF) for y in MEMBER_Y], self.plate.top)


class ChainMount(Part):
    """The Y drag chain's moving end on the gantry: PETG, printed on its +x face (print_direction -x, so its counterbores
    open upward and the web grows straight up from the bed): a web across the
    chain's end (x -369..-327.5, 8 thick) and a leg on the left Y plate's outer side, two M4 counterbored into the
    plate's side taps. Built in the gantry's frame (mid-travel), the chain's moving end at y = `end_y`, its link's
    height 84 to 103.3 over the members (measured: ychain.moving, ychain.bbox). The chain's own end bracket bolts to
    the web (its holes are not in aicad's chain: not modelled)."""

    process = "fdm"
    material = "petg"
    print_direction = (-1, 0, 0)
    end_y: Length = 220 * mm

    def build(self):
        y0 = self.end_y - 8 * mm
        self.web = Box(41.6 * mm, 8 * mm, 26 * mm).at(-348.3 * mm, y0 + 4 * mm, 80 * mm)
        self.leg = Box(8 * mm, 40 * mm, 40 * mm).at(-331.5 * mm, y0 + 20 * mm, 66 * mm)
        self.outer = Datum.frame(at=(-335.5 * mm, 0 * mm, 0 * mm), normal="-x")
        self.screws = Holes(hole.clearance(M4, seat="counterbore"),
                            at=[xyz(y=YC + x, z=Y_RAIL_Z + CARRIAGE_TOP + 6 * mm) for x in (45 * mm, 65 * mm)]
                            ).through(self.outer)


CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm,
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 "
                            "pattern, kept)")


class ControllerTray(Part):
    """The controller's tray: 130 x 95 x 6 PETG, four 8mm standoffs (M3 heat-set inserts) under the 100 x 75 board,
    four M4 counterbored holes into T-nuts in the rear cross member's two top slots (±10 across it). Printed flat
    (standoffs up)."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(130 * mm, 95 * mm, 6 * mm)
        pts = [xyz(x=sx * 41 * mm, y=sy * 31 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        self.posts = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each(pts)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        one_each(self, "screws", hole.clearance(M4, seat="counterbore"),
                 [xyz(x=sx * 58 * mm, y=sy * TNUT_HALF) for sx in (-1, 1) for sy in (-1, 1)], self.plate.top)
        self.port("standoffs", self.inserts)
