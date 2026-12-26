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
    `into` (mm), cut into it. `keeps` (mm) is None for the pass that cuts there last, and for an earlier one how far off the wall
    its path stays."""

    mark: int
    cut: object
    deep: float
    wide: float
    push: float
    off: float
    into: float
    keeps: float | None = None

    @property
    def worst(self) -> float:
        """How far it can put the wall out (mm)."""
        return self.off if self.keeps is None else self.into - self.keeps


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


def _along(cuts, stock, p, step, steps) -> tuple:
    """`first_cut`'s answer at each of `steps` from each point `p` along `step` (n, 3), a row a point; group -1 off the stock too."""
    flat = (p[:, None, :] + steps[None, :, None] * step[:, None, :]).reshape(-1, 3)
    top = stock.at(stock.top, flat)
    got = first_cut(cuts, flat)
    got[0][~(np.isfinite(top) & (top >= flat[:, 2]))] = -1
    return tuple(v.reshape(len(p), -1) for v in got)


def _pass_ends(got: tuple, cuts, at, start) -> np.ndarray:
    """In rows `at` of `got` (`_along`), the first place past `start` that the pass there isn't first to take (or the last place)."""
    group, _, way = (v[at] for v in got)
    rows, places = np.arange(len(at)), np.arange(group.shape[1])
    d = np.array([c[0].d for c in cuts])[group[rows, start]]
    same = (group == group[rows, start][:, None]) & (np.abs(way - way[rows, start][:, None]) <= SAME_PASS * d[:, None])
    ended = ~same & (places > start[:, None])
    return np.where(ended.any(axis=1), ended.argmax(axis=1), len(places) - 1)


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
    """Every spot's last pass as a `MillBend`, and each earlier one that bends into the wall through what its path keeps off it."""
    marks, out = run.marks, []
    spots = _spots(run)
    left, due = _left_at(run, spots), np.ones(len(spots), bool)
    for s in run.setups:
        widest = max((c[0].d for c in s.cuts if c[0].kind == "mill"), default=0.0)
        turn, which = s.plan.stage.turn, np.flatnonzero(due)
        n = marks.n[spots[which]] @ turn.T
        side = np.hypot(n[:, 0], n[:, 1])
        which, n, side = (v[side > LEAN] for v in (which, n, side))
        if not len(which) or not widest:
            continue
        p = marks.p[spots[which]] @ turn.T + left[which, None] * n
        steps = np.concatenate([[0.0], _steps(run.tol / 4, widest)])
        out_way = np.column_stack([n[:, 0] / side, n[:, 1] / side, np.zeros(len(n))])
        got = _along(s.cuts, s.stock, p, out_way, steps)
        due[which[got[0][:, 0] >= 0]] = False
        for r, start, end in _passes(got, s.cuts):
            wide = np.minimum(steps[end] - steps[start], [s.cuts[g][0].d for g in got[0][r, start]])
            cut = [_Pass.of(s, got[0][i, j], got[1][i, j]) for i, j in zip(r, start)]
            keeps = left[which[r]] + steps[np.maximum(start - 1, 0)] * side[r]
            # an earlier pass only matters if it bends that far with all its flutes in the metal
            read = np.array([c is not None and (j == 0 or c.bends(material, kc, c.flute, w, 0.0)[2] * side[i] > k + run.tol)
                             for c, i, j, w, k in zip(cut, r, start, wide, keeps)], bool)
            if not read.any():
                continue
            r, start, wide, keeps = r[read], start[read], wide[read], keeps[read]
            cut = [c for c, yes in zip(cut, read) if yes]
            at = p[r] + steps[start][:, None] * out_way[r]
            ups = np.concatenate([[0.0], _steps(run.tol, 2 * widest)])
            rows = _along(s.cuts, s.stock, at, np.tile([0.0, 0.0, 1.0], (len(at), 1)), ups)
            up = ups[_pass_ends(rows, s.cuts, np.arange(len(at)), np.zeros(len(at), int))]
            for c, i, j, w, k, z in zip(cut, r, start, wide, keeps, at[:, 2] + up):
                deep = float(np.clip(z - c.tip, 0.01, c.flute))
                push, off, into = c.bends(material, kc, deep, float(w), deep / 2)
                b = MillBend(int(spots[which[i]]), c.cut, deep, float(w), push, off * float(side[i]), into * float(side[i]),
                             float(k) if j else None)
                if not j or b.worst > run.tol:
                    out.append(b)
    return out


@dataclass
class _Pass:
    """A mill's move in a file: its `ToolCut`, its feed and speed, and how low its tip goes."""

    cut: object
    feed: float
    rpm: float
    tip: float

    @staticmethod
    def of(s, group: int, i: int):
        """The move `i` of a setup's cuts, or None if it isn't a mill's."""
        tool, a, by, pace = s.cuts[group]
        number, feed, rpm = pace[i]
        c = s.plan.numbers.get(int(number))
        return None if tool.kind != "mill" or c is None or feed <= 0 or rpm <= 0 else _Pass(
            c, feed, rpm, a[i, 2] + min(by[i, 2], 0.0))

    @property
    def flute(self) -> float:
        return self.cut.tool.tool.flute

    def bends(self, material: str, kc, deep: float, wide: float, up: float) -> tuple:
        """Its push off the wall (N), and its bend off the wall and into it (mm), pushed `up` from its tip."""
        push, pull = push_of(material, self.cut, self.feed, self.rpm, deep, wide, kc)
        return push, bend(self.cut.tool, push, up), bend(self.cut.tool, pull, up)


def _passes(got: tuple, cuts):
    """The passes each row of `got` (`_along`) goes through, outward: `(rows, where each starts, where it ends)`, one a row at a
    time."""
    group = got[0]
    rows, start = np.arange(len(group)), np.zeros(len(group), int)
    places = np.arange(group.shape[1])
    while len(rows):
        cut = (group[rows] >= 0) & (places >= start[:, None]) & (places < places[-1])  # the next place some pass takes
        rows, start = rows[cut.any(axis=1)], cut.argmax(axis=1)[cut.any(axis=1)]
        if not len(rows):
            return
        end = _pass_ends(got, cuts, rows, start)
        yield rows, start, end
        more = end < len(places) - 1
        rows, start = rows[more], end[more]


def out_by(run, spots: list) -> list:
    """Those of the `spots` (`bent`) where the wall is out by more than the run's tolerance: the last pass's bend, and how far the
    path itself is off there; or an earlier pass's, past what its path keeps off the wall."""
    earlier, spots = [b for b in spots if b.keeps is not None], [b for b in spots if b.keeps is None]
    if not spots:
        return earlier
    bends = np.array([[b.into, b.off] for b in spots])
    kept, gone = run.cut_at(np.array([b.mark for b in spots]), *np.maximum(run.tol - bends, SPARE * run.tol).T)
    wrong = (bends > (1 - SPARE) * run.tol).any(axis=1) | ~kept | ~gone
    return earlier + [b for b, bad in zip(spots, wrong) if bad]


def _steps(first: float, last: float) -> np.ndarray:
    n = math.ceil(math.log(last / first) / math.log(WIDER)) + 1
    return first * WIDER ** np.arange(n)


__all__ = ["RADIAL", "MillBend", "bent", "first_cut", "out_by", "peak_of", "push_of"]
