"""Checker: the research's corner-supported rectangles (a x 1.5a: 0.0798, a x 2a: 0.231 q a^4/D, a the short side)
by its own Ritz at higher N, and what they are against a member spanning the long side or the short side.

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import contextlib
import io
import os
import runpy

here = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    solve = runpy.run_path(os.path.join(here, "..", "..", "..", "joints_plates_torsion_plate_ritz.py"))["solve"]
nu = 0.3
for ar in (1.5, 2.0):
    sup = [(sx*0.5, sy*ar/2) for sx in (-1, 1) for sy in (-1, 1)]
    for N in (18, 22, 26, 30):
        w, _ = solve(ar=ar, N=N, supports=sup)
        print(f"a x {ar}a, N={N}: {w:.5f} q a^4/D")
    long_D, short_D = 5/384*ar**4, 5/384
    print(f"   / D-strip over the long side {w/long_D:.3f} (E*I {w*(1-nu**2)/long_D:.3f}); "
          f"over the short side {w/short_D:.1f} (E*I {w*(1-nu**2)/short_D:.1f})")
