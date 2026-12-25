"""The breathing-air cylinder example (`examples/copv`): it builds clean, every check passing; it bursts in its hoop
plies above 900 bar, its liner is left in compression by the autofrettage and outlives 10,000 fills to the test
pressure; its capacity, diameter and mass are the maker's; its wound parts are cut nowhere across their fibres."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

COPV = Path(__file__).parents[2] / "examples" / "copv"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")



@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(COPV, tmp_path_factory.mktemp("c") / "copv", ignore=IGNORE))
    return build_file("parts/copv.py", root=root)


def _named(result, name):
    [check] = [c for c in result.checks if c.name == name]
    return check


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 17


def test_its_strength(result):
    assert _named(result, "cylinder: burst").measured == "1034bar"
    assert "the hoop plies break first" in _named(result, "cylinder: burst").message
    assert _named(result, "cylinder: fibre stress ratio").measured == "2.91"
    assert _named(result, "cylinder: liner at zero").measured.startswith("222MPa (hoop -")  # in compression, under 0.95 yield
    assert "cycles to 450bar" in _named(result, "cylinder: liner fatigue").measured


def test_against_the_makers_figures(result):
    assert _named(result, "capacity").measured == "6.833L"
    assert _named(result, "diameter").measured == "Ø157.8mm"
    assert _named(result, "mass").measured == "3.64kg"


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("copv/parts/copv.py")
