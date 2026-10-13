"""Where the wall methods read their minimum on chosen router parts: the BRepExtrema double-normal pair (b) and the
slice chord (c), with the body faces' features at each end, so a reading can be checked by hand.
Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/locate_walls.py" Base__0 MotorPlate__1 ...
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402
from aicad.kernel.sections import stations  # noqa: E402


def feats(body, f):
    for g, ft in body.tags:
        if g.IsSame(f):
            return ft
    return "?"


for body in L.load_router(sys.argv[1:]):
    clf, efm = L.Classifier(body.shape), L.edge_face_map(body.shape)
    fs = L.faces(body.shape)
    boxes = [L.bounds(f) for f in fs]
    best = None
    for i in range(len(fs)):
        for j in range(i + 1, len(fs)):
            gap = np.maximum(0, np.maximum(boxes[i][0] - boxes[j][1], boxes[j][0] - boxes[i][1]))
            if float(np.linalg.norm(gap)) > (best[0] if best else 3.0):
                continue
            chords, _ = M.chord_pair(efm, clf, fs[i], fs[j], False)
            for Lv, mid in chords:
                if best is None or Lv < best[0]:
                    best = (Lv, mid, i, j)
    if best:
        Lv, mid, i, j = best
        print(f"{body.name} b: {Lv:.4f} at {np.round(mid, 3)} between {L.surface_type(fs[i])} {feats(body, fs[i])} and "
              f"{L.surface_type(fs[j])} {feats(body, fs[j])}")
    cbest = None
    for d in ((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0)):
        for s, _ in stations(body.shape, d, n=4):
            sl = L.make_slice(body.shape, d, s)
            if sl.material is None:
                continue
            for g in (list(sl.material.geoms) if hasattr(sl.material, "geoms") else [sl.material]):
                w, ch = L.narrowest_chord(g)
                if w is not None and (cbest is None or w < cbest[0]):
                    p, q = ch
                    P = p[0] * sl.u + p[1] * sl.v + s * np.asarray(d)
                    Q = q[0] * sl.u + q[1] * sl.v + s * np.asarray(d)
                    cbest = (w, d, s, P, Q)
    if cbest:
        w, d, s, P, Q = cbest
        print(f"{body.name} c: {w:.4f} in the slice {d} at {s:.3f}, from {np.round(P, 3)} to {np.round(Q, 3)}")
