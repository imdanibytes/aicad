"""Checks on the mechanism's statics (engine spec §2.5, E5): `mech.balance_ok` (a spring-balanced mechanism's
residual over its range) and `mech.drives_ok` on any coordinate with any motor that has a torque line (a stepper, a
`DcMotor` brushless or brushed, a hobby `Servo`). Both read one virtual-work statics of the mechanism
(`aicad.mechanism.statics`, read on the model by `aicad.kits.mech.kernel.virtual_work`): the generalised force on each
coordinate at each pose from gravity on every body (bought parts at their catalogue mass, springs at their wire's),
the members' forces and stated loads (`structure.Load`s), and each coordinate's generalised inertia.

    yield mech.balance_ok(self, [self.lower, self.upper], within=0.05)
    yield mech.drives_ok(self.motor, self.spin, speed=4000 * rpm, accel=1 * s,
                         drag=mech.FanLaw(0.023 * N * m, at=4000 * rpm))

Pure Python: the kernel's half is `aicad.kits.mech.kernel.balance_measured`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import port_origin
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.slide import Slide
from aicad.kits.mech.swing import Follower
from aicad.kits.mech.train import Train
from aicad.mechanism import Mech, MechanismError
from aicad.kits.mech.catalogue.dc_motors import DcMotor
from aicad.kits.mech.catalogue.motors import Nema
from aicad.kits.mech.catalogue.servos import Servo
from aicad.run_context import checking_part as _CHECKING
from aicad.structure.holds import Load

LINES = 4  # several motions: each one's line on a grid of the others at 4 intervals (both ends), as springs_ok
F0_BAND = 0.10  # an extension spring's initial tension, +-10% from the coiler (typical: makers quote +-10 to 15%)


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


class FanLaw:
    """`mech.FanLaw(torque, at, *, source="")`: the torque a fan or a centrifugal impeller takes from its shaft,
    `torque` at the speed `at` and as the square of the speed elsewhere (the fan laws: torque ∝ n², power ∝ n³, at a
    fixed system curve). `source` says where the operating point comes from (a fan's curve, an Euler estimate)."""

    def __init__(self, torque, at, *, source: str = ""):
        src = caller_source()
        self.torque = require(torque, "torque", "FanLaw torque", src)
        self.at = require(at, "angular speed", "FanLaw at", src)
        if not (math.isfinite(self.torque.value) and self.torque.value >= 0 and self.at.value > 0):
            raise _bad(f"FanLaw takes a torque of 0 or more at a speed over 0 (FanLaw(0.02*N*m, at=4000*rpm)), got "
                       f"{self.torque} at {self.at}", src)
        self.source = source

    def torque_at(self, speed_rpm: float) -> float:
        """N·m at `speed_rpm`."""
        return self.torque.value * (speed_rpm / self.at.value) ** 2

    def __repr__(self) -> str:
        return f"FanLaw({self.torque}, at={self.at})"


def _listed(motions) -> tuple:
    return tuple(motions) if isinstance(motions, (list, tuple)) else (motions,)


def _loads(loads, what: str, source) -> tuple:
    loads = _listed(loads) if loads else ()
    for x in loads:
        if not isinstance(x, Load):
            raise _bad(f"{what} loads are structure.Load(port, force) (a hand on the head: Load(self.head.tip, "
                       f"(0*N, 0*N, -5*N))), got {value_text(x)}", source)
    return loads


@dataclass(frozen=True, eq=False)
class BalanceOk(Declaration):
    """`balance_ok(self, motions)`'s declaration: the mechanism of `motions` read at each of `poses` (`(q, label)`),
    its residual generalised force on each coordinate against `within` of that coordinate's largest gravity moment;
    `loads` stated, `followers` solved at each pose."""

    measured_by = Measured("aicad.kits.mech.kernel.balance_measured:run_balance")

    motions: tuple = ()
    poses: tuple = ()
    within: float = 0.05
    loads: tuple = ()
    followers: tuple = ()

    def default_name(self) -> str:
        return "balance_ok"


@declares
def balance_ok(self, motions, *, within=0.05, loads=(), steps=None, name: str | None = None) -> BalanceOk:
    """This assembly's mechanism of `motions` (a motion or a list: each coordinate's samples, `steps` of them;
    several, each on a grid of the others, as `springs_ok`) balanced: at every pose the generalised force on each
    coordinate from gravity on every body, its springs (members) and `loads` (stated `structure.Load`s) by virtual
    work, the residual within `within` (a fraction: 0.05 is 5%) of the coordinate's largest gravity moment over the
    range. The message names each coordinate's worst pose, its residual and gravity moment there, the change to each
    spring's initial tension and rate that would balance it best (least squares over the poses) and what the spring's
    +-10% initial tension band moves it by. In `checks()`: `yield mech.balance_ok(self, [self.lower, self.upper])`."""
    source = caller_source()
    if _CHECKING.get() is not self:
        raise _bad("balance_ok(self, ...) reads the checking assembly's own mechanism: yield mech.balance_ok(self, "
                   "motions) in its checks()", source)
    if isinstance(within, bool) or not isinstance(within, (int, float)) or not 0 < within < 1:
        raise _bad(f"balance_ok within is a fraction of the gravity moment, over 0 and under 1 (within=0.05: 5%), "
                   f"got {value_text(within)}", source)
    listed = _listed(motions)
    loads = _loads(loads, "balance_ok", source)
    try:
        mechanism = Mech(self, listed, source=source)
        if not mechanism.coordinates:
            raise _bad("balance_ok: the motions have no coordinate to balance", source)
        poses = tuple((p.q, p.label) for p in mechanism.poses(steps=steps, lines=LINES if len(listed) > 1 else None))
    except MechanismError as err:
        raise _bad(f"balance_ok: {err}", source) from None
    return BalanceOk(motions=listed, poses=poses, within=float(within), loads=loads,
                     followers=tuple(m for m in listed if isinstance(m, Follower)), name=name, source=source)


@dataclass(frozen=True, eq=False)
class DrivesAny(Declaration):
    """`drives_ok(motor, motion, ...)` on any coordinate (E5): `motor` (a `Nema`, `DcMotor` or `Servo`) drives the
    first coordinate of `motions[0]` (the others held where built) through `ratio` (motor turns per turn of a rotary
    coordinate) or `lead` (mm per motor turn on a linear one), at `speed`, reaching it from rest in `ramp` (rotary)
    or at `accel` (linear); `drag` a `FanLaw`; `loads` stated; read at each of `poses` (`(q, label)`)."""

    measured_by = Measured("aicad.kits.mech.kernel.balance_measured:run_drives_any")

    motor: object = None
    motions: tuple = ()
    poses: tuple = ()
    unit: str = "deg"
    speed: Quantity | None = None
    accel: Quantity | None = None
    ratio: float = 1.0
    lead: Quantity | None = None
    safety: float | None = None
    drag: object = None
    loads: tuple = ()
    supply: float | None = None
    followers: tuple = ()
    kind: str = "dc"  # the motor's torque line: "stepper" (a Nema's pull-out), "dc" (a DcMotor's) or "servo"
    friction: float = 0.0  # N: a linear coordinate's guides' drag
    push: float = 0.0  # N: a force along a linear coordinate, against the motion
    # the phase current a stepper's driver sets under its winding's, and the words naming what sets it (`set_current`)
    current: Quantity | None = None
    current_by: str = ""

    def default_name(self) -> str:
        return f"drives({short_name(self.motor)})"


def drives_any(motor, load, *, accel, speed, safety=None, ratio=None, lead=None, drag=None, loads=(), others=(),
               supply=None, steps=None, via=None, friction=None, force=None, counter=None, closed_loop=False,
               name=None, source=None) -> DrivesAny:
    """`mech.drives_ok` on any coordinate (`sizing.drives_ok` hands over here): the first coordinate of `load` (a
    `Spin`, `Swing`, `Linkage`, or a `Slide` with `lead=`), `others` (motions of the same mechanism, held where they
    are built). Rotary: `speed` an angular speed (4000*rpm), `accel` the time to reach it from rest (1*s), `ratio`
    motor turns per turn of the coordinate (default 1: on its shaft). Linear: `speed` in mm/s, `accel` in mm/s²,
    `lead` the travel per motor turn. The load: the statics' generalised force at every pose (gravity, springs,
    `loads`) plus `drag` (a `FanLaw`, rotary) at speed, and the bodies' inertia (and the rotor's) times the
    acceleration; x `safety` (2 a stepper's, Oriental's open loop; 1.5 a DC motor's or a servo's) against the motor's
    torque at its speed: continuous for the running load, peak for the acceleration. `supply` (volts) picks a
    stepper's pull-out curve and sets a DC motor's no-load speed (its catalogue one scaled by supply / rated volts).
    Linear: `friction` (the guides' drag) and `force` (a force along the coordinate, all of it against the motion) add
    to the running load; a `structure.Load` as `force` is one more of `loads`. `via`, `counter` and `closed_loop` are
    a stepper slide's (`sizing.drives_ok`) and refused here, as `friction` and a plain `force` on a rotary one."""
    self = _CHECKING.get()
    for word, given, why in (
            ("via", via is not None, "names a stepper's belt or lead screw on a Slide: on a coordinate drive give "
                                     "lead= (mm per motor turn) or ratio="),
            ("counter", counter is not None, "is a stepper slide's counterbalance: here a spring is a member the "
                                             "statics reads (mech.ExtensionSpring), a weight a part"),
            ("closed_loop", bool(closed_loop), "reads a stepper's inertia ratio against Oriental's limits: a "
                                               "coordinate drive reads the motor's continuous and peak torque")):
        if given:
            raise _bad(f"drives {word}= {why}", source)
    if not isinstance(motor, (Nema, DcMotor, Servo)):
        raise _bad(f"drives motor is a Nema child part (self.y_motor), a DcMotor or a Servo, got {value_text(motor)}",
                   source)
    check_part(motor, "drives motor", source)
    if isinstance(motor, Nema) and motor.spec.torque is None:
        raise _bad(f"drives of {motor.spec.name}: its spec has no torque data: Nema(..., torque=, inertia=) from its "
                   f"datasheet", source)
    listed = (load, *_listed(others)) if others else (load,)
    try:
        mechanism = Mech(self, listed, source=source)
        coords = mechanism.coordinates
    except MechanismError as err:
        raise _bad(f"drives: {err}", source) from None
    if not coords:
        raise _bad(f"drives load {value_text(load)} has no coordinate to drive", source)
    c = coords[0]
    rotary = c.unit == "deg"
    if rotary:
        speed = require(speed, "angular speed", "drives speed (a rotary coordinate: 4000*rpm)", source)
        accel = require(accel, "time", "drives accel (a rotary coordinate: the time to reach speed from rest, 1*s)",
                        source)
        if lead is not None:
            raise _bad("drives lead= is a linear coordinate's travel per motor turn: a rotary one takes ratio=", source)
    else:
        speed = require(speed, "speed", "drives speed (a linear coordinate: 200*mm/s)", source)
        accel = require(accel, "acceleration", "drives accel (a linear coordinate: 2000*mm/s**2)", source)
        if lead is None:
            raise _bad("drives of a linear coordinate with a motor on it names its travel per motor turn: lead=8*mm "
                       "(a lead screw's), or via= its belt with a Nema", source)
        lead = require(lead, "length", "drives lead", source)
        if not lead.value > 0:
            raise _bad(f"drives lead is a travel per motor turn over 0, got {lead}", source)
        if drag is not None:
            raise _bad("drives drag= (a FanLaw) loads a rotary coordinate", source)
    drag_force, push = 0.0, 0.0
    if friction is not None:
        if rotary:
            raise _bad("drives friction= is a linear coordinate's guides' drag (a force); on a rotary one give a "
                       "drag= (mech.FanLaw) or loads=", source)
        friction = require(friction, "force", "drives friction", source)
        if not (math.isfinite(friction.value) and friction.value >= 0):
            raise _bad(f"drives friction is the guides' drag, a finite force of 0N or more, got {friction}", source)
        drag_force = friction.value
    if isinstance(force, Load):
        loads = (*_listed(loads), force) if loads else (force,)
    elif force is not None:
        if rotary:
            raise _bad("drives force= on a rotary coordinate: give it where it acts, loads=[Load(port, (fx, fy, fz))]",
                       source)
        force = require(force, "force", "drives force", source)
        if not math.isfinite(force.value):
            raise _bad(f"drives force is a finite force along the slide, got {force}", source)
        push = abs(force.value)
    if not (math.isfinite(speed.value) and speed.value > 0 and math.isfinite(accel.value) and accel.value > 0):
        raise _bad(f"drives speed and accel are finite and over 0, got {speed} and {accel}", source)
    if ratio is None:
        ratio = 1.0
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not ratio > 0:
        raise _bad(f"drives ratio is motor turns per turn of the coordinate, over 0 (ratio=1: on its shaft), got "
                   f"{value_text(ratio)}", source)
    if safety is not None and (isinstance(safety, bool) or not isinstance(safety, (int, float)) or safety < 1):
        raise _bad(f"drives safety is a factor of 1 or more, got {value_text(safety)}", source)
    if drag is not None and not isinstance(drag, FanLaw):
        raise _bad(f"drives drag is a mech.FanLaw(torque, at=speed), got {value_text(drag)}", source)
    if self is None:
        raise _bad("drives_ok on a motion's coordinate reads the checking assembly's mechanism: yield it from checks()",
                   source)
    built = mechanism.built
    poses = tuple(((v, *built[1:]), mechanism.label((v, *built[1:]))) for v in c.samples(steps))
    return DrivesAny(motor, listed, poses, c.unit, speed, accel, float(ratio), lead,
                     None if safety is None else float(safety), drag, _loads(loads, "drives", source), supply,
                     tuple(m for m in listed if isinstance(m, Follower)),
                     "stepper" if isinstance(motor, Nema) else "dc" if isinstance(motor, DcMotor) else "servo",
                     drag_force, push, *(set_current(motor) if isinstance(motor, Nema) else ()), name=name,
                     source=source)


def set_current(motor) -> tuple:
    """`(amps or None, words)` (Decision 36): the phase current
    the motor runs at where its driver sets it under the winding's, read from the circuit walk (`parts.circuits`),
    the figure every other check reads: the motor's `lead` a load on a circuit from a driver's or a board's
    `Power.out(..., set_by="motor")` whose top is under its winding current (the EiBotBoard's 1.25A against the
    17HS19's 2A), through any junctions between. None where none is (no such circuit, or a top at or over the
    winding: the driver then sets the motor's own); the words name the port and its source. Read when the
    declaration is made, the model built, so the check cache keys it by value."""
    from aicad.electrics.circuits import circuits
    from aicad.electrics.electrics_ok import power_of, subject_name

    winding = getattr(getattr(motor.spec, "torque", None), "current", None)
    lead = motor._ports.get("lead")
    if winding is None or lead is None:
        return None, ""
    root = motor
    while root.owner is not None:
        root = root.owner
    lead = port_origin(lead)
    for circuit in circuits(root):
        load = next((ld for ld in circuit.loads if port_origin(ld.port) is lead), None)
        if load is None or load.asked is None or load.amps is None:
            continue
        pw = power_of(circuit.source)
        said = pw.source or "its power="
        top = load.amps.value
        return Quantity(top, "current"), (f"{subject_name(root, circuit.source)} sets at most {top:g}A ({said}), "
                                          f"under the {winding:g}A winding")
    return None, ""


def needs_any(motor, load, via, lead) -> bool:
    """Whether `drives_ok(motor, load, via=, lead=)` is the any-coordinate drive (`drives_any`): a `DcMotor` or a
    `Servo`; a `Nema` on a motion other than a `Train` or a `Slide` (a `Spin`, a `Swing`, a `Linkage`), or on a
    `Slide` given `lead=` and no `via=`. Anything else is the stepper-on-a-slide drive, as before."""
    if isinstance(motor, (DcMotor, Servo)):
        return True
    if not isinstance(motor, Nema) or isinstance(load, Train):
        return False
    if isinstance(load, Slide):
        return via is None and lead is not None
    return hasattr(type(load), "kinematics")
