import json, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
L = json.load(open(sys.argv[1])); fig, ax = plt.subplots(figsize=(7,7))
for l in L:
    xs, ys = zip(*(l["pts"] + l["pts"][:1])); ax.plot(xs, ys, 'k-' if l["outer"] else 'r-', lw=0.8)
ax.set_aspect('equal'); ax.grid(True, lw=0.3); ax.minorticks_on(); ax.grid(True, which='minor', lw=0.1)
plt.savefig(sys.argv[2], dpi=110, bbox_inches='tight')
