"""Checker, claim 8: the dense steps a per-pose reference-stiffness solve needs on a matrix the loop's size (3203
reduced dofs, 09_mechanism_reference.py), timed on a random SPD stand-in (cost depends on size, not values):
eigh (the reference classification 09 does with scaled_eigs), the complement projection Pcᵀ Kr Pc (Pc 3203 x 3201),
Cholesky, and null_space(Qᵀ) for the complement basis. Three repeats each, the median printed.

    cd <worktree> && VECLIB_MAXIMUM_THREADS=4 uv run python <this file>
"""
import time

import numpy as np
import scipy.linalg as sl

r, f = 3203, 2
rng = np.random.default_rng(0)
M = rng.standard_normal((r, r))
A = M @ M.T + r * np.eye(r)
Q = np.linalg.qr(rng.standard_normal((r, f)))[0]


def med(fn, k=3):
    ts = []
    for _ in range(k):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return sorted(ts)[k // 2]


print(f"size {r}: eigh {med(lambda: np.linalg.eigh(A)):.2f}s")
Pc = sl.null_space(Q.T)
print(f"null_space(Qᵀ) {med(lambda: sl.null_space(Q.T)):.2f}s")
print(f"Pcᵀ A Pc {med(lambda: Pc.T @ A @ Pc):.2f}s")
print(f"cholesky {med(lambda: sl.cho_factor(A)):.3f}s")
print(f"eigvalsh {med(lambda: np.linalg.eigvalsh(A)):.2f}s")
