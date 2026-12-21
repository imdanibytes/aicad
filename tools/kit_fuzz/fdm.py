"""Check inferred split extents of rotated and translated print templates."""

from math import cos, isclose, radians, sin
from random import Random

from aicad import Box, Cylinder, Part, deg, mm
from aicad.kits import fdm


def main(seed=8412, cases=80):
    rng = Random(seed)
    for i in range(cases):
        x, y, z = (rng.uniform(-30, 30) for _ in range(3))
        a, b, h = (rng.uniform(1, 50) for _ in range(3))
        angle = rng.choice([0, 90, 45, rng.uniform(-360, 360)])
        disk = i % 2 == 1

        class Template(Part):
            def build(self):
                solid = Cylinder(a*mm, h*mm) if disk else Box(2*a*mm, 2*b*mm, h*mm)
                self.body = solid.at(x*mm, y*mm, z*mm, turn=angle*deg)

        c, s = abs(cos(radians(angle))), abs(sin(radians(angle)))
        # A cylinder's projection stays circular at every turn.
        dx, dy = (a, a) if disk else (a*c + b*s, a*s + b*c)
        expected = (x-dx, y-dy, z), (x+dx, y+dy, z+h)
        actual = fdm.plate_extent(Template())
        assert all(isclose(v, w, abs_tol=1e-8)
                   for p, q in zip(actual, expected, strict=True)
                   for v, w in zip(p, q, strict=True)), (seed, i, disk, angle, actual, expected)


if __name__ == "__main__":
    main()
