"""Measure explicit reveal faces across both edges of a product's tolerance band."""

from random import Random

from aicad import Assembly, Box, Part, build, mm
from aicad.kits import brand


class Panel(Part):
    colour = "#abc"

    def build(self):
        self.body = Box(10*mm, 3*mm, 15*mm)
        self.port("east", self.body.right)
        self.port("west", self.body.left)


def main(seed=3701, cases=15):
    rng = Random(seed)
    for i in range(cases):
        nominal = rng.uniform(2, 8)
        tolerance = rng.uniform(0.1, 1)
        offset = (-1, 1, -1.01, 1.01, 0)[i % 5]
        start = rng.uniform(-50, 50)
        gap = nominal + offset * tolerance
        style = brand.Brand("Test", palette={"panel": "#AABBCC"}, reveal=(nominal*mm, tolerance*mm))

        class Pair(Assembly):
            def build(self):
                self.a = Panel().at(start*mm, 0*mm)
                self.b = Panel().at((start + 10 + gap)*mm, 0*mm)

            def checks(self):
                faces = brand.reveal(self.a.east, self.b.west)
                yield brand.style_ok(self, style, reveals=[faces])

        result = build(Pair())
        ctx = (seed, i, nominal, tolerance, offset, str(result))
        assert result.ok == (abs(offset) <= 1), ctx
        if not result.ok:
            assert "reveal" in str(result), ctx


if __name__ == "__main__":
    main()
