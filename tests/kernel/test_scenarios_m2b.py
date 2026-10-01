"""M0 scenarios 1-6 on the faces the M2b spike's cores make (spec §8.8):
a tapered prism's `end`, `side[+u]` and (a circle's) conical `side`; a 90deg
revolve's `start`, its planar `side[0]` and its cylindrical `side[1]`; a
rect -> rect loft's `end` and `side[+u]`; a split piece and a drafted
face. At default dims and across dimension sets (20 for the loft's side,
the cone and the cylinder, 5 for the others; 20 for all under the `fuzz`
profile), with zero silent retargets."""
import random

import pytest
from hypothesis import settings

from tests.kernel.scenarios import Dims
from tests.kernel.scenarios_m2b import ALL_CASES, SCENARIOS, SWEEPS, run
from tests.kernel.test_scenarios import DEFAULT, random_dims

SWEEP_SIZE = 20
_rng = random.Random("m2b-spike")
SWEEP: list[Dims] = [random_dims(_rng) for _ in range(SWEEP_SIZE)]
# the `fuzz` Hypothesis profile runs every case through all 20 sets
FULL = settings.default.max_examples >= 1000
CASES_BY_SET = [(case, i) for case in ALL_CASES for i in range(SWEEP_SIZE if FULL else SWEEPS[case])]


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", ALL_CASES)
def test_scenario_default_dims(case, scenario):
    run(case, scenario, DEFAULT)


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize(("case", "i"), CASES_BY_SET)
def test_scenario_sweep(case, scenario, i):
    run(case, scenario, SWEEP[i])
