"""Which bars may share a layer? Outside aicad (it only checks a layering you give it): bars that share a pin or
come within 2mm of each other (edge to edge) at any crank angle must be in different layers. Brute-force the
smallest number of layers, then the fewest skipped layers at any pin, and compare with kin.BODY_DEF.
Run: python3 layering.py"""
import itertools
import math

import kin
from analytic import capsules, seg_dist  # noqa: F401  (analytic prints its table on import)

names = list(kin.BODY_DEF)
pins = {}
for n, d in kin.BODY_DEF.items():
    for pin in d["pins"]:
        pins.setdefault(pin, []).append(n)
conflict = set()
for bs in pins.values():
    conflict |= {frozenset(p) for p in itertools.combinations(bs, 2)}
closest = {}
for k in range(360):
    caps = capsules(kin.solve(math.radians(k)))
    for a, b in itertools.combinations(names, 2):
        closest[(a, b)] = min(closest.get((a, b), 1e9), min(seg_dist(*p, *q) for p in caps[a] for q in caps[b]))
conflict |= {frozenset(ab) for ab, d in closest.items() if d < kin.W + 2.0}
best = None
for n_layers in range(2, 8):
    for ass in itertools.product(range(n_layers), repeat=len(names)):
        layer = dict(zip(names, ass))
        if any(len({layer[x] for x in c}) < 2 for c in conflict):
            continue
        skipped = sum(max(layer[b] for b in bs) - min(layer[b] for b in bs) + 1 - len(bs) for bs in pins.values())
        if best is None or (skipped, ass) < best[0]:
            best = ((skipped, ass), layer)
    if best:
        break
print("conflicting pairs:", sorted(tuple(sorted(c)) for c in conflict))
print("fewest layers", n_layers, "layers skipped at pins", best[0][0], "->", best[1])
print("kin.BODY_DEF has", {n: d["layer"] for n, d in kin.BODY_DEF.items()})
