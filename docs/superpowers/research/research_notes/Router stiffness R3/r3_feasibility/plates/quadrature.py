"""R3 feasibility (plates): the adaptive triangle quadrature (`plate_se.ADAPT`) against full q = N + 3 on every
triangle, on breakers.py's holed and windowed plates: w and θ at the load node, Gauss points, time.

    uv run python tools/quiet.py "<this folder>/quadrature.py" > quadrature.out.txt"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import breakers as b  # noqa: E402
import plate_se as ps  # noqa: E402
from build123d import Box, Cylinder, Pos  # noqa: E402

corners = [(sx * 130, sy * 80) for sx in (-1, 1) for sy in (-1, 1)]
plain = Box(300, 200, 10)
for label, solid in (("Ø120 hole", plain - Cylinder(60, 20)), ("window", plain - Box(200, 100, 20)),
                     ("L", Box(300, 300, 10) - Pos(75, 75, 0) * Box(150.01, 150.01, 20))):
    sup = corners if label != "L" else [(-130, -130), (130, -130), (-130, 130)]
    load = (0, 75) if label != "L" else (60, -60)
    for N in (20, 28):
        row = []
        for adapt in (False, True):
            ps.ADAPT["on"] = adapt
            g = ps.from_solid(solid.wrapped)
            t0 = time.perf_counter()
            w, th, dt, nz, _, _ = b.run(g, sup, load, "mean", N)
            row.append((w, th, g.info["gauss"], time.perf_counter() - t0))
        (w0, t0_, g0, s0), (w1, t1, g1, s1) = row
        print(f"{label} N {N}: full q w {w0:.4f} θ {t0_:.3f} ({g0} pts, {s0:.2f}s); adaptive w {w1:.4f} "
              f"({(w1 / w0 - 1) * 100:+.3f}%) θ {t1:.3f} ({(t1 / t0_ - 1) * 100:+.3f}%) ({g1} pts, {s1:.2f}s)")

print("\ncondensation and basis options (adaptive quadrature), mean, N 24: w, θ and |K·rigid|/|K|, null count")
import numpy as np  # noqa: E402

for label, solid in (("plain", plain), ("Ø120 hole", plain - Cylinder(60, 20)),
                     ("L", Box(300, 300, 10) - Pos(75, 75, 0) * Box(150.01, 150.01, 20))):
    sup = corners if label != "L" else [(-130, -130), (130, -130), (-130, 130)]
    load = (0, 75) if label != "L" else (60, -60)
    ps.ADAPT["on"] = True
    g = ps.from_solid(solid.wrapped)
    for orth in (False, True):
        for fast in (False, True):
            ps.OPTS.update(orthonormal=orth, fast=fast, project=False)
            t0 = time.perf_counter()
            try:
                w, th, dt, nz, _, _ = b.run(g, sup, load, "mean", 24)
            except np.linalg.LinAlgError as err:
                print(f"  {label}: orthonormal {orth!s:5} fast {fast!s:5}: fails: {err}")
                continue
            print(f"  {label}: orthonormal {orth!s:5} fast {fast!s:5}: w {w:.4f} θ {th:.3f} null {nz} "
                  f"[{time.perf_counter() - t0:.2f}s]")
ps.OPTS.update(orthonormal=True, fast=True, project=True)
g = ps.from_solid((Box(300, 300, 10) - Pos(75, 75, 0) * Box(150.01, 150.01, 20)).wrapped)
w, th, dt, nz, _, _ = b.run(g, [(-130, -130), (130, -130), (-130, 130)], (60, -60), "mean", 24)
print(f"  L: orthonormal, fast, the rigid motions projected out: w {w:.4f} θ {th:.3f} null {nz}")
