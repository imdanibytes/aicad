import sys, json, time; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from solve import polygon, props
O = "/tmp/claude-0/r3-research/out/"
names = ["fc_item2020", "item-P8-40x40-familyfit", "fc_misumi3030", "HFS5-2020", "HFS5-2040", "HFS5-2080", "HFS5-4040", "HFS6-3030", "HFS6-3060"]
res = {}
for n in names:
    poly = polygon(json.load(open(O + n + ".json"))).simplify(0.002)
    rr = []
    for mesh in (0.4, 0.1):
        t = time.time(); r = props(poly, mesh); r["mesh"] = mesh; r["s"] = round(time.time() - t, 1); rr.append(r)
    res[n] = rr
    a, b = rr
    print(f"{n:26s} A {b['A']:.1f}  Ix {max(b['Ix'],b['Iy']):.0f} Iy {min(b['Ix'],b['Iy']):.0f}  J {b['J']:.0f} (coarse {a['J']:.0f})  Cw {b['Cw']:.4g} (coarse {a['Cw']:.4g})  nodes {b['n']} {b['s']}s", flush=True)
json.dump(res, open(O + "results.json", "w"), indent=1)
