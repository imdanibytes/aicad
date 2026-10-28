"""A three-button wired computer mouse, 118 x 63 x 39mm, its top shell one freeform moulding: aicad's freeform example
(lofts through spline sections, G1 fillets, a shell of a freeform body, injection-moulding rules).

Intake:
- Purpose: a desktop mouse for a right or left hand (symmetric), palm grip. Its size is a typical office mouse's,
  118mm long, 63mm wide, 39mm high (assumed: Logitech's M100 is 113 x 62 x 38).
- Pieces and process: the top shell, the base and the wheel are injection moulded in ABS (assumed: the usual
  choice); the main board (FR-4, 1.6mm) and two Omron D2F switches (`LimitSwitch("D2F")`) are bought.
- Moulding rules: `project.toml`'s `[mould]`, an ABS injection moulding's (min wall 1.1mm, draft 1deg, inside radius
  1mm, a two-plate mould pulled along +z; sources in `aicad.mould_rules`). The shell's wall is 1.8mm (assumed: inside Protolabs' ABS range, 1.14 to 3.56mm).
- Plain, not fancy: no side buttons, no rubber grips, no cable strain relief modelled.

Options considered:
1. A top shell whose two button tongues are cut free by slits and flex about their root (x 62), each pressing its
   switch through a post moulded under it: one moulding for the whole top. This is the usual cheap mouse, and it is
   the one chosen.
2. Separate button keys hinged on the shell: two more mouldings and a hinge each, for a crisper click.
3. A shell lofted through planar polygon sections with flat facets: easier for the kernel, but not the freeform
   test this example is for.

How it is made:
- The top shell is a smooth loft through nine sections across its length, each a straight foot and one spline over
  the top; the spline leaves the foot leaning the side 3deg in, and the end sections lean 8deg back (nose) and 10deg
  forward (tail), so every outer face draws up out of the cavity. Its nose and tail are rounded 6mm and 5mm (G1:
  `smooth` checks both; the curvature still jumps across each, 0.18 and 0.19 per mm, as `aicad measure
  'continuity(shell.body.side[top], shell.nose.faces)'` reads: aicad's fillets are rolling-ball, never G2). It is
  shelled 1.8mm open at the foot: OCCT's join offset fails on it (OCCT-160), so aicad takes the smooth offset and
  says so (`shell-smooth-offset`).
- Three slits and the wheel slot cut the tongues free (the side slits run down through the nose's sides to the
  foot), the tongues' nose is cut back 1.2mm off the base for their travel, and two posts hang from the tongues over
  the switches. Every cut and post is drafted 1.5deg, widening toward the core (from under the shell); the posts'
  roots are rounded 1mm.
- The base is a 2.5mm plate under the foot, its edge drafted by a loft to an inset copy of the foot's outline (OCCT
  cannot draft a spline's side: OCCT-161), with the optical sensor's window.
- The base is fixed by two EJOT PT K25 thread-forming screws driven up through counterbored clearance holes in it
  into two bosses moulded in the shell behind the board (5.5mm, drafted 1.5deg, grown from the foot's plane `until`
  the wall's inside, roots rounded 1.2mm). Their pilots are `hole.pilot(PT_K25, "forming", material="abs",
  wall=1.8mm)`: EJOT's ABS row, 2mm, a boss wall of at least 1.5mm, 5mm engaged; the fab pack sizes the screws (PT
  K25x7). The bosses' walls are over 60% of the shell's 1.8mm, so `mould-boss-sink` notes they may sink on the top
  (a cosmetic risk, left: a cored boss is the fix). The nose is held by the shell's foot round it (assumed: a real
  mouse hooks its base under the nose; not modelled).
- The wheel is parted at its middle plane, each half's tyre drafted 1.5deg.

What aicad checks: the shell's moulding (draft, undercuts, walls, inside corners: none flagged), both ends' fillets
G1, each post 0.3mm over its switch's plunger at rest, the wheel, the board and the base clear of the shell, the
bosses' walls round their pilots and the floor under the screw heads. It reports, and they stay visible because they
are true of the model: the posts solid, 4.7mm across at their roots on the 1.8mm wall (`mould-sink`: over Fabcon's
0.6 x, a dimple over each post on the buttons; a production mouse cores or ribs its posts), the wheel's axle hole, the
base's screw holes and the bosses' pilots straight core pins, the pilots also 8mm deep, 4 x their 2mm, over
Envalior's 2 x (`mould-core-pin`: a `Holes` hole has no draft), and the bosses' sink note (`mould-boss-sink`).
What it does not check: the tongues' flex and click force (no plastic bending check), the switches' travel through the
posts, the wheel's yoke and encoder, shrinkage.
"""
import math

from aicad import (Assembly, Box, Datum, Extrude, Fillet, Holes, Loft, Part, Shell, Sketch, deg, gap, hole,
                   mm, no_interference, smooth, xyz)
from aicad.parts import PT_K25, LimitSwitch

LEAN = 3.0  # deg: the sides lean in at the foot (the cavity's draft)
NOSE, TAIL = 8.0, 10.0  # deg: the end sections lean back (nose) and forward (tail) from upright: the caps' draft
STATIONS = [  # x (at the foot), half width, height (along the section's plane), mm
    (0, 18, 15), (14, 27, 26), (28, 30.5, 33), (45, 31, 37.5), (65, 31.5, 39), (85, 30.5, 36), (100, 27, 29),
    (112, 20, 20), (118, 14, 15)]
WALL = 1.8
DRAFT = 1.5  # deg: the mould's draft on the cut walls (the slits, the posts, the base's edge)
SLIT_END = 62  # x: the buttons' slits end here; the tongues flex about it
SPLIT = 1.2  # z: the tongues' nose is cut back to here, clear of the base: the buttons' travel room
PRESS = (44, 13)  # x, |y|: where each button's post presses its switch
PCB = 1.6  # the board's thickness; it lies on the base's top (z 0)
SW_Z = PCB + 1.5  # the switches' holes' axis: their cases' bottoms (1.5 below it) on the board
FREE = SW_Z + 6.0  # the plunger's free position (D2F: OP 5.5 + PT 0.5 over the holes' axis)
PRE = 0.3  # the post's clearance over the plunger at rest
POST_TOP = 35.25  # z: the posts' tops, inside the wall (TopShell.build)
WHEEL = (30, 10, 7, 26.5)  # x, radius, width, the axle's height
SCREWS = [(98, 12), (98, -12)]  # x, y: the base's two screws, behind the board (x 19 to 85)
BOSS_R = 2.75  # the bosses' radius at the foot's plane (5.5mm: EJOT's 2 x 2.5mm in ABS, and a little)
SCREW = PT_K25  # EJOT PT K25 (2.5mm) thread-forming screws


def section(hw, h):
    s, c = math.sin(math.radians(LEAN)), math.cos(math.radians(LEAN))
    over = [(hw * 0.95, h * 0.42), (hw * 0.62, h * 0.9), (0, h), (-hw * 0.62, h * 0.9), (-hw * 0.95, h * 0.42),
            (-hw, 0)]
    return (Sketch.path(start=(-hw * mm, 0 * mm)).line_to((hw * mm, 0 * mm), key="foot")
            .spline_through([(u * mm, v * mm) for u, v in over], start_tangent=(-s, c), end_tangent=(-s, -c),
                            key="top")
            .close())


def leaning(x, deg_):
    a = math.radians(deg_)
    return Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal=(math.cos(a), 0, -math.sin(a)))


class TopShell(Part):
    """The top shell (moulded ABS, 1.8mm wall): the loft, its rounded ends, the shell, the button slits, the wheel
    slot, the tongues' nose cut back off the base and the two posts; ports `press_l` and `press_r` are the posts' ends."""

    def build(self):
        sections = []
        for i, (x, hw, h) in enumerate(STATIONS):
            if i == 0:
                frame = leaning(x, NOSE)
            elif i == len(STATIONS) - 1:
                frame = leaning(x, -TAIL)
            else:
                frame = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"st{i}", frame)
            sections.append(section(hw, h).on(frame))
        self.body = Loft(sections)
        self.nose = Fillet(6 * mm, edges_between=(self.body.start, self.body.side["top"]))
        self.tail = Fillet(5 * mm, edges_between=(self.body.end, self.body.side["top"]))
        self.shell = Shell(self.body.side["foot"], WALL * mm)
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
        # down; aicad has no extrude up to a face, so the top is set by hand inside the wall: over the post's top
        # (r 2.43) the wall's inner face reads z 33.53 to 34.99 and its outer face 35.48 to 36.84 (rays at r 2.5,
        # before the cuts); the slope further forward leaves no height inside the wall over a whole post
        px, py = PRESS
        self.post_l = Extrude(Sketch.circle(1.75 * mm).at(px * mm, py * mm, (FREE + PRE) * mm), (POST_TOP - FREE - PRE) * mm,
                              taper=-DRAFT * deg)
        self.post_r = Extrude(Sketch.circle(1.75 * mm).at(px * mm, -py * mm, (FREE + PRE) * mm), (POST_TOP - FREE - PRE) * mm,
                              taper=-DRAFT * deg)
        inner = self.shell.inner(self.body.side["top"])
        self.root_l = Fillet(1 * mm, edges_between=(self.post_l.side, inner))
        self.root_r = Fillet(1 * mm, edges_between=(self.post_r.side, inner))
        # the base's screw bosses: from the foot's plane up to the wall's inside, widening upward (the core draws
        # them down), their pilots from below
        self.foot_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.boss = Extrude(Sketch.circle(BOSS_R * mm).on(self.foot_plane).at_each([(x * mm, y * mm) for x, y in SCREWS]),
                            until=inner, taper=-DRAFT * deg)
        self.boss_root = Fillet(1.2 * mm, edges_between=(self.boss.side, inner))  # 1.2: a drafted root reads under its radius
        self.pilots = Holes(hole.pilot(SCREW, "forming", material="abs", wall=WALL * mm), depth=8 * mm).through(
            self.boss.start)
        self.port("press_l", self.post_l.start)
        self.port("press_r", self.post_r.start)

    def checks(self):
        yield smooth(self.body.side["top"], self.nose.faces)
        yield smooth(self.body.side["top"], self.tail.faces)


def foot_outline(z, inset=0.0):
    """The shell's foot as a closed outline at height z (mm): the end sections' straight feet and a spline through the
    stations' half widths down each side, `inset` in from it."""
    pts = [(x, hw - inset) for x, hw, _ in STATIONS]
    x0, x1 = pts[0][0] + inset, pts[-1][0] - inset
    side = [(x * mm, y * mm) for x, y in pts[1:-1]]
    return (Sketch.path(start=(x0 * mm, -pts[0][1] * mm)).line_to((x0 * mm, pts[0][1] * mm), key="nose")
            .spline_through([*side, (x1 * mm, pts[-1][1] * mm)], key="left")
            .line_to((x1 * mm, -pts[-1][1] * mm), key="tail")
            .spline_through([(x * mm, -y * mm) for x, y in reversed(pts[1:-1])] + [(x0 * mm, -pts[0][1] * mm)],
                            key="right")
            .close()).at(0 * mm, 0 * mm, z * mm)


class Base(Part):
    """The base: a 2.5mm plate under the shell's foot, its edge drafted, with the sensor's window and the two screws'
    counterbored clearance holes, drilled from below."""

    def build(self):
        # its edge drafted by a loft to an inset copy of the outline: OCCT's draft cannot tilt a spline's side (OCCT-161)
        self.plate = Loft([foot_outline(-2.5), foot_outline(0, 2.5 * math.tan(math.radians(DRAFT)))])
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
