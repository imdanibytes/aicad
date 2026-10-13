"""Q4 follow-up: does slicing a stubby part into millimetre beams (the router's carriages: 17 beams over 45.4mm; its
caps: 20 over 36mm, `out_03b_loop_x.txt`) by itself spread the Jacobi-scaled spectrum the way the router's frame is
spread (live λmin/λmax 3.6e-11, `out_08_router_springs_x.txt`)? A 6061 cantilever, 200mm of 20 x 40 bar in 10 beams,
fixed at its root, carrying a 30 x 30 x 30 block at its tip cut into k beams (k = 1 .. 60), and the same with the
block hung on a rigid arm 50mm long instead (no beams). Reported: λmin/λmax of the scaled reduced matrix, the tip's
deflection (it should not depend on k), and the condition number's growth with 1/(L_beam)².

    cd <worktree> && uv run python <this file>
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import spring_frame as sf  # noqa: E402

from aicad.structure.frame import Beam, Frame, Tie, _null, _rows  # noqa: E402

E, G = 69000.0, 26000.0


def sec(b, h):
    A = b * h
    a, c = max(b, h), min(b, h)
    J = a * c ** 3 * (1 / 3 - 0.21 * c / a * (1 - c ** 4 / (12 * a ** 4)))
    return A, b * h ** 3 / 12, h * b ** 3 / 12, J


def run(k, arm=False):
    f = Frame()
    A, Iy, Iz, J = sec(20, 40)
    nodes = [f.node((200.0 * i / 10, 0, 0)) for i in range(11)]
    for a, b in zip(nodes, nodes[1:]):
        f.beams.append(Beam(a, b, E, G, A, Iy, Iz, J, 5 / 6 * A, 5 / 6 * A, (0, 1, 0)))
    if arm:
        tip = f.node((230.0, 0, 0))
        f.ties.append(Tie(nodes[-1], tip, arm=True))
    else:
        A2, I2y, I2z, J2 = sec(30, 30)
        bn = [nodes[-1]] + [f.node((200.0 + 30.0 * i / k, 0, 0)) for i in range(1, k + 1)]
        for a, b in zip(bn, bn[1:]):
            f.beams.append(Beam(a, b, E, G, A2, I2y, I2z, J2, 5 / 6 * A2, 5 / 6 * A2, (0, 1, 0)))
        tip = bn[-1]
    n = len(f.nodes)
    K, _ = sf.assemble(f, ())
    rows = [r for t in f.ties for r, _ in _rows(f, t, n)]
    for d in range(6):
        r = np.zeros(6 * n)
        r[6 * nodes[0] + d] = 1.0
        rows.append(r)
    Z = _null(np.array(rows), 6 * n)
    Kr = Z.T @ K @ Z
    d = np.sqrt(np.abs(np.diag(Kr)))
    w = np.linalg.eigvalsh(Kr / d[:, None] / d[None, :])
    sol = sf.solve_s(f, {nodes[0]: range(6)}, {tip: np.array([0, 0, 30.0, 0, 0, 0])})
    return w[0] / w[-1], sol.u[tip][2]


def main():
    print("block length 30mm cut into k beams (beam length 30/k mm):")
    for k in (1, 3, 10, 17, 30, 60):
        ratio, w = run(k)
        print(f"  k {k:3d} (beams {30 / k:5.2f}mm): λmin/λmax {ratio:.2e}   tip w {w * 1000:.4f}µm")
    ratio, w = run(0, arm=True)
    print(f"  the block as a rigid arm instead: λmin/λmax {ratio:.2e}   tip w {w * 1000:.4f}µm")


if __name__ == "__main__":
    main()
