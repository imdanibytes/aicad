"""A three-button wired computer mouse, 118 x 63 x 39mm, its top shell one freeform moulding: aicad's freeform example
(a skin through a curve network of closed splines, a hollow skin, injection-moulding rules).

Intake:
- Purpose: a desktop mouse for a right or left hand (symmetric), palm grip. Its size is a typical office mouse's,
  118mm long, 63mm wide, 39mm high (assumed: Logitech's M100 is 113 x 62 x 38).
- Pieces and process: the top shell, the base and the wheel are injection moulded in ABS (assumed: the usual
  choice); the main board (FR-4, 1.6mm) and two Omron D2F switches (`LimitSwitch("D2F")`) are bought.
- Moulding rules: `project.toml`'s `[mould]`, an ABS injection moulding's (min wall 1.1mm, draft 1deg, inside radius
  1mm, a two-plate mould pulled along +z; sources in `aicad.kits.mould.mould_rules`). The shell's wall is 1.8mm (assumed: inside Protolabs' ABS range, 1.14 to 3.56mm).
- Plain, not fancy: no side buttons, no rubber grips, no cable strain relief modelled.

Options considered:
1. A top shell whose two button tongues are cut free by slits and flex about their root (x 62), each pressing its
   switch through a post moulded under it: one moulding for the whole top. This is the usual cheap mouse, and it is
   the one chosen.
2. Separate button keys hinged on the shell: two more mouldings and a hinge each, for a crisper click.
3. A shell lofted through planar polygon sections with flat facets: easier for the kernel, but not the freeform
   test this example is for.
4. (Its first model, 2026-10-27) a loft through nine sections across its length, each a straight foot and a spline
   over the top, its nose and tail rounded 6mm and 5mm: G1 only, the curvature jumping 0.18 per mm across each round,
   and shelled by the smooth offset (OCCT-160). Replaced by the network (freeform round two, 2026-10-28).

How it is made:
- The top shell is one skin through a curve network (`Skin.network`), as a designer draws it: the foot's outline (a
  closed spline through its half widths, nose round to tail), five level rings above it (each the foot's outline
  scaled about the crown to where the profiles reach that level), and four profiles from the foot up to the top: the
  nose's and the tail's along the middle, and each side's across the crown. The skin is the Gordon surface through
  rings and profiles: curvature-continuous everywhere, closing smooth at the top (every profile arrives level), with
  no seam and no fillet. The profiles leave the foot leaning the nose 11deg back, the tail 10deg forward and the sides
  3deg in, so every outer face draws up out of the cavity. It is hollow, a 1.8mm wall open at the foot (`wall=`: the
  inner skin through the rings moved in along the surface's normal), its rim flat on the floor.
- Three slits and the wheel slot cut the tongues free (the side slits run down through the nose's sides to the
  foot), the tongues' nose is cut back 1.2mm off the base for their travel, and two posts hang from the tongues over
  the switches. Every cut and post is drafted 1.5deg, widening toward the core (from under the shell); the posts'
  roots are rounded 1mm.
- The base is a 2.5mm plate under the foot, its spline edge drafted 1.5deg (`Draft` of a curved side: aicad's own
  ruled draft, OCCT-161), with the optical sensor's window.
- The base is fixed by two EJOT PT K25 thread-forming screws driven up through counterbored clearance holes in it
  into two bosses moulded in the shell behind the board (5.5mm, drafted 1.5deg, grown from the foot's plane `until`
  the wall's inside, roots rounded 1.2mm). Their pilots are `hole.pilot(PT_K25, "forming", material="abs",
  wall=1.8mm)`: EJOT's ABS row, 2mm, a boss wall of at least 1.5mm, 5mm engaged; the fab pack sizes the screws (PT
  K25x7). The bosses' walls are over 60% of the shell's 1.8mm, so `mould-boss-sink` notes they may sink on the top
  (a cosmetic risk, left: a cored boss is the fix). The nose is held by the shell's foot round it (assumed: a real
  mouse hooks its base under the nose; not modelled).
- The wheel is parted at its middle plane, each half's tyre drafted 1.5deg.

What aicad checks: the shell's moulding (draft, undercuts, walls, inside corners: none flagged), each post 0.3mm over
its switch's plunger at rest, the wheel, the board and the base clear of the shell, the bosses' walls round their
pilots and the floor under the screw heads. It reports, and they stay visible because they are true of the model: the
posts solid, 4.7mm across at their roots on the 1.8mm wall (`mould-sink`: over Fabcon's 0.6 x, a dimple over each post
on the buttons; a production mouse cores or ribs its posts), the wheel's axle hole, the base's screw holes and the
bosses' pilots straight core pins, the pilots also 8mm deep, 4 x their 2mm, over Envalior's 2 x (`mould-core-pin`: a
`Holes` hole has no draft), and the bosses' sink note (`mould-boss-sink`). What it does not check: the tongues' flex
and click force (no plastic bending check), the switches' travel through the posts, the wheel's yoke and encoder,
shrinkage. """
import math

from aicad import (Assembly, Box, Datum, Draft, Extrude, Fillet, Holes, Part, Sketch, Skin, deg, gap, hole, mm,
                   no_interference, xyz)
from aicad.kits.devices import LimitSwitch
from aicad.parts import PT_K25

WALL = 1.8
DRAFT = 1.5  # deg: the mould's draft on the cut walls (the slits, the posts, the base's edge)
SLIT_END = 62  # x: the buttons' slits end here; the tongues flex about it
SPLIT = 1.2  # z: the tongues' nose is cut back to here, clear of the base: the buttons' travel room
PRESS = (44, 13)  # x, |y|: where each button's post presses its switch
PCB = 1.6  # the board's thickness; it lies on the base's top (z 0)
SW_Z = PCB + 1.5  # the switches' holes' axis: their cases' bottoms (1.5 below it) on the board
FREE = SW_Z + 6.0  # the plunger's free position (D2F: OP 5.5 + PT 0.5 over the holes' axis)
PRE = 0.3  # the post's clearance over the plunger at rest
# z: the posts' tops, inside the wall: over a post's top (r 2.43) the wall's inner face reads z 32.5 to 34.4 and its
# outer face 35.7 to 36.9 (rays down at r 2.43, before the cuts); an Extrude until= the inner face ends on an offset
# of it, a degree-14 B-spline patch that slowed every point classified against the shell 0.3s
POST_TOP = 35.35
WHEEL = (30, 10, 7, 26.5)  # x, radius, width, the axle's height
SCREWS = [(98, 12), (98, -12)]  # x, y: the base's two screws, behind the board (x 19 to 85)
BOSS_R = 2.75  # the bosses' radius at the foot's plane (5.5mm: EJOT's 2 x 2.5mm in ABS, and a little)
SCREW = PT_K25  # EJOT PT K25 (2.5mm) thread-forming screws


CROWN = 65.0  # x: the crown, where the shell is highest and widest
LEVELS = [0, 8, 15, 24, 31, 36, 38.2]  # z: the level rings (the foot, then each a level the profiles are given at)
TOP = 39.0
# the profiles (guides), each given at the levels, then the top (where each arrives level: `Skin.network`'s tip):
FRONT = [0, 1.6, 4.5, 11, 22, 36, 50]  # x up the nose, along the middle (y 0): leaning back 11deg at the foot
BACK = [118, 116.6, 113.5, 106, 97, 85, 78]  # x up the tail: leaning forward 10deg at the foot
ACROSS = [31.5, 31.1, 30.0, 27.0, 22.5, 16.0, 9.0]  # |y| up each side at the crown: leaning in 3deg at the foot
# the foot: its half widths along it, from the nose (x 0) round to the tail (x 118): the plan outline, a closed spline
FOOT = [(2, 11), (6, 18.5), (14, 27), (28, 30.5), (45, 31), (65, 31.5), (85, 30.5), (100, 27), (110, 21), (115.5, 13)]


def foot_ring():
    """The foot's outline (x, y), counterclockwise seen from above from the nose: down the right side (-y) to the
    tail, back up the left."""
    right = [(x, -y) for x, y in FOOT]
    return [(0.0, 0.0), *right, (118.0, 0.0), *[(x, -y) for x, y in reversed(right)]]


def level_ring(i):
    """The foot's outline scaled to level i: about the crown, its front half to where the nose's profile reaches
    the level, its back half to the tail's, its width to the side's (so each profile crosses it at its own point)."""
    front, back, half = (CROWN - FRONT[i]) / CROWN, (BACK[i] - CROWN) / (118 - CROWN), ACROSS[i] / ACROSS[0]
    z = LEVELS[i]
    return [((CROWN + (x - CROWN) * (front if x < CROWN else back)) * mm, y * half * mm, z * mm)
            for x, y in foot_ring()]


def profiles():
    """The four profiles, from the foot to the top, in the order they cross each ring: the nose's, the right side's,
    the tail's, the left side's."""
    zs = LEVELS
    top = (CROWN * mm, 0 * mm, TOP * mm)
    nose = [(x * mm, 0 * mm, z * mm) for x, z in zip(FRONT, zs)] + [top]
    tail = [(x * mm, 0 * mm, z * mm) for x, z in zip(BACK, zs)] + [top]
    right = [(CROWN * mm, -y * mm, z * mm) for y, z in zip(ACROSS, zs)] + [top]
    left = [(CROWN * mm, y * mm, z * mm) for y, z in zip(ACROSS, zs)] + [top]
    return [nose, right, tail, left]


class TopShell(Part):
    """The top shell (moulded ABS, 1.8mm wall): one skin through its curve network, hollow and open at the foot; the
    button slits, the wheel slot, the tongues' nose cut back off the base and the two posts; ports `press_l` and
    `press_r` are the posts' ends."""

    def build(self):
        rings = [level_ring(i) for i in range(len(LEVELS))] + [(CROWN * mm, 0 * mm, TOP * mm)]
        self.body = Skin.network(rings, profiles(), around=32, along=24, wall=WALL * mm, open="start")
        t = math.tan(math.radians(DRAFT))
        # every cut runs down from a plane over the shell to z -1 and widens downward by the draft (the core, under the
        # shell, draws its walls)
        self.relief = Extrude(Sketch.rect(30 * mm, 44 * mm).at(-3 * mm, 0 * mm, SPLIT * mm), (SPLIT + 1) * mm, cut=True,
                              taper=-DRAFT * deg)
        top, over = 34.0, 44.0  # a slit's width is given at the top's height, its sketch at `over`
        slit = lambda w: Sketch.slot((SLIT_END + 8) * mm, (w - 2 * (over - top) * t) * mm)
        mid = (SLIT_END - 8) / 2
        self.slit_mid = Extrude(slit(1.2).at(mid * mm, 0 * mm, over * mm), (over + 1) * mm, cut=True, taper=-DRAFT * deg)
        self.slit_l = Extrude(slit(1.2).at(mid * mm, 22 * mm, over * mm), (over + 1) * mm, cut=True, taper=-DRAFT * deg)
        self.slit_r = Extrude(slit(1.2).at(mid * mm, -22 * mm, over * mm), (over + 1) * mm, cut=True, taper=-DRAFT * deg)
        x, r, w, _ = WHEEL
        self.wheel_slot = Extrude(Sketch.slot(26 * mm, (w + 2 - 2 * (over - top) * t) * mm).at(x * mm, 0 * mm, over * mm),
                                  (over + 1) * mm, cut=True, taper=-DRAFT * deg)
        # the posts: from just over each switch's plunger up into the wall, widening upward so the core draws them
        # down; their tops end inside the wall (`POST_TOP`)
        px, py = PRESS
        self.post_l = Extrude(Sketch.circle(1.75 * mm).at(px * mm, py * mm, (FREE + PRE) * mm), (POST_TOP - FREE - PRE) * mm,
                              taper=-DRAFT * deg)
        self.post_r = Extrude(Sketch.circle(1.75 * mm).at(px * mm, -py * mm, (FREE + PRE) * mm), (POST_TOP - FREE - PRE) * mm,
                              taper=-DRAFT * deg)
        self.root_l = Fillet(1 * mm, edges_between=(self.post_l.side, self.body.inner))
        self.root_r = Fillet(1 * mm, edges_between=(self.post_r.side, self.body.inner))
        # the base's screw bosses: from the foot's plane up to the wall's inside, widening upward (the core draws
        # them down), their pilots from below
        self.foot_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.boss = Extrude(Sketch.circle(BOSS_R * mm).on(self.foot_plane).at_each([(x * mm, y * mm) for x, y in SCREWS]),
                            until=self.body.inner, taper=-DRAFT * deg)
        self.boss_root = Fillet(1.2 * mm, edges_between=(self.boss.side, self.body.inner))  # 1.2: a drafted root reads under its radius
        self.pilots = Holes(hole.pilot(SCREW, "forming", material="abs", wall=WALL * mm), depth=8 * mm).through(
            self.boss.start)
        self.port("press_l", self.post_l.start)
        self.port("press_r", self.post_r.start)


def foot_outline(z):
    """The shell's foot as a closed outline at height z (mm): one closed spline through the foot ring's points."""
    return Sketch.spline([(x * mm, y * mm) for x, y in foot_ring()]).at(0 * mm, 0 * mm, z * mm)


class Base(Part):
    """The base: a 2.5mm plate under the shell's foot, its edge drafted, with the sensor's window and the two screws'
    counterbored clearance holes, drilled from below."""

    def build(self):
        # its edge drafted about its underside: a spline's side, drafted by aicad's ruled draft (OCCT-161)
        self.plate = Extrude(foot_outline(-2.5), 2.5 * mm)
        self.edge = Draft(self.plate.side, DRAFT * deg, neutral=self.plate.start)
        self.window = Extrude(Sketch.slot(14 * mm, 8 * mm).at(62 * mm, 0 * mm, 0.5 * mm), 4 * mm, cut=True,
                              taper=DRAFT * deg)
        self.screws = Holes(hole.clearance(SCREW, seat="counterbore"), at=[xyz(x=x * mm, y=y * mm) for x, y in SCREWS]
                            ).through(self.plate.start)


class Board(Part):
    """The main board (bought): FR-4, 1.6mm, carrying the switches."""

    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(66 * mm, 36 * mm, PCB * mm).at(52 * mm, 0 * mm, 0 * mm)


class Wheel(Part):
    """The scroll wheel: a moulded disc parted at its middle plane, each half's tyre drafted, on a 2mm axle (the axle's
    yoke and the encoder are not modelled)."""

    def build(self):
        _, r, w, _ = WHEEL
        self.mid = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.upper = Extrude(Sketch.circle(r * mm), w / 2 * mm, taper=DRAFT * deg)
        self.lower = Extrude(Sketch.circle(r * mm).on(self.mid), w / 2 * mm, taper=DRAFT * deg)
        self.rim_u = Fillet(1.5 * mm, edges_between=(self.upper.side, self.upper.end))
        self.rim_l = Fillet(1.5 * mm, edges_between=(self.lower.side, self.lower.end))
        self.axle = Holes(2 * mm, depth=w * mm).through(self.upper.end)


class Mouse(Assembly):
    """The mouse: the shell on the base, the board on the base under it, the switches on the board under the posts,
    the wheel in its slot."""

    def build(self):
        self.shell = TopShell()
        self.base = Base()
        self.board = Board()
        px, py = PRESS
        self.switch_l = LimitSwitch("D2F").at(px * mm, (py - 2.9) * mm, SW_Z * mm)
        self.switch_r = LimitSwitch("D2F").at(px * mm, (-py - 2.9) * mm, SW_Z * mm)
        x, _, _, z = WHEEL
        self.wheel = Wheel().at(x * mm, 0 * mm, z * mm, axis="+y")

    def checks(self):
        yield gap(self.shell.press_l, self.switch_l.actuator, at_least=0.1 * mm, at_most=0.5 * mm)
        yield gap(self.shell.press_r, self.switch_r.actuator, at_least=0.1 * mm, at_most=0.5 * mm)
        yield no_interference(self.shell, self.wheel)
        yield no_interference(self.shell, self.base)
        yield no_interference(self.shell, self.board)


__main_part__ = Mouse
