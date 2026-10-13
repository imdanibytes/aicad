"""Checker diagnostics on two adversarial misses:
(1) X02 (two r5 islands 6 apart): the investigator's c2 chord reader reads 10.002; rerun its narrowest_chord on the same
    cavity with a looser head-on tolerance and a finer angular step, to see whether the miss is the sampling;
(2) X01 (a turned pocket's corner edge 0.6 from the +y face) and X05 (a hexagon's corner 8.453 from +y): wall_b reads 9;
    print BRepExtrema's solutions between the +y face and each pocket wall face (distance, support types), to see what
    the double-normal filter drops.
Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width_checker/diag_adv.py"
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "orig"))
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

def body(name):
    shape = L.read_brep(HERE / f"adv_brep/{name}.brep")
    return shape

# (1) X02
from adv_fixtures import ADV  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, area, centroid, faces_of  # noqa: E402

def load(name):
    cls = ADV[name][0]
    built = evaluate(cls())
    shape = built.local_body.shape
    table = built.local_body.table.faces
    faces = [{"centroid": list(centroid(f)), "area": area(f),
              "features": sorted({type(t.feature).__name__ for t in table.get(FaceKey(f), ())})} for f in faces_of(shape)]
    return L.Body(name, shape, L.tagged_faces(shape, faces), None)

b = load("X02_two_islands")
d = np.array((0, 0, 1.0))
sl, cav, frame, is_open = L.cavity_at(b, d, 12.0, np.array((0.0, 10.0, 9.0)))
for tol, fan, step in ((3, 2, 0.2), (5, 2, 0.2), (3, 2, 0.05), (1, 1, 0.02)):
    w, ch = L.narrowest_chord(cav, ang_tol=math.radians(tol), fan=math.radians(fan), step=step, sl=sl, body=b)
    print(f"X02 c2 with head-on tol {tol}deg, step {step}: w = {w:.4f}, chord {np.round(ch, 3).tolist()}")
# ring sample positions on the islands: where are the points nearest the centre line y = 0, x in (-3, 3)?
for P, src, bf in sl.rings:
    near = P[(np.abs(P[:, 0]) < 3.5) & (np.abs(P[:, 1]) < 0.5)]
    if len(near):
        print("  ring points near the neck:", np.round(near, 4).tolist())

# (2) X01, X05
for name in ("X01_rotated_near_edge", "X05_hexagon"):
    bb = load(name)
    fs = L.faces(bb.shape)
    top_y = [f for f in fs if L.surface_type(f) == M.GeomAbs_Plane and float(L.plane_normal(f) @ np.array((0, 1.0, 0))) > 0.999]
    print(f"{name}: +y faces {len(top_y)}")
    for g in fs:
        if L.surface_type(g) != M.GeomAbs_Plane:
            continue
        n = L.plane_normal(g)
        if abs(n[2]) > 0.5 or float(n @ np.array((0, 1.0, 0))) > 0.999:
            continue
        lo, hi = L.bounds(g)
        if hi[2] < 10:  # pocket walls span z 9..15
            continue
        if lo[1] < -19.9 and hi[1] > 19.9:
            continue  # the plate's own x faces
        ext = BRepExtrema_DistShapeShape(top_y[0], g)
        sols = []
        for k in range(1, ext.NbSolution() + 1):
            p1, p2 = ext.PointOnShape1(k), ext.PointOnShape2(k)
            sols.append((round(ext.Value(), 4), str(ext.SupportTypeShape1(k)).split('_')[-1], str(ext.SupportTypeShape2(k)).split('_')[-1],
                         [round(p2.X(), 3), round(p2.Y(), 3), round(p2.Z(), 3)]))
        clf = L.Classifier(bb.shape)
        efm = L.edge_face_map(bb.shape)
        ch, st = M.chord_pair(efm, clf, top_y[0], g, False)
        print(f"  wall face n={np.round(n, 3).tolist()}: {len(sols)} solutions {sols[:4]}; chord_pair kept {[(round(a, 4)) for a, _ in ch]}")
