"""Compare butted tube solids to cylindrical and conical bore volumes."""
from math import isclose, pi
from random import Random

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import Assembly, build, mm
from aicad.kits import weld


def main(seed=1563, cases=24):
    rng = Random(seed)
    for i in range(cases):
        radius = rng.choice((12.7, 15.875, 19.05))
        length = rng.randint(300, 600)
        taper = rng.randint(15, 50)
        start = 0 if i % 3 == 0 else rng.randint(20, 75)
        end = 0 if i % 3 == 1 else rng.randint(20, 75)
        middle = rng.uniform(0.5, 0.7)
        wall = rng.uniform(0.8, 1.2)
        case = (seed, i, radius, length, taper, start, end, middle, wall)

        class Frame(Assembly):
            def build(self):
                butt = weld.Butt(middle * mm, length=(start * mm, end * mm), taper=taper * mm)
                self.stay = weld.tube(
                    (0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, length * mm),
                    od=2 * radius * mm, wall=wall * mm, butt=butt,
                )

        result = build(Frame())
        assert result.ok, (case, str(result))
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.children["stay"].body.shape, props)

        # Each thickened end adds one tapered transition to the bore.
        count = int(start > 0) + int(end > 0)
        a, b = radius - wall, radius - middle
        bore = (start + end) * a**2 + (length - start - end - count * taper) * b**2
        bore += count * taper * (a**2 + a * b + b**2) / 3
        expected = pi * (radius**2 * length - bore)
        assert isclose(props.Mass(), expected, rel_tol=1e-8), (case, props.Mass(), expected)


if __name__ == "__main__":
    main()
