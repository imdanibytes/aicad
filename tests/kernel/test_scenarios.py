import random

import pytest

from tests.kernel.scenarios import SCENARIOS, Dims

DEFAULT = Dims(w=40, d=30, h=20, r=3, t=2)
SWEEP_SIZE = 20


def random_dims(rng: random.Random) -> Dims:
    w, d, h = (rng.uniform(8, 60) for _ in range(3))
    smallest = min(w, d, h)
    return Dims(w, d, h, r=rng.uniform(0.5, smallest / 4), t=rng.uniform(0.5, smallest / 6))


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_default_dims(name):
    SCENARIOS[name](DEFAULT)


@pytest.mark.parametrize("name", SCENARIOS)
@pytest.mark.parametrize("seed", range(SWEEP_SIZE))
def test_scenario_sweep(name, seed):
    SCENARIOS[name](random_dims(random.Random(f"{name}-{seed}")))
