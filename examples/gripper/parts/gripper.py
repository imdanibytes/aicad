"""A one-piece printed flexure gripper: aicad's compliant-mechanism example (the flex kit).

Intake:
- Purpose: a small parallel-jaw gripper for a hobby robot arm, gripping objects about 18 to 34mm across (a marker, a
  cork, a 25mm ball; assumed: the user asked for "a flexure gripper printed in one piece").
- Make: the fingers, their guides and the drive's shuttle are one PETG print, laid flat on the bed, 10mm deep, with
  no joint, pin or bearing in the mechanism: it moves by its leaves bending. PETG rather than PLA: PLA is stiffer and
  stronger but brittle in fatigue and creeps when held bent; PETG takes the bending without cracking and is the
  printed material aicad has S-N data for (Kim and Huang 2021). Nylon flexes better still but warps and needs drying.
- Drive: a micro servo, the MG90S (its drive train is metal, which a gripper held stalled on an object wears less
  than the SG90's nylon), turning a horn whose 2mm pin rides in a slot across the shuttle (a Scotch yoke). The pin
  is a bought ISO 8734 dowel, pressed into the horn's arm (drilled and reamed H7 for it). The flex kit solves it as a
  crank (`m.crank`): the servo's turn is the pose, the pin held on the slot's line through the shuttle, and the
  torque the servo must give comes out of the solve, checked against half its stall torque.
- Guide: two more ISO 8734 2mm dowels, pressed into the servo bracket's plate (reamed H7), ride in slots along the
  shuttle's travel in a tab behind it: the shuttle is held sideways by those pins as well as by the leaves'
  symmetry, so a grip that pulls one side harder cannot push it across (`m.guide`). The guide slots' ends are hard
  stops (`m.stop`) 3mm either way: 0.58mm past the servo's 14deg turn, so a servo set past its range bottoms the
  shuttle on the pins instead of bending the leaves further.

Options considered:
1. Two parallelogram fingers (two parallel leaves each, so the jaw translates and stays parallel), each pulled in
   by a link from a central shuttle through a short leaf hinge at each end: the link's slant multiplies the shuttle's
   travel about 1.7 times at the jaw. Chosen: parallel jaws, every leaf bends gently, and the drive is one point.
2. Fingers on single cantilever leaves: simplest, but the jaws swing and tilt, and the leaf's root takes the whole
   bend.
3. Notch (circular cut-out) hinges for the links (`m.notch`): compact and precise, but their bending crowds into a
   neck that a 0.4mm nozzle prints as two lines at best, and their stress is high for their travel.
4. The shuttle on its own parallel leaf pair across its travel instead of a guide pin: a flexure through and through,
   but the leaves would run along x through the links' sweep, and the 2.4mm stroke asks them to be over 45mm long.

The mechanism is printed in the middle of its travel: the jaws are 28mm apart at rest (the print), and the servo
opens them to 36.1mm at +14deg and closes them to 19.2 at -14deg (counter-clockwise from above: the crank's turn), so
each leaf bends only half the stroke either way.

What aicad checks (flex.checks): every leaf's stress under PETG's short-load allowable along the layers (their root
fillets' Kt counted), their fatigue over 100,000 open-and-close cycles, buckling of the leaves pressed in
compression, that each leaf prints as two whole perimeters in the layers and no two pieces fuse on the bed, that
nothing collides along the travel or in a grip, and that the servo's torque can drive it and grip 20 and 30mm
objects, the guide pin's side force and the stops' gaps. The assembly checks that the servo, its horn and the two
pins clear the print and the bracket. Not checked: the servo bracket's own strength, the pins' wear in their slots
and friction there, and creep under a long grip."""
import math

from aicad import (
    Angle,
    Assembly,
    Box,
    Extrude,
    Holes,
    Part,
    Sketch,
    deg,
    mm,
    no_interference,
    sim,
    xyz,
)
from aicad.cards._core import Source, sourced
from aicad.catalog import M2, M3
from aicad.core.units import N
from aicad.hole import clearance, dowel, pilot
from aicad.kits import flex
# the servo, its horn and the MG90S's drawing (its heights below) are the mech kit's catalogue
from aicad.kits.mech import MG90S, Servo, ServoHorn, horn
from aicad.parts import DowelPin, dowel_pin

DEPTH = 10.0  # mm: the print's height (its leaves' depth)
T = 0.9  # mm: a leaf, two lines at a 0.4mm nozzle (0.45mm each)
ROOT = 1.0  # mm: each leaf's root fillets
PIN_R = 10.0  # mm: the horn's pin from the servo's axis
SHAFT = (-PIN_R, 17.0)  # the servo's axis: the pin, at rest, on the shuttle's centre line
TURN = 14.0  # deg: the servo's turn each way (the shuttle moves 10·sin 14deg = 2.42mm)
GUIDES = ((-2.5, 28.0), (2.5, 32.0))  # the guide pins, in the bracket's plate, through the shuttle's tab: 4mm apart
# along the travel, so the two hold the shuttle's turn as well as its place across
STOP_GAP = 3.0  # mm: the guide slot's ends from the pin (its 8mm slot, 2.2 wide, round a 2mm pin)


def _lug(p, u, into: int, length=4.0, width=5.0):
    """A small block whose edge through `p` is square to `u`, standing on the side `into` (+1 along u, −1 against):
    a leaf at an angle ends square on it."""
    cx, cy = p[0] + into * length / 2 * u[0], p[1] + into * length / 2 * u[1]
    return Sketch.rect(length * mm, width * mm).at(cx * mm, cy * mm, turn=math.degrees(math.atan2(u[1], u[0])) * deg)


def _rect(x0, y0, x1, y1):
    return Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm)


def _side(s, x0, y0, x1, y1):
    """The rect from x0 to x1 (the right side's) on side `s` (+1 right, −1 left: mirrored)."""
    return _rect(min(s * x0, s * x1), y0, max(s * x0, s * x1), y1)


def mechanism(lp=60.0, x1=40.0, x2=56.0, hinge=22.0, shuttle_at=(6.0, 11.0), arm_at=(34.0, 60.0), jaw=14.0,
              t=T, root=ROOT, turn=TURN, torque=None, guided=True) -> flex.Mechanism:
    """The gripper's mechanism: the base (ground), the shuttle the servo's crank drives, and on each side a finger
    (`arm_r`, `arm_l`) on two parallel leaves `lp` long at x = `x1` and `x2`, pulled by a link (`link_r`, `link_l`)
    from the shuttle at `shuttle_at` to the finger at `arm_at` through a `hinge`-long leaf at each end; the shuttle
    held sideways by the guide pin (`guided`), its slot's ends the hard stops."""
    m = flex.Mechanism(depth=DEPTH * mm)
    # the base: the gripper's mount, behind the leaves' feet (y = 0)
    m.body("base", _rect(-66, -20, 66, 0), ground=True)
    # the shuttle, with the slot across it the horn's pin rides in (2.2mm for the 2mm pin), and its tab behind with
    # the guide pin's slot along its travel
    slot = Sketch.slot(6 * mm, 2.2 * mm).at(-1 * mm, 17 * mm)  # 2mm of wall at its near end
    guide_slots = [Sketch.slot((2 * (STOP_GAP - 0.1) + 2.2) * mm, 2.2 * mm, along="v").at(x * mm, y * mm)
                   for x, y in GUIDES]
    sx, sy = shuttle_at
    ax, ay = arm_at
    d = math.hypot(ax - sx, ay - sy)
    u = ((ax - sx) / d, (ay - sy) / d)
    m.body("shuttle", _rect(-sx, 8, sx, 25), _lug((sx, sy), u, -1), _lug((-sx, sy), (-u[0], u[1]), -1),
           _rect(-6, 24, 6, GUIDES[1][1] + STOP_GAP + 2.3), cuts=[slot, *guide_slots])
    for side, s in (("r", 1), ("l", -1)):
        us = (s * u[0], u[1])
        # the finger: a bar over its two leaves, a finger forward from its inner end, a jaw pad at its tip
        m.body(f"arm_{side}", _side(s, 30, lp, x2 + 6, lp + 8), _side(s, 30, lp + 8, 37, 100),
               _side(s, jaw, 88, 37, 100), _lug((s * ax, ay), us, +1))
        a0 = (s * sx + hinge * us[0], sy + hinge * us[1])
        a1 = (s * ax - hinge * us[0], ay - hinge * us[1])
        mid = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
        link = Sketch.rect(math.dist(a0, a1) * mm, 5 * mm).at(mid[0] * mm, mid[1] * mm,
                                                             turn=math.degrees(math.atan2(us[1], us[0])) * deg)
        m.body(f"link_{side}", link)
        for k, x in enumerate((x1, x2)):
            m.leaf(f"guide{k}_{side}", "base", f"arm_{side}", start=(s * x * mm, 0 * mm), end=(s * x * mm, lp * mm),
                   t=t * mm, root=root * mm)
        m.leaf(f"hinge_in_{side}", "shuttle", f"link_{side}", start=(s * sx * mm, sy * mm),
               end=(a0[0] * mm, a0[1] * mm), t=t * mm, root=root * mm)
        m.leaf(f"hinge_out_{side}", f"link_{side}", f"arm_{side}", start=(a1[0] * mm, a1[1] * mm),
               end=(s * ax * mm, ay * mm), t=t * mm, root=root * mm)
        m.jaw(f"jaw_{side}", f"arm_{side}", at=(s * jaw * mm, 94 * mm), closing=(-s, 0))
    # the servo's horn: a crank about the servo's axis, its pin in the shuttle's slot (along x): a Scotch yoke
    m.crank("shuttle", centre=(SHAFT[0] * mm, SHAFT[1] * mm), pin=(0 * mm, 17 * mm), slot=(1, 0),
            turn=(-turn * deg, turn * deg), torque=torque)
    if guided:  # two pins, so the shuttle neither shifts nor turns
        for x, y in GUIDES:
            m.guide("shuttle", at=(x * mm, y * mm), along=(0, 1))
        # the guide slots' ends: the shuttle stops on the pins 3mm either way (the pins are on the ground: the
        # bracket); one pin's stops stand for both slots'
        x, y = GUIDES[0]
        m.stop("slot_closing", "shuttle", at=(x * mm, y * mm), along=(0, -1), gap=STOP_GAP * mm)
        m.stop("slot_opening", "shuttle", at=(x * mm, y * mm), along=(0, 1), gap=STOP_GAP * mm)
    return m


class Fingers(Part):
    """The one-piece print: the mechanism at the servo's `turn` (its pose: 0 as printed; counter-clockwise from above,
    negative closes), and the base's holes."""

    process = "fdm"
    material = "petg"
    turn: Angle = 0 * deg

    def build(self):
        flex.make(self, mechanism(torque=servo_torque()), pose=self.turn)
        # the base's mounting holes (M3, to the arm's wrist plate) and the servo bracket's two M3 screws
        self.mount = Holes(clearance(M3, "normal"), at=[xyz(x=-58 * mm, y=-10 * mm), xyz(x=58 * mm, y=-10 * mm)]
                           ).through(self.base.end)
        self.bracket_holes = Holes(clearance(M3, "normal"), at=[xyz(x=x * mm, y=-11 * mm) for x in BRACKET_SCREWS]
                                   ).through(self.base.end)

    def checks(self):
        yield from flex.checks(self, cycles=1e5, grip=[20 * mm, 30 * mm])

    def probes(self):
        """Simulation mode (`aicad sim parts/gripper.py --sweep turn=-14deg..14deg`): the crank's torque, the jaws'
        gap, the guide pin's side force, the slot ends' forces and the right-hand leaves' stress and strain at this
        pose (the left-hand ones mirror them)."""
        yield from flex.probes(self, leaves=["guide0_r", "guide1_r", "hinge_in_r", "hinge_out_r"])


# the servo hangs upside down over the print, its horn's arm 1mm over the print's top (z = 10), on a bracket that
# stands on the base; heights from the MG90S's drawing (the mech kit's MG90S)
SERVO_BASE = DEPTH + 1 + MG90S.shaft_h.value  # z of the servo's base (its case's far end): the horn's arm top at z 11
PLATE = (DEPTH + 1 + MG90S.shaft_h.value - MG90S.tab_under.value - MG90S.tab_t.value)  # z of the bracket's top
BRACKET_SCREWS = (-17.0, -3.0)  # x of the bracket's two M3 screws up through the base, at y = -11
PLATE_Y = (-18.0, 36.0)  # the bracket plate's ends along y: past the guide pins
PLATE_X = (-20.0, 6.0)  # and along x: from the servo's side past the right-hand guide pin


class Bracket(Part):
    """The servo's bracket, printed in PETG: a post on the base and a plate the servo's tabs screw to (M2 thread-
    forming screws), with a window its case hangs through and a press bore for the guide pin; printed on its back (the
    plate's top on the bed)."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, -1)

    def build(self):
        z0 = DEPTH
        top = PLATE
        sx, sy = SHAFT
        L, W, end = MG90S.body_l.value, MG90S.body_w.value, MG90S.shaft_from_end.value
        py0, py1 = PLATE_Y
        px0, px1 = PLATE_X
        self.post = Box(20 * mm, 14 * mm, (top - 4 - z0) * mm).at(sx * mm, -11 * mm, z0 * mm)
        self.plate = Box((px1 - px0) * mm, (py1 - py0) * mm, 4 * mm).at((px0 + px1) / 2 * mm, (py0 + py1) / 2 * mm,
                                                                         (top - 4) * mm)
        # the case's window, 0.5mm clear each side and 0.3mm at its ends (the rear tab screw's pilot wall): the
        # servo's body runs back (along -y) from its shaft
        y0, y1 = sy - (L - end) - 0.3, sy + end + 0.3
        self.window = Extrude(Sketch.rect((W + 1) * mm, (y1 - y0) * mm).on(
            self.plate.top, offset=((sx - (px0 + px1) / 2) * mm, ((y0 + y1) / 2 - (py0 + py1) / 2) * mm)), cut=True)
        half = MG90S.hole_pitch.value / 2
        mid = sy - (L / 2 - end)
        self.tab_screws = Holes(pilot(M2, "forming"), at=[xyz(x=sx * mm, y=(mid - half) * mm),
                                                          xyz(x=sx * mm, y=(mid + half) * mm)]).through(self.plate.top)
        self.allow("thin-wall", on=self.tab_screws, with_=self.window,
                   reason="the tab screws' pilots 1.05mm from the window: the M2 forming screw's 1mm pilot wall (EJOT)")
        # the base's two M3 thread-forming screws come up through the fingers' base into blind pilots in the post's
        # foot (the fab pack finds them, either way up, and sizes them by rule C)
        self.base_screws = Holes(pilot(M3, "forming"), 10 * mm, at=[xyz(x=x * mm, y=-11 * mm) for x in BRACKET_SCREWS]
                                 ).through(self.post.bottom)
        self.guide_bores = Holes(dowel(PIN, fit="press"), at=[xyz(x=x * mm, y=y * mm) for x, y in GUIDES]
                                 ).through(self.plate.top)


PIN = dowel_pin("ISO 8734 2")  # the horn's pin: a hardened 2mm dowel, m6
PIN_LENGTH = 12 * mm  # the slot's depth under the horn's arm and the arm's own 1.5mm
HORN = horn("single")
# z of its foot: its head flush with the horn's arm's top (the horn hangs from the servo's case, its hub down)
PIN_Z = SERVO_BASE - MG90S.case_h.value - HORN.hub_h.value + HORN.thickness.value - PIN_LENGTH.value


GUIDE_LENGTH = 20 * mm  # the guide pins: through the bracket's plate, flush with its top, into the shuttle's tab
GUIDE_Z = PLATE - GUIDE_LENGTH.value  # z of their feet


class Horn(ServoHorn):
    """The MG90S's single horn, its arm drilled and reamed H7 at `PIN_R` for the pin, which is pressed in."""

    def build(self):
        super().build()
        self.pin_hole = Holes(dowel(PIN, fit="press"), at=[xyz(x=PIN_R * mm, y=0 * mm)]).through(self.arm_0.top)


class Gripper(Assembly):
    """The fingers, the servo on its bracket, its horn and the two pins, at the servo's `turn` (the crank's: counter-
    clockwise about the print's +z; the horn, upside down on the servo's -z axis, turns the other way about its own)."""

    turn: Angle = 0 * deg

    def build(self):
        sx, sy = SHAFT
        turn = self.turn.value
        self.fingers = Fingers(turn=self.turn)
        self.bracket = Bracket()
        # upside down: its shaft down (-z), its body back along -y
        self.servo = Servo("MG90S").at(sx * mm, sy * mm, SERVO_BASE * mm, turn=90 * deg, axis="-z")
        self.horn = Horn("MG90S", "single").at(sx * mm, sy * mm, (SERVO_BASE - MG90S.case_h.value) * mm,
                                               turn=-turn * deg, axis="-z")
        a = math.radians(turn)
        self.pin = DowelPin(PIN, length=PIN_LENGTH).at((sx + PIN_R * math.cos(a)) * mm,
                                                       (sy + PIN_R * math.sin(a)) * mm, PIN_Z * mm)
        self.guide_pin = DowelPin(PIN, length=GUIDE_LENGTH).at(GUIDES[0][0] * mm, GUIDES[0][1] * mm, GUIDE_Z * mm)
        self.guide_pin2 = DowelPin(PIN, length=GUIDE_LENGTH).at(GUIDES[1][0] * mm, GUIDES[1][1] * mm, GUIDE_Z * mm)

    def checks(self):
        yield no_interference(self.servo, self.bracket)
        yield no_interference(self.servo, self.fingers)
        yield no_interference(self.horn, self.fingers)
        yield no_interference(self.horn, self.bracket)
        yield no_interference(self.pin, self.fingers)
        yield no_interference(self.bracket, self.fingers)
        for pin in (self.guide_pin, self.guide_pin2):
            yield no_interference(pin, self.fingers)
            yield no_interference(pin, self.bracket)
            yield no_interference(pin, self.horn)

    def probes(self):
        """Simulation mode: the torque the servo gives at this pose (the crank's, from the solve) and the half of its
        stall torque the design allows (`servo_torque`)."""
        torque = next(p.value for p in flex.probes(self.fingers, leaves=[]) if p.name == "crank torque")
        yield sim.probe("servo torque", abs(torque) * N * (1000 * mm))
        yield sim.probe("half the MG90S's stall torque", servo_torque())


def servo_torque():
    """The torque the MG90S may give the crank: half its stall torque (a servo held at stall overheats: design
    choice)."""
    t = MG90S.stall.value / 2
    return sourced(t * N * (1000 * mm), Source("TowerPro MG90S's stall torque", f"{MG90S.stall.value:.3g}N·m, halved",
                                               "typical", note="design choice: half the stall torque, held"))


__main_part__ = Gripper
