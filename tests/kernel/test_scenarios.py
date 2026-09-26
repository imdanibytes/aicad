import pytest

from tests.kernel.scenarios import SCENARIOS, Dims

DEFAULT = Dims(w=40, d=30, h=20, r=3, t=2)


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_default_dims(name):
    SCENARIOS[name](DEFAULT)
