"""Checker: walls next to TAPPED holes on the router's machined bodies, read at the thread's major diameter.

aicad models a tapped hole on a CNC part as its tap drill, d - P (hole/make.py `tapped`: the thread is cosmetic), so the
pocket_width readers measure walls to the drill. The thread is cut out to d. Here every Holes cylinder whose radius is
a coarse metric tap drill's (M3 2.5, M4 3.3, M5 4.2, M6 5.0) is read as tapped and grown by P/2 to its major radius;
the minimum distance (BRepExtrema) to every other face within 3mm, through material (some solution's chord middle IN or ON the
solid, never OUT) and not a neighbour of the cylinder (no shared edge), less the growth of each tapped cylinder in the pair.
Prints each body's thinnest such wall, at the drill and at the major diameter.

Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/tap_walls.py"
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "orig"))
import numpy as np  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
from OCP.TopAbs import TopAbs_EDGE, TopAbs_IN, TopAbs_OUT  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

TAPS = {1.25: ("M3", 0.25), 1.65: ("M4", 0.35), 2.1: ("M5", 0.4), 2.5: ("M6", 0.5)}  # drill r: (size, P/2)


def tap_of(f):
    cy = M._cyl(f)
    if not cy or not cy["concave"]:
        return None
    for r, v in TAPS.items():
        if abs(cy["R"] - r) < 1e-3:
            return v
    return None


def edges(f):
    return list(L._explore(f, TopAbs_EDGE))


for b in L.load_router():
    fs = [f for f, _ in b.tags]
    hole = [b.is_hole_face(f) for f in fs]
    taps = [tap_of(f) if h else None for f, h in zip(fs, hole)]
    boxes = [L.bounds(f) for f in fs]
    clf = L.Classifier(b.shape)
    best_drill, best_major = None, None
    for i, ti in enumerate(taps):
        if ti is None:
            continue
        ei = edges(fs[i])
        for j in range(len(fs)):
            if j == i:
                continue
            gap = np.maximum(0, np.maximum(boxes[i][0] - boxes[j][1], boxes[j][0] - boxes[i][1]))
            if float(np.linalg.norm(gap)) > 3.0:
                continue
            if any(e.IsSame(g) for e in ei for g in edges(fs[j])):
                continue
            ext = BRepExtrema_DistShapeShape(fs[i], fs[j])
            if not ext.IsDone() or ext.NbSolution() == 0:
                continue
            dist = ext.Value()
            if dist < 1e-6:
                continue
            # BRepExtrema reports a degenerate minimum (parallel cylinder and plane) at the faces' boundaries, where
            # the chord's middle lies ON the surface: keep the pair when some solution's middle is not OUT
            mid, ok = None, False
            for k in range(1, ext.NbSolution() + 1):
                p, q = ext.PointOnShape1(k), ext.PointOnShape2(k)
                mid = ((p.X() + q.X()) / 2, (p.Y() + q.Y()) / 2, (p.Z() + q.Z()) / 2)
                if clf.state(mid) == TopAbs_IN or (clf.state(mid) != TopAbs_OUT and dist > 0.05):
                    ok = True
                    break
            if not ok:
                continue
            grow = ti[1] + (taps[j][1] if taps[j] else 0.0)
            major = dist - grow
            rec = (round(dist, 3), round(major, 3), ti[0], taps[j][0] if taps[j] else ("hole" if hole[j] else "face"),
                   tuple(round(x, 2) for x in mid))
            if best_drill is None or dist < best_drill[0]:
                best_drill = rec
            if best_major is None or major < best_major[1]:
                best_major = rec
    print(f"{b.name}: thinnest wall at a tap, drill {best_drill}; at the thread's major diameter {best_major}")
