"""A `Skin`'s rings moved in by a wall along its surface's normal: the inner skin of a hollow `Skin` (`wall=`; organic
shapes, 2026-10-28).

The normal at ring k's point i is the cross product of the grid's two tangents there, round the ring
(point i+1 less point i-1) and along the skin (ring k+1's point i less ring k-1's, one-sided at an end ring, a tip
counting as every point of its ring), turned to point out of the body (away from the ring's centroid). A capped end
ring's inner ring is the inset of its neighbour's points carried into the plane `wall` inside the cap; an open end's
is the end ring's inset slid along the skin into the cap's own plane, where the rim joins the two (carried
straight into it, a flaring rim's wall read 2.27mm of 2.5). A tip's inner tip is
`wall` in toward the next ring's centroid. Pure Python."""
import math
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub

Vec = tuple[float, float, float]


def _add(a, b, k=1.0):
    return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return None if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def _centroid(ring) -> Vec:
    return tuple(sum(p[k] for p in ring) / len(ring) for k in range(3))


def _plane_normal(ring) -> Vec:
    """A flat ring's unit normal (Newell), its sense pointing along the ring's winding by the right hand."""
    n = (0.0, 0.0, 0.0)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        n = (n[0] + (a[1] - b[1]) * (a[2] + b[2]), n[1] + (a[2] - b[2]) * (a[0] + b[0]),
             n[2] + (a[0] - b[0]) * (a[1] + b[1]))
    return _unit(n)


def _into_body(full: list, k: int) -> Vec:
    """The unit normal of end ring `k`'s plane, pointing into the body (toward the ring next to it)."""
    n = _plane_normal(full[k])
    if n is None:
        raise ValueError(f"end ring {k}'s points lie on one line, so it has no plane to cap")  # builtin-ok: Skin rewords it
    if _dot(n, _sub(_centroid(full[1 if k == 0 else k - 1]), _centroid(full[k]))) < 0:
        n = (-n[0], -n[1], -n[2])
    return n


def inset(rings: tuple, wall: float, open: str | None) -> list:
    """The cavity's rings (points, mm; a tip one point), as `Skin` takes them. ValueError where a normal is not
    defined (two rings meeting) or the wall folds a ring over (an inner point crossing to the far side of its
    ring's centroid)."""
    full = [list(r) for r in rings]
    count = max(len(r) for r in full)
    grid = [r if len(r) > 1 else r * count for r in full]
    last = len(grid) - 1
    moved = []
    for k, ring in enumerate(grid):
        if len(full[k]) == 1:
            moved.append(None)
            continue
        c = _centroid(ring)
        out = []
        for i, p in enumerate(ring):
            tu = _sub(ring[(i + 1) % count], ring[i - 1])
            tv = _sub(grid[min(k + 1, last)][i], grid[max(k - 1, 0)][i])
            n = _unit(_cross(tu, tv))
            if n is None:
                raise ValueError(f"ring {k} point {i} has no surface normal (the rings meet there)")  # builtin-ok
            if _dot(n, _sub(p, c)) < 0:
                n = (-n[0], -n[1], -n[2])
            q = _add(p, n, -wall)
            if _dot(_sub(q, c), _sub(p, c)) <= 0:
                raise ValueError(f"a {wall:g}mm wall folds ring {k} over at point {i}: the skin is thinner than "
                                 f"twice the wall there; a thinner wall")  # builtin-ok: Skin rewords it
            out.append(q)
        moved.append(out)
    result = []
    for k, ring in enumerate(full):
        end = "start" if k == 0 else "end" if k == last else None
        if len(ring) == 1:  # a tip: in along the next ring's normal (its plane's, toward the body)
            nxt = full[1] if k == 0 else full[-2]
            d = _plane_normal(nxt) or _unit(_sub(_centroid(nxt), ring[0]))
            if _dot(d, _sub(_centroid(nxt), ring[0])) < 0:
                d = (-d[0], -d[1], -d[2])
            result.append(_add(ring[0], d, wall))
            continue
        if end is None:
            result.append(moved[k])
            continue
        n, c = _into_body(full, k), _centroid(ring)
        if open == end:  # slid along the skin into the cap's plane, where the rim joins the two rings
            near = grid[1] if k == 0 else grid[-2]
            ring_in = []
            for p, q, b in zip(ring, moved[k], near):
                tv = _sub(p, b)  # along the skin at the end: the inset surface runs this way to the plane
                along = _dot(tv, n)
                h = _dot(_sub(q, c), n)
                ring_in.append(_add(q, tv, -h / along) if abs(along) > 1e-9 * math.dist(p, b) else _add(q, n, -h))
            result.append(ring_in)
        else:  # the neighbour's inset carried into the plane a wall inside the cap
            near = moved[1] if k == 0 else moved[-2]
            if near is None:
                raise ValueError("a capped end next to a tip leaves no room for a wall")  # builtin-ok: Skin rewords it
            result.append([_add(q, n, -_dot(_sub(q, c), n) + wall) for q in near])
    # an inner ring that would lie behind a capped end's inner ring (rings packed close at the ends) is left out; so
    # is one that crosses an open end's plane (a flaring rim moves its inset up past the rim: the vase's by 0.4mm)
    kept = list(range(1, last))
    for k in (0, last):
        if len(full[k]) == 1:
            continue
        n, c = _into_body(full, k), _centroid(full[k])
        opened = open == ("start" if k == 0 else "end")

        def behind(j: int) -> bool:
            if opened:
                return min(_dot(_sub(q, c), n) for q in result[j]) < 0.5 * wall
            return _dot(_sub(_centroid(result[j]), c), n) < 1.5 * wall

        while kept and behind(kept[0 if k == 0 else -1]):
            kept.pop(0 if k == 0 else -1)
        # with nothing between the two end rings, each lies on the other's body side, or the caps' walls have met
        far = result[last - k]
        far = far if len(full[last - k]) == 1 else _centroid(far)
        if not kept and _dot(_sub(far, _centroid(result[k])), n) <= 0:
            raise ValueError(f"a {wall:g}mm wall leaves no room inside")  # builtin-ok: Skin rewords it
    return [result[j] for j in (0, *kept, last)]
