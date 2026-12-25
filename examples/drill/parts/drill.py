"""A 12V cordless drill-driver's housing: two clamshell halves injection moulded in ABS, 129 x 46 x 177mm, parted
on the drill's middle plane: aicad's injection-moulding example (drafted spline outlines, G2 rims, bosses grown to a
curved wall, lettering).

Intake:
- Purpose: the housing of a compact 12V drill-driver (assumed: a compact 12V drill's size, its battery slid into the
  base; the chuck, at +x, stands proud of the nose). The motor, gearbox, chuck, trigger switch and the 12V slide-on battery
  are bought; they are not modelled (the housing is the test).
- Pieces and process: two halves, right (y >= 0) and left, each a two-plate injection moulding in ABS (assumed: the
  usual choice for a tool housing; glass-filled PA is the step up), pulled out along +y and -y from the parting plane
  y = 0. `project.toml`'s `[mould]` holds an ABS moulding's rules (min wall 1.1mm, draft 1deg, inside radius 1mm;
  Protolabs and Fabcon, `aicad.kits.mould.mould_rules`).
- Plain, not fancy: no rubber overmould on the grip, no LED, no belt clip, no forward/reverse slider; five screws.

Options considered:
1. Two clamshell halves parted on the middle plane, joined by five self-tapping screws from the left half into
   bosses on the right: what nearly every drill does, and the one chosen.
2. A one-piece grip with a separate gear-case cover: a side-action core for the grip's hollow, a costlier mould.
3. Halves snapped together: no screws, but a housing that holds a motor's torque wants screws.

How it is made (each half; `SIDE` mirrors it):
- The side outline (`outline`) is lines and two splines (the grip's front and back), its corners filleted 14 to 18mm,
  extruded 23mm from the parting plane with 1.5deg of draft: a tapered prism of a smooth spline outline, built with
  ruled sides (`taper=` on a spline, OCCT-161's way round).
- The outer rim is rounded 11mm G2 (`Fillet(..., continuity="G2")`): a curvature-continuous blend all round, not the
  rolling ball's G1 (whose curvature jumps 1/r at each edge). It is shelled 2mm open at the parting plane (the smooth
  offset: OCCT-160).
- Five screw bosses (9mm at the parting plane, drafted 1.5deg, roots rounded 1mm) grow from the parting plane `until`
  the wall's inside (`Extrude(..., until=faces)`): no heights read off by hand. The right half's take pilots for EJOT
  PT K30 thread-forming screws (`hole.pilot(PT_K30, "forming", material="abs", wall=2mm)`: EJOT's ABS row, a 2.4mm
  pilot, a boss wall of at least 1.8mm, 6mm engaged), 12mm deep; the left half's take 3.4mm clearance holes for them
  (`hole.clearance(PT_K30)`) under 6.4mm counterbores for the heads, cut from outside `until` 3mm short of the parting
  plane (`offset=-3mm`), the clearance holes drilled from the counterbores' floors. The fab pack finds the five
  screws, PT K30x10, a 3mm grip and 7mm engaged.
- The trigger's opening is a 16 x 18mm pocket 8mm into each half from the parting plane; four drafted slots vent the
  motor at the barrel's rear.
- "AICAD" stands 0.4mm proud of the right half, raised `until` the end face and the G2 round it crosses
  (`Sketch.text`); "12V" is sunk 0.4mm into the left half's battery base. Both are drafted 1.5deg, narrowing away
  from the face (aicad insets each glyph's outline itself: OCCT's draft fails on font outlines, OCCT-200).

What it reports: the halves do not interfere; the moulding lints find the counterbores' floors and the letters' feet
sharp inside corners; the bosses solid below their pilots, 10mm across on a 2mm wall, sinking the face opposite
(`mould-sink`: Fabcon's 0.6 x the wall), and their 3.3mm walls round the pilots over 60% of that wall
(`mould-boss-sink`, an info: the screw's own rule); the pilots' core pins 12mm deep, 5 x their 2.4mm and straight,
and the clearance holes' pins straight (`mould-core-pin`: Envalior's 2 x for a blind pin under 5mm, and drafted pins;
a `Holes` hole is straight). Those are true of the model and stay visible: a production drill cores its bosses out
round the screw and drafts its pins. Not modelled: the parting line's shut-off and the mould's gates, ejector pins and
cooling, the motor and the battery's latch."""

from aicad import (
    Assembly,
    Datum,
    Extrude,
    Fillet,
    Holes,
    Part,
    Shell,
    Sketch,
    deg,
    mm,
    hole,
    no_interference,
)
from aicad.kits.formed import Mould
from aicad.parts import PT_K30

WIDTH = 23.0  # the half's depth from the parting plane (the housing is 46mm wide)
WALL = 2.0
DRAFT = 1.5  # deg on the sides
RIM = 11.0  # the G2 round on each half's outer rim


def outline(s):
    """The side outline in (x, z), x forward (the chuck at +x), z up; `s` maps x to the sketch's u (-1: the right
    half's frame, whose u is -x)."""
    def p(x, z):
        return (s * x * mm, z * mm)

    def t(dx, dz):
        return (s * dx, dz)

    return (Sketch.path(start=p(30, 0))
            .line_to(p(126, 0), key="sole").fillet(14 * mm)
            .line_to(p(140, 46), key="toe").fillet(14 * mm)
            .line_to(p(110, 52), key="toe_top")
            .spline_through([p(101, 64), p(100, 86), p(105, 106), p(113, 120), p(124, 128)],
                            start_tangent=t(110 - 140, 52 - 46), end_tangent=t(150 - 124, 132 - 128), key="grip_front")
            .line_to(p(150, 132), key="chin").fillet(14 * mm)
            .line_to(p(152, 170), key="nose").fillet(16 * mm)
            .line_to(p(36, 178), key="top").fillet(18 * mm)
            .line_to(p(14, 150), key="tail").fillet(14 * mm)
            .line_to(p(66, 130), key="belly")
            .spline_through([p(70, 116), p(66, 92), p(58, 70), p(48, 54)],
                            start_tangent=t(66 - 14, 130 - 150), end_tangent=t(30 - 48, 48 - 54), key="grip_back")
            .line_to(p(30, 48), key="heel_top").fillet(14 * mm)
            .close(key="heel", fillet=14 * mm))


BOSSES = [(72, 158), (128, 152), (80, 76), (52, 22), (112, 22)]  # (x, z) of the screws joining the halves
# each root whole on the end wall's flat: OCCT can't round one over the seam with the rim's round (OCCT-474)
BOSS_R = 4.5  # the bosses' radius at the parting plane (9mm: room round the left half's counterbores)
SCREW = PT_K30  # the five screws joining the halves: EJOT PT K30 (3mm) thread-forming screws
PILOT = hole.pilot(SCREW, "forming", material="abs", wall=WALL * mm)  # 2.4mm, EJOT's ABS row
CLEAR = hole.clearance(SCREW)  # 3.4mm, ISO 273 medium
HEAD = 3.2  # the left half's counterbores' radius (a 5.5mm pan head)
FLOOR = 3.0  # the counterbores' floor over the parting plane
VENTS = [(34 + 7 * i, 160) for i in range(4)]  # (x, z): the motor's cooling slots, on the barrel's rear
TRIGGER = (107, 110)  # (x, z): the trigger's opening in the grip's front, 16 x 18mm, 8mm deep in each half
LOGO = (95, 162)  # (x, z): "AICAD" raised 0.4mm on the right half's barrel
RATING = (82, 24)  # (x, z): "12V" sunk 0.4mm into the left half's battery base


class Half(Part):
    """One clamshell half (moulded ABS), `SIDE` +1 (right, y >= 0) or -1 (left)."""

    SIDE = 1

    def build(self):
        s = self.SIDE
        self.parting = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=(0, s, 0))
        self.body = Extrude(outline(-s).on(self.parting), WIDTH * mm, taper=DRAFT * deg)
        self.round = Fillet(RIM * mm, edges_between=(self.body.end, self.body.side), continuity="G2")
        self.hollow = Shell(self.body.start, WALL * mm)
        inner = [self.hollow.inner(self.body.end), self.hollow.inner(self.round.faces)]
        at = lambda x, z: (-s * x * mm, z * mm)
        self.boss = Extrude(Sketch.circle(BOSS_R * mm).on(self.parting).at_each([at(x, z) for x, z in BOSSES]),
                            until=inner, taper=-DRAFT * deg)
        self.boss_root = Fillet(1 * mm, edges_between=(self.boss.side, self.hollow.inner(self.body.end)))
        self.mouth = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=(0, -s, 0))  # the parting plane, facing out
        self.trigger = Extrude(Sketch.rect(16 * mm, 18 * mm).on(self.mouth, offset=(s * TRIGGER[0] * mm, TRIGGER[1] * mm)),
                               8 * mm, cut=True, taper=DRAFT * deg)
        self.trigger_root = Fillet(1 * mm, edges_between=(self.trigger.end, self.trigger.side))
        self.outside = Datum.frame(at=(0 * mm, s * (WIDTH + 2) * mm, 0 * mm), normal=(0, s, 0))
        self.vents = Extrude(Sketch.slot(16 * mm, 3 * mm, along="v").on(self.outside).at_each(
            [at(x, z) for x, z in VENTS]), cut=True, taper=DRAFT * deg)


class Right(Half):
    """The right half (y >= 0): pilot holes in its bosses for the screws from the left."""

    SIDE = 1
    mould = Mould.two_plate(pull="+y")

    def build(self):
        super().build()
        self.inside = Datum.frame(at=(0 * mm, (WIDTH - 1) * mm, 0 * mm), normal=(0, 1, 0))  # within the end wall
        self.logo = Extrude(Sketch.text("AICAD", 9 * mm).on(self.inside, offset=(-LOGO[0] * mm, LOGO[1] * mm)),
                            until=[self.body.end, self.round.faces], offset=0.4 * mm, taper=DRAFT * deg)
        self.pilots = Holes(PILOT, depth=12 * mm).through(self.boss.start)


class Left(Half):
    """The left half (y <= 0): clearance holes through its bosses, counterbored from outside for the screw heads."""

    SIDE = -1
    mould = Mould.two_plate(pull="-y")

    def build(self):
        super().build()
        self.counterbores = Extrude(Sketch.circle(HEAD * mm).on(self.outside).at_each(
            [(x * mm, z * mm) for x, z in BOSSES]), cut=True, until=self.boss.start, offset=-FLOOR * mm,
            taper=DRAFT * deg)
        self.clear = Holes(CLEAR, depth=FLOOR * mm).through(self.counterbores.end)  # each floor to the parting plane
        self.rating = Extrude(Sketch.text("12V", 10 * mm).on(self.outside, offset=(RATING[0] * mm, RATING[1] * mm)),
                              cut=True, until=self.body.end, offset=-0.4 * mm, taper=DRAFT * deg)


class Drill(Assembly):
    """The housing: the two halves meeting at the parting plane y = 0."""

    def build(self):
        self.right = Right()
        self.left = Left()

    def checks(self):
        yield no_interference(self.right, self.left)


__main_part__ = Drill
