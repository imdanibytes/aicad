"""The engineering checks (G2b spec §3): `drives` (a motor sized for its load, Oriental Motor's chain), `sag` (a guide
rod's deflection) and `lifts` (a servo's pen lift). Each is a declaration the kernel measures on the evaluated model
(`aicad.kits.mech.kernel.sizing_measured`): the moved masses are read, never typed; every input carries its provenance (measured,
declared, datasheet, typical) and source, in the check's `inputs`; torque short is an error, an inertia ratio close
to its limit, a rod's sag over its judged limit and a servo holding a preload are warnings, the margins info.

    yield mech.drives_ok(self.y_motor, y_train, accel=2000 * mm / s**2, speed=200 * mm / s)
    yield mech.sag_ok(self.y_rods[0], y_slide)
    yield mech.lifts_ok(self.servo, pen_follower)

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, short_name
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, force_text, require, value_text
from aicad.errors import caller_source
from aicad.checks import declares
from aicad.core.graph import bad_check_args as _bad
from aicad.kits.mech.balance import drives_any, needs_any

__all__ = ["Drives", "Lifts", "Sag", "drives_ok", "force_text", "lifts_ok", "sag_ok", "torque_text"]  # force_text: units'


def torque_text(q: Quantity) -> str:
    """A torque as the checks print it: `58mN·m` under 1N·m, else `0.48N·m`."""
    from aicad.core.units import N, m

    v = q.to(N * m)
    return f"{v * 1000:.3g}mN·m" if abs(v) < 1 else f"{v:.3g}N·m"


SCREW_RULES = ("speed", "thrust", "holding")  # R1: a screw drive's results after its torque (`Drives.expanded`)


@dataclass(frozen=True, eq=False)
class Drives(Declaration):
    """`drives_ok(...)`'s declaration (G2b spec §3): `motor` (a `Nema` child), the `slide` it moves and the `link` that
    moves it (a `Belt` and its `pulley`, or a `LeadScrewPair`), `accel`, `speed`, `safety`, `closed_loop`, `friction`
    (a force, or None: by the slide's bearings); `load` the motion as given (the `Train` or the `Slide`: A1, the one
    a sub-assembly must export). R1: `supply` (volts, or None), `force` (an external force on the slide: a force, or a
    `Load` whose component along the slide counts), `counter` (a counterbalance's lift, or None), and `rule`: "" the
    torque (and, on a screw, its accuracy), else one of a screw drive's `SCREW_RULES`, each its own result
    (`expanded`)."""

    measured_by = Measured("aicad.kits.mech.kernel.sizing_measured:run_drives")

    motor: object = None
    slide: object = None
    link: object = None
    pulley: object = None
    accel: Quantity | None = None
    speed: Quantity | None = None
    safety: float | None = None
    closed_loop: bool = False
    friction: Quantity | None = None
    load: object = None
    supply: float | None = None
    force: object = None
    counter: Quantity | None = None
    rule: str = ""
    # (Decision 36): the phase current the motor's driver sets under its winding's (`_set_current`),
    # read when the declaration is made, and the words naming the port that sets it; None: the winding's own
    current: Quantity | None = None
    current_by: str = ""
    # fab gaps 2026-11-07: `counter=(least, most)`, a lift that changes over the stroke (a gas spring's F1 to F2):
    # `counter` its least, this its most; None: one lift
    counter_hi: Quantity | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"drives({short_name(self.motor)})"

    @property
    def label(self) -> str:
        base = super().label
        return f"{base}: {self.rule}" if self.rule else base

    def expanded(self) -> tuple:
        """The results it gives (R1): a screw drive (a lead or ball screw) its torque and its speed, thrust and holding
        rules, each a declaration of its own; a belt drive its torque alone."""
        from aicad.kits.mech.slide import LeadScrewPair

        if self.rule or not isinstance(self.link, LeadScrewPair):
            return (self,)
        return (self, *(dataclasses.replace(self, rule=r) for r in SCREW_RULES))


@dataclass(frozen=True, eq=False)
class Sag(Declaration):
    """`sag_ok(...)`'s declaration (G2b spec §3): `rod` (a `Rod` child), its `load` (a `Slide`, parts, or a mass),
    `span` (or None: from its supports), `limit`, `share` (the rods carrying the load, or None)."""

    measured_by = Measured("aicad.kits.mech.kernel.sizing_measured:run_sag")

    rod: object = None
    load: object = None
    span: Quantity | None = None
    limit: Quantity | None = None
    share: int | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"sag({short_name(self.rod)})"


@dataclass(frozen=True, eq=False)
class Lifts(Declaration):
    """`lifts_ok(...)`'s declaration (G2b spec §3): `servo` (a `Servo` child), its `load` (a `Follower`, parts, or a
    mass), `arm` (or None: the horn's), `preload` (a force pressing the load down, or None)."""

    measured_by = Measured("aicad.kits.mech.kernel.sizing_measured:run_lifts")

    servo: object = None
    load: object = None
    arm: Quantity | None = None
    preload: Quantity | None = None

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"lifts({short_name(self.servo)})"


def _load(load, what: str, source):
    """A load: a `Slide` or a `Follower` (their moving parts), child parts or patterns (or their exports: A1), or a
    mass."""
    from aicad.core.part import export_target
    from aicad.kits.mech.slide import Slide

    if isinstance(load, Slide) or type(load).__name__ == "Follower":
        return load
    if isinstance(load, Quantity):
        return require(load, "mass", f"{what} load", source)
    items = [export_target(p) for p in load] if isinstance(load, (list, tuple)) else [load]
    if items and all(isinstance(p, (Part, PartPattern)) for p in items):
        return tuple(items)
    raise _bad(f"{what} load is a mech.Slide (its moving parts), child parts, or a mass like 0.5*kg, got "
               f"{value_text(load)}", source)


def _supply_volts(supply, source: str | None = None) -> float | None:
    """`drives_ok(supply=)` as a number of volts: a plain number (`48`) or a voltage (`48*V`, W3), the same figure; None
    stays None."""
    if supply is None:
        return None
    given = supply
    if isinstance(supply, Quantity) and supply.dim == "voltage":
        supply = supply.value
    if isinstance(supply, bool) or not isinstance(supply, (int, float)) or not math.isfinite(supply) or not supply > 0:
        raise _bad(f"drives supply is the driver's supply in volts, a plain number like 48 (supply=48) or "
                   f"48*V, finite and over 0, got {value_text(given)}", source)
    return float(supply)


@declares
def drives_ok(motor, load, *, accel, speed, safety=None, via=None, closed_loop=False, friction=None, supply=None,
           force=None, counter=None, ratio=None, lead=None, drag=None, loads=(), others=(), steps=None,
           name: str | None = None) -> Drives:
    """`motor` (a `Nema` child) drives `load` at `accel` and `speed` (G2b spec §3, Oriental Motor's chain): `load` a
    `Train` whose first link is a belt or lead-screw link driving a `Slide`, or a `Slide` with `via=` its `Belt` or
    `LeadScrewPair`. The required torque (T_L + T_a) x `safety` (default 2, Oriental's for an open-loop stepper)
    against the pull-out torque at the speed's rpm (MOONS' fractions), the inertia ratio against 10 (30 with
    `closed_loop`), the belt's pull against Gates' rated working tension x its teeth-in-mesh factor; `friction` a
    force replaces the bearings' (LM8UU: THK's 0.003 and 0.3N of seal drag each, extrapolated). On a slide off level
    the weight along it is added (gravity the built root's -z, named in the check's line and inputs): `friction` is
    the guides' drag alone, never the weight (router probe: a Z axis given both counted it twice).

    R1: `supply` the motor driver's supply in volts, a plain number (`supply=48`): the pull-out curve of the highest
    supply the motor has a curve for at or under it (a NEMA 23 needs one; a NEMA 17's MOONS curves are 24V). `force` an
    external force on the slide: a force (all of it along the slide, the conservative reading) or a
    `structure.Load` (its component along the slide: a stated cutting force at a cutter's tip, `aicad help cutting`;
    its (x, y, z) in the axes of the assembly whose checks() declares it, wherever that is placed).
    On a lead or ball screw (`mech.BallScrewPair`, its `supports` and `coupler`) it gives three more results: speed
    (critical speed with the supports' end fixity, THK; the DN limit of a rolled ball screw, TBI), thrust (buckling
    under the peak thrust, THK; the thrust a stalled motor pushes into the fixed support and its torque through the
    coupler, a warning `stall-thrust`) and holding (an axis off level that falls when unpowered warns `backdrives`,
    unless a brake (`Nema(..., brake=)`), the guides' friction (its weight less a counterbalance `counter`, its lift
    along the slide, either way, within the friction drives reads for the guides) or a self-locking lead screw holds
    it; a counterbalance over the weight by more lifts it, warned the same way; `counter=(least, most)` a lift that
    changes over the stroke, a gas spring's F1 extended to F2 compressed (Stabilus: F2/F1 about 1.3), held only if
    both ends are); its accuracy (play, lead error) is
    reported. The torque and thrust count the weight less `counter` either way: an over-balance is a load the motor
    pushes down; `holds`' drive case does not (a counterbalance relieves the screw, not the frame). A counterbalance
    acts against the weight along the slide: `counter` on a level slide is refused. A slide's drag chains are in its
    moved mass, not in its guides' friction; on a slide off level their share of the weight changes over the stroke,
    and the holding rule reads both ends. A `BallScrewPair`'s units fit its screw's journals and its nut its lead."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import LeadScrewPair, Slide
    from aicad.kits.mech.train import Train
    from aicad.kits.mech.catalogue.motors import Nema

    source = caller_source()
    from aicad.core.part import export_target

    motor, load, via = export_target(motor), export_target(load), export_target(via)  # A1: through exports
    if needs_any(motor, load, via, lead):  # E5: any coordinate, any motor with a torque line
        return drives_any(motor, load, accel=accel, speed=speed, safety=safety, ratio=ratio, lead=lead, drag=drag,
                          loads=loads, others=others, supply=_supply_volts(supply, source), steps=steps,
                          via=via, friction=friction, force=force, counter=counter, closed_loop=closed_loop,
                          name=name, source=source)
    given = [k for k, v in (("ratio", ratio), ("lead", lead), ("drag", drag), ("steps", steps)) if v is not None]
    given += [k for k, v in (("loads", loads), ("others", others)) if v]
    if given:
        raise _bad(f"drives {', '.join(f'{k}=' for k in given)}: on a coordinate (a Spin, Swing or Linkage, or a Slide "
                   f"with lead= and no via=, or any motion with a DcMotor or a Servo); a stepper driving a Slide via= "
                   f"its belt or lead screw, or a Train, reads its own link", source)
    if not isinstance(motor, Nema):
        raise _bad(f"drives motor is a Nema child part (self.y_motor), got {value_text(motor)}", source)
    check_part(motor, "drives motor", source)
    if isinstance(load, Train):
        link = load.links[0]  # the motor's own link: a gear stage before it would scale torque, rpm and inertia
        if not isinstance(link.pair, (Belt, LeadScrewPair)):
            later = next((k for k in load.links if isinstance(k.pair, (Belt, LeadScrewPair))), None)
            raise _bad("drives takes a Train whose first link, on the motor, is a belt's or a lead screw's driving a "
                       "Slide: mech.Train([(self.belt, self.pulley, slide)]); a gear stage before it would change the "
                       "torque, rpm and inertia, which drives does not size" + (
                           ": size the last stage alone, drives_ok(motor, slide, via="
                           + (f"self.{short_name(later.pair)}" if isinstance(later.pair, Belt) else
                              "mech.LeadScrewPair(...)") + "), and the gears with their own checks"
                           if later is not None else ""), source)
        slide = load.slide(link.b)
        if slide is None:
            raise _bad("drives takes a Train whose first link (a belt's or a lead screw's) drives a Slide: "
                       "mech.Train([(self.belt, self.pulley, slide)])", source)
        pair, pulley = link.pair, link.a
    elif isinstance(load, Slide):
        if not isinstance(via, (Belt, LeadScrewPair)):
            raise _bad("drives of a Slide names what moves it: via=self.belt (its first loaded pulley drives it) or "
                       "via=mech.LeadScrewPair(...)", source)
        slide, pair = load, via
        pulley = next((w.part for w in via.wraps if w.spec.loaded), None) if isinstance(via, Belt) else None
        if isinstance(via, Belt) and pulley is None:
            raise _bad(f"drives via {via.path if via.owner is not None else 'a belt'}: the belt has no pulley among "
                       f"its wraps, only idlers: the motor drives it by a Pulley(...) in its wrap list", source)
    else:
        raise _bad(f"drives load is a mech.Train (a belt or lead-screw link driving a Slide) or a mech.Slide with "
                   f"via=, got {value_text(load)}", source)
    accel = require(accel, "acceleration", "drives accel", source)
    if not (math.isfinite(accel.value) and accel.value >= 0):  # B3: a sign slip passed a failing axis
        raise _bad(f"drives accel is the slide's peak acceleration, a finite size of 0 or more (accel=2000*mm/s**2), "
                   f"got {accel}", source)
    speed = require(speed, "speed", "drives speed", source)
    if not (math.isfinite(speed.value) and speed.value >= 0):
        raise _bad(f"drives speed is the slide's top speed, a finite size of 0 or more (speed=200*mm/s), got {speed}",
                   source)
    if safety is not None and (isinstance(safety, bool) or not isinstance(safety, (int, float)) or safety < 1):
        raise _bad(f"drives safety is a factor of 1 or more (Oriental: 1.5 to 2), got {value_text(safety)}", source)
    if friction is not None:
        friction = require(friction, "force", "drives friction", source)
        if not (math.isfinite(friction.value) and friction.value >= 0):
            raise _bad(f"drives friction is the guides' drag, a finite force of 0N or more (friction=5*N), got "
                       f"{friction}", source)
    supply = _supply_volts(supply, source)
    if force is not None:
        from aicad.structure.holds import Load

        if not isinstance(force, Load) and not (isinstance(force, Quantity) and force.dim == "force"):
            raise _bad(f"drives force is an external force on the slide: a force (force=50*N, all of it along the "
                       f"slide) or a Load on a port (force=Load(self.table.top, (30*N, 0*N, 0*N)), its component "
                       f"along the slide), got {value_text(force)}", source)
        if isinstance(force, Quantity) and not math.isfinite(force.value):
            raise _bad(f"drives force is a finite force along the slide (force=50*N), got {force}", source)
    counter_hi = None
    if isinstance(counter, (tuple, list)):  # fab gaps 2026-11-07: a lift that changes over the stroke (a gas spring)
        if len(counter) != 2:
            raise _bad(f"drives counter is a lift (counter=35*N), or its two ends over the stroke, least first (a "
                       f"gas spring's F1 extended and F2 compressed: counter=(50*N, 65*N)), got {value_text(counter)}",
                       source)
        counter, counter_hi = (require(c, "force", "drives counter", source) for c in counter)
        if not (math.isfinite(counter_hi.value) and counter_hi.value >= counter.value):
            raise _bad(f"drives counter=(least, most): the most is a finite force no less than the least, got "
                       f"({counter}, {counter_hi})", source)
    if counter is not None:
        counter = require(counter, "force", "drives counter", source)
        if not (math.isfinite(counter.value) and counter.value >= 0):
            raise _bad(f"drives counter is the counterbalance's lift along the slide, a finite force of 0N or more "
                       f"(counter=10*N), got {counter}", source)
    current, current_by = _set_current(motor)
    return Drives(motor, slide, pair, pulley, accel, speed, None if safety is None else float(safety),
                  bool(closed_loop), friction, load, supply, force, counter, current=current, current_by=current_by,
                  counter_hi=counter_hi, name=name, source=source)


def _set_current(motor) -> tuple:
    """`(amps or None, words)` (Decision 36): the phase current
    the motor runs at where its driver sets it under the winding's, read from the circuit walk (`parts.circuits`),
    the figure every other check reads: the motor's `lead` a load on a circuit from a driver's or a board's
    `Power.out(..., set_by="motor")` whose top is under its winding current (the EiBotBoard's 1.25A against the
    17HS19's 2A), through any junctions between. None where none is (no such circuit, or a top at or over the
    winding: the driver then sets the motor's own); the words name the port and its source. Read when the
    declaration is made, the model built, so the check cache keys it by value."""
    from aicad.core.part import port_origin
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


@declares
def sag_ok(rod, load, span=None, *, limit=None, share=None, name: str | None = None) -> Sag:
    """`rod` (a `Rod` child) under `load` (a `Slide`: its moving mass; child parts; or a mass), `share`d by the rods
    carrying it (default: the slide's rides that are rods, else 1), as a point load at mid-span, plus its own weight:
    the simply supported deflection (the bound checked) beside the fixed-end one, against `limit` (default 0.1mm: a
    judgement, no published limit). `span` default: the free length between the two direct children's bores it
    passes through, else its length."""
    from aicad.kits.mech.catalogue.linear import Rod

    source = caller_source()
    from aicad.core.part import export_target

    rod, load = export_target(rod), export_target(load)  # A1: through exports
    if not isinstance(rod, Rod):
        raise _bad(f"sag rod is a Rod child part (self.rods[0]), got {value_text(rod)}", source)
    check_part(rod, "sag rod", source)
    load = _load(load, "sag", source)
    if span is not None:
        span = require(span, "length", "sag span", source)
    if limit is not None:
        limit = require(limit, "length", "sag limit", source)
    if share is not None and (isinstance(share, bool) or not isinstance(share, int) or share < 1):
        raise _bad(f"sag share is how many rods carry the load, a whole number, got {value_text(share)}", source)
    return Sag(rod, load, span, limit, share, name=name, source=source)


@declares
def lifts_ok(servo, load, arm=None, *, preload=None, name: str | None = None) -> Lifts:
    """`servo` (a `Servo` child) lifts `load` (a `Follower`: its moving mass; child parts; or a mass) on `arm` (default
    the horn's, when the load rides on a `ServoHorn`): F x arm against half its stall torque (the half unverified:
    vendor blogs); `preload` (a spring or band pressing the load down) warns, as does a follower that rests on the
    horn at the swing's lowest (the servo then holds the pen all the time: Evil Mad Scientist)."""
    from aicad.kits.mech.catalogue.servos import Servo

    source = caller_source()
    from aicad.core.part import export_target

    servo, load = export_target(servo), export_target(load)  # A1: through exports
    if not isinstance(servo, Servo):
        raise _bad(f"lifts servo is a Servo child part (self.servo), got {value_text(servo)}", source)
    check_part(servo, "lifts servo", source)
    load = _load(load, "lifts", source)
    if arm is not None:
        arm = require(arm, "length", "lifts arm", source)
    if preload is not None:
        preload = require(preload, "force", "lifts preload", source)
    return Lifts(servo, load, arm, preload, name=name, source=source)
