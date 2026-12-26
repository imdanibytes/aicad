"""A route's G-code written and then cut: each setup's files asked of FreeCAD (`levels.plan_setup`), read back as the machine would
read them (`gcode_reader`), and run on the stock as the setups before left it (`sweep`). The finished part is held against what
all the files together leave.

What is cut is the text of the files alone. The route's own reading (`aicad.kits.making`) says only where the clamps stand and
what the blank was."""
import math
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.spatial import cKDTree

from aicad.kits.making.kernel.shapes import filled, spread_over
from aicad.kits.toolpath.freecad_ask import ask_freecad
from aicad.kits.toolpath.gcode_reader import CONTROLS, GcodeFile, read_gcode
from aicad.kits.toolpath.kernel.setup_plan import CONE, cam_tool, faces_finely, facing, plan_setup
from aicad.kits.toolpath.kernel.cutting_run import StockTops, SweepRecord, MillingRun, cut_down_to
from aicad.kits.toolpath.shorter import shortened

CUBES = 24_000_000  # of the stock's lattice, at most
SPOTS = 0.4  # mm: between the marks on a face
MOST = 400_000  # marks on a part, at most
JOINED = 0.2  # x the tolerance: how far off FreeCAD's own steps the ones joined of them may lie
BLEND = 0.01  # mm: how far the control may round a corner
CHORD = 0.2  # x the tolerance: how far the marks' mesh may lie off a round face


@dataclass
class SetupFiles:
    """One setup's G-code: its `plan`, each file's text by name (`files`), what each was read as (`reads`) and what its moves met
    (`record`); `minutes` it runs; its `cuts` and the `stock` they started on."""

    plan: object
    files: dict
    reads: dict
    record: SweepRecord
    minutes: float
    inputs: tuple
    cuts: list = field(repr=False, default_factory=list)
    stock: object = field(repr=False, default=None)


@dataclass
class Marks:
    """Points on the finished part's faces: `p`, the way out `n`, the face each is `on`; `low` and `high`, whether metal just
    inside each is still there and just outside it is gone, once cut."""

    p: np.ndarray
    n: np.ndarray
    on: np.ndarray
    kept: np.ndarray
    gone: np.ndarray


def _tops(tris, x0: float, y0: float, pitch: float, nx: int, ny: int) -> np.ndarray:
    """The highest of the surface `tris` over each column of a lattice (-inf: none)."""
    out = np.full((ny, nx), -np.inf)
    for t in tris:
        a, b, c = t
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-12:
            continue
        i0, j0 = (max(int(math.ceil((t[:, k].min() - o) / pitch - 1e-9)), 0) for k, o in ((0, x0), (1, y0)))
        i1, j1 = (min(int(math.floor((t[:, k].max() - o) / pitch + 1e-9)) + 1, n) for k, o, n in ((0, x0, nx), (1, y0, ny)))
        if i0 >= i1 or j0 >= j1:
            continue
        x, y = x0 + pitch * np.arange(i0, i1)[None, :], y0 + pitch * np.arange(j0, j1)[:, None]
        v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
        w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
        z = a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2])
        window = out[j0:j1, i0:i1]
        np.maximum(window, np.where((v >= -1e-9) & (w >= -1e-9) & (v + w <= 1 + 1e-9), z, -np.inf), out=window)
    return out


def marks_of(fine: list, tol: float) -> Marks:
    """Points over every face (`fine`, its triangles), none within twice `tol` of the face's own edge: beside an edge what is
    just outside one face may be the next one's metal."""
    area = sum(float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()) / 2 for t in fine)
    step = max(SPOTS, math.sqrt(area / MOST))
    p, n, on = [], [], []
    for i, t in enumerate(fine):
        q, which = spread_over(t, step)
        rim = _rim(t, tol)
        if len(rim):
            far = cKDTree(rim).query(q, distance_upper_bound=2.5 * tol)[0] > 2 * tol
            q, which = q[far], which[far]
        p.append(q)
        n.append(_facing(t)[which])
        on.append(np.full(len(q), i))
    p, n, on = np.concatenate(p), np.concatenate(n), np.concatenate(on)
    return Marks(p, n, on, np.ones(len(p), bool), np.zeros(len(p), bool))


def _corners(t) -> np.ndarray:
    """The number of each triangle's corners (n, 3), one number a place."""
    return np.unique(t.reshape(-1, 3).round(6), axis=0, return_inverse=True)[1].reshape(-1, 3)


def _facing(t) -> np.ndarray:
    """Which way the face looks at each of its triangles, evened with those round it by their areas: a sliver beside the top of a
    dome has three corners in a line along it, and leans anywhere."""
    corners, n = _corners(t), np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    at = np.zeros((corners.max() + 1, 3))
    for k in range(3):
        np.add.at(at, corners[:, k], n)
    even = (at / np.maximum(np.linalg.norm(at, axis=1), 1e-300)[:, None])[corners].sum(axis=1)
    return even / np.maximum(np.linalg.norm(even, axis=1), 1e-300)[:, None]


def _rim(t, tol: float) -> np.ndarray:
    """Points `tol` apart along the edges only one triangle of the face has."""
    corners = _corners(t)
    pairs = np.concatenate([corners[:, [0, 1]], corners[:, [1, 2]], corners[:, [2, 0]]])
    ends = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    _, first, count = np.unique(np.sort(pairs, axis=1), axis=0, return_index=True, return_counts=True)
    out = [np.zeros((0, 3))]
    for a, b in ends[first[count == 1]]:
        k = np.linspace(0, 1, int(math.ceil(np.linalg.norm(b - a) / tol)) + 1)[:, None]
        out.append(a + k * (b - a))
    return np.concatenate(out)


class GcodeRun:
    """The G-code of the route `run` was read of (making's `Run`), `cuts` its tools' (`toolpath.cut`) by the tool's id, on
    `machine`, held to `tol` mm. `zero`: how each setup's zero is set, by its name."""

    def __init__(self, run, machine, cuts: dict, tol: float, zero: dict):
        self.run, self.machine, self.tol = run, machine, tol
        self.control = CONTROLS[machine.control]
        self.fine = faces_finely(run.piece, min(CHORD * tol, 0.01))
        plan_faces, self.facing = faces_finely(run.piece, 0.003), facing(run.piece)
        self.raw = run.piece.blank(run.route.blank, run.stock)[0]
        self.marks = marks_of(self.fine, tol)
        self.exempt = self._drilled_floors()
        self.before: list = []  # (turn, lattice) of the setups done
        self.setups = [self._setup(k, plan_faces, cuts, zero) for k in range(len(run.stages))]

    def _drilled_floors(self) -> np.ndarray:
        """Which marks are on the bottom of a drilled hole: the drill's point leaves a cone under it."""
        out = np.zeros(len(self.marks.p), bool)
        for b in self.run.bores:
            if b.drilled is None:
                continue
            rel = self.marks.p - b.at
            t = rel @ b.way
            off = np.linalg.norm(rel - t[:, None] * b.way, axis=1)
            out |= np.isin(self.marks.on, list(b.faces)) & (off <= b.d / 2 - self.tol) & (np.abs(t - b.depth) <= CONE * b.d)
        return out

    # --- a setup ----------------------------------------------------------------------------------------------------

    def _setup(self, k: int, faces: list, cuts: dict, zero: dict) -> SetupFiles:
        stage = self.run.stages[k]
        plan = plan_setup(self.run, k, faces, self.facing, cuts, self.control, zero.get(stage.setup.name, "corner"))
        files, inputs = {}, ()
        if plan.programs:
            tools = [cam_tool(n, c) for n, c in plan.numbers.items()]
            answer = ask_freecad(plan.programs, tools, plan.stock, plan.safe, self.machine.control, BLEND)
            files, inputs = answer.value, answer.inputs
        files = {name: self._headed(plan, name, shortened(text, JOINED * self.tol)) for name, text in files.items()}
        reads = {name: read_gcode(text, self.control, tool=None if self.control.changes else self._only(plan, name), blend=BLEND)
                 for name, text in files.items()}
        stock, loose = self._stock(stage)
        o = plan.origin
        grid = stage.grid
        clamps = StockTops(grid.x0, grid.y0, grid.h, stage.fixed)
        swept = MillingRun(stock, clamps, loose)
        raw = StockTops(stock.x0, stock.y0, stock.pitch, stock.top)
        tools = {n: self._cutter(c.tool.tool) for n, c in plan.numbers.items()}
        for read in reads.values():
            swept.run([replace(m, path=m.path + o) for m in read.moves], tools)
        self._mark(stage, swept.cuts)
        self.before.append((stage.turn, stock))
        return SetupFiles(plan, files, reads, swept.record, sum(r.minutes(self.machine.rapid) for r in reads.values()), inputs,
                          swept.cuts, raw)

    @staticmethod
    def _cutter(tool):
        return replace(tool, point=CONE * tool.d) if tool.kind == "drill" and not tool.point else tool

    def _only(self, plan, name: str) -> int:
        return next(p.operations[0].tool for p in plan.programs if p.name == name)

    def _headed(self, plan, name: str, text: str) -> str:
        """The file with its setup, its zero and its tools at its head, in comments."""
        used = {op.tool for p in plan.programs if p.name == name for op in p.operations}
        said = [f"{plan.stage.setup.name} of {self.run.piece.node.part.path}, written by FreeCAD, its short steps joined by aicad, for {self.control.named}",
                plan.zero, *(f"T{n}: {plan.numbers[n].tool.name}, {plan.numbers[n].tool.tool.out:g}mm out of its holder"
                             for n in sorted(used)),
                "checked by simulation only: run it in air first"]
        lines = [f"({line.replace('(', '[').replace(')', ']')})" for line in said]
        body = text.splitlines()
        at = 1 if body and body[0].strip() == "%" else 0
        return "\n".join([*body[:at], *lines, *body[at:]]) + "\n"

    # --- the stock --------------------------------------------------------------------------------------------------

    def _stock(self, stage) -> tuple:
        """The stock's columns in this setup's axes as the setups before left it, and how far their heights may be out."""
        tris = self.raw @ stage.turn.T
        lo, hi = tris.reshape(-1, 3).min(axis=0), tris.reshape(-1, 3).max(axis=0)
        size = hi - lo
        pitch = max(min(self.run.h / 2, 0.25), float((size.prod() / CUBES) ** (1 / 3)))
        x0, y0 = lo[0] + pitch / 2, lo[1] + pitch / 2
        nx, ny = (int(math.floor((size[a] - pitch / 2) / pitch)) + 1 for a in (0, 1))
        if not self.before:
            return StockTops(x0, y0, pitch, _tops(tris, x0, y0, pitch, nx, ny)), 0.0
        nz = int(math.ceil(size[2] / pitch))
        origin = np.array([x0, y0, lo[2] + pitch / 2])
        full = filled(tris, origin, pitch, (nx, ny, nz))
        where = np.argwhere(full)
        p = (origin + pitch * where) @ stage.turn  # the piece's own axes
        still = np.ones(len(p), bool)
        for turn, left in self.before:
            q = p @ turn.T
            i = np.clip(np.rint((q[:, 0] - left.x0) / left.pitch).astype(int), 0, left.top.shape[1] - 1)
            j = np.clip(np.rint((q[:, 1] - left.y0) / left.pitch).astype(int), 0, left.top.shape[0] - 1)
            still &= q[:, 2] <= left.top[j, i]
        top = np.full((ny, nx), -np.inf)
        w = where[still]
        np.maximum.at(top, (w[:, 1], w[:, 0]), origin[2] + pitch * (w[:, 2] + 0.5))
        return StockTops(x0, y0, pitch, top), pitch

    def _mark(self, stage, cuts) -> None:
        """What this setup's cuts did to the marks."""
        m, turn = self.marks, stage.turn
        for off, outer in ((-self.tol, True), (self.tol, False)):
            q = (m.p + off * m.n) @ turn.T
            low = cut_down_to(cuts, q[:, :2], outer)
            cut = low < q[:, 2]
            if off < 0:
                m.kept &= ~cut
            else:
                m.gone |= cut

    # --- the part ---------------------------------------------------------------------------------------------------

    def gouged(self) -> dict:
        """`{face: the marks where the cut went in past the tolerance}`."""
        return self._by_face(~self.marks.kept & ~self.exempt)

    def left(self) -> dict:
        """`{face: the marks still under metal}`, of the faces the route is there to cut."""
        due = np.isin(self.marks.on, list(self.run.needed))
        return self._by_face(due & ~self.marks.gone & ~self.exempt)

    def _by_face(self, wrong) -> dict:
        at = np.flatnonzero(wrong)
        return {int(i): at[self.marks.on[at] == i] for i in np.unique(self.marks.on[at])}

    def cut_at(self, which, inside, outside) -> tuple:
        """`(kept, gone)` of the marks `which`: whether metal `inside` (mm) each is still there and `outside` (mm) it is gone, once
        every setup is cut."""
        p, n = self.marks.p[which], self.marks.n[which]
        kept, gone = np.ones(len(p), bool), np.zeros(len(p), bool)
        for s in self.setups:
            for off, outer in ((-inside, True), (outside, False)):
                q = (p + np.broadcast_to(off, len(p))[:, None] * n) @ s.plan.stage.turn.T
                cut = cut_down_to(s.cuts, q[:, :2], outer) < q[:, 2]
                if outer:
                    kept &= ~cut
                else:
                    gone |= cut
        return kept, gone

    def depth_of(self, bad, outside: bool) -> float:
        """How far (mm) past the tolerance the worst of the marks `bad` is out: metal `outside` the face still there, or gone
        from inside it."""
        m, reach = self.marks, self.tol
        while reach < 50:
            reach *= 2
            p = m.p[bad] + (reach if outside else -reach) * m.n[bad]
            cut = np.zeros(len(p), bool)
            for s in self.setups:
                q = p @ s.plan.stage.turn.T
                cut |= cut_down_to(s.cuts, q[:, :2], not outside) < q[:, 2]
            if (cut.all() if outside else not cut.any()):
                break
        return reach


__all__ = ["GcodeFile", "GcodeRun", "SetupFiles"]
