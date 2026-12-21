"""Follow per-cable temperatures, missing readings and I²R through the electrics solvers."""

from math import isclose
from random import Random
from types import SimpleNamespace

from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.plugin import FacetValue
from aicad.kits.electrics_facets import CircuitCurrent, ElectricLosses, HotResistance


def main(seed=3817, cases=128):
    rng = Random(seed)
    for i in range(cases):
        cables = [CableKey(f"loom.wire[{j}]") for j in range(4)]
        parts = [PartKey(k.path) for k in cables]
        amps = [rng.uniform(0, 15) for _ in cables]
        ohms = [rng.uniform(0.001, 1) for _ in cables]
        t = rng.uniform(-20, 100)
        temperature = FacetValue({cables[0]: t}, "sensor", bands={cables[0]: (t - 5, t + 5)})
        data = {
            "leaf": parts, "losses": {}, "rule_losses": {}, "stated_heat": {},
            "cable_current": {k: (None if j == 2 else amps[j], "meter") for j, k in enumerate(cables)},
            "cable_resistance": {k: (None if j == 3 else ohms[j], "spec") for j, k in enumerate(cables)},
        }
        facets = {"temperature": temperature}
        view = SimpleNamespace(attribute=data.__getitem__, read=facets.__getitem__, has=cables.__contains__)
        facets.update(CircuitCurrent().solve(view))
        facets.update(HotResistance().solve(view))
        heat = ElectricLosses().solve(view)["heat"]
        ctx = (seed, i, amps, ohms, t)
        assert set(heat.missing) == set(parts[2:]) and set(heat.values) == set(parts[:2]), ctx
        # The second cable has no sensor and must retain its 20°C reference value.
        for j, temp in enumerate((t, 20)):
            watts = amps[j] ** 2 * ohms[j] * (1 + 0.00393 * (temp - 20))
            assert isclose(heat.values[parts[j]], watts), ctx
        lo, hi = facets["resistance"].bands[cables[0]]
        assert isclose(hi - lo, 10 * 0.00393 * ohms[0]), ctx


if __name__ == "__main__":
    main()
