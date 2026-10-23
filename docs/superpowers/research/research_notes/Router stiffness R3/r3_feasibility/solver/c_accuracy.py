"""R3 feasibility, item C: once the kinematic reference classifies a slender frame, how good is the finite reading
`Linear` then gives on the true stiffness? Against a 50-digit solve (mpmath) of the same reduced K (its float
entries taken exact), its free motions the 50-digit null space.

Run: uv run python tools/quiet.py "<this dir>/c_accuracy.py"
Prints per case and load: the float reading's largest displacement, its error against the 50-digit one (relative to
the largest), and the Jacobi-scaled condition of K off its free motions (κ)."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
sys.path[:0] = [HERE, REPO]

import mpmath as mp  # noqa: E402

import aicad.structure.frame as fr  # noqa: E402
import kin  # noqa: E402
from aicad.structure.frame import Linear  # noqa: E402
from tests.structure.test_fuzz_r2_linear import _rot, slender, tip_loads  # noqa: E402

mp.mp.dps = 50


def cases():
    out = []
    for side in (0.5, 1.0, 1.2, 2.0, 3.0, 8.0):
        f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, side), block=(20.0, 100.0), free=(0,), at=0)
        out.append((f"1000x{side} rods, root free along x", f, fixed, tip_loads(R, tip)[1:]))
    f, fixed, tip, R = slender(_rot(0.3, 0.7, 1.1), rod=(1800.0, 2.0), block=(20.0, 100.0), free=(), at=0)
    out.append(("sound 1800x2 rods, turned (today ill-conditioned)", f, fixed, tip_loads(R, tip)))
    turn = (5.859079748638109, 2.5781963064388562, 1.3522793502612653)
    f, fixed, tip, R = slender(_rot(*turn), (1804.6705280613473, 6.512323307646627),
                               (20.409114452176368, 132.47411976686396), (3,), 2)
    out.append(("turned chain 1805x6.5 free about x", f, fixed, tip_loads(R, tip)[:3]))
    return out


def exact(K, Fr, nfree):
    n = K.shape[0]
    d = np.sqrt(np.abs(np.diag(K)))
    d[d == 0] = 1.0
    Ks = mp.matrix((K / d[:, None] / d[None, :]).tolist())
    w, V = mp.eigsy(Ks)
    w = [float(x) for x in w]
    top = max(abs(x) for x in w)
    null = list(range(nfree))  # the kinematic reference's count: K's float entries carry rounding, so its null
    # space is eps-level, not exactly zero
    live = [x for i, x in enumerate(w) if i not in null]
    kappa = max(live) / min(live)
    # x = D^-1 Σ_live v (vᵀ D^-1 F)/λ
    g = mp.matrix([mp.mpf(float(v)) / mp.mpf(float(s)) for v, s in zip(Fr, d)])
    x = mp.matrix(n, 1)
    for i in range(n):
        if i in null:
            continue
        v = V[:, i]
        c = sum(v[k] * g[k] for k in range(n)) / w[i]
        x += c * v
    return np.array([float(x[k]) / float(d[k]) for k in range(n)]), len(null), kappa


def main():
    for name, f, fixed, loads in cases():
        lin0 = Linear(f, fixed)
        K = lin0.A + (lin0.H.T * lin0._kvec(None)) @ lin0.H
        print(f"\n{name}")
        for label in ("today", "kinematic"):
            if label == "kinematic":
                kin.install()
            try:
                for c, load in enumerate(loads):
                    lin = Linear(f, fixed)
                    try:
                        got = lin.solve([load], keep=True)
                        if got.modes[0] is not None:
                            print(f"  {label} load {c}: mechanism")
                            continue
                        F = np.zeros(6 * len(f.nodes))
                        for nd, v in load.items():
                            F[6 * nd:6 * nd + 6] += v
                        Fr = lin.Z.T @ F
                        xr = np.linalg.lstsq(lin.Z, got.u[0].ravel(), rcond=None)[0]
                        kin.install()
                        nf = Linear(f, fixed)._classified(None).Q.shape[1]
                        if label == "today":
                            kin.uninstall()
                        want, nnull, kappa = exact(K, Fr, nf)
                        err = float(np.abs(xr - want).max() / np.abs(want).max())
                        print(f"  {label} load {c}: finite {float(np.abs(got.u[0]).max()):.4g}mm; error vs 50 digits "
                              f"{err:.2g}; free {nnull}; κ {kappa:.3g} (ε·κ {kappa * 2.2e-16:.2g})")
                    except fr.IllConditioned as e:
                        print(f"  {label} load {c}: {type(e).__name__}")
            finally:
                kin.uninstall()


if __name__ == "__main__":
    main()
