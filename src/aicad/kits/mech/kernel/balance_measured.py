"""`mech.balance_ok`'s and the any-coordinate `mech.drives_ok`'s measurers (E5, engine spec §2.5): both read the one
virtual-work statics of the mechanism (`kernel.virtual_work.Statics`) at their poses.

`balance_ok`: per coordinate, the residual generalised force (gravity, springs and stated loads) at every pose against
the largest gravity moment over the range; the worst pose named, and the change to each spring's initial tension and
rate that cancels the residual best (least squares, `mechanism.statics.balance_fix`) with what is left after it, and
the +-10% a coiler holds an initial tension to (`balance.F0_BAND`) as a moment, so a balance finer than its springs
is said to be.

`drives_ok` on any coordinate: the motor's torque at its speed against the load there, x safety: the running load
(the largest statics force over the coordinate's poses, and a fan's drag at speed) against its continuous torque, the
running load and the acceleration's (the bodies' generalised inertia and the rotor's) against its peak."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.kernel.measure import _result
from aicad.kernel.units import rel
from aicad.kits.mech.balance import F0_BAND
from aicad.kits.mech.extension import ExtensionSpec
from aicad.kits.mech.kernel.sizing_measured import _pullout
from aicad.kits.mech.kernel.virtual_work import Statics
from aicad.mechanism.statics import balance_fix
from aicad.parts.dc_motors import DcMotor
from aicad.parts.drive_data import SERVO_FRACTION
from aicad.parts.motors import Nema

TWO_PI = 2 * math.pi


def _q(value: float, unit: str) -> str:
    return f"{value:.3g}N" if unit == "mm" else f"{value:.3g}N·m"


def _statics(node, decl, call) -> Statics:
    return Statics(node, decl.motions, label=decl.label, source=decl.source, profile=call.profile, loads=decl.loads,
                   followers=decl.followers)


def _spring_fix(st: Statics, fixes: list, rows: list, i: int, scale: float, left: float) -> str:
    """Each spring's change, as its own initial tension and rate where it has them (an extension spring's)."""
    by = {rel(st.node, m): m for m in st.members}
    out = []
    for name, df0, dk in fixes:
        spec = by[name].spec
        ref = next(s[3] for s in rows[0].springs[i] if s[0] == name)
        if isinstance(spec, ExtensionSpec):
            f0, k, l0 = spec.initial.value, spec.rate.value, spec.free.value
            new_f0 = f0 + df0 + dk * (l0 - ref)
            coils = spec.active * k / (k + dk) if k + dk > 0 else math.inf
            out.append(f"{name}: initial tension {f0:.2f} to {new_f0:.2f}N and rate {k:.4f} to {k + dk:.4f}N/mm "
                       f"({spec.active:g} to {coils:.1f} active coils, its free length {l0:.1f}mm kept)")
        else:
            out.append(f"{name}: its force {df0:+.2f}N at {ref:.1f}mm and its rate {dk:+.3f}N/mm")
    return "; ".join(out) + f" (least squares over the poses) leaves {left:.1%}"


def run_balance(node, decl, call):
    st = _statics(node, decl, call)
    rows = [st.at(q, label) for q, label in decl.poses]
    texts, failures, inputs = [], [], []
    for i, c in enumerate(st.coordinates):
        scale = max(abs(r.gravity[i]) for r in rows)
        if scale <= 1e-12:
            texts.append(f"{c.name}: no gravity moment over its range (nothing to balance)")
            continue
        worst = max(rows, key=lambda r: abs(r.total[i]))
        ratio = abs(worst.total[i]) / scale
        band = sum(F0_BAND * abs(s[2]) * by_f0 for s in max(rows, key=lambda r: abs(r.gravity[i])).springs[i]
                   for by_f0 in (_initial(st, s[0]),))
        line = (f"{c.name}: residual {_q(worst.total[i], c.unit)} at {worst.label}, {ratio:.1%} of its largest "
                f"gravity moment {_q(scale, c.unit)} (gravity {_q(worst.gravity[i], c.unit)}, springs "
                f"{_q(worst.members[i], c.unit)}" + (f", loads {_q(worst.loads[i], c.unit)}" if worst.loads[i] else "")
                + f" there), within {decl.within:.0%}")
        if band:
            line += f"; its springs' initial tension +-{F0_BAND:.0%} (a coiler's) moves it +-{band / scale:.1%}"
            if band / scale > decl.within:
                line += (f", more than {decl.within:.0%}: a balance this fine needs the springs measured or an anchor "
                         f"to adjust")
        inputs.append(Input(f"{c.name} residual", round(ratio, 4), "measured", "virtual work over the poses"))
        if ratio > decl.within:
            fixes, left = balance_fix(rows, i, scale)
            fix = (_spring_fix(st, fixes, rows, i, scale, left) if fixes else
                   "no spring acts on it: add one (mech.ExtensionSpring between its body and the one it turns on)")
            failures.append(f"{line}: {fix}")
        else:
            texts.append(line)
    summary = f"{len(rows)} poses of {', '.join(c.name for c in st.coordinates)}"
    if failures:
        return _result(node, decl, FAIL, f"{decl.label}: " + " | ".join(failures + texts), summary,
                       f"within {decl.within:.0%}", inputs=inputs)
    return _result(node, decl, PASS, f"{decl.label}: balanced over {summary} | " + " | ".join(texts), summary,
                   f"within {decl.within:.0%}", inputs=inputs)


def _initial(st: Statics, name: str) -> float:
    """A spring's initial tension (N), the band's base; 0 for one without (a compression spring)."""
    spec = next(m.spec for m in st.members if rel(st.node, m) == name)
    return spec.initial.value if isinstance(spec, ExtensionSpec) else 0.0


def _available(decl, motor_rpm: float) -> tuple:
    """`(continuous N·m, peak N·m, words, inputs)` of the motor at `motor_rpm`, or None for either past its speed."""
    m = decl.motor
    s = m.spec
    if isinstance(m, DcMotor):
        words = (f"{s.name} {s.commutation}: {s.rated_torque.value:g}N·m to {s.rated_speed.value:g}rpm, then on its "
                 f"line to {s.no_load:.0f}rpm (V/kt); peak {s.peak_torque.value:g}N·m")
        if motor_rpm >= s.no_load:
            return None, None, words, ()
        return s.continuous(motor_rpm), s.peak(motor_rpm), words, (
            Input("rated torque", s.rated_torque, "typical", s.source),
            Input("peak torque", s.peak_torque, "typical", s.source))
    if isinstance(m, Nema):
        t = s.torque
        fraction, inp, words = _pullout(t, motor_rpm, decl.supply)
        if fraction is None:
            return None, None, words, ()
        held = t.holding.value * fraction
        return held, held, f"{s.name}: pull-out {fraction:.2f} of {t.holding.value:g}N·m ({words})", (inp,)
    n0 = 60.0 / s.speed.value * 60 / 360  # a servo's no-load: 60deg in its speed, rpm
    if motor_rpm >= n0:
        return None, None, f"{s.name}: no-load {n0:.0f}rpm", ()
    stall = s.stall.value * (1 - motor_rpm / n0)
    return (stall * SERVO_FRACTION.value, stall, f"{s.name}: stall {s.stall.value:g}N·m on its line to "
            f"{n0:.0f}rpm, continuous {SERVO_FRACTION.value:g} of it", ())


def _rotor(decl) -> float:
    """The motor's rotor inertia, kg·m²."""
    m = decl.motor
    if isinstance(m, DcMotor):
        return m.spec.inertia.value * 1e-7
    if isinstance(m, Nema) and m.spec.torque is not None:
        return m.spec.torque.rotor.value * 1e-7
    return 0.0


def run_drives_any(node, decl, call):
    st = _statics(node, decl, call)
    rows = [st.at(q, label) for q, label in decl.poses]
    c = st.coordinates[0]
    rotary = decl.unit == "deg"
    if rotary:
        k = 1.0 / decl.ratio  # N·m on the coordinate to N·m at the motor
        coord_rpm = decl.speed.value
        motor_rpm = coord_rpm * decl.ratio
        alpha = coord_rpm * TWO_PI / 60 / decl.accel.value  # rad/s² on the coordinate
        drag = decl.drag.torque_at(coord_rpm) if decl.drag is not None else 0.0
    else:
        k = decl.lead.value / TWO_PI / 1000  # N on the coordinate to N·m at the motor: m per radian
        motor_rpm = decl.speed.value / decl.lead.value * 60
        alpha = decl.accel.value / 1000  # m/s²
        drag = 0.0
    worst = max(rows, key=lambda r: abs(r.total[0]))
    held = abs(worst.total[0])
    inertia = max(r.inertia[0] for r in rows)
    rotor = _rotor(decl)
    run = (held + drag) * k
    accel = inertia * k * alpha + rotor * alpha / k
    safety = decl.safety if decl.safety is not None else (2.0 if isinstance(decl.motor, Nema) else 1.5)
    cont, peak, words, inputs = _available(decl, motor_rpm)
    unit = "N·m" if rotary else "N"
    reading = (f"at {motor_rpm:.0f}rpm: statics {held:.3g}{unit} at {worst.label}"
               + (f", drag {drag:.3g}N·m ({decl.drag!r})" if decl.drag is not None else "")
               + f", inertia {inertia:.3g}{'kg·m²' if rotary else 'kg'} (rotor {rotor * 1e7:.3g}g·cm²): running "
               f"{run:.3g}N·m, accelerating {run + accel:.3g}N·m, x{safety:g}; {words}")
    inputs = (Input("statics", round(held, 6), "measured", "virtual work over the coordinate's poses"),
              Input("inertia", round(inertia, 9), "measured", "the bodies' generalised inertia"),
              *(x for x in inputs if x is not None))
    if cont is None:
        return _result(node, decl, FAIL, f"{decl.label}: {motor_rpm:.0f}rpm is past what it turns at ({reading}): a "
                       f"faster motor or a ratio that slows it", f"{motor_rpm:.0f}rpm", "under its no-load speed",
                       inputs=inputs)
    need_run, need_peak = run * safety, (run + accel) * safety
    short = []
    if need_run > cont:
        short.append(f"running {need_run:.3g}N·m over its continuous {cont:.3g}N·m")
    if need_peak > peak:
        short.append(f"accelerating {need_peak:.3g}N·m over its peak {peak:.3g}N·m")
    margin = min(cont / need_run if need_run else math.inf, peak / need_peak if need_peak else math.inf)
    if short:
        return _result(node, decl, FAIL, f"{decl.label}: " + "; ".join(short) + f" ({reading}): a stronger motor, a "
                       f"ratio, or a longer ramp", f"{margin:.2f}x", "1x or more", inputs=inputs)
    return _result(node, decl, PASS, f"{decl.label}: {margin:.2f}x (continuous {cont:.3g}N·m, peak {peak:.3g}N·m; "
                   f"{reading})", f"{margin:.2f}x", "1x or more", inputs=inputs)
