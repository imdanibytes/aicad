import numpy as np
from aicad.structure.frame import Beam, Frame, Tie, Unsolved, solve
E, G, A, I, J = 69000.0, 26000.0, 100.0, 833.0, 1400.0

def run(extra, beams, arms, seed=0):
    f = Frame()
    rng = np.random.default_rng(seed)
    g = f.node((0, 0, 0))
    rod = [f.node((200.0 * k / beams, 0, 0)) for k in range(beams + 1)]
    for a, b in zip(rod, rod[1:]):
        f.beams.append(Beam(a, b, E, G, A, I, I, J, 0.8 * A, 0.8 * A, (0, 1, 0)))
    f.ties.append(Tie(g, rod[0], held=(1, 2, 3, 4, 5)))
    for _ in range(arms):  # arm-hung nodes off the rod, as attach() makes
        k = int(rng.integers(0, beams + 1))
        q = f.node(tuple(np.add(f.nodes[rod[k]], rng.uniform(-40, 40, 3))))
        f.ties.append(Tie(rod[k], q, arm=True))
    loose = [f.node(tuple(rng.uniform(-300, 300, 3))) for _ in range(extra)]
    try:
        solve(f, {g: range(6)}, {rod[-1]: np.array([30.0, 0, 0, 0, 0, 0])})
        return "solved"
    except Unsolved as un:
        m = un.mode
        r = m[rod]
        lo = m[loose] if loose else np.zeros((1, 6))
        return f"rod u_x {r[0,0]:.3g}..{r[-1,0]:.3g}, rod other {np.abs(r[:,1:]).max():.2e}, loose {np.abs(lo).max():.2e}"

for beams, arms in ((50, 30), (200, 150), (400, 300)):
    for extra in (0, 11):
        print(beams, arms, extra, run(extra, beams, arms))
