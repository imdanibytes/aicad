"""The welded bicycle example (`examples/bike`): it builds with every check passing and no warning; every tube is a
listed 4130 size but the bottom bracket shell; the tires clear the stays and the crown by 4mm or more; and the fab
pack's welds: a cut list row per tube, a template per coped end, a weld schedule row per weld, each template's 0deg
line and depth as `kernel.welds` reads them."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

BIKE = Path(__file__).parents[2] / "examples" / "bike"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(BIKE, tmp_path_factory.mktemp("b") / "bike", ignore=IGNORE))
    return build_file("parts/bike.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    welds = [c for c in result.checks if c.name.startswith("weld ") and c.name != "weld vents"]
    assert len(welds) == 18 and not [c for c in result.checks if c.warns]


def test_every_tube_is_a_listed_size_but_the_shell(result):
    stock = {d.path.rsplit(".", 1)[1]: d.message for d in result.diagnostics if d.code == "tube-stock"}
    assert len(stock) == 12
    assert [k for k, m in stock.items() if "not a listed size" in m] == ["shell"]


def test_the_tires_clear_the_frame_and_fork(result):
    for c in (c for c in result.checks if c.name.startswith("apart(")):
        assert float(c.measured.value) >= 4, c.message


def test_the_welds_pack(result, tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.weld.kernel.fab_welds import write_welds
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    files, text, gaps = write_welds(result.built, bom_build(result, profile), tmp_path, profile)
    rows = [line for line in text.split("## Cut list")[1].split("##")[0].splitlines() if line.startswith("| P")]
    assert len(rows) == 12, text
    coped = sum(line.count("coped onto") for line in rows)
    assert len(files) == coped == 9  # one per coped end: the seat tube's, the top and down tubes' both, 4 stays'
    schedule = text.split("## Weld schedule")[1].split("##")[0]
    assert len([line for line in schedule.splitlines() if line.startswith("| ") and "---" not in line]) - 1 == 19
    assert [g.where for g in gaps] == ["frame.shell"]
    svg = (tmp_path / files[0]).read_text()
    assert re.search(r'width="[\d.]+mm"', svg) and "0deg" in svg and "10mm" in svg


def test_the_frame_holds_the_iso_4210_6_loads(result):
    """The bike's finding 4: weld.frame_checks under the pedalling test (each pedal in turn) and the saddle load:
    every tube under 4130's yield, the pedalling's stress range under the weld's FAT 71 at 100,000 cycles (the seat
    and down tubes' 1.2mm butts, read at their welded ends; at 0.9mm on a 1-1/4in down tube it read 259MPa of 193),
    and the bottom bracket's sideways stiffness."""
    found = {c.name: c for c in result.checks if c.name.startswith("frame ") and "mass" not in c.name}
    assert sorted(found) == sorted([
        "frame pedal left: tubes within yield", "frame pedal right: tubes within yield",
        "frame saddle: tubes within yield", "frame fatigue pedal left to pedal right, 100,000 cycles",
        "frame fatigue 0 to saddle, 50,000 cycles", "frame pedal right: stiffness at (0, 0, 0)"]), sorted(found)
    assert all(c.passed for c in found.values()), [c.message for c in found.values() if not c.passed]
    pedalling = found["frame fatigue pedal left to pedal right, 100,000 cycles"]
    assert 150 < float(pedalling.measured.value) < 193 and pedalling.expected == "<= 193MPa (the weld)"
    assert "(welded end)" in pedalling.message, pedalling.message
    for name in ("frame pedal left: tubes within yield", "frame pedal right: tubes within yield"):
        assert float(found[name].measured.value) < 440 and "down" in found[name].message
    assert found["frame pedal right: stiffness at (0, 0, 0)"].expected == "information"


def test_the_main_triangle_is_butted_and_its_beads_weigh_in(result):
    """Plan rev 2 item 10: the top, seat and down tubes are double-butted; each cope's bead is a body of the frame
    (ten: the down tube's end meets the shell and the seat tube), in its mass, and the blades' bend is read on a
    bender."""
    stock = {d.path.rsplit(".", 1)[1]: d.message for d in result.diagnostics if d.code == "tube-stock"}
    assert [k for k, m in stock.items() if "double-butted" in m] == ["seat", "top", "down"]
    frame = result.built.children["frame"]
    beads = [k for k, c in frame.children.items() if type(c.part).__name__ == "Bead"]
    assert len(beads) == 10, beads
    bends = [d for d in result.diagnostics if d.code == "tube-bend"]
    assert len(bends) == 2 and all(d.level == "info" and "no mandrel" in d.message for d in bends)
    [m] = [c for c in result.checks if c.name.startswith("frame mass")]
    assert m.passed and 2200 < m.measured.value < 2400, m.message


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("bike/parts/bike.py")
