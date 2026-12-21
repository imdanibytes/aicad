"""Cross-check fluid line inverses, parallel bores and pressure units."""

from math import isclose, pi
from random import Random

from aicad import mm
from aicad.kits import fluid


def main(seed=947, cases=64):
    rng = Random(seed)
    for i in range(cases):
        d = rng.uniform(2, 25) * mm
        length = rng.uniform(1, 200) * mm
        n = rng.randint(1, 12)
        # Exercise both sides of the Darcy friction transition in water.
        re = rng.choice([1999, 2000, 2001, 3999, 4000, 4001, 10 ** rng.uniform(1, 5)])
        flow = (re * pi * d.value * n / 4 / fluid.lpm.value) * fluid.lpm
        ctx = (seed, i, d, length, n, flow)
        ports = fluid.Line(fluid.holes(n, d, length))
        single = fluid.Line(fluid.holes(1, d, length))
        assert isclose(ports.drop(flow).value, single.drop(flow / n).value), ctx
        line = ports + fluid.Line(fluid.pipe(d, length), fluid.orifice(d))
        dp = line.drop(flow)
        assert isclose(line.flow_at(dp).value, flow.value), ctx
        assert isclose(sum(row[1] for row in line.rows(flow)), dp / fluid.bar), ctx
        area = (pi / 4) * d * d
        assert isclose(fluid.orifice_drop(flow, area).value, fluid.Line(fluid.orifice(d)).drop(flow).value), ctx


if __name__ == "__main__":
    main()
