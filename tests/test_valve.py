"""The hose pressure regulator example (`examples/valve`): it builds clean, every check passing; its chambers join the
inlet to the outlet through the piston, sealed, the spring chamber vented, and the piston on its seat parts them; its
wetted walls hold 15 bar; the three glands, the spring, the bonnet's thread and the regulation pass. Without the
head's O-ring the outlet leaks into the vented spring chamber."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

VALVE = Path(__file__).parent.parent / "examples" / "valve"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(VALVE, tmp_path_factory.mktemp("v") / "valve", ignore=IGNORE))
    return build_file("parts/valve.py", root=root)


def _named(result, name):
    [check] = [c for c in result.checks if c.name == name]
    return check


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 31


def test_its_chambers(result):
    open_ = _named(result, "passages(inlet, outlet)").message
    assert "inlet and outlet: " in open_ and "vent regulator.bonnet.vent reaches the outside air" in open_
    assert "wetting body, washer, seat, pad, guide, bonnet, piston, head_ring, rod_ring" in open_
    shut = _named(result, "passages(inlet, outlet) shut").message
    assert "outlet: " in shut and "; inlet: " in shut and "(moved: piston by (0, 0, -1.5)mm" in shut


def test_its_walls_hold_15_bar(result):
    walls = _named(result, "walls at 15bar").message
    for part in ("body", "guide", "bonnet", "piston"):
        assert f"{part} " in walls
    assert "a clamped plate 28.0mm across" in walls  # the bonnet's top wall over the outlet chamber


def test_its_regulation(result):
    assert _named(result, "set point at 3bar").measured == "1.69bar"
    assert _named(result, "set point at 8bar").measured == "1.99bar"
    assert _named(result, "dead band").measured == "±0.21bar"
