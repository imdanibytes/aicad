"""Check which way a tyre mould opens at known sector and side-plate points."""

from math import cos, dist, radians, sin
from random import Random

from aicad import deg, mm
from aicad.kits.mould import Mould


def main(seed=922, cases=256):
    rng = Random(seed)
    for i in range(cases):
        sign = rng.choice((-1, 1))
        count = rng.randint(2, 360)
        start = rng.uniform(-720, 720)
        split = rng.uniform(5, 400)
        sector = rng.randrange(count)
        mould = Mould.segmented(axis="+z" if sign > 0 else "-z", split=split * mm,
                                segments=count, start=start * deg)
        # Sample strictly inside this sector to avoid boundary tie breaking.
        theta = radians(sign * (start + (sector + rng.uniform(.01, .99)) * 360 / count))
        mid = radians(sign * (start + (sector + .5) * 360 / count))
        normal = (0, 0, rng.choice((-1, 1)))
        context = (seed, i, sign, count, start, split, sector, theta, normal)
        for radius, expected in ((split + 1, (cos(mid), sin(mid), 0)), (split - 1, normal)):
            p = (radius * cos(theta), radius * sin(theta), rng.uniform(-100, 100))
            directions, _ = mould.piece(p, normal)
            assert len(directions) == 1 and dist(directions[0], expected) < 1e-10, (
                context, p, expected, directions)


if __name__ == "__main__":
    main()
