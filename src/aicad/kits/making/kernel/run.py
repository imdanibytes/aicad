"""A route carried out on a part's body: the material after every setup, and what each tool swept.

The finished body is a height map over each setup's plane, read off its mesh; the material still there is cubes
(`removal.Blocks`), carried from setup to setup and seen from each one's own direction. A tool never goes below the
finished body, so a route can fail to make a face but never cuts into one.

**When a face is made.** Every point of a face (a lattice at the route's `fine`) must have been swept by a cutter: at
the point itself where the face looks up the spindle, and `slack` off it where it stands along the tool (the map
can't tell where a wall is any closer). A point beside an inside corner has no room `slack` off it: it goes by the
face's points next to it. A face with no point that has room is read the other way, by what no tool of these sizes
could reach (`MAYBE`): swept so, it is `unread` rather than made.

**Holes** are made by a drill of their own diameter along the setup's axis (then a tap, where they are tapped), or
by a mill that sweeps them."""
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import cKDTree

from aicad.kernel.faces import FaceKey, bounds
from aicad.kits.making.kernel.shapes import blank_of, blocks_of, spread_over, triangles
from aicad.kits.making.removal import MAYBE, SURE, Grid, cleared, highest_within, mill, under
from aicad.kits.making.route import AsCast, Vise
from aicad.refs.faceset import resolve

CLEAR = 1.0  # mm: kept between a tool and a clamp
SAME = 0.05  # mm: a drill of this diameter, or a height, is that one
LOOKS_UP = 0.95  # a face whose normal is this near the spindle's is read at its own height
SAME_WAY = 0.9999  # a hole's axis along the setup's
ROOM = 0.9  # x slack: a point with the part nearer than this has no room off it
FAR = 1e6  # mm: from outside the part
MADE, UNREAD, LEFT = "made", "unread", "left"


@dataclass
class Bore:
    """One hole of the part's `Holes`: its axis in the part's axes, mouth to `depth`, its drill's diameter `d`, the
    `thread` tapped in it (its diameter, None: none), whether it goes `through`; `drilled` and `tapped` name the setup
    that did it, `why` what stopped each tool that tried."""

    name: str
    at: np.ndarray
    way: np.ndarray
    depth: float
    d: float
    thread: float | None
    thread_depth: float
    through: bool
    drilled: str | None = None
    tapped: str | None = None
    why: list = field(default_factory=list)


@dataclass
class Stage:
    """One setup carried out: its plane's `grid` and axes `turn`; the finished part and the clamps as height maps
    (`part`, `fixed`); the material before and after (`start`, `left`); each mill's `(tool, Cut, what it
    swept)`; `swept`, the lowest
    any mill swept at each cell; the `contacts` that hold the part, each clamp's force; `wrong`, what is amiss with how
    it is held; `rough`, whether it stands on a face still as the blank had it."""

    setup: object
    turn: np.ndarray
    grid: Grid
    part: np.ndarray
    fixed: np.ndarray
    start: np.ndarray
    left: np.ndarray
    swept: np.ndarray
    cuts: list
    before: object
    contacts: list = field(default_factory=list)
    patches: list = field(default_factory=list)  # (points, whether held every way or only along the spindle)
    clamps: dict = field(default_factory=dict)
    wrong: list = field(default_factory=list)
    rough: bool = False


class Run:
    """`route` carried out on `node`'s body (`sense`: `removal.SURE` or `MAYBE`)."""

    def __init__(self, node, route, profile, sense: str = SURE):
        from aicad.kits.cast.kernel.cast_lints import machined_test
        from aicad.kits.making.kernel.holds import hold_of

        self.node, self.route, self.sense = node, route, sense
        self.h, self.slack = route.fine, route.slack
        self.spacing = self.h / 3
        self.spread = self.h / math.sqrt(2) + self.spacing / math.sqrt(2)
        body = node.local_body.shape
        self.faces, self.tris, on = triangles(body)
        self.keys = {FaceKey(f): i for i, f in enumerate(self.faces)}
        self.points, which = spread_over(self.tris, self.spacing)
        self.on = on[which]
        a, b, c = (self.tris[:, k] for k in range(3))
        n = np.cross(b - a, c - a)
        self.tri_n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
        self.normals = self.tri_n[which]
        self.holes = self._hole_faces()
        self.machined = machined_test(node)
        blank, unread = blank_of(body, route.blank, self.machined, self.holes)
        self.unread_blank = [self.index(FaceKey(f)) for f in unread]
        raw = triangles(blank)[1]
        self.box = (raw.reshape(-1, 3).min(axis=0), raw.reshape(-1, 3).max(axis=0))
        self.blocks, self.raw = blocks_of(raw, self.h, self.box)
        self.solid = blocks_of(self.tris, self.h, self.box)[1]  # the finished part, on the same cubes
        if sense == MAYBE:
            self.blocks.full = self.raw
        self.needed = self._needed()
        self.bores = self._bores(profile)
        self.cylinders = []  # (point, way, radius, from, to) drilled so far, the part's axes
        # a lattice of the faces to judge them by, one point a cube of `fine`
        mine = np.flatnonzero(np.isin(self.on, list(self.needed)))
        at = np.rint((self.points[mine] - self.box[0]) / self.h).astype(np.int64) + 1
        wide = at.max(axis=0) + 1
        keys = ((at[:, 0] * wide[1] + at[:, 1]) * wide[2] + at[:, 2]) * len(self.faces) + self.on[mine]
        first = mine[np.unique(keys, return_index=True)[1]]
        self.p, self.pn, self.pf = self.points[first], self.normals[first], self.on[first]
        self.done = np.zeros(len(first), bool)
        self.by = np.full(len(first), -1)
        self.bored = np.zeros(len(first), bool)  # made by a drill
        self.stages = []
        self.hold_of = hold_of
        for k, setup in enumerate(route.setups):
            self.stages.append(self._stage(k, setup))
        self.state = self._judged()

    # --- the part ---------------------------------------------------------------------------------------------------

    def index(self, key) -> int:
        """The place in `faces` of the face with this `FaceKey`."""
        return self.keys[key]

    def _hole_faces(self) -> set:
        from aicad.core.features import Holes

        return {key for key, tags in self.node.local_body.table.faces.items()
                if any(isinstance(t.feature, Holes) for t in tags)}

    def _needed(self) -> set:
        """The faces a tool must make: a casting's machined faces and holes; every face of a block but those that lie on
        a side it has no stock on."""
        if isinstance(self.route.blank, AsCast):
            return {i for i, f in enumerate(self.faces) if FaceKey(f) in self.holes or self.machined(f)}
        lo, hi = np.asarray(bounds(self.node.local_body.shape)).reshape(2, 3)
        out = set()
        for i in range(len(self.faces)):
            p = self.points[self.on == i]
            on_side = any(extra == 0 and np.abs(p[:, a] - (lo, hi)[s][a]).max() < 1e-6
                          for a, sides in enumerate(self.route.blank.extra) for s, extra in enumerate(sides))
            if not on_side:
                out.add(i)
        return out

    def _bores(self, profile) -> list:
        from aicad.core.features import Holes
        from aicad.hole.kernel.hole_checks import hole_axes
        from aicad.process import process_of

        out, table = [], self.node.local_body.table.faces
        for h in self.node.part.features:
            if not isinstance(h, Holes):
                continue
            mine = [i for i, f in enumerate(self.faces)
                    if any(t.feature is h for t in table.get(FaceKey(f), ()))]
            pts = self.points[np.isin(self.on, mine)]
            spec = h.spec
            d = 2 * h.r if spec is None else spec.resolve(process_of(self.node.part, profile).value,
                                                          profile).segments[-1].d
            thread = None
            if spec is not None and spec.purpose == "tapped":
                thread = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
            for a in hole_axes(self.node, h):
                at, way = np.asarray(a.point, float), np.asarray(a.direction, float)
                rel = pts - at
                t = rel @ way
                off = np.linalg.norm(rel - t[:, None] * way, axis=1)
                wall = t[off <= d / 2 + SAME]
                if not len(wall):
                    continue
                depth = float(wall.max())
                tl = getattr(spec, "thread_length", None)
                out.append(Bore(a.name(h), at, way, depth, float(d), None if thread is None else float(thread),
                                float(tl.value) if tl is not None else depth,
                                not self.within(self.solid, at + (depth + 1.5 * self.h) * way)))
        return out

    def within(self, cubes, p) -> bool:
        at = np.rint((np.asarray(p) - self.blocks.origin) / self.h).astype(int)
        return bool((at >= 0).all() and (at < cubes.shape).all() and cubes[tuple(at)])

    # --- a setup ----------------------------------------------------------------------------------------------------

    def _turn(self, setup) -> np.ndarray:
        up = np.asarray(setup.up, float)
        if isinstance(setup.hold, Vise):  # the jaws close along y
            y = np.asarray(self.plane(setup.hold.fixed)[1])
        else:
            y = np.eye(3)[int(np.argmin(np.abs(up)))]
        y = y - (y @ up) * up
        length = np.linalg.norm(y)
        y = y / length if length > 0.1 else np.eye(3)[int(np.argmin(np.abs(up)))]
        y = y - (y @ up) * up
        y /= np.linalg.norm(y)
        return np.array([np.cross(y, up), y, up])

    def plane(self, ref) -> tuple:
        """`(face index, normal, a point)` of the flat face `ref` names (its largest)."""
        got = [self.index(f) for f in resolve(self.node.local_body.table, self.node.selected(ref).tag).keys]
        i = max(got, key=lambda k: int((self.on == k).sum()))
        at = int(np.flatnonzero(self.on == i)[0])
        return i, self.normals[at], self.points[at]

    def _stage(self, k: int, setup) -> Stage:
        turn = self._turn(setup)
        ends = np.array([[(self.box[i][0], self.box[j][1], self.box[m][2]) for m in (0, 1)] for j in (0, 1)
                         for i in (0, 1)]).reshape(-1, 3) @ turn.T
        widest = max(max([t.tool.d / 2] + [r for r, _, _ in t.tool.body()]) for t in setup.tools)
        grid = Grid.over(ends.min(axis=0), ends.max(axis=0), widest + max(t.tool.d for t in setup.tools) / 2 + 2 * self.h,
                         self.h)
        part = grid.splat(self.points @ turn.T)
        if self.sense == SURE:
            start = self.blocks.top(turn, grid)
        else:
            p = self.blocks.middles() @ turn.T
            start = grid.splat(p - (0, 0, self.blocks.reach))
        stage = Stage(setup, turn, grid, part, grid.empty(), start, start, grid.empty(np.inf), [], self.blocks)
        self.hold_of(self, k, stage)
        now = start
        for t in setup.tools:
            if t.tool.kind == "mill":
                cut = mill(t.tool, part, now, stage.fixed, self.h, self.spread, self.sense, CLEAR)
                swept = cleared(t.tool, cut.tip, self.h, self.spread, self.sense)
                stage.cuts.append((t, cut, swept))
                now = cut.left
                np.minimum(stage.swept, swept, out=stage.swept)
            else:
                now = self._bored(stage, t, now)
        stage.left = now
        self._mark(k, stage)
        over = under(now, grid, self.blocks.reach)
        reach = self.blocks.reach

        def gone(p):
            q = p @ turn.T
            i, j, ok = grid.cells(q)
            out = ok & (q[:, 2] - reach >= np.where(ok, over[np.clip(j, 0, grid.ny - 1), np.clip(i, 0, grid.nx - 1)],
                                                    np.inf))
            for at, way, r, a, b in self.cylinders:
                rel = p - at
                t = rel @ way
                off = np.linalg.norm(rel - t[:, None] * way, axis=1)
                out |= (off + reach <= r) & (t - reach >= a) & (t + reach <= b)
            return out

        self.blocks = self.blocks.drop(gone)
        return stage

    def _bored(self, stage, t, now):
        """The holes tool `t` drills or taps in this setup, and the material's top after it."""
        up, grid, tool = stage.turn[2], stage.grid, t.tool
        for b in self.bores:
            size = b.d if tool.kind == "drill" else b.thread
            if size is None or abs(tool.d - size) > SAME or (b.tapped if tool.kind == "tap" else b.drilled):
                continue
            along = float(b.way @ up)
            if along > -SAME_WAY and not (b.through and along > SAME_WAY):
                continue
            who = f"{stage.setup.name}: the {tool.name}"
            deep = b.thread_depth if tool.kind == "tap" else b.depth
            far = along > 0  # drilled from the hole's far side
            mouth, end = (b.at + b.depth * b.way, b.at + (b.depth - deep) * b.way) if far else (b.at, b.at + deep * b.way)
            m, e = stage.turn @ mouth, stage.turn @ end
            if tool.kind == "tap" and b.drilled is None:
                b.why.append(f"{who} comes before its hole is drilled")
                continue
            r = tool.d / 2
            over, _ = highest_within(stage.part, grid, m[:2], r - self.spread)
            if over > m[2] + 2 * self.h:
                b.why.append(f"{who} can't get to it past the part, which stands over it")
                continue
            if tool.kind == "drill" and tool.flute < deep - SAME:
                b.why.append(f"{who} has {tool.flute:g}mm of flutes for a hole {deep:g}mm deep")
                continue
            low, _ = highest_within(stage.fixed, grid, m[:2], r)
            if low > e[2] - SAME:
                b.why.append(f"{who} would meet a clamp or the table")
                continue
            short, on = 0.0, ""
            s = 1.0 if self.sense == SURE else -1.0
            for radius, z, what in tool.body():
                if radius <= r + SAME:
                    continue
                for name, tops, gap in (("the part", now, 0.0), ("a clamp", stage.fixed, CLEAR)):
                    top, _ = highest_within(tops, grid, m[:2], radius + s * self.spread + gap)
                    if top - (e[2] + z) > short:
                        short, on = top - (e[2] + z), name
            if short > 0:
                b.why.append(f"{who}'s holder meets {on}: it needs {math.ceil(short):g}mm more out of its holder "
                             f"({tool.out + math.ceil(short):g}mm)")
                continue
            if tool.kind == "tap":
                b.tapped = stage.setup.name
                continue
            b.drilled = stage.setup.name
            out = self.slack + SAME if b.through else 0.0  # it breaks through, past what stock is left there
            self.cylinders.append((b.at, b.way, r, *((-out, FAR) if far else (-FAR, b.depth + out))))
            yy, xx = np.mgrid[0:grid.ny, 0:grid.nx]
            hit = np.hypot(grid.x0 + xx * grid.h - m[0], grid.y0 + yy * grid.h - m[1]) <= r - s * self.spread
            now = np.where(hit, np.minimum(now, e[2]), now)
        return now

    # --- what is made -----------------------------------------------------------------------------------------------

    def swept(self, stage, p, n, off: float, low=None) -> np.ndarray:
        """Which points `p` (with outward normals `n`) this setup's mills swept: at their own height where the face
        looks up, else `off` away from it (`low`: one mill's own map)."""
        up = stage.turn[2]
        level = n @ up > LOOKS_UP
        q = (p + np.where(level[:, None], 0.0, off) * n) @ stage.turn.T
        i, j, ok = stage.grid.cells(q)
        low = np.where(ok, (stage.swept if low is None else low)[np.clip(j, 0, stage.grid.ny - 1), np.clip(i, 0, stage.grid.nx - 1)], np.inf)
        return low <= q[:, 2] + SAME

    def _mark(self, k: int, stage) -> None:
        got = self.swept(stage, self.p, self.pn, self.slack if self.sense == SURE else SAME)
        for at, way, r, a, b in self.cylinders:
            rel = self.p - at
            t = rel @ way
            off = np.linalg.norm(rel - t[:, None] * way, axis=1)
            in_it = (off <= r + SAME) & (t >= a - SAME) & (t <= b + SAME)
            self.bored |= in_it
            got |= in_it
        fresh = got & ~self.done
        self.done |= got
        self.by[fresh] = k

    def _judged(self) -> dict:
        """Each needed face's `(verdict, its points not swept)`."""
        out = {}
        tight = np.zeros(len(self.p), bool)
        late = np.flatnonzero(~self.done)
        if len(late):
            q = self.p[late] + self.slack * self.pn[late]
            tight[late] = cKDTree(self.points[::3]).query(q, distance_upper_bound=self.slack)[0] < ROOM * self.slack
        for i in sorted(self.needed):
            mine = np.flatnonzero(self.pf == i)
            good, bad = mine[self.done[mine]], mine[~self.done[mine]]
            hard = bad[~tight[bad]]
            soft = bad[tight[bad]]
            if len(soft):
                near = cKDTree(self.p[good]).query(self.p[soft])[0] <= 2 * self.slack if len(good) else np.zeros(
                    len(soft), bool)
                soft = soft[~near]
            if len(hard):
                out[i] = (LEFT, np.concatenate([hard, soft]))
            elif len(soft):
                out[i] = (UNREAD, soft)
            else:
                out[i] = (MADE, soft)
        return out

    def made_before(self, i: int, k: int) -> bool:
        """Whether face `i` was all cut before setup `k`."""
        mine = self.pf == i
        return bool(mine.any()) and bool((self.done[mine] & (self.by[mine] < k)).mean() > 0.5)
