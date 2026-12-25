"""A stiffness check's report (`structure.stiffness_ok`, `cnc.tip_ok`; R2 spec §4 "What it reports", "The verdict"):
per load direction, at its worst pose, in ISO 230-1's terms: the direct compliance as a band with its centre, the
cross compliance, the target with its inputs (beside the reference figures, where the check's `Voice` has them: a
tip's routers); the terms ranked by their share of the work at the centre (the top five printed, every one in the
record); what is omitted, each with its break-even; play, apart; the kinds counted; the outer bounds; the accuracy
line, printed, not multiplied in (R3 spec §5: a direction a dial calibrated, `tip_ok(measured=)`, reads its joints on
the fit's interval and the calibration's line in its place, `kits.cnc.kernel.tip_calibrate`); the first mode as a band (R3 spec
§3: the lumped model's own between Dunkerley's and Rayleigh's bounds, `structure.modes`). The verdict: "fails even at
the stiff end" fails; "passes even at the soft end" passes; "straddles" passes with `stiffness-straddles`, naming the
smallest set of terms whose stiff ends settle it (the rest at their soft ends, at every pose), each with its fix and
its test, or that no set of up to three does and the test that would (a dial at the point). Each term's own swing is
its band in the ranking (all the others at the same end). The words are the check's `Voice`; what its end adds (a
tip's cutter fix and peak, its nose's break-even) its end's (`PointEnd`).

Warnings: `stiffness-straddles`, `play-exceeds` (play alone over the allowance), `low-first-mode` (the lumped
mode under 30Hz), `decompresses` (a torqued face-to-face joint's moment over its decompression moment), `slips` (its
shear over μ·n·F_p, μ a placeholder), `preload-exceeded` (a block past 2.8·P0 of a stated preload). Working units N,
mm, N·mm."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.kits.structure.kernel.stiffness_measured import (
    LoopRefused, um_text, along_words, band_of, free_at, loop_readings, settled, solve_pose,
)
from aicad.kits.structure.kernel.stiffness_loops import end_of, solved
from aicad.kits.structure.stiffness import GENERIC
from aicad.strength import springs as sp
from aicad.kits.structure import stiffness_data as td
from aicad.strength.frame import IllConditioned
from aicad.kits.structure.joint_springs import SLIP_MU
from aicad.core.foretold import Foretold
from aicad.core.part_fields import optional

TOP = 5  # terms printed; the record carries all
# the warnings' order: the straddle first, the code a check warns with the first of them (`_warned`)
GUESSED = ("typical", "unverified", "placeholder", "bounded")  # the kinds of term a dial on the made machine tries
ORDER = ("stiffness-straddles", "decompresses", "slips", "preload-exceeded", "play-exceeds", "low-first-mode")


def n_um_short(n_mm: float) -> str:
    """A stiffness (N/mm) in N/µm, two figures past the point at most."""
    return f"{n_mm / 1000:.2g} N/µm"


def contributions(sol, c: int, f: float, beam_term: dict, springs: list, plates=()) -> dict:
    """Each term's part of the tip's motion along direction `c` (mm): 2E/F, its strain energy's share of the work
    (R3: each plate superelement's, `plates` its terms' keys in `frame.supers`' order, `Loop.plates`)."""
    out: dict = {}
    for b, e in enumerate(sol.beam_energy[c]):
        key = beam_term.get(b)
        if key is not None:
            out[key] = out.get(key, 0.0) + 2 * float(e) / f
    for s, e in zip(springs, sol.spring_energy[c]):
        out[s.term] = out.get(s.term, 0.0) + 2 * float(e) / f
    for key, e in zip(plates, sol.super_energy[c] if len(plates) else ()):
        out[key] = out.get(key, 0.0) + 2 * float(e) / f
    return out


def _along(node, decl, loop, sol, c: int, k: int) -> float:
    """The tip's motion along direction `c` relative to the work at pose `k` (mm), inf where `sol` doesn't read it."""
    if not solved(sol, c):
        return math.inf
    d = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
    return float(d @ placed_load(node, decl, c))


TERM_NOISE = 1e-9  # a term's share of the work under this is the solve's rounding: it ranks as 0 (tolerance)


def _ranked(parts: dict) -> list:
    """`parts` (each term's part of the tip's motion) largest first, by `settled` value, a part under `TERM_NOISE` of
    their whole as 0 (a term that carries nothing reads its solve's noise, 1e-14µm of 260µm, whose order differs
    between machines); ties in the loop's own order."""
    floor = TERM_NOISE * sum(abs(v) for v in parts.values())
    return sorted(parts.items(), key=lambda kv: -settled(kv[1] if abs(kv[1]) > floor else 0.0))


def _closing_order(closures: list) -> list:
    """`(preload, joint)` pairs, the largest preload first; preloads within 1e-6 of the largest of each other are
    tied (a near-zero preload carries the solve's noise of the largest, 1e-7 of it, so its own digits differ between
    machines), and tied joints (mirror ones) go by name, the later first, as an exact tie always read."""
    ranked = sorted(closures, key=lambda nt: -nt[0])
    tol = 1e-6 * max((abs(n) for n, _ in closures), default=0.0)
    out, group = [], []
    for nt in ranked:
        if group and group[-1][0] - nt[0] > tol:
            out += sorted(group, key=lambda g: g[1], reverse=True)
            group = []
        group.append(nt)
    return out + sorted(group, key=lambda g: g[1], reverse=True)


POOL = 6  # the terms that move the soft end most alone: pairs and threes are sought among them (aicad's choice)


def _settles(node, decl, loop, c: int, allowed: float, k: int, memo: dict) -> tuple:
    """`(terms, soft end mm, settled)`: the smallest set of uncertain terms whose stiff ends, the rest at their soft
    ends, hold direction `c` within `allowed` at every pose (the controller's decision: the fix that would
    settle a straddle, not the term that swings most). Every single term is tried, then pairs and threes of the
    `POOL` that lower the soft end most alone; with none, the three that do best (settled False). `memo` shares the
    solves between directions (one solve reads all three). A mixed configuration aicad refuses (`IllConditioned`; R2's
    `Undecided`, retired in R3, was one) gives `(None, the refusal, False)`: the verdict is decided already, so the
    check stands and its deciding line says it can't tell."""
    terms = [t.key for t in loop.terms.values() if t.uncertain]

    def at(group, pose):
        key = (frozenset(group), pose)
        if key not in memo:
            try:
                memo[key] = solve_pose(node, loop, decl, pose, lambda name: "stiff" if name in group else "soft")
            except IllConditioned as err:
                memo[key] = err
        if isinstance(memo[key], IllConditioned):
            raise memo[key]
        return _along(node, decl, loop, memo[key], c, pose)

    try:
        return _search(terms, at, allowed, k, len(loop.poses))
    except IllConditioned as err:
        return None, err, False


def _search(terms: list, at, allowed: float, k: int, poses: int) -> tuple:
    """`_settles`' search over `terms`, `at(group, pose)` the tip's motion with `group` at its stiff ends."""
    from itertools import combinations

    def worst(group):
        return max(at(group, p) for p in range(poses))

    alone = sorted(terms, key=lambda t: settled(at((t,), k)))  # mirror terms' ties in their own order (`settled`)
    tried: list = []
    for size in (1, 2, 3):
        tried = sorted(combinations(terms if size == 1 else alone[:POOL], size), key=lambda g: settled(at(g, k)))
        for group in tried:
            if at(group, k) > allowed:  # sorted: the rest move more at this pose too
                break
            soft = worst(group)
            if soft <= allowed:
                return group, soft, True
    best = tried[0] if tried else ()
    return best, worst(best) if best else math.inf, False


def _fix(node, decl, loop, key) -> tuple[str, str]:
    """`(fix, test)` for a term: its kind's (`Voice.fixes`), or the check's end's own (a tip's cutter read from the
    cutter fitted and its cut, `tip_tool.ToolEnd.fix`)."""
    return end_of(decl).fix(node, decl, loop, key)


def _decides(settle: tuple, allowed: float, loop, node=None, decl=None) -> str:
    """A straddle's line: the set that settles it (`_settles`) with each term's fix and test, or that none of up to
    three does and the test that would (the loop itself). Each term's own swing is its band in the ranking."""
    group, soft, settled = settle
    voice = decl.voice if decl is not None else GENERIC
    if group is None:  # a mixed configuration's solve aicad can't tell (`_settles`; `soft` the refusal)
        return (f"  decides: can't tell which terms settle it ({soft.message}); test the loop itself, {voice.dial} "
                f"under a known load (it says where in its band {voice.whole} sits)")

    def fix(key):
        return _fix(node, decl, loop, key) if node is not None else \
            voice.fixes.get(loop.terms[key].cls if key in loop.terms else "member", voice.fixes["member"])

    names = " and ".join(group) if len(group) < 3 else f"{group[0]}, {group[1]} and {group[2]}"
    each = "; ".join(f"{key}: {fix(key)[0]}; test: {fix(key)[1]}" for key in group)
    if settled and len(group) == 1:
        line = (f"  decides: {group[0]} (at its stiff end it settles the straddle alone, the soft end then "
                f"{um_text(soft)}: {fix(group[0])[0]}; test: {fix(group[0])[1]})")
    elif settled:
        fewer = "no one of them alone does" if len(group) == 2 else \
            f"no single term does, nor a pair of the {POOL} that move it most"
        line = (f"  decides: {names} together (at their stiff ends they settle the straddle, the soft end then "
                f"{um_text(soft)}; {fewer}): {each}")
    else:
        still = um_text(soft) if soft < math.inf else "a mechanism"
        line = (f"  decides: no set of up to three settles it (no single term, nor a pair or three of the {POOL} that "
                f"move it most): "
                f"with {names or 'every term'} at their stiff ends the soft end is still {still}, over the "
                f"{um_text(allowed)} allowed; test the loop itself, {voice.dial} under a known load (it says where in "
                f"its band {voice.whole} sits)" + (f"; {each}" if each else ""))
    return line


def placed_load(node, decl, c: int) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    return np.asarray(placed_direction(node, decl.loads[c][1]), float)


def _mass_points(node, decl, loop, profile, k: int) -> list:
    """The first mode's masses at pose `k` (spec §3): every part on the loop but the work, and every part a slide
    carries off it (a dangling drag chain, a motor: R2's), each a `modes.MassPoint` at its centre where it stands at
    the pose with its own rotary inertia (the kernel's mass properties), carried rigidly from its own frame nodes: all
    of them, an RBE3-style mean (a plate superelement's attach nodes, a sliced member's along its length), so no one
    node's rotation swings it on a long arm (a plate's mass at its nearest attach node read X's Rayleigh
    38.3 to 56.9Hz). A part with no node of its own rides the nearest node of any (R2's). The mean is a deviation
    from the spec's "nearest node of its own", kept as the conservative reading: on the router it reads the mode lower
    than the nearest node does (R3 Task 7's probe: X 20.1 against 21.3Hz with the machine hung from its work)."""
    from aicad.kernel.mass import mass_inertia
    from aicad.kits.structure.kernel.stiffness_loops import _moves, _shift
    from aicad.kits.structure.modes import MassPoint

    names = list(node.children)
    carried, vectors = _moves(node, names, decl)
    on = set(loop.units) - {loop.work_unit}
    parts = [name for name in names if name in on or (carried[name] and name != loop.work_unit)]
    pose = loop.poses[k][1]
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    own: dict = {}
    for n, unit in loop.owner.items():
        own.setdefault(unit, []).append(n)
    out = []
    for name in parts:
        if name not in loop.masses:
            grams, centre, inertia = mass_inertia([node.children[name]], profile)
            loop.masses[name] = (grams / 1000, centre, None if inertia is None else np.asarray(inertia) / 1000)
        kg, centre, inertia = loop.masses[name]
        if centre is None or kg <= 0:
            continue
        where = np.asarray(centre, float) + _shift(name, pose, carried, vectors)
        held = sorted(own.get(name, ())) or \
            [min(range(len(nodes)), key=lambda i: float(np.linalg.norm(nodes[i] - where)))]
        out.append(MassPoint(name, kg, tuple(where), tuple(map(tuple, inertia)), tuple(held),
                             tuple(tuple(nodes[n]) for n in held)))
    return out


def _carried(masses: list, U: np.ndarray) -> np.ndarray:
    """The mass points' six motions (6m, L) under `L` solutions `U` (L, n, 6): `modes.carry`'s T·u, node by node."""
    from aicad.kits.structure.modes import _rigid

    out = np.zeros((6 * len(masses), U.shape[0]))
    for i, mp in enumerate(masses):
        w = 1.0 / len(mp.nodes)
        for n, place in zip(mp.nodes, mp.places):
            out[6 * i:6 * i + 6] += w * (_rigid(np.subtract(mp.centre, place)) @ U[:, n, :].T)
    return out


def _unit_loads(masses: list) -> list:
    """A unit load at each mass point's six dofs, on its nodes: Tᵀ·e (a force f at arm r from a node: f and r × f)."""
    from aicad.kits.structure.modes import _rigid

    loads = []
    for mp in masses:
        w = 1.0 / len(mp.nodes)
        for d in range(6):
            load: dict = {}
            for n, place in zip(mp.nodes, mp.places):
                load[n] = load.get(n, np.zeros(6)) + w * _rigid(np.subtract(mp.centre, place))[d]
            loads.append(load)
    return loads


def _ground(node, decl, loop, k: int) -> tuple[list, str]:
    """`(nodes, words)`: where the bench holds the machine for its first mode. Each standing
    `aicad.parts.Foot` (on the lowest plane, `feet_ok`'s: `kernel.feet.STAND_TOL`) is followed through the connection
    graph, across parts off the loop that no slide carries, to the stationary loop parts it carries (the root: the
    router's base); each is held at its own frame node nearest the foot's top. None with no foot (the machine then
    hangs from the work alone, and the words say so). The static loop never reads this: it is the mode's alone."""
    from aicad.kernel.access import feet_below
    from aicad.kernel.connections import graph
    from aicad.kernel.faces import bounds
    from aicad.kits.structure.kernel.feet_measured import STAND_TOL
    from aicad.kits.structure.kernel.stiffness_loops import _moves, _unit

    voice = decl.voice
    every = feet_below(node)
    if not every:
        return [], f"{voice.ground} alone (no aicad.parts.Foot under {voice.whole})"
    z0 = min(bounds(f.shape)[2] for f in every)
    feet = [f for f in every if bounds(f.shape)[2] <= z0 + STAND_TOL]
    names = list(node.children)
    carried, _ = _moves(node, names, decl)
    on = set(loop.units)
    g = graph(node)
    own: dict = {}
    for n, unit in loop.owner.items():
        own.setdefault(unit, []).append(n)
    fixed = set(loop.fixed)
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    held, roots = set(), set()
    for f in feet:
        x0, y0, _, x1, y1, z1 = bounds(f.shape)
        top = np.array([(x0 + x1) / 2, (y0 + y1) / 2, z1])
        start = _unit(node, f.part, voice.check)
        seen, queue, reached = {start}, [start], set()
        while queue:
            a = queue.pop()
            for b in names:
                if b in seen or carried.get(b) or not g.link(a, b):
                    continue
                seen.add(b)
                if b in on:
                    reached.add(b)
                else:
                    queue.append(b)
        for root in reached:
            mine = [n for n in own.get(root, ()) if n not in fixed]
            if mine:
                held.add(min(mine, key=lambda i: float(np.linalg.norm(nodes[i] - top))))
                roots.add(root)
    if not held:
        return [], f"{voice.ground} alone (its feet carry no stationary part of the loop)"
    return sorted(held), (f"{voice.ground}, and {', '.join(sorted(roots))} at {len(held)} node{'s' if len(held) > 1 else ''} "
                          f"by its {len(feet)} feet")


def _first_mode(node, decl, loop, c: int, f: float, profile, k: int, memo: dict):
    """The first mode at pose `k` as a band (spec §3, `modes.band`): the lumped model's own, Dunkerley's lower bound
    and Rayleigh's quotient on direction `c`'s static shape, all on one stiffness (`tip.mode_solve`) and one mass
    model (`_mass_points`), so their order holds by construction; `memo` shares a pose's unit-load solve between the
    directions. The machine is held where the bench holds it (`_ground`: the work, and the root at its feet), by
    unit loads at the held nodes' dofs in the same solve and the Schur complement (`modes.held`): no second reduction.
    `(kind, what)`: ("band", `Modes`); ("zero", words) where a unit load drives a free motion (a mass on a part
    nothing holds that way: a mode at 0Hz); ("unknown", why) where the mode's own solve can't read direction `c` or
    its bounds come out of order; None with no mass. `IllConditioned` where aicad can't read the solve."""
    from aicad.kits.structure.kernel.stiffness_measured import _free_words, mode_solve
    from aicad.kits.structure import modes

    if k not in memo:
        masses = _mass_points(node, decl, loop, profile, k)
        if not masses:
            memo[k] = None
        else:
            dirs = [placed_load(node, decl, cc) for cc in range(len(decl.loads))]
            shapes = [{loop.tip: np.r_[ff * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-ff * d, 0, 0, 0]}
                      for d, (_, _, ff) in zip(dirs, decl.loads)]
            ground, words = _ground(node, decl, loop, k)
            holds = [{n: np.eye(6)[d]} for n in ground for d in range(6)]
            sol = mode_solve(node, loop, decl, k, shapes + _unit_loads(masses) + holds)
            memo[k] = (masses, sol, len(shapes), ground, words)
    if memo[k] is None:
        return None
    masses, sol, first, ground, words = memo[k]
    last = first + 6 * len(masses)
    free = next((m for m in sol.modes[first:last] if m is not None), None) if sol.modes else None
    if free is not None:
        return "zero", _free_words(loop, free, loop.springs[k])
    free = next((m for m in sol.modes[last:] if m is not None), None) if sol.modes else None
    if free is not None:  # a held node free on the loop: the hold would fix a mechanism the mode can't then read
        return "unknown", f"a node its feet hold is free on the loop ({_free_words(loop, free, loop.springs[k])})"
    if not solved(sol, c):
        why = _free_words(loop, sol.modes[c], loop.springs[k]) if sol.modes and sol.modes[c] is not None else \
            "a near-mechanism: only rounding holds its shape"
        return "unknown", f"its shape on the mode's stiffness (every term at its centre) is {why}"
    U = np.stack(sol.u)  # (L, n, 6)
    Q = _carried(masses, U)  # the masses' motions under every load
    H = U[:, ground, :].reshape(len(sol.u), -1).T  # the held dofs' motions under every load
    u = sol.u[c]
    work = f * float((u[loop.tip][:3] - u[loop.work_nodes[k]][:3]) @ placed_load(node, decl, c))
    F, work, q = modes.held(Q[:, first:last], Q[:, last:], H[:, last:], work, Q[:, c], H[:, c])
    try:
        return "band", modes.band(F, modes.mass_matrix(masses), work, q)
    except ArithmeticError as err:
        return "unknown", str(err)


def _breakeven(loop, node, decl, c: int, f: float, margin: float, holds: str) -> list:
    """Each omitted spring's break-even: the stiffness it needs for the verdict to hold (`holds`: "passes" its soft
    end, "the stiff end holds" a straddle's), from the margin left (mm)."""
    out = []
    d = placed_load(node, decl, c)
    end = end_of(decl)
    for what, why in loop.omitted:
        words = end.breakeven(loop, what, why, d, f, margin, holds)
        if words is not None:
            out.append(words)
    for dr in loop.drives:
        if getattr(dr, "holding_given", False):
            continue
        axis = np.asarray(loop.drive_axes[dr.screw])
        if abs(float(axis @ d)) < 0.5 or margin <= 0:
            continue
        lead = dr.train.lead
        need = f / margin / (2 * math.pi / lead) ** 2 / 1000  # N·m/rad
        out.append(f"{dr.screw}'s motor's holding stiffness ({holds} only if it is over {need:.3g}N·m/rad: "
                   f"Nema(..., holding=))")
    return out


def play_along(loop, node, decl, c: int) -> tuple[float, list]:
    """Play along direction `c`, apart (mm): each drive's nut's along its axis, each guide group's across its rails."""
    d = placed_load(node, decl, c)
    total, words = 0.0, []
    for dr in loop.drives:
        axis = np.asarray(loop.drive_axes[dr.screw])
        share = abs(float(axis @ d))
        if share > 0.01:
            most = dr.train.play
            play = most.value * share
            total += play
            words.append(f"{dr.screw}'s nut ≤ {um_text(play)} ({most.source.title if hasattr(most, 'source') else 'its catalogue'})")
    for key, (preload, rows) in loop.guide_rows.items():
        across = math.sqrt(max(0.0, 1 - float(np.asarray(rows[0]) @ d) ** 2))
        clearance = td.GUIDE_PLAY.get(preload, 0.0) * across
        if clearance > 0:
            total += clearance
            words.append(f"{key} ≤ {um_text(clearance)} (Hiwin {preload}'s clearance)")
    return total, words


def _free(loop, readings, c: int, end: str) -> str:
    """A band end that is a mechanism at some pose: "a mechanism at <the pose>" (never dropped)."""
    got = free_at(readings, c, end)
    return f"a mechanism at {loop.poses[got.pose][0]}" if got is not None else "a mechanism"


def report(node, decl, loop, readings, profile, calibrated=None):
    """The check's result (the module's docstring). R3 (spec §5): `calibrated` a direction's `(loop, Fit)` where a
    dial calibrated it (`kits.cnc.kernel.tip_calibrate`): that direction reads that loop (its joints on the fit's interval) and
    its calibration's line in the accuracy line's place; `readings` hold each direction's own."""
    from aicad.kernel.measure import check_result

    target, voice, end = decl.target, decl.voice, end_of(decl)
    stated = (f"{decl.within} at {decl.force:.3g}N, stated" if decl.within is not None else
              f"{decl.k.value / 1000:.3g} N/µm, stated")
    blocks, warns, fails, inputs = [], [], [], list(loop.inputs)
    verdicts, foretells = [], []
    base, calibrated = loop, calibrated or {}
    zero: list = []  # a 0Hz mode's words (a mass on a part nothing holds), each direction's: one warning says them
    low: list = []  # the lumped first modes under the flag, at each direction's worst pose: one warning says them
    # by loop (R3: a calibrated direction reads its own): the first mode's unit-load solve by pose (the directions at
    # one worst pose share it), and the deciding sets' solves, by (terms at their stiff ends, pose)
    modes_memos: dict = {}
    memos: dict = {}
    for c, (label, _, f) in enumerate(decl.loads):
        loop, fit = calibrated.get(c, (base, None))
        modes_memo, memo = modes_memos.setdefault(id(loop), {}), memos.setdefault(id(loop), {})
        beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
        plates = [key for key, _ in loop.plates]
        way = along_words(label)
        allowed = f / target
        stiff, soft = band_of(readings, c, "stiff"), band_of(readings, c, "soft")
        centre = band_of(readings, c, "centre")
        if stiff is None:  # a mechanism at any pose's stiff end: the loop does not hold there
            free = free_at(readings, c, "stiff")
            return check_result(node, decl, FAIL, f"{voice.check} {way} at {loop.poses[free.pose][0]}: {free.free}",
                           code="bad-load", inputs=inputs)
        if not stiff[0] > 0:  # no term gives: a band from zero has no stiffness to read (the review's 2)
            return check_result(node, decl, FAIL, f"{voice.check} {way}: nothing on the loop between {voice.point} and "
                           f"{voice.ground} gives: it reads rigid ({'; '.join(loop.rigid) or 'every link a tie'}), "
                           f"which no part is: check a point whose loop has a part that bends (a member aicad slices, "
                           f"a plate, a joint with its band), or price the block's give elsewhere",
                           code="bad-load", inputs=inputs)
        k = (soft or centre or stiff)[1]
        pose = loop.poses[k][0]
        springs = loop.springs[k]
        # each direction on its own: another's mechanism at this pose and end never blanks this one's
        mid = solve_pose(node, loop, decl, k)
        lo_sol = solve_pose(node, loop, decl, k, lambda key: "stiff")
        hi_sol = solve_pose(node, loop, decl, k, lambda key: "soft")
        parts_mid = contributions(mid, c, f, beam_term, springs, plates) if solved(mid, c) else {}
        parts_lo = contributions(lo_sol, c, f, beam_term, springs, plates) if solved(lo_sol, c) else {}
        parts_hi = contributions(hi_sol, c, f, beam_term, springs, plates) if solved(hi_sol, c) else {}
        d_soft = soft[0] if soft is not None else math.inf
        verdict = ("fails even at the stiff end" if stiff[0] > allowed else
                   "passes even at the soft end" if d_soft <= allowed else "straddles")
        verdicts.append(verdict)
        foretells.append(_foretold(decl, loop, label, f, pose, allowed, stiff[0], centre, d_soft))
        u = mid.u[c][loop.tip][:3] - mid.u[c][loop.work_nodes[k]][:3] if solved(mid, c) else np.zeros(3)
        along = float(u @ placed_load(node, decl, c))
        cross = float(np.linalg.norm(u - along * placed_load(node, decl, c)))
        soft_words = um_text(d_soft) if d_soft < math.inf else _free(loop, readings, c, "soft")
        head = (f"{verdict}: {way} at {pose}: {f / d_soft / 1000 if d_soft else 0:.2g}–"
                f"{f / stiff[0] / 1000:.2g} N/µm ({um_text(stiff[0])}–{soft_words}"
                f" at {f:.3g}N{end.peak_words(node, decl, loop, c, f)}, centre "
                f"{um_text(centre[0]) if centre else _free(loop, readings, c, 'centre')}) against "
                f"{target / 1000:.2g} N/µm "
                f"({stated})")
        lines = [head]
        load_line = next((i.value for i in loop.inputs if i.name == "load"), None)
        if load_line:  # the loop at the load or the cut's mean, the cutter at its peak
            lines.append(f"  load: {load_line}")
        ranked = _ranked(parts_mid)
        total = sum(v for _, v in ranked) or 1.0
        for i, (key, v) in enumerate(ranked):
            term = loop.terms.get(key)
            words = term.model if term is not None else key
            # at a soft end that is a mechanism no term has a share to read (it read 0µm for every term)
            band = (f"{um_text(parts_lo.get(key, 0.0))}–"
                    f"{um_text(parts_hi.get(key, 0.0)) if solved(hi_sol, c) else 'a mechanism'}")
            kind = term.kind if term is not None else "derived"
            inputs.append(Input(f"{way}: {key}", f"{band}, {v / total:.0%} ({kind}): {words}", "derived"))
            if i < TOP:
                short = term.short if term is not None and term.short else words
                lines.append(f"  {i + 1}. {short} ({kind})  {band}  {v / total:.0%}")
        if cross > 0.1 * abs(along) and along:
            lines.append(f"  cross: {um_text(cross)} across it at the centre ({cross / abs(along):.0%})")
        margin = allowed - (stiff[0] if verdict == "straddles" else d_soft)
        holds = "the stiff end holds" if verdict == "straddles" else "passes"
        if verdict != "fails even at the stiff end":
            omitted = _breakeven(loop, node, decl, c, f, margin, holds)
            if omitted:
                lines.append("  omitted: " + "; ".join(omitted))
        play, play_words = play_along(loop, node, decl, c)
        if play_words:
            lines.append(f"  play, apart: {'; '.join(play_words)}")
        if play > allowed:
            warns.append(("play-exceeds", f"{way} play alone, {um_text(play)}, is over the {um_text(allowed)} "
                                          f"allowed: {voice.play_fix}"))
        if verdict == "straddles":  # the set that settles it (T7 I6)
            lines.append(_decides(_settles(node, decl, loop, c, allowed, k, memo), allowed, loop, node, decl))
            warns.append(("stiffness-straddles", f"{way} the band straddles {um_text(allowed)}"))
        elif verdict.startswith("fails"):
            top = ranked[0][0] if ranked else "the loop"
            fix = _fix(node, decl, loop, top)[0]
            held = [key for key, pm in loop.plates if pm.rigid and parts_lo.get(key, 0.0) > 0]
            fails.append(f"{way} even the stiff end moves {um_text(stiff[0])}, over {um_text(allowed)}: the top term "
                         f"is {top}: {fix}" + ("; its stiff end takes its plates rigid at their screw centres (a "
                                               "clamped washer may be stiffer)" if held else ""))
        rigid, pinned = band_of(readings, c, "rigid"), band_of(readings, c, "pinned")
        bounds = (f"outer bounds {n_um_short(f / pinned[0]) if pinned else _free(loop, readings, c, 'pinned')} (pinned) to "
                  f"{n_um_short(f / rigid[0]) if rigid else _free(loop, readings, c, 'rigid')} (rigid)")
        kinds: dict = {}
        for t in loop.terms.values():
            kinds[t.kind] = kinds.get(t.kind, 0) + 1
        kinds["omitted"] = len(loop.omitted)
        counted = ", ".join(f"{n} {kind}" for kind in sp.KINDS for n in [kinds.get(kind, 0)] if n)
        lines.append(f"  terms: {counted}; {bounds}")
        lines.append(f"  {voice.accuracy}" if fit is None else f"  {fit.line(loop, decl)}")
        if fit is not None:
            hi = "unbounded" if fit.hi == math.inf else f"{fit.hi:.6g}"
            inputs.append(Input(f"{way}: calibration", f"joints ×{fit.s:.6g} ({fit.lo:.6g} to {hi}), the shares' "
                                f"first-order estimate ×{fit.estimate:.6g}, {fit.solves} solves", "derived",
                                f"the joint terms' stiffness factor fitted to the dial ({voice.check} measured=)"))
        if voice.reference:
            lines.append(f"  reference: {voice.reference}")
        if solved(mid, c):
            try:  # the first mode's own stiffness: a configuration the verdict did not solve
                got = _first_mode(node, decl, loop, c, f, profile, k, modes_memo)
            except IllConditioned as err:
                got = None
                lines.append(f"  first mode {way}: can't tell ({err.message})")
            if got is not None and got[0] == "zero":
                lines.append(f"  first mode 0Hz: a mass on a part nothing holds that way ({got[1]})")
                zero.append(got[1])
            elif got is not None and got[0] == "unknown":
                lines.append(f"  first mode {way}: can't tell ({got[1]})")
            elif got is not None:
                band = got[1]
                lines.append(f"  first mode {band.lumped:.3g}Hz (lumped; Dunkerley {band.dunkerley:.3g} ≤ f ≤ "
                             f"Rayleigh {band.rayleigh:.3g})")
                if band.lumped < td.FIRST_MODE_FLAG:
                    low.append(band.lumped)
            _joints(mid, springs, c, label, warns, lines, voice.point)
            _guides(mid, springs, node, c, label, warns, voice.point)
        blocks.append("\n".join(lines))
        inputs.append(Input(f"{way}", head, "derived"))
    grounds = [m[4] for memo_ in modes_memos.values() for m in memo_.values() if m is not None]
    if grounds:  # the record says where the first mode's machine is held (the bench's root)
        inputs.append(Input("first mode's ground", grounds[0], "derived",
                            f"where the bench holds {voice.whole}: its standing feet followed to the loop's stationary "
                            "parts, each held at its node nearest a foot"))
    if zero:
        warns.append(("low-first-mode", f"the first mode is 0Hz: a mass on a part nothing holds that way "
                                        f"({'; '.join(dict.fromkeys(zero))}): hold it, or take it off the loop"))
    elif low:
        hz = (f"{min(low):.3g}Hz" if f"{min(low):.3g}" == f"{max(low):.3g}" else
              f"{min(low):.3g} to {max(low):.3g}Hz")
        warns.append(("low-first-mode", f"the first mode is {hz} (lumped, at each direction's worst pose), under "
                                        f"{td.FIRST_MODE_FLAG:g}Hz: stiffen the loop or lighten what moves; the model "
                                        f"leaves out {voice.mode_omits}, each of which lowers it"))
    message = f"{voice.check} " + "\n".join(blocks)
    code, said = _warned(warns, failed=bool(fails))
    if said:
        message += "\n" + "\n".join(f"  {text}" for text in said)
    if fails:
        return check_result(node, decl, FAIL, f"{voice.check} " + "; ".join(fails) + "\n" + message[len(voice.check) + 1:],
                       inputs=inputs)
    return check_result(node, decl, PASS, message, warns=code, inputs=inputs, foretells=foretells)


def _foretold(decl, loop, label: str, force: float, pose: str, allowed: float, stiff: float, centre, soft: float) -> Foretold:
    """What a dial reads on the made machine with `force` on the point: from the stiff end to the soft one (no end where a
    joint is free there)."""
    voice = decl.voice
    guessed = tuple(f"{t.key}: {t.short or t.model} ({t.kind})" for t in loop.terms.values() if t.kind in GUESSED)
    left_out = tuple(f"leaves out {what}: {why}" for what, why in loop.omitted)
    return Foretold(f"{decl.label} {along_words(label)}",
                    f"push {voice.point} {along_words(label)} with {force:.3g}N ({pose}), a dial standing on {voice.ground} "
                    f"against it", "mm", "loaded", None if centre is None else float(centre[0]), float(stiff),
                    None if soft == math.inf else float(soft), at_most=float(allowed), assumes=guessed + left_out)


def _warned(warns: list, failed: bool = False) -> tuple:
    """`(code, lines)`: the code the check warns with (the first in `ORDER`) and every warning's line but the
    straddle's (its head says it), each one under another code marked "(also <code>: allow('<first>', ...) covers it
    with this check)", so none is covered unsaid (T7 I5, W2's `clip_checks._warned`: a check warns with one code, and
    an allow written for the straddle would cover a later `decompresses` silently); on a failed check, which no allow
    covers, each marked with its own code."""
    codes = sorted(dict.fromkeys(code for code, _ in warns), key=ORDER.index)
    first = None if failed or not codes else codes[0]
    lines = []
    for code, text in warns:
        if code == "stiffness-straddles":
            continue
        line = (text if code == first else f"{text} ({code})" if failed else
                f"{text} (also {code}: allow('{first}', ...) covers it with this check)")
        lines.append(line)
    return first, list(dict.fromkeys(lines))


def _joints(sol, springs: list, c: int, label: str, warns: list, lines: list, point: str = "the point") -> None:
    """Each torqued face-to-face joint against its decompression moment (`decompresses`) and its slip capacity
    (`slips`); an untorqued one's closure break-even."""
    closures = []
    for s, force in zip(springs, sol.spring_forces[c]):
        reading = s.extra.get("reading")
        if not s.joint or reading is None:
            continue
        m_u, m_v = abs(float(force[4])), abs(float(force[5]))
        shear = float(np.hypot(force[1], force[2]))
        if reading.m_dec is not None:
            opening = reading.opening(m_u, m_v)  # a corner opens past 1 (T7 I4: each axis alone let a
            # joint pass at up to twice the combined moment)
            if opening > 1:
                warns.append(("decompresses", f"{s.term} ({label}, at the worst pose for {point}): "
                                              f"M_u/M_dec,u + M_v/M_dec,v = {opening:.3g}, over 1 ({m_u / 1000:.3g} "
                                              f"and {m_v / 1000:.3g}N·m against {reading.m_dec[0] / 1000:.3g} and "
                                              f"{reading.m_dec[1] / 1000:.3g}N·m): a higher torque, more screws, or a "
                                              f"wider contact"))
            if shear > reading.slip:
                warns.append(("slips", f"{s.term} ({label}, at the worst pose for {point}): {shear:.3g}N across it "
                                       f"over μ·n·F_p {reading.slip:.3g}N (μ {SLIP_MU.value:g}, a placeholder): a "
                                       f"higher torque, more screws, or a pin"))
        else:
            need = reading.closure(m_u, m_v)
            if need > 1e-6:
                closures.append((need, s.term))
    if closures:
        # a joint needing under 1e-4 of the loop's largest closure is the solve's residue, not a load path: it read
        # 0.000414N, 0.000412N and 0.000573N on three machines (the weak router's y.bed-base)
        floor = 1e-4 * max(n for n, _ in closures)
        closures = _closing_order([(n, t) for n, t in closures if n >= floor])
        lines.append(f"  stays closed: {'; '.join(f'{t} with ≥ {n:.3g}N a screw' for n, t in closures[:3])}"
                     f"{'; ...' if len(closures) > 3 else ''}: screw_fits(..., torque=)")


def _guides(sol, springs: list, node, c: int, label: str, warns: list, point: str = "the point") -> None:
    """`preload-exceeded`: a block whose load across its rail passes 2.8·P0 of its stated preload (THK)."""
    for s, force in zip(springs, sol.spring_forces[c]):
        if "carriage" not in s.extra:
            continue
        part = node.children[s.extra["carriage"]].part
        preload = optional(part, "preload")
        across = float(abs(force[1]) + abs(force[2]))
        if sp.preload_exceeded(part.spec, preload, across):
            warns.append(("preload-exceeded", f"{s.extra['carriage']} ({label}, at the worst pose for {point}): "
                                              f"{across:.3g}N across its rail, {sp.preload_words(part.spec, preload)}"))


@dataclass(frozen=True)
class DirectionMode:
    """One load direction's first mode as the report's line reads it (`first_modes`): `way` ("along x"), the worst
    `pose`'s label, `kind` "band" (`band` the `modes.Modes`), "zero" (a mass nothing holds that way: 0Hz) or
    "unknown" (`words` why), and the `ground` words (where the bench holds the machine)."""

    way: str
    pose: str
    kind: str
    band: object = None
    words: str = ""
    ground: str = ""


def first_modes(node, decl, profile, declared=()):
    """The first mode of `decl`'s loop (a `StiffnessOk` or a `TipOk`) on `node` (the checking node's flat view), per
    load direction at that direction's worst pose, exactly as `report` prints its "first mode" lines (the same
    loop, readings, pose and `_first_mode`): a list of `DirectionMode`, a direction with no line left out (its static
    shape unread); `LoopRefused` where the check would fail before its modes (no loop, a mechanism at the stiff end,
    nothing that gives). A public query for an analysis kit (the vibration kit's `f1[structure]`)."""
    got = loop_readings(node, decl, profile, declared)
    if isinstance(got, LoopRefused):
        return got
    base, calibrated, readings = got
    out, memos = [], {}
    for c, (label, _, f) in enumerate(decl.loads):
        loop = calibrated.get(c, (base, None))[0]
        memo = memos.setdefault(id(loop), {})
        stiff = band_of(readings, c, "stiff")
        if stiff is None:
            free = free_at(readings, c, "stiff")
            return LoopRefused(f"{along_words(label)} at {loop.poses[free.pose][0]}: {free.free}", "bad-load")
        if not stiff[0] > 0:
            return LoopRefused(f"{along_words(label)}: nothing on the loop gives (it reads rigid)", "bad-load")
        k = (band_of(readings, c, "soft") or band_of(readings, c, "centre") or stiff)[1]
        if not solved(solve_pose(node, loop, decl, k), c):
            continue
        way, pose = along_words(label), loop.poses[k][0]
        try:
            mode = _first_mode(node, decl, loop, c, f, profile, k, memo)
        except IllConditioned as err:
            out.append(DirectionMode(way, pose, "unknown", words=err.message))
            continue
        if mode is None:
            continue
        ground = memo[k][4] if memo.get(k) is not None else ""
        if mode[0] == "band":
            out.append(DirectionMode(way, pose, "band", mode[1], ground=ground))
        else:
            out.append(DirectionMode(way, pose, mode[0], words=mode[1], ground=ground))
    return out
