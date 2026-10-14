"""An independent check of the linkage, outside aicad: every bar as a capsule (centre-line segments, half width 5mm)
swept over the whole turn at 0.5 degree steps. Prints the closest approach of every pair, the layers, and the
foot's path numbers. Run: python3 analytic.py"""
import itertools
import math

import kin

R = kin.W / 2


def seg_dist(p, q, r, s):
    def pt(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        d2 = dx * dx + dy * dy
        t = 0 if d2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d2))
        return math.dist(p, (a[0] + t * dx, a[1] + t * dy))

    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    if o(p, q, r) * o(p, q, s) < 0 and o(r, s, p) * o(r, s, q) < 0:
        return 0.0
    return min(pt(p, r, s), pt(q, r, s), pt(r, p, q), pt(s, p, q))


def capsules(pts):
    return {n: [(pts[p], pts[q]) for p, q in d["edges"]] for n, d in kin.BODY_DEF.items()}


names = list(kin.BODY_DEF)
share = set()
pins = {}
for n, d in kin.BODY_DEF.items():
    for pin in d["pins"]:
        pins.setdefault(pin, []).append(n)
for bs in pins.values():
    for a, b in itertools.combinations(bs, 2):
        share.add((a, b)); share.add((b, a))
closest = {}
steps = 720
for k in range(steps):
    pts = kin.solve(2 * math.pi * k / steps)
    caps = capsules(pts)
    for a, b in itertools.combinations(names, 2):
        d = min(seg_dist(*p, *q) for p in caps[a] for q in caps[b])
        closest[(a, b)] = min(closest.get((a, b), 1e9), d)
print("closest approach of the bars over the turn (0.5 deg steps), edge to edge = centre line distance - 10mm")
for (a, b), d in sorted(closest.items(), key=lambda kv: kv[1]):
    same = kin.BODY_DEF[a]["layer"] == kin.BODY_DEF[b]["layer"]
    tag = "shares a pin" if (a, b) in share else ""
    print(f"  {a:>2}-{b:<2} layers {kin.BODY_DEF[a]['layer']}/{kin.BODY_DEF[b]['layer']}  centre lines {d:7.2f}  edges {d - 2 * R:7.2f}  {'SAME LAYER' if same else ''} {tag}")
print("same-layer pairs that do not share a pin (they must never touch):")
worst = min(d - 2 * R for (a, b), d in closest.items() if kin.BODY_DEF[a]["layer"] == kin.BODY_DEF[b]["layer"])
print(f"  tightest edge gap {worst:.2f} mm")
print("foot path:", {k: round(v, 2) for k, v in kin.foot_stats().items()})
for tol in (1.0, 2.0, 3.0, 5.0):
    st = kin.foot_stats(flat_tol=tol)
    print(f"  flat within {tol:g}mm of the lowest point: {st['flat']:.1f}mm long, {100 * st['flat_fraction']:.0f}% of the turn")
