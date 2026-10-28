"""A one-piece printed flexure gripper: aicad's compliant-mechanism example (the flex kit).

Intake:
- Purpose: a small parallel-jaw gripper for a hobby robot arm, gripping objects about 18 to 34mm across (a marker, a
  cork, a 25mm ball; assumed: the user asked for "a flexure gripper printed in one piece").
- Make: the fingers, their guides and the drive's shuttle are one PETG print, laid flat on the bed, 10mm deep, with
  no joint, pin or bearing in the mechanism: it moves by its leaves bending. PETG rather than PLA: PLA is stiffer and
  stronger but brittle in fatigue and creeps when held bent; PETG takes the bending without cracking and is the
  printed material aicad has S-N data for (Kim and Huang 2021). Nylon flexes better still but warps and needs drying.
- Drive: a micro servo, the MG90S (its drive train is metal, which a gripper held stalled on an object wears less
  than the SG90's nylon), turning a horn whose 2mm pin rides in a slot across the shuttle (a Scotch yoke): the
  shuttle moves along y by the pin's radius times the sine of the horn's turn. The pin is a bought ISO 8734 dowel,
  pressed into the horn's arm (drilled and reamed H7 for it).

Options considered:
1. Two parallelogram fingers (two parallel leaves each, so the jaw translates and stays parallel), each pulled in
   by a link from a central shuttle through a short leaf hinge at each end: the link's slant multiplies the shuttle's
   travel about 1.7 times at the jaw. Chosen: parallel jaws, every leaf bends gently, and the drive is one point.
2. Fingers on single cantilever leaves: simplest, but the jaws swing and tilt, and the leaf's root takes the whole
   bend.
3. Notch (circular cut-out) hinges: compact and precise, but their bending crowds into a 0.5mm neck that a 0.4mm
   nozzle cannot print, and their stress is high for their travel.

The mechanism is printed in the middle of its travel: the jaws are 28mm apart at rest (the print), and the servo
opens them to 36mm and closes them to 19.3, so each leaf bends only half the stroke either way.

What aicad checks (flex.checks): every leaf's stress under PETG's short-load allowable along the layers (their root
fillets' Kt counted), their fatigue over 100,000 open-and-close cycles, buckling of the leaves pressed in
compression, that each leaf prints as two whole perimeters in the layers and no two pieces fuse on the bed, that
nothing collides along the travel or in a grip, and that the servo can drive it and grip 20 and 30mm objects. The
assembly checks that the servo, its horn and the pin clear the print. Not checked: the servo bracket's own strength,
the pin's wear in the slot, creep under a long grip, and gripping off-centre (the shuttle has no guide of its own)."""
import math

from aicad import Assembly, Box, Extrude, Holes, Length, Part, Sketch, deg, mm, no_interference, sim, xyz
from aicad.cards._core import Source, sourced
from aicad.catalog import M2, M3
from aicad.core.units import N
from aicad.hole import clearance, dowel, pilot
from aicad.kits import flex
from aicad.parts import DowelPin, dowel_pin
from aicad.parts.drive_data import MG90S, horn
from aicad.parts.servos import Servo, ServoHorn

DEPTH = 10.0  # mm: the print's height (its leaves' depth)
T = 0.9  # mm: a leaf, two lines at a 0.4mm nozzle (0.45mm each)
ROOT = 1.0  # mm: each leaf's root fillets
PIN_R = 10.0  # mm: the horn's pin from the servo's axis
SHAFT = (-PIN_R, 17.0)  # the servo's axis: the pin, at rest, on the shuttle's centre line
TRAVEL = 2.4  # mm: the shuttle's travel each way (the horn turns asin(2.4/10) = 14deg each way)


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
              t=T, root=ROOT, travel=TRAVEL, force=None) -> flex.Mechanism:
    """The gripper's mechanism: the base (ground), the shuttle the servo drives, and on each side a finger (`arm_r`,
    `arm_l`) on two parallel leaves `lp` long at x = `x1` and `x2`, pulled by a link (`link_r`, `link_l`) from the
    shuttle at `shuttle_at` to the finger at `arm_at` through a `hinge`-long leaf at each end."""
    m = flex.Mechanism(depth=DEPTH * mm)
    # the base: the gripper's mount, behind the leaves' feet (y = 0)
    m.body("base", _rect(-66, -20, 66, 0), ground=True)
    # the shuttle, with the slot across it the horn's pin rides in (2.2mm for the 2mm pin)
    slot = Sketch.slot(8 * mm, 2.2 * mm).at(-2 * mm, 17 * mm)
    sx, sy = shuttle_at
    ax, ay = arm_at
    d = math.hypot(ax - sx, ay - sy)
    u = ((ax - sx) / d, (ay - sy) / d)
    m.body("shuttle", _rect(-sx, 8, sx, 25), _lug((sx, sy), u, -1), _lug((-sx, sy), (-u[0], u[1]), -1),
           cuts=[slot])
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
    m.drive("shuttle", at=(0 * mm, 17 * mm), along=(0, -1), travel=(-travel * mm, travel * mm), force=force)
    return m


class Fingers(Part):
    """The one-piece print: the mechanism at the shuttle's `travel` (its pose: 0 as printed), and the base's holes."""

    process = "fdm"
    material = "petg"
    travel: Length = 0 * mm

    def build(self):
        flex.make(self, mechanism(force=servo_force()), travel=self.travel)
        # the base's mounting holes (M3, to the arm's wrist plate) and the servo bracket's two M3 screws
        self.mount = Holes(clearance(M3, "normal"), at=[xyz(x=-58 * mm, y=-10 * mm), xyz(x=58 * mm, y=-10 * mm)]
                           ).through(self.base.end)
        self.bracket_holes = Holes(clearance(M3, "normal"), at=[xyz(x=x * mm, y=-11 * mm) for x in BRACKET_SCREWS]
                                   ).through(self.base.end)

    def checks(self):
        yield from flex.checks(self, cycles=1e5, grip=[20 * mm, 30 * mm])

    def probes(self):
        """Simulation mode (`aicad sim parts/gripper.py --sweep travel=-2.4mm..2.4mm`): the drive's force, the jaws'
        gap and the right-hand leaves' stress and strain at this pose (the left-hand ones mirror them)."""
        yield from flex.probes(self, leaves=["guide0_r", "guide1_r", "hinge_in_r", "hinge_out_r"])


# the servo hangs upside down over the print, its horn's arm 1mm over the print's top (z = 10), on a bracket that
# stands on the base; heights from the MG90S's drawing (aicad.parts.drive_data)
SERVO_BASE = DEPTH + 1 + MG90S.shaft_h.value  # z of the servo's base (its case's far end): the horn's arm top at z 11
PLATE = (DEPTH + 1 + MG90S.shaft_h.value - MG90S.tab_under.value - MG90S.tab_t.value)  # z of the bracket's top
BRACKET_SCREWS = (-17.0, -3.0)  # x of the bracket's two M3 screws up through the base, at y = -11


class Bracket(Part):
    """The servo's bracket, printed in PETG: a post on the base and a plate the servo's tabs screw to (M2 thread-
    forming screws), with a window its case hangs through; printed on its back (the plate's top on the bed)."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, -1)

    def build(self):
        z0 = DEPTH
        top = PLATE
        sx, sy = SHAFT
        L, W, end = MG90S.body_l.value, MG90S.body_w.value, MG90S.shaft_from_end.value
        self.post = Box(20 * mm, 14 * mm, (top - 4 - z0) * mm).at(sx * mm, -11 * mm, z0 * mm)
        self.plate = Box(20 * mm, 48 * mm, 4 * mm).at(sx * mm, 6 * mm, (top - 4) * mm)
        # the case's window, 0.5mm clear each side and 0.3mm at its ends (the rear tab screw's pilot wall): the
        # servo's body runs back (along -y) from its shaft
        y0, y1 = sy - (L - end) - 0.3, sy + end + 0.3
        self.window = Extrude(Sketch.rect((W + 1) * mm, (y1 - y0) * mm).on(
            self.plate.top, offset=(0 * mm, ((y0 + y1) / 2 - 6) * mm)), cut=True)
        half = MG90S.hole_pitch.value / 2
        mid = sy - (L / 2 - end)
        self.tab_screws = Holes(pilot(M2, "forming"), at=[xyz(x=sx * mm, y=(mid - half) * mm),
                                                          xyz(x=sx * mm, y=(mid + half) * mm)]).through(self.plate.top)
        # the base's two M3 thread-forming screws come up through the fingers' base into blind pilots in the post's
        # foot (the fab pack finds them, either way up, and sizes them by rule C)
        self.base_screws = Holes(pilot(M3, "forming"), 10 * mm, at=[xyz(x=x * mm, y=-11 * mm) for x in BRACKET_SCREWS]
                                 ).through(self.post.bottom)


PIN = dowel_pin("ISO 8734 2")  # the horn's pin: a hardened 2mm dowel, m6
PIN_LENGTH = 12 * mm  # the slot's depth under the horn's arm and the arm's own 1.5mm
HORN = horn("single")
# z of its foot: its head flush with the horn's arm's top (the horn hangs from the servo's case, its hub down)
PIN_Z = SERVO_BASE - MG90S.case_h.value - HORN.hub_h.value + HORN.thickness.value - PIN_LENGTH.value


class Horn(ServoHorn):
    """The MG90S's single horn, its arm drilled and reamed H7 at `PIN_R` for the pin, which is pressed in."""

    def build(self):
        super().build()
        self.pin_hole = Holes(dowel(PIN, fit="press"), at=[xyz(x=PIN_R * mm, y=0 * mm)]).through(self.arm_0.top)


class Gripper(Assembly):
    """The fingers, the servo on its bracket, its horn and the pin, at the shuttle's `travel` (the horn turned to
    asin(travel / PIN_R): positive closes)."""

    travel: Length = 0 * mm

    def build(self):
        t = self.travel.value
        sx, sy = SHAFT
        turn = math.degrees(math.asin(t / PIN_R))
        self.fingers = Fingers(travel=self.travel)
        self.bracket = Bracket()
        # upside down: its shaft down (-z), its body back along -y
        self.servo = Servo("MG90S").at(sx * mm, sy * mm, SERVO_BASE * mm, turn=90 * deg, axis="-z")
        self.horn = Horn("MG90S", "single").at(sx * mm, sy * mm, (SERVO_BASE - MG90S.case_h.value) * mm,
                                                     turn=turn * deg, axis="-z")
        a = math.radians(-turn)
        self.pin = DowelPin(PIN, length=PIN_LENGTH).at((sx + PIN_R * math.cos(a)) * mm,
                                                       (sy + PIN_R * math.sin(a)) * mm, PIN_Z * mm)

    def checks(self):
        yield no_interference(self.servo, self.bracket)
        yield no_interference(self.servo, self.fingers)
        yield no_interference(self.horn, self.fingers)
        yield no_interference(self.horn, self.bracket)
        yield no_interference(self.pin, self.fingers)
        yield no_interference(self.bracket, self.fingers)

    def probes(self):
        """Simulation mode: the twist the servo must give at this pose, the shuttle's force over the pin's lever, and
        the half of its stall torque the design allows (`servo_force`)."""
        t = self.travel.value
        lever = PIN_R * math.cos(math.asin(t / PIN_R))
        force = next(p.value for p in flex.probes(self.fingers, leaves=[]) if p.name == "drive force")
        yield sim.probe("servo torque", abs(force) * N * (lever * mm))
        yield sim.probe("half the MG90S's stall torque", MG90S.stall / 2)


def servo_force():
    """The shuttle's pull the MG90S gives at the horn's pin at the travel's ends: its stall torque over the pin's
    lever there, halved (a servo held at stall overheats: design choice)."""
    lever = PIN_R * math.cos(math.asin(TRAVEL / PIN_R))
    f = MG90S.stall.value * 1000 / lever / 2
    return sourced(f * N, Source("TowerPro MG90S's stall torque", f"{MG90S.stall.value:g}N·m at a {lever:.3g}mm "
                                 f"lever, halved", "typical", note="design choice: half the stall torque, held"))


__main_part__ = Gripper
