"""Checker: the inset-support (0.8a) coefficient by the research's own Legendre Ritz (imported unchanged), as a
second method beside the investigator's BFS FE (0.008596). Also the research script's printed table as it runs.

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import os
import runpy

here = os.path.dirname(os.path.abspath(__file__))
ns = runpy.run_path(os.path.join(here, "..", "..", "..", "joints_plates_torsion_plate_ritz.py"))  # prints its table
solve = ns["solve"]
inset = [(sx*0.4, sy*0.4) for sx in (-1, 1) for sy in (-1, 1)]
corners = [(sx*0.5, sy*0.5) for sx in (-1, 1) for sy in (-1, 1)]
print("research Ritz, nu = 0.3, uniform load: centre coefficient")
for N in (14, 18, 22, 26, 30):
    wi, _ = solve(N=N, supports=inset)
    wc, _ = solve(N=N, supports=corners)
    print(f"  N={N}: inset 0.8a {wi:.6f}   corners {wc:.6f}   ratio {wc/wi:.3f}")
