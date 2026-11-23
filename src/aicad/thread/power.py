"""A screw turned by hand to clamp (the vise's finding 8): the power-screw equation, the force a torque on the screw
gives, and the checks a clamping screw reads at its rated force and at a peak one. Pure Python: never imports OCP
or `aicad.kernel`.

**The force.** A torque T on a screw of pitch diameter d2 and lead l (the pitch times the starts) gives the axial
force F = T / (d2/2 tan(phi + rho') + mu_c r_c): phi = atan(l / (pi d2)) the lead angle, rho' = atan(mu / cos
beta) the friction angle on a flank of half-angle beta (15deg Tr, 30deg metric, 0 a square thread), r_c the
thrust collar's mean radius and mu_c its friction (no collar: a thrust bearing taken as frictionless). Of T, F d2/2
tan(phi + rho') turns the thread and F mu_c r_c the collar (Shigley's Mechanical Engineering Design, section 8-2;
from memory).

**The checks** (`thread.clamp_checks`): the force from the hand torque against the rated one; then at the peak
torque (a handle leaned on, or both hands): the root section (the minor diameter) in compression or tension and the
thread's torque, by von Mises against the screw's yield, at the screw's minor diameter d3 (`ThreadSpec.screw_minor_d`:
ISO 2904's d - P - 2a_c, ISO 724's d - 1.22687P); the threads' shear over the engaged length, the screw's teeth at d3
and the nut's at the major diameter, each tooth's width there read along the basic profile's flanks and the load
shared evenly (the first turn carries more: Shigley's simple model); and the screw's buckling between its
thrust collar and its nut (Euler or Johnson, `aicad.structure.data.strut_load`), when it pushes."""
import math

from aicad.cards._core import Source
from aicad.core.declaration import moved
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source

SHIGLEY_SCREW = Source("Shigley's Mechanical Engineering Design, section 8-2 (power screws)", "T = F d_m/2 (l + pi "
                       "mu d_m sec(alpha)) / (pi d_m - mu l sec(alpha)) + F mu_c d_c/2, the same as d_m/2 tan(phi + "
                       "rho') with tan(rho') = mu / cos(alpha)", "standard",
                       note="a textbook, from memory, unread here")
SHIGLEY_FRICTION = Source("Shigley's Mechanical Engineering Design, Tables 8-5 and 8-6", "thread friction, steel "
                          "screw in a steel, bronze or cast-iron nut: 0.11 to 0.17 oiled, 0.15 to 0.25 dry; a thrust "
                          "collar of soft steel on cast iron about 0.12 to 0.17", "typical",
                          note="from memory, unread; aicad's default 0.15 is the oiled range's upper end")
SHEAR_YIELD = Source("the von Mises shear yield", "tau_y = sigma_y / sqrt(3)", "typical",
                     note="ductile metals; grey iron has no yield, and its Rp0.1 stands for it (aicad.structure.data)")
FRICTION = 0.15
ENDS = ("pinned", "fixed-free")


def screw_torque_factor(pitch_d: float, lead: float, flank_deg: float, friction: float,
                        collar_r: float = 0.0, collar_friction: float = 0.0) -> tuple[float, float]:
    """`(thread, collar)`: the torque per newton of axial force (mm) that turns the thread, d2/2 tan(phi + rho'),
    and the collar, mu_c r_c. `pitch_d`, `lead`, `collar_r` mm; `flank_deg` the flank's half-angle."""
    phi = math.atan(lead / (math.pi * pitch_d))
    rho = math.atan(friction / math.cos(math.radians(flank_deg)))
    return pitch_d / 2 * math.tan(phi + rho), collar_friction * collar_r


def power_screw_force(torque: float, pitch_d: float, lead: float, flank_deg: float, friction: float,
                      collar_r: float = 0.0, collar_friction: float = 0.0) -> float:
    """The axial force (N) a `torque` (N·mm) gives: T / (d2/2 tan(phi + rho') + mu_c r_c)."""
    thread, collar = screw_torque_factor(pitch_d, lead, flank_deg, friction, collar_r, collar_friction)
    return torque / (thread + collar)


def _friction(value, what: str, source) -> float:
    from aicad.thread.spec import ThreadError

    if not (isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1):
        raise ThreadError(f"{what} is a friction coefficient, a plain number from 0 to under 1 (oiled steel on "
                          f"cast iron about 0.15), got {value_text(value)}", source=source)
    return float(value)


def _spec(spec, what: str, source):
    from aicad.thread.spec import ThreadError, ThreadSpec

    if not isinstance(spec, ThreadSpec):
        raise ThreadError(f"{what} takes a thread spec (thread.trapezoidal(\"Tr16x4\"), thread.metric(\"M10\")), got "
                          f"{value_text(spec)}", source=source)
    return spec


def _inputs(spec, torque, friction, collar, collar_friction, starts, what: str, source):
    from aicad.thread.spec import ThreadError

    _spec(spec, what, source)
    t = require(torque, "torque", f"{what} torque", source)
    if not t.value > 0:
        raise ThreadError(f"{what} torque is more than 0N·m, got {t}", source=source)
    mu = _friction(friction, f"{what} friction", source)
    mu_c = mu if collar_friction is None else _friction(collar_friction, f"{what} collar_friction", source)
    r_c = 0.0
    if collar is not None:
        r_c = require(collar, "length", f"{what} collar (the thrust collar's mean diameter)", source).value / 2
        if not r_c > 0:
            raise ThreadError(f"{what} collar is the thrust collar's mean diameter, more than 0mm, got {collar}",
                              source=source)
    if not (isinstance(starts, int) and not isinstance(starts, bool) and starts >= 1):
        raise ThreadError(f"{what} starts is a whole number, 1 or more, got {value_text(starts)}", source=source)
    return t.value * 1000.0, mu, r_c, mu_c


def clamp_force(spec, *, torque, friction: float = FRICTION, collar=None, collar_friction: float | None = None,
                starts: int = 1) -> Quantity:
    """The axial force a `torque` on a screw of thread `spec` gives (N): T / (d2/2 tan(phi + rho') + mu_c r_c), the
    lead `starts` times the pitch, rho' = atan(`friction` / cos(the flank's half-angle)), `collar` the thrust
    collar's mean diameter (None: a thrust bearing) at `collar_friction` (default `friction`). Refused (`bad-thread`):
    a spec that is no `ThreadSpec`, a torque of 0 or less, a friction outside 0 to 1."""
    source = caller_source()
    t, mu, r_c, mu_c = _inputs(spec, torque, friction, collar, collar_friction, starts, "thread.clamp_force", source)
    f = power_screw_force(t, spec.pitch_d.value, spec.pitch.value * starts, spec.flank_angle.value, mu, r_c, mu_c)
    return Quantity(f, "force")


def tooth_width(spec, radius: float) -> tuple[float, float]:
    """`(screw, nut)`: the axial width (mm) of the screw's tooth and of the nut's at `radius` (mm), on the basic
    profile: P/2 at the pitch radius, the screw's narrowing outward and the nut's inward along the flanks."""
    screw = 2 * spec.half_width(radius)
    return screw, spec.pitch.value - screw


def _check(name, ok, measured, expected, fix, note):
    from aicad.kits.mech.spec import check_of

    return check_of(name, ok, measured=measured, expected=expected, fix=fix, note=note)


def _metal(name, what: str, source):
    from aicad.structure.data import metals
    from aicad.thread.spec import ThreadError

    every = metals()
    found = every.get(name) if isinstance(name, str) else None
    if found is None:
        raise ThreadError(f"{what} is a metal aicad has strength data for ({', '.join(every)}), got "
                          f"{value_text(name)}", source=source)
    return found


def _mpa(x: float) -> Quantity:
    return Quantity(x, "stress")


def _kn(x: float) -> str:
    return f"{x / 1000:.3g}kN"


def clamp_checks(spec, *, torque, rated, peak=None, friction: float = FRICTION, collar=None,
                 collar_friction: float | None = None, starts: int = 1, engaged, free_length=None,
                 ends: str = "pinned", screw: str = "steel", nut: str = "steel", name: str = "screw",
                 runs_at: str | None = None) -> tuple:
    """The checks of a clamping screw of thread `spec` (in `checks()`: `yield from thread.clamp_checks(...)`):

    - its force at the hand `torque` (`clamp_force`) reaches the `rated` clamping force;
    - at the `peak` torque (default `torque`: a handle leaned on, both hands), the root section (the minor
      diameter) under the axial force and the thread's torque, von Mises against `screw`'s yield;
    - the threads' shear over the `engaged` length: the screw's teeth at its minor diameter (`screw`'s shear
      yield) and the nut's at its major (`nut`'s), the load shared evenly over the turns;
    - with `free_length` (the screw's length in compression, from its thrust collar to its nut, at its longest),
      its buckling at the minor diameter (`aicad.structure.data.strut_load`, `ends` "pinned" K 1.0 or "fixed-free"
      K 2.1).

    `screw` and `nut` name metals in `aicad.structure.data.metals()` (grey iron's Rp0.1 stands for its yield). Each
    check's note gives the figures it read and their sources; the friction is `friction` on the flanks and
    `collar_friction` (default `friction`) on the collar of mean diameter `collar`."""
    from aicad.structure.data import K_FIXED_FREE, K_PINNED, strut_load
    from aicad.thread.spec import ThreadError

    source = caller_source()
    what = "thread.clamp_checks"
    t, mu, r_c, mu_c = _inputs(spec, torque, friction, collar, collar_friction, starts, what, source)
    rated_n = require(rated, "force", f"{what} rated (the clamping force the screw is rated for)", source).value
    if not rated_n > 0:
        raise ThreadError(f"{what} rated is more than 0N, got {rated}", source=source)
    t_peak = t if peak is None else require(peak, "torque", f"{what} peak", source).value * 1000.0
    if t_peak < t:
        raise ThreadError(f"{what} peak ({peak}) is the most torque the screw sees, at least torque ({torque})",
                          source=source)
    length = require(engaged, "length", f"{what} engaged (the nut's engaged length)", source).value
    if not length >= 2 * spec.pitch.value:
        raise ThreadError(f"{what} engaged is the nut's engaged length, at least two pitches "
                          f"({2 * spec.pitch.value:g}mm), got {engaged}", source=source)
    if ends not in ENDS:
        raise ThreadError(f"{what} ends is \"pinned\" (K 1.0: held in a bore and a nut) or \"fixed-free\" (K 2.1), "
                          f"got {value_text(ends)}", source=source)
    free = None
    if free_length is not None:
        free = require(free_length, "length", f"{what} free_length", source).value
        if not free > 0:
            raise ThreadError(f"{what} free_length is more than 0mm, got {free_length}", source=source)
    m_screw, m_nut = _metal(screw, f"{what} screw", source), _metal(nut, f"{what} nut", source)
    d2, lead, beta = spec.pitch_d.value, spec.pitch.value * starts, spec.flank_angle.value
    k_thread, k_collar = screw_torque_factor(d2, lead, beta, mu, r_c, mu_c)
    f_hand = t / (k_thread + k_collar)
    f_peak = t_peak / (k_thread + k_collar)
    label = f"{name} {spec.label}"
    how = (f"mu {mu:g} on the flanks ({SHIGLEY_FRICTION}), "
           + (f"a {2 * r_c:g}mm collar at mu {mu_c:g}" if r_c else "no collar friction (a thrust bearing)")
           + f"; {SHIGLEY_SCREW}")
    out = [_check(f"{label}: clamping force at {t / 1000:g}N·m", f_hand >= rated_n, Quantity(f_hand, "force"),
                  f">= {_kn(rated_n)} (rated)",
                  f"{_kn(f_hand)} from {t / 1000:g}N·m is under the rated {_kn(rated_n)}: a finer lead, a smaller "
                  f"collar or a thrust bearing, less friction (oil), or a longer handle",
                  f"{_kn(f_hand)} from {t / 1000:g}N·m (rated {_kn(rated_n)}): {k_thread:.3g}mm of torque per N turns "
                  f"the thread, {k_collar:.3g}mm the collar; {how}")]
    # the root section between the collar and the nut: the axial force and the thread's share of the torque
    d3 = spec.screw_minor_d.value  # d3: ISO 2904's d - P - 2a_c, ISO 724's d - 1.22687P
    area = math.pi * d3 ** 2 / 4
    sigma = f_peak / area
    tau = 16 * f_peak * k_thread / (math.pi * d3 ** 3)
    vm = math.sqrt(sigma ** 2 + 3 * tau ** 2)
    y_screw = m_screw.yield_.value
    out.append(_check(f"{label}: root section at {t_peak / 1000:g}N·m", vm <= y_screw, _mpa(vm),
                      f"<= {y_screw:g}MPa ({screw} yield)",
                      f"the root yields: {vm:.3g}MPa against {y_screw:g}MPa; a larger thread, a stronger steel, or "
                      f"less peak torque",
                      f"{_kn(f_peak)} on the Ø{d3:g}mm root: {sigma:.3g}MPa axial and {tau:.3g}MPa from the thread's "
                      f"{f_peak * k_thread / 1000:.3g}N·m, von Mises {vm:.3g}MPa ({y_screw:g}MPa: "
                      f"{m_screw.yield_.source})"))
    # the threads' shear: each turn's tooth root, the screw's at its minor diameter and the nut's at the major
    turns = length / spec.pitch.value
    w_screw = tooth_width(spec, d3 / 2)[0]
    w_nut = tooth_width(spec, spec.major_d.value / 2)[1]
    tau_s = f_peak / (math.pi * d3 * w_screw * turns)
    tau_n = f_peak / (math.pi * spec.major_d.value * w_nut * turns)
    ty_s, ty_n = m_screw.yield_.value / math.sqrt(3), m_nut.yield_.value / math.sqrt(3)
    worst = max(tau_s / ty_s, tau_n / ty_n)
    out.append(_check(f"{label}: thread shear over {length:g}mm", worst <= 1.0,
                      _mpa(tau_s if tau_s / ty_s >= tau_n / ty_n else tau_n),
                      f"screw <= {ty_s:.3g}MPa, nut <= {ty_n:.3g}MPa (shear yield)",
                      "the threads shear off: a longer nut, a larger thread or a stronger nut",
                      f"{_kn(f_peak)} over {turns:.3g} turns: the screw's teeth {tau_s:.3g}MPa (of {ty_s:.3g}MPa, "
                      f"{screw}), the nut's {tau_n:.3g}MPa (of {ty_n:.3g}MPa, {nut}); each tooth {w_screw:.3g}mm and "
                      f"{w_nut:.3g}mm wide at its root (the basic profile), shared evenly (the first turn carries "
                      f"more); {SHEAR_YIELD}"))
    if free is not None:
        k = K_PINNED if ends == "pinned" else K_FIXED_FREE
        i_min = math.pi * d3 ** 4 / 64
        p_cr = strut_load(m_screw.e.value, i_min, area, free, k.value, y_screw)
        slender = k.value * free / (d3 / 4)
        out.append(_check(f"{label}: buckling over {free:g}mm", f_peak <= p_cr, Quantity(f_peak, "force"),
                          f"<= {_kn(p_cr)} ({ends})",
                          f"the screw buckles: {_kn(f_peak)} against {_kn(p_cr)}; a shorter free length, a larger "
                          f"thread, or the screw pulling, not pushing",
                          f"{_kn(f_peak)} against {_kn(p_cr)} on the Ø{d3:g}mm root, {free:g}mm {ends} (K "
                          f"{k.value:g}, KL/r {slender:.3g}; {k.source})"))
    return moved(tuple(out), runs_at)
