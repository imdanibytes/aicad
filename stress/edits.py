"""Random edits of one part against the truth. Each design is the same five features with other sizes, so pockets run
out through walls, bosses hang over edges and holes start on faces that are half gone. Its volume is counted from the
features' own inequalities at two million points: a face that a name found in the wrong place shows as a wrong volume.

    python stress/edits.py [--count 60] [--seed 1]"""
import argparse
import random
import time
from collections import Counter

import numpy as np

from aicad import Box, Extrude, Part, Sketch, build, mm
from aicad.kernel.measure_expr import measure


def draw(rng):
    u = rng.uniform
    return dict(L=u(30, 60), W=u(20, 40), H=u(10, 30), px=u(-25, 25), py=u(-15, 15), a=u(8, 40), b=u(8, 30),
                d=u(2, 32), bx=u(-12, 12), by=u(-10, 10), r=u(2, 9), h=u(1, 25), rh=u(1, 6), dh=u(1, 40),
                s=u(3, 20), ds=u(2, 50))


class Block(Part):
    v: dict = None

    def build(self):
        v = {k: x * mm for k, x in self.v.items()}
        self.body = Box(v["L"], v["W"], v["H"])
        self.pocket = Extrude(Sketch.rect(v["a"], v["b"]).on(self.body.top, offset=(v["px"], v["py"])), v["d"], cut=True)
        self.boss = Extrude(Sketch.circle(v["r"]).on(self.pocket.end, offset=(v["bx"], v["by"])), v["h"])
        self.hole = Extrude(Sketch.circle(v["rh"]).on(self.boss.end), v["dh"], cut=True)
        self.side = Extrude(Sketch.rect(v["s"], v["s"]).on(self.body.right), v["ds"], cut=True)


def truth(v, points, rng):
    lo = np.array([-40, -40, -1.0])
    hi = np.array([40, 40, 60.0])
    lo[:2] = -max(v["L"], v["W"]) / 2 - 30
    hi[:2] = -lo[:2]
    x, y, z = (lo + (hi - lo) * rng.random((points, 3))).T
    inside = (abs(x) < v["L"] / 2) & (abs(y) < v["W"] / 2) & (z > 0) & (z < v["H"])
    inside &= ~((abs(x - v["px"]) < v["a"] / 2) & (abs(y - v["py"]) < v["b"] / 2) & (z > v["H"] - v["d"]))
    floor, cx, cy = v["H"] - v["d"], v["px"] + v["bx"], v["py"] + v["by"]
    away = np.hypot(x - cx, y - cy)
    inside |= (away < v["r"]) & (z > floor) & (z < floor + v["h"])
    top = floor + v["h"]
    inside &= ~((away < v["rh"]) & (z < top) & (z > top - v["dh"]))
    inside &= ~((abs(y) < v["s"] / 2) & (abs(z - v["H"] / 2) < v["s"] / 2) & (x > v["L"] / 2 - v["ds"]) & (x < v["L"] / 2))
    box = float(np.prod(hi - lo))
    share = inside.mean()
    return share * box, box * (share * (1 - share) / points) ** 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--points", type=int, default=2_000_000)
    a = ap.parse_args()
    rng, sample, said, start = random.Random(a.seed), np.random.default_rng(a.seed), Counter(), time.time()
    for i in range(a.count):
        v = draw(rng)
        result = build(type("Block", (Block,), {"v": v})(), level="fast")
        codes = sorted({d.code for d in result.diagnostics if d.level == "error"})
        if codes:
            said["refused: " + ", ".join(codes)] += 1
            continue
        got = measure(result, "block.volume")["value"]["value"]
        want, sigma = truth(v, a.points, sample)
        right = abs(got - want) < 5 * sigma
        said["right" if right else "WRONG"] += 1
        if not right:
            print(f"WRONG {i}: volume {got:.0f}, by its inequalities {want:.0f} +- {sigma:.0f}:",
                  {k: round(x, 2) for k, x in v.items()}, flush=True)
    print(dict(said), f"{time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
