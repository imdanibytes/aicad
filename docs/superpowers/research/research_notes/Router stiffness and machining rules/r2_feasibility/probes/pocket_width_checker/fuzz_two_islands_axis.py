"""Checker sweep: the investigator's width readers on a family its sweep lacks, two round islands in one pocket (a neck
between two CONVEX walls), seed 20261013. A 120 x 120 x 15 plate, a 100 x 100 pocket 6 deep; island radii r1, r2 in
[1.5, 10], the neck gap g in [1, 8], the pair's line at x or y (axis-aligned: the common CAD case), centred or at a whole-mm centre (every
island-to-wall gap > 20 > g). Truth: w = g (the double normal along the line of centres).

Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width_checker/fuzz_two_islands.py"
"""
import json
import math
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "orig"))

from aicad import Box, Cylinder, Extrude, Part, Sketch, mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, area, centroid, faces_of  # noqa: E402

import lib_pw as L  # noqa: E402
import run_pw as R  # noqa: E402

SEED = 20261013
N = 16


def make(p):
    class Two(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.plate = Box(120 * mm, 120 * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(100 * mm, 100 * mm).on(self.plate.top), 6 * mm, cut=True)
            self.a = Cylinder(p["r1"] * mm, 6 * mm).at(p["x1"] * mm, p["y1"] * mm, 9 * mm)
            self.b = Cylinder(p["r2"] * mm, 6 * mm).at(p["x2"] * mm, p["y2"] * mm, 9 * mm)
    return Two()


def main():
    rng = random.Random(SEED)
    rows = []
    tally = {"c2": [0, 0, 0], "b": [0, 0, 0], "min(b,c2)": [0, 0, 0]}  # correct, wrong, none
    for i in range(N):
        r1, r2, g = rng.uniform(1.5, 10), rng.uniform(1.5, 10), rng.uniform(1, 8)
        ang = (0.0, math.pi / 2)[i % 2]
        cx, cy = (0.0, 0.0) if i < 8 else (round(rng.uniform(-5, 5)), round(rng.uniform(-5, 5)))
        dist = r1 + r2 + g
        x1, y1 = cx - dist / 2 * math.cos(ang), cy - dist / 2 * math.sin(ang)
        x2, y2 = cx + dist / 2 * math.cos(ang), cy + dist / 2 * math.sin(ang)
        p = dict(r1=round(r1, 3), r2=round(r2, 3), g=round(g, 3), ang=round(math.degrees(ang), 2),
                 x1=round(x1, 4), y1=round(y1, 4), x2=round(x2, 4), y2=round(y2, 4))
        truth = math.hypot(p["x2"] - p["x1"], p["y2"] - p["y1"]) - p["r1"] - p["r2"]
        built = evaluate(make(p))
        shape = built.local_body.shape
        table = built.local_body.table.faces
        faces = [{"centroid": list(centroid(f)), "area": area(f),
                  "features": sorted({type(t.feature).__name__ for t in table.get(FaceKey(f), ())})}
                 for f in faces_of(shape)]
        body = L.Body(f"two{i}", shape, L.tagged_faces(shape, faces), None)
        t0 = time.time()
        pk = [q for q in R.pockets_of(body, True) if abs(q["floor"] - 9) < 1e-3 and q["d"][2] > 0.5]
        q = pk[0] if pk else {}
        vals = {"c2": q.get("w_c2"), "b": q.get("w_b")}
        vals["min(b,c2)"] = min([v for v in vals.values() if v is not None], default=None)
        for k, v in vals.items():
            if v is None:
                tally[k][2] += 1
            elif abs(v - truth) <= max(0.05, 0.01 * truth):
                tally[k][0] += 1
            else:
                tally[k][1] += 1
        row = dict(i=i, p=p, truth=round(truth, 4), **{k: (None if v is None else round(v, 4)) for k, v in vals.items()},
                   t=round(time.time() - t0, 2))
        rows.append(row)
        print(json.dumps(row), flush=True)
    for k, (c, w, n) in tally.items():
        print(f"{k}: {c} correct, {w} wrong, {n} none of {N}")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/fuzz_two_islands_axis.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
