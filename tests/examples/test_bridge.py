"""The truss footbridge example (`examples/bridge`), built at two panels (a 6m span) to keep it quick: it builds with
every check passing and no warning; every steel tube is a listed EN 10210-2 size; the frame checks read yield,
buckling, the sag and the frequency; and the part counts follow the span (the scale example's 30m is ten panels)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

BRIDGE = Path(__file__).parents[2] / "examples" / "bridge"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(BRIDGE, tmp_path_factory.mktemp("b") / "bridge", ignore=IGNORE))
    return build_file("parts/bridge.py", root=root, overrides={"span": "6m"})


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_every_tube_is_a_listed_structural_size(result):
    stock = [d.message for d in result.diagnostics if d.code == "tube-stock"]
    # two panels: 4 chords, 8 diagonals, 3 girders, 2 struts, 2 bottom and 1 top plan braces
    assert len(stock) == 20
    assert all("EN 10210-2" in m and "not a listed size" not in m for m in stock), stock


def test_the_frame_checks_read_every_case(result):
    names = {c.name for c in result.checks if c.name.startswith("frame ")}
    for case in ("ultimate", "crowd", "dead"):
        assert f"frame {case}: tubes within yield" in names and f"frame {case}: tubes don't buckle" in names
    assert "frame crowd: deflection at (3000, 1500, 0)" in names
    assert "frame dead: first vertical frequency" in names


def test_the_parts_follow_the_span(result):
    welds = [c for c in result.checks if c.name.startswith("weld ") and c.name != "weld vents"]
    nails = [c for c in result.checks if c.name.startswith("framing nailed[")]
    assert len(welds) == 32 and len(nails) == 38 * 5


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("bridge/parts/bridge.py")
