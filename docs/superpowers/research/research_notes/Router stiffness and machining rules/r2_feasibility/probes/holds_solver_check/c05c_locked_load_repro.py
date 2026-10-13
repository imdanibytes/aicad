"""Checker, claim 5: a small repro of the mechanism c05b found behind holds' noisy message (an aicad solver issue,
not OpenCascade). When every loaded node is locked to the ground by ties alone, Zᵀ F is rounding, so every g in
`_equilibrium` is rounding; its mechanism test is relative to the largest |g| (`|g[free]| > 1e-6 · max|g|`), so a
free motion the loads do no work on (a rod free to spin about its own axis, unloaded) is called load-driven, and
`solve` raises `Unsolved` with a mode that is rounding projected on the spin.

The frame: a cantilever (a, c, d) whose root a is tied to the ground in six dofs, the load on node b, an arm off a
(so b is locked); a separate rod r0–r1 held at both ends in every dof but its spin about its own axis. Expected:
solved, the load node not moving (u = 0), the spin left where it is. Found: see the output. The control moves the
load to d (a live node): solved.

    cd <worktree> && uv run python <this file>
"""
import numpy as np

from aicad.structure.frame import Beam, Frame, Tie, Unsolved, solve

E, G, A, I, J = 69000.0, 26000.0, 100.0, 833.0, 1400.0


def run(load_at: str, offset, theta):
    f = Frame()
    g0 = f.node((0, 0, 0))
    a = f.node((0, 0, 0))
    b = f.node(tuple(offset))
    c = f.node((0, 100.0, 0))
    d = f.node((0, 200.0, 0))
    f.ties += [Tie(g0, a), Tie(a, b, arm=True)]
    f.beams += [Beam(a, c, E, G, A, I, I, J, 0.8 * A, 0.8 * A, (1, 0, 0)),
                Beam(c, d, E, G, A, I, I, J, 0.8 * A, 0.8 * A, (1, 0, 0))]
    ax = np.array([np.cos(theta), np.sin(theta), 0.3])
    ax /= np.linalg.norm(ax)
    p0 = np.array([300.0, 0, 50])
    r0, r1 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    g1, g2 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    other = np.cross(ax, (0, 0, 1.0))
    other /= np.linalg.norm(other)
    rows = (tuple(ax), tuple(other), tuple(np.cross(ax, other)))
    f.beams.append(Beam(r0, r1, E, G, A, I, I, J, 0.8 * A, 0.8 * A, tuple(other)))
    f.ties += [Tie(g1, r0, rows, (0, 1, 2, 4, 5)), Tie(g2, r1, rows, (1, 2))]  # free to spin about ax only
    node = b if load_at == "b" else d
    loads = {node: np.array([10.0, 3.0, -7.0, 0, 0, 0])}
    try:
        sol = solve(f, {g0: range(6), g1: range(6), g2: range(6)}, loads)
        return f"solved; load node |u| {np.linalg.norm(sol.u[node][:3]):.2e}"
    except Unsolved as un:
        m = un.mode
        return (f"UNSOLVED: mode's largest rotation {np.abs(m[:, 3:]).max():.3g} (rod's spin {np.abs(m[[r0, r1], 3:]).max():.3g}),"
                f" load node's motion in it {np.abs(m[node]).max():.2e}")


rng = np.random.default_rng(1)
hits = 0
for k in range(20):
    off = rng.uniform(-80, 80, 3)
    th = rng.uniform(0, np.pi)
    out = run("b", off, th)
    hits += out.startswith("UNSOLVED")
    if k < 6:
        print(f"locked load, case {k}: {out}")
print(f"locked load: {hits} of 20 random geometries raise Unsolved")
print(f"control (load on the live node d): {run('d', (40.0, 10.0, 5.0), 0.7)}")
