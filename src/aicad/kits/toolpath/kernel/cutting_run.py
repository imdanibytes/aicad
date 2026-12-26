"""The stock cut by the moves of a G-code file: what each move meets and what the last of them leaves.

Everything is read on upright columns. A tool in a three-axis machine comes straight down, so all it does to a column is
bring its top to the lowest the cutting end went over it. `MillingRun` works that lowest height out exactly for each straight
stretch, at each column's own place, for two sets of columns:

- the **stock**: a lattice of columns `pitch` apart, cut in the order of the file. Before each move it says what the move
  would run into: a rapid into metal, the shank or holder into what still stands, anything into a clamp.
- the **marks**: a point a little outside and a little inside each spot of the finished part's faces. The outer ones must
  be gone by the end and the inner ones never touched, so a wall is held to its size without regard to any lattice.

The moves are looked at many at a time (`Stretches`): a file has hundreds of thousands."""
import math
from dataclasses import dataclass, field

import numpy as np
import shapely

from aicad.kits.making.removal import dilate

TOUCH = 0.02  # mm: a rapid may skim the metal by the file's own rounding
THIN = 0.001  # mm: how far off a file's own steps the ones joined of them may lie
CELLS = 3_000_000  # columns' heights worked out together, at most


def lowest(px, py, d, r: float) -> np.ndarray:
    """How far under its start the lowest of a flat disc of radius `r` goes over each point as its middle runs straight by `d`
    (dx, dy, dz), the points given from where it starts (inf: never over it). Each of `d` broadcasts with the points."""
    dx, dy, dz = d
    long2 = dx * dx + dy * dy
    still = long2 < 1e-18
    safe = np.where(still, 1.0, long2)
    along = np.where(still, 0.0, (px * dx + py * dy) / safe)
    off2 = np.maximum(px * px + py * py - along * along * safe, 0.0)
    half = np.sqrt(np.maximum(r * r - off2, 0.0) / safe)
    first, last = np.maximum(along - half, 0.0), np.minimum(along + half, 1.0)
    fall = np.where(still, np.minimum(dz, 0.0), dz * np.where(dz < 0, last, first))
    return np.where((off2 <= r * r) & ((first <= last) | still), fall, np.inf)


def lowest_ball(px, py, d, r: float) -> np.ndarray:
    """`lowest` for the tip of a ball of radius `r`."""
    dx, dy, dz = d
    long = np.hypot(dx, dy)
    still = long < 1e-9
    safe = np.where(still, 1.0, long)
    along = np.where(still, 0.0, (px * dx + py * dy) / safe)
    half2 = r * r - np.maximum(px * px + py * py - along * along, 0.0)
    half = np.sqrt(np.maximum(half2, 0.0))
    fall = np.where(still, 0.0, dz / safe)
    best = np.clip(along - fall * half / np.sqrt(1 + fall * fall), 0.0, long)  # where on its way it is lowest over the point
    up2 = np.where(still, half2, half2 - (best - along) ** 2)
    return np.where(up2 >= 0, r - np.sqrt(np.maximum(up2, 0.0)) + np.where(still, np.minimum(dz, 0.0), fall * best), np.inf)


@dataclass
class Met:
    """The worst of one kind of trouble: how `deep` (mm), `where` (x, y, z of the tip) and on which `line`; `count` moves
    had it."""

    deep: float = 0.0
    where: tuple | None = None
    line: int = 0
    count: int = 0

    last: int = field(default=-1, repr=False)

    def add(self, deep: float, where, line: int) -> None:
        self.count += line != self.last
        self.last = line
        if deep > self.deep:
            self.deep, self.where, self.line = float(deep), tuple(map(float, where)), line


BANDS = 20  # over a cutter's width: cuts as wide as each other to this are told apart by their depth and chip alone
THINNER = 0.75  # a tooth's push goes with its chip's thickness to about this power (Kienzle, 1 - mc)


@dataclass
class Heaviest:
    """The heaviest a tool cuts: `deep` and `wide` (mm) of metal in its way square to its travel, at `feed` (mm/min) and `rpm`, on
    `line`; `hard`, what the cuts are told apart by."""

    hard: float = 0.0
    deep: float = 0.0
    wide: float = 0.0
    feed: float = 0.0
    rpm: float = 0.0
    line: int = 0


@dataclass
class SweepRecord:
    """What the moves met, by kind: `rapid`, `holder` (its shank or holder on the part or stock), `clamp`, `flute` (metal
    above its cutting edges); the `heaviest` cuts of each tool, one for each of `BANDS` widths; the volume (mm³) `gone`."""

    met: dict = field(default_factory=dict)
    heaviest: dict = field(default_factory=dict)
    gone: float = 0.0

    def add(self, kind: str, deep, where, line: int) -> None:
        self.met.setdefault(kind, Met()).add(deep, where, line)


class StockTops:
    """The stock as columns `pitch` apart, the first at `(x0, y0)`, `top` (ny, nx) their heights (-inf: none), `most` the
    highest there is to start with."""

    def __init__(self, x0: float, y0: float, pitch: float, top):
        self.x0, self.y0, self.pitch, self.top = x0, y0, pitch, np.array(top, float)
        self.most = float(self.top.max(initial=-math.inf))

    def window(self, a, b, r: float) -> tuple | None:
        """`(rows, columns, their x, their y)` of the columns a disc of `r` may be over between `a` and `b`; None: none."""
        ny, nx = self.top.shape
        i0 = max(int(math.ceil((min(a[0], b[0]) - r - self.x0) / self.pitch)), 0)
        i1 = min(int(math.floor((max(a[0], b[0]) + r - self.x0) / self.pitch)) + 1, nx)
        j0 = max(int(math.ceil((min(a[1], b[1]) - r - self.y0) / self.pitch)), 0)
        j1 = min(int(math.floor((max(a[1], b[1]) + r - self.y0) / self.pitch)) + 1, ny)
        if i0 >= i1 or j0 >= j1:
            return None
        return slice(j0, j1), slice(i0, i1), self.x0 + self.pitch * np.arange(i0, i1), self.y0 + self.pitch * np.arange(j0, j1)

    def padded(self, n: int) -> "StockTops":
        """A copy with `n` empty columns on every side."""
        return StockTops(self.x0 - n * self.pitch, self.y0 - n * self.pitch, self.pitch,
                       np.pad(self.top, n, constant_values=-np.inf))

    def at(self, field_, p) -> np.ndarray:
        """What `field_`, a value a column, is at the places `p` (n, 2) (inf: off the columns)."""
        i, j = (np.rint((p[:, k] - o) / self.pitch).astype(int) for k, o in ((0, self.x0), (1, self.y0)))
        ny, nx = field_.shape
        on = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        out = np.full(len(p), np.inf)
        out[on] = field_[j[on], i[on]]
        return out


def end_over(tool, x, y, d) -> np.ndarray:
    """How far over where its tip starts the end of `tool` goes over each point `(x, y)` from there, as it runs by `d`."""
    if tool.ball:
        return lowest_ball(x, y, d, tool.d / 2)
    return np.min([lowest(x, y, d, r) + z for r, z in _end(tool, outer=False)], axis=0)


def _end(tool, outer: bool) -> list:
    """The cutting end of `tool` (`making`'s `Cutter`) as flat discs `[(radius, height)]`, a drill's cone among them."""
    if tool.kind == "drill" and tool.point > 0:
        n = 12
        edge = [(tool.d / 2 * (k + (1 if outer else 0)) / n, tool.point * k / n) for k in range(n)]
        return edge if outer else [*edge[1:], (tool.d / 2, tool.point)]
    return tool.cutting(outer=outer)


def _joined(a, b, of, moves: list) -> tuple:
    """Level cuts one after another at one feed as fewer, longer ones, `THIN` off them at most: a CAM program writes a curve as
    thousands of steps a few hundredths long."""
    feed = np.array([0.0 if m.rapid or m.taps else m.feed for m in moves])[of]
    level = (np.abs(b[:, 2] - a[:, 2]) < 1e-9) & (feed > 0)
    new = np.ones(len(a) + 1, bool)
    new[1:-1] = ~(level[1:] & level[:-1] & (feed[1:] == feed[:-1]) & (np.abs(a[1:] - b[:-1]).max(axis=1) < 1e-9))
    keep = np.ones(len(a), bool)  # the stretches one of the new ones starts at
    starts = np.flatnonzero(new)
    for i, j in zip(starts[:-1], starts[1:]):
        if j - i < 3:
            continue
        corners = np.vstack([a[i:j, :2], b[j - 1:j, :2]])
        kept = shapely.get_coordinates(shapely.simplify(shapely.linestrings(corners), THIN, preserve_topology=False))
        k, seen = 0, 0
        keep[i:j] = False
        while seen < len(kept) - 1:  # its corners are some of the old ones, in order
            while corners[k, 0] != kept[seen, 0] or corners[k, 1] != kept[seen, 1]:
                k += 1
            keep[i + min(k, j - i - 1)] = True
            k, seen = k + 1, seen + 1
    at = np.flatnonzero(keep)
    return a[at], b[np.append(at[1:], len(a)) - 1], of[at]


@dataclass
class Stretches:
    """Straight stretches of one tool's travel, none longer than a quarter of its diameter: from `a` by `d` (n, 3), each of the move
    `of`."""

    a: np.ndarray
    d: np.ndarray
    of: np.ndarray

    @staticmethod
    def of_moves(moves: list, longest: float) -> "Stretches":
        ends = [(p[:-1], p[1:]) for p in (m.path if len(m.path) > 1 else np.vstack([m.path, m.path]) for m in moves)]
        a, b = (np.concatenate([e[k] for e in ends]) for k in (0, 1))
        of = np.repeat(np.arange(len(moves)), [len(e[0]) for e in ends])
        a, b, of = _joined(a, b, of, moves)
        n = np.maximum(np.ceil(np.linalg.norm((b - a)[:, :2], axis=1) / longest), 1).astype(int)
        step = np.repeat((b - a) / n[:, None], n, axis=0)
        k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        return Stretches(np.repeat(a, n, axis=0) + k[:, None] * step, step, np.repeat(of, n))


class MillingRun:
    """The moves of one setup carried out on `stock` (a `StockTops`), past `clamps` (another, or None). `loose`: how far (mm)
    the stock's own heights may be out."""

    def __init__(self, stock: StockTops, clamps: StockTops | None, loose: float = 0.0):
        self.stock, self.clamps, self.loose = stock, clamps, loose
        self.record = SweepRecord()
        self.cuts: list = []  # (tool, from, by, (its number, feed, rpm)): every cut's stretches

    def run(self, moves, tools: dict) -> SweepRecord:
        """Every move, `tools` the `Cutter` of each number."""
        k = 0
        while k < len(moves):
            number, start = moves[k].tool, k
            if moves[k].blind and number in tools:
                self._over(moves[k])
            while k < len(moves) and moves[k].tool == number and (k == start or not moves[k].blind):
                k += 1
            part = [m for m in moves[start:k] if not m.blind]
            if part and number in tools:
                self._with(tools[number], part)
        return self.record

    def _over(self, m) -> None:
        """A move whose way across is unknown: its tip must end above everything."""
        z = float(m.path[-1][2])
        over = max(float(self.stock.top.max(initial=-math.inf)), -math.inf if self.clamps is None else self.clamps.most)
        if z < over:
            self.record.add("blind", over - z, m.path[-1], m.line)

    def _with(self, tool, moves: list) -> None:
        """What one tool does between two changes."""
        s = Stretches.of_moves(moves, tool.d / 4)
        cuts = np.array([not (m.rapid or m.taps) for m in moves])[s.of]
        pace = np.array([(m.tool, m.feed, m.rpm) for m in moves], float)[s.of[cuts]]
        self.cuts.append((tool, s.a[cuts], s.d[cuts], pace))
        body = self._reaches(tool)
        size = int(math.ceil(1.25 * tool.d / self.stock.pitch)) + 2
        stock = self.stock.padded(size)
        weigh = _Weigh(self.record, tool)
        for k in range(0, len(s.a), max(CELLS // size ** 2, 1)):
            part = slice(k, k + max(CELLS // size ** 2, 1))
            self._some(tool, moves, Stretches(s.a[part], s.d[part], s.of[part]), stock, size, body, weigh)
        weigh.done()
        self.stock.top[:] = stock.top[size:-size, size:-size]

    def _some(self, tool, moves, s: Stretches, stock, size: int, body: list, weigh) -> None:
        low = np.minimum(s.a[:, 2], s.a[:, 2] + s.d[:, 2])
        middle = (s.a + s.d / 2)[:, :2]
        hits = [np.flatnonzero((low + z < what.most) & (what.at(high, middle) > low + z)) for what, _, _, z, _, high in body]
        meets: dict = {}
        for (what, kind, r, z, may, _), found in zip(body, hits):
            for k in found.tolist():
                meets.setdefault(k, []).append((what, kind, r, z, may))
        size = min(int(math.ceil((tool.d + float(np.abs(s.d[:, :2]).max())) / stock.pitch)) + 2, size)
        end, rows, cols = self._ends(tool, s, stock, size)
        reaches = (low < self.stock.most) & (rows >= 0) & (cols >= 0) & (rows + size <= stock.top.shape[0]) \
            & (cols + size <= stock.top.shape[1])
        far = np.hypot(s.d[:, 0], s.d[:, 1])
        for k in np.flatnonzero(reaches | np.isin(np.arange(len(low)), list(meets))).tolist():
            m = moves[s.of[k]]
            to = s.a[k] + s.d[k]
            if reaches[k] and not m.taps:
                top = stock.top[rows[k]:rows[k] + size, cols[k]:cols[k] + size]
                over = np.maximum(top - end[k], 0.0)
                deep = float(over.max())
                if m.rapid:
                    if deep > TOUCH + self.loose:
                        self.record.add("rapid", deep, to, m.line)
                else:
                    if deep > 0:
                        np.minimum(top, end[k], out=top)
                    if deep > tool.flute + TOUCH + self.loose:
                        self.record.add("flute", deep - tool.flute, to, m.line)
                    gone = float(over.sum()) * stock.pitch ** 2
                    self.record.gone += gone
                    weigh.add(m, far[k], gone, deep)
            for what, kind, r, z, may in meets.get(k, ()):
                self._hits(stock if what is self.stock else what, kind, m, s.a[k], s.d[k], r, z, may)

    @staticmethod
    def _ends(tool, s: Stretches, stock, size: int) -> tuple:
        """The height the tool brings each column of a square round each stretch down to, and the squares' first rows and
        columns."""
        near = np.minimum(s.a[:, :2], s.a[:, :2] + s.d[:, :2]) - tool.d / 2
        cols = np.ceil((near[:, 0] - stock.x0) / stock.pitch - 1e-9).astype(int)
        rows = np.ceil((near[:, 1] - stock.y0) / stock.pitch - 1e-9).astype(int)
        steps = stock.pitch * np.arange(size)
        px = (stock.x0 + cols * stock.pitch - s.a[:, 0])[:, None, None] + steps[None, None, :]
        py = (stock.y0 + rows * stock.pitch - s.a[:, 1])[:, None, None] + steps[None, :, None]
        by = tuple(s.d[:, k][:, None, None] for k in range(3))
        return end_over(tool, px, py, by) + s.a[:, 2][:, None, None], rows, cols

    def _reaches(self, tool) -> list:
        """What of `tool` may hit what: `[(columns, kind, its radius, its height, how deep is let pass, highest)]`, `highest`
        the most that stands anywhere it could be over in a stretch about each column. The stock only gets lower, so
        what this rules out stays so while the tool is in."""
        body = [(r, z) for r, z, _ in tool.body()]
        out = [(self.stock, "holder", r + 0.7 * self.stock.pitch, z, TOUCH + self.loose) for r, z in body]
        if self.clamps is not None:
            out += [(self.clamps, "clamp", r, z, TOUCH) for r, z in [(tool.d / 2, 0.0), *body]]
        return [(what, kind, r, z, may, dilate(what.top, r + tool.d / 8 + what.pitch, what.pitch)) for what, kind, r, z, may in out]

    def _hits(self, what: StockTops, kind: str, m, a, d, r: float, z: float, may: float) -> None:
        got = what.window(a, a + d, r)
        if got is None:
            return
        rows, cols, x, y = got
        under = lowest(x[None, :] - a[0], y[:, None] - a[1], d, r) + a[2] + z
        deep = np.where(np.isfinite(under), what.top[rows, cols] - under, -np.inf).max(initial=-math.inf)
        if deep > may:
            self.record.add(kind, float(deep), a + d, m.line)


class _Weigh:
    """How heavy `tool`'s cuts are, each read over half its own width of travel at a time: over less, one column more or
    fewer decides it."""

    def __init__(self, record: SweepRecord, tool):
        self.record, self.tool = record, tool
        self.move, self.far, self.volume, self.deep = None, 0.0, 0.0, 0.0

    def add(self, m, far: float, volume: float, deep: float) -> None:
        if self.move is not None and self.move.feed != m.feed:
            self.done()
        self.move, self.far, self.volume, self.deep = m, self.far + far, self.volume + volume, max(self.deep, deep)
        if self.far >= self.tool.d / 2:
            self.done()

    def done(self) -> None:
        m, far, volume, deep = self.move, max(self.far, self.tool.d / 2), self.volume, self.deep
        self.move, self.far, self.volume, self.deep = None, 0.0, 0.0, 0.0
        if deep <= 0:
            return
        wide = min(volume / far / deep, self.tool.d)
        best = self.record.heaviest.setdefault(m.tool, {}).setdefault(int(wide / self.tool.d * BANDS), Heaviest())
        half = min(wide / self.tool.d, 0.5)
        hard = deep * (m.feed / max(m.rpm, 1e-9) * math.sqrt(half * (1 - half))) ** THINNER
        if hard > best.hard:
            best.hard, best.deep, best.wide = hard, deep, wide
            best.feed, best.rpm, best.line = m.feed, m.rpm, m.line


def cut_down_to(cuts, xy, outer: bool) -> np.ndarray:
    """The lowest the `cuts` (`MillingRun.cuts`) go over each point of `xy` (n, 2). `outer`: a rounded end read a little fat, what
    it may have touched; else a little thin, what it surely took."""
    xy = np.asarray(xy, float)
    out = np.full(len(xy), np.inf)
    if not len(xy):
        return out
    points = shapely.points(xy)
    for tool, a, d, _ in cuts:
        flat = (np.abs(d[:, 2]) < 1e-9) | (np.hypot(d[:, 0], d[:, 1]) < 1e-9)
        bottom = np.round(a[:, 2] + np.minimum(d[:, 2], 0.0), 6)
        if tool.kind == "mill" and tool.point > 0:
            _under_cone(tool, a[flat], d[flat], bottom[flat], points, out)
            for radius, z in _end(tool, outer=outer):
                _slanting(a[~flat], d[~flat], xy, radius, z, out)
            continue
        if tool.ball:
            _slanting(a, d, xy, tool.d / 2, 0.0, out, lowest_ball)
            continue
        for radius, z in _end(tool, outer=outer):
            for level in np.unique(bottom[flat]):  # the deepest first: what it reaches no other takes lower
                due = np.flatnonzero(out > level + z)
                if len(due):
                    at = flat & (bottom == level)
                    lines = shapely.linestrings(np.stack([a[at, :2], a[at, :2] + d[at, :2]], axis=1))
                    out[due[_within(lines, points[due], radius)]] = level + z
            _slanting(a[~flat], d[~flat], xy, radius, z, out)
    return out


def _under_cone(tool, a, d, bottom, points, out) -> None:
    """Bring `out` down to where a chamfer mill's cone takes each point as it runs level or straight down."""
    for level in np.unique(bottom):
        at = bottom == level
        lines = shapely.linestrings(np.stack([a[at, :2], a[at, :2] + d[at, :2]], axis=1))
        (due, _), far = shapely.STRtree(lines).query_nearest(points, max_distance=tool.d / 2, return_distance=True, all_matches=False)
        up = np.maximum(far - tool.tip / 2, 0.0) * tool.point / ((tool.d - tool.tip) / 2)
        np.minimum.at(out, due, level + up)


def _within(lines, points, r: float) -> np.ndarray:
    """Which of `points` are within `r` of one of `lines`."""
    which, _ = shapely.STRtree(lines).query_nearest(points, max_distance=r * (1 + 1e-12), all_matches=False)
    return np.unique(which)


def _slanting(a, d, xy, r: float, z: float, out, end=lowest) -> None:
    """Bring `out` down to where the stretches take each point, whether they go down as they go along or not. `end`: the
    tool's end."""
    if not len(a):
        return
    tree = shapely.STRtree(shapely.points(xy))
    for part in (slice(k, k + 256) for k in range(0, len(a), 256)):
        a_, d_ = a[part], d[part]
        lines = shapely.linestrings(np.stack([a_[:, :2], a_[:, :2] + d_[:, :2]], axis=1))
        k, at = tree.query(lines, predicate="dwithin", distance=r)
        np.minimum.at(out, at, end(xy[at, 0] - a_[k, 0], xy[at, 1] - a_[k, 1], tuple(d_[k].T), r) + a_[k, 2] + z)


__all__ = ["Heaviest", "StockTops", "Met", "SweepRecord", "MillingRun", "cut_down_to", "end_over", "lowest", "lowest_ball"]
