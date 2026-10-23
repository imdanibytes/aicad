"""R3 feasibility, item A (3): how much FE a rule that skips exact classes would leave on the router's loops: a
section that is one rectangle (4 vertices) or a circle/annulus is skipped (its class J is exact to Roark's 0.2%);
the rest solved. Also distinct up to a mirror. Run: uv run --with sectionproperties python tools/quiet.py "<this>" """
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapely  # noqa: E402
from shapely import affinity, wkb  # noqa: E402

rows = pickle.load(open(os.path.join(HERE, "router_sections.pkl"), "rb"))
fe = {}
for part, kind, j, f, f2, n in pickle.load(open(os.path.join(HERE, "a_router.pkl"), "rb")):
    fe.setdefault(part, []).append(f)


def norm(p):
    c = p.centroid
    return shapely.set_precision(affinity.translate(p, -c.x, -c.y), 1e-3).normalize()


seen, mirrored, rect, rest = set(), set(), 0, []
for r in rows:
    p = wkb.loads(r["wkb"])
    k = norm(p).wkb
    if k in seen:
        continue
    seen.add(k)
    m = {norm(affinity.scale(p, xf, yf, origin="centroid")).wkb for xf, yf in ((-1, 1), (1, -1), (-1, -1))}
    if m & mirrored:
        continue
    mirrored.add(k)
    simple = len(p.interiors) == 0 and len(shapely.get_coordinates(p.exterior)) == 5
    if simple:
        rect += 1
    else:
        rest.append(p)
print(f"distinct {len(seen)}; up to a mirror {len(mirrored)}; of those plain rectangles {rect}, others {len(rest)}")
