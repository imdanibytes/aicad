"""An A4 pen plotter: one belt axis (lib/axis.py's `BeltAxis`) built once and placed twice. X is a fixed gantry carrying
the pen; Y, the same class turned 90deg, drives a moving paper bed under it. Two NEMA 17 on GT2 6mm belts with 20T
pulleys, 8mm rods and LM8UU, an SG90 lifting the pen; everything printed is PETG (ASA beside the motors), the base a
printed plate in nine tiles (fdm.split, four of them lightened) on sixteen rubber feet, a 60 x 55mm controller under a
printed cover. `aicad build parts/plotter.py -o x_travel=50mm -o y_travel=-70mm -o lift=30deg` moves the pen, the bed
and the lift (a pose: the holds check of the X loop reads the carriage at 0 only, see the report).

Intake. Given (the brief): a 2-axis pen plotter for an A4 sheet (a drawing area of at least 200 x 280mm); FDM, PETG on a
0.4mm nozzle, a 220 x 220 x 250mm bed, so large pieces are split; two NEMA 17 on GT2 belts and 20T pulleys; 8mm rods
with LM8UU or MGN12 rails (my choice); a pen 8 to 12mm lifted 3 to 5mm by an SG90; tensionable belts; a 60 x 55mm
controller board under a printed cover; rubber feet on a desk; every screw reachable once assembled. Assumed
(typical, labelled): 200mm/s and 2000mm/s^2 (a hobby plotter's), NEMA 17-40 motors, a Ø12 x 130mm 17g pen (the largest
the brief allows), M3 screws into M3 heat-set inserts, a 4mm hardboard paper bed bought and cut to size (entered as
plywood: aicad has no hardboard), the sheet fed landscape (297mm along X, 210 along Y), the controller's holes 3.5mm in
from its corners and its tallest part 14mm (lib/controller.py), M3x12 grub screws for the pen (8mm needs 10.6mm).

Options. (1) Kinematics: a fixed gantry on X over a moving bed on Y (chosen), or a moving gantry (X riding on two Y
rods). The moving bed keeps both motors and belts still, and one belt in the bed's middle pulls it square on two rods
(a gantry driven from one side racks, or needs a second motor or a cross-shaft); aicad also sweeps independent
frames only (the X axis riding the Y carriage is a nested stroke: not in mech.turns). Its price is the footprint: the
bed's travel plus the bed. (2) Guides: 8mm rods with LM8UU (chosen: the bearings' pockets, the rods' seats, their sag
and the belt's frame are checks aicad has for them, they cost least and need no flat reference) or MGN12 rails
(stiffer, dearer, wants a machined flat to bolt to; aicad places them but has no sag or stiffness check for them: not
modelled). (3) A belt (chosen: horizontal fast axes, a 20T pulley moves 40mm a turn) or a lead screw (slow: 8mm a turn on
a Tr8x2). (4) The axes as one class placed twice (chosen) or two flat copies. (5) The base: a full plate or a plate with
windows in the four tiles that carry no tower: chosen the windows, aicad compare: 6019.4g against 6800.8g, all 179 checks
passing on both (a lattice or a plus-shaped base was refused: fdm.split cuts across the whole outline, into air).
(6) Landscape paper: the long side along the fixed gantry (X 290mm), so the moving bed's travel and its rods stay short
(Y 205mm): the bed rods' sag and the bed axis' footprint both fall.

Pieces. Per axis (lib/axis.py): two rod end blocks, the motor's bridge (the gantry's a plate on two posts), the idler's
mount and its slider (a Slide the pull screw locks), the carriage; the gantry's carriage carries the pen sleeve and the
SG90, the bed's a deck under the paper bed. The base: nine printed tiles. The controller: a cover (lib/controller.py).
Bought: two NEMA 17 and 20T pulleys, two 20T idlers, two GT2 6mm belts (belt_ok: cut 982 and 812mm), four 8mm rods
(cut 414 and 329mm), eight LM8UU, an SG90 and its horn, a pen, the hardboard bed, sixteen SJ5003 feet, M3 screws and
inserts, an M3 nut in each tensioner and in each seam, and the controller board.

Layout (mm; x and y the world's, z up, the base's top at z 0). The gantry's frame at (-16, -40, 72.5): the pen (x 16,
y 40 on its carriage) stands over x 0, y 0 and the gantry's z 0 is the paper's level. The bed axis' frame at (0, -28,
0) turned 90deg: its rods along y at x +-20, z 25, its bed's top at z 72.5. It sits 28mm toward -y so that a straight
seam can pass between the gantry's feet (y -96 to 16) and the bed axis' end blocks' feet (y -190 to -132 and 76 to
134): the pen reaches the bed from 74.5mm on one side of its carriage's origin to 130.5 on the other, so the 220 x
300mm bed sits 28mm toward +y of its carriage and the sheet is centred on the pen's reach (measured: the pen at
x -145 and 145, y 0; the bed's edge 7.5mm either side of y 0 at its run-outs). The base is 548 x 463 x 10mm (x -294
to 254, y -263.5 to 199.5), cut at x -100 and 70, y -114 and 46 (each seam's lap 16mm, 6mm or more clear of every
tower's foot): nine tiles of 142 to 202mm a side with their laps, inside the 220mm bed. Every tower stands on one tile,
screwed down from above into the tile's inserts; the feet stand under the tiles' corners and the seams' crossings.

Loads. Each belt's tension (Gates' general 44.5N a span) pulls its motor's bridge and its idler's mount together; the
rods, bearing on both, carry it between them, the towers' screws into the tiles hold them down, and the gantry's loop
crosses two seams (holds rates their screws as joints). The pen carriage's weight rides its four LM8UU on the X rods,
the bed's (the deck, the bed, the carriage) the Y carriage's four on the Y rods: sliding joints that hold it across the
rods only, down through the end blocks to the tiles and their feet. holds passes on both belt loops and on both
weights; the controller's board stands on its standoffs on the base (underside load up), its cover on the base.

Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the bed's board, the controller and the horn's
sizes are assumed, labelled); guide-rods (each axis' left end block presses its front rod, the rest slide);
bearing-retention (shouldered press pockets, two from either end); lead-screw (none: belts); motor-mount (each motor's
plate follows the nema_motor card, M3x8 into the motor's threads, ASA); stroke (turns over the two axes' rectangle, each
axis alone, and the pen lift; the bearings, the lift, the sleeve, the pen, the deck and the bed carried); reach (every
screw: the towers' from above with the bed run out, a ball-end key where the bed's edge or a rod stands over a head, the
base's seam screws with a ball-end key gripped 32mm out and the bed run out either way, the board's four screws under the
cover are driven with the cover off, which the check cannot model); nut-traps (each slider's captive M3 nut, dropped in
from the top; the seams' nuts from below); load-path (holds above, and belt_ok's frame rule on both belts); belt (open
belts in printed tooth clamps; each tensioner's 24mm of take-up against belt_ok's need under 9mm); drive-sizing
(mech.drives and mech.sag in each axis, measured in place); pen-lift (mech.Swing on the horn, mech.Follower on the
sleeve: 0 to 30deg lifts the pen 4.82mm, so 3mm is 19deg; mech.lifts passes). designing-for-fdm: each part's docstring
names the face on the bed; the tiles print flat, the odd ones upside down (fdm.split), their inserts' floors then short
bridges (allowed); the cover prints roof down, its counterbores' floors 6.2mm bridges (allowed); no bed-face chamfer on
any part (an elephant's-foot compensation in the slicer instead: the parts mate on bores and flats the checks hold); the
base is 10mm, not 8, because fdm.split refuses an M3 flat-head lap under 8.5mm. fitting-parts: every hole is a hole
spec (clearance, insert, pilot, bore, nut_trap, belt_clamp); the towers' foot screws are M3x10 into the tiles' inserts
(the low bridge's M3x50 and mount's M3x45 through their bodies). housing-electronics: the board is its own Part (fr4),
four 4mm standoffs with inserts (load up on its underside), the cover's M3x25 into inserts in the base, vents in the
roof, a pointed cable notch low in its +x wall (no connector modelled: the brief names none; connectors-declared and
connector-flush not applicable), 0.5mm board clearance and a 1.4mm roof clearance checked in the cover. working-to-a-
standard: the nema_motor card (NEMA 17: the 22mm pilot, the 31mm M3 square) on both bridges.
"""
from aicad import (M3, M3_HEATSET, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch,
                   any_of, ball_key, check, deg, hole, holds, joint, mm, no_interference, reach, screw_fits, xyz)
from aicad.kits import fdm, mech
from aicad.parts import Foot

from lib.axis import BED_L, BED_OFF, BED_W, PAPER_Z, X_GEO, Y_GEO, BedAxis, PenAxis
from lib.controller import STANDOFF_D, STANDOFF_H, Cover, ControllerBoard, board_points, cover_points

XO, YO = -16 * mm, -40 * mm  # the gantry's origin: the pen (x 16, y 40 on its carriage) over x 0, y 0
Y_AT = -28 * mm  # the bed axis' origin along y: a straight seam passes between the gantry's feet and its end blocks'
BASE_X0, BASE_X1 = -294 * mm, 254 * mm  # the base round both axes' towers, 3mm past them
BASE_Y0, BASE_Y1 = -263.5 * mm, 199.5 * mm
BASE_T = 10 * mm  # 8.5mm or more: a lap seam's M3 flat head over its nut trap (fdm.split)
CUT_X = (-100 * mm, 70 * mm)  # the base's seams, each lap 6mm or more clear of every tower's foot
CUT_Y = (-114 * mm, 46 * mm)
LAP = 16 * mm  # each seam's overlap: 16mm clears a tower's foot
CTRL = (-190 * mm, 120 * mm)  # the controller's centre on the base (the -x, +y tile: no tower there)


def gantry(x, y):
    """A point of the gantry's frame on the base."""
    return XO + x, YO + y


def bed_axis(x, y):
    """A point of the bed axis' frame on the base (turned 90deg: its x along the world's y)."""
    return -y, Y_AT + x


def tile(x, y) -> str:
    """The base's tile (fdm.split's piece name) under a point: x index first."""
    i = sum(1 for c in CUT_X if x > c)
    j = sum(1 for c in CUT_Y if y > c)
    return f"{i}_{j}"


class Base(Part):
    """The base: a 10mm PETG plate under the whole machine, its top at z 0, an M3 heat-set insert under each of every
    tower's foot screws (placed from each axis' layout, lib/axis.py's `Geo.towers`), and under the controller four
    standoffs with an insert each for the board and four more inserts for the cover. Larger than the bed, so the plotter
    splits it in nine tiles (fdm.split), each printed flat on its underside (or, the odd ones, upside down)."""

    process = "fdm"
    rim: Length = 24 * mm  # the frame left round each lightening window (a solid tile has none); 0: a solid plate

    def windows(self) -> dict:
        """The lightening windows: tile name -> (x0, x1, y0, y1), in the tiles that carry no tower, each 20mm from a
        seam's lap (8mm each side of its line, 12mm clear) and `rim` from the base's edge, where the feet stand."""
        if self.rim.value <= 0:
            return {}
        sx = (BASE_X0 + self.rim, CUT_X[0] - 20 * mm, CUT_X[0] + 20 * mm, CUT_X[1] - 20 * mm, CUT_X[1] + 20 * mm,
              BASE_X1 - self.rim)
        sy = (BASE_Y0 + self.rim, CUT_Y[0] - 20 * mm, CUT_Y[0] + 20 * mm, CUT_Y[1] - 20 * mm, CUT_Y[1] + 20 * mm,
              BASE_Y1 - self.rim)
        return {"0_0": (sx[0], sx[1], sy[0], sy[1]), "2_0": (sx[4], sx[5], sy[0], sy[1]),
                "2_2": (sx[4], sx[5], sy[4], sy[5]), "1_1": (sx[2], sx[3], sy[2], sy[3])}

    def build(self):
        cx, cy = (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2
        self.plate = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, BASE_T).at(cx, cy, -BASE_T)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        # fdm.split makes each tile as this class again, its name in `fdm_split`: a tile takes the inserts of the
        # towers standing on it only (the whole plate, all of them)
        piece = getattr(type(self), "fdm_split", None)
        for axis, geo, world in (("x", X_GEO, gantry), ("y", Y_GEO, bed_axis)):
            for key, (at, screws) in geo.towers().items():
                if piece is not None and tile(*world(at, 0 * mm)) != piece[0]:
                    continue
                points = [world(at + dx, dy) for dx, dy in screws]
                inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=px, y=py) for px, py in points]).through(self.top)
                setattr(self, f"{axis}_{key}", inserts)
                self.allow("potential-overhang", on=inserts, reason="each insert hole's floor on a tile printed "
                                                                    "upside down: a 4.2mm round bridge")
        for name, (x0, x1, y0, y1) in self.windows().items():
            if piece is None or piece[0] == name:
                self.add(f"window_{name}", Extrude(Sketch.rect(x1 - x0, y1 - y0).on(
                    self.top, offset=xyz(x=(x0 + x1) / 2, y=(y0 + y1) / 2)), BASE_T + 1 * mm, cut=True))
        if piece is None or piece[0] == tile(*CTRL):
            cx0, cy0 = CTRL
            self.standoffs = Cylinder(STANDOFF_D / 2, STANDOFF_H).at_each([Pose(cx0 + x, cy0 + y, 0 * mm)
                                                                           for x, y in board_points()])
            self.standoff_top = Datum.frame(at=(0 * mm, 0 * mm, STANDOFF_H), normal="+z")
            self.board_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=cx0 + x, y=cy0 + y)
                                                                    for x, y in board_points()]
                                       ).through(self.standoff_top)
            self.cover_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=cx0 + x, y=cy0 + y)
                                                                    for x, y in cover_points()]).through(self.top)
            self.port("board", self.board_inserts, hardware=M3_HEATSET)


class Plotter(Assembly):
    """The machine: the base's tiles on their feet, the gantry (X) and the bed axis (Y), each a placed `BeltAxis`, and
    the controller under its cover."""

    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg
    rim: Length = 24 * mm  # the base's frame round each lightening window; 0mm: a solid plate (the compare's other option)

    def build(self):
        self.base = fdm.split(Base(rim=self.rim), at=[xyz(x=CUT_X[0]), xyz(x=CUT_X[1]), xyz(y=CUT_Y[0]), xyz(y=CUT_Y[1])],
                              overlap=LAP, extent=((BASE_X0.value, BASE_Y0.value, -BASE_T.value),
                                                   (BASE_X1.value, BASE_Y1.value, 0.0)))
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (BASE_X0 + 12 * mm, *CUT_X, BASE_X1 - 12 * mm)
                                            for y in (BASE_Y0 + 12 * mm, *CUT_Y, BASE_Y1 - 12 * mm)])
        self.x = PenAxis(pos=self.x_travel, up=self.lift).at(XO, YO, PAPER_Z)
        self.y = BedAxis(pos=self.y_travel).at(0 * mm, Y_AT, 0 * mm, turn=90 * deg)
        self.pcb = ControllerBoard()
        joint(self.ctrl_tile.board, self.pcb.mount, turn=0 * deg)  # a rectangle fits at 0 or 180deg: either
        self.cover = Cover().at(CTRL[0], CTRL[1], 0 * mm)
        self.allow("needs-fea", reason="the idler mounts, the gantry's posts, the deck and the carriage are blocks "
                                       "(L/d under 2): no beam to read in them, and the frame round them holds")
        self.allow("capacity-unknown", reason="the bed axis' front rod pressed in its left end block (the guide-rods "
                                              "rule) carries under 2N of the bed's weight; aicad has no press-fit data")

    @property
    def ctrl_tile(self):
        return getattr(self, f"base_{tile(*CTRL)}")

    def tile(self, axis, key):
        """The base's tile under a tower: it stands on one tile, the seams passing between the towers."""
        geo, world = (X_GEO, gantry) if axis == "x" else (Y_GEO, bed_axis)
        return getattr(self, f"base_{tile(*world(geo.towers()[key][0], 0 * mm))}")

    def checks(self):
        x, y = self.x, self.y
        yield mech.turns(self, [x.travel, y.travel])
        yield mech.turns(self, x.travel)
        yield mech.turns(self, y.travel)
        yield mech.turns(self, [x.lift, x.pen])
        yield from mech.belt_ok(x.belt, slide=x.travel)
        yield from mech.belt_ok(y.belt, slide=y.travel)
        out = y.travel.to(102.5 * mm)  # the bed run out to its +y end (its edge 7.5mm short of y 0), clear of the gantry's feet
        back = y.travel.to(-102.5 * mm)  # and to its -y end, clear of the bed axis' right end
        for name, ax, geo in (("x", x, X_GEO), ("y", y, Y_GEO)):
            for key in geo.towers():  # each tower's foot screws into its tile's inserts, driven from above
                tower = getattr(ax, key)
                length = 50 * mm if key == "bridge" else 45 * mm if (key == "mount" and not geo.tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws, into=getattr(self.tile(name, key),
                                                                                     f"{name}_{key}"))
                if name == "x" and key.endswith("_end"):  # under the bed's edge: the bed run out, a ball-end key
                    yield reach(tower.foot_screws, at=out, tool=ball_key(room=18 * mm))
                elif name == "y" and key.endswith("_end"):  # under the bed: run out the other way
                    yield reach(tower.foot_screws, at=out if key == "left_end" else back)
                else:
                    yield reach(tower.foot_screws)
            yield reach(ax.bridge.screws)
            yield reach(ax.mount.pull)
            yield reach([ax.pulley.grub_a, ax.pulley.grub_b])
        yield reach(x.slider.axle)
        yield reach(y.slider.axle)
        yield reach(x.bridge.post_screws_a)
        yield reach(x.bridge.post_screws_b)
        yield reach(x.servo.tab_holes, at=x.travel.to(0 * mm))
        # the sleeve's grub screws face +x: the pen run to its -x end, so the key clears the right end block
        yield reach([x.sleeve.grub_a, x.sleeve.grub_b], at=x.travel.to(-50 * mm))
        yield reach(y.deck.screws, at=back)  # the bed run out to -y, the gantry's carriage clear of the deck's screws
        yield reach(y.bed.screws, at=back)
        # the base's seams: every tile's countersunk screws, from above, the bed run out either way if it covers them
        for i in range(3):
            for j in range(3):
                for k in range(4):
                    group = getattr(getattr(self, f"base_{i}_{j}"), f"seam_screws_{k}", None)
                    if group is not None:
                        yield reach(group, at=any_of([y.travel.to(0 * mm), out, back]), tool=ball_key(room=32 * mm))
        # the controller: the board on its standoffs, the cover over it
        yield screw_fits(M3, 8 * mm, through=self.pcb.holes, into=self.ctrl_tile.board_inserts)
        yield screw_fits(M3, 25 * mm, through=self.cover.screws, into=self.ctrl_tile.cover_inserts)
        yield reach(self.cover.screws)
        yield no_interference(self.pcb, self.cover)
        yield no_interference(self.cover, self.ctrl_tile)
        yield no_interference(self.pcb, self.ctrl_tile)
        # the brief's numbers, from the model's own: the pen's reach, the sheet on the bed
        yield check("the pen reaches 200 x 280mm or more (the brief): X 290mm, Y 205mm",
                    2 * X_GEO.half * mm >= 280 * mm and 2 * Y_GEO.half * mm >= 200 * mm)
        yield check("the 297 x 210mm sheet lies on the bed (220 x 300mm), the pen's reach (205mm) centred on it, 5mm "
                    "or more of bed past the sheet's ends along Y",
                    BED_W >= 297 * mm + 2 * 1 * mm and BED_L - 2 * BED_OFF >= 0 * mm
                    and BED_OFF + BED_L / 2 >= 28 * mm + 105 * mm + 5 * mm
                    and -BED_OFF + BED_L / 2 >= -28 * mm + 105 * mm + 5 * mm)
        # each belt loop: its towers and rods, the tiles under them, on their feet (holds' default supports)
        gx = [getattr(self, f"base_{i}_{tile(*gantry(0 * mm, 0 * mm)).split('_')[1]}") for i in range(3)]
        yield holds(x.post_a, x.post_b, x.bridge, x.rods, x.mount, *gx, loads=x.belt)
        yield holds(y.bridge, y.rods, y.mount, self.base_1_0, self.base_1_1, self.base_1_2, loads=y.belt)
        # the pen carriage's weight (the servo, the sleeve, the pen): through its LM8UU on the rods, the end blocks, the tiles
        yield holds(x.carriage, x.rods, x.left_end, x.right_end, self.tile("x", "left_end"),
                    self.tile("x", "right_end"), loads="weight")
        # the bed's weight: through the carriage's LM8UU on the rods (sliding joints), the end blocks, the tiles
        yield holds(y.deck, y.carriage, y.rods, y.left_end, y.right_end, self.tile("y", "left_end"),
                    self.tile("y", "right_end"), loads="weight")


__main_part__ = Plotter
