"""The router's own parts: everything that is neither the generic stage (lib/stage.py) nor a bought part from
`aicad.parts` (the spindle, the cutter, the drag chain, the feet and the controller board are catalogue parts)."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.cards import Source, sourced
from aicad.core.units import Quantity
from aicad.parts import C3D_201, JST_VH, MKS_DLC32, EndMill, collet, drag_chain, stickout

from lib.mains_box import CASE_SCREWS
from lib.stage import CARRIAGE_TOP, TOP, Plate, tap

Y_DOG_Y = 164 * mm          # the Y dog's middle across Y (world x -164: on the table's overhang, beside the bed)
Y_DOG_FRONT = 90.6 * mm     # its ramp's foot along Y from the table's middle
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


# W3 Task 11: the dogs that strike the X and Y switches' roller levers, each its own 6061 part screwed to its moving
# plate's underside (a dog machined in the plate made it no plate superelement: tip_ok banded X's and Y's plates): a
# 30deg ramp rising DOG_H off the plate, then a flat (the trips bed's form, tests/w3_trips_bed.py), DOG_W across, its
# two M3 counterbored in the flat's far end, past where the roller rides before the hard stop
DOG_H, DOG_W, DOG_RAMP = 5 * mm, 12 * mm, 30 * deg
DOG_FLAT = 30 * mm
DOG_LAND = 0.5 * mm  # the ramp's foot stands off the plate this much: no knife edge (cnc-acute-edge)
DOG_SCREWS = (15 * mm, 25 * mm)  # the dog's two M3 along the flat from the ramp's top


def dog_screws(front, toward, mid):
    """The dog's two screws' points on its plate (x along the travel, y across): along its flat from the ramp's top."""
    import math
    top = front.value + toward * DOG_H.value / math.tan(math.radians(DOG_RAMP.value))
    return [xyz(x=(top + toward * d.value) * mm, y=mid) for d in DOG_SCREWS]


def dog_sketch(front, toward, flat):
    """The dog's section on a frame whose n is -y (u along +x, v along +z): its ramp's foot at `front` along the
    travel, rising `toward` the plate's middle (+1 or -1 along x) over DOG_H / tan(DOG_RAMP) (its first DOG_LAND
    cut square: a step off the plate, no knife edge), then `flat` long, standing DOG_H off the plate's face toward
    -z (the moving plate's underside, which faces its bed)."""
    import math
    tan = math.tan(math.radians(DOG_RAMP.value))
    r, a = DOG_H.value / tan, DOG_LAND.value / tan
    f, k, w = front.value, toward, flat.value
    pts = [(f + k * a, 0.0), (f + k * a, -DOG_LAND.value), (f + k * r, -DOG_H.value), (f + k * (r + w), -DOG_H.value),
           (f + k * (r + w), 0.0)]
    area = sum(u0 * v1 - u1 * v0 for (u0, v0), (u1, v1) in zip(pts, pts[1:] + pts[:1]))
    if area < 0:  # counterclockwise in (u, v)
        pts.reverse()
    return Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts])


class Table(Plate):
    """The Y table: the moving plate, 340 x 340 x 12, with a 6 x 6 grid of M6 taps (50mm pitch, 8mm deep) for work
    clamps and four M5 taps in its margin for the spoilboard. Stock 62mm plate (it carries the nut's boss)."""

    def build(self):
        super().build()
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
        self.grid = Holes(*tap(M6, 8 * mm), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
        self.fix = Holes(*tap(M5, 10 * mm),
                         at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)
        # W3 Task 11: the Y switch's dog's two M3 taps in the underside's overhang (beside the bed)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
        self.dog_taps = Holes(*tap(M3, 8 * mm), at=dog_screws(Y_DOG_FRONT, -1, Y_DOG_Y)).through(self.under)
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
        self.allow("hole-edge", on=self.groove, reason="the spindle clamp's lower half-bore: a split bore, open at the "
                   "cap's joint by design (ClampCap.half is its upper half)")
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
        self.allow("hole-edge", on=self.half, reason="the spindle clamp's upper half-bore: a split bore, open at the "
                   "cradle's joint by design")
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
        # W3 Task 11: the X switch's dog's two M3 taps in the back face under the beam, at the low end
        self.dog_taps = Holes(*tap(M3, 8 * mm), at=dog_screws(X_DOG_FRONT, 1, X_DOG_Y)).through(self.back)


class Dog(Part):
    """W3: a limit switch's dog, 6061, on its moving plate's underside (its `CARRIAGE_TOP` face): a 30deg ramp DOG_H
    deep rising `toward` the plate's middle from its foot at `FRONT` along the travel, then a DOG_FLAT flat, DOG_W
    across at `MID`; two M3 counterbored (6.5 x 3mm) up into the plate's taps. In its plate's frame (placed with it)."""

    process = "cnc"
    material = "aluminium_6061"
    FRONT, TOWARD, MID = 0 * mm, 1, 0 * mm

    def build(self):
        self.side = Datum.frame(at=(0 * mm, self.MID + DOG_W / 2, CARRIAGE_TOP), normal="-y")
        self.body = Extrude(dog_sketch(self.FRONT, self.TOWARD, DOG_FLAT).on(self.side), DOG_W)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP - DOG_H), normal="-z")
        self.screws = Holes(hole.clearance(M3, cbore=(6.5 * mm, 3 * mm)),
                            at=dog_screws(self.FRONT, self.TOWARD, self.MID)).through(self.under)


X_DOG_Y = -119.5 * mm       # the X dog's middle up X's y (world z 153: 3mm over the plate's lower edge, under the
                            # roller at its track's middle)
X_DOG_FRONT = -73 * mm      # its ramp's foot along X from the plate's middle (2mm in from its -x end)


class XDog(Dog):
    """X's dog: its ramp toward +x from 2mm inside the plate's -x end (the low end)."""
    FRONT, TOWARD, MID = X_DOG_FRONT, 1, X_DOG_Y


class YDog(Dog):
    """Y's dog: on the table's overhang beside the bed, its ramp toward -x from the high end (the back)."""
    FRONT, TOWARD, MID = Y_DOG_FRONT, -1, Y_DOG_Y
CHAIN_SPEC = "IGUS_08_30_R48"  # X's chain: R48 for the spindle cable's 5 x 9mm, 30mm wide for both cables
CHAIN = drag_chain(CHAIN_SPEC)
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
    behind the bracket with the junction for Z's motor cable on it (`z_join`, a JST_VH pair, n along the run: the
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
        self.port("z_join", self.z_join_frame, hardware=JST_VH)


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
        # W3 Task 11: the X switch's block on its inner face under the beam, two M4 tapped through
        self.inner = Datum.frame(at=(self.x + 15 * mm, 0 * mm, 0 * mm), normal="+x")
        self.xsw_taps = Holes(hole.tapped(M4), at=[xyz(y=XSW_BLOCK_Y, z=z) for z in XSW_BLOCK_ZS]).through(self.inner)
        for tag, y in zip("ab", BRACKET_Y):
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5),  # R2 fix F: through, the M5x16 engage 2·d
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))

    def drawing(self):
        """M9b: the bed screws' lower row from the foot, and a section along the upper row through their counterbores
        (both in its own axes; the drawing's automatic ordinates locate every hole too)."""
        yield Dim.distance(self.body.bottom, "bed_screws[0]", view="top")
        yield Section("A", plane="z", at=self.axis_z + 46 * mm, view="top")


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


# the MKS DLC32's layout (its holes and connectors, from its 90 x 70 corner) centred on the brief's larger outline:
# a replace() of length and width alone kept them on the 90 x 70 corner, so the holes sat 4mm from two edges and 14
# and 9mm from the others, the board 5 and 2.5mm off its tray's middle, and its Ø8 wells cut through its side
_GROW = ((100 - 90) / 2 * mm, (75 - 70) / 2 * mm)
CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm,
                     holes=tuple((sourced(x + _GROW[0], x.source), sourced(y + _GROW[1], y.source))
                                 for x, y in MKS_DLC32.holes),
                     ports=tuple(replace(p, at=(p.at[0] + _GROW[0], p.at[1] + _GROW[1])) for p in MKS_DLC32.ports),
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 "
                            "pattern, kept, centred: 9 and 6.5mm from its edges)")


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


# --- W3 Task 11: the bay's own parts ----------------------------------------------------------------------------------

PSU_LIFT = 70 * mm                           # the LRS-350's terminal end over the base (its strip down)
PSU_PANEL = (12 * mm, 135 * mm, PSU_LIFT + 215 * mm)   # the LRS-350's panel: thick (x), long (y), tall (z)
PSU_HOLES = tuple((y, PSU_LIFT + 107.5 * mm + z) for y in (-25 * mm, 25 * mm) for z in (-75 * mm, 75 * mm))  # y, z
PANEL_FIX = (-55 * mm, 55 * mm)              # its two M5 up into its bottom edge, along y


class PsuPanel(Part):
    """W3: the LRS-350-48's panel, 12 x 135 x 285 6061, standing on the base's right edge: the supply stands on its
    end against its inner face (-x), its terminal strip down, 70mm over the base (`PSU_LIFT`), held by four M4
    counterbored from the panel's outer face into the supply's base threads (its 150 x 50 pattern, Mean Well's),
    the panel by two M5 up through the base into its bottom edge. Origin at its bottom edge's middle, its outer face
    at x = +6. W4: the mains box on its outer face, four M5 tapped through (`mains_at`: their world (y, z); `at_y`
    the panel's own world y)."""

    process = "cnc"
    material = "aluminium_6061"
    at_y: Length = 0 * mm
    mains_at = CASE_SCREWS

    def build(self):
        t, w, h = PSU_PANEL
        self.body = Box(t, w, h)
        self.outer = Datum.frame(at=(t / 2, 0 * mm, 0 * mm), normal="+x")
        self.psu_screws = Holes(hole.clearance(M4, cbore=(8 * mm, 4.5 * mm)),  # an M4x10 engages 2.5 of its 3mm
                                at=[xyz(y=y, z=z) for y, z in PSU_HOLES]).through(self.outer)
        self.base_taps = Holes(*tap(M5, 14 * mm), at=[xyz(x=0 * mm, y=y) for y in PANEL_FIX]).through(self.body.bottom)
        # W4: the mains box's four M5, tapped through from its outer face (the box's world y, z less the panel's y)
        self.mains_taps = Holes(hole.tapped(M5), at=[xyz(y=y - self.at_y, z=z) for y, z in self.mains_at]
                                ).through(self.outer)


GOV_W, GOV_H = 91 * mm, 41 * mm   # the governor's width and height (KIT_GOVERNOR_500W's assumed box: GOVERNOR_SIZE)
STRAP_LEG = GOV_W / 2 + 2.5 * mm   # each strap's legs (4mm) from its middle, 0.5mm off the governor's sides
STRAP_FEET = GOV_W / 2 + 8 * mm    # each foot's M4 from the strap's middle, across the governor


class GovernorStrap(Part):
    """W3: a strap over the spindle's governor, which publishes no holes: a 20mm wide 6061 bridge, 0.5mm over its
    body's top and 0.5mm off each side, a foot out from each leg with an M4 into the base. Two of them hold it.
    Origin under its middle, x across the governor."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        inner, top = GOV_W / 2 + 0.5 * mm, GOV_H + 0.5 * mm
        self.bridge = Box(2 * inner + 8 * mm, 20 * mm, 4 * mm).at(0 * mm, 0 * mm, top)
        self.leg_a = Box(4 * mm, 20 * mm, top).at(-STRAP_LEG, 0 * mm, 0 * mm)
        self.leg_b = Box(4 * mm, 20 * mm, top).at(STRAP_LEG, 0 * mm, 0 * mm)
        self.foot_a = Box(11 * mm, 20 * mm, 5 * mm).at(-inner - 5.5 * mm, 0 * mm, 0 * mm)
        self.foot_b = Box(11 * mm, 20 * mm, 5 * mm).at(inner + 5.5 * mm, 0 * mm, 0 * mm)
        self.feet_top = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=-STRAP_FEET, y=0 * mm), xyz(x=STRAP_FEET, y=0 * mm)]
                            ).through(self.feet_top)


PWM2V = ("LC-LM358-PWM2V, a PWM to 0-10V converter module: supply 12 to 30V DC, PWM in 4.5 to 10V (its 5V jumper) "
         "or 12 to 24V at 1 to 3kHz, out 0 to 10V, 5% (tinycontrol's sheet, "
         "https://cdn.shopify.com/s/files/1/0672/9409/files/pwm_to_voltage.pdf); 33.14 x 33.02mm, 0.01kg "
         "(https://b2b.100mega.com/en/324346-tinycontrol-lc-lm358-pwm2v, which gives its supply as 12 to 15V); its "
         "supply current reads \"(> 100MA)\", no figure")
PWM2V_PORT = f"{PWM2V}; its terminals' places on its ends assumed (no drawing places them)"
PWM2V_SIZE = (33.14, 33.02, 15.0)   # mm; the height assumed (no drawing): its terminal blocks' 5.08mm class
# W3 fix batch 14: the module's own source, for the BOM (a part of the router's own: no catalogue spec)
PWM2V_SOURCE = Source("tinycontrol LC-LM358-PWM2V, PWM to voltage converter", "the sheet: supply, PWM input, output",
                      "maker", url="https://cdn.shopify.com/s/files/1/0672/9409/files/pwm_to_voltage.pdf",
                      note="its outline and weight from 100mega's listing; its terminals' places and type unpublished")


class PwmConverter(Part):
    """W3: the governor's 0-10V control from the board's PWM (the DLC32's J18 is PWM only, and the governor's input
    0-10V analog: wired fails a PWM output on an analog input): an LC-LM358-PWM2V module (`PWM2V`), on its 5V jumper.
    Its outline box, its terminals at mid-height (assumed: no drawing places them), its input block on its -x end:
    `dc_in` (12 to 30V, its draw unpublished) and `pwm` (a PWM input), its output block on its +x end: `out` (0 to
    10V analog). No holes are published: it sits on a 3M VHB pad (assumed: the router's choice). It weighs its
    listing's 10g. W3 fix batch 14: its source in the BOM (`bought_source`), and the pad and its terminals in GAPS
    (`not_checked`): nothing models the pad, and its terminal blocks are not named by its sheet, so its feed's
    terminal is not rated (the rated record lists it)."""

    process = "none"
    material = "pwm2v_module"
    bought_source = PWM2V_SOURCE
    not_checked = (("its mount: a 3M VHB pad under it (no holes are published), not modelled, so no check holds it "
                    "(the pad's area and hold, the base's surface prep)"),
                   ("its terminal blocks: their type, pitch and rating are not on its sheet, so its feeds' terminals "
                    "are not rated"))

    def own_density(self, name):
        if name != "pwm2v_module":
            return None
        x, y, z = PWM2V_SIZE
        return Quantity(10.0 / (x * y * z / 1000), "density")

    def build(self):
        x, y, z = (v * mm for v in PWM2V_SIZE)
        self.body = Box(x, y, z)
        self.dc_in_frame = Datum.frame(at=(-x / 2, -y / 4, z / 2), normal="-x")
        self.pwm_frame = Datum.frame(at=(-x / 2, y / 4, z / 2), normal="-x")
        self.out_frame = Datum.frame(at=(x / 2, 0 * mm, z / 2), normal="+x")
        self.port("dc_in", self.dc_in_frame, power=Power.into((12 * V, 30 * V), source=PWM2V_PORT))
        self.port("pwm", self.pwm_frame, power=Power.signal("in", form="pwm", source=PWM2V_PORT))
        self.port("out", self.out_frame, power=Power.signal("out", form="analog", volts=10 * V,
                                                            source=PWM2V_PORT))


# --- W3 Task 11: the limit switches' blocks ---------------------------------------------------------------------------

XSW_BLOCK = (-235 * mm, -200 * mm, 128 * mm, 144 * mm, 105 * mm, 142.35 * mm)  # world x, y, z spans: its +y face
# flush with the switch's back, where its contacts' cable leaves (+y) and turns down; W3 fix batch 14: its top 10mm
# under the switch's mounting face, where the switch's plate sits
XSW_BLOCK_Y = 136 * mm                         # its two M4 into the left upright, one over the other at this y
XSW_BLOCK_ZS = (112 * mm, 124 * mm)
D2HW_HOLE, D2HW_POST = 6.5 * mm, 3 * mm        # the D2HW -C's M3 and its post, each this far from its middle
SW_SLOT = 3 * mm  # W3 fix batch 14: each switch plate's slots, free along the travel (+/-1.5mm)
SW_PLATE_T = 10 * mm  # the X switch's plate: its 7mm tap for the switch's M3x12 (6.7mm engaged), drilled 8.5


class SwitchPlate(Part):
    """W3 fix batch 14: a switch's plate, 6061, set at assembly (`LimitSwitch(adjusted=True)`): the D2HW -C on its
    top (its M3 tap, `tap_at`, and the post's plain 3mm hole, `post_at`, the post locating it on the plate), the
    plate on two M3 counterbored through slots `SW_SLOT` free along its x (the travel), into its host's taps
    (`screws_at`): loosened, the plate and the switch slide together along the travel to trip where the trips
    record says. Origin at the switch's mounting point on its top face, the plate below it (`t` thick), `x0` to `x1`
    and `y0` to `y1`. A real machine's adjustable bracket: a tapped hole cannot be slotted, so the slots are the
    plate's and the switch's own hole and post stay round in it."""

    process = "cnc"
    material = "aluminium_6061"
    x0: Length = -10 * mm
    x1: Length = 10 * mm
    y0: Length = -10 * mm
    y1: Length = 10 * mm
    t: Length = SW_PLATE_T
    thread: Length = 7 * mm
    tap_at = (D2HW_HOLE, 0 * mm)
    post_at = (-D2HW_HOLE, 0 * mm)
    screws_at = ((0 * mm, -7 * mm), (0 * mm, 7 * mm))

    def build(self):
        self.body = Box(self.x1 - self.x0, self.y1 - self.y0, self.t).at((self.x0 + self.x1) / 2,
                                                                        (self.y0 + self.y1) / 2, -self.t)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.switch_holes()
        self.screws = Holes(hole.clearance(M3, seat="counterbore", slot=SW_SLOT, along="x"),
                            at=[xyz(x=x, y=y) for x, y in self.screws_at]).through(self.top)

    def switch_holes(self):
        """The switch's M3 tap and its post's hole in the plate's top."""
        tx, ty = self.tap_at
        px, py = self.post_at
        spec = tap(M3, self.thread) if self.thread.value + 1.5 < self.t.value else (hole.tapped(M3), None)
        self.sw_tap = Holes(*spec, at=[xyz(x=tx, y=ty)]).through(self.top)
        self.post_hole = Holes(3 * mm, 3 * mm, at=[xyz(x=px, y=py)]).through(self.top)


class XSwitchPlate(SwitchPlate):
    """W3 fix batch 14: the X switch's plate on its block's top, the slots along x (X's travel), its two M3 in front
    of the switch's case (-y), clear of the lever (y 123.8 to 127) and the dog's path (y 121 to 126). World-aligned,
    its origin at `X_SW`."""

    x0: Length = -18.1 * mm
    x1: Length = 16.9 * mm
    y0: Length = -12.3 * mm
    y1: Length = 3.7 * mm
    screws_at = ((-11.6 * mm, -7.8 * mm), (10.4 * mm, -7.8 * mm))


class ZSwitchPlate(SwitchPlate):
    """W3 fix batch 14: the Z switch's plate, 8mm, its slots along x (Z's travel), the switch's holes across it (y).
    Sheet metal round two: on Z's motor bracket's shelf, 8mm under the switch's mounting face (where the 12mm motor
    plate's step had it). Its two M3 (ISO 7380 button heads) go down through slots in a 3mm step behind it, 9.75mm
    behind the switch (y +/-9), into PEM nuts in the shelf 9.6mm clear of its bend: the step and the heads stay under
    Z's plate (its underside 13mm up), so the plate's hard stop is still the block's face at x -6.25, where the 12mm
    plate's was. In Z's frame, its origin at `Z_SW`."""

    STEP = (-15 * mm, 3 * mm)  # the step's far end along x and its thickness
    x0: Length = -6.25 * mm
    x1: Length = 5.75 * mm
    y0: Length = -16.25 * mm
    y1: Length = 16.25 * mm
    t: Length = 8 * mm
    thread: Length = 8 * mm
    tap_at = (0 * mm, -D2HW_HOLE)
    post_at = (0 * mm, D2HW_HOLE)
    screws_at = ((-9.75 * mm, -9 * mm), (-9.75 * mm, 9 * mm))

    def build(self):
        self.body = Box(self.x1 - self.x0, self.y1 - self.y0, self.t).at((self.x0 + self.x1) / 2,
                                                                        (self.y0 + self.y1) / 2, -self.t)
        x_end, step_t = self.STEP
        self.step = Box(self.x0 - x_end, self.y1 - self.y0, step_t).at((x_end + self.x0) / 2,
                                                                       (self.y0 + self.y1) / 2, -self.t)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.switch_holes()
        self.step_top = Datum.frame(at=(0 * mm, 0 * mm, step_t - self.t), normal="+z")
        self.screws = Holes(hole.clearance(M3, slot=SW_SLOT, along="x"),
                            at=[xyz(x=x, y=y) for x, y in self.screws_at]).through(self.step_top)


class XSwitchBlock(Part):
    """W3: the X switch's block, 6061, on the left upright's inner face under the beam (two M4 counterbored along x
    into it). W3 fix batch 14: the switch on its plate (`XSwitchPlate`, set along x on slots), the plate's two M3
    tapped into the block's top (`plate_taps`). Placed by its world spans (`XSW_BLOCK`); `sw_x`, `sw_y` the switch's
    middle."""

    process = "cnc"
    material = "aluminium_6061"
    sw_x: Length = -216.9 * mm
    sw_y: Length = 140.3 * mm

    def build(self):
        x0, x1, y0, y1, z0, z1 = XSW_BLOCK
        self.body = Box(x1 - x0, y1 - y0, z1 - z0).at((x0 + x1) / 2, (y0 + y1) / 2, z0)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, z1), normal="+z")
        self.plate_taps = Holes(*tap(M3, 10 * mm), at=[xyz(x=self.sw_x + x, y=self.sw_y + y)
                                                       for x, y in XSwitchPlate.screws_at]).through(self.top)
        self.face = Datum.frame(at=(x1, 0 * mm, 0 * mm), normal="+x")
        self.screws = Holes(hole.clearance(M4, seat="counterbore"),
                            at=[xyz(y=XSW_BLOCK_Y, z=z) for z in XSW_BLOCK_ZS]).through(self.face)


YSW_FOOT = 36 * mm  # W3 fix batch 14: the Y post's foot along y, for its two slots
YSW_SCREWS = (-10 * mm, 10 * mm)  # the foot's two M4 along y from the switch's middle


class YSwitchPost(Part):
    """W3: the Y switch's post, 6061, on the base under the table's overhang: a 10mm column whose -x face takes the
    D2HW_ROLLER on its side (an M3 tap, the post's 3mm hole), its lever up to the dog under the table, on a foot
    with two M4 counterbored into the base. W3 fix batch 14: the foot's two M4 pass slots `SW_SLOT` free along y (Y's
    travel): the post and its switch are set at assembly together. Origin at the column's face, on the base, at the
    switch's middle (y)."""

    process = "cnc"
    material = "aluminium_6061"
    sw_z: Length = 46.7 * mm

    def build(self):
        self.column = Box(10 * mm, 26 * mm, 55 * mm).at(5 * mm, 0 * mm, 0 * mm)
        self.foot = Box(12 * mm, YSW_FOOT, 8 * mm).at(16 * mm, 0 * mm, 0 * mm)
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-x")
        self.sw_tap = Holes(*tap(M3, 7 * mm), at=[xyz(y=D2HW_HOLE, z=self.sw_z)]).through(self.face)
        self.post_hole = Holes(3 * mm, 3 * mm, at=[xyz(y=-D2HW_HOLE, z=self.sw_z)]).through(self.face)
        self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.screws = Holes(hole.clearance(M4, seat="counterbore", slot=SW_SLOT, along="y"),
                            at=[xyz(x=16 * mm, y=y) for y in YSW_SCREWS]).through(self.foot_top)
