"""A mesh drawn by hand for a flow in a plane: four-sided blocks whose cells follow their edges (`BlockPlan`), one cell thick.
It is what a benchmark needs, whose published figures come from grids of this kind: every cell is where you put it.

    plan = BlockPlan()
    plan.line("a", "b", (0, 0), (100, 0), 40)          # 40 cells along it
    ...
    plan.quad("a", "b", "c", "d")                      # its corners, anticlockwise; each side a line drawn before
    mesh = plan.mesh({"floor": [("a", "b")], ...}, thickness=1)

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math

import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh


def spaced(n: int, first: float = 1.0, last: float = 1.0) -> np.ndarray:
    """`n` cells' ends from 0 to 1, the cells growing evenly from size `first` to size `last` (only their ratio
    counts): `spaced(20, 1, 10)` is fine at its start."""
    sizes = np.geomspace(first, last, n)
    return np.concatenate([[0.0], np.cumsum(sizes) / sizes.sum()])


class BlockPlan:
    """Lines and blocks in the xy plane, mm."""

    def __init__(self):
        self.lines: dict = {}  # (from, to) -> (n + 1, 2) points
        self.quads: list = []

    def path(self, a: str, b: str, points) -> None:
        """The side from corner `a` to corner `b` through `points` (n + 1, 2)."""
        points = np.asarray(points, float)
        self.lines[a, b], self.lines[b, a] = points, points[::-1]

    def line(self, a: str, b: str, start, end, n: int, first: float = 1.0, last: float = 1.0) -> None:
        t = spaced(n, first, last)[:, None]
        self.path(a, b, np.asarray(start, float) * (1 - t) + np.asarray(end, float) * t)

    def arc(self, a: str, b: str, centre, radius: float, start: float, end: float, n: int) -> None:
        """An arc about `centre` from angle `start` to `end`, degrees."""
        t = np.radians(np.linspace(start, end, n + 1))
        self.path(a, b, np.column_stack([centre[0] + radius * np.cos(t), centre[1] + radius * np.sin(t)]))

    def quad(self, a: str, b: str, c: str, d: str) -> None:
        for side in ((a, b), (b, c), (c, d), (d, a)):
            if side not in self.lines:
                raise AnalysisError(f"block {a} {b} {c} {d}: no line from {side[0]} to {side[1]}")
        if len(self.lines[a, b]) != len(self.lines[d, c]) or len(self.lines[b, c]) != len(self.lines[a, d]):
            raise AnalysisError(f"block {a} {b} {c} {d}: opposite sides have different numbers of cells")
        self.quads.append((a, b, c, d))

    def _grid(self, a, b, c, d) -> np.ndarray:
        """A block's points (rows, columns, 2): each side's points kept, those between blended (Coons)."""
        s, n, w, e = self.lines[a, b], self.lines[d, c], self.lines[a, d], self.lines[b, c]

        def way(p):
            run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
            return run / run[-1]
        us, un, vw, ve = way(s), way(n), way(w), way(e)
        # where the line joining two opposite sides' points crosses the one joining the other two's
        u = (us[None] + vw[:, None] * (un - us)[None]) / (1 - (un - us)[None] * (ve - vw)[:, None])
        v = vw[:, None] + u * (ve - vw)[:, None]
        u, v = u[..., None], v[..., None]
        return ((1 - v) * s[None] + v * n[None] + (1 - u) * w[:, None] + u * e[:, None]
                - (1 - u) * (1 - v) * s[0] - u * (1 - v) * s[-1] - (1 - u) * v * n[0] - u * v * n[-1])

    def mesh(self, patches: dict, thickness: float = 1.0, flat: str = "flat") -> FieldMesh:
        """The blocks as one `FieldMesh`, `thickness` mm deep and one cell thick: `patches` names the outside sides
        (`{"wall": [("a", "b"), ...]}`), and the front and back are the patch `flat`."""
        points, quads, base = [], [], 0
        for q in self.quads:
            g = self._grid(*q)
            rows, cols = g.shape[:2]
            i = base + np.arange(rows * cols).reshape(rows, cols)
            quads.append(np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], axis=-1).reshape(-1, 4))
            points.append(g.reshape(-1, 2))
            base += rows * cols
        points, quads = np.concatenate(points), np.concatenate(quads)
        size = float(np.ptp(points, axis=0).max())
        snapped = np.round(points / size, 10)
        _, keep, to = np.unique(snapped, axis=0, return_index=True, return_inverse=True)
        points, quads = points[keep], to.ravel()[quads]
        turn = np.cross(np.append(points[quads[0, 1]] - points[quads[0, 0]], 0),
                        np.append(points[quads[0, 3]] - points[quads[0, 0]], 0))[2]
        if turn < 0:
            raise AnalysisError("a block's corners go round anticlockwise")
        n = len(points)
        solid = np.vstack([np.column_stack([points, np.full(n, z)]) for z in (0.0, thickness)])
        edges = np.concatenate([quads[:, [k, (k + 1) % 4]] for k in range(4)])  # each with its cell on its left
        code = {(int(a), int(b)) for a, b in edges}
        where = {tuple(p): i for i, p in enumerate(np.round(points / size, 10).tolist())}
        named = {}
        for name, sides in patches.items():
            rows = []
            for side in sides:
                ids = [where[tuple(p)] for p in np.round(self.lines[side] / size, 10).tolist()]
                for a, b in zip(ids[:-1], ids[1:]):
                    a, b = (a, b) if (a, b) in code else (b, a)
                    rows.append((a, b, b + n, a + n))
            named[name] = np.array(rows)
        named[flat] = np.concatenate([quads[:, ::-1], quads + n])
        return FieldMesh(solid, {"hex8": np.hstack([quads, quads + n])}, named)


def round_channel(size: float, *, length: float, flag: float = 0.0) -> BlockPlan:
    """The channel of Schäfer and Turek's cylinder (1996) and of Turek and Hron's flag (2006): 410 high, a Ø100 cylinder
    at (200, 200), `length` long, and behind it a flag 20 thick to x = 600 where `flag` is over 0. `size` is the cells'
    size at the cylinder, mm. Its sides are named by their corners: see `ROUND` for its patches."""
    p = BlockPlan()
    c, r, box = (200.0, 200.0), 50.0, 100.0
    at = {f"{x}{y}": (px, py) for x, px in zip("ABCDE", (0.0, 100.0, 300.0, 600.0, length))
          for y, py in zip("012345", (0.0, 100.0, 190.0, 210.0, 300.0, 410.0))}
    half = math.degrees(math.asin(10 / r))
    rim = {"sw": 225, "se": 315, "fl": 360 - half, "fu": 360 + half, "ne": 405, "nw": 495}
    on = {k: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for k, a in rim.items()}

    def cells(mm, coarser=1.0):
        return max(2, round(mm / (size * coarser)))
    around, side, thick = cells(math.pi * r / 2), cells(60), max(4, cells(20))
    out = cells(box - r)
    grow = (1.0, 5.0)
    # the ring round the cylinder
    p.arc("sw", "se", c, r, 225, 315, around)
    p.arc("nw", "sw", c, r, 135, 225, 2 * side + thick)
    p.arc("ne", "nw", c, r, 45, 135, around)
    p.arc("se", "fl", c, r, 315, 360 - half, side)
    p.arc("fl", "fu", c, r, -half, half, thick)
    p.arc("fu", "ne", c, r, half, 45, side)
    for rimmed, corner in (("sw", "B1"), ("se", "C1"), ("fl", "C2"), ("fu", "C3"), ("ne", "C4"), ("nw", "B4")):
        p.line(rimmed, corner, on[rimmed], at[corner], out, *grow)
    low = p.lines["nw", "sw"][:, 1]
    p.path("B4", "B1", np.column_stack([np.full(len(low), 100.0), 200 + (low - 200) * 100 / abs(low[0] - 200)]))
    for col, a, b in (("BC", "B", "C"),):
        for row in "0145":
            p.line(f"{a}{row}", f"{b}{row}", at[f"{a}{row}"], at[f"{b}{row}"], around)
    for col in "ABCDE":
        if col != "B":
            for lo, hi in (("1", "2"), ("3", "4")):
                p.line(col + lo, col + hi, at[col + lo], at[col + hi], side)
            p.line(col + "2", col + "3", at[col + "2"], at[col + "3"], thick)
        p.line(col + "0", col + "1", at[col + "0"], at[col + "1"], cells(100, 2), 1, 2.5)
        p.line(col + "4", col + "5", at[col + "4"], at[col + "5"], cells(110, 2), 2.5, 1)
    both = [p.lines["A1", "A2"], p.lines["A2", "A3"][1:], p.lines["A3", "A4"][1:]]
    p.path("A1", "A4", np.concatenate(both))
    for row in "0145":
        p.line("A" + row, "B" + row, at["A" + row], at["B" + row], cells(100, 2.5), 2, 1)
    for row in "012345":
        p.line("C" + row, "D" + row, at["C" + row], at["D" + row], cells(300, 1.8))
        p.line("D" + row, "E" + row, at["D" + row], at["E" + row], cells(length - 600, 5), 1, 6)
    for q in (("sw", "B1", "C1", "se"), ("nw", "B4", "B1", "sw"), ("ne", "C4", "B4", "nw"),
              ("se", "C1", "C2", "fl"), ("fu", "C3", "C4", "ne"), ("A0", "B0", "B1", "A1"), ("A1", "B1", "B4", "A4"),
              ("A4", "B4", "B5", "A5"), ("B0", "C0", "C1", "B1"), ("B4", "C4", "C5", "B5")):
        p.quad(*q)
    if not flag:
        p.quad("fl", "C2", "C3", "fu")
    for a, b in (("C", "D"), ("D", "E")):
        for lo, hi in (("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "5")):
            if not (flag and a == "C" and lo == "2"):
                p.quad(a + lo, b + lo, b + hi, a + hi)
    return p


ROUND = {"inlet": [("A0", "A1"), ("A1", "A4"), ("A4", "A5")],
         "outlet": [(f"E{i}", f"E{i + 1}") for i in range(5)],
         "walls": [(f"{a}{r}", f"{b}{r}") for r in "05" for a, b in ("AB", "BC", "CD", "DE")],
         "cylinder": [("nw", "sw"), ("sw", "se"), ("se", "fl"), ("fu", "ne"), ("ne", "nw")]}
OPEN = {**ROUND, "cylinder": [*ROUND["cylinder"], ("fl", "fu")]}
FLAGGED = {**ROUND, "flag": [("fl", "C2"), ("C2", "D2"), ("D2", "D3"), ("D3", "C3"), ("C3", "fu")]}
