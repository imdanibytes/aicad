"""What `aicad render --field` colours a mechanism by (`Kit(part_fields=...)`): two fields of a part `flex.make` built, at
the drive's pose the part is built at (a travel, a crank's turn or a load):

- `stress` (MPa): each leaf's bending and axial stress, read through its thickness as a beam's, `sigma = N/A + M y/I`
  (`aicad.kits.flex.flexure`'s node fibres, linear between the two surfaces), its magnitude; the end nodes' bending
  times the root's Kt (`flex_rules.kt_root`), every node's a notch's (`kt_notch`), as `flex stress` reads them. A leaf's root fillet, beyond its
  thickness, and the bodies carry no stress the solve knows: they are drawn grey. The stress is the material's own
  modulus's (a displacement drive's shape does not depend on it; its stress does).
- `deflection` (mm): how far each point has moved from the rest pose (the print): a body's by its rigid motion, a
  leaf's between its nodes'.

A point is a leaf's when it lies within the leaf's half thickness of the bent centreline, between its two ends; else a
body's when it lies in (or within `tol` of) one of the body's moved outline sketches. A face of the part that is
neither (a cut's wall far inside a body is still inside it) has no value and is drawn grey."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.analysis.kernel.backbone_reader import material_at
from aicad.errors import AicadError
from aicad.kernel.fields import BAD_ARGS_CODE, PartField, along, inside, outline
from aicad.kernel.sketch import sketch_face
from aicad.kits import flex
from aicad.kits.flex.kernel.flexures import _fibres, _frame
from aicad.kits.flex.flexure import ELEMENTS


@dataclass
class _Leaf:
    name: str
    t: float
    line: np.ndarray  # (m, 2) the bent centreline
    mean: np.ndarray  # (m,) each node's axial stress
    half: np.ndarray  # (m,) each node's bending stress at the surface (left side positive)
    moved: np.ndarray  # (m,) each node's distance from its rest point


def span(node, name: str, profile):
    """`(PartField, peak value, peak words, note)` of a part `flex.make` built (`Kit(part_fields=...)`),
    or None."""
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
        segs = [outline(sketch_face(s.kind, s.dims, _frame(s), owner=f"{part.path}.{b.name}").face)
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
