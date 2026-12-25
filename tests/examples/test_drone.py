"""The four-rotor drone (`examples/drone`): the golden of the whole (`tests/examples/golden.py`), and that it builds clean
with every kit's checks in it. `test_drone_parts.py` has its other targets."""
import shutil

import pytest

from tests.examples.golden import build, golden_test

# its battery, capacitor and motors are a circuit ngspice solves: a merge's quick runner has none, a full one does
pytestmark = [pytest.mark.slow, pytest.mark.skipif(shutil.which("ngspice") is None, reason="needs ngspice")]


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    return build("drone/parts/drone.py", tmp_path_factory.mktemp("drone"))


def test_it_builds_clean(result):
    assert result.ok, [(d.path, d.code, d.message) for d in result.diagnostics if d.level == "error"]
    assert not [(c.name, c.message) for c in result.checks if not c.passed]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning", "unused-allow") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message) for d in loud]


@pytest.mark.parametrize("prefix, least", [("weighs", 1), ("propeller.flies_ok", 4), ("propeller.blades_ok", 4), ("turns(", 4),
                                           ("cables_ok", 1), ("build_order", 1), ("reach", 1)])
def test_it_checks_the_whole(result, prefix, least):
    assert sum(c.name.startswith(prefix) for c in result.checks) >= least, [c.name for c in result.checks]


test_unchanged = golden_test("drone/parts/drone.py", built="result")
