"""`tip_ok(..., measured=)` (R3 spec §5): a dial test of the built machine scales the joint terms, and only them, by
one factor s, their stiffness at every rotation row their band's centre leaves finite.

**What it scales.** The joints the model is least sure of (`JOINTS`: face-to-face, bracket and bounded joints), never
a `given` one (`Bracket(stiffness=)`: a coupon's figure is a measurement already). A check with none on its loop, or
whose joints don't move the tip along the dial's direction at its pose, is refused `bad-check-args`.

**The fit.** With every other term at its band's centre and the cutter at its own stiffness (a dial's push is static:
no cut's peak), the tip's compliance along the dial's direction at its pose, `compliance(s)`, falls as s rises. Its
shares at s = 1 give the first-order estimate s₀ = c_J/(c* − c_R) (c* the dial's moved/force, c_J the joints' share
of the compliance and c_R the rest's: the joints in series), and a safeguarded secant on log c against log s, inside
the bracket 0.3 to 3, refines it by re-solving (`_root`). Outside that bracket the fit is refused
`calibration-out-of-range`, an error: "the model misses a term", naming the factor, the omitted terms with the
stiffness each would need to close the gap, and what a dial reads that the model doesn't (play, the bench).

**Its interval.** The dial reads within one division: the same root at (moved ± resolution)/force, outside the bracket
if need be (s₁ unbounded when the rest of the loop alone moves more than the dial's lower reading).

**The calibrated reading** (`calibrated`): a copy of the loop whose joint terms read their centres times the interval
(stiff end s₁, centre s, soft end s₀), kind `calibrated`, every other term on its own band; the report replaces the
accuracy line by the calibration's for that direction. Working units N, mm."""
import dataclasses
import math
from dataclasses import dataclass

import numpy as np

from aicad.kernel.tip import _um, along_words, solve_pose, solved, term_energy
from aicad.structure import springs as sp
from aicad.structure.tip_data import (
    CALIBRATION as RANGE,  # spec §5: outside it, "the model misses a term"
)

JOINTS = ("joint", "bracket", "bounded")  # the terms calibration scales (`Term.cls`)
# the root's: |log c(s) − log c*| under TOL (a dial reads 3 figures at best), or a step in log s under STEP. On the
# router a solve's rounding, read through the joints' 5% of its compliance, dithers s in its sixth figure (R3 Task 8's
# probe: 50 solves a fit to 1e-8, against 25 to these)
TOL, STEP = 1e-7, 1e-6
WIDE = (1e-4, 1e4)  # how far the interval's roots are sought past the bracket


class CalibrationError(Exception):
    """A dial the check can't take: `code` (`bad-check-args`, `calibration-out-of-range`) and `message`."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.message, self.code = message, code


@dataclass
class Fit:
    """One direction's calibration: `direction` (its load's index), `pose` (the dial's, an index of the loop's), the
    `dial`, the factor `s` and its interval `lo` to `hi` (inf: unbounded), the shares' first-order estimate, the
    joint terms it scaled (`keys`) and the solves it took."""

    direction: int
    pose: int
    dial: object
    s: float
    lo: float
    hi: float
    estimate: float
    keys: list
    solves: int = 0

    def line(self, loop) -> str:
        """The report's line, in the accuracy line's place."""
        d = self.dial
        hi = "unbounded" if self.hi == math.inf else f"{self.hi:.3g}"
        names = ", ".join(self.keys[:3]) + (f" and {len(self.keys) - 3} more" if len(self.keys) > 3 else "")
        return (f"calibrated: joints ×{self.s:.3g} ({self.lo:.3g} to {hi}) their centres' stiffness, from a dial of "
                f"{_um(d.moved.value)} at {d.force.value:.3g}N {along_words(d.along)} at {loop.poses[self.pose][0]} "
                f"(±{_um(d.resolution.value)}, its resolution): {names} read calibrated, every other term on its own "
                f"band; the dial's reading includes play and the bench, which the joints now carry")


def joint_keys(loop) -> list:
    """The loop's terms calibration scales: its joints, never a given one."""
    return [t.key for t in loop.terms.values() if t is not None and t.cls in JOINTS and t.kind != "given"]


def _times(k: tuple, s: float) -> tuple:
    """A joint's stiffness with each finite rotation row times `s` (its translations, rigid and free rows kept)."""
    return tuple(v * s if d >= 3 and 0 < v < math.inf else v for d, v in enumerate(k))


def _rebanded(loop, keys: list, band_of, kind_of=None) -> object:
    """A copy of `loop` whose joint springs of `keys` read `band_of(band)` (each spring once: they are shared between
    poses), and whose terms of `keys` read `kind_of(term)` (None: as they are). The frame, its reductions and every
    other spring shared."""
    done: dict = {}

    def swap(s):
        if s.term not in keys or s.band is None:
            return s
        if id(s) not in done:
            done[id(s)] = dataclasses.replace(s, band=band_of(s.band))
        return done[id(s)]

    terms = dict(loop.terms)
    if kind_of is not None:
        for key in keys:
            terms[key] = kind_of(terms[key])
    return dataclasses.replace(loop, springs=[[swap(s) for s in pose] for pose in loop.springs], terms=terms)


def scaled(loop, keys: list, s: float):
    """`loop` with its joints of `keys` at `s` times their centres at every end (the fit's)."""
    def band(b):
        k = _times(b.centre, s)
        return sp.Band(k, k, k, b.kind, b.model, b.sources)

    return _rebanded(loop, keys, band)


def calibrated(loop, fit: Fit):
    """The calibrated reading: `loop` with its joints at their centres times `fit`'s interval, stiff end `hi`, centre
    `s`, soft end `lo`, each kind `calibrated` and its words saying so; every other term on its own band."""
    hi = "unbounded" if fit.hi == math.inf else f"{fit.hi:.3g}"
    words = f"calibrated ×{fit.s:.3g} ({fit.lo:.3g} to {hi}) from the dial {along_words(fit.dial.along)}"

    def band(b):
        return sp.Band(_times(b.centre, fit.hi), _times(b.centre, fit.s), _times(b.centre, fit.lo), "calibrated",
                       f"{b.model}; {words}", b.sources)

    def term(t):
        return dataclasses.replace(t, kind="calibrated", model=f"{t.model}; {words}",
                                   short=f"{t.short or t.key}, {words}", uncertain=fit.lo < fit.hi)

    return _rebanded(loop, fit.keys, band, term)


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
    log c against log s from `guess`, falling back to bisection wherever a step leaves the bracket."""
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
    for _ in range(80):
        f1 = g(x1)
        if abs(f1) < TOL or xb - xa < STEP or abs(x1 - x0) < STEP:
            return math.exp(x1)
        if f1 > 0:
            xa, fa = x1, f1
        else:
            xb, fb = x1, f1
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0) if f1 != f0 else (xa + xb) / 2
        if not xa < x2 < xb:
            x2 = (xa + xb) / 2
        x0, f0, x1 = x1, f1, x2
    return math.exp(x1)


def fit(node, loop, decl, dial) -> Fit:
    """The joints' factor for `dial` (the module's docstring): `CalibrationError` where the check can't take it."""
    c = next(i for i, (label, _, _) in enumerate(decl.loads) if label == dial.along)
    k = dial_pose(loop, dial)
    way = along_words(dial.along)
    keys = joint_keys(loop)
    if not keys:
        raise CalibrationError(f"tip_ok measured= {way}: the loop has no joint term to calibrate (calibration scales the "
                               f"joints only: face-to-face, bracket and bounded joints; this loop's are rigid, given or "
                               f"none): check it without measured=, or state what you measured as the part's own "
                               f"stiffness (Spindle(..., stiffness=), Nema(..., holding=), Bracket(..., stiffness=))",
                               "bad-check-args")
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
                from aicad.kernel.tip_report import _dir

                d = _dir(node, decl, c)
            u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
            memo[s] = (float(u @ d) / f, sol)
        return memo[s]

    def comp(s):
        return solve(s)[0]

    target = dial.moved.value / dial.force.value
    c1, sol1 = solve(1.0)
    energy = term_energy(loop, sol1, c, loop.springs[k])
    cj = sum(2 * energy.get(key, 0.0) for key in keys) / f / f
    if not cj > 1e-9 * abs(c1):
        raise CalibrationError(f"tip_ok measured= {way}: the loop's joints ({', '.join(keys[:3])}) don't move the tip "
                               f"{way} at the dial's pose ({loop.poses[k][0]}), so a dial there can't calibrate them: "
                               f"measure along a direction they carry, or check it without measured=", "bad-check-args")
    cr = c1 - cj
    estimate = cj / (target - cr) if target > cr else math.inf
    lo_c, hi_c = comp(RANGE[0]), comp(RANGE[1])
    if not hi_c <= target <= lo_c:
        raise CalibrationError(_out_of_range(node, loop, decl, dial, c, k, estimate, lo_c if target > lo_c else hi_c,
                                             target, sol1, f), "calibration-out-of-range")
    s = _root(comp, target, *RANGE, estimate)

    def at(reading: float, up: bool) -> float:
        """The interval's end at `reading` (mm): its root, sought past the bracket (`WIDE`) if need be: stiffer
        joints for a smaller reading (`up`), softer for a larger. Its first guess is the series form c = A + B/s
        through the fit and the bracket's end on that side (both solved already)."""
        want = reading / dial.force.value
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

    hi = at(dial.moved.value - dial.resolution.value, up=True)
    lo = at(dial.moved.value + dial.resolution.value, up=False)
    return Fit(c, k, dial, s, lo, hi, estimate, keys, len(memo))


def _omits(node, loop, decl, c: int, gap: float) -> list:
    """What the loop omits along direction `c`, each with the stiffness that alone would add `gap` (mm/N) to the tip
    there (where `gap` is over 0), as `tip_report._breakeven` reads them."""
    from aicad.kernel.tip_report import _dir, _k

    out = []
    d = _dir(node, decl, c)
    for what, why in loop.omitted:
        if "nose" in what:
            across = math.sqrt(max(0.0, 1 - float(d @ loop.axis) ** 2))
            if across < 0.5:
                out.append(f"{what} (radial: it does not move the tip along the tool)")
            else:
                out.append(f"{what} ({why}" + (f"; it alone would close the gap at about {_k(1 / gap)}" if gap > 0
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
            lead = dr.pair.screw.lead.value
            words += f"; it alone would close the gap at about {1 / gap / (2 * math.pi / lead) ** 2 / 1000:.3g}N·m/rad"
        out.append(words + ")")
    return out


def _out_of_range(node, loop, decl, dial, c: int, k: int, estimate: float, edge: float, target: float, sol1,
                  f: float) -> str:
    """`calibration-out-of-range`'s words: the factor, "the model misses a term", the omitted terms with their
    break-evens, and what a dial reads that the model doesn't."""
    from aicad.kernel.tip_report import _contributions, _play

    way = along_words(dial.along)
    force = dial.force.value
    factor = f"×{estimate:.3g}" if estimate < math.inf else "more than any factor gives"
    head = (f"tip_ok measured= {way}: the dial at {loop.poses[k][0]} needs the joints {factor} (the shares' "
            f"first-order estimate), outside {RANGE[0]:g} to {RANGE[1]:g}: the model misses a term. ")
    _, play_words = _play(loop, node, decl, c)
    play = f"play ({'; '.join(play_words)})" if play_words else "play"
    if target > edge:  # the dial softer than the model with its joints at 0.3x: a compliance the model leaves out
        gap = target - edge
        omitted = _omits(node, loop, decl, c, gap)
        return (head + f"The dial moved {_um(dial.moved.value)} at {force:.3g}N, where the model moves at most "
                f"{_um(edge * force)} with its joints at {RANGE[0]:g}x their centres; what it omits, each with the "
                f"stiffness that alone would make up the {_um(gap * force)}: {'; '.join(omitted) or 'none'}; and what "
                f"a dial reads that the model doesn't: {play}, the bench and the dial's own stand (set the dial on the "
                f"work, not the bench). Add the term the machine has (Spindle(..., stiffness=), Nema(..., holding=)), "
                f"or check it without measured=")
    parts = _contributions(sol1, c, f, {b: t.key for t in loop.terms.values() for b in t.beams}, loop.springs[k],
                           [key for key, _ in loop.plates])
    top = [key for key, _ in sorted(parts.items(), key=lambda kv: -kv[1]) if key not in joint_keys(loop)][:3]
    omitted = _omits(node, loop, decl, c, 0.0)
    return (head + f"The dial moved {_um(dial.moved.value)} at {force:.3g}N, where the model moves at least "
            f"{_um(edge * force)} with its joints at {RANGE[1]:g}x their centres: it reads a term too soft (its "
            f"largest others at the centre: {', '.join(top) or 'none'}), or the dial isn't reading the loop the check "
            f"models. What it omits would only move the tip more ({'; '.join(omitted) or 'none'}), as would what a "
            f"dial reads that the model doesn't: {play}, the bench. Check where the dial and the push sit, or check "
            f"it without measured=")
