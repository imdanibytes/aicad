"""Q1 finding (an aicad solver bug, not OCCT): a node tied to nothing (zero stiffness: `build_model` makes one per
spare, `frame.node(h.point)`, tied only when a reading grounds it) corrupts the free motion `solve` reports.
`_equilibrium` scales by d = sqrt(max(|diag Kr|, 1e-300)): such a node's dofs get d = 1e-150, and the free motions'
basis `V[:, ~live] / d` is dominated 1e150-fold by whatever share of them `eigh` mixed into each null vector. So the
motion the loads drive (`Unsolved.mode`), and holds' message built from it, is noise.

The frame: a two-beam rod along x, its root held in every dof but x (free to slide along x: a mechanism the load
drives), pulled along x at its tip; then the same with k unconnected nodes added. The reported mode should be the
rod sliding along x (u_x the same at every rod node, nothing else).

    cd <worktree> && uv run python <this file>
"""
import numpy as np

from aicad.structure.frame import Beam, Frame, Unsolved, solve

E, G, A, I, J = 69000.0, 26000.0, 100.0, 833.0, 1400.0


def run(extra: int, seed: int = 0, beams: int = 2):
    f = Frame()
    rod = [f.node((200.0 * k / beams, 0, 0)) for k in range(beams + 1)]
    n0, n2 = rod[0], rod[-1]
    for a, b in zip(rod, rod[1:]):
        f.beams.append(Beam(a, b, E, G, A, I, I, J, 0.8 * A, 0.8 * A, (0, 1, 0)))
    rng = np.random.default_rng(seed)
    for _ in range(extra):  # nodes tied to nothing, as build_model's spare ground nodes are
        f.node(tuple(rng.uniform(-300, 300, 3)))
    try:
        solve(f, {n0: (1, 2, 3, 4, 5)}, {n2: np.array([30.0, 0, 0, 0, 0, 0])})
        return "solved (no mechanism?)"
    except Unsolved as un:
        m = un.mode
        rest = m[len(rod):]
        rod = m[rod]
        clean = np.allclose(rod[:, 0], rod[0, 0]) and np.abs(rod[:, 1:]).max() < 1e-9 and \
            (rest.size == 0 or np.abs(rest).max() < 1e-9)
        return (f"rod u_x {np.round(rod[[0, -1], 0], 4)} (root, tip), the rod's other dofs max {np.abs(rod[:, 1:]).max():.2e}, "
                f"the loose nodes' max {np.abs(rest).max() if rest.size else 0:.2e}: "
                f"{'clean' if clean else 'NOT the slide'}")


def main():
    for beams in (2, 50, 400):
        for extra in (0, 1, 11):
            print(f"{beams:3d} beams, {extra:2d} loose nodes: {run(extra, 0, beams)}")


if __name__ == "__main__":
    main()
