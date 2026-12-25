"""The probe's plotter (E1 Task 7, spec §9.2): holds on its X belt loop fails "folds", naming the base's tiles and
its seam; with the X rods bearing on both towers (and the motor bridge on foot blocks, not tabs) it passes. The
fixture is the G2b after-probe's model with one class flag (`tests/fixtures/plotter_probe`)."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _holds(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


@pytest.fixture(scope="module")
def as_built():
    return _holds("HoldsX")


def test_the_probes_base_folds_under_its_x_belt(as_built):
    c = as_built
    fix, _, rest = c.message.partition("; ")  # probe FINDINGS quick fix 4: its fix first
    assert not c.passed and fix.startswith("fix: ") and rest.startswith("folds under xbelt's tension"), c.message
    assert "tile_c" in c.message and "the joint tile_c–arm_r (3 M3)" in c.message
    assert "a lap: the couple across this seam" in c.message  # the half-lap seams, judged
    assert "bends across its layers" in c.message  # the motor bridge's 6mm tabs
    assert c.measured.value > 50  # the wraps close tens of mm in linear theory: far outside it


def test_with_the_rods_bearing_on_both_towers_it_holds():
    c = _holds("HoldsStrut")
    assert c.passed and c.warns == "printed-near-heat", c.message
    assert "xbelt's tension closes its wraps" in c.message and c.measured.value < 0.5


def _figure(c, name):
    [value] = [i.value.value for i in c.inputs if i.name == name]
    return value


def test_the_probes_figures_are_the_research_hand_table(as_built):
    """The research's hand table for the probe's base (e1-shared.md, "The probe's frame, by hand"): the base moment
    12.1 N·m (89N x 136mm) carried at each seam in both bounds; with the joints pinned the seam's couple that moment
    over the lever from its shoulder's bearing edge to the screws' plane (one ply, 5mm: the research's mid-planes, 5mm
    apart, for equal plies), 2.4kN, 807N a screw. The rigid closing is the research's plate-only 54mm plus the give at the seams and the bridge's feet:
    about twice it, in linear theory far outside small deflection either way."""
    c = as_built
    for seam in ("tile_c–arm_l (3 M3)", "tile_c–arm_r (3 M3)"):
        for bound in ("rigid", "pinned"):
            assert _figure(c, f"{seam} seam moment (xbelt's tension, {bound})") == pytest.approx(12.1, rel=0.03)
        assert _figure(c, f"{seam} seam couple (xbelt's tension, pinned)") == pytest.approx(2400, rel=0.15)
        assert _figure(c, f"{seam} seam screw (xbelt's tension, pinned)") == pytest.approx(807, rel=0.15)
    assert 54 < c.measured.value < 2.5 * 54
    # arm_r's 12.3MPa (fuzz B2: 12.1MPa at 116mm before its belt wrap's load node at 66mm was read; it was skipped as
    # the load's Saint-Venant zone) rises three times at the insert holes its belt mount screws into, 5mm into the 10mm slab: a
    # hole open at one side of the slab was not read as one before #317
    assert "arm_r at 66mm along it: 36.9MPa (Kt 3 at a hole" in c.message and "x3.14" in c.message
    assert "xbridge–arm_l (2 M3 at x -247mm)" in c.message and "xbridge–arm_l (2 M3 at x -189mm)" in c.message


def test_the_seams_lever_is_its_moment_over_its_couple(as_built):
    # the message's lever is the one the figures make (E1 Fix C1: it printed the plies' mid-planes, 4.82mm, beside a
    # couple 12.1N·m / 2.34kN = 5.19mm makes)
    c = as_built
    seam = "tile_c–arm_r (3 M3)"
    lever = 1000 * _figure(c, f"{seam} seam moment (xbelt's tension, pinned)") / _figure(
        c, f"{seam} seam couple (xbelt's tension, pinned)")
    assert f"the seam carrying 12.1N·m over a lever of {lever:.3g}mm (its shoulder bearing at its edge" in c.message
    assert "mid-planes" not in c.message


def test_the_bridges_tabs_bend_as_the_research_reads_them(as_built):
    # the research: the uplift alone on a 12mm cantilever, 8-29MPa (201N x 12mm on 14 x 6mm is 28.7MPa). The tab
    # bends on its foot's net pull: the moment about its root here presses its own tip down (the uplift stands behind
    # its screws), which unloads the root, so no prying is added (E1 Fix C1: it counted the prying twice, 62.7MPa
    # pinned and 129MPa rigid; the final fixes pry a tab only where the moment lifts its side); pinned, the foot bears
    # on its screws' line, where statics needs it
    c = as_built
    tab = "xbridge–arm_l (2 M3 at x -247mm) tab (xbelt's tension, {})"
    assert _figure(c, tab.format("pinned")) == pytest.approx(28.8, rel=0.03)
    assert _figure(c, tab.format("rigid")) == pytest.approx(14.2, rel=0.03)
