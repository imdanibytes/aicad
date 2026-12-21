"""Check sand-cast wall thresholds and draft exemptions under axis permutations."""

from random import Random

from aicad import Box, Part, build, mm


def _cast(dims, pull, finish):
    class Casting(Part):
        process = "cast"
        pull_direction = tuple(pull)

        def build(self):
            self.block = Box(*(d * mm for d in dims))
            b = self.block
            pairs = [(b.left, b.right), (b.front, b.back), (b.top, b.bottom)]
            if finish:
                for j, pair in enumerate(pairs):
                    if not pull[j]:
                        self.machined(*pair)

    return build(Casting())


def main(seed=7149, cases=24):
    rng = Random(seed)
    for i in range(cases):
        width = rng.choice([3.99, 4, 4.01, rng.uniform(1, 8)])
        dims = [width, rng.uniform(12, 45), rng.uniform(12, 45)]
        rng.shuffle(dims)
        axis = rng.randrange(3)
        pull = [0, 0, 0]
        pull[axis] = rng.choice([-1, 1])

        for finish in (False, True):
            result = _cast(dims, pull, finish)
            ctx = (seed, i, dims, pull, finish, str(result))
            assert result.ok, ctx
            codes = {d.code for d in result.diagnostics}
            assert ("cast-draft" in codes) == (not finish), ctx
            assert "cast-undercut" not in codes, ctx
            if not finish:
                assert ("cast-thin-wall" in codes) == (width < 4), ctx


if __name__ == "__main__":
    main()
