"""Checker (R2 fix C, T5 I2): a corner-supported plate under a uniform load against aicad's E·I member spanning its
short side, at aspects 1 to 5, by the research's own Ritz at N 22 and 30: the table `structure.member_bands`'s
`SHORT_SIDE_FACTORS` reads (a member read across a plate's short span is bounded by it). rect_corners_ritz.py's 1.5
and 2.0 rows are two of these.

Run:  uv run python "<this file>"
"""
import contextlib
import io
import os
import runpy

here = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    solve = runpy.run_path(os.path.join(here, "..", "..", "..", "joints_plates_torsion_plate_ritz.py"))["solve"]
nu = 0.3
for ar in (1.0, 1.05, 1.1, 1.2, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0):
    sup = [(sx * 0.5, sy * ar / 2) for sx in (-1, 1) for sy in (-1, 1)]
    out = []
    for N in (22, 30):
        w, _ = solve(ar=ar, N=N, supports=sup)
        out.append(w * (1 - nu ** 2) / (5 / 384))
    print(f"a x {ar}a on its corners: x{out[0]:.4g} (N 22), x{out[1]:.4g} (N 30) an E·I member spanning its short side")
