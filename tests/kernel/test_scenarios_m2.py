"""M0 scenarios 1-6 on the faces of an extrude (spec §8.8): `end` and
`side[+u]` of a rect, `start`, `end` and `side` of a circle; at default
dims and across 20 dimension sets, with zero silent retargets."""
import random

import pytest

from tests.kernel.scenarios import Dims
from tests.kernel.scenarios_m2 import CASES, CURVED, SCENARIOS, run
from tests.kernel.test_scenarios import DEFAULT, random_dims

SWEEP_SIZE = 20
_rng = random.Random("m2a-prism")
SWEEP: list[Dims] = [random_dims(_rng) for _ in range(SWEEP_SIZE)]
ALL_CASES = [*CASES, CURVED]


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", ALL_CASES)
def test_scenario_default_dims(case, scenario):
    run(case, scenario, DEFAULT)


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", ALL_CASES)
@pytest.mark.parametrize("i", range(SWEEP_SIZE))
def test_scenario_sweep(case, scenario, i):
    run(case, scenario, SWEEP[i])
