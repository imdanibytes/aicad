"""R3 feasibility, item A (2), (3): the slices the router's two tip_ok loops read (router_probe.py's
router_sections.pkl): how many, how many distinct geometries (a polygon moved to its centroid, its points to 1µm,
normalised), and each distinct one solved by sectionproperties at a mesh of area/400 (and area/200), against today's
J per part.

Run: uv run --with sectionproperties python tools/quiet.py "<this dir>/a_router.py" """
import os
import pickle
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import shapely  # noqa: E402
from shapely import affinity, wkb  # noqa: E402

from occ_poly import warping  # noqa: E402


def key(poly):
    c = poly.centroid
    p = affinity.translate(poly, -c.x, -c.y)
    p = shapely.set_precision(p, 1e-3).normalize()
    return p.wkb


def main():
    rows = pickle.load(open(os.path.join(HERE, "router_sections.pkl"), "rb"))
    print(f"slices read on the loops (both checks, every station): {len(rows)}")
    bad = [r for r in rows if isinstance(r["wkb"], str)]
    if bad:
        print(f"  {len(bad)} not converted: {bad[0]['wkb']}")
    rows = [r for r in rows if not isinstance(r["wkb"], str)]
    groups = defaultdict(list)
    for r in rows:
        r["poly"] = wkb.loads(r["wkb"])
        groups[key(r["poly"])].append(r)
    parts = defaultdict(lambda: [0, set()])
    for k, g in groups.items():
        for r in g:
            parts[r["part"]][0] += 1
            parts[r["part"]][1].add(k)
    print(f"distinct geometries: {len(groups)} (over {len(parts)} parts)")
    total, total200, out = 0.0, 0.0, []
    for k, g in sorted(groups.items(), key=lambda kv: kv[1][0]["part"]):
        r = g[0]
        try:
            fe = warping(r["poly"], r["poly"].area / 400)
            fe2 = warping(r["poly"], r["poly"].area / 200)
        except Exception as err:  # noqa: BLE001
            print(f"  {r['part']}: FE failed {err!r}")
            continue
        total += fe["time"]
        total200 += fe2["time"]
        out.append((r, fe, fe2, len(g)))
    print(f"FE time over the distinct geometries: {total:.1f}s at area/400, {total200:.1f}s at area/200")
    print("\nper part: slices, distinct, kind(s), today J / FE J (range over its distinct sections), FE s")
    byp = defaultdict(list)
    for r, fe, fe2, n in out:
        byp[r["part"]].append((r, fe, fe2, n))
    for part in sorted(byp):
        items = byp[part]
        ratios = [r["j"] / fe["j"] for r, fe, _, _ in items]
        kinds = sorted({r["kind"] for r, _, _, _ in items})
        conv = max(abs(fe2["j"] / fe["j"] - 1) for _, fe, fe2, _ in items)
        print(f"  {part:28s} {parts[part][0]:4d} {len(items):4d}  {','.join(kinds):14s} "
              f"{min(ratios):.3f}–{max(ratios):.3f}  {sum(fe['time'] for _, fe, _, _ in items):6.2f}s  "
              f"(area/200 vs /400 ≤ {conv:.2%}; area {items[0][0]['area']:.0f}mm², "
              f"C_w/J ≤ {max(fe['cw'] / fe['j'] for _, fe, _, _ in items):.3g}mm²)")
    pickle.dump([(r["part"], r["kind"], r["j"], fe, fe2, n) for r, fe, fe2, n in out],
                open(os.path.join(HERE, "a_router.pkl"), "wb"))


if __name__ == "__main__":
    t = time.perf_counter()
    main()
    print(f"wall {time.perf_counter() - t:.1f}s")
