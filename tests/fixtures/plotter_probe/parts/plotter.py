"""A 2-axis pen plotter for an A4 sheet, 3D printed in PETG: the bed carries the sheet along Y on two 8mm rods and
four LM8UU, driven by a GT2 belt under its middle; the pen carriage runs along X on two more rods on a fixed gantry,
driven by its own belt, and an SG90 lifts the pen. 5 base tiles, 20 other printed pieces, 70 screws, 42 heat-set inserts.
`aicad build parts/plotter.py` (about 55s); `-o travel_x=102mm -o travel_y=145mm` moves the pen carriage and the bed to
a corner (+-102 and +-145mm), `-o lift=30deg` lifts the pen 4.8mm, `-o sheet_t=0.1mm` lays the paper on (it covers the
bed screws, so it is off by default), `-o ypulley_turn=` turns the Y pulley on its shaft.

Intake. given: purpose, a plotter for A4 with a drawing area of at least 200 x 280mm; PETG on a 0.4mm nozzle, a
220 x 220 x 250mm bed, so large pieces are split; two NEMA 17 steppers on GT2 belts with 20-tooth pulleys; 8mm rods
with LM8UU or MGN12 rails (chosen: rods); a pen of 8 to 12mm lifted 3 to 5mm by an SG90; belts tensionable; a 60 x 55mm
controller board under a printed cover; rubber feet on a desk; every screw reachable with a screwdriver or hex key.
assumed: a NEMA 17-40 (40mm body, 0.48N·m holding); 6mm GT2 belt; 200mm/s and 2000mm/s² (typical of hobby plotters);
the controller's M3 holes 3.5mm in from its corners and 14mm of components on it; a 5mm plywood bed board 240 x 320mm
(bought, cut to size: it is not printed); heat-set M3 inserts (aicad's M3_HEATSET); the horn's and the pen's sizes
(aicad's labelled typical values); the sheet 0.1mm thick.

Options. Kinematics: (a) a moving bed in Y and a fixed gantry in X (chosen), (b) a moving gantry in Y with the
bed fixed, (c) a moving bed for both axes. Chosen because the only moving masses are the bed, 474g, and the pen
carriage, 258g (drives, measured); (b) would move the carriage, both X rods, both uprights and the motor or a long belt
as well: about 0.9 to 1.2kg from `aicad measure mass()` of those parts, two to three times the inertia, and a gantry on
rods 150mm apart driven from one side racks; (c) needs the bed to travel in both directions and a base twice as long.
The cost of (a) is the footprint, 474 x 545mm with the bed's 290mm of travel making 474 x 610mm of reach. Not
modelled as a second design (a kinematic option is a whole second machine; the numbers are from the parts of this one).
Guides: 8mm rods and LM8UU (chosen: the catalog has the parts, cheaper than MGN12, 0.08mm sag; an MGN12 rail would be
stiffer in torsion but needs a flat mounting face the printed tiles do not give). Belts: an open GT2 belt clamped at
the carriage (chosen: both axes are horizontal and need not hold a load unpowered); a lead screw would be slower.
Base: five printed 10mm tiles in a plus, joined by half-lap seams (chosen); a single plywood base was the other
option (simpler, nothing to split, but the brief asks for a printed machine); a ladder of printed rails was the third
(less plastic, more joints to model).
Printing: every piece is modelled in, or says, how it prints. The tiles lie flat, the centre tile upside down so its
upper seam tongues lie on the bed; the rod holders, uprights and idler mounts stand on their feet (bores horizontal,
teardrops); the motor bridges lie on their side (print_direction +y: the U of two 14mm legs and a 5mm plate on the bed,
the belt's pull along the layers; the feet continue the legs past the +y end so nothing overhangs); a bed block stands
on its end (-> its pockets print upright); the Y clamp block prints upside down (its slots open upward); the carriage
on its -x end; the sleeve on its top; the controller tray floor down and its cover plate down.
Layout: x across, y front to back, z up, the base's top at z 0. The Y rods at x +-75, z 57.5, held in four posts at
y +-192 and free over 364mm; the bed block's top at 69.5 under a 5mm board (the paper plane at 74.5); the Y belt under
the board's middle (plane z 57) between a pulley on a motor at y -190 and an idler at y 190. The gantry's centre at
x -16, y -40 (the pen sits 40mm +y of it, at y 0, and 16mm +x, at x 0): rods at y -60 and -20, z 99.5, between
uprights whose inner faces are at x -158 and 126, the motor tower at x -218 and the idler tower at x 176.

building-mechanisms: bought-in (every one an aicad.parts part: Nema, Pulley, Idler, Rod, LinearBearing, Servo,
ServoHorn, Foot, the sheet and the pen aside; the horn's and the pen's sizes are labelled assumed); guide-rods (the
front-left Y rod and the front X rod pressed in one post, the rest in slide bores: one fixed, one floating on each
pair); bearing-retention (shouldered press pockets, two from either end in each bed block and in the carriage);
lead-screw (none: belts); motor-mount (both bridges follow the nema_motor card (self.follows), four M3 each pass
screw_fits into the motor's threads; PETG); nut-traps (each slider's M3 nut captive, dropped in from the top; the
seams' nuts from below, one per screw); stroke (turns over the carriage's 204mm, the bed's 290mm and the rectangle of
both, each belt re-solved at every step; the bearings, servo, horn, sleeve, adapter and pen ride the carriage, the
blocks, bearings and board ride the bed); reach (every screw, at the bed position that opens its side of the machine:
the bed pushed to the back, front: the front half is open; pushed to the front, back; the controller's four board
screws with the cover off in parts/controller_open.py; not the idlers' axle bolts nor the horn screw, which the parts
do not model); load-path (the bed's weight on its blocks' bearings; the motors hang from their M3 into the motors'
threads, the heads bearing down on the print in compression; the belt's pull of 2x44.5N at the pulley is carried by
the bridge legs, about 200N in tension on the pulling leg's two M3 in their inserts: an estimate, aicad does not check
it); belt (open GT2 belts in printed tooth clamps, 8 teeth each, one on the bed's underside with the belt pressed up
into it, one on the carriage's tower; belt_ok passes on both: 10 teeth in mesh, 820mm to cut for X and 792mm for Y;
each tensioner is its idler's slider, a Slide locked by an M3x25 pull screw, its 12mm of travel taking up 24mm of belt
against 8.2mm needed); drive-sizing (drives: X 29.4mN·m needed at 300rpm against 331 available, inertia ratio 1.8;
Y 36mN·m against 331, ratio 3.4; no warning; every rod passes sag, 0.023mm on the X rods and 0.079mm on the Y rods
simply supported against 0.1mm, 0.005 and 0.019mm fixed at the ends; no mass typed); pen-lift (mech.Swing on the horn,
mech.Follower on the sleeve: the pen rises 4.82mm at 30deg, rests on the paper clear of the horn at 0, lifts passes
with 46 times the torque needed).

designing-for-fdm: orientation and bed faces as above; overhangs (the allow()s on the pockets' 1.7mm lip rings, the
tooth slots' ridges and the insert holes' 4mm roofs name their spans); walls (min_wall passes on every part); the
sleeve's grub screws stop 0.7mm short of its bore, the screw's tip breaks the skin; hollow (none: the tiles and
towers are solid; slicer infill makes them light).
fitting-parts: every screw's hole is a spec (clearance, counterbore, countersink, insert, nut trap, pilot) and every
screw has its screw_fits; the M3 flat heads through the board are countersunk, flush under the paper.
housing-electronics: the board is its own part (fr4) on four standoffs with inserts, the cover locates on a lip 0.3mm
clear and screws into two bosses; vents and a pointed cable slot; no connector is declared (the brief gives none)."""
import math

from aicad import (M2, M3, M3_FLAT, M3_HEATSET, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part,
                   Pose, Shell, Sketch, check, deg, gap, hole, joint, min_wall, mm, no_interference, reach, s, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits import mech
from aicad.kits.mech import LM8UU, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn
from aicad.parts import Foot, set_screw

MOTOR = nema_motor.face(17)
R = Pulley(20).spec.pd / 2  # the 20T's pitch radius
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line

# ---- the stack of heights (world z, the base's top at 0)
TT = 10 * mm  # tile thickness
PLANE = 57 * mm  # both belts' plane above their own datum (a motor bridge's plate at 42..47, the pulley 3mm up)
SLIDER_Z = PLANE - 4.25 * mm - 10 * mm  # a tensioner slider's underside above its datum
BED_BOTTOM = 69.5 * mm  # the bed board's underside: the Y clamp block's roof (belt plane 57 + 3.5 + 9)
BOARD_T = 5 * mm
PZ = BED_BOTTOM + BOARD_T  # the paper plane: 74.5mm

# ---- the Y axis (the bed moves along y; rods at x = +-75, the belt on the centre line x 0)
Y_ROD_X = 75 * mm
Y_ROD_Z = 57.5 * mm
Y_MOTOR, Y_IDLER = -190 * mm, 190 * mm
Y_HOLDER = 192 * mm  # the rod holders' centre line: inner face 182, outer face 202
Y_STROKE = 145 * mm

# ---- the X axis (the gantry, fixed; the pen carriage moves along x)
GX, GY = -16 * mm, -40 * mm  # the gantry's centre; the pen sits 40mm +y of it, at world y 0
X_ROD_Y, X_ROD_Z = 20 * mm, 25 * mm  # above the paper plane
X_END = 142 * mm  # the uprights' inner faces at x -142 and 142 from the gantry centre
X_MOTOR, X_IDLER = -202 * mm, 192 * mm
X_STROKE = 102 * mm
SERVO = (-25 * mm, 32 * mm, 46 * mm)  # the SG90's shaft axis on the carriage at travel 0
PEN = (16 * mm, 40 * mm)  # the pen's axis on the carriage


def world(origin, turn, local):
    """A part's local (x, y) on the base, for a part at `origin` turned `turn` degrees about z (0, 90 or 180)."""
    ox, oy = origin
    lx, ly = local
    if turn == 0:
        return (ox + lx, oy + ly)
    if turn == 90:
        return (ox - ly, oy + lx)
    return (ox - lx, oy - ly)


# ---------------------------------------------------------------------------------------------- the base
# Every mounting screw's place on the base, in world (x, y) mm, so a part's holes and the tile's inserts agree.
HOLDER_PTS = [(0.0, -22.5), (0.0, 22.5)]
HOLDERS = {name: (x, y) for name, x, y in (("fl", -75.0, -Y_HOLDER.value), ("fr", 75.0, -Y_HOLDER.value),
                                              ("bl", -75.0, Y_HOLDER.value), ("br", 75.0, Y_HOLDER.value))}
BRIDGE_PTS = [(sx * 29.0, y) for sx in (-1, 1) for y in (37.0, 61.0)]  # a motor bridge's feet, local to its axis
IDLER_PTS = [(3.0 + dx, dy) for dx in (-15.0, 15.0) for dy in (-27.0, 27.0)]  # an idler mount's base
UPRIGHT_PTS = [(22.0, -26.0), (22.0, 4.0)]  # an upright's foot, local, for the left one (the right is mirrored)


def pts(origin, turn, local):
    return [world(origin, turn, p) for p in local]


Y_BRIDGE_AT = (0.0, Y_MOTOR.value)
Y_IDLER_AT = (0.0, Y_IDLER.value)
X_BRIDGE_AT = (GX.value + X_MOTOR.value, GY.value)
X_IDLER_AT = (GX.value + X_IDLER.value, GY.value)
UPRIGHT_L_AT = (GX.value - X_END.value - 10.0, GY.value)
UPRIGHT_R_AT = (GX.value + X_END.value + 10.0, GY.value)

# the two seams' screws: three across each y seam, three along each x seam
SEAM_Y = [(x, -75.0) for x in (-38.0, -22.0, 22.0, 38.0)], [(x, 75.0) for x in (-38.0, -22.0, 22.0, 38.0)]
SEAM_X = [(-60.0, y) for y in (-57.0, -44.0, -31.0)], [(60.0, y) for y in (-57.0, -44.0, -31.0)]


CTRL_AT = (-42.0, 125.0)  # the controller tray's centre on the back tile
CTRL_TABS = [(CTRL_AT[0] - 44.5, CTRL_AT[1]), (CTRL_AT[0] + 44.5, CTRL_AT[1])]


class Tile(Part):
    """One piece of the base, a 10mm slab. SLABS are (x0, x1, y0, y1, z0, z1) in mm: the first is the full-thickness
    main body; the rest are half-thickness tongues of the half-lap seams. INSERTS, TRAPS and SEAMS are named groups of
    world (x, y) points: heat-set inserts in the main body's top, nut traps in its underside (the lower tongue of a
    seam), and countersunk clearance holes through the upper tongue."""

    process = "fdm"
    SLABS = ()
    INSERTS = ()
    TRAPS = ()
    SEAMS = ()
    print_direction = (0, 0, 1)

    def build(self):
        for i, (x0, x1, y0, y1, z0, z1) in enumerate(self.SLABS):
            self.add(f"slab{i}", Box((x1 - x0) * mm, (y1 - y0) * mm, (z1 - z0) * mm).at(
                (x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, z0 * mm))
        main = self.slab0
        for name, group in self.INSERTS:
            self.add(f"ins_{name}", Holes(hole.insert(M3_HEATSET), at=[xyz(x=x * mm, y=y * mm) for x, y in group]).through(
                main.top))
        for name, group in self.TRAPS:
            self.add(f"trap_{name}", Holes(hole.nut_trap(M3), at=[xyz(x=x * mm, y=y * mm) for x, y in group]).through(
                main.bottom))
        for name, group in self.SEAMS:
            self.add(f"seam_{name}", Holes(hole.clearance(M3_FLAT, seat="countersink"),
                                           at=[xyz(x=x * mm, y=y * mm) for x, y in group]).through(main.top))

    def checks(self):
        yield min_wall()


def tile(name, slabs, inserts=(), traps=(), seams=(), print_direction=(0, 0, 1)):
    return type(name, (Tile,), {"SLABS": tuple(slabs), "INSERTS": tuple(inserts), "TRAPS": tuple(traps),
                                "SEAMS": tuple(seams), "print_direction": print_direction, "__doc__": Tile.__doc__})


# (x0, x1, y0, y1, z0, z1)
TileFront = tile("TileFront", [(-104, 104, -240, -87, -10, 0), (-48, 48, -87, -63, -10, -5)],
                 inserts=[("fl", pts(HOLDERS["fl"], 90, HOLDER_PTS)), ("fr", pts(HOLDERS["fr"], 90, HOLDER_PTS)),
                          ("bridge", pts(Y_BRIDGE_AT, 90, BRIDGE_PTS))],
                 traps=[("y", SEAM_Y[0])])
TileBack = tile("TileBack", [(-104, 104, 87, 240, -10, 0), (-48, 48, 63, 87, -10, -5)],
                inserts=[("bl", pts(HOLDERS["bl"], 90, HOLDER_PTS)), ("br", pts(HOLDERS["br"], 90, HOLDER_PTS)),
                         ("mount", pts(Y_IDLER_AT, 90, IDLER_PTS)), ("ctrl", CTRL_TABS)],
                traps=[("y", SEAM_Y[1])])
TileCentre = tile("TileCentre", [(-48, 48, -63, 63, -10, 0), (-48, 48, -87, -63, -5, 0), (-48, 48, 63, 87, -5, 0),
                                 (-72, -48, -63, -5, -5, 0), (48, 72, -63, -5, -5, 0)],
                  seams=[("yf", SEAM_Y[0]), ("yb", SEAM_Y[1]), ("xl", SEAM_X[0]), ("xr", SEAM_X[1])],
                  print_direction=(0, 0, -1))
ArmLeft = tile("ArmLeft", [(-260, -72, -75, 33, -10, 0), (-72, -48, -63, -5, -10, -5)],
               inserts=[("bridge", pts(X_BRIDGE_AT, 0, BRIDGE_PTS)), ("upright", pts(UPRIGHT_L_AT, 0, UPRIGHT_PTS))],
               traps=[("x", SEAM_X[0])])
ArmRight = tile("ArmRight", [(72, 214, -80, 0, -10, 0), (48, 72, -63, -5, -10, -5)],
                inserts=[("mount", pts(X_IDLER_AT, 0, IDLER_PTS)),
                         ("upright", pts(UPRIGHT_R_AT, 0, [(-x, y) for x, y in UPRIGHT_PTS]))],
                traps=[("x", SEAM_X[1])])

FEET_AT = [(-90, -230), (90, -230), (-90, 230), (90, 230), (-245, 20), (205, -10)]


# ---------------------------------------------------------------------------------------------- shared pieces
class MotorBridge(Part):
    """A motor bridge printed on its side (print_direction +y: the U of two 14mm legs and the 5mm plate lies on the
    bed, so the belt's pull runs along the layers); its feet continue the legs' bottom 6mm out past the +y end, so
    they overhang nothing. The plate at z 42..47 is made to the nema_motor card; its origin is the motor's axis, the
    legs reach `drop` below z 0."""

    process = "fdm"
    print_direction = (0, 1, 0)
    drop: Length = 0 * mm
    foot_h = 6  # E1 fixture: the feet's height (20 on the strutted frame: blocks, not tabs)

    def build(self):
        drop = self.drop
        self.plate = Box(72 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.legs = Box(14 * mm, 50 * mm, 42 * mm + drop).at_each([Pose(x, 0 * mm, -drop) for x in (-29 * mm, 29 * mm)])
        self.feet = Box(14 * mm, 48 * mm, self.foot_h * mm).at_each([Pose(x, 49 * mm, -drop) for x in (-29 * mm, 29 * mm)])
        self.pilot = Holes(hole.bore(MOTOR.pilot * mm if False else 22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.top)
        self.feet_top = Datum.offset(self.origin, self.foot_h * mm - drop)
        self.mount = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x in (-29 * mm, 29 * mm)
                                                   for y in (37 * mm, 61 * mm)]).through(self.feet_top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)

    def checks(self):
        yield min_wall()


class IdlerMount(Part):
    """An idler's mount, printed upright on its base: a pedestal up to the slider, two rails the slider runs between
    (0.2mm a side) and a 6mm lug 7mm past the slider's end with the M3 pull screw through it. Its origin is under the
    idler's axis; the base reaches `drop` below z 0, four M3 beside the pedestal."""

    process = "fdm"
    drop: Length = 0 * mm
    wide = False  # E1 fixture: the pedestal 50mm wide, so the X rods' ends bear on it

    def build(self):
        drop = self.drop
        self.base = Box(58 * mm, 66 * mm, 6 * mm).at(3 * mm, 0 * mm, -drop)
        self.pedestal = Box(58 * mm, 50 * mm if self.wide else 30 * mm, SLIDER_Z + drop).at(3 * mm, 0 * mm, -drop)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm, 12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)
        self.base_top = Datum.offset(self.origin, 6 * mm - drop)
        self.mount = Holes(hole.clearance(M3, seat="counterbore"),
                           at=[xyz(x=(3 + dx) * mm, y=dy * mm) for dx, dy in [(-15, -27), (-15, 27), (15, -27), (15, 27)]]
                           ).through(self.base_top)

    def checks(self):
        yield min_wall()


class IdlerSlider(Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it (dropped in from the top), 3mm in
    from its +x end, the pull screw's bore running on to 20mm."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, SLIDER_Z)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                         at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.body.right)

    def checks(self):
        yield min_wall()


# ---------------------------------------------------------------------------------------------- the Y axis (the bed)
class Holder(Part):
    """A rod holder, printed upright on its foot (the bore horizontal, a teardrop): a 20 x 24 x 67mm post with an 8mm
    bore at z 57.5, pressed (fixed) or sliding (floating); the foot's two M3 are 22.5mm either side, 10.5mm from the
    post's faces. Its x runs along the rod; it is placed turned 90deg."""

    process = "fdm"
    fixed = False

    def build(self):
        self.foot = Box(20 * mm, 58 * mm, 6 * mm)
        self.post = Box(20 * mm, 24 * mm, 67 * mm)
        self.bore = Holes(hole.bore(8 * mm, fit="press" if self.fixed else "slide"),
                          at=[xyz(y=0 * mm, z=Y_ROD_Z)]).through(self.post.left)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.mount = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=0 * mm, y=-22.5 * mm), xyz(x=0 * mm, y=22.5 * mm)]).through(
            self.foot_top)

    def checks(self):
        yield min_wall()


class FixedHolder(Holder):
    """The front-left holder: its rod pressed in (fixed); every other rod end slides."""

    fixed = True


class BedBlock(Part):
    """A bed block: a 60 x 50 x 24mm block on a rod, two LM8UU pressed in from either end against a lip; two heat-set
    inserts in its top, on the outboard side, take the board's screws. Printed on its end (print_direction +x), so the
    pockets print upright. Its origin is the rod's axis; local +y is `side` (outboard)."""

    process = "fdm"
    print_direction = (1, 0, 0)
    side = 1

    def build(self):
        self.body = Box(60 * mm, 50 * mm, 24 * mm).at(0 * mm, self.side * 12.5 * mm, -12 * mm)
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                  at=[xyz(y=0 * mm, z=0 * mm)]).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                   at=[xyz(y=0 * mm, z=0 * mm)]).through(self.body.right)
        self.inserts = Holes(hole.insert(M3_HEATSET),
                             at=[xyz(x=-18 * mm, y=self.side * 26 * mm), xyz(x=18 * mm, y=self.side * 26 * mm)]
                             ).through(self.body.top)
        self.allow("potential-overhang", on=self.left_pockets, reason="the lip in the pocket that opens on the bed: a 1.7mm ring")

    def checks(self):
        yield min_wall()


class BedBlockOut(BedBlock):
    """The block on the +x rod: outboard is -y locally."""

    side = -1


class ClampBlock(Part):
    """The bed's belt clamp, under the board: a 66 x 15mm block from z 54 to the board's underside, two tooth-clamp
    slots opening downward (the belt is pushed up into them) and two heat-set inserts for the board's screws. Printed
    upside down (print_direction -z), the slots opening upward. Its origin is on the belt's line, x local along it."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.block = Box(66 * mm, 15 * mm, BED_BOTTOM - 54 * mm).at(0 * mm, R, 54 * mm)
        self.slot_a = Holes(mech.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.block.bottom)
        self.slot_b = Holes(mech.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.block.bottom)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=-27 * mm, y=R), xyz(x=27 * mm, y=R)]).through(
            self.block.top)
        self.allow("potential-overhang", on=self.inserts, reason="the insert holes' 4mm roofs, bridged, in the face on the bed")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)

    def checks(self):
        yield min_wall()


class Board(Part):
    """The bed: a 240 x 320 x 5mm plywood sheet (bought, cut to size), countersunk for six M3 flat heads."""

    process = "none"
    material = "plywood"

    def build(self):
        self.sheet = Box(240 * mm, 320 * mm, BOARD_T).at(0 * mm, 0 * mm, BED_BOTTOM)
        cs = hole.clearance(M3_FLAT, seat="countersink")
        self.screws_a = Holes(cs, at=[xyz(x=-101 * mm, y=-18 * mm), xyz(x=-101 * mm, y=18 * mm)]).through(self.sheet.top)
        self.screws_b = Holes(cs, at=[xyz(x=101 * mm, y=-18 * mm), xyz(x=101 * mm, y=18 * mm)]).through(self.sheet.top)
        self.screws_c = Holes(cs, at=[xyz(x=-R, y=-27 * mm), xyz(x=-R, y=27 * mm)]).through(self.sheet.top)


class Paper(Part):
    """The A4 sheet (210 x 297mm, 0.1mm, 80 g/m2), flat on the board, held by two clips (not modelled)."""

    process = "none"
    material = "paper"
    thickness: Length = 0.1 * mm

    def build(self):
        self.sheet = Box(210 * mm, 297 * mm, self.thickness).at(0 * mm, 0 * mm, PZ)


# ---------------------------------------------------------------------------------------------- the X axis (the gantry)
class Upright(Part):
    """A gantry upright, printed upright on its foot: a 20 x 70mm post to 40mm over the paper plane with the two rod
    bores (the front one pressed when `fixed`), and a 44 x 70 x 6mm foot reaching `side` * 24mm past the post's
    inner face, two M3 12mm from it. Its origin is the post's centre on the base; `side` +1 reaches +x."""

    process = "fdm"
    side = 1
    fixed = False

    def build(self):
        height = PZ + 40 * mm
        self.post = Box(20 * mm, 70 * mm, height)
        self.foot = Box(44 * mm, 70 * mm, 6 * mm).at(self.side * 12 * mm, 0 * mm, 0 * mm)
        front = "press" if self.fixed else "slide"
        z = PZ + X_ROD_Z
        self.front_bore = Holes(hole.bore(8 * mm, fit=front), at=[xyz(y=-X_ROD_Y, z=z)]).through(self.post.left)
        self.back_bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=X_ROD_Y, z=z)]).through(self.post.left)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.mount = Holes(hole.clearance(M3, seat="counterbore"),
                           at=[xyz(x=self.side * 22 * mm, y=-26 * mm), xyz(x=self.side * 22 * mm, y=4 * mm)]
                           ).through(self.foot_top)

    def checks(self):
        yield min_wall()


class UprightLeft(Upright):
    """The left upright: the front rod pressed in (fixed), foot toward +x."""

    fixed = True
    side = 1


class UprightRight(Upright):
    """The right upright: every rod end slides, foot toward -x."""

    side = -1


class Carriage(Part):
    """The pen carriage (60 x 60 x 24mm, z 13 to 37, printed on its -x end), its origin on the axis at x = travel:
    four LM8UU in shouldered press pockets, two from each end on each rod; a clamp tower on its top with two tooth
    clamps; on its +y side an ear with the pen sleeve's slide bore (16mm) and the SG90's pocket (the servo laid along
    +x, its tabs on the pocket's face, two M2 into pilots)."""

    process = "fdm"
    print_direction = (1, 0, 0)

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        self.ear = Box(60 * mm, 26 * mm, 24 * mm).at(0 * mm, 43 * mm, 13 * mm)
        rods = [xyz(y=-X_ROD_Y, z=X_ROD_Z), xyz(y=X_ROD_Y, z=X_ROD_Z)]
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm, at=rods).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm, at=rods).through(self.body.right)
        self.tower = Box(60 * mm, 15 * mm, PLANE + 3.5 * mm - 37 * mm).at(0 * mm, R, 37 * mm)
        self.slot_a = Holes(mech.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.tower.top)
        self.slot_b = Holes(mech.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.tower.top)
        self.sleeve_bore = Holes(hole.bore(16 * mm, fit="slide"), at=[xyz(x=PEN[0], y=PEN[1])]).through(self.ear.top)
        sx, sy, sz = SERVO
        mid = sy + 5.45 * mm
        self.servo_block = Box(22 * mm, 36 * mm, 19 * mm).at(-19 * mm, 38 * mm, 37 * mm)
        mouth = Sketch.rect(23.3 * mm, 12.8 * mm).on(self.servo_block.right, offset=xyz(y=mid, z=sz))
        self.servo_pocket = Extrude(mouth, 17.5 * mm, cut=True)
        tabs = [xyz(y=mid - 13.55 * mm, z=sz), xyz(y=mid + 13.55 * mm, z=sz)]
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 6 * mm, at=tabs).through(self.servo_block.right)
        self.allow("potential-overhang", on=self.left_pockets, reason="the lip in each pocket that opens on the bed: a 1.7mm ring")
        for slot in (self.slot_a, self.slot_b):
            self.allow("potential-overhang", on=slot, reason="the slot's far end and its ridges' faces: 1.7mm and 0.75mm bridges")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)

    def checks(self):
        yield min_wall()


class PenSleeve(Part):
    """The pen's sleeve (printed on its top): a 16mm tube in the carriage's slide bore with a 12mm bore for the pen
    or its adapter, held by two M3 grub screws; a collar out over the horn's arm, 0.9mm above it when it lies level."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        px, py = PEN
        sx, sy, sz = SERVO
        top = sz + 7 * mm
        self.tube = Cylinder(8 * mm, top - 15 * mm).at(px, py, 15 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(sx + 32 * mm, sy + 8 * mm, sz + 3 * mm)
        self.bore = Holes(hole.bore(12 * mm, fit="slide")).through(self.tube.top)
        self.boss = Box(5.5 * mm, 7 * mm, top - 38 * mm).at(px + 8.85 * mm, py, 38 * mm)  # its face 0.1mm off a 12mm adapter
        self.grub_a_frame = Datum.frame(at=(px + 11.6 * mm, py, 42 * mm), normal="+x")
        self.grub_b_frame = Datum.frame(at=(px + 11.6 * mm, py, 49 * mm), normal="+x")
        self.grub_a_hole = Holes(hole.pilot(M3, kind="forming"), 4.7 * mm).through(self.grub_a_frame)
        self.grub_b_hole = Holes(hole.pilot(M3, kind="forming"), 4.7 * mm).through(self.grub_b_frame)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(M3))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


class PenAdapter(Part):
    """A pen adapter: a 12mm tube with a bore for a thinner pen (`id` 8 or 10mm; a 12mm pen goes straight in the
    sleeve). Printed on its end."""

    process = "fdm"
    inner: Length = 10 * mm

    def build(self):
        self.tube = Cylinder(6 * mm, 38 * mm)
        self.bore = Holes(hole.bore(self.inner, fit="slide")).through(self.tube.top)

    def checks(self):
        yield min_wall()


class Pen(Part):
    """A 10mm x 130mm pen (assumed: the brief takes 8 to 12mm), its tip 0.5mm over the paper plane."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(5 * mm, 130 * mm)


# ---------------------------------------------------------------------------------------------- the controller
def corners(dx, dy):
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


BOARD_DX, BOARD_DY = 53 * mm, 48 * mm  # ASSUMED hole pattern: M3 holes 3.5mm in from the corners of the 60 x 55mm board
BOSS_Y = 32.5 * mm  # the cover's two bosses, on the tray's centre line, either end


class ControllerBoard(Part):
    """The 60 x 55mm controller board (given: the brief), 1.6mm FR4 with a 14mm components envelope (assumed) and
    four M3 holes 3.5mm in from the corners (assumed: the brief gives no hole pattern)."""

    process = "none"
    material = "fr4"
    width: Length = 60 * mm
    depth: Length = 55 * mm
    thickness: Length = 1.6 * mm
    parts_h: Length = 14 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(hole.clearance(M3, "close"), at=corners(BOARD_DX, BOARD_DY)).through(self.board.top)
        self.components = Box(self.width - 8 * mm, self.depth - 16 * mm, self.parts_h).on(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")


class ControllerTray(Part):
    """The controller's tray, printed floor down: four standoffs on the board's holes (heat-set inserts), two bosses
    for the cover's screws on the centre line past the board's short edges, two tabs 12mm clear of the walls for the
    screws into the base, a pointed cable slot in the -x wall and pointed vents in the +x wall."""

    process = "fdm"
    width: Length = 65 * mm
    depth: Length = 76 * mm
    wall: Length = 2 * mm
    standoff: Length = 6 * mm
    height: Length = 28 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(4 * mm, self.standoff).on(floor).at_each(corners(BOARD_DX, BOARD_DY))
        self.bosses = Cylinder(4 * mm, self.height - self.wall).on(floor).at_each([(0 * mm, BOSS_Y), (0 * mm, -BOSS_Y)])
        self.board_inserts = Holes(hole.insert(M3_HEATSET)).through(self.standoffs.top)
        self.lid_inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)
        self.tabs = Box(25 * mm, 30 * mm, 4 * mm).at_each([Pose(-44 * mm, 0 * mm, 0 * mm), Pose(44 * mm, 0 * mm, 0 * mm)])
        self.tab_top = Datum.offset(self.origin, 4 * mm)
        self.mount = Holes(hole.clearance(M3), at=[xyz(x=-44.5 * mm, y=0 * mm), xyz(x=44.5 * mm, y=0 * mm)]).through(
            self.tab_top)
        inner_left = self.cavity.inner(self.body.left)
        self.cable = Extrude(pointed(12 * mm, 6 * mm).on(self.body.left, offset=xyz(y=0 * mm, z=11 * mm)),
                             self.wall + 1 * mm, cut=True)
        self.vents = Extrude(pointed(2 * mm, 8 * mm).on(self.body.right, offset=xyz(y=0 * mm, z=14 * mm)).at_each(
            [(i * 5 * mm, 0 * mm) for i in (-2, -1, 0, 1, 2)]), self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=M3_HEATSET)
        self.port("rim", self.cavity.rim)

    def checks(self):
        yield min_wall()


class ControllerCover(Part):
    """The cover: a plate with a lip that locates it inside the tray's walls (0.3mm clear), notched round the
    bosses; two M3 through it into the bosses' inserts. Printed plate down."""

    process = "fdm"
    width: Length = 65 * mm
    depth: Length = 76 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    clear: Length = 0.3 * mm
    lip_depth: Length = 3 * mm

    def build(self):
        w = self.width - 2 * (self.wall + self.clear)
        d = self.depth - 2 * (self.wall + self.clear)
        at = [(0 * mm, BOSS_Y), (0 * mm, -BOSS_Y)]
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 3.2 * mm, d - 3.2 * mm).on(self.lip.top), self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(4 * mm + self.clear).on(self.lip.top).at_each(at), self.lip_depth, cut=True)
        self.screws = Holes(hole.clearance(M3), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)
        self.port("lip_front", self.lip.front)

    def checks(self):
        yield min_wall()


# ---------------------------------------------------------------------------------------------- the machine
class Plotter(Assembly):
    travel_x: Length = 0 * mm  # the pen carriage along x, from the gantry's centre (-110 to 110)
    travel_y: Length = 0 * mm  # the bed along y, from the pen at the paper's middle (-145 to 145)
    lift: Angle = 0 * deg  # the pen lift's horn turned up (0 to 30deg)
    sheet_t: Length = 0 * mm  # the paper's thickness: 0 leaves the sheet out (it covers the bed screws); -o sheet_t=0.1mm puts it on
    ypulley_turn: Angle = 135 * deg  # the Y pulley on its shaft: where its grub screws face
    strut = False  # E1 fixture: the X rods bear on both towers, the bridge stands on 20mm foot blocks

    def build(self):
        # the base
        self.tile_f = TileFront()
        self.tile_c = TileCentre()
        self.tile_b = TileBack()
        self.arm_l = ArmLeft()
        self.arm_r = ArmRight()
        self.feet = Foot("SJ5003").at_each([Pose(x * mm, y * mm, -TT) for x, y in FEET_AT])

        # the controller: a tray on the back tile, the board on its standoffs, the cover over it
        self.ctrl = ControllerTray().at(CTRL_AT[0] * mm, CTRL_AT[1] * mm, 0 * mm)
        self.pcb = ControllerBoard()
        joint(self.ctrl.board, self.pcb.mount, turn=0 * deg)
        self.cover = ControllerCover()
        joint(self.ctrl.rim, self.cover.seat)

        # the Y axis: a bed on two rods, a belt under its middle
        self.hold_fl = FixedHolder().at(-75 * mm, -Y_HOLDER, 0 * mm, turn=90 * deg)
        self.hold_fr = Holder().at(75 * mm, -Y_HOLDER, 0 * mm, turn=90 * deg)
        self.hold_bl = Holder().at(-75 * mm, Y_HOLDER, 0 * mm, turn=90 * deg)
        self.hold_br = Holder().at(75 * mm, Y_HOLDER, 0 * mm, turn=90 * deg)
        self.yrods = Rod(8 * mm, length=404 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+y").at_each(
            [Pose(x, -202 * mm, Y_ROD_Z) for x in (-Y_ROD_X, Y_ROD_X)])
        self.ybridge = MotorBridge().at(0 * mm, Y_MOTOR, 0 * mm, turn=90 * deg)
        self.ymotor = Nema(17, 40 * mm)
        joint(self.ybridge.motor, self.ymotor.face)
        self.ypulley = Pulley(20)
        joint(self.ymotor.shaft, self.ypulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=self.ypulley_turn)
        self.ymount = IdlerMount().at(0 * mm, Y_IDLER, 0 * mm, turn=90 * deg)
        self.yslider = IdlerSlider().at(0 * mm, Y_IDLER, 0 * mm, turn=90 * deg)
        self.yidler = Idler(20).at(0 * mm, Y_IDLER, SLIDER_Z + 10 * mm)
        self.ytension = mech.Slide(self.yslider, along="+y", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.yidler])
        ty = self.travel_y
        self.clamp = ClampBlock().at(0 * mm, ty, 0 * mm, turn=90 * deg)
        self.blk_a = BedBlock().at(-Y_ROD_X, ty, Y_ROD_Z, turn=90 * deg)
        self.blk_b = BedBlockOut().at(Y_ROD_X, ty, Y_ROD_Z, turn=90 * deg)
        self.ybearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+y").at_each(
            [Pose(x, ty + dy, Y_ROD_Z) for dy in (-30 * mm, 6 * mm) for x in (-Y_ROD_X, Y_ROD_X)])
        self.board = Board().at(0 * mm, ty, 0 * mm)
        if self.sheet_t.value > 0:
            self.sheet = Paper(thickness=self.sheet_t).at(0 * mm, ty, 0 * mm)
        self.ybelt = mech.Belt([(self.ypulley, "ccw"), (self.yidler, "ccw")],
                               ends=(self.clamp.clamp_a, self.clamp.clamp_b), tensioner=self.ytension)

        # the X axis: a fixed gantry on two uprights, a pen carriage on its rods
        self.up_l = UprightLeft().at(GX - X_END - 10 * mm, GY, 0 * mm)
        self.up_r = UprightRight().at(GX + X_END + 10 * mm, GY, 0 * mm)
        if self.strut:  # from the motor bridge's inner leg to the idler mount's pedestal
            self.xrods = Rod(8 * mm, length=332 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-182 * mm, GY + y, PZ + X_ROD_Z) for y in (-X_ROD_Y, X_ROD_Y)])
        else:
            self.xrods = Rod(8 * mm, length=2 * X_END + 40 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(GX - X_END - 20 * mm, GY + y, PZ + X_ROD_Z) for y in (-X_ROD_Y, X_ROD_Y)])
        self.xbridge = type("XBridge", (MotorBridge,), {"foot_h": 20 if self.strut else 6})(drop=PZ).at(
            GX + X_MOTOR, GY, PZ)
        self.xmotor = Nema(17, 40 * mm)
        joint(self.xbridge.motor, self.xmotor.face)
        self.xpulley = Pulley(20)
        joint(self.xmotor.shaft, self.xpulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.xmount = type("XMount", (IdlerMount,), {"wide": self.strut})(drop=PZ).at(GX + X_IDLER, GY, PZ)
        self.xslider = IdlerSlider().at(GX + X_IDLER, GY, PZ)
        self.xidler = Idler(20).at(GX + X_IDLER, GY, PZ + SLIDER_Z + 10 * mm)
        self.xtension = mech.Slide(self.xslider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.xidler])
        tx = self.travel_x
        self.carriage = Carriage().at(GX + tx, GY, PZ)
        self.xbearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(GX + tx + dx, GY + y, PZ + X_ROD_Z) for dx in (-30 * mm, 6 * mm) for y in (-X_ROD_Y, X_ROD_Y)])
        self.xbelt = mech.Belt([(self.xpulley, "ccw"), (self.xidler, "ccw")],
                               ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.xtension)
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(GX + tx + sx, GY + sy, PZ + sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.sleeve = PenSleeve().at(GX + tx, GY, PZ + self.raised())
        self.adapter = PenAdapter().at(GX + tx + PEN[0], GY + PEN[1], PZ + 15 * mm + self.raised())
        self.pen = Pen().at(GX + tx + PEN[0], GY + PEN[1], PZ + 0.5 * mm + self.raised())

    def raised(self) -> Length:
        """How far the horn's arm, at `lift`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
        collar's underside, 3mm over the axis."""
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def xslide(self):
        return mech.Slide(self.carriage, along="+x", range=(GX - X_STROKE, GX + X_STROKE), at=GX + self.travel_x,
                          carried=[self.xbearings, self.servo, self.horn, self.sleeve, self.adapter, self.pen],
                          rides=[self.xrods])

    def yslide(self):
        return mech.Slide(self.clamp, along="+y", range=(-Y_STROKE, Y_STROKE), at=self.travel_y,
                          carried=[self.blk_a, self.blk_b, self.ybearings, self.board] + ([self.sheet] if self.sheet_t.value > 0 else []),
                          rides=[self.yrods])

    def checks(self):
        xs, ys = self.xslide(), self.yslide()
        swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                           rides=[self.servo])
        pen = mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.adapter, self.pen],
                            stop=-self.raised())
        yield check("the pen's reach, 204 x 290mm, covers the 200 x 280mm drawing area and lies on the 210 x 297mm sheet",
                    2 * X_STROKE >= 200 * mm and 2 * Y_STROKE >= 280 * mm and 2 * X_STROKE <= 210 * mm
                    and 2 * Y_STROKE <= 297 * mm)
        # belts, motors and rods
        yield from mech.belt_ok(self.xbelt, slide=xs)
        yield from mech.belt_ok(self.ybelt, slide=ys)
        yield mech.drives_ok(self.xmotor, mech.Train([(self.xbelt, self.xpulley, xs)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
        yield mech.drives_ok(self.ymotor, mech.Train([(self.ybelt, self.ypulley, ys)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
        yield mech.sag_ok(self.xrods[0], xs)
        yield mech.sag_ok(self.xrods[1], xs)
        yield mech.sag_ok(self.yrods[0], ys)
        yield mech.sag_ok(self.yrods[1], ys)
        yield mech.lifts_ok(self.servo, pen)
        # strokes
        yield mech.turns_ok(self, xs)
        yield mech.turns_ok(self, ys)
        yield mech.turns_ok(self, [swing, pen])
        yield mech.turns_ok(self, [xs, ys])
        # screws: the length and what each reaches
        yield from self.screws(xs, ys)
        yield from self.fits()

    def screws(self, xs, ys):
        front = ys.to(Y_STROKE)  # the bed pushed to the back: the front half of the base is open
        back = ys.to(-Y_STROKE)  # the bed pushed to the front: the back half is open
        mid = ys.to(60 * mm)  # the bed's own screws, clear of the gantry's rods
        for holder, tile_, ins, l in ((self.hold_fl, self.tile_f, "ins_fl", 8), (self.hold_fr, self.tile_f, "ins_fr", 8),
                                      (self.hold_bl, self.tile_b, "ins_bl", 8), (self.hold_br, self.tile_b, "ins_br", 8)):
            yield screw_fits(M3, l * mm, through=holder.mount, into=getattr(tile_, ins))
        yield screw_fits(M3, 12 * mm, through=self.ybridge.mount, into=self.tile_f.ins_bridge)
        yield screw_fits(M3, 8 * mm, through=self.ymount.mount, into=self.tile_b.ins_mount)
        yield screw_fits(M3, 12 * mm, through=self.xbridge.mount, into=self.arm_l.ins_bridge)
        yield screw_fits(M3, 8 * mm, through=self.up_l.mount, into=self.arm_l.ins_upright)
        yield screw_fits(M3, 8 * mm, through=self.up_r.mount, into=self.arm_r.ins_upright)
        yield screw_fits(M3, 8 * mm, through=self.xmount.mount, into=self.arm_r.ins_mount)
        yield screw_fits(M3, 10 * mm, through=self.ctrl.mount, into=self.tile_b.ins_ctrl)
        yield screw_fits(M3, 8 * mm, through=self.cover.screws, into=self.ctrl.lid_inserts)
        yield screw_fits(M3, 8 * mm, through=self.pcb.holes, into=self.ctrl.board_inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.board.screws_a, into=self.blk_a.inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.board.screws_b, into=self.blk_b.inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.board.screws_c, into=self.clamp.inserts)
        yield screw_fits(M3, 8 * mm, through=self.xbridge.screws, into=self.xmotor.screw_holes)
        yield screw_fits(M3, 8 * mm, through=self.ybridge.screws, into=self.ymotor.screw_holes)
        yield screw_fits(M3, 25 * mm, through=self.xmount.pull, into=self.xslider.nut)
        yield screw_fits(M3, 25 * mm, through=self.ymount.pull, into=self.yslider.nut)
        yield screw_fits(M2, 8 * mm, through=self.servo.tab_holes, into=self.carriage.servo_pilots)
        for name, top, trap in (("yf", self.tile_f, "trap_y"), ("yb", self.tile_b, "trap_y"),
                                ("xl", self.arm_l, "trap_x"), ("xr", self.arm_r, "trap_x")):
            yield screw_fits(M3_FLAT, 10 * mm, through=getattr(self.tile_c, f"seam_{name}"), into=getattr(top, trap))
        # reach
        yield reach(self.hold_fl.mount, at=front)
        yield reach(self.hold_fr.mount, at=front)
        yield reach(self.hold_bl.mount, at=back)
        yield reach(self.hold_br.mount, at=back)
        yield reach(self.ybridge.mount, at=front)
        yield reach(self.ybridge.screws, at=front)
        yield reach([self.ypulley.grub_a, self.ypulley.grub_b], at=front)
        yield reach(self.ymount.mount, at=back)
        yield reach(self.ymount.pull, at=back)
        yield reach(self.xbridge.mount)
        yield reach(self.xbridge.screws)
        yield reach(self.up_l.mount, at=front)
        yield reach(self.up_r.mount, at=front)
        yield reach(self.xmount.mount, at=front)
        yield reach(self.xmount.pull)
        yield reach([self.xpulley.grub_a, self.xpulley.grub_b])
        yield reach(self.servo.tab_holes, at=xs.to(GX))
        yield reach([self.sleeve.grub_a, self.sleeve.grub_b], at=xs.to(GX))
        yield reach(self.ctrl.mount, at=back)
        yield reach(self.cover.screws, at=back)
        yield reach(self.board.screws_a, at=mid)
        yield reach(self.board.screws_b, at=mid)
        yield reach(self.board.screws_c, at=mid)
        yield reach(self.tile_c.seam_yf, at=front)
        yield reach(self.tile_c.seam_yb, at=back)
        yield reach(self.tile_c.seam_xl, at=front)
        yield reach(self.tile_c.seam_xr, at=front)

    def fits(self):
        yield no_interference(self.xmotor, self.xbridge)
        yield no_interference(self.ymotor, self.ybridge)
        yield no_interference(self.xslider, self.xmount)
        yield no_interference(self.yslider, self.ymount)
        yield no_interference(self.servo, self.carriage)
        yield no_interference(self.sleeve, self.carriage)
        yield no_interference(self.adapter, self.sleeve)
        yield no_interference(self.pen, self.adapter)
        yield no_interference(self.xbearings, self.carriage)
        yield no_interference(self.ybearings, self.blk_a)
        yield no_interference(self.ybearings, self.blk_b)
        yield no_interference(self.pcb, self.ctrl)
        yield no_interference(self.cover, self.ctrl)
        yield no_interference(self.cover, self.pcb)


__main_part__ = Plotter
