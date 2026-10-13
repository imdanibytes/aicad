"""Scratch (R2 feasibility, loop_budget checker): the base's plate FE (budget.base_fe, the Z budget's top term) at a
coarser and a finer mesh than budget.py's 117 x 107 (5mm), the soft end (Y's bed on its 8 M5, each foot on its
angles' 4 screws) and the stiff end; prints each foot's sink and tilt flexibilities and the Z term at x -150 with and
without the feet's Mx (the tip 180mm in front of the feet's centre).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>" [nx ny ...]
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "loop_budget"))
import budget as B  # noqa: E402
from plate_fe import Plate  # noqa: E402


def base(end, nx, ny):
    p = Plate(-295.0, 290.0, -262.0, 272.0, 12.0, B.E_AL, B.NU_AL, nx, ny)
    yb = (-124.0, 124.0, -250.0, 250.2)
    feet = []
    for xc, (xa, xb), (ba, bb), sx in ((B.UP_X[0], (-250.0, -235.0), (-290.0, -250.0), -276.0),
                                       (B.UP_X[1], (229.7, 244.7), (244.7, 284.7), 270.7)):
        rects = [(xa, xb, 100.0, 260.0)]
        pts = []
        if end == "stiff":
            rects += [(ba, bb, 100.0, 150.0), (ba, bb, 210.0, 260.0)]
        else:
            pts = [(sx, y) for y in (113.0, 137.0, 223.0, 247.0)]
        feet.append(dict(rects=rects, points=pts, at=(xc, 180.0)))
    if end == "stiff":
        return p.flexibility(patches=[yb], bodies=feet)
    return p.flexibility(points=B.YB_BOLTS, bodies=feet)


def main():
    meshes = [(int(a), int(b)) for a, b in zip(sys.argv[1::2], sys.argv[2::2])] or [(59, 54), (117, 107), (176, 161)]
    xp = -150.0
    sh = np.array([(B.BEAM_X[1] - xp) / B.BEAM_L, (xp - B.BEAM_X[0]) / B.BEAM_L])
    for nx, ny in meshes:
        for end in ("stiff", "soft"):
            t0 = time.perf_counter()
            f = base(end, nx, ny)
            w0 = float(sh @ f[np.ix_([0, 3], [0, 3])] @ sh) * 30e3
            v = np.array([sh[0], -180.0 * sh[0], 0.0, sh[1], -180.0 * sh[1], 0.0])
            full = float(v @ f @ v) * 30e3
            vy = np.array([0.0, sh[0] * 89.0, 0.0, 0.0, sh[1] * 89.0, 0.0])   # budget.py's Y term at x -150
            print(f"mesh {nx}x{ny} {end}: foot tilt about y {1 / f[2, 2] / 1e6:.1f}, about x {1 / f[1, 1] / 1e6:.1f} "
                  f"kN·m/rad; Z term at x -150: w0 only {w0:.2f} µm, with Mx {full:.2f} µm; Y term {float(vy @ f @ vy) * 30e3:.2f}"
                  f" µm ({time.perf_counter() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
