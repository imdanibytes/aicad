"""Q2: what one holds solve costs on a router frame, where it goes, and whether a factorisation can be reused across
load directions (and spring bands). Reads the problems 03_holds_router.py pickled (each reading's tied frame, its
fixed dofs and loads as `_readings` set them up), so no rebuild.

    cd <worktree> && OMP_NUM_THREADS=<n> uv run python <this file> <problems.pkl> [axis]

Per problem: the source solve() (aicad.structure.frame.solve) timed whole and by phase (assembly, the ties' null
space by SVD, each _equilibrium's eigh, the forces' lstsq), the number of active-set passes; then the same frame
with every one-way tie in the state the source settled on, factored once (spring_frame.Reduced: Z0 by the same SVD,
Kr by Cholesky) and solved for X, Y and Z at once, against solve()'s u."""
import os
import pickle
import sys
import time
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import spring_frame as sf  # noqa: E402

import aicad.structure.frame as fr  # noqa: E402

T = defaultdict(float)
C = defaultdict(int)


def timed(mod, name, label):
    fn = getattr(mod, name)

    def inner(*a, **k):
        t0 = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            T[label] += time.perf_counter() - t0
            C[label] += 1

    setattr(mod, name, inner)


def main():
    path = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else None
    timed(fr, "_null", "_null (SVD)")
    timed(fr, "_equilibrium", "_equilibrium (eigh)")
    timed(np.linalg, "lstsq", "lstsq (forces)")
    timed(np.linalg, "eigh", "eigh")
    timed(np.linalg, "svd", "svd")
    probs = pickle.load(open(path, "rb"))
    print(f"threads: OMP_NUM_THREADS={os.environ.get('OMP_NUM_THREADS')}")
    for axis, plist in probs.items():
        if only and axis != only:
            continue
        for pb in plist:
            f, fixed, loads = pb["frame"], pb["fixed"], pb["loads"]
            n = len(f.nodes)
            one = sum(1 for t in f.ties if t.one_way)
            arms = sum(1 for t in f.ties if t.arm)
            rows = sum(len(fr._rows(f, t, n)) for t in f.ties if not t.one_way) + sum(len(d) for d in fixed.values())
            print(f"\n[{axis}] {pb['case']} / {pb['bound']}: {n} nodes ({6 * n} dofs), {len(f.beams)} beams, "
                  f"{len(f.ties)} ties ({arms} arms, {one} one-way), {rows} constraint rows; free={pb['free'][:80]!r}")
            T.clear()
            C.clear()
            t0 = time.perf_counter()
            try:
                sol = fr.solve(f, fixed, loads)
                ok = True
            except fr.Unsolved as un:
                ok, sol = False, None
                print("   source solve: Unsolved (a mechanism)")
            whole = time.perf_counter() - t0
            print(f"   source solve {whole:.2f}s: " + ", ".join(f"{k} {T[k]:.2f}s x{C[k]}" for k in
                                                              sorted(T, key=lambda k: -T[k])))
            if not ok:
                continue
            print(f"   released one-way ties: {len(sol.released)}; converged {sol.converged}")
            # the factor-once route: one-way ties fixed in the settled state (engaged ones held, released ones off)
            f2 = fr.Frame(f.nodes, f.beams, [t for k, t in enumerate(f.ties) if k not in set(sol.released)])
            red = sf.Reduced(f2, fixed)
            fac = red.factor()
            # three directions at once: the problem's loads turned to x, y and z (same size)
            dirs = []
            for a in range(3):
                ld = {}
                for k, v in loads.items():
                    w = np.zeros(6)
                    w[a] = np.linalg.norm(v[:3])
                    ld[k] = w
                dirs.append(ld)
            us = red.solve(fac, [loads, *dirs])
            err = np.abs(us[0] - sol.u).max() / max(np.abs(sol.u).max(), 1e-300)
            print(f"   factor once: " + ", ".join(f"{k} {v:.2f}s" for k, v in red.timing.items()) +
                  f"; 4 load vectors back-substituted together; rel. diff to source u {err:.1e}")
            t0 = time.perf_counter()
            for _ in range(10):
                red.solve(fac, dirs)
            print(f"   a further 3-direction solve on the same factor: {(time.perf_counter() - t0) / 10 * 1e3:.1f}ms")


if __name__ == "__main__":
    main()
