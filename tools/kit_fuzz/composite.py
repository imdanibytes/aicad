"""Check cavity volume changes and the winding angle along sampled domes."""

from math import isclose, pi, sin
from random import Random

from aicad import mm
from aicad.kits import composite


def main(seed=634, cases=80):
    rng = Random(seed)
    for i in range(cases):
        radius = rng.uniform(45, 180)
        opening = rng.uniform(0.15, 0.4) * radius
        depth = rng.uniform(0.6, 1.2) * radius
        wall = rng.uniform(1, 4)
        length, extra = rng.uniform(0, 500), rng.uniform(5, 200)
        ctx = (seed, i, radius, opening, depth, wall, length, extra)
        dome = composite.Dome.ellipse(radius * mm, depth * mm, opening * mm)
        liner = composite.Liner(composite.AL6061_T6, wall * mm)
        plies = composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm)
        short, long = [composite.Vessel(dome, size * mm, liner=liner, helical=plies)
                       for size in (length, length + extra)]
        # The unchanged ends cancel, leaving only the extra cylindrical bore.
        delta = long.capacity() - short.capacity()
        assert isclose(delta, pi * (radius - wall)**2 * extra), (ctx, delta)
        r = rng.uniform(opening, radius)
        assert isclose(r * sin(short.angle(r)), opening), (ctx, r)


if __name__ == "__main__":
    main()
