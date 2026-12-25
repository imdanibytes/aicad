"""`mech.balance_ok`'s and the any-coordinate `mech.drives_ok`'s measurers (E5, engine spec §2.5): both read the one
virtual-work statics of the mechanism (`kernel.virtual_work.Statics`) at their poses.

`balance_ok`: per coordinate, the residual generalised force (gravity, springs and stated loads) at every pose against
the largest gravity moment over the range (a coordinate with none: against its largest spring or load moment); the
worst pose named, and the one change to each spring's initial tension and rate that cancels the residual best on every
coordinate together (least squares, `statics.balance_fix`, poses where a spring is slack left out) with what
is left after it on each, and the +-10% a coiler holds an initial tension to (`balance.F0_BAND`) as a moment, so a
balance finer than its springs is said to be.

`drives_ok` on any coordinate: the motor's torque at its speed against the load there, x safety: the running load
(the largest statics force over the coordinate's poses, and a fan's drag at speed) against its continuous torque, the
running load and the acceleration's (the bodies' generalised inertia and the rotor's) against its peak."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.kernel.measure import check_result
from aicad.core.units import N, m as metre
from aicad.kernel.units import rel
from aicad.kits.mech.balance import F0_BAND
from aicad.kits.mech.extension import ExtensionSpec
from aicad.kits.mech.kernel.sizing_measured import stepper_torque
from aicad.kits.mech.kernel.virtual_work import Statics
from aicad.kits.mech.sizing import torque_text
from aicad.kits.mech.statics import balance_fix, taut
from aicad.kits.mech.catalogue.drive_data import SERVO_FRACTION

TWO_PI = 2 * math.pi


def _q(value: float, unit: str) -> str:
    return f"{value:.3g}N" if unit == "mm" else f"{value:.3g}N·m"


def _statics(node, decl, call) -> Statics:
    return Statics(node, decl.motions, label=decl.label, source=decl.source, profile=call.profile, loads=decl.loads,
                   followers=decl.followers)


def _spring_fix(st: Statics, fixes: list, rows: list, lefts: tuple) -> str:
    """The one change to each spring, as its own initial tension and rate where it has them (an extension
    spring's, its free length following its coils so that its loops stay as they are), and every coordinate's residual
    after it."""
    by = {rel(st.node, m): m for m in st.members}
    out = []
    for name, df0, dk in fixes:
        spec = by[name].spec
        ref = next(s[3] for r in rows for per in r.springs for s in per if s[0] == name)
        if isinstance(spec, ExtensionSpec):
            f0, k, l0 = spec.initial.value, spec.rate.value, spec.free.value
            shortest = min(s[3] for r in rows for per in r.springs for s in per if s[0] == name)
            coils = spec.active * k / (k + dk) if k + dk > 0 else math.inf
            free = l0 + (coils - spec.active) * spec.d.value
            if free >= shortest:
                out.append(f"{name}: a rate of {k + dk:.4f}N/mm, which this wire and coil do not give in the {shortest:.1f}mm "
                           f"it is hooked over at its shortest: a thinner wire or a larger coil")
                continue
            new_f0 = f0 + k * (free - l0) + df0 + dk * (free - ref)
            out.append(f"{name}: initial tension {f0:.2f} to {new_f0:.2f}N and rate {k:.4f} to {k + dk:.4f}N/mm "
                       f"({spec.active:g} to {coils:.1f} active coils, its free length {l0:.1f} to {free:.1f}mm)")
        else:
            out.append(f"{name}: its force {df0:+.2f}N at {ref:.1f}mm and its rate {dk:+.3f}N/mm")
    after = ", ".join(f"{left:.1%} on {c.name}" for c, left in zip(st.coordinates, lefts) if left is not None)
    slack = sum(1 for r in rows if not all(taut(s) for per in r.springs for s in per))
    words = "; ".join(out) + f" (least squares over the poses and coordinates together) leaves {after}"
    if slack:
        words += (f" ({slack} of the {len(rows)} poses left out of the fit: a spring slack or at its shortest there, "
                  f"off the line F0 + k (L - L0))")
    return words


def run_balance(node, decl, call):
    st = _statics(node, decl, call)
    rows = [st.at(q, label) for q, label in decl.poses]
    texts, failures, inputs, scales = [], [], [], []
    for i, c in enumerate(st.coordinates):
        scale = max(abs(r.gravity[i]) for r in rows)
        worst = max(rows, key=lambda r: abs(r.total[i]))
        if scale <= 1e-12:
            # no gravity moment: what is left is read against the largest spring or load moment
            scale = max(max(abs(r.members[i]), abs(r.loads[i])) for r in rows)
            scales.append(scale)
            if scale <= 1e-12:
                texts.append(f"{c.name}: no gravity, spring or load moment over its range (nothing to balance)")
                continue
            ratio = abs(worst.total[i]) / scale
            line = (f"{c.name}: no gravity moment over its range, but a residual {_q(worst.total[i], c.unit)} at "
                    f"{worst.label}, {ratio:.1%} of its largest spring or load moment {_q(scale, c.unit)} (springs "
                    f"{_q(worst.members[i], c.unit)}, loads {_q(worst.loads[i], c.unit)} there), within "
                    f"{decl.within:.0%}")
            inputs.append(Input(f"{c.name} residual", round(ratio, 4), "measured", "virtual work over the poses"))
            (failures if ratio > decl.within else texts).append(line)
            continue
        scales.append(scale)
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
        (failures if ratio > decl.within else texts).append(line)
    summary = f"{len(rows)} poses of {', '.join(c.name for c in st.coordinates)}"
    if failures:
        fixes, lefts = balance_fix(rows, scales)
        fix = (_spring_fix(st, fixes, rows, lefts) if fixes else
               "no spring acts on it: add one (mech.ExtensionSpring between its body and the one it turns on)")
        return check_result(node, decl, FAIL, f"{decl.label}: " + " | ".join(failures) + f": {fix}"
                       + "".join(f" | {t}" for t in texts), summary, f"within {decl.within:.0%}", inputs=inputs)
    return check_result(node, decl, PASS, f"{decl.label}: balanced over {summary} | " + " | ".join(texts), summary,
                   f"within {decl.within:.0%}", inputs=inputs)


def _initial(st: Statics, name: str) -> float:
    """A spring's initial tension (N), the band's base; 0 for one without (a compression spring)."""
    spec = next(m.spec for m in st.members if rel(st.node, m) == name)
    return spec.initial.value if isinstance(spec, ExtensionSpec) else 0.0


def _available(decl, motor_rpm: float) -> tuple:
    """`(continuous N·m, peak N·m, words, inputs, why)` of the motor at `motor_rpm`; continuous None where it gives
    nothing there, `why` the reason (past its speed, or no pull-out curve at its supply)."""
    m = decl.motor
    s = m.spec
    if decl.kind == "dc":
        n0 = s.no_load_at(decl.supply)
        volts = s.volts.value if decl.supply is None else decl.supply
        words = (f"{s.name} {s.commutation}: {s.rated_torque.value:g}N·m to {s.rated_speed.value:g}rpm, then on its "
                 f"line to {n0:.0f}rpm (V/kt at {volts:g}V); peak {s.peak_torque.value:g}N·m")
        if motor_rpm >= n0:
            return None, None, words, (), f"{motor_rpm:.0f}rpm is past its {n0:.0f}rpm no-load speed at {volts:g}V"
        return s.continuous(motor_rpm, decl.supply), s.peak(motor_rpm, decl.supply), words, (
            Input("rated torque", s.rated_torque, "typical", s.source),
            Input("peak torque", s.peak_torque, "typical", s.source)), ""
    if decl.kind == "stepper":
        t = s.torque
        avail, fraction, inputs, words, at = stepper_torque(decl, t, motor_rpm)
        if avail is not None:
            held = avail / 1000
            return held, held, (f"{s.name}: pull-out {fraction:.2f} of {t.holding.value:g}N·m ({words})"
                                + (f", {torque_text(held * N * metre)}{at}" if at else "")), inputs, ""
        if decl.supply is not None and (not t.curves and decl.supply < 24.0 - 1e-9 or t.curves and
                                        decl.supply < min(t.supplies()) - 1e-9):
            have = "/".join(f"{v:g}" for v in t.supplies()) if t.curves else "24"
            return None, None, "", (), (f"{s.name} has no pull-out curve at or under {decl.supply:g}V (its curves: "
                                        f"{have}V): a higher supply, or Nema(..., torque=) from a datasheet's curve "
                                        f"there")
        return None, None, "", (), f"{motor_rpm:.0f}rpm is past its pull-out curve"
    n0 = 60.0 / s.speed.value * 60 / 360  # a servo's no-load: 60deg in its speed, rpm
    if motor_rpm >= n0:
        return None, None, f"{s.name}: no-load {n0:.0f}rpm", (), f"{motor_rpm:.0f}rpm is past its {n0:.0f}rpm no-load"
    stall = s.stall.value * (1 - motor_rpm / n0)
    return (stall * SERVO_FRACTION.value, stall, f"{s.name}: stall {s.stall.value:g}N·m on its line to "
            f"{n0:.0f}rpm, continuous {SERVO_FRACTION.value:g} of it", (), "")


def _rotor(decl) -> float:
    """The motor's rotor inertia, kg·m²."""
    m = decl.motor
    if decl.kind == "dc":
        return m.spec.inertia.value * 1e-7
    if decl.kind == "stepper":
        return m.spec.torque.rotor.value * 1e-7
    return 0.0


def run_drives_any(node, decl, call):
    st = _statics(node, decl, call)
    rows = [st.at(q, label) for q, label in decl.poses]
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
    run = (held + drag + decl.friction + decl.push) * k
    accel = inertia * k * alpha + rotor * alpha / k
    safety = decl.safety if decl.safety is not None else (2.0 if decl.kind == "stepper" else 1.5)
    cont, peak, words, inputs, why = _available(decl, motor_rpm)
    unit = "N·m" if rotary else "N"
    reading = (f"at {motor_rpm:.0f}rpm: statics {held:.3g}{unit} at {worst.label}"
               + (f", drag {drag:.3g}N·m ({decl.drag!r})" if decl.drag is not None else "")
               + (f", friction {decl.friction:.3g}N" if decl.friction else "")
               + (f", force {decl.push:.3g}N" if decl.push else "")
               + f", inertia {inertia:.3g}{'kg·m²' if rotary else 'kg'} (rotor {rotor * 1e7:.3g}g·cm²): running "
               f"{run:.3g}N·m, accelerating {run + accel:.3g}N·m, x{safety:g}; {words}")
    inputs = (Input("statics", round(held, 6), "measured", "virtual work over the coordinate's poses"),
              Input("inertia", round(inertia, 9), "measured", "the bodies' generalised inertia"),
              *(x for x in inputs if x is not None))
    if cont is None:
        return check_result(node, decl, FAIL, f"{decl.label}: {why} ({reading})" + (
            ": a faster motor or a ratio that slows it" if "past" in why else ""), f"{motor_rpm:.0f}rpm",
                       "a torque at its speed and supply", inputs=inputs)
    need_run, need_peak = run * safety, (run + accel) * safety
    short = []
    if need_run > cont:
        short.append(f"running {need_run:.3g}N·m over its continuous {cont:.3g}N·m")
    if need_peak > peak:
        short.append(f"accelerating {need_peak:.3g}N·m over its peak {peak:.3g}N·m")
    margin = min(cont / need_run if need_run else math.inf, peak / need_peak if need_peak else math.inf)
    if short:
        return check_result(node, decl, FAIL, f"{decl.label}: " + "; ".join(short) + f" ({reading}): a stronger motor, a "
                       f"ratio, or a longer ramp", f"{margin:.2f}x", "1x or more", inputs=inputs)
    return check_result(node, decl, PASS, f"{decl.label}: {margin:.2f}x (continuous {cont:.3g}N·m, peak {peak:.3g}N·m; "
                   f"{reading})", f"{margin:.2f}x", "1x or more", inputs=inputs)
