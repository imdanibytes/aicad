"""`tip_ok(..., measured=)` (R3 spec §5): a dial test of the built machine scales the joint terms, and only them, by
one factor s.

**What it scales.** The joints the model is least sure of (`JOINTS`: face-to-face, bracket and bounded joints): each
joint spring's rotation rows that its band's centre leaves finite, less what is given. A `Bracket(stiffness=)`'s
in-plane figure is a measurement already, so a spring's given share stays (`PoseSpring.extra["fixed"]`) and only the
rest scales, k(s) = k_given + s·(k_centre − k_given); a bracket's out-of-plane and torsion rows are placeholders, given
or not, and scale. A term with no row left to scale (a rigid joint) is no key. A check with no key on its loop, or
whose keys don't move the tip along the dial's direction at its pose, is refused `bad-check-args`, as is a dial that
can't see them: their whole swing across 0.3 to 3x under `SWING` of its divisions. That refusal still sets the reading
against the model's band at the dial's pose (`_blind`): past its soft end, the gap and what the model omits with the
stiffness each would need (`calibration-out-of-range`'s words, `_softer`); under its stiff end, the terms that may
read too soft (`_stiffer`); inside it, that the dial agrees with the model but can't narrow it.

**The fit.** With every other term at its band's centre and the cutter at its own stiffness (a dial's push is static:
no cut's peak), the tip's compliance along the dial's direction at its pose, c(s), falls as s rises. Its shares at
s = 1 give the first-order estimate s₀ = c_J/(c* − c_R) (c* the dial's moved/force, c_J the keys' scalable share of
the compliance, −dc/d(ln s), and c_R the rest), and a safeguarded secant on log c against log s, inside the bracket
0.3 to 3, refines it by re-solving, finishing by bisection (`_root`). A reading whose whole division lies outside
what the bracket reads is refused `calibration-out-of-range`, an error: "the model misses a term", naming the factor,
the omitted terms with the stiffness each would need to close the gap, and what a dial reads that the model doesn't
(play, the bench). One whose division overlaps the bracket's edge reads s at that edge.

**Its interval.** The dial reads within one division: the same root at (moved ± resolution)/force, outside the bracket
if need be (s₁ unbounded when the rest of the loop alone moves more than the dial's lower reading, sought to `WIDE`).

**The calibrated reading** (`calibrated`): a copy of the loop whose keys read k(s) at their centres, every other term
on its own band. Only the rows the dial exercises take k over the interval at their ends (stiff s₁, soft s₀): a row
with under `EXERCISED` of the keys' strain energy at the dial's pose, or a placeholder row (a bracket's out of plane
and torsion, `joint_springs.OUT_OF_PLANE`), keeps its own band's ends where they are wider. A term all of whose rows
took the interval reads kind `calibrated`; one with a row left on its band keeps its own kind (as weak as its weakest
row, `springs.KINDS`), its words saying so. The report replaces the accuracy line by the calibration's for that
direction. Working units N, mm."""
import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.kits.structure.kernel.stiffness_measured import spring_at as spring_k
from aicad.kits.structure.kernel.stiffness_measured import um_text, along_words, solve_pose
from aicad.kits.structure.kernel.stiffness_loops import solved
from aicad.strength import springs as sp
from aicad.kits.cnc.tip_data import (
    CALIBRATION as RANGE,  # spec §5: outside it, "the model misses a term"
)

JOINTS = ("joint", "bracket", "bounded")  # the terms calibration scales (`Term.cls`)
# the root's: |log c(s) − log c*| under TOL (a dial reads 3 figures at best), or a step in log s under STEP. On the
# router a solve's rounding, read through the joints' 5% of its compliance, dithers s in its sixth figure (R3 Task 8's
# 50 solves a fit to 1e-8, against 25 to these)
TOL, STEP = 1e-7, 1e-6
SECANT = 40  # the secant's steps before `_root` finishes by bisection
WIDE = (1e-4, 1e4)  # how far the interval's roots are sought past the bracket
EXERCISED = 0.01  # a key's row with this share of the keys' strain energy at the dial's pose is one the dial reads
SWING = 2  # the keys' whole swing across the bracket, in the dial's divisions, under which it can't read them


class CalibrationError(Exception):
    """A dial the check can't take: `code` (`bad-check-args`, `calibration-out-of-range`) and `message`."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.message, self.code = message, code


@dataclass
class Fit:
    """One direction's calibration: `direction` (its load's index), `pose` (the dial's, an index of the loop's), the
    `dial`, the factor `s` and its interval `lo` to `hi` (inf: unbounded), the shares' first-order estimate, the
    joint terms it scaled (`keys`), the rows the dial exercises (`rows`: a spring's id to its rows), the solves it
    took, `edge` where the reading's division overlapped the bracket's edge (s read there), and the keys it `read`."""

    direction: int
    pose: int
    dial: object
    s: float
    lo: float
    hi: float
    estimate: float
    keys: list
    rows: dict = field(default_factory=dict)
    solves: int = 0
    edge: bool = False
    read: list = field(default_factory=list)  # the keys with a row the dial calibrated (exercised, no placeholder)

    def line(self, loop, decl=None) -> str:
        """The report's line, in the accuracy line's place."""
        d = self.dial
        hi = "unbounded" if self.hi == math.inf else f"{self.hi:.3g}"
        read = self.read
        names = ", ".join(read[:3]) + (f" and {len(read) - 3} more" if len(read) > 3 else "")
        who = (f"{names} read calibrated on the rows the dial loads" if names else
               "only the joints' placeholder rows carry the dial (their centres scaled, their ends kept)")
        edge = " (at the bracket's edge: the reading's division overlaps it)" if self.edge else ""
        peak = getattr(decl, "peak", ()) if decl is not None else ()
        cutter = ("; the band reads the cutter at its cut's peak, the fit at its own stiffness (a dial's push is "
                  "static), so the band's centre sits over the dial's reading scaled to this load") if \
            loop.is_tool and peak and max(peak) > 1 else ""
        return (f"calibrated: joints ×{self.s:.3g}{edge} ({self.lo:.3g} to {hi}) their centres' stiffness less what "
                f"is given, from a dial of {um_text(d.moved.value)} at {d.force.value:.3g}N {along_words(d.along)} at "
                f"{loop.poses[self.pose][0]} (±{um_text(d.resolution.value)}, its resolution): "
                f"{who}; rows it barely loads (under "
                f"{EXERCISED:.0%} of the joints' work) and placeholder rows keep their own bands' ends; every other "
                f"term on its own band; the dial's reading includes play and the bench, which the joints now "
                f"carry{cutter}")


def _fixed(spring) -> tuple:
    """A joint spring's given share by row (N·mm/rad): `Bracket(stiffness=)`'s in plane, else none."""
    return tuple(spring.extra.get("fixed", (0.0,) * 6))


def _rows(spring) -> list:
    """The rotation rows of a joint spring calibration scales: finite and over 0 at its centre, over its given share."""
    c, f = spring.band.centre, _fixed(spring)
    return [d for d in range(3, 6) if 0 < c[d] < math.inf and c[d] - f[d] > 1e-12 * c[d]]


def _at(spring, d: int, s: float) -> float:
    """Row `d` of a joint spring at factor `s`: its given share plus `s` times the rest of its centre."""
    c, f = spring.band.centre[d], _fixed(spring)[d]
    return math.inf if s == math.inf else f + s * (c - f)


def joint_keys(loop) -> list:
    """The loop's terms calibration scales: its joints with a row to scale (`_rows`: a given row, a bracket's coupon,
    is its fixed share and never scaled)."""
    able = {s.term for pose in loop.springs for s in pose if s.joint and s.band is not None and _rows(s)}
    return [t.key for t in loop.terms.values() if t is not None and t.cls in JOINTS and t.key in able]


def _rebanded(loop, keys: list, band_of) -> object:
    """A copy of `loop` whose joint springs of `keys` read `band_of(spring)` (each spring once: they are shared between
    poses). The frame, its reductions and every other spring shared."""
    done: dict = {}

    def swap(s):
        if s.term not in keys or s.band is None or not s.joint:
            return s
        if id(s) not in done:
            done[id(s)] = dataclasses.replace(s, band=band_of(s))
        return done[id(s)]

    return dataclasses.replace(loop, springs=[[swap(s) for s in pose] for pose in loop.springs])


def scaled(loop, keys: list, s: float):
    """`loop` with its joints of `keys` at factor `s` at every end (the fit's): k(s) on each row `_rows` scales."""
    def band(spring):
        b = spring.band
        rows = _rows(spring)
        k = tuple(_at(spring, d, s) if d in rows else v for d, v in enumerate(b.centre))
        return sp.Band(k, k, k, b.kind, b.model, b.sources)

    return _rebanded(loop, keys, band)


def calibrated(loop, fit: Fit):
    """The calibrated reading (the module's docstring): `loop` with its keys at k(s) at their centres, k over the
    interval at their ends on the rows the dial exercises, their own bands' ends kept on the rest where wider."""
    hi = "unbounded" if fit.hi == math.inf else f"{fit.hi:.3g}"
    words = f"calibrated ×{fit.s:.3g} ({fit.lo:.3g} to {hi}) from the dial {along_words(fit.dial.along)}"
    whole = {key: True for key in fit.keys}  # every scalable row of the term took the interval

    def band(spring):
        b = spring.band
        read = fit.rows.get(id(spring), set()) - set(spring.extra.get("placeholder", ()))
        stiff, centre, soft = list(b.stiff), list(b.centre), list(b.soft)
        for d in _rows(spring):
            centre[d] = _at(spring, d, fit.s)
            if d in read:
                stiff[d], soft[d] = _at(spring, d, fit.hi), _at(spring, d, fit.lo)
            else:  # unexercised, or a placeholder: its own band's ends where they are wider
                stiff[d], soft[d] = max(b.stiff[d], _at(spring, d, fit.hi)), min(b.soft[d], _at(spring, d, fit.lo))
                whole[spring.term] = False
        return sp.Band(tuple(stiff), tuple(centre), tuple(soft), "calibrated" if whole[spring.term] else b.kind,
                       f"{b.model}; {words}", b.sources)

    out = _rebanded(loop, fit.keys, band)  # `whole` is settled as the springs are swapped
    terms = dict(out.terms)
    for key in fit.keys:
        t = terms[key]
        part = "" if whole[key] else (" on the rows it loads; the rows it barely loads and the placeholder rows keep "
                                      "their own bands' ends")
        terms[key] = dataclasses.replace(t, kind="calibrated" if whole[key] else t.kind,
                                         model=f"{t.model}; {words}{part}", short=f"{t.short or t.key}, {words}{part}",
                                         uncertain=True)
    return dataclasses.replace(out, terms=terms)


def dial_pose(loop, dial) -> int:
    """The loop's pose the dial was read at (`Dial.at`): None the first; a label, as the report prints it; a pose's
    `(label, ((slide, mm), ...))`, the one pose with each of its slides there. Else `bad-check-args`, naming them."""
    at = dial.at
    if at is None:
        return 0
    if isinstance(at, str):
        found = [k for k, (label, _) in enumerate(loop.poses) if label == at]
    else:
        found = [k for k, (_, pose) in enumerate(loop.poses)
                 if all(any(sl is s2 and abs(p - mm) < 1e-6 for s2, p in pose.items()) for sl, mm in at[1])]
    if len(found) == 1:
        return found[0]
    labels = "; ".join(label for label, _ in loop.poses)
    what = at if isinstance(at, str) else at[0]
    raise CalibrationError(f"tip_ok measured= along {dial.along}: the dial's pose ({what}) is "
                           f"{'none' if not found else 'several'} of the check's poses ({labels}): name one of them, by "
                           f"its label or its slides' to()", "bad-check-args")


def _root(comp, target: float, a: float, b: float, guess: float) -> float:
    """The s in [a, b] where `comp(s)` (falling) reads `target`, `comp(a)` ≥ target ≥ `comp(b)`: a secant on
    log c against log s from `guess`, falling back to bisection wherever a step leaves the bracket, and finishing by
    bisection after `SECANT` steps (it always closes the bracket to `STEP`)."""
    def g(x, at=None):  # `at` the bracket's own s, read exactly (its solve is memoised by its float)
        return math.log(comp(math.exp(x) if at is None else at)) - math.log(target)

    xa, xb = math.log(a), math.log(b)
    fa, fb = g(xa, a), g(xb, b)
    if abs(fa) < TOL:
        return a
    if abs(fb) < TOL:
        return b
    x0, f0 = (xa, fa) if abs(fa) < abs(fb) else (xb, fb)
    x1 = math.log(guess) if 0 < guess < math.inf and xa < math.log(guess) < xb else (xa + xb) / 2
    for _ in range(SECANT):
        f1 = g(x1)
        if abs(f1) < TOL:
            return math.exp(x1)
        if f1 > 0:
            xa, fa = x1, f1
        else:
            xb, fb = x1, f1
        if xb - xa < STEP:
            return math.exp((xa + xb) / 2)
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0) if f1 != f0 else (xa + xb) / 2
        if not xa < x2 < xb:
            x2 = (xa + xb) / 2
        x0, f0, x1 = x1, f1, x2
    while xb - xa >= STEP:  # the secant stalled (a solve's rounding): bisection to the bracket's width
        xm = (xa + xb) / 2
        fm = g(xm)
        if abs(fm) < TOL:
            return math.exp(xm)
        xa, xb = (xm, xb) if fm > 0 else (xa, xm)
    return math.exp((xa + xb) / 2)


def _row_energy(loop, sol, c: int, k: int, keys: list) -> dict:
    """`{(spring id, row): (strain energy N·mm, its scalable share)}` of the keys' finite rotation rows under load `c`
    at pose `k` (`sol` at s = 1, every term at its centre): ½·M²/k a row, its scalable share 1 − k_given/k (0 on a row
    `_rows` doesn't scale: a given one's energy is the joints' too, and counts in their whole)."""
    out = {}
    for i, spring in enumerate(loop.springs[k]):
        if spring.term not in keys or not spring.joint or spring.band is None:
            continue
        ks, f, rows = spring_k(spring, "centre"), _fixed(spring), _rows(spring)
        force = sol.spring_forces[c][i]
        for d in range(3, 6):
            if not 0 < ks[d] < math.inf or not 0 < spring.band.centre[d] < math.inf:
                continue
            e = 0.5 * float(force[d]) ** 2 / ks[d]
            out[(id(spring), d)] = (out.get((id(spring), d), (0.0, 0.0))[0] + e,
                                    1 - f[d] / ks[d] if d in rows else 0.0)
    return out


def _exercised(rows: dict) -> dict:
    """The rows the dial exercises: a spring's id to its scalable rows with at least `EXERCISED` of the joints' strain
    energy (every finite row's, given or not)."""
    total = sum(e for e, _ in rows.values())
    out: dict = {}
    for (sid, d), (e, share) in rows.items():
        if total > 0 and share > 0 and e >= EXERCISED * total:
            out.setdefault(sid, set()).add(d)
    return out


def fit(node, loop, decl, dial) -> Fit:
    """The joints' factor for `dial` (the module's docstring): `CalibrationError` where the check can't take it."""
    c = next(i for i, (label, _, _) in enumerate(decl.loads) if label == dial.along)
    k = dial_pose(loop, dial)
    way = along_words(dial.along)
    keys = joint_keys(loop)
    if not keys:
        raise CalibrationError(f"tip_ok measured= {way}: the loop has no joint term to calibrate (calibration scales the "
                               f"joints only: face-to-face, bracket and bounded joints, less what is given; this loop's "
                               f"are rigid, given or none): check it without measured=, or state what you measured as "
                               f"the part's own stiffness (Spindle(..., stiffness=), Nema(..., holding=), Bracket(..., "
                               f"stiffness=))", "bad-check-args")
    f = decl.loads[c][2]
    d = None
    memo: dict = {}

    def solve(s):
        nonlocal d
        if s not in memo:
            sol = solve_pose(node, scaled(loop, keys, s), decl, k, own=True)
            if not solved(sol, c):
                raise CalibrationError(f"tip_ok measured= {way}: the loop at the dial's pose ({loop.poses[k][0]}) is a "
                                       f"mechanism with its terms at their centres, so no factor reads the dial: make it "
                                       f"hold (the check without measured= says what moves)", "bad-check-args")
            if d is None:
                from aicad.kits.structure.kernel.stiffness_report import placed_load

                d = placed_load(node, decl, c)
            u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
            memo[s] = (float(u @ d) / f, sol)
        return memo[s]

    def comp(s):
        return solve(s)[0]

    force, res = dial.force.value, dial.resolution.value
    target = dial.moved.value / force
    c1, sol1 = solve(1.0)
    rows = _row_energy(loop, sol1, c, k, keys)
    cj = sum(2 * e * share for e, share in rows.values()) / f / f  # −dc/d(ln s) at s = 1: the joints' scalable part
    if not cj > 1e-9 * abs(c1):
        raise CalibrationError(_blind(node, loop, decl, dial, c, k, (
            f"tip_ok measured= {way}: the loop's joints ({', '.join(keys[:3])}) don't move the tip {way} at the dial's "
            f"pose ({loop.poses[k][0]}), so a dial there can't calibrate them: measure along a direction they carry, "
            f"or check it without measured=. "), c1, sol1, f), "bad-check-args")
    cr = c1 - cj
    estimate = cj / (target - cr) if target > cr else math.inf
    lo_c, hi_c = comp(RANGE[0]), comp(RANGE[1])
    swing = (lo_c - hi_c) * force
    if swing < SWING * res:  # it can't calibrate them, but its reading still tells against the model's band
        raise CalibrationError(_blind(node, loop, decl, dial, c, k, (
            f"tip_ok measured= {way}: this dial can't read the joints {way}: they move the tip only {um_text(swing)} "
            f"across {RANGE[0]:g}× to {RANGE[1]:g}× at {force:.3g}N, under {SWING} divisions of its {um_text(res)} "
            f"resolution, so it can't calibrate them: a finer dial, a larger force, or a direction the joints carry "
            f"more (the check without measured= ranks its terms). "), c1, sol1, f), "bad-check-args")
    low, high = (dial.moved.value - res) / force, (dial.moved.value + res) / force
    if low > lo_c or high < hi_c:  # the reading's whole division outside what the bracket reads
        raise CalibrationError(_out_of_range(node, loop, decl, dial, c, k, estimate, lo_c if low > lo_c else hi_c,
                                             target, sol1, f), "calibration-out-of-range")
    edge = not hi_c <= target <= lo_c
    s = RANGE[0] if target > lo_c else RANGE[1] if target < hi_c else _root(comp, target, *RANGE, estimate)

    def at(reading: float, up: bool) -> float:
        """The interval's end at `reading` (mm): its root, sought past the bracket (`WIDE`) if need be: stiffer
        joints for a smaller reading (`up`), softer for a larger. Its first guess is the series form c = A + B/s
        through the fit and the bracket's end on that side (both solved already)."""
        want = reading / force
        other = RANGE[1] if up else RANGE[0]
        b_ = (comp(s) - comp(other)) / (1 / s - 1 / other) if other != s else cj
        guess = b_ / (want - (comp(s) - b_ / s)) if want > comp(s) - b_ / s else math.inf
        near, far = s, s
        while (comp(far) > want) if up else (comp(far) < want):
            near = far
            if far == (WIDE[1] if up else WIDE[0]):
                return math.inf if up else 0.0
            first = 0 < guess < math.inf and far == s  # past the guess first, then by 4s
            if up:
                far = min(max(guess * 1.5 if first else far * 4, far * 1.01), WIDE[1])
            else:
                far = max(min(guess / 1.5 if first else far / 4, far / 1.01), WIDE[0])
        if far == s:
            return s
        return _root(comp, want, near, far, guess) if up else _root(comp, want, far, near, guess)

    hi = at(dial.moved.value - res, up=True)
    lo = at(dial.moved.value + res, up=False)
    exercised = _exercised(rows)
    read = list(dict.fromkeys(sp_.term for sp_ in loop.springs[k] if sp_.term in keys
                              and exercised.get(id(sp_), set()) - set(sp_.extra.get("placeholder", ()))))
    return Fit(c, k, dial, s, lo, hi, estimate, keys, exercised, len(memo), edge, read)


def _omits(node, loop, decl, c: int, gap: float) -> list:
    """What the loop omits along direction `c`, each with the stiffness that alone would add `gap` (mm/N) to the tip
    there (where `gap` is over 0), as `tip_report._breakeven` reads them."""
    from aicad.kits.structure.kernel.stiffness_report import placed_load, n_um_short

    out = []
    d = placed_load(node, decl, c)
    for what, why in loop.omitted:
        if "nose" in what:
            across = math.sqrt(max(0.0, 1 - float(d @ loop.axis) ** 2))
            if across < 0.5:
                out.append(f"{what} (radial: it does not move the tip along the tool)")
            else:
                out.append(f"{what} ({why}" + (f"; it alone would close the gap at about {n_um_short(1 / gap)}" if gap > 0
                                                 else "") + ")")
        else:
            out.append(f"{what}: {why}")
    for dr in loop.drives:
        if getattr(dr, "holding_given", False):
            continue
        axis = np.asarray(loop.drive_axes[dr.screw])
        if abs(float(axis @ d)) < 0.5:
            continue
        words = f"{dr.screw}'s motor's holding stiffness (Nema(..., holding=)"
        if gap > 0:
            lead = dr.train.lead
            words += f"; it alone would close the gap at about {1 / gap / (2 * math.pi / lead) ** 2 / 1000:.3g}N·m/rad"
        out.append(words + ")")
    return out


def _softer(node, loop, decl, dial, c: int, edge: float, where: str, gap: float, whence: str = "") -> str:
    """The dial softer than the model at `edge` (mm/N, `where` the model's state there): what it omits, each with the
    stiffness that alone would make up `gap` (mm/N, `whence` where it is counted from), and what a dial reads that the
    model doesn't (`_out_of_range`'s words, shared with the small-swing refusal)."""
    from aicad.kits.structure.kernel.stiffness_report import play_along

    force = dial.force.value
    _, play_words = play_along(loop, node, decl, c)
    play = f"play ({'; '.join(play_words)})" if play_words else "play"
    omitted = _omits(node, loop, decl, c, gap)
    return (f"The dial moved {um_text(dial.moved.value)} at {force:.3g}N, where the model moves at most "
            f"{um_text(edge * force)} {where}; what it omits, each with the stiffness that alone would make up{whence} the "
            f"{um_text(gap * force)}: {'; '.join(omitted) or 'none'}; and what a dial reads that the model doesn't: {play}, "
            f"the bench and the dial's own stand (set the dial on the work, not the bench). Add the term the machine "
            f"has (Spindle(..., stiffness=), Nema(..., holding=))")


def _stiffer(node, loop, decl, dial, c: int, k: int, edge: float, where: str, sol1, f: float) -> str:
    """The dial stiffer than the model at `edge` (mm/N, `where` the model's state there): the model reads a term too
    soft (its largest non-joint terms at the centre, `sol1`), or the dial reads another loop (`_out_of_range`'s words,
    shared with the small-swing refusal)."""
    from aicad.kits.structure.kernel.stiffness_report import contributions, play_along

    force = dial.force.value
    _, play_words = play_along(loop, node, decl, c)
    play = f"play ({'; '.join(play_words)})" if play_words else "play"
    parts = contributions(sol1, c, f, {b: t.key for t in loop.terms.values() for b in t.beams}, loop.springs[k],
                           [key for key, _ in loop.plates])
    top = [key for key, _ in sorted(parts.items(), key=lambda kv: -kv[1]) if key not in joint_keys(loop)][:3]
    omitted = _omits(node, loop, decl, c, 0.0)
    return (f"The dial moved {um_text(dial.moved.value)} at {force:.3g}N, where the model moves at least "
            f"{um_text(edge * force)} {where}: it reads a term too soft (its largest others at the centre: "
            f"{', '.join(top) or 'none'}), or the dial isn't reading the loop the check models. What it omits would "
            f"only move the tip more ({'; '.join(omitted) or 'none'}), as would what a dial reads that the model "
            f"doesn't: {play}, the bench. Check where the dial and the push sit")


def _out_of_range(node, loop, decl, dial, c: int, k: int, estimate: float, edge: float, target: float, sol1,
                  f: float) -> str:
    """`calibration-out-of-range`'s words: the factor, "the model misses a term", the omitted terms with their
    break-evens, and what a dial reads that the model doesn't."""
    way = along_words(dial.along)
    factor = f"×{estimate:.3g}" if estimate < math.inf else "more than any factor gives"
    head = (f"tip_ok measured= {way}: the dial at {loop.poses[k][0]} needs the joints {factor} (the shares' "
            f"first-order estimate), outside {RANGE[0]:g} to {RANGE[1]:g}: the model misses a term. ")
    if target > edge:  # the dial softer than the model with its joints at 0.3x: a compliance the model leaves out
        return head + _softer(node, loop, decl, dial, c, edge, f"with its joints at {RANGE[0]:g}x their centres",
                              target - edge) + ", or check it without measured="
    return head + _stiffer(node, loop, decl, dial, c, k, edge, f"with its joints at {RANGE[1]:g}x their centres",
                           sol1, f) + ", or check it without measured="


def _blind(node, loop, decl, dial, c: int, k: int, head: str, c1: float, sol1, f: float) -> str:
    """A dial that can't calibrate the joints (`bad-check-args`: `head` says why, their swing under `SWING` of its
    divisions or no share of the tip's motion), and where its reading sits against the model's band at the dial's
    pose (every term at its stiff end, then its soft end, the cutter at its own stiffness): outside it, the gap and
    what the model omits (`calibration-out-of-range`'s words), its break-evens from the centre (`c1`); inside, that
    the dial agrees with the model there but can't narrow it."""
    way = along_words(dial.along)
    force, res = dial.force.value, dial.resolution.value

    def end(e):
        sol = solve_pose(node, loop, decl, k, lambda key: e, own=True)
        if not solved(sol, c):
            return math.inf, sol
        from aicad.kits.structure.kernel.stiffness_report import placed_load

        u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
        return float(u @ placed_load(node, decl, c)) / f, sol

    stiff, _ = end("stiff")
    soft, _ = end("soft")
    target = dial.moved.value / force
    low, high = (dial.moved.value - res) / force, (dial.moved.value + res) / force
    band = f"{um_text(stiff * force)}–{'a mechanism' if soft == math.inf else um_text(soft * force)}"
    if low > soft:  # its whole division past the soft end: the model misses a term
        return (head + f"Its reading lies outside the model's band ({band} at {force:.3g}N {way} at "
                f"{loop.poses[k][0]}), {um_text((target - soft) * force)} beyond its soft end: the model misses a term. "
                + _softer(node, loop, decl, dial, c, soft, "at its band's soft end (every term there)", target - c1,
                          ", from its centre,"))
    if high < stiff:
        return (head + f"Its reading lies outside the model's band ({band} at {force:.3g}N {way} at "
                f"{loop.poses[k][0]}), {um_text((stiff - target) * force)} under its stiff end. "
                + _stiffer(node, loop, decl, dial, c, k, stiff, "at its band's stiff end (every term there)", sol1, f))
    return (head + f"Its reading lies within the model's band ({band} at {force:.3g}N {way} at {loop.poses[k][0]}): "
            f"the dial agrees with the model there, but can't narrow its band")
