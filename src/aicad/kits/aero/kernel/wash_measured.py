"""What of a finished design stands in the air one of its parts drives (`aero.Wash`): the shadow of every other body on the blades' disc."""
import numpy as np

from aicad.core.part_fields import optional
from aicad.kernel.common import moved_xyz
from aicad.kernel.evaluate import placed_direction
from aicad.kernel.triangulate import body_mesh
from aicad.kits.aero.wash import Standing, Wash, standing

CELLS = 240  # across the disc
FINE = 1 / 400  # of the radius: how far the triangles may stand off a body
TURN = 0.35  # rad between neighbouring triangles


def _washes(node) -> list:
    say = optional(node.part, "in_air")
    return [thing for thing in say() if isinstance(thing, Wash)] if callable(say) else []


def _cast(points, corners, deep, up, over, cells) -> None:
    """The top of one body, `points` in the disc's axes (cells across, cells along, depth): `deep` and `up` take what stands above what they hold."""
    a, b, c = (points[corners[:, k]] for k in range(3))
    across = np.cross(b - a, c - a)
    size = np.linalg.norm(across, axis=1)
    shown = np.flatnonzero(np.abs(across[:, 2]) > 1e-9 * np.maximum(size, 1e-30))
    low = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c)[:, :2]), 0).astype(int)
    high = np.minimum(np.floor(np.maximum(np.maximum(a, b), c)[:, :2]), cells - 1).astype(int)
    for t in shown[(low[shown] <= high[shown]).all(axis=1)]:
        i, j = np.meshgrid(np.arange(low[t, 0], high[t, 0] + 1), np.arange(low[t, 1], high[t, 1] + 1), indexing="ij")
        n = across[t]
        inside = np.ones(i.shape, bool)
        for p, q in ((a[t], b[t]), (b[t], c[t]), (c[t], a[t])):
            inside &= ((q[0] - p[0]) * (j - p[1]) - (q[1] - p[1]) * (i - p[0])) * np.sign(n[2]) >= -1e-9
        z = a[t, 2] - (n[0] * (i - a[t, 0]) + n[1] * (j - a[t, 1])) / n[2]
        nearer = inside & (z > 0) & (z < deep[i, j])
        deep[i[nearer], j[nearer]] = z[nearer]
        up[i[nearer], j[nearer]] = over * abs(n[2]) / np.sqrt((over * n[2]) ** 2 + n[0] ** 2 + n[1] ** 2)


def in_the_wash(node, part) -> tuple:
    """`(Standing, [paths of what stands there], [paths of the other parts there that drive air themselves])` for `part`, somewhere below `node`. Only
    what is in `node` is read, and only the top of what stands over something else."""
    bodies = node.bodies()
    [own] = [n for n, _ in bodies if n.part is part]
    [wash] = _washes(own)
    start = np.array(wash.at if own.placement is None else moved_xyz(tuple(map(float, wash.at)), own.placement))
    along = np.array(placed_direction(own, tuple(map(float, np.array(wash.along) / np.linalg.norm(wash.along)))))
    u = np.array(placed_direction(own, tuple(map(float, np.eye(3)[np.argmin(np.abs(wash.along))]))))
    u = u - (u @ along) * along
    u /= np.linalg.norm(u)
    cell = 2 * wash.radius / CELLS
    axes = np.stack([u, np.cross(along, u), along])
    deep, up = np.full((CELLS, CELLS), np.inf), np.zeros((CELLS, CELLS))
    whose = np.full((CELLS, CELLS), -1)
    names, driven = [], []
    x, y = np.meshgrid(*(((np.arange(CELLS) + 0.5) * cell - wash.radius),) * 2, indexing="ij")
    out = np.hypot(x, y)
    top = len(node.part.path) + 1
    for n, body in bodies:
        if n is own:
            continue
        points, corners, _ = body_mesh(body.shape, wash.radius * FINE, TURN)
        points = (points - start) @ axes.T
        if not len(points) or points[:, 2].max() <= 0:
            continue
        points[:, :2] = (points[:, :2] + wash.radius) / cell - 0.5
        was, faced = deep.copy(), up.copy()
        _cast(points, corners, deep, up, cell, CELLS)
        new = (deep < was) & (out < wash.radius)
        if not new.any():
            continue
        if _washes(n):  # blades that turn are no bar
            driven.append(n.part.path[top:])
            deep, up = was, faced
            continue
        whose[new] = len(names)
        names.append(n.part.path[top:])
    there = np.isfinite(deep) & (out < wash.radius)
    found = standing(wash.radius, out[there], deep[there], up[there], cell**2)
    counts = np.bincount(whose[there], minlength=len(names))
    return found, [names[k] for k in np.argsort(-counts, kind="stable") if counts[k]], driven


__all__ = ["Standing", "in_the_wash"]
