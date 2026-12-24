"""The rigid sweep's entry and its grid (`aicad.kernel.measure`): `_rigid_sweep` sweeps one declaration, through its
bands (`kernel.measure.sweep`) or, for several axes, over the grid of their poses (`_grid_sweep`, a cable's box of
poses `_strung_box`, and lines of poses grouped by axis); `Swept` (`_swept`) sweeps each of its declarations."""

import bisect
import dataclasses
import itertools
import math
from dataclasses import dataclass

import numpy as np
from OCP.gp import gp_Pnt
from OCP.TopLoc import TopLoc_Location

from aicad import flexible
from aicad.checks import FAIL, PASS, CheckResult, RigidSweep, Shift, Swept, short_name
from aicad.core.graph import ModelError
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.units import fresh, rel
from aicad.kernel.measure.base import TOUCH_EPS, _mm3, _own_message, check_result, unit_of, units_of
from aicad.kernel.measure.distance import _TIE_DIGITS, _extrema, midpoint, node_axis, pairs_between, placed_unit
from aicad.kernel.measure.sweep import (
    _broken, _strung_hint, motion_trsf, REFINE, _rolled_units, Sample,
    step_moves, _sweep_with_bands, _turns,
)
from aicad.kernel.flexible_body import BandBroken, strung
from aicad.kernel.measure.strung import MOTION_SAFETY, _line_moved, _line_points
from aicad.kernel.measure.sweep_bands import Bands, _pair_units
from aicad.kernel.measure.sweep_bounds import _piece_edge
from aicad.kernel.measure import sweep  # its `_second_reading`, read through the module: one to patch
from aicad.core.wording import and_list as _listed_names


HEAVY = "heavy"
MEDIUM_STEPS = 12  # check levels: medium reads 12 steps per coordinate (both ends: 13), or the declared steps if fewer


def _turning(decl: RigidSweep) -> bool:
    """Whether any unit of `decl` turns as it steps (a gear's spin) or rides a follower: heavy reads those pairs at its
    samples only (`sweep._refines`), never between them."""
    return bool(decl.followers) or any(_turns(m) for _, motions in decl.steps for _, m in motions)


def _picked(n: int) -> list[int]:
    """Medium's step indices of a sweep of `n` + 1 steps: `MEDIUM_STEPS` + 1 of them evenly (both ends), all when
    there are no more."""
    if n <= MEDIUM_STEPS:
        return list(range(n + 1))
    return sorted({round(k * n / MEDIUM_STEPS) for k in range(MEDIUM_STEPS + 1)})


def _rest(decl: RigidSweep) -> float | None:
    """The rest pose's t (`RigidSweep.rest_t`) where a lighter form reads it (and heavy, as a step: `_with_rest`): one
    of heavy's steps, or a sweep heavy proves between its steps (no unit turning, no follower: those pairs heavy reads
    at its samples alone, so a touch between them would be one heavy never sees); else None."""
    rest = decl.rest_t
    if rest is None or decl.between is None:
        return None
    return rest if any(abs(rest - t) <= 1e-9 for t in decl.ts) or not _turning(decl) else None


def _with_rest(decl: RigidSweep) -> RigidSweep:
    """`decl` with its rest pose (`_rest`) read exactly as a step of its own when none of its steps is there: heavy's,
    so it reads every pose a lighter form reads (spec §2). Its bisection alone stops at `REFINE` of stroke and never
    starts from a touch the slack parts, so a touch microns long at the rest pose (two pins built tangent) would pass
    heavy while fast and medium failed on it."""
    rest = _rest(decl)
    if rest is None or len(decl.ts) != len(decl.steps) or any(abs(rest - t) <= 1e-9 for t in decl.ts):
        return decl
    k = bisect.bisect(decl.ts, rest)
    return dataclasses.replace(decl, steps=(*decl.steps[:k], decl.between(rest), *decl.steps[k:]),
                               ts=(*decl.ts[:k], rest, *decl.ts[k:]))


def _rest_of(slide) -> float | None:
    """The t of a slide's (or a box's axis's) built position along its range: a line's `rest_t`."""
    return (slide.at - slide.lo) / (slide.hi - slide.lo) if slide.hi != slide.lo else None


def _sampled(decl: RigidSweep, form: str) -> tuple[RigidSweep, str]:
    """`decl` at a lighter form (check levels spec §3), sampled, never bisected (`between` dropped), and the words its
    pass leads with. A lower level may miss a clash, never invent one: every pose read is a pose of the motion
    heavy sweeps, and a touch at it is a touch.

    - fast: the steps at t = 0, the rest pose (`_rest`) and 1. A gear's samples (no `between`): its first (the built
      pose) and last.
    - medium: `MEDIUM_STEPS` + 1 of the declared steps, evenly (all, when fewer), and fast's rest pose: heavy's own
      samples, and what fast reads."""
    steps, ts = list(decl.steps), list(decl.ts)
    if decl.between is None or len(ts) != len(steps):  # a gear's samples: from where it is built
        keep = _picked(len(steps) - 1) if form == "medium" else sorted({0, len(steps) - 1})
        lead = (f"clear at {len(keep)} of its samples" if form == "medium" else
                "clear at the built pose" + (" and the last sample" if len(keep) > 1 else ""))
        return dataclasses.replace(decl, steps=tuple(steps[i] for i in keep), ts=(), between=None), lead
    want = [ts[i] for i in _picked(len(steps) - 1)] if form == "medium" else [0.0, 1.0]
    rest = _rest(decl)
    if rest is not None and all(abs(rest - t) > 1e-9 for t in want):
        want = sorted([*want, rest])
    out, got = [], []
    for t in want:
        i = next((i for i, x in enumerate(ts) if abs(x - t) <= 1e-9), None)
        out.append(steps[i] if i is not None else decl.between(t))
        got.append(ts[i] if i is not None else t)
    if form == "medium":
        lead = f"clear at {len(want)} poses, not swept between them"
    else:
        lead = "clear at the rest and end poses" if len(want) == 3 else "clear at the end poses"
    return dataclasses.replace(decl, steps=tuple(out), ts=tuple(got), between=None), lead


def _formed(result: CheckResult, form: str, lead: str) -> CheckResult:
    """A lighter form's result said as that form's: a pass leads with what it read, a failure names its form (its
    pose and parts are the sampled step's)."""
    if result.passed:
        return dataclasses.replace(result, message=f"{lead} ({form}): {result.message}")
    return dataclasses.replace(result, message=f"{result.message} ({form}: found at a sampled pose)")


def _threaded(node: Built, decl: RigidSweep, result: CheckResult) -> CheckResult:
    """A passing sweep's threads, held over its travel (`kernel.thread_travel`, which reads the relations: they read this
    package)."""
    from aicad.kernel.thread_travel import over_sweep

    return over_sweep(node, decl, result) if result.passed else result


def _rigid_sweep(node: Built, decl: RigidSweep, shared: dict | None = None, form: str = HEAVY) -> CheckResult:
    """`_sweep_with_bands`, after the kernel resolves a belt train's direction (G2b fix round 1 I1,
    `RigidSweep.resolve`: each link's sign measured, `FlexibleBody.drives`, named at the message's end), and
    with each re-solved belt checked at every step first (I2): a step where its path cannot be solved, or (no wrap
    moving) that would stretch an open belt, fails the stroke there, unless a part touches before it (the steps
    before it swept). Two slides' rectangle (`decl.grid`) is `_grid_sweep`'s; `shared` is its lines' store of
    bands (`Bands`)."""
    if decl.grid is not None:
        result = _grid_sweep(node, decl) if form == HEAVY else _coarse_grid(node, decl, form)
        return _threaded(node, decl, result)
    note = ""
    if decl.resolve is not None:
        signs = {}
        for belt, pulley, moving, along, part in decl.belt_links:
            sign, said = flexible.body(belt).drives(node, belt, pulley, moving, along)
            signs[part], note = sign, note + said
        try:
            decl = decl.resolve(signs)
        except AicadError as err:  # a stroke the measured direction takes off its slide's range: say which way
            return check_result(node, decl, FAIL, f"{decl.label}: {_own_message(err, node.part.path)}{note}",
                           code=err.code)
    if form != HEAVY and decl.steps and decl.pairs:  # (none: refused as heavy refuses it, `sweep_samples`)
        decl, lead = _sampled(decl, form)  # resolved (no `resolve` left): read by heavy's own steps, sampled
        result = _rigid_sweep(node, decl, shared)
        if note:
            result = dataclasses.replace(result, message=result.message + note)
        return _formed(result, form, lead)
    decl = _with_rest(decl)  # heavy reads the rest pose too: every pose a lighter form reads
    bands, broken = Bands(node, decl, shared), None
    if decl.belts or _rolled_units(decl):  # a rolled body past its range (a chain's stroke) fails there too
        stepped = [(label, step_moves(node, decl, motions)) for label, motions in decl.steps]
        bands.stepped = (decl.steps, stepped)  # W3 speed pass: the sweep reads the same moves (`sweep_samples`)
        found = bands.first_broken(stepped)
        if found is not None:
            k, broken = found
            if k == 0:
                return _broken(node, decl, broken, note)
            decl = dataclasses.replace(decl, steps=decl.steps[:k], ts=decl.ts[:k])  # the steps before it
    try:
        result = _sweep_with_bands(node, decl, bands)
    except BandBroken as broke:  # a bisection's probe where the belt cannot be
        return _broken(node, decl, broke, note)
    if broken is not None and result.status == PASS:
        return _broken(node, decl, broken, note)
    result = _threaded(node, decl, result)
    return dataclasses.replace(result, message=result.message + note) if note else result


GRID_EPS = 0.01  # mm: a pair's lines lie at least this much less than its combined width apart


def built_extent(node: Built, decl: RigidSweep, part, units: dict, v: tuple) -> tuple[float, float]:
    """`part`'s extent along `v` (world), as built: its units' boxes' corners projected."""
    lo, hi = math.inf, -math.inf
    for unit in units_of(unit_of(node, part, decl)):
        box = placed_unit(units, unit).box_at(None)
        a, b = box.CornerMin(), box.CornerMax()
        for c in ((x, y, z) for x in (a.X(), b.X()) for y in (a.Y(), b.Y()) for z in (a.Z(), b.Z())):
            d = sum(p * q for p, q in zip(c, v))
            lo, hi = min(lo, d), max(hi, d)
    return lo, hi


def grid_band(across, ia: tuple, ib: tuple, s: float) -> tuple[float, float] | None:
    """The positions of `across` (mm along it, within its range) at which a pair's boxes overlap along it, `(p0, p1)`,
    or None where they never do: `ia`, `ib` the pair's extents along `across` as built, `s` how `across` moves a
    relative to b (+1, -1, a half: R1's drag chain loop; 0 neither: None)."""
    if not s:
        return None
    d0, d1 = sorted(((ib[0] - ia[1]) / s, (ib[1] - ia[0]) / s))
    p0, p1 = max(across.lo, across.at + d0), min(across.hi, across.at + d1)
    return (p0, p1) if p0 <= p1 else None


def grid_gap(across, ia: tuple, ib: tuple, s: float) -> float:
    """The least gap between a pair's extents along `across` over its whole range (mm; 0 where they overlap): `ia`,
    `ib` as built, `s` how `across` moves a relative to b. A lower bound on the pair's distance throughout (a
    pair that never meets says how near it comes)."""
    gaps = []
    for p in (across.lo, across.hi):
        d = s * (p - across.at)
        gaps.append(max(ib[0] - (ia[1] + d), (ia[0] + d) - ib[1], 0.0))
    return min(gaps)


def grid_lines(across, ia: tuple, ib: tuple, s: float, bends: bool, widen: tuple = (0.0, 0.0)) -> list[float]:
    """A pair's lines along one slide of a box (G2b Task 9 fix round 1; R1): positions of `across` (mm along it) at
    which the kernel sweeps another slide's whole range. `ia`, `ib` the pair's extents along `across` as built, `s` how
    `across` moves a relative to b (+1, -1; 0 neither). Where they can touch, their boxes overlap along `across`
    (`grid_band`): a band of positions at most their combined width wide (the Minkowski difference's extent). `s`
    may be a half (R1: a drag chain's loop, at half its slide's speed): the band is then twice as long. Lines at the
    middles of k equal parts of the band, k odd (one at its middle, where parts centred in their boxes meet) and enough
    that the lines lie under the width less `GRID_EPS` apart; a band cut short by the range adds the range's end (a
    region cut there reaches it). With one slide swept across a band (G2b's rectangle), a region where the pair
    touches that spans the band's width is crossed by a line. A belt `across` bends (`bends`) adds both ends of the
    range: its band is its loop less the gap between its clamps, which moves with the slide, so every point of the
    loop is present at one end or at neither. `widen`: how far a's extent reaches further, low and
    high, as other slides along the same line move it (the band only: the lines' spacing is the pair's width)."""
    lines: list[float] = []
    band = grid_band(across, (ia[0] + widen[0], ia[1] + widen[1]), ib, s)
    if band is not None:
        p0, p1 = band
        width = (ia[1] - ia[0]) + (ib[1] - ib[0])
        k = max(1, math.ceil((p1 - p0) / max(width - GRID_EPS, GRID_EPS)))
        k += 1 - k % 2
        lines = [p0 + (j + 0.5) * (p1 - p0) / k for j in range(k)]
        lines += [p for p in (across.lo, across.hi) if abs(p - p0) < 1e-9 or abs(p - p1) < 1e-9]
    if bends:
        lines += [across.lo, across.hi]
    return sorted({round(p, 9) for p in lines})


SQUARE_EPS = 1e-6  # |cos| between two slides of a box taken as square (B5 minor: the band filters need it)
PARALLEL_EPS = 1e-9  # 1 - |cos| between two slides of a box taken as along one line (B6 (a))


def _grid_vectors(node: Built, grid) -> list[tuple]:
    """Each slide of a box's world direction, as built (A1: in its own assembly's axes, placed)."""
    vs = []
    for slide in grid.slides:
        move = motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        vs.append((move.X(), move.Y(), move.Z()))
    return vs


def _square(node: Built, decl: Swept) -> None:
    """Refuse a box whose slides are neither square to each other nor along one line (B5 minor;,
    B6 (a): two carriages on one rail are swept along their relative travel, `_grouped_sweep`): each pair's lines and
    bands are read across each slide as built, and another slide's travel changes a part's extent across it unless
    the two are square, so the lines would miss where the pair meets."""
    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        vs = _grid_vectors(node, sweep.grid)
        for i, j in itertools.combinations(range(len(vs)), 2):
            cos = sum(p * q for p, q in zip(vs[i], vs[j]))
            if SQUARE_EPS < abs(cos) < 1 - PARALLEL_EPS:
                a, b = (short_name(sweep.grid.slides[k].part) for k in (i, j))
                off = math.degrees(math.asin(min(1.0, abs(cos))))  # how far off square, not the angle
                raise ModelError(f"turns: {a}'s and {b}'s slides are not square to each other ({off:.3g}deg off "
                                 f"square): a box of slides reads each pair's lines across each slide as built, which "
                                 f"holds for square slides (or slides along one line) alone: give them square "
                                 f"directions (Slide along=), or sweep each on its own, mech.turns_ok(self, slide), which "
                                 f"checks each against the other where it is built, not the two moving together",
                                 path=node.part.path, code="bad-check-args", source=decl.source)


def _once(node: Built, decl: Swept) -> None:
    """Refuse two slides of a box along one line (world) that move one part, neither carrying the other:
    `mech.turns_ok` merges them into one axis when both are in one assembly's axes
    (`kits.mech.checks._together`); from two assemblies' axes they would be swept as two, their ranges summed."""
    from aicad.mechanism.moving import leaf_parts, moves_slide
    from aicad.mechanism.moving import ONCE

    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        slides, vs = sweep.grid.slides, _grid_vectors(node, sweep.grid)
        for i, j in itertools.combinations(range(len(vs)), 2):
            a, b = slides[i], slides[j]
            if 1 - abs(sum(p * q for p, q in zip(vs[i], vs[j]))) > PARALLEL_EPS or moves_slide(a, b) != moves_slide(b, a):
                continue
            ids = {id(p) for p in leaf_parts(b.moving)}
            moved = next((p for p in leaf_parts(a.moving) if id(p) in ids), None)
            if moved is not None:
                raise ModelError(f"turns: {short_name(a.part)} and {short_name(b.part)} move {short_name(moved)} "
                                 f"along the same line, neither carrying the other, declared in two assemblies' axes "
                                 f"(turns takes them as one axis only from one): {ONCE}",
                                 path=node.part.path, code="bad-check-args", source=decl.source)


def _parallel(vs) -> list[list[int]]:
    """A box's slides grouped by line (B6 (a)): each group the indices of slides along one line (parallel,
    either way), in order of their first slide."""
    groups: list[list[int]] = []
    for i, v in enumerate(vs):
        home = next((g for g in groups if 1 - abs(sum(p * q for p, q in zip(vs[g[0]], v))) <= PARALLEL_EPS), None)
        if home is None:
            groups.append([i])
        else:
            home.append(i)
    return groups


@dataclass
class _Axis:
    """One line of a pair's box (B6 (a)): a slide (`slides` one index, its own positions), or slides along
    one line (two carriages on one rail), its coordinate their relative travel `d` = Σ coef·(p - at) along the
    first's direction, `lo` to `hi` (0 as built); `lines` the pair's positions of it at which others are swept."""

    slides: tuple
    coef: tuple
    lo: float
    hi: float
    at: float
    lines: list
    skip: bool = False
    relative: bool = False  # `d`, a pair's travel along a line, even with one slide on it

    def realize(self, x: float, grid) -> dict:
        """Each of its slides' position (mm along it) at the coordinate `x`: a slide's own; along one line, from the
        end of each that gives the least travel, each slide in turn moved to its other end until `x` is reached."""
        if len(self.slides) == 1 and not self.relative:
            return {self.slides[0]: x}
        out, left = {}, x - self.lo
        for i, c in zip(self.slides, self.coef):
            sl = grid.slides[i]
            start, end = (sl.lo, sl.hi) if c * (sl.lo - sl.at) <= c * (sl.hi - sl.at) else (sl.hi, sl.lo)
            full = abs(c) * abs(end - start)
            step = min(max(left, 0.0), full)
            out[i] = start + (step / abs(c) if c else 0.0) * (1 if end >= start else -1)
            left -= step
        return out


CELL_POSES = 20_000  # cells a cable's box (`_strung_box`) reads at most before it gives up, failing (never a pass)
BOX_SOLVES = 4096  # poses whose solves a cable's box keeps at once, the last asked for
# mm of each slide: a cell across a jump of the cable's shape (a span that can't turn at some of its poses, drawn as
# its chord) is cut down to this half-width, its centres read, then taken as apart (Decision 3's window narrower
# than a step: cables_ok's turn names the span)
JUMP_FLOOR = 0.25


READINGS = 65536  # W3 speed pass: a cable box's readings kept for reuse (`_strung_box`), the last made


def _trsf_key(t) -> tuple | None:
    """A transform's exact values (its form, scale and 3x4 matrix), a key for readings made under it; None for None."""
    if t is None:
        return None
    return (int(t.Form()), t.ScaleFactor(), *(t.Value(i, j) for i in (1, 2, 3) for j in (1, 2, 3, 4)))


def _bent_strung(grid, a, b) -> bool:
    """Whether `a` or `b` is a cable some slide of the box bends (soundness 1): its shape at a pose
    inside the box is not one of its shapes on the lines of the others' positions (G2b's argument, every point of a
    belt's loop present at one end of the range or at neither, is a band's), so the pair is proved over the whole box
    (`_strung_box`)."""
    return any(strung(p) and any(p is x for x in grid.bent[i]) for p in (a, b) for i in range(len(grid.slides)))


def _speed(grid, part, i: int) -> float:
    """How far `grid.slides[i]` moves any point of `part`, per mm of its travel, at most: a cable or a belt it bends 2
    (its points no faster than its fastest holder, doubled as a re-solved band's bound is: G2b, `_both_move`), a part
    it moves (a band it moves whole, a drag chain's loop: its moving end goes with the carriage) 1, else 0."""
    if any(part is x for x in grid.bent[i]):
        return 2.0
    return 1.0 if grid.moves(part, i) else 0.0


def _box_distances(points, box) -> "np.ndarray":
    """Each point's distance to an axis-aligned box (`Bnd_Box`), 0 inside it."""
    if box.IsVoid():
        return np.full(len(points), math.inf)
    lo, hi = box.CornerMin(), box.CornerMax()
    low, high = np.array([lo.X(), lo.Y(), lo.Z()]), np.array([hi.X(), hi.Y(), hi.Z()])
    return np.linalg.norm(np.maximum(np.maximum(low - points, points - high), 0.0), axis=1)


def _placement(t) -> tuple:
    """A transform's `(vectorial part, translation)` as arrays; the identity's for None."""
    if t is None:
        return np.eye(3), np.zeros(3)
    m, v = t.VectorialPart(), t.TranslationPart()
    return np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]), np.array([v.X(), v.Y(), v.Z()])


def _chorded(solved, unread=frozenset()) -> tuple:
    """Whether each free span of a solved cable can't turn (drawn as its chord), in order; but those in `unread` (W1
    the spans `_strung_box`'s pairs all leave out)."""
    return tuple(f.span is None for f in solved.free if f.index not in unread)


def _strung_box(node: Built, decl: RigidSweep, a, b, units: dict, shared: dict):
    """A pair with a cable some slide of the box bends (`_bent_strung`), proved apart over the whole box of its slides
    (soundness 1: G2b's lines missed a post the cable meets on a 5mm patch between them). The box is
    cut into cells, each read at its centre: the cable re-solved there (`Bands`), and each point of its centre line
    (`_line_points`) taken as far from the other as its span is (its pieces' centre lines' distance less its
    radius, else their boxes' gap) or as the point is from the other's box (a point between two read: the nearer,
    less half their spacing), less how far it moves within the cell. That is measured at the cell's lattice (its
    corners and its edges' and faces' middles) and taken `MOTION_SAFETY` times over: the least of the cable's own
    motion plus the most the other moves (`_speed`), and, when the slides shift the other whole (a part, not a band
    re-solved), the cable's motion less the other's shift, pose by pose (a part on the head beside the
    cable's moving end barely moves past it, and the sum failed it over the whole box). A cell whose every point
    stays clear so is proved; else it is cut in three across the slide that moves the pair most, down to `REFINE` (a
    continuous sweep's floor), or, across a jump of the cable's shape (a span that can't turn at some of its poses
    and turns at others, drawn as its chord: no bound holds across that), to `JUMP_FLOOR`. `(failure, nearest,
    cells, solved, jumped)`: the first touch found, a `CheckResult` (None: proved); the nearest reading `(distance,
    label, where, a path, b path)`; how many cells were read, and poses solved (a cell's lattice too); how many cells
    were taken as apart across a jump. Past `CELL_POSES` cells, a failure that names the nearest (never a pass). The
    last `BOX_SOLVES` poses' solves are kept (every one was, 2.3GB on a three-slide box); one dropped is
    solved again if asked (the same solve: a solve is a function of its pose)."""
    import heapq

    grid = decl.grid
    m = len(grid.slides)
    lo, hi = [s.lo for s in grid.slides], [s.hi for s in grid.slides]
    cable, other = (a, b) if strung(a) else (b, a)
    speed = [_speed(grid, a, i) + _speed(grid, b, i) for i in range(m)]
    others = [_speed(grid, other, i) for i in range(m)]

    def pose(p):
        at, _, _ = grid.line(0, tuple(p[1:]))
        return at((p[0] - lo[0]) / (hi[0] - lo[0]) if hi[0] > lo[0] else 0.0)

    line = RigidSweep(steps=(), pairs=((a, b),), between=pose, belts=tuple(x for x in decl.belts if x is a or x is b),
                      fix=decl.fix, source=decl.source, name=decl.name, allow=decl.allow)
    store = {k: shared.setdefault(k, {}) for k in ("rolled_memo", "pipes", "piece_units")}
    if "rolled" in shared:
        store["rolled"] = shared["rolled"]
    bands = Bands(node, line, store)
    name = rel(node, cable)
    pairs = pairs_between(unit_of(node, a, decl), unit_of(node, b, decl))
    # each pair's other unit by its path, when the slides move it whole (`_pair_units`: its own transform), else
    # None (a belt or a drag chain re-solved: its points move as no one transform moves them)
    shifted = [None if k in bands else k for k in (rel(node, (y if x.part is cable else x).part) for x, y in pairs)]
    away = [(y if x.part is cable else x).part for x, y in pairs]
    left: list = []  # each pair's spans clear reads against its other part (`Bands.cleared`), and
    # the spans no pair reads; read once, its spans the same at every pose
    clear, axis = decl.clear.value, node_axis(node)
    solves: dict = {}  # pose -> (the cable solved there, each pair's other's placement there or None), the last
    # `BOX_SOLVES` asked for (oldest first)
    exact: dict = {}  # pose -> {(pair, piece): its distance}, kept with its solve
    read: set = set()  # the poses whose distances were read
    nearest, cells, count, jumped = None, 0, 0, 0
    # W3 speed pass: what a pose gives the cable is the same for every pair of it in this box (a solve is a function
    # of its pose, and so are the moves, the points read off it and the body drawn from it), so the box's pairs of one
    # cable share them: pose -> [its moves, its solve, {counts: its points}, its body or None], the last `BOX_SOLVES`
    # asked for. Each pair still keeps and counts its own `solves` as before: only the work is shared.
    poses = {} if fresh() else shared.setdefault("box_poses", {}).setdefault(name, {})
    # and a piece's readings against the other, by what they read (its centre line's or its pipe's, and the other's
    # unit and both placements), whichever pose or pair asks: the same inputs, the same reading
    gaps, pipes = shared.setdefault("box_gaps", {}), shared.setdefault("box_pipes", {})

    def moves_at(p):
        hit = None if fresh() else poses.get(p)
        return hit[0] if hit is not None else step_moves(node, line, pose(p)[1])

    def forget() -> None:  # a pose's units are read once: keep a long proof's memory bounded
        bands._memo.clear()
        bands._solved.clear()
        store.get("shapes", {}).clear()

    def solve(ps) -> None:  # the poses not solved yet, at once (`StrungBody.solve_all`)
        nonlocal count
        ps = list(dict.fromkeys(ps))
        for p in ps:
            if p in solves:
                solves[p] = solves.pop(p)  # asked again: the newest
        new = [p for p in ps if p not in solves]
        if new:
            fresh = [p for p in new if p not in poses]
            if fresh:
                ats = [pose(p) for p in fresh]
                moves = [step_moves(node, line, motions) for _, motions in ats]
                found = strung(cable).solve_all(node, cable, moves, line)
                poses.update((p, [ms, f, {}, None, at[0]]) for p, f, ms, at in zip(fresh, found, moves, ats))
            for p in new:
                ms, f = poses[p][:2]
                poses[p] = poses.pop(p)  # asked again: the newest
                solves[p] = (f, [None if k is None else _placement(ms.get(k)) for k in shifted])
            count += len(new)
        while len(solves) > max(BOX_SOLVES, len(ps)):  # the oldest go (a dict keeps its order of insertion)
            gone = next(iter(solves))
            del solves[gone]
            exact.pop(gone, None)
        while len(poses) > max(BOX_SOLVES, len(ps)):
            del poses[next(iter(poses))]

    def solved(p, counts=None):
        if p not in solves:
            solve([p])
        f = solves[p][0]
        hit = None if fresh() else poses.get(p)
        if hit is None or hit[1] is not f:
            return _line_points(f, counts)
        if counts not in hit[2]:
            hit[2][counts] = _line_points(f, counts)
        return hit[2][counts]

    def drawn_at(c) -> None:
        """The body drawn at `c` (`Bands.placed`'s, which this box's bands keep only until `forget`) from the shared
        pose, when a pair of this cable drew it from the same solve; else drawn as before, and kept."""
        hit = None if fresh() else poses.get(c)
        k = (name, ("p", c))
        if hit is None or hit[1] is not solves[c][0] or k in bands._memo:
            return
        if any(s[0] == name for s in bands._shapes):  # never so in a box (its shapes go with each cell): as placed
            return
        if hit[3] is None:
            hit[3] = bands.placed(name, hit[0], ("p", c))[0]
        bands._memo[k] = (hit[3], None)

    def lefts(c) -> list:
        if not left:
            bands._solved[(name, ("p", c))] = solves[c][0]
            moves = moves_at(c)
            left.extend(bands.cleared(name, o, moves, ("p", c)) for o in away)
            left.append(frozenset.intersection(*left[:len(away)]))
        return left

    def axis_gap(p, i: int, uo, to) -> float:
        """A lower bound on piece `i`'s distance from the other at pose `p`: its centre line's (an edge, a hundred
        times faster than its pipe's faces), less its radius; 0 when a point of it lies inside the other."""
        tag, piece = solves[p][0].lines()[i]
        r = solves[p][0].swept_radii[tag]
        key = (piece, r, id(uo), _trsf_key(to))  # W3 speed pass: the same piece against the same other, placed alike
        hit = None if fresh() else gaps.get(key)
        if hit is not None and hit[0] is uo:
            return hit[1]
        other = uo.shape if to is None else uo.shape.Moved(TopLoc_Location(to))
        if uo.holds([gp_Pnt(*piece.start)], to):
            value = 0.0
        else:
            edge = _piece_edge(piece)
            found = None if edge is None else _extrema(edge, other)
            value = max(found.Value() - r, 0.0) if found is not None and found.IsDone() else 0.0
        gaps[key] = (uo, value)
        while len(gaps) > READINGS:
            del gaps[next(iter(gaps))]
        return value

    def around(c, h):  # the cell's corners, its edges' and faces' middles: where its points move to, read (one
        return [tuple(round(ci + si * w, 9) for ci, si, w in zip(c, signs, h))  # pose a key, whichever cell asks)
                for signs in itertools.product((-1, 0, 1), repeat=m) if any(signs)]

    def check(c, h):
        """`(proved, sample, margin, jumps)` of the cell at centre `c`, half-widths `h`: the sample when the pair
        touches at `c`; margin the least clearance read at `c` (the order: the nearest cells first); jumps whether a
        span of its cable can't turn at some of its poses and turns at others (drawn as its chord there:
        `JUMP_FLOOR`)."""
        nonlocal nearest, cells
        lattice = around(c, h)
        solve([c, *lattice])
        spans, counts, points = solved(c)
        *skip, unread = lefts(c)
        here = solves[c][1]
        moved, shapes = [np.zeros(n) for n in counts], [points]
        # the cable's motion past each pair's other, where the slides shift it whole: its points less that shift
        past = [None if q is None else [np.zeros(n) for n in counts] for q in here]
        chords = {_chorded(solves[c][0], unread)}
        for k in lattice:
            there = solved(k, counts)[2]
            shapes.append(there)
            chords.add(_chorded(solves[k][0], unread))
            moved = [np.maximum(x, y) for x, y in zip(moved, _line_moved((spans, counts, points),
                                                                            (spans, counts, there)))]
            for j, q in enumerate(solves[k][1]):
                if past[j] is None:
                    continue
                if not np.allclose(q[0], here[j][0], rtol=0.0, atol=1e-12):
                    past[j] = None  # it turns between them: no shift to take off
                    continue
                v = q[1] - here[j][1]
                past[j] = [np.maximum(x, np.linalg.norm(t - v - p, axis=1)) for x, p, t in zip(past[j], points, there)]
        jumps = len(chords) > 1
        radii = solves[c][0].swept_radii  # a span its bundle shares is swept at the bundle's radius
        reach = sum(v * w for v, w in zip(speed, h))
        spare = sum(o * w for o, w in zip(others, h))
        hit = None if fresh() else poses.get(c)
        if hit is not None:
            label, moves = hit[4], hit[0]
        else:
            label, motions = pose(c)
            moves = step_moves(node, line, motions)
        bands._solved[(name, ("p", c))] = solves[c][0]  # its unit drawn from the solve read with the lattice's
        drawn_at(c)
        if c not in read:
            read.add(c)
            cells += 1
        if jumps:  # each pose of the cell is on one side of the jump, near one read there: their boxes' distances
            far = math.inf
            for j, (x, y) in enumerate(pairs):
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("p", c), whole=True)
                uo, to = (uy, ty) if x.part is cable else (ux, tx)
                box = uo.box_at(to)
                far = min([far, *(float(np.min(_box_distances(pts, box))) - radii[f"span{s_}"] for shape in shapes
                                  for s_, pts in zip(spans, shape) if len(pts) and s_ not in skip[j])])
            # a point between two read lies within half their spacing of one of them (as below)
            half = max((float(np.max(np.linalg.norm(np.diff(pts, axis=0), axis=1))) / 2 for shape in shapes
                        for pts in shape if len(pts) > 1), default=0.0)
            forget()
            if far - half - spare - 2 * MOTION_SAFETY * reach > clear:
                return True, None, far - clear, jumps
            bands._solved[(name, ("p", c))] = solves[c][0]
            drawn_at(c)
        tags = [tag for tag, _ in solves[c][0].lines()]  # each pipe's span, as the sweep unit holds
        exact.setdefault(c, {})
        margin, proved = math.inf, True
        for j, (x, y) in enumerate(pairs):
            ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("p", c), whole=True)
            uc, uo, tc, to = (ux, uy, tx, ty) if x.part is cable else (uy, ux, ty, tx)
            box = uo.box_at(to)
            for s_, pts in zip(spans, points):
                if s_ in skip[j]:
                    continue  # a span clear reads against the other (`Bands.cleared`)
                mine = [i for i, tag in enumerate(tags) if tag == f"span{s_}"]
                if not mine:
                    continue  # under the drawing floor: nothing of it to meet
                k_ = spans.index(s_)
                move = MOTION_SAFETY * moved[k_] + spare
                if past[j] is not None:  # the slides shift the other whole: the cable's motion past it, if less
                    move = np.minimum(move, MOTION_SAFETY * past[j][k_])
                move = np.maximum(move[:-1], move[1:])  # a point between two read moves as far as either at most
                gaps = _box_distances(pts, box) - radii[f"span{s_}"]
                half = np.linalg.norm(np.diff(pts, axis=0), axis=1) / 2  # ... and lies within this of one of them
                floor = min(uc.parts[i].box_at(tc).Distance(box) for i in mine)
                for d in (0.0, floor, None):
                    if d is None:
                        d = math.inf
                        for i in mine:
                            key = (j, i)
                            if key not in exact[c]:
                                exact[c][key] = (axis_gap(c, i, uo, to), None)
                            if exact[c][key][0] <= clear and exact[c][key][1] is None:  # near: its pipe read, exactly
                                again = (id(uc.parts[i]), id(uo), _trsf_key(tc), _trsf_key(to))  # W3 speed pass
                                hit = None if fresh() else pipes.get(again)
                                if hit is not None and hit[0] is uc.parts[i] and hit[1] is uo:
                                    exact[c][key] = hit[2]
                                else:
                                    held: list = []
                                    value, near = uc.parts[i].distance(uo, tc, to, axis, held)
                                    value = 0.0 if value <= TOUCH_EPS else value
                                    if value <= clear and held:  # OCCT-045's path: the whole solids read again
                                        second = sweep._second_reading(uc.parts[i], uo, tc, to, clear)
                                        value = second if second is not None and second > clear else value
                                    exact[c][key] = (value, midpoint(near) if near else (0.0, 0.0, 0.0))
                                    pipes[again] = (uc.parts[i], uo, exact[c][key])
                                    while len(pipes) > READINGS:
                                        del pipes[next(iter(pipes))]
                            value, where = exact[c][key]
                            nearest = _nearer(nearest, (value, label, where, x.part.path, y.part.path))
                            if value <= clear:
                                forget()
                                return False, Sample(label, x.part.path, y.part.path, value, where), -math.inf, jumps
                            d = min(d, value)
                    apart = np.maximum(np.minimum(gaps[:-1], gaps[1:]) - half, d)  # per stretch between two read
                    least = float(np.min(apart - move))
                    if least > clear:
                        break
                margin = min(margin, float(np.min(apart)) - clear)
                proved = proved and least > clear
        forget()
        return proved, None, margin, jumps

    def failed(sample, solved=None):
        hint = _strung_hint(node, sample, lambda part: solved if part is cable else None)
        return check_result(node, decl, FAIL, f"at {sample.label}, {sample.a} and {sample.b} touch or overlap: "
                       f"{decl.fix}{hint}", sample.distance * mm, f"> {decl.clear} at every pose of the box",
                       code=decl.code or None, location=sample.location)

    centre = tuple((x + y) / 2 for x, y in zip(lo, hi))
    half = tuple((y - x) / 2 for x, y in zip(lo, hi))
    heap = [(0.0, centre, half)]
    while heap:
        _, c, h = heapq.heappop(heap)
        proved, hit, margin, jumps = check(c, h)
        if hit is not None:
            return failed(hit, solves[c][0] if c in solves else None), nearest, cells, count, jumped
        split = not proved and sum(v * w for v, w in zip(speed, h)) > REFINE  # else proved, or at the floor (a
        # continuous sweep's): taken as apart, as its bisection takes it
        if split and jumps and max(h) <= JUMP_FLOOR:
            jumped += 1  # across a jump of its shape, read every 2·JUMP_FLOOR: as a stroke's step takes a window
            split = False
        if split and cells > CELL_POSES:
            d0, label, _, pa, pb = nearest if nearest is not None else (math.inf, pose(c)[0], None, a.path, b.path)
            return check_result(node, decl, FAIL, f"{short_name(a)} and {short_name(b)} come within {d0 * mm} of each "
                           f"other ({pa} and {pb} at {label}) over too much of the box of "
                           f"{_listed_names([short_name(s.part) for s in grid.slides])} to prove them apart in "
                           f"{CELL_POSES} cells: give the cable room from it (a clip, or the part moved)", None,
                           f"> {decl.clear} at every pose of the box", code=decl.code or None), nearest, cells, \
                count, jumped
        if split:
            i = max(range(m), key=lambda k: speed[k] * h[k])
            h2 = tuple(w / 3 if k == i else w for k, w in enumerate(h))
            for off in (-2 * h2[i], 0.0, 2 * h2[i]):
                child = tuple(round(x + off, 9) if k == i else x for k, x in enumerate(c))
                heapq.heappush(heap, (round(margin, _TIE_DIGITS), child, h2))  # as near: the lower pose first
    return None, nearest, cells, count, jumped


def _grid_sweep(node: Built, decl: RigidSweep) -> CheckResult:
    """Several slides' box (G2b Task 9 fix round 1, `RigidSweep.grid`; R1: N slides;; two slides
    too): each pair swept continuously along each slide of its class in turn (but those it rides along,
    `grid.skip`), over its whole range, on the product of its own lines of the others (`grid_lines` along each, from
    the pair's boxes as built) and where each is built (when the pair's boxes meet along it there: elsewhere no line
    of it can touch), every line a stroke of its own (`_rigid_sweep`), the bands shared by all of them (`Bands`).
    So no sweep of some of the slides (one alone, a pair of them, in either order) finds what this passes, and the
    list's order changes nothing but which failure is named first. Slide by slide, the last listed first, every pair
    along it (two slides: G2b's rectangle, the second along the first's lines, then the other way), so a collision
    the rectangle met is named first, as fast as before. The first failure, else a pass naming what was swept and the
    nearest line's reading. The slides are square to each other (`_square` refuses others), as the rectangle's
    were."""
    grid = decl.grid
    vs = _grid_vectors(node, grid)
    groups = _parallel(vs)
    if any(len(g) > 1 for g in groups):  # (a): slides along one line, swept along their relative travel
        return _grouped_sweep(node, decl, vs, groups)
    units: dict = {}
    shared: dict = {}
    results, met, never = [], 0, 0
    nearest = None  # (b): (gap, a, b) of the never-meeting pair whose boxes come nearest
    swept = [[0, 0] for _ in grid.slides]  # lines and pairs along each slide
    last = len(grid.slides) - 1
    meeting, bent = [], []
    for a, b in decl.pairs:
        if _bent_strung(grid, a, b):  # W1 review fix (soundness 1): proved over the whole box, not on lines
            bent.append((a, b))
            continue
        # where it is built: its sweep alone, or with another's; a drag chain on its own slide re-solved
        gaps: list = []
        lines = [_slide_lines(node, decl, grid, i, a, b, units, vs, shared, gaps) for i in range(len(grid.slides))]
        if not all(lines):
            never += 1
            if gaps and (nearest is None or max(gaps) < nearest[0]):
                nearest = (max(gaps), a, b)
            continue
        met += 1
        meeting.append((a, b, lines))
    for k in (k for k in range(last, -1, -1) if k not in grid.skip):
        for a, b, lines in meeting:
            belts = tuple(x for x in decl.belts if x is a or x is b)
            swept[k][1] += 1
            for ps in itertools.product(*(lines[:k] + lines[k + 1:])):
                swept[k][0] += 1
                at, ts, span = grid.line(k, ps)
                line = RigidSweep(steps=tuple(at(t) for t in ts), pairs=((a, b),), between=at, ts=ts, stroke=span,
                                  fix=decl.fix, source=decl.source, belts=belts, name=decl.name, allow=decl.allow,
                                  straight=True, rest_t=_rest_of(grid.slides[k]))  # one slide's shifts on the others'
                # fixed lines, its built position read too (as `_coarse_grid` reads it)
                result = _rigid_sweep(node, line, shared)
                if not result.passed:
                    return result
                results.append(result)
    boxed = _strung_boxes(node, decl, bent, units, shared)
    if isinstance(boxed, CheckResult):
        return boxed

    def count(lines: int, pairs: int) -> str:
        return f"{lines} line{'' if lines == 1 else 's'} for {pairs} pair{'' if pairs == 1 else 's'}"

    names = [short_name(x.part) for x in grid.slides]
    across = _listed_names(names)
    lines_total = sum(n for n, _ in swept)
    tail = " (not swept between them)" if lines_total else ""
    if len(grid.slides) == 2:  # the rectangle both ways (G2b's, the second along the first's lines, first)
        ways = [f"of {names[k]}'s range across {names[1 - k]}: {count(*swept[k])}" for k in (1, 0)
                if swept[k][1] or k == 1 and not lines_total]
        message = (f"each pair on its own lines {', and '.join(ways)}, spaced under the pair's combined width across "
                   f"each over the band where their boxes meet, and where each is built{tail}")
    else:
        message = (f"each pair along each of its slides in turn, the others on lines (where they are built, and "
                   f"spaced under the pair's combined width across each over the band where their boxes meet): "
                   f"{count(lines_total, met)}{tail}")
    # what a rolled body's width is along its own slide (a drag chain's: its height), its re-solver's words
    message += "".join(dict.fromkeys(flexible.body(c).grid_words for x in grid.slides for c in x.chains))
    message += _never_text(never, across, nearest) + boxed
    measured = [r for r in results if r.measured is not None]
    if measured:
        near = min(measured, key=lambda r: r.measured.value)
        message += f"; nearest line: {near.message}"
        return check_result(node, decl, PASS, message, near.measured, near.expected, location=near.location,
                       closest=near.closest)
    return check_result(node, decl, PASS, message)


def _coarse_grid(node: Built, decl: RigidSweep, form: str) -> CheckResult:
    """A box of slides (`RigidSweep.grid`) at a lighter form (check levels): its pairs read at poses of the box, never
    swept between them, as one sampled sweep. Each slide the class's pairs do not ride along (`grid.skip`: those stay
    where built, as on heavy's own line there) is moved over its poses with the others held: fast, its `lo`, `at` and
    `hi` with the others where built; medium, `_picked` of its steps with each other at its `lo`, `at` and `hi`. Every
    pose lies in the box heavy proves, so a touch read is a touch heavy finds. A pair with a cable a slide bends is left
    to heavy (proved over the whole box, `_strung_box`): a lighter form may miss, never invent."""
    grid = decl.grid
    free = [k for k in range(len(grid.slides)) if k not in grid.skip]
    pairs = tuple((a, b) for a, b in decl.pairs if not _bent_strung(grid, a, b))
    left = len(decl.pairs) - len(pairs)
    tail = f"; {left} pair{'' if left == 1 else 's'} with a bent cable left to heavy" if left else ""
    names = _listed_names([short_name(grid.slides[k].part) for k in free])
    if not pairs or not free:
        return check_result(node, decl, PASS, f"nothing read at {form}: left to heavy{tail}")
    steps, seen = [], set()

    def add(at, t: float) -> None:
        step = at(t)
        if step[0] not in seen:
            seen.add(step[0])
            steps.append(step)

    for k in free:
        held = [[x.at] if j in grid.skip or form != "medium" else sorted({x.lo, x.at, x.hi})
                for j, x in enumerate(grid.slides) if j != k]
        x = grid.slides[k]
        rest = _rest_of(x) or 0.0
        ts = sorted({*(j / grid.n for j in _picked(grid.n)), rest}) if form == "medium" else [0.0, rest, 1.0]
        for ps in itertools.product(*held):
            at, _, _ = grid.line(k, ps)
            for t in ts:
                add(at, t)
    belts = tuple(x for x in decl.belts if any(x is a or x is b for a, b in pairs))  # the kept pairs' alone, as heavy
    # re-solves each line's: a belt is never solved at a pose heavy never solves it at
    line = RigidSweep(steps=tuple(steps), pairs=pairs, fix=decl.fix, source=decl.source, belts=belts,
                      name=decl.name, allow=decl.allow, code=decl.code, fix_for=decl.fix_for, bent=decl.bent)
    result = _rigid_sweep(node, line, {})
    if form == "medium":
        lead = (f"clear at {len(steps)} poses of {names}, each along its range with the others at their ends and "
                f"where built, not swept between them")
    else:
        lead = f"clear at the rest and end poses of {names}, the others where built"
    result = dataclasses.replace(result, message=result.message + tail) if result.passed else result
    return _formed(result, form, lead)


def _strung_boxes(node: Built, decl: RigidSweep, bent: list, units: dict, shared: dict) -> "CheckResult | str":
    """Each pair of `bent` (`_bent_strung`) proved over the whole box (`_strung_box`): the first failure, else what a
    pass says of them ("" for none)."""
    cells, poses, nearest, jumped = 0, 0, None, 0
    for a, b in bent:
        try:
            failure, near, read, solved, jumps = _strung_box(node, decl, a, b, units, shared)
        except BandBroken as broke:  # a drag chain past its stroke at a pose of the box
            return _broken(node, decl, broke, "")
        if failure is not None:
            return failure
        cells, poses, jumped = cells + read, poses + solved, jumped + jumps
        nearest = _nearer(nearest, near)
    if not bent:
        return ""
    said = (f"; {len(bent)} pair{'' if len(bent) == 1 else 's'} with a cable these slides bend proved apart over the "
            f"whole box in {cells} cell{'' if cells == 1 else 's'} (counted by centre: a middle third shares its "
            f"parent's; {poses} solves, a pose dropped from the cache and asked again counted again: each cell read "
            f"at its centre against the most the cable moves past the other within it, measured at its corners and "
            f"its edges' and faces' middles)")
    if jumped:  # Decision 3's caveat, said where it applied
        said += (f", but for {jumped} cell{'' if jumped == 1 else 's'} across a jump of the cable's shape (a span that "
                 f"can't turn at some of their poses, drawn as its chord: cables_ok's turn names it) read every "
                 f"{2 * JUMP_FLOOR:g}mm")
    if nearest is not None:
        said += f", closest {nearest[3]} and {nearest[4]}, {nearest[0] * mm} at {nearest[1]}"
    return said


def _slide_lines(node: Built, decl: RigidSweep, grid, i: int, a, b, units: dict, vs, shared: dict,
                 gaps: list | None = None) -> list[float]:
    """The pair's lines along `grid.slides[i]` (`_grid_sweep`'s): a body the slide rolls its re-solver's
    (`FlexibleBody.lines`: a drag chain's own slide's), else the rigid band's (`grid_lines`), and where it is
    built when their boxes meet there. None (they never meet along it) appends the boxes' least gap along it to
    `gaps` (`grid_gap`)."""
    slide = grid.slides[i]
    chain = next((p for p in (a, b) if any(p is c for c in slide.chains)), None)
    if chain is not None:
        return flexible.body(chain).lines(node, decl, grid, i, chain, b if chain is a else a, units, vs[i], shared,
                                          gaps)
    s = grid.moves(a, i) - grid.moves(b, i)
    bends = any(x is a or x is b for x in grid.bent[i])
    ia, ib = built_extent(node, decl, a, units, vs[i]), built_extent(node, decl, b, units, vs[i])
    here = grid_lines(slide, ia, ib, s, bends)
    band = grid_band(slide, ia, ib, s)
    if here and (bends or (band is not None and band[0] <= slide.at <= band[1])):
        here = sorted({*here, round(slide.at, 9)})
    if not here and gaps is not None and s:
        gaps.append(grid_gap(slide, ia, ib, s))
    return here


def _nearer(*readings) -> tuple | None:
    """The least of `readings` (`(distance, ...)`, None for none): of two as near as `_TIE_DIGITS` tells (a symmetric
    machine's, at mirrored poses), the first, never the one a machine's rounding left less."""
    return min((r for r in readings if r is not None), key=lambda r: round(r[0], _TIE_DIGITS), default=None)


def _never_text(never: int, across: str, nearest) -> str:
    """`"; 3 pairs never meet across x and y (their boxes; the nearest, a and b, stay at least 2mm apart)"`:,
    B6 (b), the closest reading of the pairs left out (their boxes' least gap: a lower bound on their distance)."""
    if not never:
        return ""
    near = (f"; the nearest, {short_name(nearest[1])} and {short_name(nearest[2])}, stay at least "
            f"{_mm3(nearest[0])}mm apart" if nearest is not None else "")
    return f"; {never} pair{'' if never == 1 else 's'} never meet{'s' if never == 1 else ''} across {across} " \
           f"(their boxes{near})"


def _line_layout(grid, groups) -> list:
    """A box's axes: each `(slides, whether the class rides along them, its line's other part)`,
    slides along one line split into the ridden ones and the others."""
    layout = []
    for g in groups:
        swept, held = tuple(i for i in g if i not in grid.skip), tuple(i for i in g if i in grid.skip)
        if len(g) == 1 or not (swept and held):
            layout.append((tuple(g), bool(held), ()))
        else:
            layout += [(swept, False, held), (held, True, swept)]
    return layout


def _line_refusal(node: Built, decl: RigidSweep, layout, a, b) -> None:
    """Refuse the pair `a`, `b` when slides along one line move it as a belt they bend or a drag chain on one of them
    (`_grouped_sweep` cannot sweep those)."""
    grid = decl.grid
    for idx, _, partner in layout:
        if len(idx) == 1 and not partner:
            continue
        line_of = (*idx, *partner)
        if any(any(x is a or x is b for x in grid.bent[i]) or
               any(p is c for p in (a, b) for c in grid.slides[i].chains) for i in line_of):
            names = _listed_names([short_name(grid.slides[i].part) for i in line_of])
            raise ModelError(f"turns: {names} slide along one line, and {short_name(a)} or {short_name(b)} is a "
                             f"belt, a cable or a drag chain one of them moves: sweep each of those slides on its own, "
                             f"mech.turns_ok(self, slide)", path=node.part.path, code="bad-check-args",
                             source=decl.source)


def _lined(node: Built, decl: Swept) -> None:
    """Every box's one-line refusal (`_line_refusal`) before any sweep: raised mid-sweep, it came
    only when its class was swept before one that fails, so the slides' order chose a refusal or a collision."""
    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        groups = _parallel(_grid_vectors(node, sweep.grid))
        if all(len(g) == 1 for g in groups):
            continue
        layout = _line_layout(sweep.grid, groups)
        for a, b in sweep.pairs:
            _line_refusal(node, sweep, layout, a, b)


def _grouped_sweep(node: Built, decl: RigidSweep, vs, groups) -> CheckResult:
    """`_grid_sweep` of a box with slides along one line (B6 (a): two carriages on one rail; a box refused
    them, G2b's rectangle passed them unsoundly): a pair's distance changes with such slides only through its travel
    along that line relative to the other, `d` = Σ coef·(p - at) (coef the slide's speed of one less the other's,
    signed by its direction: `_Axis`), so they are one axis of its box, swept continuously over d's whole range (the
    slides moved in turn, each from one end to the other) or held on lines of it (`grid_lines` across the line, the
    pair's boxes as built) while each other axis is swept. A pair that rides along some of such slides (final review
    carry-over 9: a fine stage's carriage on its own rail, carried along the coarse one's: refused, naming a sweep of
    each alone, which missed the two moving together) holds those on lines of their travel (`d` split: the ridden
    slides' and the others', each line band widened by the other part's range) and sweeps the others along each. A
    belt such a slide bends or a drag chain on it is refused: sweep that slide on its own."""
    from types import SimpleNamespace

    from aicad.mechanism.moving import grid_step

    grid = decl.grid
    layout = _line_layout(grid, groups)
    units: dict = {}
    shared: dict = {}
    results, met, never, lines_total = [], 0, 0, 0
    nearest = None
    meeting = []
    for a, b in decl.pairs:
        _line_refusal(node, decl, layout, a, b)
    bent = []
    for a, b in decl.pairs:
        if _bent_strung(grid, a, b):  # W1 review fix (soundness 1): proved over the whole box, not on lines
            bent.append((a, b))
            continue
        axes, gaps = [], []
        for idx, skip, partner in layout:
            if len(idx) == 1 and not partner:
                i = idx[0]
                sl = grid.slides[i]
                axes.append(_Axis((i,), (1.0,), sl.lo, sl.hi, sl.at,
                                  _slide_lines(node, decl, grid, i, a, b, units, vs, shared, gaps), skip))
                continue
            line_of = (*idx, *partner)
            v = vs[line_of[0]]

            def travel(ks):
                cs = tuple((1.0 if sum(p * q for p, q in zip(vs[i], v)) > 0 else -1.0) *
                           (grid.moves(a, i) - grid.moves(b, i)) for i in ks)
                ends = [sorted((c * (grid.slides[i].lo - grid.slides[i].at),
                                c * (grid.slides[i].hi - grid.slides[i].at))) for i, c in zip(ks, cs)]
                return cs, sum(e[0] for e in ends), sum(e[1] for e in ends)

            coef, lo, hi = travel(idx)
            _, w0, w1 = travel(partner) if partner else ((), 0.0, 0.0)  # the line's other part's travel
            line = SimpleNamespace(lo=lo, hi=hi, at=0.0)
            ia, ib = built_extent(node, decl, a, units, v), built_extent(node, decl, b, units, v)
            here = grid_lines(line, ia, ib, 1.0, False, widen=(w0, w1))
            band = grid_band(line, (ia[0] + w0, ia[1] + w1), ib, 1.0)
            if here and band is not None and band[0] <= 0.0 <= band[1]:
                here = sorted({*here, 0.0})
            if not here:
                gaps.append(grid_gap(line, (ia[0] + w0, ia[1] + w1), ib, 1.0))
            axes.append(_Axis(tuple(idx), coef, lo, hi, 0.0, here, skip, relative=True))
        if not all(ax.lines for ax in axes):
            never += 1
            if gaps and (nearest is None or max(gaps) < nearest[0]):
                nearest = (max(gaps), a, b)
            continue
        met += 1
        meeting.append((a, b, axes))
    every = (*grid.slides, *grid.others)
    for k in range(len(layout) - 1, -1, -1):
        for a, b, axes in meeting:
            ax = axes[k]
            if ax.skip or ax.hi - ax.lo <= 1e-12:
                continue
            belts = tuple(x for x in decl.belts if x is a or x is b)
            for ps in itertools.product(*(x.lines for j, x in enumerate(axes) if j != k)):
                lines_total += 1

                def at(t: float, ps=ps, ax=ax, axes=axes, k=k):
                    coords = [*ps[:k], ax.lo + t * (ax.hi - ax.lo), *ps[k:]]
                    pos = [0.0] * len(grid.slides)
                    for x, c in zip(axes, coords):
                        for i, p in x.realize(c, grid).items():
                            pos[i] = p
                    return grid_step(every, (*pos, *(o.at for o in grid.others)))

                ts = tuple(j / grid.n for j in range(grid.n + 1))
                line = RigidSweep(steps=tuple(at(t) for t in ts), pairs=((a, b),), between=at, ts=ts,
                                  stroke=ax.hi - ax.lo, fix=decl.fix, source=decl.source, belts=belts, name=decl.name,
                                  allow=decl.allow, rest_t=_rest_of(ax))
                result = _rigid_sweep(node, line, shared)
                if not result.passed:
                    return result
                results.append(result)
    boxed = _strung_boxes(node, decl, bent, units, shared)
    if isinstance(boxed, CheckResult):
        return boxed
    lined = "; ".join(f"{_listed_names([short_name(grid.slides[i].part) for i in g])} slide along one line: swept "
                      f"along their relative travel" for g in groups if len(g) > 1)
    held = [_listed_names([short_name(grid.slides[i].part) for i in idx]) for idx, skip, partner in layout
            if skip and partner]
    if held:  # final review c9
        lined += (f" ({_listed_names(held)} held on lines of {'its' if len(held) == 1 else 'their'} travel, a pair "
                  f"riding on it, the other swept along each)")
    message = (f"each pair along each line of its motion in turn, the others on lines (where they are built, and "
               f"spaced under the pair's combined width across each over the band where their boxes meet): "
               f"{lines_total} line{'' if lines_total == 1 else 's'} for {met} pair{'' if met == 1 else 's'}; {lined}")
    message += _never_text(never, _listed_names([short_name(x.part) for x in grid.slides]), nearest) + boxed
    measured = [r for r in results if r.measured is not None]
    if measured:
        near = min(measured, key=lambda r: r.measured.value)
        message += f"; nearest line: {near.message}"
        return check_result(node, decl, PASS, message, near.measured, near.expected, location=near.location,
                       closest=near.closest)
    return check_result(node, decl, PASS, message)


def _swept(node: Built, decl: Swept, form: str = HEAVY) -> CheckResult:
    """Each sweep of a `Swept` (G2b); the first failure, else one pass naming each part of the motion. A box of
    slides not square to each other is refused first (`_square`)."""
    from aicad.kernel.check_pool import SPLIT, PieceMeasured

    _square(node, decl)
    _once(node, decl)
    _lined(node, decl)
    split = SPLIT.get()
    split = split if split is not None and split.label == decl.label else None
    passes, closest = [], None
    for k, (sweep, words) in enumerate(zip(decl.sweeps, decl.what)):
        if sweep.grid is not None and len(_parallel(_grid_vectors(node, sweep.grid))) < len(sweep.grid.slides):
            words = f"over {_listed_names([short_name(x.part) for x in sweep.grid.slides])}"  # no rectangle
        if split is not None and split.only is not None:  # a piece of a spread check (`check_pool`): sweep k alone
            if k == split.only:
                split.got[k] = _rigid_sweep(node, dataclasses.replace(sweep, name=decl.label), form=form)
                raise PieceMeasured
            continue
        given = split.got.get(k) if split is not None else None  # measured as a piece, in a worker or here
        result = given if given is not None else _rigid_sweep(node, dataclasses.replace(sweep, name=decl.label),
                                                              form=form)
        if not result.passed:
            return result
        passes.append(f"{words}: {result.message}")
        if result.closest is not None and (closest is None or result.closest[2] < closest[2]):
            closest = result.closest  # W2 (#66.2): the least over its lines
    if split is not None and split.only is not None:
        raise PieceMeasured  # no sweep k: the whole check measures it
    if form != HEAVY:  # check levels: the lead says what heavy proves; each line's pass says what its form read
        return check_result(node, decl, PASS, " | ".join(passes), closest=closest)
    return check_result(node, decl, PASS, decl.lead + " | ".join(passes), closest=closest)
