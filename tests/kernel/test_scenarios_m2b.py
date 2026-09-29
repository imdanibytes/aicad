"""M0 scenarios 1-6 on the faces the M2b spike's cores make (spec §8.8):
a tapered prism's `end`, `side[+u]` and (a circle's) conical `side`; a 90deg
revolve's `start`, its planar `side[0]` and its cylindrical `side[1]`; a
rect -> rect loft's `end` and `side[+u]`; a split piece and a drafted
face. At default dims and across 20 dimension sets, with zero silent
retargets."""
import random

import pytest

from tests.kernel.scenarios import Dims
from tests.kernel.scenarios_m2b import ALL_CASES, SCENARIOS, run
from tests.kernel.test_scenarios import DEFAULT, random_dims

SWEEP_SIZE = 20
_rng = random.Random("m2b-spike")
SWEEP: list[Dims] = [random_dims(_rng) for _ in range(SWEEP_SIZE)]


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", ALL_CASES)
def test_scenario_default_dims(case, scenario):
    run(case, scenario, DEFAULT)


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", ALL_CASES)
@pytest.mark.parametrize("i", range(SWEEP_SIZE))
def test_scenario_sweep(case, scenario, i):
    run(case, scenario, SWEEP[i])
