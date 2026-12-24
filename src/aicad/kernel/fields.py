"""Fields a render colours its parts by (`aicad render --field NAME`): a value at every point of a part's body, from
the model's own solve, drawn through a colour scale with a bar beside the picture.

A field comes from what solved the part: a kit gives its own parts' (`Kit(part_fields=...)`; the flex kit's
`flex.make` mechanisms, `aicad.kits.flex.kernel.flex_fields`), `stress` (MPa) and `deflection` (mm: how far each point has
moved from the rest pose). A point that has none is drawn grey.

`field_of(built, name, profile)` reads the field over the rendered subtree: a `Painted` with one `PartField` per part it
colours, and its range (0 to the largest value of any node or body corner, so every view shares one scale)."""
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.errors import AicadError
from aicad.kit.output_section import each

BAD_ARGS_CODE = "bad-render-args"
NAMES = ("stress", "deflection")
UNITS = {"stress": "MPa", "deflection": "mm"}
# the colour scale: matplotlib's viridis at 0, 1/4, 1/2, 3/4 and 1, linear between (dark blue low to yellow high)
SCALE = ((68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37))
EDGE_STEP = 0.2  # mm: the deflection a body's outline is sampled to


@dataclass(frozen=True)
class PartField:
    """One part's field: `path` the part, `placement` its local-to-world `gp_Trsf` (None: none), and `values(points,
    tol)`, the field at (n, 2) points of the part's own xy (NaN where it has none; `tol` mm the reach onto a flank)."""

    path: str
    placement: object
    values: object = field(repr=False)


@dataclass(frozen=True)
class Painted:
    """A field over the rendered parts: `name`, `unit`, `spans` (one per part), its range `lo` to `hi`, `peak` (where
    the largest value is, in words) and `note` (what it reads)."""

    name: str
    unit: str
    spans: tuple
    lo: float
    hi: float
    peak: str
    note: str

    def colours(self, values: np.ndarray) -> np.ndarray:
        """(n, 3) colours of `values` on the scale from `lo` to `hi` (NaN values are left NaN)."""
        return colour_scale((values - self.lo) / ((self.hi - self.lo) or 1.0))


def colour_scale(t: np.ndarray) -> np.ndarray:
    """(n, 3) colours of fractions `t` (clipped to 0..1) on `SCALE`."""
    stops = np.array(SCALE, dtype=float)
    x = np.clip(np.asarray(t, dtype=float), 0.0, 1.0) * (len(stops) - 1)
    i = np.minimum(np.floor(np.nan_to_num(x)).astype(int), len(stops) - 2)
    f = (x - i)[:, None]
    out = stops[i] * (1 - f) + stops[i + 1] * f
    out[np.isnan(x)] = np.nan
    return out


# --- geometry ------------------------------------------------------------------------------------------------------


def outline(face, step: float = EDGE_STEP) -> np.ndarray:
    """(k, 2, 2) segments of every edge of a face in the xy plane, sampled to `step` mm."""
    out = []
    ex = TopExp_Explorer(face, TopAbs_EDGE)
    while ex.More():
        curve = BRepAdaptor_Curve(TopoDS.Edge(ex.Current()))
        sampler = GCPnts_QuasiUniformDeflection(curve, step * 0.05)
        if sampler.IsDone() and sampler.NbPoints() >= 2:
            pts = np.array([(sampler.Value(j).X(), sampler.Value(j).Y()) for j in range(1, sampler.NbPoints() + 1)])
            out.append(np.stack([pts[:-1], pts[1:]], axis=1))
        ex.Next()
    return np.concatenate(out) if out else np.zeros((0, 2, 2))


def inside(points: np.ndarray, segments: np.ndarray, tol: float) -> np.ndarray:
    """Whether each of (n, 2) `points` lies inside the closed outline `segments` (k, 2, 2) (even-odd, so a hole's
    outline counts), or within `tol` of it."""
    n = len(points)
    hit = np.zeros(n, dtype=bool)
    near = np.full(n, np.inf)
    if not n or not len(segments):
        return hit
    x, y = points[:, 0], points[:, 1]
    for (ax, ay), (bx, by) in segments:
        cross = (ay > y) != (by > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = ax + (y - ay) * (bx - ax) / (by - ay)
        hit ^= cross & (x < xi)
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / length2, 0.0, 1.0) if length2 > 0 else np.zeros(n)
        near = np.minimum(near, np.hypot(x - ax - t * dx, y - ay - t * dy))
    return hit | (near <= tol)


def along(points: np.ndarray, line: np.ndarray) -> tuple:
    """`(s, offset, k, f)` of each of (n, 2) `points` against the polyline `line` (m, 2): its nearest segment `k`,
    the fraction `f` along it (clipped 0..1), its arc fraction `s` along the whole line (0..1, before 0 or past 1 off
    the ends by the overshoot's share), and its signed offset from it (positive on the left, seen along the line)."""
    seg = np.diff(line, axis=0)
    lengths = np.hypot(seg[:, 0], seg[:, 1])
    total = float(lengths.sum()) or 1.0
    starts = np.concatenate([[0.0], np.cumsum(lengths)[:-1]])
    best = np.full(len(points), np.inf)
    k = np.zeros(len(points), dtype=int)
    f = np.zeros(len(points))
    raw = np.zeros(len(points))
    for j, (a, d, length) in enumerate(zip(line[:-1], seg, lengths)):
        rel = points - a
        u = (rel @ d) / (length * length) if length > 0 else np.zeros(len(points))
        c = np.clip(u, 0.0, 1.0)
        dist = np.hypot(rel[:, 0] - c * d[0], rel[:, 1] - c * d[1])
        better = dist < best
        best = np.where(better, dist, best)
        k = np.where(better, j, k)
        f = np.where(better, c, f)
        raw = np.where(better, u, raw)
    d = seg[k]
    rel = points - line[k]
    offset = (d[:, 0] * rel[:, 1] - d[:, 1] * rel[:, 0]) / np.where(lengths[k] > 0, lengths[k], 1.0)
    first, last = k == 0, k == len(seg) - 1
    over = np.where(first & (raw < 0), raw, np.where(last & (raw > 1), raw - 1, 0.0)) * lengths[k]
    s = (starts[k] + f * lengths[k] + over) / total
    return s, offset, k, f


def field_of(built, name: str, profile=None) -> Painted:
    """The field `name` over `built`'s subtree (`NAMES`); `bad-render-args` naming what gives one when no part in it
    has it."""
    from aicad.kernel.mass import nodes
    from aicad.profile import Profile

    if name not in NAMES:
        raise AicadError(f"unknown field {name!r}; fields: {', '.join(NAMES)} (from the flex kit's mechanisms)",
                         code=BAD_ARGS_CODE)
    profile = profile or Profile()
    spans, peaks, notes = [], [], []
    for node in nodes(built):
        got = next((g for span in each("part_fields") if (g := span(node, name, profile)) is not None), None)
        if got is None:
            continue
        span, peak, words, note = got
        spans.append(span)
        peaks.append((peak, f"{words}" if words else ""))
        notes.append(note)
    if not spans:
        raise AicadError(f"--field {name}: no part under {built.part.path} has one; a field comes from a part the flex "
                         f"kit built (flex.make)", code=BAD_ARGS_CODE)
    hi, where = max(peaks, key=lambda p: p[0])
    unit = UNITS[name]
    return Painted(name, unit, tuple(spans), 0.0, hi if hi > 0 else 1.0, f"peak {hi:.3g}{unit}: {where}",
                 "; ".join(notes))
