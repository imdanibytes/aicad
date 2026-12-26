"""The shapes parts vibrate in: how each body moves in one (`read_shapes`), the same shape found on another mesh of the
same bodies (`matched`), and it said in words (`together`). Pure arrays."""
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

from aicad.analysis import elements as el

SAMPLES = 4000  # points two meshes' shapes are compared at
SAID = 0.1  # of a mode's energy: a movement with less goes unsaid
WAYS = ("along x", "along y", "along z", "turning about x", "turning about y", "turning about z", "bending")


@dataclass(eq=False)
class Mode:
    """One `figure` (Hz) and its shape: `moves` (n, 3) at the `points` (n, 3) of the bodies `body` (n,), and `parts`
    (b, 7), each body's share of its energy by `WAYS`, those of a body that moves without straining signed by which way;
    `reach`, the least and the most times `figure` it is as its bolts may grip."""

    figure: float
    points: np.ndarray = None
    body: np.ndarray = None
    moves: np.ndarray = None
    parts: np.ndarray = field(default=None)
    reach: tuple = (1.0, 1.0)


def read_shapes(model, figures, shapes) -> list:
    """The `Mode`s of a `SolidModel`: its frequencies `figures` (Hz) and their `shapes` (3n, c)."""
    mesh, mass = model.mesh, el.mass(model.mesh, model.density)
    whose = np.zeros(len(mesh.points), int)
    whose[mesh.tets] = mesh.body[:, None]

    def summed(each) -> np.ndarray:
        """`each` (3n, ...) added up over every body's own points (b, ...): the mass joins no two bodies."""
        out = np.zeros((whose.max() + 1, *each.shape[1:]))
        np.add.at(out, np.repeat(whose, 3), each)
        return out

    slides = np.tile(np.eye(3), (len(mesh.points), 1))
    weight = (mass @ slides[:, 0])[0::3]
    middle = np.stack([np.bincount(whose, weight * x) for x in mesh.points.T], axis=1) / np.bincount(whose, weight)[:, None]
    turns = np.stack([np.cross(axis, mesh.points - middle[whose]).ravel() for axis in np.eye(3)], axis=1)
    ways, moved = np.concatenate([slides, turns], axis=1), mass @ shapes
    along = summed(ways[:, :, None] * moved[:, None, :]) / np.sqrt(summed(ways * (mass @ ways)))[..., None]
    whole = summed(shapes * moved)
    rigid = np.sign(along) * along ** 2
    strained = np.maximum(whole - np.abs(rigid).sum(axis=1), 0.0)
    parts = (np.concatenate([rigid, strained[:, None]], axis=1) / whole.sum(axis=0)).transpose(2, 0, 1)
    return [Mode(float(f), mesh.points, whose, shapes[:, i].reshape(-1, 3), parts[i]) for i, f in enumerate(figures)]


def matched(was: list, now: list) -> list:
    """Each of `now` with the one of `was` that is the same: alike in shape, and near in frequency."""
    if len(now) == 1:
        return [(was[0], now[0])]
    a, b = was[0], now[0]
    pick = np.arange(0, len(a.points), max(len(a.points) // SAMPLES, 1))
    near = np.zeros(len(pick), int)
    for body in np.unique(a.body[pick]):
        ours, theirs = np.flatnonzero(a.body[pick] == body), np.flatnonzero(b.body == body)
        near[ours] = theirs[cKDTree(b.points[theirs]).query(a.points[pick[ours]])[1]]
    p, q = (np.stack([m.moves[at].ravel() for m in modes]) for modes, at in ((was, pick), (now, near)))
    alike = (p @ q.T) ** 2 / np.outer((p ** 2).sum(axis=1), (q ** 2).sum(axis=1))
    apart = np.abs(np.log(np.maximum([m.figure for m in was], 1e-9)[:, None] / np.maximum([m.figure for m in now], 1e-9)))
    one, other = linear_sum_assignment(1 - alike + apart)
    return [(was[i], now[j]) for j, i in sorted(zip(other, one))]


def together(mode: Mode, names: list) -> str:
    """How the bodies `names` move in `mode`, those with most of its energy first; nothing for a figure with no shape."""
    if mode.parts is None:
        return ""
    share = np.abs(mode.parts)
    order = [divmod(int(k), len(WAYS)) for k in np.argsort(-share, axis=None)]
    said, first = [], {}
    for b, way in [o for o in order if share[o] >= SAID] or order[:1]:
        sign = np.sign(mode.parts[b, way])
        back = way < 6 and first.setdefault(way, sign) != sign
        said.append(f"{names[b]} {WAYS[way]}{' the other way' if back else ''} {share[b, way]:.0%}")
    return ", ".join(said)


__all__ = ["Mode", "matched", "read_shapes", "together"]
