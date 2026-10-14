import sys, itertools, json; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance, DEFAULT

def sweep(p=None, label="", grid=(-150, 0, 150), zs=(-40, 0, 40)):
    rows = []
    for xp, yp, zp in itertools.product(grid, grid, zs):
        C, sh = compliance(xp, yp, zp, p)
        rows.append((xp, yp, zp, np.diag(C).copy(), C))
    d = np.array([r[3] for r in rows])
    out = {}
    for k, nm in enumerate("xyz"):
        i = int(np.argmax(d[:, k])); j = int(np.argmin(d[:, k]))
        out[nm] = dict(max=float(d[i, k]), at=rows[i][:3], min=float(d[j, k]), at_min=rows[j][:3])
    print(f"--- {label}: diagonal compliance um/N (max over area, where; min)")
    for nm, v in out.items():
        print(f"  {nm}: max {v['max']:.3f} at {v['at']}   min {v['min']:.3f} at {v['at_min']}")
    return rows, out

if __name__ == "__main__":
    sweep(None, "baseline, bolted joints")
    sweep(dict(joints="rigid"), "baseline, rigid joints")
