"""A small 3D frame/spring solver for the router's tip-to-workpiece compliance (R2 probe, my own: aicad has none).

Bodies are single 6-dof nodes (rigid); flexible members are Euler-Bernoulli beams (the uprights, the X beam, the
cutter, the foot brackets, the base plate as a grillage); guideways, nuts, screws and bolts are springs between
points. Units: N, mm. Every number a spring or a section takes is labelled where it is used (model.py).
"""
import numpy as np


class FE:
    def __init__(self):
        self.pos = []            # node coordinates
        self.names = {}
        self.Kcoo = []           # (i, j, value, tag) triplets, dense later
        self.tag = ''
        self.loads = []          # (dof, value)

    # ---- nodes
    def node(self, name, p):
        assert name not in self.names, name
        self.names[name] = len(self.pos)
        self.pos.append(np.array(p, float))
        return self.names[name]

    def n(self, name):
        return self.names[name]

    def dof(self, node, k):
        return 6 * node + k

    # ---- point attachments: a dict {dof: 3-vector of coefficients on the point's x,y,z translation}
    def attach(self, node, p, weight=1.0):
        r = np.array(p, float) - self.pos[node]
        c = {}
        d = 6 * node
        for k in range(3):
            v = np.zeros(3)
            v[k] = weight
            c[d + k] = v
        rx, ry, rz = r
        # (theta x r) = (ty rz - tz ry, tz rx - tx rz, tx ry - ty rx)
        for dof, vec in ((d + 4, (rz, 0, -rx)), (d + 5, (-ry, rx, 0)), (d + 3, (0, -rz, ry))):
            c.setdefault(dof, np.zeros(3))
            c[dof] = c[dof] + weight * np.array(vec, float)
        return c

    def attach_rot(self, node, weight=1.0):
        d = 6 * node
        return {d + 3 + k: np.eye(3)[k] * weight for k in range(3)}

    @staticmethod
    def sub(a, b):
        c = {k: v.copy() for k, v in a.items()}
        for k, v in b.items():
            c[k] = c.get(k, np.zeros(3)) - v
        return c

    @staticmethod
    def add(a, b):
        c = {k: v.copy() for k, v in a.items()}
        for k, v in b.items():
            c[k] = c.get(k, np.zeros(3)) + v
        return c

    def spring(self, a, b, kvec):
        """Springs k=(kx,ky,kz) in the global axes between two attachments (dicts)."""
        c = self.sub(a, b)
        kv = np.array(kvec, float)
        keys = list(c)
        for i in keys:
            for j in keys:
                val = float(np.sum(kv * c[i] * c[j]))
                if val != 0.0:
                    self.Kcoo.append((i, j, val, self.tag))

    def rot_spring(self, na, nb, kvec):
        """Rotational springs (global axes) between two nodes."""
        a, b = self.attach_rot(na), self.attach_rot(nb)
        self.spring(a, b, kvec)

    def ground(self, a, kvec):
        self.spring(a, {}, kvec)

    # ---- beams
    def beam(self, na, nb, E, G, A, Iy, Iz, J, ez):
        """Beam from node na to nb; ez: a vector fixing the local z (the direction Iy bends in); Iz bends in local y."""
        pa, pb = self.pos[na], self.pos[nb]
        L = np.linalg.norm(pb - pa)
        ex = (pb - pa) / L
        ez = np.array(ez, float)
        ez = ez - ex * (ez @ ex)
        ez /= np.linalg.norm(ez)
        ey = np.cross(ez, ex)
        R = np.array([ex, ey, ez])
        k = np.zeros((12, 12))
        EA, GJ = E * A / L, G * J / L
        a1 = 12 * E * Iz / L ** 3; a2 = 6 * E * Iz / L ** 2; a3 = 4 * E * Iz / L; a4 = 2 * E * Iz / L
        b1 = 12 * E * Iy / L ** 3; b2 = 6 * E * Iy / L ** 2; b3 = 4 * E * Iy / L; b4 = 2 * E * Iy / L
        idx = lambda i, j, v: (k.__setitem__((i, j), v), k.__setitem__((j, i), v))
        k[0, 0] = k[6, 6] = EA; k[0, 6] = k[6, 0] = -EA
        k[3, 3] = k[9, 9] = GJ; k[3, 9] = k[9, 3] = -GJ
        # bending in local y (about z): dofs v (1,7), rz (5,11)
        for (i, j, v) in ((1, 1, a1), (1, 5, a2), (1, 7, -a1), (1, 11, a2), (5, 5, a3), (5, 7, -a2), (5, 11, a4),
                          (7, 7, a1), (7, 11, -a2), (11, 11, a3)):
            idx(i, j, v)
        # bending in local z (about y): dofs w (2,8), ry (4,10)
        for (i, j, v) in ((2, 2, b1), (2, 4, -b2), (2, 8, -b1), (2, 10, -b2), (4, 4, b3), (4, 8, b2), (4, 10, b4),
                          (8, 8, b1), (8, 10, b2), (10, 10, b3)):
            idx(i, j, v)
        T = np.zeros((12, 12))
        for i in range(4):
            T[3 * i:3 * i + 3, 3 * i:3 * i + 3] = R
        kg = T.T @ k @ T
        dofs = [6 * na + i for i in range(6)] + [6 * nb + i for i in range(6)]
        for i in range(12):
            for j in range(12):
                if kg[i, j] != 0.0:
                    self.Kcoo.append((dofs[i], dofs[j], kg[i, j], self.tag))

    # ---- loads and solve
    def force(self, node, p, f):
        r = np.array(p, float) - self.pos[node]
        f = np.array(f, float)
        m = np.cross(r, f)
        for k in range(3):
            self.loads.append((6 * node + k, f[k]))
            self.loads.append((6 * node + 3 + k, m[k]))

    def solve(self):
        n = 6 * len(self.pos)
        K = np.zeros((n, n))
        for i, j, v, t in self.Kcoo:
            K[i, j] += v
        f = np.zeros(n)
        for d, v in self.loads:
            f[d] += v
        self.K = K
        self.u = np.linalg.solve(K, f)
        return self.u

    def displacement(self, a):
        """Translation of an attachment under the last solve."""
        out = np.zeros(3)
        for d, c in a.items():
            out += c * self.u[d]
        return out

    def energy_by_tag(self):
        """Strain energy of each tag's elements under the last solve (J-like units, N mm)."""
        n = len(self.u)
        out = {}
        mats = {}
        for i, j, v, t in self.Kcoo:
            mats.setdefault(t, []).append((i, j, v))
        for t, lst in mats.items():
            e = 0.0
            for i, j, v in lst:
                e += 0.5 * self.u[i] * v * self.u[j]
            out[t] = e
        return out
