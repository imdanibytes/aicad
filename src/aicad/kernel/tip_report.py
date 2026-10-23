"""`tip_ok`'s report (R2 spec §4 "What it reports", "The verdict"): per load direction, at its worst pose, in ISO
230-1's terms: the direct compliance as a band with its centre, the cross compliance, the target with its inputs
beside the reference classes; the terms ranked by their share of the work at the centre (the top five printed, every
one in the record); what is omitted, each with its break-even; play, apart; the kinds counted; the outer bounds; the
accuracy line, printed, not multiplied in; the first mode by Rayleigh's quotient (an upper bound). The verdict:
"fails even at the stiff end" fails; "passes even at the soft end" passes; "straddles" passes with
`stiffness-straddles`, naming the smallest set of terms whose stiff ends settle it (the rest at their soft ends, at
every pose), each with its fix and its test, or that no set of up to three does and the test that would (a dial at the
tip). Each term's own swing is its band in the ranking (all the others at the same end).

Warnings: `stiffness-straddles`, `play-exceeds` (play alone over the allowance), `low-first-mode` (even the upper
bound under 30Hz), `decompresses` (a torqued face-to-face joint's moment over its decompression moment), `slips` (its
shear over μ·n·F_p, μ a placeholder), `preload-exceeded` (a block past 2.8·P0 of a stated preload). Working units N,
mm, N·mm."""
import math

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.kernel.tip import _um, along_words, band_of, free_at, solve_pose, solved
from aicad.structure import springs as sp
from aicad.structure import tip_data as td
from aicad.structure.frame import IllConditioned
from aicad.structure.joint_springs import SLIP_MU

TOP = 5  # terms printed; the record carries all
# the warnings' order: the straddle first, the code a check warns with the first of them (`_warned`)
ORDER = ("stiffness-straddles", "decompresses", "slips", "preload-exceeded", "play-exceeds", "low-first-mode")


def _k(n_mm: float) -> str:
    """A stiffness (N/mm) in N/µm, two figures past the point at most."""
    return f"{n_mm / 1000:.2g} N/µm"


def _contributions(sol, c: int, f: float, beam_term: dict, springs: list, plates=()) -> dict:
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
    return float(d @ _dir(node, decl, c))


POOL = 6  # the terms that move the soft end most alone: pairs and threes are sought among them (aicad's choice)


def _settles(node, decl, loop, c: int, allowed: float, k: int, memo: dict) -> tuple:
    """`(terms, soft end mm, settled)`: the smallest set of uncertain terms whose stiff ends, the rest at their soft
    ends, hold direction `c` within `allowed` at every pose (T7 I6, the controller's decision: the fix that would
    settle a straddle, not the term that swings most). Every single term is tried, then pairs and threes of the
    `POOL` that lower the soft end most alone; with none, the three that do best (settled False). `memo` shares the
    solves between directions (one solve reads all three). A mixed configuration aicad refuses (`IllConditioned`; R2's
    `Undecided`, retired in R3, was one) gives `(None, the refusal, False)`: the verdict is decided already, so the
    check stands and its deciding line says it can't tell (fix-D-rereview m4)."""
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

    alone = sorted(terms, key=lambda t: at((t,), k))
    tried: list = []
    for size in (1, 2, 3):
        tried = sorted(combinations(terms if size == 1 else alone[:POOL], size), key=lambda g: at(g, k))
        for group in tried:
            if at(group, k) > allowed:  # sorted: the rest move more at this pose too
                break
            soft = worst(group)
            if soft <= allowed:
                return group, soft, True
    best = tried[0] if tried else ()
    return best, worst(best) if best else math.inf, False


def _fix(node, decl, loop, key) -> tuple[str, str]:
    """`(fix, test)` for a term: its kind's (`tip_data.FIXES`), a cutter's read from the cutter fitted and its cut
    (`tip_data.cutter_fix`, R2 fix H1, the final review's I3)."""
    cls = loop.terms[key].cls if key in loop.terms else "member"
    fix, test = td.FIXES.get(cls, td.FIXES["member"])
    part = node.children[key].part if cls == "cutter" and key in node.children else None
    if part is None or getattr(part, "spec", None) is None or not hasattr(part, "collet"):
        return fix, test
    from aicad.parts.tool_data import END_MILLS, stickout

    spec, out = part.spec, float(part.stickout.value)
    shorter = sorted(((e.name, float(stickout(e, part.collet).value)) for e in END_MILLS.values()
                      if abs(e.d.value - spec.d.value) < 1e-6 and part.collet.holds(e.shank) and e.name != spec.name),
                     key=lambda c: c[1])
    shorter = [c for c in shorter if c[1] < out - 1e-6]
    return td.cutter_fix(spec.name, spec.d.value, out, spec.flutes, shorter, getattr(decl, "teeth", None),
                         getattr(decl, "runout", None)), test


def _decides(settle: tuple, allowed: float, loop, node=None, decl=None) -> str:
    """A straddle's line: the set that settles it (`_settles`) with each term's fix and test, or that none of up to
    three does and the test that would (the loop itself). Each term's own swing is its band in the ranking."""
    group, soft, settled = settle
    if group is None:  # a mixed configuration's solve aicad can't tell (`_settles`; `soft` the refusal)
        return (f"  decides: can't tell which terms settle it ({soft.message}); test the loop itself, a dial at the tip "
                f"under a known load (it says where in its band the machine sits)")

    def fix(key):
        return _fix(node, decl, loop, key) if node is not None else \
            td.FIXES.get(loop.terms[key].cls if key in loop.terms else "member", td.FIXES["member"])

    names = " and ".join(group) if len(group) < 3 else f"{group[0]}, {group[1]} and {group[2]}"
    each = "; ".join(f"{key}: {fix(key)[0]}; test: {fix(key)[1]}" for key in group)
    if settled and len(group) == 1:
        line = (f"  decides: {group[0]} (at its stiff end it settles the straddle alone, the soft end then "
                f"{_um(soft)}: {fix(group[0])[0]}; test: {fix(group[0])[1]})")
    elif settled:
        fewer = "no one of them alone does" if len(group) == 2 else \
            f"no single term does, nor a pair of the {POOL} that move it most"
        line = (f"  decides: {names} together (at their stiff ends they settle the straddle, the soft end then "
                f"{_um(soft)}; {fewer}): {each}")
    else:
        still = _um(soft) if soft < math.inf else "a mechanism"
        line = (f"  decides: no set of up to three settles it (no single term, nor a pair or three of the {POOL} that "
                f"move it most): "
                f"with {names or 'every term'} at their stiff ends the soft end is still {still}, over the "
                f"{_um(allowed)} allowed; test the loop itself, a dial at the tip under a known load (it says where in "
                f"its band the machine sits)" + (f"; {each}" if each else ""))
    return line


def _dir(node, decl, c: int) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    return np.asarray(placed_direction(node, decl.loads[c][1]), float)


def _peak_words(node, decl, loop, c: int, f: float) -> str:
    """", the cutter at its cut's <N> peak" in a direction's head where the cutter is read above the load (R2 fix H1,
    the after-probe's stuck point #2: a light cut's peak, 20 to 26x its mean, decided aluminium and the head showed
    only the loop's 0.352N): its factor across the tool, or along it for a load along the tool; else ""."""
    if not loop.is_tool or not getattr(decl, "peak", ()):
        return ""
    along, across = decl.peak
    factor = along if abs(float(_dir(node, decl, c) @ np.asarray(loop.axis, float))) >= 0.5 else across
    return f", the cutter at its cut's {factor * f:.3g}N peak" if factor > 1 else ""


def _first_mode(node, decl, loop, sol, c: int, f: float, profile, k: int) -> float | None:
    """Rayleigh's quotient on the static shape under the moving parts' masses: each part a slide carries (`by=`'s or
    `at=`'s) at its centre where it stands at pose `k`, moving as the nearest frame node of its own (any node for a
    part off the loop) carried rigidly to it, u + θ × r, the nodes as they stand there (R2 fix D, T7 I3: lumped on
    the node nearest where it was built, the Z stage's parts sat 72 to 200mm from their nodes and Z read 25% high):
    ω² = F·u / Σm·u², an upper bound (Hz)."""
    from aicad.kernel.mass import mass_and_centre
    from aicad.kernel.tip import _moves, _shift

    names = list(node.children)
    carried, vectors = _moves(node, names, decl)
    moving = [name for name in names if carried[name]]
    if not moving:
        return None
    pose = loop.poses[k][1]
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    u = sol.u[c]
    num = f * float((u[loop.tip][:3] - u[loop.work_nodes[k]][:3]) @ _dir(node, decl, c))
    den = 0.0
    for name in moving:
        grams, centre = mass_and_centre([node.children[name]], profile)
        if centre is None or grams <= 0:
            continue
        where = np.asarray(centre, float) + _shift(name, pose, carried, vectors)
        own = [n for n, unit in loop.owner.items() if unit == name] or range(len(nodes))
        n = min(own, key=lambda i: float(np.linalg.norm(nodes[i] - where)))
        v = u[n][:3] + np.cross(u[n][3:], where - nodes[n])
        den += grams / 1000 * float(v @ v)
    if den <= 0 or num <= 0:
        return None
    return math.sqrt(1000 * num / den) / (2 * math.pi)


def _breakeven(loop, node, decl, c: int, f: float, margin: float, holds: str) -> list:
    """Each omitted spring's break-even: the stiffness it needs for the verdict to hold (`holds`: "passes" its soft
    end, "the stiff end holds" a straddle's), from the margin left (mm)."""
    out = []
    d = _dir(node, decl, c)
    for what, why in loop.omitted:
        if "nose" in what:
            across = math.sqrt(max(0.0, 1 - float(d @ loop.axis) ** 2))
            if across < 0.5:
                out.append(f"{what} (radial: it does not move the tip along the tool)")
            elif margin <= 0:
                out.append(f"{what} (no stiffness would: the rest already uses the allowance)")
            else:
                out.append(f"{what} ({holds} only if it is over {_k(f / margin)}: Spindle(..., stiffness=))")
        elif "work" in why:
            out.append(f"{what}: {why}")
    for dr in loop.drives:
        if getattr(dr, "holding_given", False):
            continue
        axis = np.asarray(loop.drive_axes[dr.screw])
        if abs(float(axis @ d)) < 0.5 or margin <= 0:
            continue
        lead = dr.pair.screw.lead.value
        need = f / margin / (2 * math.pi / lead) ** 2 / 1000  # N·m/rad
        out.append(f"{dr.screw}'s motor's holding stiffness ({holds} only if it is over {need:.3g}N·m/rad: "
                   f"Nema(..., holding=))")
    return out


def _play(loop, node, decl, c: int) -> tuple[float, list]:
    """Play along direction `c`, apart (mm): each drive's nut's along its axis, each guide group's across its rails."""
    d = _dir(node, decl, c)
    total, words = 0.0, []
    for dr in loop.drives:
        axis = np.asarray(loop.drive_axes[dr.screw])
        share = abs(float(axis @ d))
        if share > 0.01:
            play = dr.pair.screw.play.value * share
            total += play
            words.append(f"{dr.screw}'s nut ≤ {_um(play)} ({dr.pair.screw.play.source.title if hasattr(dr.pair.screw.play, 'source') else 'its catalogue'})")
    for key, (preload, rows) in loop.guide_rows.items():
        across = math.sqrt(max(0.0, 1 - float(np.asarray(rows[0]) @ d) ** 2))
        clearance = td.GUIDE_PLAY.get(preload, 0.0) * across
        if clearance > 0:
            total += clearance
            words.append(f"{key} ≤ {_um(clearance)} (Hiwin {preload}'s clearance)")
    return total, words


def _free(loop, readings, c: int, end: str) -> str:
    """A band end that is a mechanism at some pose: "a mechanism at <the pose>" (R2 fix batch A: never dropped)."""
    got = free_at(readings, c, end)
    return f"a mechanism at {loop.poses[got.pose][0]}" if got is not None else "a mechanism"


def report(node, decl, loop, readings, profile):
    """The check's result (the module's docstring)."""
    from aicad.kernel.measure import _result

    target = decl.target
    stated = (f"{decl.within} at {decl.force:.3g}N, stated" if decl.within is not None else
              f"{decl.k.value / 1000:.3g} N/µm, stated")
    blocks, warns, fails, inputs = [], [], [], list(loop.inputs)
    verdicts = []
    beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
    plates = [key for key, _ in loop.plates]
    memo: dict = {}  # the deciding sets' solves, by (terms at their stiff ends, pose): every direction reads each
    for c, (label, _, f) in enumerate(decl.loads):
        way = along_words(label)
        allowed = f / target
        stiff, soft = band_of(readings, c, "stiff"), band_of(readings, c, "soft")
        centre = band_of(readings, c, "centre")
        if stiff is None:  # a mechanism at any pose's stiff end: the loop does not hold there (R2 fix batch A)
            free = free_at(readings, c, "stiff")
            return _result(node, decl, FAIL, f"tip_ok {way} at {loop.poses[free.pose][0]}: {free.free}",
                           code="bad-load", inputs=inputs)
        k = (soft or centre or stiff)[1]
        pose = loop.poses[k][0]
        springs = loop.springs[k]
        # each direction on its own: another's mechanism at this pose and end never blanks this one's (R2 fix D)
        mid = solve_pose(node, loop, decl, k)
        lo_sol = solve_pose(node, loop, decl, k, lambda key: "stiff")
        hi_sol = solve_pose(node, loop, decl, k, lambda key: "soft")
        parts_mid = _contributions(mid, c, f, beam_term, springs, plates) if solved(mid, c) else {}
        parts_lo = _contributions(lo_sol, c, f, beam_term, springs, plates) if solved(lo_sol, c) else {}
        parts_hi = _contributions(hi_sol, c, f, beam_term, springs, plates) if solved(hi_sol, c) else {}
        d_soft = soft[0] if soft is not None else math.inf
        verdict = ("fails even at the stiff end" if stiff[0] > allowed else
                   "passes even at the soft end" if d_soft <= allowed else "straddles")
        verdicts.append(verdict)
        u = mid.u[c][loop.tip][:3] - mid.u[c][loop.work_nodes[k]][:3] if solved(mid, c) else np.zeros(3)
        along = float(u @ _dir(node, decl, c))
        cross = float(np.linalg.norm(u - along * _dir(node, decl, c)))
        soft_words = _um(d_soft) if d_soft < math.inf else _free(loop, readings, c, "soft")
        head = (f"{verdict}: {way} at {pose}: {f / d_soft / 1000 if d_soft else 0:.2g}–"
                f"{f / stiff[0] / 1000:.2g} N/µm ({_um(stiff[0])}–{soft_words}"
                f" at {f:.3g}N{_peak_words(node, decl, loop, c, f)}, centre "
                f"{_um(centre[0]) if centre else _free(loop, readings, c, 'centre')}) against "
                f"{target / 1000:.2g} N/µm "
                f"({stated})")
        lines = [head]
        load_line = next((i.value for i in loop.inputs if i.name == "load"), None)
        if load_line:  # R2 fix B2: the loop at the load or the cut's mean, the cutter at its peak
            lines.append(f"  load: {load_line}")
        ranked = sorted(parts_mid.items(), key=lambda kv: -kv[1])
        total = sum(v for _, v in ranked) or 1.0
        for i, (key, v) in enumerate(ranked):
            term = loop.terms.get(key)
            words = term.model if term is not None else key
            # R2 fix G1: at a soft end that is a mechanism no term has a share to read (it read 0µm for every term)
            band = (f"{_um(parts_lo.get(key, 0.0))}–"
                    f"{_um(parts_hi.get(key, 0.0)) if solved(hi_sol, c) else 'a mechanism'}")
            kind = term.kind if term is not None else "derived"
            inputs.append(Input(f"{way}: {key}", f"{band}, {v / total:.0%} ({kind}): {words}", "derived"))
            if i < TOP:
                short = term.short if term is not None and term.short else words
                lines.append(f"  {i + 1}. {short} ({kind})  {band}  {v / total:.0%}")
        if cross > 0.1 * abs(along) and along:
            lines.append(f"  cross: {_um(cross)} across it at the centre ({cross / abs(along):.0%})")
        margin = allowed - (stiff[0] if verdict == "straddles" else d_soft)
        holds = "the stiff end holds" if verdict == "straddles" else "passes"
        if verdict != "fails even at the stiff end":
            omitted = _breakeven(loop, node, decl, c, f, margin, holds)
            if omitted:
                lines.append("  omitted: " + "; ".join(omitted))
        play, play_words = _play(loop, node, decl, c)
        if play_words:
            lines.append(f"  play, apart: {'; '.join(play_words)}")
        if play > allowed:
            warns.append(("play-exceeds", f"{way} play alone, {_um(play)}, is over the {_um(allowed)} "
                                          f"allowed: take it out (a preloaded or double nut; firmware backlash "
                                          f"compensation acts only on commanded reversals, never where the cut's "
                                          f"force reverses on the nut) or allow more"))
        if verdict == "straddles":  # the set that settles it (T7 I6)
            lines.append(_decides(_settles(node, decl, loop, c, allowed, k, memo), allowed, loop, node, decl))
            warns.append(("stiffness-straddles", f"{way} the band straddles {_um(allowed)}"))
        elif verdict.startswith("fails"):
            top = ranked[0][0] if ranked else "the loop"
            fix = _fix(node, decl, loop, top)[0]
            held = [key for key, pm in loop.plates if pm.rigid and parts_lo.get(key, 0.0) > 0]
            fails.append(f"{way} even the stiff end moves {_um(stiff[0])}, over {_um(allowed)}: the top term "
                         f"is {top}: {fix}" + ("; its stiff end takes its plates rigid at their screw centres (a "
                                               "clamped washer may be stiffer)" if held else ""))
        rigid, pinned = band_of(readings, c, "rigid"), band_of(readings, c, "pinned")
        bounds = (f"outer bounds {_k(f / pinned[0]) if pinned else _free(loop, readings, c, 'pinned')} (pinned) to "
                  f"{_k(f / rigid[0]) if rigid else _free(loop, readings, c, 'rigid')} (rigid)")
        kinds: dict = {}
        for t in loop.terms.values():
            kinds[t.kind] = kinds.get(t.kind, 0) + 1
        kinds["omitted"] = len(loop.omitted)
        counted = ", ".join(f"{n} {kind}" for kind in sp.KINDS for n in [kinds.get(kind, 0)] if n)
        lines.append(f"  terms: {counted}; {bounds}")
        lines.append(f"  {td.ACCURACY}")
        lines.append(f"  reference: {td.CLASSES}")
        if solved(mid, c):
            try:  # the cutter at its own stiffness: a configuration the verdict did not solve (fix-D-rereview m4)
                shape = solve_pose(node, loop, decl, k, own=True) if getattr(decl, "peak", ()) else mid
            except IllConditioned as err:
                shape = None
                lines.append(f"  first mode {way}: can't tell ({err.message})")
            hz = _first_mode(node, decl, loop, shape, c, f, profile, k) if solved(shape, c) else None
            if hz is not None:
                lines.append(f"  first mode {way} ≤ {hz:.3g}Hz (Rayleigh, an upper bound)")
                if hz < td.FIRST_MODE_FLAG:
                    warns.append(("low-first-mode", f"{way} even the upper bound of its first mode is "
                                                    f"{hz:.3g}Hz, under {td.FIRST_MODE_FLAG:g}Hz: stiffen the loop "
                                                    f"or lighten what moves"))
            _joints(mid, springs, c, label, warns, lines)
            _guides(mid, springs, node, c, label, warns)
        blocks.append("\n".join(lines))
        inputs.append(Input(f"{way}", head, "derived"))
    message = "tip_ok " + "\n".join(blocks)
    code, said = _warned(warns, failed=bool(fails))
    if said:
        message += "\n" + "\n".join(f"  {text}" for text in said)
    if fails:
        return _result(node, decl, FAIL, "tip_ok " + "; ".join(fails) + "\n" + message[7:], inputs=inputs)
    return _result(node, decl, PASS, message, warns=code, inputs=inputs)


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


def _joints(sol, springs: list, c: int, label: str, warns: list, lines: list) -> None:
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
            opening = reading.opening(m_u, m_v)  # a corner opens past 1 (R2 fix C, T7 I4: each axis alone let a
            # joint pass at up to twice the combined moment)
            if opening > 1:
                warns.append(("decompresses", f"{s.term} ({label}, at the worst pose for the tip): "
                                              f"M_u/M_dec,u + M_v/M_dec,v = {opening:.3g}, over 1 ({m_u / 1000:.3g} "
                                              f"and {m_v / 1000:.3g}N·m against {reading.m_dec[0] / 1000:.3g} and "
                                              f"{reading.m_dec[1] / 1000:.3g}N·m): a higher torque, more screws, or a "
                                              f"wider contact"))
            if shear > reading.slip:
                warns.append(("slips", f"{s.term} ({label}, at the worst pose for the tip): {shear:.3g}N across it "
                                       f"over μ·n·F_p {reading.slip:.3g}N (μ {SLIP_MU.value:g}, a placeholder): a "
                                       f"higher torque, more screws, or a pin"))
        else:
            need = reading.closure(m_u, m_v)
            if need > 1e-6:
                closures.append((need, s.term))
    if closures:
        closures.sort(reverse=True)
        lines.append(f"  stays closed: {'; '.join(f'{t} with ≥ {n:.3g}N a screw' for n, t in closures[:3])}"
                     f"{'; ...' if len(closures) > 3 else ''}: screw_fits(..., torque=)")


def _guides(sol, springs: list, node, c: int, label: str, warns: list) -> None:
    """`preload-exceeded`: a block whose load across its rail passes 2.8·P0 of its stated preload (THK)."""
    for s, force in zip(springs, sol.spring_forces[c]):
        if "carriage" not in s.extra:
            continue
        part = node.children[s.extra["carriage"]].part
        preload = getattr(part, "preload", "Z0")
        across = float(abs(force[1]) + abs(force[2]))
        if sp.preload_exceeded(part.spec, preload, across):
            warns.append(("preload-exceeded", f"{s.extra['carriage']} ({label}, at the worst pose for the tip): "
                                              f"{across:.3g}N across its rail, {sp.preload_words(part.spec, preload)}"))
