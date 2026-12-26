"""How far a cutter bends where it makes the part's walls, off the files' own moves.

At a spot on a wall one pass takes the last metal off it. How wide and how deep that pass cuts there is read by asking, of
points further and further out and up from the spot, whether the same pass was the first to take them. The cut's push on
the cutter square to its way (`aicad.kits.cnc`'s cutting forces) bends it as a rod held in its holder."""
import math
from dataclasses import dataclass

import numpy as np
import shapely

from aicad.core.units import N, mm
from aicad.kits.cnc.cutting import cutting_force
from aicad.kits.cnc.tool_data import EndMillSpec
from aicad.kits.making.kernel.route_checks import bend
from aicad.kits.toolpath.kernel.cutting_run import end_over

SPOTS = 1500  # on all the part's walls
LEAST = 20  # on each, where it has as many
LEAN = 0.3  # a face whose normal goes this far sideways is one a bent cutter shows on
WIDER = 1.12  # each point out from a spot is this much further than the last
SAME_PASS = 3.0  # x the cutter's diameter: metal it takes within this much of its way is one pass's
PAIRS = 2_000_000
RADIAL = 0.5  # x the force along the cut: the force square to it, at most (0.3 to 0.5, typical)
LEAST_RADIAL = 0.3  # and at least
PROBES = 10  # how finely, over the tolerance, it is read where the path leaves a wall
SPARE = 0.1  # x the tolerance: a bend that leaves the path less than this has used it up


@dataclass
class MillBend:
    """A spot on a wall (`mark`, its number) and the cut that makes it: the mill (`cut`, a `ToolCut`), `deep` and `wide` (mm), its
    `push` (N) off the wall, and how far that can put the wall out along the way it faces: `off` (mm), metal left on it, and
    `into` (mm), cut into it."""

    mark: int
    cut: object
    deep: float
    wide: float
    push: float
    off: float
    into: float


def first_cut(cuts: list, p) -> tuple:
    """`(group, stretch, how far along the group's way)` of the first of `cuts` (`MillingRun.cuts`) to take each point `p` (n, 3);
    group -1: none does."""
    group, which, way = np.full(len(p), -1), np.zeros(len(p), int), np.zeros(len(p))
    for g, (tool, a, d, _) in enumerate(cuts):
        due = np.flatnonzero(group < 0)
        if not len(due) or not len(a):
            continue
        tree = shapely.STRtree(shapely.points(p[due, :2]))
        first = np.full(len(due), len(a))
        low = a[:, 2] + np.minimum(d[:, 2], 0.0) < p[due, 2].max()
        for part in np.array_split(np.flatnonzero(low), max(len(a) // 2048, 1)):
            lines = shapely.linestrings(np.stack([a[part, :2], a[part, :2] + d[part, :2]], axis=1))
            k, at = tree.query(lines, predicate="dwithin", distance=tool.d / 2)
            k = part[k]
            later = k > first[at]
            k, at = k[~later], at[~later]
            for some in np.array_split(np.arange(len(k)), len(k) // PAIRS + 1):
                i, q = k[some], p[due[at[some]]]
                took = end_over(tool, q[:, 0] - a[i, 0], q[:, 1] - a[i, 1], tuple(d[i].T)) + a[i, 2] <= q[:, 2] + 1e-6
                np.minimum.at(first, at[some][took], i[took])
        hit = first < len(a)
        far = np.concatenate([[0.0], np.cumsum(np.linalg.norm(d, axis=1))])
        group[due[hit]], which[due[hit]], way[due[hit]] = g, first[hit], far[first[hit]]
    return group, which, way


def _spots(run) -> np.ndarray:
    """Marks spread over the walls the route cuts."""
    m = run.marks
    walls = np.flatnonzero(np.isin(m.on, list(run.run.needed)) & ~run.exempt)
    out = []
    faces, count = np.unique(m.on[walls], return_counts=True)
    for i, n in zip(faces, count):
        mine = walls[m.on[walls] == i]
        want = min(max(int(SPOTS * n / len(walls)), LEAST), n)
        out.append(mine[np.linspace(0, n - 1, want).astype(int)])
    return np.concatenate(out) if out else np.zeros(0, int)


def _left_at(run, spots) -> np.ndarray:
    """How far outside each of the marks `spots` the files' last cut leaves the wall (negative: inside), to the next of `PROBES`."""
    at = np.full(len(spots), run.tol)
    shares = run.tol * np.arange(1, PROBES + 1) / PROBES
    for e in shares[::-1]:
        at[run.cut_at(spots, e, e)[1]] = e
    for e in shares:
        at[~run.cut_at(spots, e, e)[0]] = -e
    return at


def _reach(cuts, stock, p, step, steps, made, tool_d) -> np.ndarray:
    """How far from each point `p` along `step` (n, 3) the metal goes that the pass which `made` it (`first_cut`'s answer) is
    first to take: the first of `steps` past it."""
    q = p[:, None, :] + steps[None, :, None] * step[:, None, :]
    flat = q.reshape(-1, 3)
    there = stock.at(stock.top, flat) >= flat[:, 2]
    there &= np.isfinite(stock.at(stock.top, flat))
    group, _, way = first_cut(cuts, flat)
    same = there & (group == np.repeat(made[0], len(steps)))
    same &= np.abs(way - np.repeat(made[2], len(steps))) <= SAME_PASS * np.repeat(tool_d, len(steps))
    same = same.reshape(len(p), -1)
    past = np.where(same.all(axis=1), len(steps) - 1, np.argmin(same, axis=1))
    return steps[past]


def peak_of(material: str, c, feed: float, rpm: float, deep: float, wide: float, kc) -> float:
    """The most a mill's teeth push it (N) along their own way."""
    t = c.tool.tool
    spec = EndMillSpec(t.name, t.d * mm, t.d * mm, t.flute * mm, t.out * mm, c.flutes)
    got = cutting_force(material, spec, fz=feed / rpm / c.flutes * mm, ap=min(deep, t.flute) * mm, ae=min(wide, t.d) * mm,
                        kc=None if kc is None else kc * N / mm ** 2)
    return float(got.peak.value)


def push_of(material: str, c, feed: float, rpm: float, deep: float, wide: float, kc) -> tuple:
    """The most a mill's teeth push it (N) `(off, into)` the wall it leaves. The force square to a tooth's way always pushes it off;
    the one along that way pushes it off or pulls it in as the mill climbs or not, which isn't read: each is taken at its worst."""
    peak = peak_of(material, c, feed, rpm, deep, wide, kc)
    turn = math.acos(max(1 - 2 * wide / c.tool.tool.d, -1.0))  # from the wall to where a tooth meets the metal
    off, into = min(turn, math.atan(1 / RADIAL)), min(turn, math.pi - math.atan(1 / LEAST_RADIAL))
    return (peak * (RADIAL * math.cos(off) + math.sin(off)),
            peak * max(math.sin(into) - LEAST_RADIAL * math.cos(into), 0.0))


def bent(run, material: str, kc) -> list:
    """Every spot read, as a `MillBend`."""
    marks, out = run.marks, []
    spots = _spots(run)
    left, due = _left_at(run, spots), np.ones(len(spots), bool)
    for s in run.setups:
        turn, which = s.plan.stage.turn, np.flatnonzero(due)
        some = spots[which]
        if not len(some) or not s.cuts:
            continue
        n = marks.n[some] @ turn.T
        side = np.hypot(n[:, 0], n[:, 1])
        which, some, n, side = (v[side > LEAN] for v in (which, some, n, side))
        p = marks.p[some] @ turn.T + left[which, None] * n
        made = first_cut(s.cuts, p)
        ok = (made[0] >= 0) & np.array([g >= 0 and s.cuts[g][0].kind == "mill" for g in made[0]], bool)
        due[which[made[0] >= 0]] = False
        if not ok.any():
            continue
        some, n, side, p, made = some[ok], n[ok], side[ok], p[ok], tuple(v[ok] for v in made)
        d = np.array([s.cuts[g][0].d for g in made[0]])
        out_way = np.column_stack([n[:, 0] / side, n[:, 1] / side, np.zeros(len(n))])
        wide = np.minimum(_reach(s.cuts, s.stock, p, out_way, _steps(run.tol / 4, d.max()), made, d), d)
        up = _reach(s.cuts, s.stock, p, np.tile([0.0, 0.0, 1.0], (len(p), 1)), _steps(run.tol, 2 * d.max()), made, d)
        for k in range(len(some)):
            tool, a, by, pace = s.cuts[made[0][k]]
            i = made[1][k]
            number, feed, rpm = pace[i]
            c = s.plan.numbers.get(int(number))
            if c is None or feed <= 0 or rpm <= 0:
                continue
            tip = a[i, 2] + min(by[i, 2], 0.0)
            deep = float(np.clip(p[k, 2] + up[k] - tip, 0.01, tool.flute))
            push, pull = push_of(material, c, feed, rpm, deep, float(wide[k]), kc)
            off, into = (bend(c.tool, f, deep / 2) * float(side[k]) for f in (push, pull))
            out.append(MillBend(int(some[k]), c, deep, float(wide[k]), push, off, into))
    return out


def out_by(run, spots: list) -> list:
    """Those of the `spots` (`bent`) where the wall is out by more than the run's tolerance: the bend, and how far the path itself
    is off there."""
    if not spots:
        return []
    bends = np.array([[b.into, b.off] for b in spots])
    kept, gone = run.cut_at(np.array([b.mark for b in spots]), *np.maximum(run.tol - bends, SPARE * run.tol).T)
    wrong = (bends > (1 - SPARE) * run.tol).any(axis=1) | ~kept | ~gone
    return [b for b, bad in zip(spots, wrong) if bad]


def _steps(first: float, last: float) -> np.ndarray:
    n = math.ceil(math.log(last / first) / math.log(WIDER)) + 1
    return first * WIDER ** np.arange(n)


__all__ = ["RADIAL", "MillBend", "bent", "first_cut", "out_by", "peak_of", "push_of"]
