"""`solve` runs under the BLAS guard, and the guard still caps a BLAS loaded after its first use (scipy's beside
numpy's: once `solve` ran first, the guard's controller missed it)."""
import subprocess
import sys

import aicad.structure.frame as fr

LATE = """
import aicad.structure.frame as fr
with fr._bounded_blas():
    pass
import scipy.linalg  # a second BLAS, loaded after the guard's first use
from threadpoolctl import threadpool_info, threadpool_limits
with threadpool_limits(4, user_api="blas"):
    before = [i["num_threads"] for i in threadpool_info() if i["user_api"] == "blas"]
    with fr._bounded_blas():
        inside = [i["num_threads"] for i in threadpool_info() if i["user_api"] == "blas"]
print(before, inside, fr.BLAS_THREADS)
"""


def test_the_guard_caps_a_blas_loaded_after_its_first_use():
    got = subprocess.run([sys.executable, "-c", LATE], capture_output=True, text=True, check=True).stdout.split("]")
    before = [int(x) for x in got[0].strip(" [").split(",")]
    inside = [int(x) for x in got[1].strip(" [").split(",")]
    cap = int(got[2])
    assert len(before) == len(inside) >= 2
    assert all(i <= min(cap, b) for i, b in zip(inside, before)), (before, inside, cap)


def test_solve_runs_under_the_guard(monkeypatch):
    entered = []
    real = fr._bounded_blas
    monkeypatch.setattr(fr, "_bounded_blas", lambda: entered.append(1) or real())
    f = fr.BeamFrame()
    a, b = f.node((0, 0, 0)), f.node((100, 0, 0))
    f.beams.append(fr.Beam(a, b, 2e5, 8e4, 100.0, 833.0, 833.0, 1400.0, 83.0, 83.0, (0, 1, 0)))
    fr.solve(f, {a: range(6)}, {b: [0.0, 0.0, -10.0, 0, 0, 0]})
    assert entered == [1]
