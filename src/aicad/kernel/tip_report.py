"""`tip_ok`'s report (R2 spec §4 "What it reports", "The verdict"): per load direction, at its worst pose, in ISO
230-1's terms: the direct compliance as a band with its centre, the cross compliance, the target with its inputs
beside the reference classes; the terms ranked by their share of the work at the centre (the top five printed, every
one in the record); what is omitted, each with its break-even; play, apart; the kinds counted; the outer bounds; the
accuracy line, printed, not multiplied in; the first mode by Rayleigh's quotient (an upper bound). The verdict:
"fails even at the stiff end" fails; "passes even at the soft end" passes; "straddles" passes with
`stiffness-straddles`, naming the deciding terms (each uncertain term moved alone across its band, the ones whose
swing crosses the target, ranked by swing) each with its fix and its test, or "the combination decides".

Warnings: `stiffness-straddles`, `play-exceeds` (play alone over the allowance), `low-first-mode` (even the upper
bound under 30Hz), `decompresses` (a torqued face-to-face joint's moment over its decompression moment), `slips` (its
shear over μ·n·F_p, μ a placeholder), `preload-exceeded` (a block past 2.8·P0 of a stated preload). Working units N,
mm, N·mm."""
import math

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.kernel.tip import BOUNDS, ENDS, band_of, free_at, solve_pose
from aicad.structure import springs as sp
from aicad.structure import tip_data as td
from aicad.structure.joint_springs import SLIP_MU

TOP = 5  # terms printed; the record carries all


def _um(x: float) -> str:
    return f"{x * 1000:.3g}µm"


def _k(n_mm: float) -> str:
    """A stiffness (N/mm) in N/µm, two figures past the point at most."""
    return f"{n_mm / 1000:.2g} N/µm"


def _contributions(sol, c: int, f: float, beam_term: dict, springs: list) -> dict:
    """Each term's part of the tip's motion along direction `c` (mm): 2E/F, its strain energy's share of the work."""
    out: dict = {}
    for b, e in enumerate(sol.beam_energy[c]):
        key = beam_term.get(b)
        if key is not None:
            out[key] = out.get(key, 0.0) + 2 * float(e) / f
    for s, e in zip(springs, sol.spring_energy[c]):
        out[s.term] = out.get(s.term, 0.0) + 2 * float(e) / f
    return out


def _deciding(node, decl, loop, k: int, c: int, f: float, allowed: float) -> list:
    """`[(swing mm or inf, term, crosses)]`: each uncertain term alone across its band (others at their centre) at pose
    `k`, its swing in the tip's motion along `c` and whether it crosses `allowed`; largest first."""
    out = []
    for term in loop.terms.values():
        if not term.uncertain:
            continue
        lo_end, hi_end = ("rigid", "pinned") if term.cls == "bounded" else ("stiff", "soft")

        def end_of(key, end=None, t=term):
            return end if key == t.key else "centre"

        def at(end):
            if term.cls == "bounded":  # a bounded joint: rigid, or pinned as E1 pins it, the rest at their centres
                sol = solve_pose(node, loop, decl, k, spring_end=lambda s: end if s.term == term.key else "centre")
            else:
                sol = solve_pose(node, loop, decl, k, lambda key: end_of(key, end))
            if sol is None:
                return math.inf
            d = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
            return float(d @ _dir(node, decl, c))

        lo, hi = at(lo_end), at(hi_end)
        swing = hi - lo
        if swing <= 1e-9:
            continue
        out.append((swing, term, lo <= allowed < hi))
    return sorted(out, key=lambda t: -t[0])


def _dir(node, decl, c: int) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    return np.asarray(placed_direction(node, decl.loads[c][1]), float)


def _first_mode(node, decl, loop, sol, c: int, f: float, profile, k: int) -> float | None:
    """Rayleigh's quotient on the static shape under the moving parts' masses (each lumped at the frame node nearest
    its centre at the pose): ω² = F·u / Σm·u², an upper bound (Hz)."""
    from aicad.kernel.mass import mass_and_centre

    moving = [u for u in node.children if any(_carries(node, s, u) for s in loop.poses_slides)] \
        if getattr(loop, "poses_slides", None) else []
    if not moving:
        return None
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    u = sol.u[c]
    num = f * float((u[loop.tip][:3] - u[loop.work_nodes[k]][:3]) @ _dir(node, decl, c))
    den = 0.0
    for name in moving:
        grams, centre = mass_and_centre([node.children[name]], profile)
        if centre is None or grams <= 0:
            continue
        n = int(np.argmin(np.linalg.norm(nodes - np.asarray(centre, float), axis=1)))
        den += grams / 1000 * float(u[n][:3] @ u[n][:3])
    if den <= 0 or num <= 0:
        return None
    return math.sqrt(1000 * num / den) / (2 * math.pi)


def _carries(node, slide, unit) -> bool:
    from aicad.kernel.covers import _carried

    return _carried(node.children[unit].part, slide, node.part)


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
    for c, (label, _, f) in enumerate(decl.loads):
        allowed = f / target
        stiff, soft = band_of(readings, c, "stiff"), band_of(readings, c, "soft")
        centre = band_of(readings, c, "centre")
        if stiff is None:  # a mechanism at any pose's stiff end: the loop does not hold there (R2 fix batch A)
            free = free_at(readings, c, "stiff")
            return _result(node, decl, FAIL, f"tip_ok along {label} at {loop.poses[free.pose][0]}: {free.free}",
                           code="bad-load", inputs=inputs)
        k = (soft or centre or stiff)[1]
        pose = loop.poses[k][0]
        springs = loop.springs[k]
        mid = solve_pose(node, loop, decl, k)
        lo_sol = solve_pose(node, loop, decl, k, lambda key: "stiff")
        hi_sol = solve_pose(node, loop, decl, k, lambda key: "soft")
        parts_mid = _contributions(mid, c, f, beam_term, springs) if mid is not None else {}
        parts_lo = _contributions(lo_sol, c, f, beam_term, springs) if lo_sol is not None else {}
        parts_hi = _contributions(hi_sol, c, f, beam_term, springs) if hi_sol is not None else {}
        d_soft = soft[0] if soft is not None else math.inf
        verdict = ("fails even at the stiff end" if stiff[0] > allowed else
                   "passes even at the soft end" if d_soft <= allowed else "straddles")
        verdicts.append(verdict)
        u = mid.u[c][loop.tip][:3] - mid.u[c][loop.work_nodes[k]][:3] if mid is not None else np.zeros(3)
        along = float(u @ _dir(node, decl, c))
        cross = float(np.linalg.norm(u - along * _dir(node, decl, c)))
        soft_words = _um(d_soft) if d_soft < math.inf else _free(loop, readings, c, "soft")
        head = (f"{verdict}: along {label} at {pose}: {f / d_soft / 1000 if d_soft else 0:.2g}–"
                f"{f / stiff[0] / 1000:.2g} N/µm ({_um(stiff[0])}–{soft_words}"
                f" at {f:.3g}N, centre {_um(centre[0]) if centre else _free(loop, readings, c, 'centre')}) against "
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
            band = f"{_um(parts_lo.get(key, 0.0))}–{_um(parts_hi.get(key, 0.0))}"
            kind = term.kind if term is not None else "derived"
            inputs.append(Input(f"along {label}: {key}", f"{band}, {v / total:.0%} ({kind}): {words}", "derived"))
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
            warns.append(("play-exceeds", f"along {label} play alone, {_um(play)}, is over the {_um(allowed)} "
                                          f"allowed: take it out (a preloaded nut, the firmware's backlash "
                                          f"compensation) or allow more"))
        if verdict == "straddles":
            decides = _deciding(node, decl, loop, k, c, f, allowed)
            crossing = [(s, t) for s, t, x in decides if x]
            shown = crossing[:3] if crossing else [(s, t) for s, t, _ in decides[:3]]
            text = "; ".join(f"{t.key} ({_um(s) if s < math.inf else 'a mechanism at its soft end'} across its band: "
                             f"{td.FIXES.get(t.cls, td.FIXES['member'])[0]}; test: "
                             f"{td.FIXES.get(t.cls, td.FIXES['member'])[1]})" for s, t in shown)
            lines.append(f"  decides: {text}" if crossing else f"  the combination decides: {text}")
            warns.append(("stiffness-straddles", f"along {label} the band straddles {_um(allowed)}"))
        elif verdict.startswith("fails"):
            top = ranked[0][0] if ranked else "the loop"
            fails.append(f"along {label} even the stiff end moves {_um(stiff[0])}, over {_um(allowed)}: the top term "
                         f"is {top}: {td.FIXES.get(loop.terms[top].cls if top in loop.terms else 'member')[0]}")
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
        if mid is not None:
            loop.poses_slides = list(decl.slides)
            shape = solve_pose(node, loop, decl, k, own=True) if getattr(decl, "peak", ()) else mid
            hz = _first_mode(node, decl, loop, shape, c, f, profile, k) if shape is not None else None
            if hz is not None:
                lines.append(f"  first mode along {label} ≤ {hz:.3g}Hz (Rayleigh, an upper bound)")
                if hz < td.FIRST_MODE_FLAG:
                    warns.append(("low-first-mode", f"along {label} even the upper bound of its first mode is "
                                                    f"{hz:.3g}Hz, under {td.FIRST_MODE_FLAG:g}Hz: stiffen the loop "
                                                    f"or lighten what moves"))
            _joints(mid, springs, c, label, warns, lines)
            _guides(mid, springs, node, c, label, warns)
        blocks.append("\n".join(lines))
        inputs.append(Input(f"along {label}", head, "derived"))
    message = "tip_ok " + "\n".join(blocks)
    said = [text for code, text in warns if code != "stiffness-straddles"]
    if said:
        message += "\n" + "\n".join(f"  {text}" for text in dict.fromkeys(said))
    if fails:
        return _result(node, decl, FAIL, "tip_ok " + "; ".join(fails) + "\n" + message[7:], inputs=inputs)
    order = ("stiffness-straddles", "decompresses", "slips", "preload-exceeded", "play-exceeds", "low-first-mode")
    codes = sorted(dict.fromkeys(code for code, _ in warns), key=order.index)
    if codes:
        return _result(node, decl, PASS, message, warns=codes[0], inputs=inputs)
    return _result(node, decl, PASS, message, inputs=inputs)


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
            if m_u > reading.m_dec[0] or m_v > reading.m_dec[1]:
                warns.append(("decompresses", f"{s.term} ({label}): {max(m_u, m_v) / 1000:.3g}N·m over its "
                                              f"decompression moment {min(reading.m_dec) / 1000:.3g}N·m: a higher "
                                              f"torque, more screws, or a wider contact"))
            if shear > reading.slip:
                warns.append(("slips", f"{s.term} ({label}): {shear:.3g}N across it over μ·n·F_p {reading.slip:.3g}N "
                                       f"(μ {SLIP_MU.value:g}, a placeholder): a higher torque, more screws, or a pin"))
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
            warns.append(("preload-exceeded", f"{s.extra['carriage']} ({label}): {across:.3g}N across its rail, "
                                              f"{sp.preload_words(part.spec, preload)}"))
