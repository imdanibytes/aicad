"""`structure.stiffness_ok` measured (engine spec §2.6; R2 spec §4, where it was `tip_ok`'s): the structural loop
between a point and the ground, found in the connection graph; its pieces (sliced members, bought blocks as rigid
bodies, the catalogue's springs, joints with their bands); its poses; its solves, one reduction for the whole check and
a Cholesky per pose and band end. `cnc.tip_ok` is the same loop with a tool at its point (its end,
`aicad.kits.cnc.kernel.tip_tool`: the cutter, the spindle's nose, the cut's peak, a dial's calibration).

**The loop.** The parts on some connection path between the point's part and the ground's: the blocks of the
connection graph (biconnected components) on the block-cut tree's path between them. A link is a screw group, a press
fit, a sliding joint, a guide (a carriage on its rail) or a `joint()` between parts that touch; a contact alone is not
(the check is linear, and a contact opens under one of a load's signs), nor a `joint()` across a gap. A ball-screw
pair's drive train (its screw, nut, supports, coupler and motor) is one link, its drive spring, between the parts its
nut and its fixed support are screwed to. Cables, clips, belts, drag chains and feet are never on it.

**Its pieces.** A machined or printed part is sliced into members (E1's `build_member`), all poses' attach points
among its stations; a bought block (a carriage, a nut, a support, a coupler, a motor), a stubby part (shorter than
twice its section's depth) and the ground are rigid bodies, one node with arms to where they join; a rail goes into
the part it is screwed to and a carriage into its plate, so a guide spring joins those two; the check's end adds its
own (a tip's cutter a spring at its tip, its spindle's nose a spring at its nut); a screw group is a joint whose
rotations are a spring with its band (`structure.joint_springs`), its translations tied. R3 (spec §1): a member R2
would band as a plate that passes the plate gate is a Ritz superelement instead (`kernel.plates`), not sliced: one
`frame.Super` over its attach points, its band its patches' two couplings (`plate_ks`); one that fails keeps R2's
band, saying why.

**Poses.** Each pose moves the parts its slides carry; the members and every tie between two parts that move together
are the same at every pose, so the frame is reduced once (`structure.frame.Linear`), and each pose re-places only its
springs (the guides at the carriages' places on their beds, the drives at their nuts' distances) and the ground's
load point. Each band end (stiff, centre, soft; and the rigid and pinned outer bounds) is one Cholesky a pose, its three
directions back-substitutions.

Working units N, mm, N·mm."""
import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.checks import FAIL
from aicad.strength import springs as sp
from aicad.strength.frame import REF_FORCE, REF_MOMENT, Beam, Spring
from .stiffness_loops import Loop, LoopError, PoseSpring, _rounding, build_loop, end_of

ENDS = ("stiff", "centre", "soft")
BOUNDS = ("rigid", "pinned")
RIGID = (REF_FORCE, REF_FORCE, REF_FORCE, REF_MOMENT, REF_MOMENT, REF_MOMENT)  # a band's "rigid" as a spring


def um_text(x: float) -> str:
    return f"{x * 1000:.3g}µm"


def along_words(label: str) -> str:
    """A load's direction in words: "along x", or a vector load's own "along it" ("along along
    it")."""
    return label if label.startswith("along ") else f"along {label}"


# --- the loop --------------------------------------------------------------------------------------------------------


# --- poses ------------------------------------------------------------------------------------------------------------


# --- the model --------------------------------------------------------------------------------------------------------


def _finite(k) -> tuple:
    """A band's stiffness as a spring takes it: rigid (`math.inf`) as `RIGID`."""
    return tuple(RIGID[d] if v == math.inf else float(v) for d, v in enumerate(k))


# --- the solves -------------------------------------------------------------------------------------------------------


@dataclass
class TipReading:
    """One pose, band end and load direction: the tip's motion along the load (`delta`, mm, relative to the work),
    its largest motion across it (`cross`, mm), each term's strain energy (`energy`, N·mm: its share of the work),
    or `free` (a mechanism: what moves)."""

    pose: int
    end: str
    direction: int
    delta: float = 0.0
    cross: float = 0.0
    energy: dict = field(default_factory=dict)
    free: str = ""


def _scaled(beam: Beam, band, end: str) -> Beam:
    """A member's beam at a band's end: its bending compliance about its weak and strong axes and its torsion
    compliance times the band's factors there."""
    if band is None:
        return beam
    weak_y = beam.Iy <= beam.Iz
    fw, fs, ft = band.factor("weak", end), band.factor("strong", end), band.factor("torsion", end)
    iy, iz = (beam.Iy / fw, beam.Iz / fs) if weak_y else (beam.Iy / fs, beam.Iz / fw)
    return Beam(beam.i, beam.j, beam.E, beam.G, beam.A, iy, iz, beam.J / ft, beam.Ay, beam.Az, beam.y, beam.tag)


def spring_at(spring: PoseSpring, end: str, own: bool = False) -> tuple:
    """A pose's spring's stiffness at a band's `end`, or an outer bound's ("rigid": a joint rigid, any other spring
    at its stiff end; "pinned": a joint pinned as E1 pins it, any other at its soft end); a joint's translations are
    `RIGID` (held, its shear read from its spring). `own`: the cutter at its own stiffness, not at its cut's peak (a
    mode's)."""
    if spring.joint:
        if end == "rigid":
            k = RIGID
        elif end == "pinned":  # E1's pinned: a spread pattern rigid, a row free about its line, one screw every way
            held = spring.extra["joint"].held("pinned")
            k = tuple(RIGID[d] if d in held else 0.0 for d in range(6))
        else:
            k = _finite(spring.band.at(end))
        return tuple(RIGID[:3]) + tuple(k[3:])
    band = spring.extra.get("own", spring.band) if own else spring.band
    return _finite(band.at({"rigid": "stiff", "pinned": "soft"}.get(end, end)))


def _lifted(springs: list, sol, c: int, ends: list) -> list:
    """The guide springs, by index, whose group carries its radial load one way on every
    block under load `c` (`ends[i]` each spring's band end). Its blocks pull off their rails together for one of the
    load's two signs, which a linear check does not tell apart, so their radial rows read reverse-radial's own band
    (`GUIDE_REVERSE`, 0.5 to 1.0·k), not the push-pull mean (`PUSH_PULL`) the blocks of a couple share. None at a
    stiff end (both 1.0·k)."""
    if sol.modes and sol.modes[c] is not None:
        return []
    groups: dict = {}
    for i, s in enumerate(springs):
        if "carriage" in s.extra and {"rigid": "stiff", "pinned": "soft"}.get(ends[i], ends[i]) != "stiff":
            groups.setdefault(s.term, []).append(i)
    out = []
    for idx in groups.values():
        f = [float(sol.spring_forces[c][i][1]) for i in idx]
        top = max(abs(x) for x in f)
        if top > 0 and len({x > 0 for x in f if abs(x) > 1e-6 * top}) == 1:
            out.extend(idx)
    return out


def _reverse(k: tuple, end: str) -> tuple:
    """A guide's stiffness `k` at band end `end` with its radial row at reverse-radial's own end (`_lifted`)."""
    i = ("soft", "centre", "stiff").index({"rigid": "stiff", "pinned": "soft"}.get(end, end))
    return k[:1] + (k[1] * sp.GUIDE_REVERSE[i] / sp.PUSH_PULL[i],) + tuple(k[2:])


def _lift_off(run, loads: list, ks: list, springs: list, sol, ends: list):
    """`sol` with each load whose guide groups lift off (`_lifted`) solved again (`run(loads, ks, which)`), those blocks'
    radial rows at reverse-radial's own end."""
    for c in range(len(loads)):
        lifted = _lifted(springs, sol, c, ends)
        if not lifted:
            continue
        ks2 = [(_reverse(k, ends[i]) if i in lifted else k) for i, k in enumerate(ks)]
        one = run([loads[c]], ks2, [c])
        sol.u[c], sol.spring_forces[c] = one.u[0], one.spring_forces[0]
        sol.beam_energy[c], sol.spring_energy[c], sol.work[c] = one.beam_energy[0], one.spring_energy[0], one.work[0]
        if sol.super_energy is not None and len(sol.super_energy):
            sol.super_energy[c] = one.super_energy[0]
        if sol.modes:
            sol.modes[c] = one.modes[0] if one.modes else None
    return sol


def plate_ks(loop: Loop, end_of) -> list | None:
    """R3: each plate superelement's K (`frame.supers`' order) at the band end `end_of(its term's key)` (an outer
    bound's: "rigid" its stiff coupling, "pinned" its soft), for `Linear.solve(..., supers=)`; None with none."""
    return [pm.k(end_of(key)) for key, pm in loop.plates] if loop.plates else None


def term_energy(loop: Loop, sol, c: int, springs: list) -> dict:
    """Each term's strain energy under load `c` (N·mm): its beams', its springs' and R3 its superelement's."""
    beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
    energy: dict = {}
    for b, e in enumerate(sol.beam_energy[c]):
        key = beam_term.get(b)
        if key is not None:
            energy[key] = energy.get(key, 0.0) + float(e)
    for s, e in zip(springs, sol.spring_energy[c]):
        energy[s.term] = energy.get(s.term, 0.0) + float(e)
    for (key, _), e in zip(loop.plates, sol.super_energy[c] if loop.plates else ()):
        energy[key] = energy.get(key, 0.0) + float(e)
    return energy


def solve_loop(node, loop: Loop, decl) -> list[TipReading]:
    """Every pose at every band end (and the two outer bounds), each load direction: `TipReading`s."""
    from aicad.kernel.evaluate import placed_direction

    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
    forces = [f for _, _, f in decl.loads]
    member_ends = {}
    for end in (*ENDS, *BOUNDS):
        band_end = {"rigid": "stiff", "pinned": "soft"}.get(end, end)
        ends = tuple((t.key, band_end) for t in loop.terms.values() if t.band is not None)
        if ends not in loop.reduced:
            beams = list(loop.frame.beams)
            for key, e in ends:
                for b in loop.terms[key].beams:
                    beams[b] = _scaled(beams[b], loop.terms[key].band, e)
            loop.reduced[ends] = loop.linear.members(beams)
        member_ends[end] = loop.reduced[ends]
    out = []
    for k in range(len(loop.poses)):
        springs = loop.springs[k]
        loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
        loads = []
        for d, f in zip(dirs, forces):
            loads.append({loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]})
        for end in (*ENDS, *BOUNDS):
            A, kept = member_ends[end]
            # a load that drives a free motion marks its own direction free, the others solved (one
            # driven load marked all three)
            ks = [spring_at(s, end) for s in springs]
            run = _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: end))
            sol = _lift_off(run, loads, ks, springs, run(loads, ks, range(len(loads))), [end] * len(springs))
            for c, (d, f) in enumerate(zip(dirs, forces)):
                if sol.modes[c] is not None:
                    out.append(TipReading(k, end, c, free=_free_words(loop, sol.modes[c], springs)))
                    continue
                if _rounding(sol, c):
                    out.append(TipReading(k, end, c, free="a mechanism: only rounding holds it"))
                    continue
                u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
                along = float(u @ d)
                across = float(np.linalg.norm(u - along * d))
                out.append(TipReading(k, end, c, along, across, term_energy(loop, sol, c, springs)))
    return out


def solve_pose(node, loop: Loop, decl, k: int, end_of=lambda term: "centre", outer: str | None = None,
               spring_end=None, own: bool = False):
    """The loads at pose `k` with each term at the band end `end_of(term key)` (an outer bound for every term when
    `outer`; `spring_end(spring)` a spring's own, a bounded joint's "rigid" or "pinned"): the `LinearSolution`, each
    load that drives a free motion marked in its `modes` (`solved` says which directions read). `own`: the cutter at
    its own stiffness, not its cut's peak (the first mode's shape)."""
    from aicad.kernel.evaluate import placed_direction

    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
    ends = tuple((term.key, {"rigid": "stiff", "pinned": "soft"}.get(outer or end_of(term.key),
                                                                    outer or end_of(term.key)))
                 for term in loop.terms.values() if term.band is not None)
    if ends not in loop.reduced:  # the members' reduction at these ends, once (it is pose-invariant)
        beams = list(loop.frame.beams)
        for key, end in ends:
            for b in loop.terms[key].beams:
                beams[b] = _scaled(beams[b], loop.terms[key].band, end)
        loop.reduced[ends] = loop.linear.members(beams)
    A, kept = loop.reduced[ends]
    springs = loop.springs[k]
    loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    loads = [{loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]}
             for d, (_, _, f) in zip(dirs, decl.loads)]
    ends = [outer or (spring_end(s) if spring_end is not None else end_of(s.term)) for s in springs]
    ks = [spring_at(s, e, own) for s, e in zip(springs, ends)]
    run = _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: outer or end_of(key)))
    return _lift_off(run, loads, ks, springs, run(loads, ks, range(len(loads))), ends)


def mode_solve(node, loop: Loop, decl, k: int, loads: list):
    """R3 (spec §3): `loads` at pose `k` on the first mode's stiffness, the one its three figures share: every term at
    its band's centre, the cutter at its own stiffness (not its cut's peak), no lift-off (a mode swings both ways,
    and a unit load's sign is arbitrary). One `Linear.solve`: one factorisation, a back-substitution a load."""
    ends = tuple((term.key, "centre") for term in loop.terms.values() if term.band is not None)
    if ends not in loop.reduced:
        beams = list(loop.frame.beams)
        for key, end in ends:
            for b in loop.terms[key].beams:
                beams[b] = _scaled(beams[b], loop.terms[key].band, end)
        loop.reduced[ends] = loop.linear.members(beams)
    A, kept = loop.reduced[ends]
    springs = loop.springs[k]
    loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    ks = [spring_at(s, "centre", own=True) for s in springs]
    return _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: "centre"))(loads, ks, range(len(loads)))


def _runner(loop: Loop, decl, k: int, springs: list, A, kept, supers=None):
    """`run(loads, ks, which)`: `Linear.solve` at pose `k`, each load that drives a free motion marked (`keep`). R3:
    no load sits where aicad can't tell whether it drives one (the kinematic reference), so R2's `Undecided`
    rewording is gone; a loop too soft to read is refused `ill-conditioned` by the solver, in its own words. R3: the
    plate superelements at `supers` (`plate_ks`: the band end's coupling)."""
    def run(loads, ks, which):
        return loop.linear.solve(loads, ks, A, kept, keep=True, supers=supers)

    return run


def _motion(loop: Loop, mode, springs=()) -> tuple[str, str | None]:
    """`(what moves, its fix or None)` in a free motion: a guided part sliding along its rails (its drive to
    declare), else the term that moves most in it."""
    for s in springs:
        if "carriage" not in s.extra:
            continue
        rel = mode[s.j][:3] - mode[s.i][:3]
        size = float(np.linalg.norm(rel))
        if size > 0.5 * float(np.abs(mode[:, :3]).max()) and abs(float(rel @ np.asarray(s.rows[0]))) > 0.99 * size:
            plate = s.term.split(" on ")[0]
            return (f"{plate} slides along its rails", f"declare its drive (mech.BallScrewPair with its nut screwed "
                                                       f"to {plate} and its fixed support to the rails' part)")
    peak, what = 0.0, "the loop"
    for term in loop.terms.values():
        ends = [n for b in term.beams for n in (loop.frame.beams[b].i, loop.frame.beams[b].j)]
        if term.plate is not None:  # R3: a superelement's nodes
            ends += list(term.plate.super.nodes)
        for n in ends:
            amp = float(np.linalg.norm(mode[n][:3]))
            if amp > peak:
                peak, what = amp, term.key
    return f"{what} moves", None


def _free_words(loop: Loop, mode, springs=()) -> str:
    """A mechanism's words: a guided part sliding along its rails with nothing driving it (spec §4 "Errors"), else
    the term that moves most in it (`_motion`)."""
    what, fix = _motion(loop, mode, springs)
    return f"{what} with nothing holding it: {fix}" if fix else f"a mechanism: {what} freely"


# --- the check --------------------------------------------------------------------------------------------------------


def measure_stiffness_ok(node, decl, profile, declared=()):
    """`decl` (a `StiffnessOk`, or a `TipOk`) on `node`'s placed children: the loop, its solves and the verdict
    (`stiffness_report` words it). R3 (spec §5): a measurement's fit by the check's end (`PointEnd.calibrate`: a
    tip's `measured=` dials, `kits.cnc.kernel.tip_calibrate`), its direction solved and read on its own loop, the
    joints on the fit's interval; one it can't take fails the check with its code."""
    from aicad.kernel.measure import check_result

    got = loop_readings(node, decl, profile, declared)
    if isinstance(got, LoopRefused):
        return check_result(node, decl, FAIL, got.message, code=got.code, inputs=got.inputs)
    loop, calibrated, readings = got
    from aicad.kits.structure.kernel.stiffness_report import report

    return report(node, decl, loop, readings, profile, calibrated=calibrated)


@dataclass(frozen=True)
class LoopRefused:
    """Why a stiffness loop can't be read (`loop_readings`): the check's failing words, its code and its record."""

    message: str
    code: str
    inputs: tuple = ()


def loop_readings(node, decl, profile, declared=()):
    """`decl`'s (a `StiffnessOk` or `TipOk`) loop on `node` (the checking node's flat view), solved: `(loop,
    calibrated, readings)` as `measure_stiffness_ok` reads them, `calibrated` each dialled direction's `(loop, Fit)`;
    else `LoopRefused` (a loop it can't build, a measurement it can't fit). The verdict's and the first mode's
    (`stiffness_report.first_modes`) one route."""
    try:
        loop = build_loop(node, decl, profile, declared)
    except LoopError as err:
        return LoopRefused(err.message, err.code)
    calibrated, refused = end_of(decl).calibrate(node, loop, decl)
    if refused is not None:
        return LoopRefused(refused[0], refused[1], tuple(loop.inputs))
    if not calibrated:
        readings = solve_loop(node, loop, decl)
    else:  # each direction solved once: the uncalibrated on the loop, a calibrated one on its own (read back as c)
        rest = [c for c in range(len(decl.loads)) if c not in calibrated]
        runs = [(loop, rest)] if rest else []
        runs += [(own, [c]) for c, (own, _) in calibrated.items()]
        readings = []
        for on, which in runs:
            for r in solve_loop(node, on, dataclasses.replace(decl, loads=tuple(decl.loads[c] for c in which))):
                r.direction = which[r.direction]
                readings.append(r)
    return loop, calibrated, readings


def settled(x: float) -> float:
    """`x` to `SETTLED` significant digits: a ranking key that float noise never reorders (a solve's last digits move
    with the platform's BLAS: 1e-7 relative between two hosts on the same build), so mirror-image poses, terms and
    joints that tie (a gantry's two sides) rank the same on every machine, their ties then put in a stated order."""
    return float(f"{x:.{SETTLED}g}") if math.isfinite(x) else x


SETTLED = 6


TIED = 1e-5  # relative: poses whose motions are this close to the largest are tied (`band_of`)


def band_of(readings: list, direction: int, end: str) -> tuple[float, int] | None:
    """The worst (largest) tip motion along `direction` at `end` over the poses, and the pose (of poses within
    `TIED` of the largest, the first: a gantry's mirror poses read the same on every machine); None when any pose is
    a mechanism there (`free_at` names it): a mechanism pose is never dropped from the band (a loop
    free at some poses was judged on the others, and its soft end could pass). A band, not `settled` digits: two
    poses 3e-6 apart straddle a rounding boundary or not as the platform's last digits fall, and the report then
    named one pose on one machine and its mirror on another."""
    got = [(r.delta, r.pose) for r in readings if r.direction == direction and r.end == end]
    if not got or free_at(readings, direction, end) is not None:
        return None
    top = max(d for d, _ in got)
    if not math.isfinite(top):
        return max(got, key=lambda dp: (dp[0], -dp[1]))
    return min(((d, p) for d, p in got if d >= top - TIED * abs(top)), key=lambda dp: dp[1])


def free_at(readings: list, direction: int, end: str) -> TipReading | None:
    """The first pose's reading along `direction` at `end` that is a mechanism, or None."""
    return next((r for r in readings if r.direction == direction and r.end == end and r.free), None)


def run_stiffness_ok(node, decl, call):
    """`stiffness_ok`'s and `tip_ok`'s measurer (`aicad.checks.Measured`): the point's and the ground's parts named,
    the slides exported (A1), then measured on the checking node's flat view."""
    from aicad.kernel.measure import named_child, check_exported
    from aicad.kernel.units import view

    named_child(node, decl.point.owner, decl)
    named_child(node, decl.ground, decl)
    for slide in decl.slides:
        check_exported(node, slide, decl)
    return measure_stiffness_ok(view(node), decl, call.profile, call.declared)
