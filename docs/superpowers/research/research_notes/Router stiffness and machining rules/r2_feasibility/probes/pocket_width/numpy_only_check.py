"""The narrowest-width reader without shapely: the slice's cavity as an OCCT face (the stock frame less the section
faces, BRepAlgoAPI_Cut), its wires sampled to 2D segments, the same double-normal chord in numpy. Compared with the
shapely-built w_c2 on every fixture pocket.
Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/numpy_only_check.py"
(shapely only to rebuild the run's cavity for the comparison and the probe point)
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

worst, n = 0.0, 0
for b in L.load_fixtures():
    rays = L.Rays(b.shape)
    for d in L.DIRS:
        for f, h in L.floor_faces(b, d):
            if not L.reachable_floor(b, f, d, rays):
                continue
            hr = L.read_level(b, d, h)
            sl, cav, frame, is_open = L.cavity_at(b, d, hr, L.point_on_face(f))
            w_shapely, _ = L.narrowest_chord(cav, frame=frame if is_open else None)
            t0 = time.perf_counter()
            occ = M.occ_cavity_face(sl, frame.bounds, np.asarray(cav.representative_point().coords[0]))
            S = L.occ_face_segments(occ, sl)
            fb = frame.bounds
            mids = (S[:, 0:2] + S[:, 2:4]) / 2
            on_frame = (np.abs(mids[:, 0] - fb[0]) < 1e-6) | (np.abs(mids[:, 0] - fb[2]) < 1e-6) | \
                       (np.abs(mids[:, 1] - fb[1]) < 1e-6) | (np.abs(mids[:, 1] - fb[3]) < 1e-6)
            w_np, _ = L.narrowest_chord_segments(S, on_frame)
            dt = time.perf_counter() - t0
            diff = abs((w_np or 0) - (w_shapely or 0))
            worst = max(worst, diff)
            n += 1
            print(f"{b.name} floor {h:.2f}: shapely {w_shapely and round(w_shapely, 4)} numpy {w_np and round(w_np, 4)} "
                  f"[{dt * 1000:.0f}ms]")
print(f"{n} pockets, largest difference {worst:.4f}mm")
