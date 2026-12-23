"""Random pairs of tilted bodies: does `no_interference` agree with counted points on whether they overlap?

    python stress/clashes.py [--count 100] [--seed 1]"""
import argparse
import random
from collections import Counter

import numpy as np

from aicad import Assembly, Box, Cylinder, Datum, Part, build, mm, no_interference


class Brick(Part):
    size = (10, 10, 10)

    def build(self):
        self.body = Box(*(x * mm for x in self.size))


class Rod(Part):
    size = (5, 20)

    def build(self):
        self.body = Cylinder(self.size[0] * mm, self.size[1] * mm)


class Pair(Assembly):
    a = b = at = normal = None

    def build(self):
        self.one = self.a()
        self.seat = Datum.frame(at=tuple(x * mm for x in self.at), normal=self.normal)
        self.two = self.b().on(self.seat)

    def checks(self):
        yield no_interference(self.one, self.two)


def body(rng):
    if rng.random() < 0.5:
        return type("Brick", (Brick,), {"size": tuple(rng.uniform(5, 40) for _ in range(3))})
    return type("Rod", (Rod,), {"size": (rng.uniform(2, 15), rng.uniform(5, 50))})


def inside(kind, p):
    x, y, z = p.T
    if issubclass(kind, Brick):
        a, b, c = kind.size
        return (abs(x) < a / 2) & (abs(y) < b / 2) & (z > 0) & (z < c)
    r, h = kind.size
    return (np.hypot(x, y) < r) & (z > 0) & (z < h)


def corner(kind):
    a = kind.size
    return (a[0] / 2, a[1] / 2, a[2]) if issubclass(kind, Brick) else (a[0], a[0], a[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng, sample, said = random.Random(a.seed), np.random.default_rng(a.seed), Counter()
    for i in range(a.count):
        one, two = body(rng), body(rng)
        at = tuple(rng.uniform(-30, 30) for _ in range(3))
        n = np.array([rng.gauss(0, 1) for _ in range(3)])
        n = tuple(float(x) for x in n / np.linalg.norm(n))
        pair = type("Pair", (Pair,), dict(a=one, b=two, at=at, normal=n))()
        result = build(pair, level="fast")
        x, y, z = corner(two)
        local = (sample.random((400_000, 3)) * 2 - 1) * (x, y, z / 2) + (0, 0, z / 2)
        u, v, w = axes(n)
        world = np.array(at) + local @ np.array([u, v, w])
        both = inside(two, local) & inside(one, world)
        volume = both.mean() * 8 * x * y * z / 2
        ok = result.ok
        want = not both.any()
        key = "agree" if ok == want else f"DISAGREE ok={ok}"
        said[key] += 1
        if ok != want:
            print(i, key, f"counted overlap {volume:.2f}mm3", [d.message[:160] for d in result.diagnostics][:2], one.size, two.size, flush=True)
    print(dict(said))


def axes(n):
    """u, v, n of `Datum.frame(normal=n)` by the rule in `aicad help frames`: v is +z laid on the plane, u = v x n."""
    n = np.array(n)
    v = np.array([0, 0, 1]) - n[2] * n
    v /= np.linalg.norm(v)
    return np.cross(v, n), v, n


if __name__ == "__main__":
    main()
