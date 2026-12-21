"""Check flat pattern stock use and rotation symmetry of double-fold hems."""

from math import isclose
from random import Random

from aicad import build, mm
from aicad.kits import sewn


def main(seed=568, cases=12):
    rng = Random(seed)
    for i in range(cases):
        hem = rng.randint(4, 20)
        long = rng.randint(80, 650)
        short = rng.choice([hem, 2 * hem, 2 * hem - 1]) if i % 2 else rng.randint(2 * hem + 1, long)
        ctx = (seed, i, short, long, hem)
        for length, width in [(short, long), (long, short)]:
            panel = sewn.panel(length * mm, width * mm, hem=hem * mm)
            result = build(panel)
            # All four edges fold inward by the same amount, regardless of grain.
            assert result.ok == (short > 2 * hem), (ctx, length, width, str(result))
            if result.ok:
                pattern = sewn.pattern(panel)
                assert isclose(pattern["area"], (length + 4 * hem) * (width + 4 * hem)), ctx
                for roll in [short, short + 4 * hem, long + 4 * hem]:
                    options = [a for a, b in [(length, width), (width, length)] if b + 4 * hem <= roll]
                    expected = min(options) + 4 * hem if options else None
                    assert sewn.roll_length(pattern["cut"], roll) == expected, (ctx, roll)


if __name__ == "__main__":
    main()
