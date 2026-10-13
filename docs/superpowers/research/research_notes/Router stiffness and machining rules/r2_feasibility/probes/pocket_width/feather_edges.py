"""Acute material edges ("feather edges"): every edge whose two faces meet at a material angle under 45deg, sampled at
5 points along the edge (the angle between the faces' tangent planes, measured inside the material). The 3D
double-normal wall readers miss these (a wedge has no double normal); the 2D slice reader trips on them.

Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/feather_edges.py" [router|fixtures]
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
from OCP.BRepAdaptor import BRepAdaptor_Curve  # noqa: E402
from OCP.TopAbs import TopAbs_EDGE  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

which = sys.argv[1] if len(sys.argv) > 1 else "router"
bodies = L.load_router() if which == "router" else L.load_fixtures()
for b in bodies:
    clf, efm = L.Classifier(b.shape), L.edge_face_map(b.shape)
    found = []
    for i in range(1, efm.Extent() + 1):
        e = TopoDS.Edge(efm.FindKey(i))
        adj = L.faces_of_edge(efm, e)
        if len(adj) != 2:
            continue
        c = BRepAdaptor_Curve(e)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        worst = None
        for k in range(1, 6):
            q = c.Value(u0 + (u1 - u0) * k / 6)
            p = np.array((q.X(), q.Y(), q.Z()))
            n1, n2 = M._normal_on(adj[0], p), M._normal_on(adj[1], p)
            if n1 is None or n2 is None:
                continue
            between = math.degrees(math.acos(max(-1.0, min(1.0, float(n1 @ n2)))))
            if between < 1.0:
                continue  # smooth
            convex = clf.outside(p + 0.01 * n1 - 0.01 * n2) and clf.outside(p + 0.01 * n2 - 0.01 * n1)
            material = 180.0 - between if convex else 180.0 + between
            if worst is None or material < worst[0]:
                worst = (material, p)
        if worst and worst[0] < 45.0:
            feats = [ft for f in adj for g, ft in b.tags if g.IsSame(f)]
            found.append((round(worst[0], 1), np.round(worst[1], 2), feats))
    print(f"{b.name}: {len(found)} edges under 45deg" + "".join(f"\n   {a}deg at {p} faces {ft}" for a, p, ft in found[:6]))
