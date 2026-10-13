"""Time the recommended B-rep lint readers alone, per part: floors and their reachability (rays), the slice and its
cavity, the narrowest double-normal chord (holes and the stock frame masked), the inside corners from the walls' faces
(floor edges dropped by rays), the walls by BRepExtrema double normals, and the undercut rays.

Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/timing_recommended.py" [router|fixtures]
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

which = sys.argv[1] if len(sys.argv) > 1 else "router"
bodies = L.load_router() if which == "router" else L.load_fixtures()
tot = {}
print("| part | faces | pockets read (closed) | floors+cavities | chords | corners | walls (b) | undercut (rays) | total (s) |")
print("|---|---|---|---|---|---|---|---|---|")
for b in bodies:
    t = {}
    t0 = time.perf_counter()
    clf, efm, rays = L.Classifier(b.shape), L.edge_face_map(b.shape), L.Rays(b.shape)
    M.IGNORE[:] = [f for f, ft in b.tags if "Holes" in ft]
    pockets = []
    for d in L.DIRS:
        for f, h in L.floor_faces(b, d):
            if not L.reachable_floor(b, f, d, rays):
                continue
            sl, cav, frame, is_open = L.cavity_at(b, d, L.read_level(b, d, h), L.point_on_face(f))
            if cav is None:
                continue
            key = (tuple(d), round(h, 4), round(cav.area, 2))
            if any(p[0] == key for p in pockets):
                continue
            pockets.append((key, d, h, sl, cav, frame, is_open))
    t["cavities"] = time.perf_counter() - t0
    t1 = time.perf_counter()
    for key, d, h, sl, cav, frame, is_open in pockets:
        L.narrowest_chord(cav, frame=frame if is_open else None, sl=sl, body=b)
    t["chords"] = time.perf_counter() - t1
    t1 = time.perf_counter()
    for key, d, h, sl, cav, frame, is_open in pockets:
        walls = [f for f in M.wall_faces(sl, cav) if not b.is_hole_face(f)]
        M.corners_d1(b, d, walls, clf, efm, rays)
    t["corners"] = time.perf_counter() - t1
    M.IGNORE[:] = []
    t1 = time.perf_counter()
    M.wall_b(b, clf, efm)
    t["walls"] = time.perf_counter() - t1
    t1 = time.perf_counter()
    M.undercut_r(b, rays)
    t["undercut"] = time.perf_counter() - t1
    total = time.perf_counter() - t0
    for k, v in t.items():
        tot[k] = tot.get(k, 0) + v
    tot["total"] = tot.get("total", 0) + total
    closed = sum(1 for p in pockets if not p[6])
    print(f"| {b.name} | {len(b.tags)} | {len(pockets)} ({closed}) | {t['cavities']:.2f} | {t['chords']:.2f} | "
          f"{t['corners']:.2f} | {t['walls']:.2f} | {t['undercut']:.2f} | {total:.2f} |")
print(f"| all | | | {tot['cavities']:.1f} | {tot['chords']:.1f} | {tot['corners']:.1f} | {tot['walls']:.1f} | "
      f"{tot['undercut']:.1f} | {tot['total']:.1f} |")
