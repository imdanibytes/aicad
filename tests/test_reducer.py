"""The helical reducer example (`examples/reducer`): it builds clean, every check passing and every warning allowed
with its reason; its housing reads no casting lint; both stages are rated (pitting and root bending), every bearing
lives its 20000 hours and every key holds; the gears turn through a whole wheel turn without touching the housing.
Its build order is `aicad build --only build_order`'s (not run here: minutes)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

REDUCER = Path(__file__).parent.parent / "examples" / "reducer"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(REDUCER, tmp_path_factory.mktemp("r") / "reducer", ignore=IGNORE))
    return build_file("parts/reducer.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_its_housing_reads_no_casting_lint(result):
    assert not [d for d in result.diagnostics if d.code.startswith("cast-")]


def test_both_stages_bearings_and_keys_are_rated(result):
    names = [c.name for c in result.checks]
    assert sum("pitting" in n for n in names) == 2
    assert sum("root bending" in n for n in names) == 4
    assert sum("L10 life" in n for n in names) == 6
    assert sum(n.endswith(": pressure") for n in names) == 3


def test_the_gears_turn_clear(result):
    [turns] = [c for c in result.checks if c.name.startswith("turns")]
    assert turns.passed, turns.message


def test_its_fits_are_read_against_their_mates(result):
    """hardware-fits §1: six k6 bearing seats (interference on each rotating inner ring), six outer rings in the
    housing's H7 bores (clearance), the wheels' H7 bores on keyed k6 seats (transition), the spacers' H7 bores on g6
    runs (clearance)."""
    [fits] = [c for c in result.checks if c.name == "fits_ok"]
    assert fits.passed, fits.message
    assert "16 fits read (8 clearance, 6 interference, 2 transition)" in fits.message
    assert "mid.seat_g1 ⌀25 k6 (+0.015/+0.002) in g1.hole H7 (+0.021/0): a transition fit" in fits.message
    assert "output.spacer_run ⌀30 g6 (-0.007/-0.02) in spacer_g2.bore H7 (+0.021/0): a clearance fit" in fits.message
