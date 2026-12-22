"""The standing floor fan example (`examples/floor_fan`): a 16-inch (Ø392mm) oscillating pedestal fan mixing
moulded ABS, cast grey iron, CNC 6061 aluminium, steel tubing, and bought-in motors, bearings, and feet.

The main fan builds once as its golden builds it (`tests/examples/golden.py`, `build`): every check passes with no
unallowed warnings or errors, all three motions (`oscillate`, `fan_unit`, `rotor`) sweep clear, and its envelope,
mass, tip stability, oscillation sweep, and rotor balance match. The unweighted all-ABS stand variant builds clean
and weighs substantially less than the cast-iron-ballasted stand."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.measure_expr import measure
from tests.examples.golden import EXAMPLES, IGNORE, build, golden_test

TARGET = "floor_fan/parts/fan.py"

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    return build(TARGET, tmp_path_factory.mktemp("ff"))


def test_it_builds_clean(result):
    assert result.built is not None, "\n".join(
        f"{d.path} {d.code}: {d.message}" for d in result.diagnostics if d.level == "error"
    )
    assert result.ok
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [(c.name, c.message) for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    unused = [d for d in result.diagnostics if d.code == "unused-allow"]
    assert not unused, [d.message for d in unused]


def test_its_envelope_mass_and_stability(result):
    box = measure(result, "bbox(fan)")
    assert "error" not in box, box
    size = [q["value"] for q in box["value"]["size"]]
    assert size == pytest.approx([436.0, 410.0, 1296.0], abs=1.0), size

    mass = measure(result, "mass(fan)")
    assert "error" not in mass, mass
    assert mass["value"]["unit"] == "g", mass
    assert mass["value"]["value"] == pytest.approx(11415.2, abs=50.0), mass

    by_prefix = [
        "IEC 60335-2-80 10deg tip stability margin",
        "oscillation sweep >= 78deg",
        "transmission(oscillate)",
        "feet_ok",
        "rotor centre of mass within 0.1mm",
    ]
    for prefix in by_prefix:
        hits = [c for c in result.checks if c.name.startswith(prefix)]
        assert hits, f"missing check starting with {prefix!r}"
        assert all(c.passed for c in hits), [(c.name, c.message) for c in hits]


def test_all_three_motions_sweep_clear(result):
    for prefix in ("turns(oscillate)", "turns(fan_unit)", "turns(rotor)"):
        hits = [c for c in result.checks if c.name.startswith(prefix)]
        assert len(hits) == 1, (prefix, [c.name for c in result.checks if c.name.startswith("turns(")])
        sweep = hits[0]
        assert sweep.passed, sweep.message
        match = re.search(r"closest .+?, (?:at least )?([0-9.]+)mm", sweep.message)
        assert match is not None, sweep.message
        assert float(match.group(1)) > 0, sweep.message


def test_unweighted_stand_variant_builds_and_weighs_less(tmp_path):
    root = Path(shutil.copytree(EXAMPLES / "floor_fan", tmp_path / "floor_fan", ignore=IGNORE))
    variant = build_file("variants/stand_unweighted.py", root=root)
    assert variant.built is not None
    assert variant.ok
    bad = [c for c in variant.checks if not c.passed]
    assert not bad, [(c.name, c.message) for c in bad]
    loud = [d for d in variant.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]

    mass = measure(variant, "mass(unweighted_stand)")
    assert "error" not in mass, mass
    assert mass["value"]["unit"] == "g", mass
    assert mass["value"]["value"] < 3500.0, mass


test_unchanged = golden_test(TARGET, built="result")
