"""An axisymmetric shell of layers along a whole meridian, solved by finite elements: what a wound vessel's strength is
read from (`aicad.kits.composite.analysis`).

A meridian is nodes (r, z, g), g its tangent's angle from the axis. Each layer lies between two offsets from it along
the outward normal, and strains as the shell's meridian stretches, bends and shears and its circles grow (Reissner's
geometrically exact shell of revolution: any size of rotation, small strains). Elements are straight, with linear
displacements read at their middle, so a thin shell does not lock. The pressure acts on the innermost surface as it
moves: its work is p times the volume held. Through the wall it presses each layer too, from p inside to nothing
outside, evenly: a metal yields sooner for it.

- `WallMetal`: elastic, then plastic (von Mises in plane stress, hardening along a straight slope), by return mapping.
- `WallPly`: linear along its fibres, a balanced pair at + and - its angle. Where the stress across the fibres passes `yt`
  the resin cracks for good: the ply then carries no tension across its fibres and no shear, only compression.

Each layer has the strains it would have were it alone and unloaded (`free`): what curing and winding leave.

Numbers only, in mm and MPa (numpy and scipy): never imports OCP or aicad.kernel."""
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

CRACKED = 1e-3  # the share of a cracked ply's stiffness across its fibres kept, so the shell stays solvable
_X, _W = np.polynomial.legendre.leggauss(3)


@dataclass(frozen=True)
class WallMetal:
    """A metal layer between offsets `lo` and `hi` (mm, one per element)."""

    lo: np.ndarray
    hi: np.ndarray
    e: float
    nu: float
    yield_: float
    slope: float  # MPa per unit of plastic strain
    free: float

    points = 6
    shear = property(lambda self: self.e / (2 * (1 + self.nu)))


@dataclass(frozen=True)
class WallPly:
    """A pair of plies at + and - `angle` (radians from the meridian) between offsets `lo` and `hi`, one per element."""

    lo: np.ndarray
    hi: np.ndarray
    angle: np.ndarray
    e1: float
    e2: float
    g12: float
    nu12: float
    yt: float
    free1: float  # along the fibres
    free2: float  # across them

    points = 3
    shear = property(lambda self: self.g12)


class WallUnsolved(ArithmeticError):
    """The shell has no solution at the pressure asked: it could be followed only to `p` (MPa)."""

    def __init__(self, p: float):
        super().__init__(f"the shell could not be followed past {p:g}MPa")
        self.p = p


class LayeredShell:
    """The shell and its state: `load(p)` takes it to a pressure from wherever it is. Both ends are held square and at
    their radius (a boss is stiff), the first also along the axis."""

    def __init__(self, r, z, g, layers):
        self.at = np.stack([r, z, g], 1).astype(float)
        self.layers = layers
        n = len(self.at)
        self.count = n - 1
        self.length = np.hypot(*np.diff(self.at[:, :2], axis=0).T)
        self.p, self.moved = 0.0, np.zeros(3 * n)
        self.set = 0.0  # the share of the layers' free strains it has taken on
        self.free = np.setdiff1d(np.arange(3 * n), [0, 1, 2, 3 * n - 3, 3 * n - 1])
        self.dofs = np.arange(self.count)[:, None] * 3 + np.arange(6)
        # the points read through the thickness: three to a third-order rule, twice over in a metal, which yields
        offsets, weights, self.span = [], [], []
        for layer in layers:
            parts, start = layer.points // 3, len(offsets)
            t = layer.hi - layer.lo
            for k in range(parts):
                for x, w in zip(_X, _W):
                    offsets.append(layer.lo + t * (k + 0.5 + x / 2) / parts)
                    weights.append(t * w / 2 / parts)
            self.span.append(slice(start, len(offsets)))
        self.zeta, self.weight = np.array(offsets).T, np.array(weights).T
        inner = np.interp(np.arange(n), np.arange(self.count) + 0.5, layers[0].lo)
        self.inner = np.stack([inner[:-1], inner[1:]], 1)
        low, high = layers[0].lo[:, None], layers[-1].hi[:, None]
        self.pressed = -(high - self.zeta) / (high - low)  # the stress through the wall for each MPa inside
        rm, sh, ls, gp, _, c = self._middle(self.at)
        self.start = (sh / ls, ls)
        self.meridian0 = ls[:, None] + self.zeta * gp[:, None]
        self.circle0 = rm[:, None] + self.zeta * c[:, None]
        self.volume0 = 2 * np.pi * self.circle0 * self.meridian0 * self.length[:, None] * self.weight
        shears = np.zeros_like(self.zeta)
        for layer, s in zip(layers, self.span):
            shears[:, s] = layer.shear
        self.shear = 5 / 6 * (self.volume0 * shears).sum(1)
        shape = self.zeta.shape
        self.plastic, self.hard = np.zeros((*shape, 2)), np.zeros(shape)
        self.cracked = np.zeros(shape, bool)
        self._read()

    # --- the solution ----------------------------------------------------------------------------------------------
    def load(self, p: float, step: float) -> None:
        """To pressure `p` by steps of at most `step`, each halved while it does not solve; `WallUnsolved` past the
        last. A new shell first takes on what its layers' free strains leave in it."""
        self._follow("set", 1.0, 1.0)
        self._follow("p", p, step)

    def _follow(self, what: str, end: float, step: float) -> None:
        full = step
        while (now := getattr(self, what)) != end:
            to = end if abs(end - now) <= step else now + np.copysign(step, end - now)
            setattr(self, what, to)
            try:
                self._settle()
                step = min(full, 2 * step)
            except WallUnsolved:
                setattr(self, what, now)
                self._read()
                step /= 2
                if step < full / 64:
                    raise WallUnsolved(self.p) from None

    def _settle(self) -> None:
        """Balance, solved again while the resin cracks further; the state is left as it was if it fails."""
        kept = self.moved, self.plastic, self.hard, self.cracked
        try:
            while True:
                self.moved = self._newton()
                more = self._read()
                if not (more & ~self.cracked).any():
                    break
                self.cracked = self.cracked | more
            self.plastic, self.hard = self._plastic
        except WallUnsolved:
            self.moved, self.plastic, self.hard, self.cracked = kept
            raise

    def _newton(self) -> np.ndarray:
        u, free, p = self.moved.copy(), self.free, self.p
        scale = 1e-7 * (1 + p) * self.at[:, 0].max() ** 2
        for k in range(40):
            force, stiff = self._assemble(u)
            if np.abs(force[free]).max() < scale:
                return u
            by = splu(stiff[free][:, free]).solve(-force[free])
            most = np.abs(by).max()
            if not np.isfinite(most):
                break
            u[free] += by * min(1.0, 0.05 * self.at[:, 0].max() / max(most, 1e-300))
        raise WallUnsolved(self.p)

    def _middle(self, q):
        """At each element's middle: its radius, the shear, stretch and turning along it, and its angle's sine and cosine."""
        a, b = q[:-1], q[1:]
        along = (b[:, :2] - a[:, :2]) / self.length[:, None]
        g = (a[:, 2] + b[:, 2]) / 2
        s, c = np.sin(g), np.cos(g)
        return ((a[:, 0] + b[:, 0]) / 2, along[:, 0] * c + along[:, 1] * s, -along[:, 0] * s + along[:, 1] * c,
                (b[:, 2] - a[:, 2]) / self.length, s, c)

    def _strains(self, u):
        q = self.at + u.reshape(-1, 3)
        rm, sh, ls, gp, s, c = self._middle(q)
        es = (ls[:, None] + self.zeta * gp[:, None]) / self.meridian0 - 1
        et = (rm[:, None] + self.zeta * c[:, None]) / self.circle0 - 1
        return q, es, et, sh, ls, s, c

    def _read(self) -> np.ndarray:
        """Reads the strains and stresses where it stands; where the resin is past its strength is returned."""
        _, self.es, self.et, *_ = self._strains(self.moved)
        self.stress, _, self._plastic, self.fibre, self.across, over = self._materials(self.es, self.et)
        return over

    def _assemble(self, u):
        """The forces out of balance and the stiffness, from the elements' virtual work."""
        p = self.p
        q, es, et, sh, ls, s, c = self._strains(u)
        stress, stiff, *_ = self._materials(es, et)
        sh0, ls0 = self.start
        length = self.length[:, None]
        # what each reading moves by with an element's six displacements (r, z, g at each end)
        dr, dz = np.array([-1, 0, 0, 1, 0, 0.0]), np.array([0, -1, 0, 0, 1, 0.0])
        dg, turn = np.array([0, 0, 0.5, 0, 0, 0.5]), np.array([0, 0, -1, 0, 0, 1.0])
        radial = np.array([0.5, 0, 0, 0.5, 0, 0])
        along = (-s[:, None] * dr + c[:, None] * dz) / length
        out = (c[:, None] * dr + s[:, None] * dz) / length
        d_ls, d_sh = along - sh[:, None] * dg, out + ls[:, None] * dg
        bs = (d_ls[:, None] + self.zeta[..., None] * (turn / length)[:, None]) / self.meridian0[..., None]
        bt = (radial - self.zeta[..., None] * s[:, None, None] * dg) / self.circle0[..., None]
        bg = d_sh / ls0[:, None]
        fs, ft = self.volume0 * stress[..., 0], self.volume0 * stress[..., 1]
        q_sh = self.shear * (sh / ls0 - sh0)
        held, d_held = self._held(q.reshape(-1)[self.dofs])
        f = (fs[:, None] @ bs + ft[:, None] @ bt)[:, 0] + q_sh[:, None] * bg - p * held
        force = np.bincount(self.dofs.ravel(), f.ravel(), u.size)

        def pair(a, b):
            return a[:, :, None] * b[:, None, :]

        d = self.volume0[..., None] * stiff
        k = np.swapaxes(bs, 1, 2) @ (d[..., :1] * bs + d[..., 1:2] * bt)
        k += np.swapaxes(bt, 1, 2) @ (d[..., 1:2] * bs + d[..., 2:] * bt) + self.shear[:, None, None] * pair(bg, bg)
        dg = np.broadcast_to(dg, out.shape)
        gg = pair(dg, dg)  # and the forces turning with the shell
        k += (fs / self.meridian0).sum(1)[:, None, None] * (-pair(out, dg) - pair(dg, out) - ls[:, None, None] * gg)
        k += (q_sh / ls0)[:, None, None] * (pair(along, dg) + pair(dg, along) - sh[:, None, None] * gg)
        k -= (ft * self.zeta * c[:, None] / self.circle0).sum(1)[:, None, None] * gg + p * d_held
        rows, cols = np.repeat(self.dofs, 6, axis=1).ravel(), np.tile(self.dofs, (1, 6)).ravel()
        return force, coo_matrix((k.ravel(), (rows, cols)), shape=(u.size, u.size)).tocsc()

    def _held(self, q):
        """How the volume held inside moves with each element's displacements, and how that moves (by complex steps)."""
        k = np.empty((self.count, 6, 6))
        for i in range(6):
            h = q.astype(complex)
            h[:, i] += 1e-30j
            k[:, :, i] = self._held_by(h).imag / 1e-30
        return self._held_by(q), k

    def _held_by(self, q):
        i, j = self.inner.T
        sa, ca, sb, cb = np.sin(q[:, 2]), np.cos(q[:, 2]), np.sin(q[:, 5]), np.cos(q[:, 5])
        ra, rb = q[:, 0] + i * ca, q[:, 3] + j * cb
        high = q[:, 4] + j * sb - q[:, 1] - i * sa
        third = np.pi / 3
        by_a, by_b = third * high * (2 * ra + rb), third * high * (ra + 2 * rb)
        by_z = third * (ra * ra + ra * rb + rb * rb)
        return np.stack([by_a, -by_z, -i * (sa * by_a + ca * by_z), by_b, by_z, j * (cb * by_z - sb * by_b)], 1)

    # --- the materials ---------------------------------------------------------------------------------------------
    def _materials(self, es, et):
        """At every point: its stresses along the meridian and round, their stiffness (ss, st, tt), the metal's new
        plastic state, the plies' stress along and across their fibres, and where the resin is past its strength."""
        shape = es.shape
        stress, stiff = np.zeros((*shape, 2)), np.zeros((*shape, 3))
        plastic, hard = self.plastic.copy(), self.hard.copy()
        fibre, across, over = np.zeros(shape), np.zeros(shape), np.zeros(shape, bool)
        for layer, s in zip(self.layers, self.span):
            a, b, through = es[:, s], et[:, s], self.p * self.pressed[:, s]
            if isinstance(layer, WallMetal):
                stress[:, s], stiff[:, s], plastic[:, s], hard[:, s] = _metal(
                    layer, a, b, self.set, through, self.plastic[:, s], self.hard[:, s])
            else:
                stress[:, s], stiff[:, s], fibre[:, s], across[:, s], over[:, s] = _ply(
                    layer, a, b, self.set, through, self.cracked[:, s])
        return stress, stiff, (plastic, hard), fibre, across, over

    # --- what it holds ---------------------------------------------------------------------------------------------
    def volumes(self) -> tuple[float, float]:
        """The volume (mm³) held inside and the volume within the outside, between the meridian's two ends: the
        surface under the plies, less the metal's own volume and with the plies', each stretched, and thinned as its
        stresses say."""
        q = self.at + self.moved.reshape(-1, 3)
        r = q[:, 0]
        under = np.pi / 3 * float(np.sum(np.diff(q[:, 1]) * (r[1:] ** 2 + r[1:] * r[:-1] + r[:-1] ** 2)))
        inside = outside = under
        for layer, s in zip(self.layers, self.span):
            through = self.p * self.pressed[:, s]
            if isinstance(layer, WallMetal):
                thicker = (self.set * layer.free + (through - layer.nu * self.stress[:, s].sum(-1)) / layer.e
                           - self._plastic[0][:, s].sum(-1))
            else:
                thicker = (self.set * layer.free2 - layer.nu12 / layer.e1 * self.fibre[:, s]
                           + (through - RESIN_NU * self.across[:, s]) / layer.e2)
            own = float((self.volume0[:, s] * (1 + self.es[:, s]) * (1 + self.et[:, s]) * (1 + thicker)).sum())
            if isinstance(layer, WallMetal):
                inside -= own
            else:
                outside += own
        return inside, outside

    def fibres(self, k: int) -> np.ndarray:
        """Layer `k`'s stress along its fibres (MPa) in each element, its mean through the layer."""
        return (self.fibre[:, self.span[k]] * _W).sum(1) / 2


RESIN_NU = 0.4  # a ply's Poisson's ratio between its two directions across the fibres (typical): its thinning


def _metal(m: WallMetal, a, b, share, through, plastic, hard):
    """Return mapping: von Mises on the sum and the difference of the two stresses, each less the stress `through` the
    wall (an even pressure all round yields nothing)."""
    even = share * m.free + (1 - 2 * m.nu) / m.e * through
    e1, e2 = a - even - plastic[..., 0], b - even - plastic[..., 1]
    f = m.e / (1 - m.nu ** 2)
    total, apart = f * (1 + m.nu) * (e1 + e2), f * (1 - m.nu) * (e1 - e2)
    soft, softer = m.e / (1 - m.nu) / 2, 1.5 * m.e / (1 + m.nu)

    lam = np.zeros_like(a)
    limit = m.yield_ + m.slope * hard
    flows = np.sqrt(total ** 2 / 4 + 0.75 * apart ** 2) > limit
    if flows.any():
        # Newton from 0 on where the von Mises stress meets the yield, both of which it approaches from one side
        t, d, y = total[flows], apart[flows], limit[flows]
        x = np.zeros_like(t)
        for _ in range(50):
            tx, dx = t / (1 + x * soft), d / (1 + x * softer)
            v = np.sqrt(tx ** 2 / 4 + 0.75 * dx ** 2)
            falls = -(tx ** 2 / 4 * soft / (1 + x * soft) + 0.75 * dx ** 2 * softer / (1 + x * softer)) / v
            by = (v * (1 - m.slope * x) - y) / (m.slope * v - falls * (1 - m.slope * x))
            x = x + by
            if np.abs(by).max() < 1e-14 + 1e-13 * x.max():
                break
        lam[flows] = x
    total, apart = total / (1 + lam * soft), apart / (1 + lam * softer)
    s1, s2 = (total + apart) / 2, (total - apart) / 2
    v = np.sqrt(total ** 2 / 4 + 0.75 * apart ** 2)
    n1, n2 = s1 - s2 / 2, s2 - s1 / 2  # the flow's direction
    c11, c12 = 1 / m.e + lam, -m.nu / m.e - lam / 2
    det = c11 ** 2 - c12 ** 2
    x11, x12 = c11 / det, -c12 / det
    g1, g2 = x11 * n1 + x12 * n2, x12 * n1 + x11 * n2
    below = n1 * g1 + n2 * g2 + m.slope * v ** 2 / np.maximum(1 - m.slope * lam, 1e-6)
    lost = np.where(flows, 1 / np.where(flows, below, 1.0), 0.0)
    stiff = np.stack([x11 - lost * g1 * g1, x12 - lost * g1 * g2, x11 - lost * g2 * g2], -1)
    return (np.stack([s1 + through, s2 + through], -1), stiff, plastic + np.stack([lam * n1, lam * n2], -1), hard + lam * v)


def _ply(p: WallPly, a, b, share, through, cracked):
    """A balanced pair of plies: their stresses in the axes, along and across the fibres, and where the resin cracks."""
    c2, s2 = np.cos(p.angle)[:, None] ** 2, np.sin(p.angle)[:, None] ** 2
    cs = np.sqrt(c2 * s2)
    e1 = a * c2 + b * s2 - share * p.free1 + p.nu12 / p.e1 * through
    e2 = a * s2 + b * c2 - share * p.free2 + RESIN_NU / p.e2 * through
    shear = 2 * cs * (b - a)
    d = 1 - p.nu12 ** 2 * p.e2 / p.e1
    open_ = cracked & (e2 + p.nu12 * e1 > 0)  # pressed shut, a crack carries again
    left = np.where(open_, CRACKED, 1.0)
    q11 = np.where(open_, p.e1, p.e1 / d)
    q12, q22, g = p.nu12 * p.e2 / d * left, p.e2 / d * left, p.g12 * np.where(cracked, CRACKED, 1.0)
    f1, f2, t = q11 * e1 + q12 * e2, q12 * e1 + q22 * e2, g * shear
    stress = np.stack([f1 * c2 + f2 * s2 - 2 * cs * t, f1 * s2 + f2 * c2 + 2 * cs * t], -1)
    mix = c2 * s2
    stiff = np.stack([q11 * c2 ** 2 + 2 * q12 * mix + q22 * s2 ** 2 + 4 * mix * g,
                      (q11 + q22 - 4 * g) * mix + q12 * (c2 ** 2 + s2 ** 2),
                      q11 * s2 ** 2 + 2 * q12 * mix + q22 * c2 ** 2 + 4 * mix * g], -1)
    return stress, stiff, f1, f2, ~cracked & (f2 > p.yt)
