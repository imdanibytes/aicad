"""How far a part gives under a force while it is held, from its material as it stands at that moment: small-strain
elasticity on a grid of boxes whose lines follow the part's own flat faces, so a wall square to the axes has its true
thickness. Each box is an 8-node brick with Wilson's incompatible bending modes (Taylor's correction), which bends a
thin wall right with one brick through it. A curved or slanted face is stepped.

Pure Python: numpy and scipy, never OCP."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu

_CORNERS = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)],
                    float)


def _strain(grad) -> np.ndarray:
    """The strain matrix of shape gradients `(k, 3)`."""
    b = np.zeros((6, 3 * len(grad)))
    for i, (x, y, z) in enumerate(grad):
        b[:, 3 * i:3 * i + 3] = ((x, 0, 0), (0, y, 0), (0, 0, z), (y, x, 0), (0, z, y), (z, 0, x))
    return b


def brick(size, young: float, poisson: float) -> np.ndarray:
    """The 24 x 24 stiffness of a box of `size` (mm, N/mm), its nodes in `_CORNERS`' order."""
    half = np.asarray(size, float) / 2
    k = young / ((1 + poisson) * (1 - 2 * poisson))
    d = np.diag([k * (1 - poisson)] * 3 + [k * (0.5 - poisson)] * 3)
    d[:3, :3] += k * poisson * (1 - np.eye(3))
    kuu, kua, kaa = np.zeros((24, 24)), np.zeros((24, 9)), np.zeros((9, 9))
    g = 1 / np.sqrt(3)
    for at in _CORNERS * g:
        grad = np.array([[c[0] * (1 + c[1] * at[1]) * (1 + c[2] * at[2]), c[1] * (1 + c[0] * at[0]) * (1 + c[2] * at[2]),
                          c[2] * (1 + c[0] * at[0]) * (1 + c[1] * at[1])] for c in _CORNERS]) / 8 / half
        b, extra = _strain(grad), _strain(np.diag(-2 * at) / half)
        v = half.prod()
        kuu += v * b.T @ d @ b
        kua += v * b.T @ d @ extra
        kaa += v * extra.T @ d @ extra
    return kuu - kua @ np.linalg.solve(kaa, kua.T)


def lines(marks, lo: float, hi: float, size: float, least: float) -> np.ndarray:
    """Grid lines from `lo` to `hi` through each of `marks`, none nearer another than `least`, no gap over `size`."""
    keep = [lo]
    for m in sorted(m for m in marks if lo + least <= m <= hi - least):
        if m - keep[-1] >= least:
            keep.append(m)
    keep.append(hi)
    out = [np.linspace(a, b, max(int(np.ceil((b - a) / size - 1e-9)), 1) + 1)[:-1] for a, b in zip(keep, keep[1:])]
    return np.r_[np.concatenate(out), hi]


class Bricks:
    """The bricks of the grid `(xs, ys, zs)` where `full[i, j, k]`, of one material, held at the nodes `fixed`
    names: `[(points, axes)]`, each node nearest a point held along those axes (0, 1, 2). Only the piece the held
    nodes are on is kept."""

    def __init__(self, xs, ys, zs, full, young: float, poisson: float, fixed: list):
        self.xs, self.ys, self.zs = xs, ys, zs
        nx, ny = len(xs), len(ys)
        cells = np.argwhere(full)
        corner = ((_CORNERS + 1) / 2).astype(int)
        ids = cells[:, None, :] + corner[None]
        nodes = ids[..., 0] + nx * (ids[..., 1] + ny * ids[..., 2])
        used, nodes = np.unique(nodes, return_inverse=True)
        nodes = nodes.reshape(-1, 8)
        self.at = np.column_stack([xs[used % nx], ys[used // nx % ny], zs[used // (nx * ny)]])
        size = np.column_stack([np.diff(a)[cells[:, i]] for i, a in enumerate((xs, ys, zs))]).round(6)
        kinds, which = np.unique(size, axis=0, return_inverse=True)
        blocks = np.array([brick(k, young, poisson) for k in kinds])[which.ravel()]
        dof = (3 * nodes[:, :, None] + np.arange(3)).reshape(-1, 24)
        n = 3 * len(used)
        k = coo_matrix((blocks.ravel(), (np.repeat(dof, 24, axis=1).ravel(), np.tile(dof, (1, 24)).ravel())),
                       shape=(n, n)).tocsc()
        held = np.zeros(n, bool)
        for points, axes in fixed:
            near = self.near(points)
            for a in axes:
                held[3 * near + a] = True
        pieces, label = connected_components(coo_matrix((np.ones(7 * len(nodes)), (np.repeat(nodes[:, 0], 7),
                                             nodes[:, 1:].ravel())), shape=(len(used),) * 2), directed=False)
        main = np.bincount(label).argmax()
        self.loose = label != main
        self.free = ~held & ~np.repeat(self.loose, 3)
        self.n = n
        self.lu = splu(k[self.free][:, self.free], permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                       options={"SymmetricMode": True})

    def near(self, points) -> np.ndarray:
        """The node nearest each of `points`."""
        p = np.atleast_2d(np.asarray(points, float))
        d = ((p[:, None, :] - self.at[None]) ** 2).sum(-1) if len(p) * len(self.at) < 5e7 else np.stack(
            [((q - self.at) ** 2).sum(-1) for q in p])
        return d.argmin(1)

    def around(self, point, radius: float) -> np.ndarray:
        """The nodes no further than `radius` from `point`: the nearest one, where the grid has none so near."""
        d = np.linalg.norm(self.at - np.asarray(point, float), axis=1)
        on = np.flatnonzero(d <= radius)
        return on if len(on) else np.array([d.argmin()])

    def pushed(self, nodes, force) -> np.ndarray:
        """How far the patch `nodes` moves (mm) as one, under `force` (N) spread over it."""
        return self.moved(nodes, np.asarray(force, float) / len(nodes))[nodes].mean(axis=0)

    def moved(self, nodes, forces) -> np.ndarray:
        """Every node's displacement (mm) under `forces` (N) on each of `nodes`."""
        f = np.zeros(self.n)
        np.add.at(f.reshape(-1, 3), np.atleast_1d(nodes), np.atleast_2d(forces))
        u = np.zeros(self.n)
        u[self.free] = self.lu.solve(f[self.free])
        return u.reshape(-1, 3)
