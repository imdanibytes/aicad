"""Cross-check free hot gaps on a fork against every temperature and material corner."""

from itertools import product
from math import dist, isclose
from random import Random

from aicad.kits.growth.growth_model import Expansion, GrowthPart, hot_gap


def main(seed=34812, cases=128):
    rng = Random(seed)

    def point():
        return tuple(rng.uniform(-500, 500) for _ in range(3))

    for case in range(cases):
        # Both arms share one material coefficient. Their base expands independently.
        left, right, p, q = (point() for _ in range(4))
        tree = {"base": GrowthPart(None, point()), "a": GrowthPart("base", left),
                "b": GrowthPart("base", right)}
        base = Expansion("steel", (12e-6, 10e-6, 14e-6))
        arm = Expansion("aluminium", (23e-6, 21e-6, 25e-6))
        materials = {"base": base, "a": arm, "b": arm}
        temps = {k: rng.uniform(-20, 200) for k in tree}
        bands = {k: (t - 15, t + 15) for k, t in temps.items()}
        cold = dist(p, q)
        normal = [(y - x) / cold for x, y in zip(p, q)]

        def gap(t0, ta, tb, steel, aluminium):
            # A common anchor translation cancels. Only the base span and two arms remain.
            return sum(n * ((r - l) * (1 + steel * (t0 - 20))
                            + (y - r) * (1 + aluminium * (tb - 20))
                            - (x - l) * (1 + aluminium * (ta - 20)))
                       for n, l, r, x, y in zip(normal, left, right, p, q))

        corners = [gap(*v) for v in product(*bands.values(), base.across[1:], arm.across[1:])]
        expected = gap(*temps.values(), base.across[0], arm.across[0]), min(corners), max(corners)
        for ends in [("a", p, "b", q), ("b", q, "a", p)]:
            actual = hot_gap(tree, materials, temps, bands, 20, *ends, cold)
            assert all(isclose(a, b, abs_tol=1e-9) for a, b in zip(actual, expected, strict=True)), (
                seed, case, ends, actual, expected)


if __name__ == "__main__":
    main()
