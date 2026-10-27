"""Box culling at scale (M6c spec §6): the pairs of axis-aligned boxes that meet, by a sort-and-sweep with numpy
arrays rather than a Python double loop, so a pattern against itself costs `O(n log n + k)` for `k` candidates.

- `overlapping_pairs(a, b, tol)`: boxes as `(n, 6)` arrays (`xmin, ymin, zmin, xmax, ymax, zmax`), the pairs `(i, j)`
  whose boxes are within `tol` on every axis (`a.lo - b.hi <= tol` and `b.lo - a.hi <= tol`; `strict`: `<`; a
  per-box `gaps_a` / `gaps_b` adds `gap_i + gap_j` to `tol`), in the double loop's order: by `i`, then `j`. With
  `b` None, one set against itself, each pair once (`i < j`). Touching boxes meet at `tol=0`; a negative `tol`
  asks for an overlap deeper than `-tol`.
- `double_loop(...)`: the same pairs by the Python double loop (the reference the tests hold the sweep to).
- `bnd_arrays(boxes)`: OCCT `Bnd_Box`es as the arrays `Bnd_Box.IsOut` reads (raw bounds and gaps), or None for
  a void, whole or open box, which a caller then tests one by one as before.
- `bnd_meeting(a, b)`: the pairs `not a[i].IsOut(b[j])`, by the sweep, exactly as the double loop finds them.

The sweep is exact: candidates come from binary searches on the sorted lower bounds along one axis with a little
slack (a superset of the true pairs), then each candidate is tested with the same float expressions the double
loop evaluates, on all three axes."""

from __future__ import annotations

import numpy as np

_REL = 1e-9  # the searches' slack, relative: far above float error, so the candidates hold every true pair
_FEW = 64  # `bnd_meeting`: below this many pairs, `IsOut` pair by pair is quicker than making the arrays


def _array(boxes) -> np.ndarray:
    return np.asarray(boxes, dtype=float).reshape(-1, 6)


def _sweep_axis(boxes: np.ndarray) -> int:
    """The axis to sweep along: the one the boxes spread furthest along for their size (a row of screws along y is
    swept along y, where few of them meet), x on a tie. Any axis gives the same pairs; this one, fewer candidates."""
    centres = (boxes[:, :3] + boxes[:, 3:]) / 2
    spread = centres.max(axis=0) - centres.min(axis=0)
    size = np.abs(np.mean(boxes[:, 3:] - boxes[:, :3], axis=0))
    return int(np.argmax(spread / (size + 1e-9)))


def _ranges(starts: np.ndarray, stops: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """`(owner, k)` for every `k` in `range(starts[o], stops[o])`, flattened."""
    counts = np.maximum(stops - starts, 0)
    total = int(counts.sum())
    if total == 0:
        return np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.intp)
    owner = np.repeat(np.arange(len(starts), dtype=np.intp), counts)
    offsets = np.cumsum(counts) - counts
    k = np.arange(total, dtype=np.intp) - np.repeat(offsets - starts, counts)
    return owner, k


def overlapping_pairs(boxes_a, boxes_b=None, tol: float = 0.0, *, strict: bool = False, gaps_a=None,
                      gaps_b=None) -> list[tuple[int, int]]:
    """The pairs `(i, j)` of boxes that meet within `tol` (module doc), in the double loop's order."""
    same = boxes_b is None
    a = _array(boxes_a)
    b = a if same else _array(boxes_b)
    gapped = gaps_a is not None or gaps_b is not None
    ga = np.zeros(len(a)) if gaps_a is None else np.asarray(gaps_a, dtype=float).reshape(-1)
    gb = (ga if same else np.zeros(len(b))) if gaps_b is None else np.asarray(gaps_b, dtype=float).reshape(-1)
    if len(ga) != len(a) or len(gb) != len(b):
        raise ValueError("one gap per box")  # builtin-ok: a caller's bug, never a model's
    if not len(a) or not len(b):
        return []
    if not (np.isfinite(a).all() and np.isfinite(b).all() and np.isfinite(ga).all() and np.isfinite(gb).all()
            and np.isfinite(tol)):
        raise ValueError("box bounds, gaps and tol must be finite")  # builtin-ok: a caller's bug
    reach = float(tol) + float(ga.max()) + float(gb.max())  # the widest any pair's allowance is
    ax = _sweep_axis(a if same else np.concatenate([a, b]))
    order_a, order_b = np.argsort(a[:, ax], kind="stable"), np.argsort(b[:, ax], kind="stable")
    alo, blo = a[order_a, ax], b[order_b, ax]
    ahi, bhi = a[order_a, ax + 3], b[order_b, ax + 3]

    def bound(hi):
        return hi + reach + _REL * (1.0 + np.abs(hi) + abs(reach))

    # a pair meets along the axis only if b starts within [a.lo, a.hi + reach] (the first search: b.lo >= a.lo)
    # or a starts within (b.lo, b.hi + reach] (the second: a.lo > b.lo), so no ordered pair is found twice
    oa1, kb1 = _ranges(np.searchsorted(blo, alo, side="left"), np.searchsorted(blo, bound(ahi), side="right"))
    ob2, ka2 = _ranges(np.searchsorted(alo, blo, side="right"), np.searchsorted(alo, bound(bhi), side="right"))
    i = np.concatenate([order_a[oa1], order_a[ka2]])
    j = np.concatenate([order_b[kb1], order_b[ob2]])
    if same:  # each unordered pair once: (p, q) and (q, p) were each found once
        keep = i < j
        i, j = i[keep], j[keep]
    if not len(i):
        return []
    # the double loop's test, on every axis, in its float expressions
    delta = (float(tol) + (ga[i] + gb[j]) if gapped else np.full(len(i), float(tol)))[:, None]
    d1, d2 = a[i, :3] - b[j, 3:], b[j, :3] - a[i, 3:]
    ok = np.all((d1 < delta) & (d2 < delta), axis=1) if strict else np.all((d1 <= delta) & (d2 <= delta), axis=1)
    i, j = i[ok], j[ok]
    order = np.lexsort((j, i))
    return list(zip(i[order].tolist(), j[order].tolist()))


def double_loop(boxes_a, boxes_b=None, tol: float = 0.0, *, strict: bool = False, gaps_a=None,
                gaps_b=None) -> list[tuple[int, int]]:
    """`overlapping_pairs` by the Python double loop it replaces: the reference the sweep is held to."""
    same = boxes_b is None
    a = [tuple(map(float, r)) for r in _array(boxes_a)]
    b = a if same else [tuple(map(float, r)) for r in _array(boxes_b)]
    gapped = gaps_a is not None or gaps_b is not None
    ga = [0.0] * len(a) if gaps_a is None else [float(g) for g in gaps_a]
    gb = (ga if same else [0.0] * len(b)) if gaps_b is None else [float(g) for g in gaps_b]
    out = []
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            if same and j <= i:
                continue
            delta = float(tol) + (ga[i] + gb[j]) if gapped else float(tol)
            if all((x[d] - y[d + 3] < delta and y[d] - x[d + 3] < delta) if strict else
                   (x[d] - y[d + 3] <= delta and y[d] - x[d + 3] <= delta) for d in range(3)):
                out.append((i, j))
    return out


def bnd_arrays(boxes) -> tuple[np.ndarray, np.ndarray] | None:
    """`(bounds, gaps)` of OCCT `Bnd_Box`es as `IsOut` reads them: each box's raw bounds (before its gap) and its
    gap; None when one is void, whole or open, which a caller then tests with `IsOut` itself."""
    from OCP.Bnd import Bnd_Box

    rows, gaps = [], []
    for box in boxes:
        if box.IsVoid() or box.IsWhole() or box.IsOpen():
            return None
        raw = Bnd_Box()
        raw.Add(box)  # a copy: the same raw bounds and gap
        gaps.append(raw.GetGap())
        raw.SetGap(0.0)  # its corners then read the raw bounds exactly
        lo, hi = raw.CornerMin(), raw.CornerMax()
        rows.append((lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()))
    return np.array(rows, dtype=float).reshape(-1, 6), np.array(gaps, dtype=float)


def bnd_meeting(boxes_a, boxes_b=None, arrays_b=None) -> list[tuple[int, int]]:
    """The pairs `(i, j)` with `not boxes_a[i].IsOut(boxes_b[j])` (`Bnd_Box`es; `boxes_b` None: one set against
    itself, `i < j`), in the double loop's order. `IsOut`'s test is every axis apart by no more than the two gaps'
    sum (`a.lo - b.hi <= ga + gb`), touching included. With a void, whole or open box, or under `_FEW` pairs,
    `IsOut` pair by pair. `arrays_b`: `bnd_arrays(boxes_b)`, made once by a caller that reads the same set again and
    again (`states.guides`: every child at each step of a build order)."""
    same = boxes_b is None
    xs = list(boxes_a)
    ys = xs if same else list(boxes_b)
    if len(xs) * len(ys) < _FEW:
        return [(i, j) for i, x in enumerate(xs) for j, y in enumerate(ys) if (not same or i < j) and not x.IsOut(y)]
    arr_a = bnd_arrays(xs)
    arr_b = arr_a if same else (bnd_arrays(ys) if arrays_b is None else arrays_b)
    if arr_a is None or arr_b is None:
        return [(i, j) for i, x in enumerate(xs) for j, y in enumerate(ys) if (not same or i < j) and not x.IsOut(y)]
    if same:
        return overlapping_pairs(arr_a[0], None, 0.0, gaps_a=arr_a[1])
    return overlapping_pairs(arr_a[0], arr_b[0], 0.0, gaps_a=arr_a[1], gaps_b=arr_b[1])
