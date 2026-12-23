"""Fields a render colours its parts by (`aicad render --field NAME`): a value at every point of a part's body, from
the model's own solve, drawn through a colour scale with a bar beside the picture.

A field comes from what solved the part. The flex kit (`aicad.kits.flex`, plan item 14: the gripper's finding 10)
gives two, for a part `flex.make` built, at the drive's pose the part is built at (a travel, a crank's turn or a load):

- `stress` (MPa): each leaf's bending and axial stress, read through its thickness as a beam's, `sigma = N/A + M y/I`
  (`aicad.structure.flexure`'s node fibres, linear between the two surfaces), its magnitude; the end nodes' bending
  times the root's Kt (`flex_rules.kt_root`), every node's a notch's (`kt_notch`), as `flex stress` reads them. A leaf's root fillet, beyond its
  thickness, and the bodies carry no stress the solve knows: they are drawn grey. The stress is the material's own
  modulus's (a displacement drive's shape does not depend on it; its stress does).
- `deflection` (mm): how far each point has moved from the rest pose (the print): a body's by its rigid motion, a
  leaf's between its nodes'.

A point is a leaf's when it lies within the leaf's half thickness of the bent centreline, between its two ends; else a
body's when it lies in (or within `tol` of) one of the body's moved outline sketches. A face of the part that is
neither (a cut's wall far inside a body is still inside it) has no value and is drawn grey.

`field_of(built, name, profile)` reads the field over the rendered subtree: a `Painted` with one `PartField` per part it
colours, and its range (0 to the largest value of any node or body corner, so every view shares one scale)."""
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.errors import AicadError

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


def _outline(face, step: float = EDGE_STEP) -> np.ndarray:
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


# --- the flex kit's fields ------------------------------------------------------------------------------------------


@dataclass
class _Leaf:
    name: str
    t: float
    line: np.ndarray  # (m, 2) the bent centreline
    mean: np.ndarray  # (m,) each node's axial stress
    half: np.ndarray  # (m,) each node's bending stress at the surface (left side positive)
    moved: np.ndarray  # (m,) each node's distance from its rest point


def _flex_span(node, name: str, profile):
    """`(Span, peak value, peak words, note)` of a part the flex kit built, or None."""
    from aicad.analysis.kernel.backbone_reader import material_at
    from aicad.kernel.flexures import _fibres, _frame
    from aicad.kernel.sketch import sketch_face
    from aicad.kits import flex
    from aicad.structure.flexure import ELEMENTS

    part = node.part
    design = flex.design_of(part)
    if design is None:
        return None
    travel = part.__dict__.get("_flex_travel", 0.0)
    material, data = material_at(part, profile)
    e = getattr(getattr(data, "e", None), "value", None)
    if name == "stress" and e is None:
        raise AicadError(f"--field stress: aicad has no stiffness for {part.path}'s material {material!r}, so its "
                         f"leaves' stress is unknown; give it a printed material aicad has (aicad help materials)",
                         code=BAD_ARGS_CODE)
    e = e or flex.NOMINAL_E
    state = flex.solve_at(design, travel, e)
    model = design.model(e)
    leaves = []
    for x, mx in zip(design.leaves, model.leaves):
        a, b = np.array(mx.pa, float), np.array(mx.pb, float)
        rest = np.array([a + (b - a) * i / ELEMENTS for i in range(ELEMENTS + 1)])
        if state is None:
            line, mean, half, moved = rest, np.zeros(len(rest)), np.zeros(len(rest)), np.zeros(len(rest))
        else:
            ls = state.leaves[x.name]
            line = np.asarray(ls.nodes, float)[:, :2]
            fib = np.array(_fibres(ls, x.kts()), float)  # (left, right) surface stresses, each node's Kt as flex stress
            mean, half = (fib[:, 0] + fib[:, 1]) / 2, (fib[:, 0] - fib[:, 1]) / 2
            moved = np.hypot(*(line - rest).T)
        leaves.append(_Leaf(x.name, x.t, line, mean, half, moved))
    moves = flex.motions(design, state, model)
    pieces = flex.pieces(design, state, model)
    bodies = []
    for b in design.bodies:
        segs = [_outline(sketch_face(s.kind, s.dims, _frame(s), owner=f"{part.path}.{b.name}").face)
                for s in pieces[b.name][1]]
        bodies.append((b.name, moves[b.name], segs))  # one outline a sketch: two that overlap are not a hole

    def body_moved(motion, pts):
        tx, ty, th = motion
        c, s = math.cos(th), math.sin(th)
        qx, qy = pts[:, 0] - tx, pts[:, 1] - ty  # back to rest: p0 = R^T (p - t)
        rx, ry = c * qx + s * qy, -s * qx + c * qy
        return np.hypot(pts[:, 0] - rx, pts[:, 1] - ry)

    def values(points: np.ndarray, tol: float) -> np.ndarray:
        out = np.full(len(points), np.nan)
        done = np.zeros(len(points), dtype=bool)
        for leaf in leaves:
            s, offset, k, f = along(points, leaf.line)
            h = leaf.t / 2
            mine = ~done & (np.abs(offset) <= h + tol) & (s >= 0) & (s <= 1)
            if not mine.any():
                continue
            kk, ff = k[mine], f[mine]
            if name == "stress":
                mean = leaf.mean[kk] * (1 - ff) + leaf.mean[kk + 1] * ff
                half = leaf.half[kk] * (1 - ff) + leaf.half[kk + 1] * ff
                y = np.clip(offset[mine] / h, -1.0, 1.0)
                out[mine] = np.abs(mean + half * y)
            else:
                out[mine] = leaf.moved[kk] * (1 - ff) + leaf.moved[kk + 1] * ff
            done |= mine
        for _, motion, segs in bodies:
            left = ~done
            if not left.any():
                break
            idx = np.nonzero(left)[0]
            got = np.zeros(len(idx), dtype=bool)
            for outline in segs:
                got |= inside(points[idx], outline, tol)
            idx = idx[got]
            if name == "deflection":
                out[idx] = body_moved(motion, points[idx])
            done[idx] = True
        return out

    if name == "stress":
        peaks = [(float(np.max(np.abs(leaf.mean) + np.abs(leaf.half))), leaf) for leaf in leaves]
        peak, leaf = max(peaks, key=lambda p: p[0]) if peaks else (0.0, None)
        words = "no leaf" if leaf is None else (
            f"{leaf.name} {_where(leaf, np.argmax(np.abs(leaf.mean) + np.abs(leaf.half)))}")
        note = (f"{part.path}: the leaves' stress at {design.drive.text(travel, 'g')}, {material} at E {e:g}MPa, the roots' "
                f"and notches' Kt counted; bodies and root fillets grey")
    else:
        corner = [(max((float(np.max(body_moved(m, o[:, 0]))) for o in segs if len(o)), default=0.0), n)
                  for n, m, segs in bodies]
        tips = [(float(np.max(leaf.moved)), leaf.name) for leaf in leaves]
        peak, where = max(corner + tips, key=lambda p: p[0]) if corner or tips else (0.0, "")
        words = where
        note = f"{part.path}: how far each point moved from the print (rest) to {design.drive.text(travel, 'g')}"
    return PartField(part.path, node.placement, values), peak, words, note


def _where(leaf: _Leaf, k: int) -> str:
    last = len(leaf.line) - 1
    return "at its root" if k in (0, last) else f"{k / last:.0%} along it"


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
        got = _flex_span(node, name, profile)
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
