"""R3 feasibility (plates), item 5: the boss (breakers.py 3b, a Ø50 x 40 boss on a 200 x 150 x 12 plate). Its D is 75x
the plate's, a step a global polynomial follows slowly. Against N up to 44, with the thickness capped at c·t_nom
(c 1.5, 2, 3: the boss read as a stiffening, not as rigid), mean coupling, w at the boss's node under 100N.

    uv run python tools/quiet.py "<this folder>/boss.py" > boss.out.txt"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import breakers as b  # noqa: E402
import plate_se as ps  # noqa: E402
from build123d import Box, Cylinder, Pos  # noqa: E402

bc = [(sx * 85, sy * 60) for sx in (-1, 1) for sy in (-1, 1)]
solid = Box(200, 150, 12) + Pos(0, 0, 26) * Cylinder(25, 40)
for cap in (None, 3.0, 2.0, 1.5):
    g = ps.from_solid(solid.wrapped)
    if cap is not None:
        raw = g.chord
        g.chord = lambda x, y, raw=raw, cap=cap: np.minimum(raw(x, y), cap * g.t_nom)
    out = []
    for N in (16, 24, 32, 40, 44):
        t0 = time.perf_counter()
        w, th, dt, nz, _, _ = b.run(g, bc, (0, 0), "mean", N)
        out.append(f"N{N} {w:.3f}µm/{th:.1f}µrad [{time.perf_counter() - t0:.1f}s]")
    print(f"t capped at {cap if cap else 'none (52mm, 4.33 t_nom)'} x t_nom: " + "  ".join(out), flush=True)
