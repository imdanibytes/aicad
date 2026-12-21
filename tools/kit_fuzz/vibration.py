"""Check first-mode bounds against synthetic directional frequencies."""

from random import Random

from aicad.kits import vibration


def main(seed=3389, cases=256):
    rng = Random(seed)
    for i in range(cases):
        rows = []
        exact = []
        for j in range(rng.randint(1, 12)):
            hz = 10 ** rng.uniform(-3, 5)
            exact.append(hz)
            low, high = hz * rng.uniform(.25, .99), hz * rng.uniform(1.01, 2)
            rows.append((str(j), "home", "lumped", low, rng.uniform(low, high), high, "", ""))
        ctx = (seed, i, rows)
        result = vibration.lowest(rows)
        best, lo, hi = result
        assert lo <= min(exact) <= hi, ctx
        assert lo <= best[4] <= hi and all(best[4] <= r[4] for r in rows), ctx
        assert vibration.lowest(reversed(rows)) == result, ctx
        unknown = ("x", "home", "unknown", None, None, None, "no data", "")
        zero = ("y", "home", "zero", 0., 0., 0., "", "")
        rows.insert(rng.randrange(len(rows) + 1), unknown)
        assert isinstance(vibration.lowest(rows), str), ctx
        rows.insert(rng.randrange(len(rows) + 1), zero)
        assert vibration.lowest(rows) == (zero, 0., 0.), ctx


if __name__ == "__main__":
    main()
