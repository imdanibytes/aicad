"""Turning stock for eccentric cylinders must be independent of azimuth."""

from math import hypot
from random import Random

from aicad import Cylinder, Length, Part, build, mm


class Shaft(Part):
    process = "turn"
    radius: Length = 10 * mm
    x: Length = 0 * mm
    y: Length = 0 * mm

    def build(self):
        self.body = Cylinder(self.radius, 20 * mm).at(self.x, self.y)


def main(seed=1563, cases=24):
    rng = Random(seed)
    failures = []
    for i in range(cases):
        r, x, y = (rng.randint(2, 20) for _ in range(3))
        if i == 0:
            r, x, y = 10, 15, 20
        offset = hypot(x, y)
        readings = []
        for u, v in [(offset, 0), (x, y)]:
            result = build(Shaft(radius=r * mm, x=u * mm, y=v * mm))
            assert result.ok, (seed, i, r, u, v, str(result))
            stock, = [d for d in result.diagnostics if d.code == "turn-stock"]
            readings.append((stock.measured, stock.expected))
        if readings[0] != readings[1]:
            failures.append((seed, i, r, x, y, 2 * (r + offset), readings))
    assert not failures, f"{len(failures)}/{cases} stock mismatches, first {failures[0]}"


if __name__ == "__main__":
    main()
