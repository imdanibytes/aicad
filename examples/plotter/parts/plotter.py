"""An A6 pen plotter, aicad's first whole machine: one belt axis (lib/axis.py's `BeltAxis`) built once and placed
twice. X is a fixed gantry carrying the pen; Y, the same class turned 90deg, drives a moving paper bed under it. Two
NEMA 17 on GT2 6mm belts, 8mm rods and LM8UU, an SG90 lifting the pen; everything printed is PETG (ASA beside the
motors), the base a printed plate in four tiles (fdm.split) on nine rubber feet. W1: an EiBotBoard on a printed tray,
both motors' stock leads to it, the pen lift's servo through a junction on the carriage and a chain-rated cable from
there, a free span across X, clipped down to the board; cables_ok over both axes, the cut list exported.
`aicad build parts/plotter.py -o x_travel=50mm -o y_travel=-70mm -o lift=30deg` moves the pen, the bed and the lift.
`aicad export parts/plotter.py --format cables` writes the cut list and the WireViz harness (out/cables/).

Intake. Given (this example's brief): a pen plotter for A6 (a 105 x 148mm drawing area); FDM, PETG on a 0.4mm
nozzle, a 220 x 220 x 250mm bed, so the base is split; two NEMA 17 on GT2 belts and 20T pulleys; 8mm rods and LM8UU;
an SG90 lifting a Ø8 to 12mm pen 3 to 5mm; tensionable belts; on rubber feet on a desk; every screw driven from
above once it stands. Assumed (typical, labelled): 200mm/s and 2000mm/s² (a hobby plotter's), NEMA 17-40 motors, a
17g pen, M3 screws into M3 heat-set inserts, a 4mm hardboard paper bed bought and cut to size (entered as plywood:
aicad has no hardboard). W1, the wiring: the controller is the catalogue's EiBotBoard (a plotter's: two steppers and
a servo; 56.9mm square, its four M3 holes on a 48.26mm square, SparkFun's board file), on a printed tray screwed to
the base. Each NEMA 17-40 states the 17HS19's lead (`Nema(17, 40*mm, lead="LEAD_17HS19")`, typical for a generic motor:
StepperOnline's drawing gives 1000 ± 15mm and a Harwin 2.54mm 4-pin housing, its colours and pins), its 4mm bundle
typical (no maker publishes one) and laid at 10 x d + d/2, R42 (Kabelschlepp's standard-flex figure, aicad's choice; W2:
its inner surface). The
SG90's lead is stated (`SG90_LEAD`: about 250mm, 3 cores, 4mm, not chain-rated; no maker publishes it). The servo's
cable across X is igus' CF9_3X014 (3 x 0.14mm², 4mm, 15g/m, 5 x d moving and laid still: R22 with d/2; its catalogue
2012).
Every end is a terminal port with hardware=HARWIN_254 (the 17HS19 lead's own housing, which the EBB's 2.54mm headers
take): the board's three on its tray, and the junction on the pen carriage, the catalogue's nearest to the SG90's own
2.54mm plug (its 4 pins against the servo's 3 cores). Where the EBB's headers stand is this example's: no drawing in
the research places them (assumed).

Options. (1) Kinematics: a fixed gantry on X over a moving bed on Y (chosen) or a moving gantry (X riding on two Y
rails). The moving bed keeps both motors and belts still, one belt in the bed's middle pulls it square on two rods
(a gantry driven from one side racks, or needs a second motor or a cross-shaft); its price is the footprint, the
bed's travel plus the bed (406mm along y). (2) Guides: 8mm rods with LM8UU (chosen: the bearings' pockets, the rods'
seats and sag and the belt's frame are checks aicad has for them) or MGN12 rails (stiffer, dearer; not modelled).
(3) A belt (chosen: the axes are horizontal and fast; a 20T pulley moves 40mm a turn) or a lead screw (slower; it
holds a vertical axis). (4) The axes as one class placed twice (chosen: one design, checked once in its own frame,
its travel, belt and parts exported for the machine's checks) or two flat copies mapped into one assembly by hand.
(5) The base printed and split (the brief) or a bought board. (6) W1, Decision 36: the servo's cable through a drag
chain on the gantry (the spec's IGUS_08_10_R25: 180mm, 9 links for X's 105mm, 69.3mm tall) or as a free span across
X (chosen). A chain needs a fixed member along X to lie on, and the gantry has none with room for 69mm: between the
end blocks (x -128.5 to 96.5) the pen carriage fills y -70 to 20 and z 85.5 to 133, the belt runs over it to z
132.5 and the pen stands to z 203. So the CF9_3X014 spans from the carriage to the left end block at its k_moving
(R22), rated for it, 71.6mm of slack at the carriage's left end (drawn taut: a loop or a tie takes it up). (7) The
board on the front left tile (chosen) or the left rear one (the plan's first place: x -201 to -41, y 22 to 227,
clear of both axes' travel too). In front, Y's motor, turned half round on its shaft, runs its lead straight along
the base into the board and X's lead drops onto it from its connector; at the rear Y's lead would cross the machine
under X's motor with clips, at R42 round the posts' toes, and X's motor would turn its lead round. The servo's cable,
at R22, is the one that travels: down the left end block and through the gap between the posts' toes.

Pieces. Per axis (lib/axis.py): two rod end blocks, the motor's bridge (the gantry's a plate on two posts), the
idler's mount and its slider (a Slide the pull screw locks), the carriage; the gantry's carriage carries the pen
sleeve and the SG90, the bed's a deck under the paper bed. The base: four printed tiles. W1: the board's tray
(`BoardTray`). Bought: two NEMA 17 and 20T pulleys, two 20T idlers, two GT2 6mm belts (cut 612 and 698mm), four 8mm
rods, eight LM8UU, an SG90 and its horn, a pen, the hardboard bed, nine SJ5003 feet, M3 screws and inserts, an M3 nut
in each tensioner and the seams' nuts, two HT_T18R ties (W2: through the servo cable's printed tie slots); W1: an
EiBotBoard and its cables, from `aicad export parts/plotter.py --format
cables` (out/cables/plotter.cuts.tsv): 0.45m of CF9_3X014 (the servo's cable, cut 400mm +51/−0: its free spans 356.3mm
at their worst, x_travel 52.5mm with the sampling's 0.5mm, x 1.05 on its terminal and moving spans (W2: the span
between its clips cut taut), and its two housings' 10mm each), five HARWIN_254
housings (each cable end at a terminal or the junction), and the leads as they come, not cut: the two 17HS19 leads
(1000mm; 88.5 and 101.8mm used, the rest a coil to stow) and the SG90's own (250mm; 19.2mm used to the junction).

Layout (mm; x and y the world's, z up, the base's top at z 0). The gantry's frame at (-16, -40, 72.5), so the pen
(x 16, y 40 on its carriage) stands over x 0, y 0 and the gantry's z 0 is the paper's level: its rods along x at y
-60 and -20, z 97.5, its towers standing 72.5mm down to the base. The bed axis' frame at (0, 28, 0) turned 90deg:
its rods along y at x ±20, z 25, its bed's top at z 72.5. Its origin is 28mm along y from the pen so its towers and
the gantry's leave a gap for the base's seam: the pen draws the bed from 102mm on its -y side of centre to 46mm on
its +y side, so the 220 x 125mm bed carries the sheet 28mm toward its motor end. The base, 361.5 x 406 x 10mm
(-201 to 160.5, -179 to 227), is cut at x -49 (between the gantry's left end block and the bed axis) and y 30
(between the gantry's inner post and the bed axis' right end block), each lap 6mm or more clear of a tower's foot:
tiles of 160 to 217.5mm a side with their laps, inside the 220mm bed. Every tower stands on one tile, screwed down
from above into the tile's inserts; the feet stand under the tiles' corners and the seams' crossing. W1: the board's
tray at (-150, -137), in front of the gantry's posts on the front left tile, its four screws into that tile's
inserts, the board on its standoffs (its top at z 13.6). The cables, each a declared run aicad solves at every pose:
X's lead from its motor's connector (y -68, z 80, n -y) down onto the board's back edge from above; Y's from its
motor's connector (turned to face -x: x -28, y -141, z 7.5) straight along the base into the board's +x edge; the
servo's lead from its case's far end out through a slot in the pocket's back wall to the junction on the block's
back face (y 18 at x_travel 0, n +y); the servo's cable from there, the free span across X, looping up behind the
carriage and down to a tie slot in the left end block's back face (x -122, z 64, the cable on down the face; W2: two
2.9 x 1.5mm slots and a 2mm bridge, printed in, for an HT_T18R), down that face and over the inner post's toe (a
tie slot in its top, z 10, its bridge 3.3mm: the toe prints up, so its legs are pulled across their layers), through
the 22mm gap between the posts' toes under X's motor and into the board's back edge.

Loads. Each belt's tension (Gates' general 44.5N a span) pulls its motor's bridge and its idler's mount together;
the rods, bearing on both, carry it between them, the towers' screws into the tiles hold them down, and the
gantry's loop crosses the x seam (holds rates the seam's seven M3 as its joint). The bed's weight (the deck, the bed,
the carriage) rides the Y carriage's four LM8UU on the rods, sliding joints that hold it across the rods only, down
through the end blocks to the tiles and their feet. holds passes on both belt loops and on the bed's weight: the
gantry's worst member at x0.56 of its allowable, the bed axis' x0.11, the weight's x0.024. The machine weighs 5.03kg
(4.96kg before W1: the tray 44g, the board 13g, the servo's cable 5g; a stock lead's weight is unpublished, so it has
no mass); it passes 221 checks (145 before W1: cables_ok's 48, the tray's and the board's screws; W2: cables_ok's
six on each of its two tie slots, span and lead_in on each of its four cables, every still span within its 250mm).

Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the bed's board and the horn's sizes are
assumed, labelled); guide-rods (each axis' left end block presses its front rod, the rest slide; each LM8UU in a
shouldered press pocket, two from either end); lead-screw (none: belts); motor-mount (each motor's plate follows
the nema_motor card, M3x8 into the motor's threads, ASA; Y's motor turned half round on its shaft, which its square
of screws allows); stroke (turns over the two axes' rectangle, each axis alone, and the pen lift; the bearings, the
lift, the sleeve, the pen, the deck and the bed carried; the cables re-solved at every step); reach (every screw
from above with the machine on its feet and the desk under them: the bed run out to an end for the screws under it,
the gantry's end blocks with a ball-end key, the sleeve's grub screws with the pen at -50mm; the tray's and the
board's screws with a plain key); nut-traps
(each slider's captive M3 nut, dropped in from the top; the seams' nuts from below); load-path (holds above, and
belt_ok's frame rule on both belts); belt (open belts in printed tooth clamps; each tensioner's 24mm of take-up
against belt_ok's need under 8mm); drive-sizing (mech.drives and mech.sag in each axis, measured in place); pen-lift
(mech.Swing on the horn, mech.Follower on the sleeve: 0 to 30deg lifts the pen 4.82mm; mech.lifts passes); cables
(both motors' stock leads straight to the board, each reaching with a coil to stow; the SG90's own lead to a junction
on the carriage, which it never leaves, so it never flexes; from there the chain-rated CF9_3X014 across X, the one
span that moves, at R22, its 71.6mm of slack named, tied down the left end block and the inner post's toe in printed
tie slots (W2: a push mount's barbs would stand in the base under the toe; an adhesive clip there would sit on a face
printed up); every end
at a terminal port; cables_ok(self, by=[x.travel, y.travel]) passes, the pen lift moving no end; the cut list
exported).
designing-for-fdm: each part's docstring names the face on the bed; the tiles print flat, the odd two upside down
(fdm.split), their inserts' floors then short bridges (allowed); the carriage's lead slot's roof a 5mm bridge
(allowed); the board's tray flat, standoffs up; the base is 10mm, not 8, because fdm.split refuses
an M3 flat-head lap under 8.5mm; its laps 16mm (2 x the plate), since the default 24mm would reach a tower's foot.
fitting-parts: every hole is a hole spec (clearance, insert, pilot, bore, nut_trap, belt_clamp); the towers' foot
screws are M3x10 into the tiles' inserts (the low bridge's M3x50 and mount's M3x45 through their bodies); the
board's tray's M3x8 counterbored into its tile's inserts, the board's M3x8 into the tray's.
"""
from aicad import (M3, M3_HEATSET, Angle, Assembly, Box, Cylinder, Datum, Holes, Length, Part, Pose, ball_key, deg,
                   hole, holds, joint, min_wall, mm, reach, screw_fits, xyz)
from aicad.kits import fdm, mech
from aicad.parts import EIBOTBOARD, HARWIN_254, Board, Cable, CableSpec, Foot, cables_ok

from lib.axis import PAPER_Z, X_GEO, Y_GEO, BedAxis, PenAxis

XO, YO = -16 * mm, -40 * mm  # the gantry's origin: the pen (x 16, y 40 on its carriage) over x 0, y 0
Y_AT = 28 * mm  # the bed axis' origin along y: its towers clear of the gantry's, the base's seam between them
BASE_X0, BASE_X1 = -201 * mm, 160.5 * mm  # the base round both axes' towers, 2.5mm and 2mm past them
BASE_Y0, BASE_Y1 = -179 * mm, 227 * mm  # 3mm past the bed axis' motor bridge and its idler mount
BASE_T = 10 * mm  # 8.5mm or more: a lap seam's M3 flat head over its nut trap (fdm.split)
CUT_X, CUT_Y = -49 * mm, 30 * mm  # the base's seams, each lap 6mm or more clear of every tower's foot
LAP = 16 * mm  # each seam's overlap: 2 x the plate (the default 3 x would cross a tower's foot or the bed)
TRAY_AT = (-150 * mm, -137 * mm)  # W1: the board's tray, in front of the gantry's posts on the front left tile
TRAY_W, TRAY_T, POST_H = 76 * mm, 6 * mm, 6 * mm  # the tray's plate and its standoffs
TRAY_SCREWS = 33 * mm  # its four M3 at x, y ±33: 4.5mm outside the board's 56.9mm square, clear of its edge
SG90_LEAD = CableSpec("SG90_LEAD", od=4 * mm, cores=3, flex_rated=False, stock=250 * mm,
                      source="stated: the SG90's lead, about 250mm; no maker publishes it")


def gantry(x, y):
    """A point of the gantry's frame on the base."""
    return XO + x, YO + y


def bed_axis(x, y):
    """A point of the bed axis' frame on the base (turned 90deg: its x along the world's y)."""
    return -y, Y_AT + x


class Base(Part):
    """The base: a 10mm PETG plate under the whole machine, its top at z 0, an M3 heat-set insert under each of every
    tower's foot screws (placed from each axis' layout, lib/axis.py's `Geo.towers`) and (W1) of the board's tray's.
    Larger than the bed, so the plotter splits it in four tiles (fdm.split), each printed flat on its underside (or,
    the odd two, upside down)."""

    process = "fdm"

    def build(self):
        cx, cy = (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2
        self.plate = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, BASE_T).at(cx, cy, -BASE_T)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        # a tile fdm.split prints upside down: each insert hole's floor faces the bed
        flipped = self.print_direction == (0, 0, -1)
        # every tower's inserts: fdm.split keeps each on the tile it lies on (self.base.holding("x_mount"))
        for axis, geo, world in (("x", X_GEO, gantry), ("y", Y_GEO, bed_axis)):
            for key, (at, screws) in geo.towers().items():
                points = [world(at + dx, dy) for dx, dy in screws]
                inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=px, y=py) for px, py in points]).through(self.top)
                setattr(self, f"{axis}_{key}", inserts)
                if flipped:
                    self.allow("potential-overhang", on=inserts, reason="each insert hole's floor on a tile printed "
                                                                        "upside down: a 4.2mm round bridge")
        # W1: the board's tray's four screws
        tx, ty = TRAY_AT
        self.tray = Holes(hole.insert(M3_HEATSET), at=[xyz(x=tx + sx * TRAY_SCREWS, y=ty + sy * TRAY_SCREWS)
                                                       for sx in (-1, 1) for sy in (-1, 1)]).through(self.top)
        if flipped:
            self.allow("potential-overhang", on=self.tray, reason="each insert hole's floor on a tile printed "
                                                                  "upside down: a 4.2mm round bridge")


class BoardTray(Part):
    """W1: the EiBotBoard's tray (PETG, printed flat, standoffs up): a 76 x 76 x 6mm plate, four Ø8 x 6mm standoffs
    at the board's holes (a 48.26mm square, SparkFun's board file), an M3 heat-set insert in each, and four M3
    counterbored down through its corners into the front left tile's inserts. 6mm thick, not 4, so an M3's
    counterbore leaves 2.8mm under its head (4mm would leave 0.8); 76mm square, so its screws stand 4.5mm clear of the
    board's edge for the key. Its origin at the plate's underside's centre, under the board's. The board's terminals
    for the three cables are its ports (Decision 18: a board's connectors are not ports), each n the way its cable
    arrives, against it, with hardware=HARWIN_254 (the 17HS19 lead's own 2.54mm housing, StepperOnline's drawing, on
    the EBB's 2.54mm headers): where on the board the headers stand is this example's (no drawing places them), X's
    taken from above near its back edge, 2mm over its components, Y's at its +x edge and the servo's at its back
    edge, each 2mm off the edge and 2.4mm over the board."""

    process = "fdm"

    def build(self):
        self.plate = Box(TRAY_W, TRAY_W, TRAY_T)
        self.posts = Cylinder(4 * mm, POST_H).on(self.plate.top).at_each(
            [xyz(x=u, y=v) for u, v in EIBOTBOARD.pattern()])
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=sx * TRAY_SCREWS, y=sy * TRAY_SCREWS) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plate.top)
        self.port("standoffs", self.inserts)
        pcb = TRAY_T + POST_H + EIBOTBOARD.thickness.value * mm  # the board's top
        half = EIBOTBOARD.length.value / 2 * mm
        tx, ty = TRAY_AT
        x_motor = XO + X_GEO.motor_x - tx  # under X's motor's axis: its lead drops onto the board from its connector
        y_motor = Y_AT + Y_GEO.motor_x - ty  # in line with Y's motor's axis: its lead runs straight along the base
        servo = -20 * mm  # in the 22mm gap between the gantry's posts' toes (x -174.5 to -152.5), 6.5mm off X's lead
        for name, at, n in (("x_motor", (x_motor, half - 3.45 * mm, pcb + EIBOTBOARD.parts_h.value * mm + 2 * mm),
                             "+z"),
                            ("y_motor", (half + 2 * mm, y_motor, pcb + 2.4 * mm), "+x"),
                            ("servo", (servo, half + 2 * mm, pcb + 2.4 * mm), "+y")):
            setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=HARWIN_254)

    def checks(self):
        yield min_wall()


class Plotter(Assembly):
    """The machine: the base's tiles on their feet, the gantry (X) and the bed axis (Y), each a placed `BeltAxis`;
    W1: the board on its tray and the four cables (the module's docstring: Layout)."""

    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = fdm.split(Base(), at=[xyz(x=CUT_X), xyz(y=CUT_Y)], overlap=LAP)
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (BASE_X0 + 12 * mm, CUT_X, BASE_X1 - 12 * mm)
                                            for y in (BASE_Y0 + 12 * mm, CUT_Y, BASE_Y1 - 12 * mm)])
        self.x = PenAxis(pos=self.x_travel, up=self.lift).at(XO, YO, PAPER_Z)
        self.y = BedAxis(pos=self.y_travel).at(0 * mm, Y_AT, 0 * mm, turn=90 * deg)
        # W1: the EiBotBoard on its tray, both motors' stock leads to it, the pen lift's servo through a junction on
        # the carriage and a chain-rated cable from there, a free span across X, clipped down to the board
        self.tray = BoardTray().at(*TRAY_AT, 0 * mm)
        self.board = Board(spec=EIBOTBOARD)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        self.x_lead = Cable("LEAD_17HS19", ends=(self.x.motor.lead, self.tray.x_motor))
        self.y_lead = Cable("LEAD_17HS19", ends=(self.y.motor.lead, self.tray.y_motor))
        self.servo_lead = Cable(SG90_LEAD, ends=(self.x.servo.lead, self.x.servo_join))
        self.servo_cable = Cable("CF9_3X014", ends=(self.x.servo_join, self.tray.servo),
                                 via=[self.x.clip_in, self.x.clip_toe])
        self.allow("needs-fea", reason="the idler mounts, the gantry's posts, the deck and the carriage are blocks "
                                       "(L/d under 2): no beam to read in them, and the frame round them holds")
        self.allow("capacity-unknown", reason="the bed axis' front rod pressed in its left end block (the guide-rods "
                                              "rule) carries under 2N of the bed's weight; aicad has no press-fit data")
        for lead in (self.x_lead, self.y_lead):  # the two leads only: another cable's current still warns
            self.allow("cable-current", on=lead,
                       reason="the 17HS19's stock leads at its 2A winding: their gauge is unpublished, and their 1.74A "
                              "at 40°C rests on an assumed AWG 24 (VDE 0298-4 group 2); the board's driver current is "
                              "not modelled yet")

    def checks(self):
        x, y = self.x, self.y
        yield mech.turns(self, [x.travel, y.travel])
        yield mech.turns(self, x.travel)
        yield mech.turns(self, y.travel)
        yield mech.turns(self, [x.lift, x.pen])
        yield from mech.belt_ok(x.belt, slide=x.travel)
        yield from mech.belt_ok(y.belt, slide=y.travel)
        yield from cables_ok(self, by=[x.travel, y.travel])
        out = y.travel.to(74 * mm)  # the bed run out to its +y end, clear of the gantry and the bed axis' left end
        back = y.travel.to(-74 * mm)  # and to its -y end, clear of the bed axis' right end
        for name, ax, geo in (("x", x, X_GEO), ("y", y, Y_GEO)):
            for key in geo.towers():  # each tower's foot screws into its tile's inserts, driven from above
                tower, inserts = getattr(ax, key), f"{name}_{key}"
                length = 50 * mm if key == "bridge" else 45 * mm if (key == "mount" and not geo.tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws,
                                 into=getattr(self.base.holding(inserts), inserts))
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
        # W1: the tray into its tile's inserts, the board onto the tray's
        yield screw_fits(M3, 8 * mm, through=self.tray.screws, into=self.base.holding("tray").tray)
        yield reach(self.tray.screws)
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)
        # each belt loop: its towers and rods, the tiles under them (each holding its towers' inserts), on their
        # feet (holds' default supports)
        tile = self.base.holding
        yield holds(x.post_a, x.post_b, x.bridge, x.rods, x.mount, tile("x_post_a"), tile("x_mount"), loads=x.belt)
        yield holds(y.bridge, y.rods, y.mount, tile("y_bridge"), tile("y_mount"), loads=y.belt)
        # the bed's weight: through the carriage's LM8UU on the rods (sliding joints), the end blocks, the tiles
        yield holds(y.deck, y.carriage, y.rods, y.left_end, y.right_end, tile("y_left_end"), tile("y_right_end"),
                    loads="weight")


__main_part__ = Plotter
