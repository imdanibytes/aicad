"""An A6 pen plotter, aicad's first whole machine: one belt axis (lib/axis.py's `BeltAxis`) built once and placed
twice. X is a fixed gantry carrying the pen; Y, the same class turned 90deg, drives a moving paper bed under it. Two
NEMA 17 on GT2 6mm belts, 8mm rods and LM8UU, an SG90 lifting the pen; everything printed is PETG (ASA beside the
motors), the base a printed plate in four tiles (fdm.split) on nine rubber feet.
`aicad build parts/plotter.py -o x_travel=50mm -o y_travel=-70mm -o lift=30deg` moves the pen, the bed and the lift.

Intake. Given (this example's brief): a pen plotter for A6 (a 105 x 148mm drawing area); FDM, PETG on a 0.4mm
nozzle, a 220 x 220 x 250mm bed, so the base is split; two NEMA 17 on GT2 belts and 20T pulleys; 8mm rods and LM8UU;
an SG90 lifting a Ø8 to 12mm pen 3 to 5mm; tensionable belts; on rubber feet on a desk; every screw driven from
above once it stands. Assumed (typical, labelled): 200mm/s and 2000mm/s² (a hobby plotter's), NEMA 17-40 motors, a
17g pen, M3 screws into M3 heat-set inserts, a 4mm hardboard paper bed bought and cut to size (entered as plywood:
aicad has no hardboard).

Options. (1) Kinematics: a fixed gantry on X over a moving bed on Y (chosen) or a moving gantry (X riding on two Y
rails). The moving bed keeps both motors and belts still, one belt in the bed's middle pulls it square on two rods
(a gantry driven from one side racks, or needs a second motor or a cross-shaft); its price is the footprint, the
bed's travel plus the bed (406mm along y). (2) Guides: 8mm rods with LM8UU (chosen: the bearings' pockets, the rods'
seats and sag and the belt's frame are checks aicad has for them) or MGN12 rails (stiffer, dearer; not modelled).
(3) A belt (chosen: the axes are horizontal and fast; a 20T pulley moves 40mm a turn) or a lead screw (slower; it
holds a vertical axis). (4) The axes as one class placed twice (chosen: one design, checked once in its own frame,
its travel, belt and parts exported for the machine's checks) or two flat copies mapped into one assembly by hand.
(5) The base printed and split (the brief) or a bought board.

Pieces. Per axis (lib/axis.py): two rod end blocks, the motor's bridge (the gantry's a plate on two posts), the
idler's mount and its slider (a Slide the pull screw locks), the carriage; the gantry's carriage carries the pen
sleeve and the SG90, the bed's a deck under the paper bed. The base: four printed tiles. Bought: two NEMA 17 and
20T pulleys, two 20T idlers, two GT2 6mm belts (cut 612 and 698mm), four 8mm rods, eight LM8UU, an SG90 and its horn,
a pen, the hardboard bed, nine SJ5003 feet, M3 screws and inserts, an M3 nut in each tensioner and the seams' nuts.

Layout (mm; x and y the world's, z up, the base's top at z 0). The gantry's frame at (-16, -40, 72.5), so the pen
(x 16, y 40 on its carriage) stands over x 0, y 0 and the gantry's z 0 is the paper's level: its rods along x at y
-60 and -20, z 97.5, its towers standing 72.5mm down to the base. The bed axis' frame at (0, 28, 0) turned 90deg:
its rods along y at x ±20, z 25, its bed's top at z 72.5. Its origin is 28mm along y from the pen so its towers and
the gantry's leave a gap for the base's seam: the pen draws the bed from 102mm on its -y side of centre to 46mm on
its +y side, so the 220 x 125mm bed carries the sheet 28mm toward its motor end. The base, 361.5 x 406 x 10mm
(-201 to 160.5, -179 to 227), is cut at x -49 (between the gantry's left end block and the bed axis) and y 30
(between the gantry's inner post and the bed axis' right end block), each lap 6mm or more clear of a tower's foot:
tiles of 160 to 217.5mm a side with their laps, inside the 220mm bed. Every tower stands on one tile, screwed down
from above into the tile's inserts; the feet stand under the tiles' corners and the seams' crossing.

Loads. Each belt's tension (Gates' general 44.5N a span) pulls its motor's bridge and its idler's mount together;
the rods, bearing on both, carry it between them, the towers' screws into the tiles hold them down, and the
gantry's loop crosses the x seam (holds rates the seam's seven M3 as its joint). The bed's weight (the deck, the bed,
the carriage) rides the Y carriage's four LM8UU on the rods, sliding joints that hold it across the rods only, down
through the end blocks to the tiles and their feet. holds passes on both belt loops and on the bed's weight: the
gantry's worst member at x0.52 of its allowable, the bed axis' x0.11, the weight's x0.024.

Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the bed's board and the horn's sizes are
assumed, labelled); guide-rods (each axis' left end block presses its front rod, the rest slide); bearing-retention
(shouldered press pockets, two from either end); lead-screw (none: belts); motor-mount (each motor's plate follows
the nema_motor card, M3x8 into the motor's threads, ASA); stroke (turns over the two axes' rectangle, each axis
alone, and the pen lift; the bearings, the lift, the sleeve, the pen, the deck and the bed carried); reach (every
screw from above with the machine on its feet and the desk under them: the bed run out to an end for the screws
under it, the gantry's end blocks with a ball-end key, the sleeve's grub screws with the pen at -50mm); nut-traps
(each slider's captive M3 nut, dropped in from the top; the seams' nuts from below); load-path (holds above, and
belt_ok's frame rule on both belts); belt (open belts in printed tooth clamps; each tensioner's 24mm of take-up
against belt_ok's need under 8mm); drive-sizing (mech.drives and mech.sag in each axis, measured in place); pen-lift
(mech.Swing on the horn, mech.Follower on the sleeve: 0 to 30deg lifts the pen 4.82mm; mech.lifts passes).
designing-for-fdm: each part's docstring names the face on the bed; the tiles print flat, the odd two upside down
(fdm.split), their inserts' floors then short bridges (allowed); the base is 10mm, not 8, because fdm.split refuses
an M3 flat-head lap under 8.5mm; its laps 16mm (2 x the plate), since the default 24mm would reach a tower's foot.
fitting-parts: every hole is a hole spec (clearance, insert, pilot, bore, nut_trap, belt_clamp); the towers' foot
screws are M3x10 into the tiles' inserts (the low bridge's M3x50 and mount's M3x45 through their bodies).
"""
from aicad import (M3, M3_HEATSET, Angle, Assembly, Box, Datum, Holes, Length, Part, Pose, ball_key, deg, hole,
                   holds, mm, reach, screw_fits, xyz)
from aicad.kits import fdm, mech
from aicad.parts import Foot

from lib.axis import PAPER_Z, X_GEO, Y_GEO, BedAxis, PenAxis

XO, YO = -16 * mm, -40 * mm  # the gantry's origin: the pen (x 16, y 40 on its carriage) over x 0, y 0
Y_AT = 28 * mm  # the bed axis' origin along y: its towers clear of the gantry's, the base's seam between them
BASE_X0, BASE_X1 = -201 * mm, 160.5 * mm  # the base round both axes' towers, 2.5mm and 2mm past them
BASE_Y0, BASE_Y1 = -179 * mm, 227 * mm  # 3mm past the bed axis' motor bridge and its idler mount
BASE_T = 10 * mm  # 8.5mm or more: a lap seam's M3 flat head over its nut trap (fdm.split)
CUT_X, CUT_Y = -49 * mm, 30 * mm  # the base's seams, each lap 6mm or more clear of every tower's foot
LAP = 16 * mm  # each seam's overlap: 2 x the plate (the default 3 x would cross a tower's foot or the bed)


def gantry(x, y):
    """A point of the gantry's frame on the base."""
    return XO + x, YO + y


def bed_axis(x, y):
    """A point of the bed axis' frame on the base (turned 90deg: its x along the world's y)."""
    return -y, Y_AT + x


def tile(x, y) -> str:
    """The base's tile (fdm.split's piece name) under a point: x index first."""
    return f"{int(x > CUT_X)}_{int(y > CUT_Y)}"


class Base(Part):
    """The base: a 10mm PETG plate under the whole machine, its top at z 0, an M3 heat-set insert under each of every
    tower's foot screws (placed from each axis' layout, lib/axis.py's `Geo.towers`). Larger than the bed, so the
    plotter splits it in four tiles (fdm.split), each printed flat on its underside (or, the odd two, upside down)."""

    process = "fdm"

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


class Plotter(Assembly):
    """The machine: the base's tiles on their feet, the gantry (X) and the bed axis (Y), each a placed `BeltAxis`."""

    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = fdm.split(Base(), at=[xyz(x=CUT_X), xyz(y=CUT_Y)], overlap=LAP)
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (BASE_X0 + 12 * mm, CUT_X, BASE_X1 - 12 * mm)
                                            for y in (BASE_Y0 + 12 * mm, CUT_Y, BASE_Y1 - 12 * mm)])
        self.x = PenAxis(pos=self.x_travel, up=self.lift).at(XO, YO, PAPER_Z)
        self.y = BedAxis(pos=self.y_travel).at(0 * mm, Y_AT, 0 * mm, turn=90 * deg)
        self.allow("needs-fea", reason="the idler mounts, the gantry's posts, the deck and the carriage are blocks "
                                       "(L/d under 2): no beam to read in them, and the frame round them holds")
        self.allow("capacity-unknown", reason="the bed axis' front rod pressed in its left end block (the guide-rods "
                                              "rule) carries under 2N of the bed's weight; aicad has no press-fit data")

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
        out = y.travel.to(74 * mm)  # the bed run out to its +y end, clear of the gantry and the bed axis' left end
        back = y.travel.to(-74 * mm)  # and to its -y end, clear of the bed axis' right end
        for name, ax, geo in (("x", x, X_GEO), ("y", y, Y_GEO)):
            for key in geo.towers():  # each tower's foot screws into its tile's inserts, driven from above
                tower = getattr(ax, key)
                length = 50 * mm if key == "bridge" else 45 * mm if (key == "mount" and not geo.tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws, into=getattr(self.tile(name, key),
                                                                                     f"{name}_{key}"))
                if name == "x" and key.endswith("_end"):  # under the bed's edge: the bed run out, a ball-end key
                    yield reach(tower.foot_screws, at=out, tool=ball_key())
                elif name == "y" and key.endswith("_end"):  # under the bed: run out the other way
                    yield reach(tower.foot_screws, at=out if key == "left_end" else back)
                else:
                    yield reach(tower.foot_screws)
            yield reach(ax.bridge.screws)
            yield reach(ax.mount.pull)
            yield reach([ax.pulley.grub_a, ax.pulley.grub_b])
        yield reach(x.bridge.post_screws_a)
        yield reach(x.bridge.post_screws_b)
        yield reach(x.servo.tab_holes, at=x.travel.to(0 * mm))
        # the sleeve's grub screws face +x: the pen run to its -x end, so the key clears the right end block
        yield reach([x.sleeve.grub_a, x.sleeve.grub_b], at=x.travel.to(-50 * mm))
        yield reach(y.deck.screws, at=out)
        yield reach(y.bed.screws, at=out)
        # each belt loop: its towers and rods, the tiles under them, on their feet (holds' default supports)
        yield holds(x.post_a, x.post_b, x.bridge, x.rods, x.mount, self.tile("x", "post_a"), self.tile("x", "mount"),
                    loads=x.belt)
        yield holds(y.bridge, y.rods, y.mount, self.tile("y", "bridge"), self.tile("y", "mount"), loads=y.belt)
        # the bed's weight: through the carriage's LM8UU on the rods (sliding joints), the end blocks, the tiles
        yield holds(y.deck, y.carriage, y.rods, y.left_end, y.right_end, self.tile("y", "left_end"),
                    self.tile("y", "right_end"), loads="weight")


__main_part__ = Plotter
