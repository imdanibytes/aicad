"""Check the default laser's minimum diameter and reject blind pockets."""

from random import Random

from aicad import Box, Holes, Part, build, mm


def main(seed=6307, cases=36):
    rng = Random(seed)
    for i in range(cases):
        t = rng.randint(1, 120) / 10
        diameter = max(0.2, t) + rng.choice([-0.05, 0, 0.05])
        blind = i % 3 == 0
        x = rng.randint(-10, 10)
        ctx = (seed, i, t, diameter, blind, x)

        class Plate(Part):
            process = "cut"

            def build(self):
                self.body = Box(50 * mm, 40 * mm, t * mm)
                self.bore = Holes(diameter * mm, depth=t * mm / 2 if blind else None,
                                  at=[(x * mm, 0 * mm)]).through(self.body.top)

        result = build(Plate())
        codes = {d.code for d in result.diagnostics}
        assert result.ok == (not blind), (ctx, str(result))
        assert ("cut-profile" in codes) == blind, (ctx, codes)
        if not blind:
            assert "cut-stock" in codes, (ctx, codes)
            assert ("cut-small-hole" in codes) == (diameter < max(0.2, t)), (ctx, codes)


if __name__ == "__main__":
    main()
