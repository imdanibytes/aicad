"""The drone's targets beside the whole (`examples/drone`): its propellers alone, one arm's strength and the heat of
hovering, each one's golden (`tests/examples/golden.py`)."""
import pytest

from tests.examples.golden import golden_test

pytestmark = pytest.mark.slow

test_unchanged = golden_test("drone/parts/arm.py", "drone/parts/hover.py", "drone/parts/rotors.py")
