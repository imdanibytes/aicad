"""R3 feasibility (plates), item 1 continued: how a patch couples. A unit square (D = 1, ν 0.3) on four pinned corner
patches (mean, r 0.01); at its centre a 'screw group' of four screws on a circle of radius s: its node loaded by a unit
force P along n (w / P·a²/D) and a unit moment about x (θ / M·a/D). Couplings: "mean" (one RBE3 over a disc of radius
s + washer), "multi" (one RBE3 a screw, each over its washer disc of radius 0.3·s, all tied to the node: a rigid
group of mean sub-patches), "rigid4" (the four screw points held rigid, pointwise), "rigid-disc" (every point of the
group's disc held rigid), "mean4" (one RBE3 over the four screw points). Convergence with N.

    uv run python tools/quiet.py "<this folder>/fixtures_patch.py" > fixtures_patch.out.txt"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import plate_se as ps  # noqa: E402

ps.OPTS.update(orthonormal=False, fast=False, project=False)  # as run: the raw Legendre basis, the SVD condensation
from fixtures import E, NU, T, corner_patches  # noqa: E402


def centre_patches(how, s):
    screws = [(s * np.cos(a), s * np.sin(a)) for a in np.arange(4) * np.pi / 2 + np.pi / 4]
    if how == "mean":
        pts, wts = ps.disc(0, 0, 1.3 * s, 3, 8)
        return [ps.Patch(np.zeros(3), pts, wts, "mean", node=4)]
    if how == "multi":
        out = []
        for cx, cy in screws:
            pts, wts = ps.disc(cx, cy, 0.3 * s, 2, 8)
            out.append(ps.Patch(np.zeros(3), pts, wts, "mean", node=4))
        return out
    if how == "mean4":  # one RBE3 over the four screw points themselves: softer than rigid4 by construction
        return [ps.Patch(np.zeros(3), np.array(screws), np.ones(4), "mean", node=4)]
    if how == "rigid4":
        return [ps.Patch(np.zeros(3), np.array(screws), np.ones(4), "rigid", node=4)]
    pts, wts = ps.disc(0, 0, 1.3 * s, 3, 8)
    return [ps.Patch(np.zeros(3), pts, wts, "rigid", node=4)]


def run(N, how, s):
    pats = corner_patches(0.01, "mean")
    for k, p in enumerate(pats):
        p.node = k
    pats += centre_patches(how, s)
    Kq, info = ps.element(ps.rect_domain(1, 1, T, max(40, N + 10)), pats, E, NU, N)
    free = [6 * k + d for k in range(4) for d in (3, 4, 5)] + list(range(24, 30))
    C = np.linalg.inv(Kq[np.ix_(free, free)])
    i_w, i_tx = free.index(26), free.index(27)
    return C[i_w, i_w], C[i_tx, i_tx]


print("unit square, corners pinned; centre node: w under P (x P a^2/D; Li's point 0.039142) and θx under Mx (x M a/D)")
for s in (0.1, 0.05, 0.025):
    print(f"screws on a circle of radius s = {s}a")
    for N in (16, 20, 24, 28, 32):
        row = [run(N, how, s) for how in ("mean", "mean4", "multi", "rigid4", "rigid-disc")]
        print(f"  N {N:2d}: " + "  ".join(f"{h}: w {w:.5f} θ {t:.4f}" for h, (w, t) in
                                         zip(("mean", "mean4", "multi", "rigid4", "rigid-disc"), row)))
