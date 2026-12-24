"""The lines of a strung body (`aicad.kernel.flexible_body.StrungBody`: a cable's free spans), read at a sweep's poses:
points along each span's centre line, at the same fractions of it at any pose, so how far each moved between two poses
is measured where no bound holds (an arc turning over, a span jumping to its chord)."""
import math

import numpy as np

from aicad.kernel.units import fresh

MOTION_SAFETY = 1.5  # a cable's measured motion (`_line_moved`) is taken this many times over: its points between
# the poses read, and inside a cell, may move a little past what the poses read show
POINT_SPACING = 2.0  # mm: a span's centre line is read at points this far apart at most (`_line_points`)
SPAN_POINTS = 33  # a span's points read for its motion between two poses (`_line_points(..., "motion")`)


def _piece_at(piece, f):
    """The points of a cable piece's centre line at the fractions `f` of it, (len(f), 3)."""
    f = np.asarray(f, dtype=float)[:, None]
    if not hasattr(piece, "mid"):
        return np.asarray(piece.start) + f * (np.asarray(piece.end) - np.asarray(piece.start))
    centre, start, t = (np.asarray(v, dtype=float) for v in (piece.centre, piece.start, piece.tangent))
    side = (centre - start) / piece.radius
    a = f * piece.angle
    return centre - piece.radius * np.cos(a) * side + piece.radius * np.sin(a) * t


def _span_points(free, n: int):
    """`n` points along a free span's centre line (its pieces as solved; its chord when it can't turn) at even
    fractions of its whole length, (n, 3): the same fractions at any pose, so a point is matched across a change of
    its pieces (an arc straightening away under the drawing floor)."""
    pieces = [p for p in free.pieces if p.length > 0]
    if not pieces:
        return np.repeat(np.asarray(free.way_a.point, dtype=float)[None], n, axis=0)
    lengths = np.array([p.length for p in pieces])
    ends = np.cumsum(lengths)
    at = np.linspace(0.0, ends[-1], n)
    which = np.minimum(np.searchsorted(ends, at, side="left"), len(pieces) - 1)
    out = np.empty((n, 3))
    for i, p in enumerate(pieces):
        sel = which == i
        if sel.any():
            out[sel] = _piece_at(p, np.clip((at[sel] - (ends[i] - lengths[i])) / lengths[i], 0.0, 1.0))
    return out


def _line_points(solved, counts=None, shift=(0.0, 0.0, 0.0)):
    """`(spans, counts, points)` of a solved cable's free spans: their indices, how many points each is read at
    (`counts`; None: at most `POINT_SPACING` apart; "motion": `SPAN_POINTS`, the same at any pose), and those points
    (`_span_points`), moved by `shift`."""
    frees = solved.free
    if counts == "motion":
        counts = tuple(SPAN_POINTS for _ in frees)
    elif counts is None:
        counts = tuple(max(3, min(256, math.ceil(f.length / POINT_SPACING) + 1)) for f in frees)
    move = np.asarray(shift, dtype=float)
    return tuple(f.index for f in frees), counts, [_span_points(f, n) + move for f, n in zip(frees, counts)]


def _placed_points(bands, name: str, moves: dict, key, counts=None):
    """`_line_points` of the cable `name` re-solved at `moves` (`key` names the pose), where they put it. Kept on
    `bands` by name, key, counts and the moves themselves (W3 speed pass: each pair of the cable reads them at the
    same moves; a key is one pose's, as `_Bands.solved` keeps its solve, and the shift from a solve kept is fixed once
    that solve is)."""
    if fresh():
        return _line_points(bands.solved(name, moves, key), counts, bands.shift(name, moves))
    memo = bands.__dict__.setdefault("_points", {})
    k = (name, key, counts, id(moves))
    hit = memo.get(k)
    if hit is None or hit[0] is not moves:
        hit = memo[k] = (moves, _line_points(bands.solved(name, moves, key), counts, bands.shift(name, moves)))
    return hit[1]


def _line_moved(a, b) -> list:
    """Each point's displacement between two readings of one cable (`_line_points`, read at the same counts), per
    span. Its spans are the same at every pose (a span that can't turn is its chord, its points matched by their
    fractions of it), so a change of a span's shape reads as its points' jump: large, never no bound."""
    if a[0] != b[0] or a[1] != b[1]:
        raise ValueError(  # builtin-ok: never in a model: the kernel's own readings, matched
            f"two readings of a cable at different spans or counts: {a[:2]} and {b[:2]}")
    return [np.linalg.norm(q - p, axis=1) for p, q in zip(a[2], b[2])]


def _span_moved(a, b, left=frozenset()) -> list:
    """`_line_moved` of the spans not in `left` (their indices: the spans a pair leaves out)."""
    return [m for s, m in zip(a[0], _line_moved(a, b)) if s not in left]
