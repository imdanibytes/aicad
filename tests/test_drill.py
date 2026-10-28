"""The drill housing example (`examples/drill`): it builds, its two halves not interfering; the rims are G2 (their
curvature continuous: `continuity` reads no jump); the bosses meet the wall's inside; the letters stand and sink
0.4mm; the moulding lints report what is true of the model (undrafted letters, OCCT-200; sharp feet; solid bosses'
sink, and their walls' sink risk, a note; long, straight core pins) and nothing else; the fab pack finds the five PT
K30 screws (hardware spec §5); its size is the docstring's (129 x 46 x 177mm, the logo 0.4mm proud)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.fab_bom import bom_rows
from aicad.kernel.faces import extent_along
from aicad.kernel.measure_expr import measure

DRILL = Path(__file__).parent.parent / "examples" / "drill"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(DRILL, tmp_path_factory.mktemp("d") / "drill", ignore=IGNORE))
    return build_file("parts/drill.py", root=root)


def test_it_builds_its_halves_apart(result):
    assert result.built is not None
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert all(c.passed for c in result.checks) and len(result.checks) == 2
    assert any("pilot wall" in c.name for c in result.checks)  # the right half's bosses round their PT K30 pilots


def test_the_lints_report_the_letters_the_sharp_feet_the_bosses_and_the_pins_only(result):
    warned = [d for d in result.diagnostics if d.level == "warning"]
    assert {d.code for d in warned} == {"mould-draft", "mould-inside-corner", "mould-sink", "mould-core-pin"}
    sinks = [d for d in warned if d.code == "mould-sink"]
    assert len(sinks) == 1 and ".boss[" in sinks[0].message and "10mm thick" in sinks[0].message  # solid below the pilots
    pins = {d.path: d.message for d in warned if d.code == "mould-core-pin"}
    assert set(pins) == {"drill.right", "drill.left"}
    assert ".pilots[" in pins["drill.right"] and "12mm deep, 5 x" in pins["drill.right"]
    assert ".clear[" in pins["drill.left"] and "straight" in pins["drill.left"]
    drafts = [d for d in warned if d.code == "mould-draft"]
    assert len(drafts) == 2  # the letters' sides, one finding a half (OCCT-200)
    for d in drafts:
        assert (".logo.side" in d.message or ".rating.side" in d.message) and "Plastic Injection Molding" in d.message
    # the bosses' 3.3mm walls round their pilots are over 60% of the 2mm wall: a note, not a warning
    [sink] = [d for d in result.diagnostics if d.code == "mould-boss-sink"]
    assert sink.level == "info" and "5 of its 5 bosses" in sink.message and "3.33mm" in sink.message


def test_the_fab_pack_finds_the_five_screws(result):
    rows, _ = bom_rows(result, result.profile)
    [screws] = [r for r in rows if r.designation.startswith("PT K30")]
    # a 3mm counterbore floor, then 6mm engaged at least (EJOT, ABS): 9mm, so PT's 10mm length
    assert screws.designation == "PT K30x10 (EJOT WN 1452 pan head)" and screws.qty == 5
    assert "grip 3 + engagement 7" in screws.source


def test_its_rims_are_g2(result):
    for half in ("right", "left"):
        out = measure(result, f"continuity({half}.body.end, {half}.round.faces)")["value"]
        assert out["level"] == "G2", out


def test_its_size(result):
    right, left = (result.built.children[h].local_body.shape for h in ("right", "left"))
    for shape in (right, left):
        assert extent_along(shape, (0, 0, 0), (1, 0, 0)) == pytest.approx((22.72, 151.19), abs=0.05)  # the outline's fillets
        assert extent_along(shape, (0, 0, 0), (0, 0, 1)) == pytest.approx((0.0, 177.39), abs=0.05)
    assert extent_along(right, (0, 0, 0), (0, 1, 0)) == pytest.approx((0.0, 23.4), abs=0.01)  # "AICAD" 0.4mm proud
    assert extent_along(left, (0, 0, 0), (0, -1, 0)) == pytest.approx((0.0, 23.0), abs=0.01)
