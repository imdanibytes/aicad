"""Corner-supported square, uniform q: the centre coefficient against Poisson's ratio by two independent methods,
the research's Legendre Ritz (its own script's solve(), imported unchanged) and the BFS FE of bfs_plate_fe.py.
Also the research Ritz's convergence for the centre point load (slow: a point load's curvature has a log
singularity a global polynomial can't follow).

Run:  cd <worktree> && uv run python "<this file>"
"""
import contextlib
import io
import os
import runpy

here = os.path.dirname(os.path.abspath(__file__))
ritz_path = os.path.join(here, "..", "..", "..", "joints_plates_torsion_plate_ritz.py")
with contextlib.redirect_stdout(io.StringIO()):          # the research script prints its own table on load
    ritz = runpy.run_path(ritz_path)["solve"]
from bfs_plate_fe import solve as fe

corners = [(sx*0.5, sy*0.5) for sx in (-1, 1) for sy in (-1, 1)]
print("nu     Ritz N=22 centre   FE n=32 centre   Ritz edge-mid   FE edge-mid")
for nu in (0.0, 0.1, 0.2, 0.25, 0.3, 1/3, 0.4):
    wc, wf = ritz(nu=nu, N=22, supports=corners)
    r = fe(32, "corners", nu, "uniform")
    print(f"{nu:5.3f}  {wc:.6f}           {r['centre']:.6f}         {wf(0.5, 0):.6f}        {r['edge_mid']:.6f}")
print("research Ritz, centre point load, nu = 0.3 (Li et al. 2015: 0.039142)")
for N in (14, 18, 22, 26, 30):
    wc, _ = ritz(nu=0.3, N=N, supports=corners, load="point")
    print(f"  N={N}: {wc:.6f}")
