"""The helical reducer example (`examples/reducer`): it builds clean, every check passing and every warning allowed
with its reason; its housing reads no casting lint; both stages are rated (pitting and root bending), every bearing
lives its 20000 hours, every shaft holds (DIN 743, its slope and deflection: read from the model) and every key
holds; the gears turn through a whole wheel turn without touching the housing.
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


def test_each_shaft_is_read_from_the_model_and_holds(result):
    """Loads from the model (plan rev 2 item 6): each shaft's DIN 743 strength, slope, deflection and twist, its
    gears and bearings read from their placements (the notes say what was read)."""
    by = {c.name: c for c in result.checks}
    for shaft in ("input", "intermediate", "output"):
        for check in ("fatigue (DIN 743)", "static strength (DIN 743)", "slope at the bearings",
                      "deflection at the gears", "twist"):
            assert by[f"{shaft}: {check}"].passed, by[f"{shaft}: {check}"].message
        assert "read from the model" in by[f"{shaft}: fatigue (DIN 743)"].message


def test_the_gears_turn_clear(result):
    [turns] = [c for c in result.checks if c.name.startswith("turns")]
    assert turns.passed, turns.message


def test_its_gears_are_cut_as_gears(result):
    """Plan rev 2 item 10: the wheels and the pinion shafts are `gear` parts: their teeth read as hobbed, no shoulder
    in a hob's way, the wheels' keyways broachable, and `turn-off-axis` left with the shafts' milled keyseats alone."""
    teeth = {d.path.rsplit(".", 1)[-1]: d.message for d in result.diagnostics if d.code == "gear-teeth"}
    assert set(teeth) == {"input", "mid", "g1", "g2"}, teeth
    assert "hobbed, m1.5, 19 teeth, 15deg right-hand helix" in teeth["input"], teeth["input"]
    assert "hobbed, m2, 67 teeth, 15deg right-hand helix" in teeth["g2"], teeth["g2"]
    assert not [d for d in result.diagnostics if d.code in ("gear-runout", "gear-keyway")]
    off = [d for d in result.diagnostics if d.code == "turn-off-axis" and d.path.rsplit(".", 1)[-1] in teeth]
    assert {d.path.rsplit(".", 1)[-1] for d in off} == {"input", "mid"}, [d.message[:80] for d in off]
    assert all(".key." in d.message.split(":")[0] and d.suppressed_reason for d in off), [d.message[:80] for d in off]
