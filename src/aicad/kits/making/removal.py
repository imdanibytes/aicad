"""What a rotating tool can cut from one direction, as height maps over the plane square to the tool's axis.

A tool that comes straight down meets, over each point of that plane, the highest thing there. So the finished part,
the clamps and the material still to be cut are each a height map, and a tool (cutter, shank, holder) is a stack of
flat discs. The lowest the tool's tip may go at a point is the highest thing under any of its discs, less that disc's
height: a dilation. What the tool then clears is an erosion of those tip heights by its cutting discs.

**Which way the errors fall.** A map holds, per cell of side `h`, the highest thing found anywhere in the cell, so a
cell's reading stands for points up to `h/sqrt(2)` from its middle. `SURE` makes every tool that much larger as an
obstacle and that much smaller as a cutter: what it clears, the real tool clears without touching anything. `MAYBE`
does the opposite: what it can't clear, no such tool can. A place cleared by `MAYBE` and not by `SURE` isn't decided at
this `h`.

**Order.** `mill` starts from the material as it stands and cuts it down in passes, each pass checked against what the
last one left, so its answer is a sequence that can be carried out and not only an end state that would be clear.

Pure Python: numpy and scipy, never OCP."""
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import maximum_filter, maximum_filter1d

SURE, MAYBE = "sure", "maybe"
RINGS = 8  # flat discs a rounded cutter end is read as
CONE_STEP = 0.1  # mm: the height of the discs a cone is read as, at most
SETTLED = 1e-3  # mm: a pass that lowers nothing by more than this is the last
PASSES = 200


@dataclass(frozen=True)
class HeightGrid:
    """The cells of a setup's plane: the first cell's middle at `(x0, y0)`, `nx` by `ny` of them, `h` apart."""

    x0: float
    y0: float
    nx: int
    ny: int
    h: float

    @classmethod
    def over(cls, lo, hi, margin: float, h: float) -> "HeightGrid":
        """The grid that covers the box from `lo` to `hi` (its x and y) and `margin` round it."""
        x0, y0 = float(lo[0]) - margin, float(lo[1]) - margin
        return cls(x0, y0, int(math.ceil((hi[0] + margin - x0) / h)) + 1, int(math.ceil((hi[1] + margin - y0) / h)) + 1,
                   h)

    def cells(self, xy) -> tuple:
        """`(column, row, inside)` of each point of `xy`."""
        xy = np.asarray(xy, float)
        i = np.rint((xy[..., 0] - self.x0) / self.h).astype(np.int64)
        j = np.rint((xy[..., 1] - self.y0) / self.h).astype(np.int64)
        return i, j, (i >= 0) & (i < self.nx) & (j >= 0) & (j < self.ny)

    def empty(self, value: float = -np.inf) -> np.ndarray:
        return np.full((self.ny, self.nx), value, np.float64)

    def splat(self, points, onto=None) -> np.ndarray:
        """The highest of `points` (x, y, z) in each cell, over `onto` when given."""
        out = self.empty() if onto is None else onto
        p = np.asarray(points, float).reshape(-1, 3)
        i, j, ok = self.cells(p)
        np.maximum.at(out.ravel(), (j[ok] * self.nx + i[ok]), p[ok, 2])
        return out

    def box(self, lo, hi, onto) -> np.ndarray:
        """`onto` with a box from `lo` to `hi` (setup axes) standing in it: every cell the box may touch."""
        i0, i1 = (int(math.floor((v - self.x0) / self.h + 0.5 - e)) for v, e in ((lo[0], 1e-9), (hi[0], -1e-9)))
        j0, j1 = (int(math.floor((v - self.y0) / self.h + 0.5 - e)) for v, e in ((lo[1], 1e-9), (hi[1], -1e-9)))
        part = onto[max(j0, 0):max(j1 + 1, 0), max(i0, 0):max(i1 + 1, 0)]
        np.maximum(part, hi[2], out=part)
        return onto


def dilate(field_, r: float, h: float) -> np.ndarray:
    """At each cell the highest of `field_` within `r` of it (cell middles), a disc of `r`; `r` under 0: nothing."""
    if r < 0:
        return np.full(field_.shape, -np.inf)
    n = int(math.floor(r / h + 1e-9))
    ny = field_.shape[0]
    out = np.full(field_.shape, -np.inf)
    rows: dict = {}
    for dy in range(n + 1):
        rows.setdefault(int(math.floor(math.sqrt(max((r / h) ** 2 - dy * dy, 0.0)) + 1e-9)), []).append(dy)
    for half, dys in rows.items():
        line = maximum_filter1d(field_, 2 * half + 1, axis=1, mode="constant", cval=-np.inf) if half else field_
        for dy in dys:
            if dy >= ny:
                continue
            np.maximum(out[:ny - dy], line[dy:], out=out[:ny - dy])
            if dy:
                np.maximum(out[dy:], line[:ny - dy], out=out[dy:])
    return out


def erode(field_, r: float, h: float) -> np.ndarray:
    """At each cell the lowest of `field_` within `r` of it; `r` under 0: nothing (+inf)."""
    return -dilate(-field_, r, h)


@dataclass(frozen=True)
class Cutter:
    """A cutter in its holder, sizes in mm from its tip up: cutting diameter `d` with end corner radius `corner` (d/2: a
    ball) over `flute`; a neck or shank of `shank` from there to the holder's face, `out` above the tip; then the
    holder, `((diameter, length), ...)` from its face up, its last step taken to go on up as the spindle's nose.
    `point`: a drill's or a chamfer mill's, the height of its cone, `tip` across at its end (a chamfer mill cuts with it)."""

    name: str
    d: float
    flute: float
    out: float
    holder: tuple
    corner: float = 0.0
    shank: float | None = None
    kind: str = "mill"
    point: float = 0.0
    tip: float = 0.0

    @property
    def ball(self) -> bool:
        """Whether its end is half a ball."""
        return self.kind == "mill" and self.corner > self.d / 2 - 1e-9

    def fault(self) -> str | None:
        """What is wrong with these sizes, or None."""
        sizes = (self.d, self.flute, self.out, self.corner, self.point, self.shank or 0.0)
        if not all(math.isfinite(v) for v in sizes) or not (self.d > 0 and self.flute > 0):
            return "its diameter and flute length are over 0"
        if not 0 <= self.corner <= self.d / 2 + 1e-9:
            return f"its corner radius {self.corner:g}mm is over half its {self.d:g}mm diameter"
        if self.out < self.flute - 1e-9:
            return f"it stands {self.out:g}mm out of its holder, less than its {self.flute:g}mm of flutes"
        if not self.holder or not all(a > 0 and b > 0 for a, b in self.holder):
            return "its holder is one or more (diameter, length) steps"
        return None

    def cutting(self, outer: bool) -> list:
        """The cutting end as flat discs, `[(radius, height above the tip)]`: `outer`, discs the end lies inside (an
        obstacle's reading), else discs that lie inside it (what it clears)."""
        r, c = self.d / 2, self.corner
        if self.kind == "mill" and self.point > 0:
            n = max(RINGS, math.ceil(self.point / CONE_STEP))
            out = [(self.tip / 2 + (r - self.tip / 2) * k / n, self.point * k / n) for k in range(n + 1)]
            return [(out[k + 1][0], out[k][1]) for k in range(n)] if outer else out
        if c <= 1e-9:
            return [(r, 0.0)]
        out = []
        for k in range(RINGS + 1):  # points up the corner's arc
            a = math.pi / 2 * k / RINGS
            out.append((r - c + c * math.sin(a), c * (1 - math.cos(a))))
        if outer:
            return [(out[k + 1][0], out[k][1]) for k in range(RINGS)]
        return out

    def body(self) -> list:
        """What doesn't cut and is wider than what does, `[(radius, height of its lower face above the tip, what it
        is)]`. A shank no wider than the cutter follows it down the hole it has made, in passes no deeper than the
        flutes."""
        rows = [(self.shank / 2, self.flute, "shank")] if self.shank is not None and self.shank > self.d else []
        at = self.out
        for d, length in self.holder:
            rows.append((d / 2, at, "holder"))
            at += length
        return rows


@dataclass
class Pass:
    """What a tool did: `left`, the top of the material after it; `tip`, the lowest its tip went at each cell; `free`,
    the lowest its cutting end alone could go (no shank or holder, the material gone); `passes` it took."""

    left: np.ndarray
    tip: np.ndarray
    free: np.ndarray
    passes: int


def _signs(sense: str) -> float:
    return 1.0 if sense == SURE else -1.0


def tip_floor(tool: Cutter, part, fixed, h: float, spread: float, sense: str = SURE, clear: float = 0.0) -> np.ndarray:
    """The lowest `tool`'s tip may go at each cell for its cutting end to miss the finished `part` and clear what is
    `fixed` (clamps, the table) by `clear` sideways. `spread`: how far a map's reading may lie from its cell's middle."""
    s = _signs(sense)
    out = np.full(part.shape, -np.inf)
    for r, z in tool.cutting(outer=sense == SURE):
        np.maximum(out, dilate(part, r + s * spread, h) - z, out=out)
        np.maximum(out, dilate(fixed, r + s * spread + clear, h) - z, out=out)
    return out


def body_floor(tool: Cutter, left, fixed, h: float, spread: float, sense: str = SURE, clear: float = 0.0) -> np.ndarray:
    """The lowest `tool`'s tip may go for its shank and holder to clear the material `left` and what is `fixed`."""
    s = _signs(sense)
    out = np.full(left.shape, -np.inf)
    for r, z, what in tool.body():
        gap = clear if what == "holder" else 0.0
        np.maximum(out, dilate(np.maximum(left, fixed), r + s * spread + gap, h) - z, out=out)
    return out


def cleared(tool: Cutter, tip, h: float, spread: float, sense: str = SURE) -> np.ndarray:
    """The height each cell is cut down to with the tip at `tip` over every cell."""
    s = _signs(sense)
    out = np.full(tip.shape, np.inf)
    for r, z in tool.cutting(outer=sense != SURE):
        np.minimum(out, erode(tip, r - s * spread, h) + z, out=out)
    return out


def mill(tool: Cutter, part, left, fixed, h: float, spread: float, sense: str = SURE, clear: float = 0.0) -> Pass:
    """`tool` taken over the whole setup as deep as it may go: from the material `left`, in passes, down to `part`."""
    free = tip_floor(tool, part, fixed, h, spread, sense, clear)
    now, tip = left, None
    for n in range(1, PASSES + 1):
        tip = np.maximum(free, body_floor(tool, now, fixed, h, spread, sense, clear))
        after = np.minimum(now, np.maximum(cleared(tool, tip, h, spread, sense), part))
        with np.errstate(invalid="ignore"):
            moved = np.nanmax(np.where(np.isfinite(now), now - after, 0.0))
        now = after
        if moved <= SETTLED:
            break
    return Pass(now, tip, free, n)


def highest_within(field_, grid: HeightGrid, xy, r: float) -> tuple:
    """`(height, (row, column))` of the highest cell of `field_` within `r` of the point `xy` (-inf: none)."""
    n = int(math.ceil(r / grid.h)) + 1
    i, j, _ = grid.cells(np.asarray(xy, float))
    i0, i1, j0, j1 = max(int(i) - n, 0), min(int(i) + n + 1, grid.nx), max(int(j) - n, 0), min(int(j) + n + 1, grid.ny)
    if i0 >= i1 or j0 >= j1:
        return -math.inf, None
    x = grid.x0 + np.arange(i0, i1) * grid.h - xy[0]
    y = grid.y0 + np.arange(j0, j1) * grid.h - xy[1]
    part = np.where(x[None, :] ** 2 + y[:, None] ** 2 <= r * r, field_[j0:j1, i0:i1], -np.inf)
    k = np.unravel_index(int(np.argmax(part)), part.shape)
    return float(part[k]), (j0 + int(k[0]), i0 + int(k[1]))


@dataclass
class Blocks:
    """The material as cubes of side `pitch` in the part's own axes: `full[i, j, k]` is True where the cube at
    `origin + pitch * (i, j, k)` (its middle) may hold any material."""

    origin: np.ndarray
    pitch: float
    full: np.ndarray
    _at: np.ndarray | None = field(default=None, repr=False)

    @property
    def reach(self) -> float:
        """How far a cube's corner is from its middle."""
        return self.pitch * math.sqrt(3) / 2

    def middles(self) -> np.ndarray:
        """The middles of the cubes that may hold material."""
        return self.origin + self.pitch * np.argwhere(self.full)

    def top(self, turn, grid: HeightGrid) -> np.ndarray:
        """The highest material over each cell of a setup turned by `turn` (rows its axes): never too low."""
        p = self.middles() @ np.asarray(turn).T
        p[:, 2] += self.reach
        return maximum_filter(grid.splat(p), 2 * int(math.ceil(self.reach / grid.h)) + 1)

    def drop(self, gone, drilled=()) -> "Blocks":
        """These cubes without those `gone` says are wholly cut away (called with the middles of the full ones), nor
        those wholly inside a round hole of `drilled`: `(a point of its axis, its way, radius, from, to)`."""
        full = self.full.copy()
        where = np.argwhere(full)
        out = gone(self.origin + self.pitch * where)
        w = where[out]
        full[w[:, 0], w[:, 1], w[:, 2]] = False
        far = self.pitch * math.hypot(*self.full.shape)
        for at, way, r, a, b in drilled:
            ends = np.array([at + min(max(t, -far), far) * way for t in (a, b)])
            lo, hi = ((v - self.origin) / self.pitch for v in (ends.min(axis=0) - r, ends.max(axis=0) + r))
            lo, hi = np.maximum(np.floor(lo).astype(int), 0), np.minimum(np.ceil(hi).astype(int) + 1, full.shape)
            if (hi <= lo).any():
                continue
            box = full[tuple(slice(i, j) for i, j in zip(lo, hi))]
            rel = self.origin + self.pitch * (np.moveaxis(np.indices(box.shape), 0, -1) + lo) - at
            t = rel @ way
            off = np.sqrt(np.maximum(np.einsum("...i,...i", rel, rel) - t * t, 0.0))
            box[(off + self.reach <= r) & (t - self.reach >= a) & (t + self.reach <= b)] = False
        return Blocks(self.origin, self.pitch, full)


def under(left, grid: HeightGrid, reach: float) -> np.ndarray:
    """`left` as a cube `reach` from middle to corner must clear it: the highest within `reach` of each cell."""
    return maximum_filter(left, 2 * int(math.ceil(reach / grid.h)) + 1)
