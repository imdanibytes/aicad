"""The freeform mouse example (`examples/mouse`): it builds clean, every check passing and no warning; its mouldings
read no moulding lint; the top shell is the smooth offset (OCCT-160), its rim on the floor; its size is the one the
docstring gives (118 x 63 x 39mm); its ends are G1, their curvature jumping as a rolling-ball fillet's does."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from aicad.kernel.measure_expr import measure

MOUSE = Path(__file__).parent.parent / "examples" / "mouse"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(MOUSE, tmp_path_factory.mktemp("m") / "mouse", ignore=IGNORE))
    return build_file("parts/mouse.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning")]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 9  # hardware spec §5: the bosses' pilot wall, the floor under the screw heads


def test_its_mouldings_read_no_moulding_lint_and_the_shell_says_how_it_was_built(result):
    assert not [d for d in result.diagnostics if d.code.startswith("mould-") and d.code != "mould-boss-sink"]
    [sink] = [d for d in result.diagnostics if d.code == "mould-boss-sink"]  # a note: the bosses may sink the top
    assert sink.level == "info" and "1.8mm wall" in sink.message
    [note] = [d for d in result.diagnostics if d.code == "shell-smooth-offset"]
    assert "1.8mm" in note.message


def test_the_shell_is_the_size_given_and_its_rim_sits_on_the_floor(result):
    shell = result.built.children["shell"]
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shell.local_body.shape, box, False, False)
    x0, y0, z0 = box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()
    x1, y1, z1 = box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()
    assert z0 == pytest.approx(0.0, abs=1e-3)  # the smooth offset's rim cut to the floor's plane
    assert x1 == pytest.approx(118.0, abs=0.5)  # the tail's foot (the nose's foot is cut away under the buttons)
    assert y1 - y0 == pytest.approx(63.0, abs=0.5)
    assert z1 == pytest.approx(39.0, abs=0.5)


def test_the_posts_sit_over_the_plungers(result):
    gaps = [c for c in result.checks if c.name.startswith("gap(")]
    assert len(gaps) == 2 and all("0.3mm" in c.message for c in gaps)


def test_the_ends_are_g1_not_g2(result):
    for end in ("nose", "tail"):
        out = measure(result, f"continuity(shell.body.side[top], shell.{end}.faces)")["value"]
        assert out["level"] == "G1"
        assert 0.15 < out["jump"]["value"] < 0.25  # about 1/r of the 6mm and 5mm rounds, on a curved top


def test_the_base_is_screwed_to_the_shells_bosses(result):
    """Hardware spec §5: two PT K25 screws up through the base's counterbores into pilots in the shell's bosses,
    sized by EJOT's ABS row; the fab pack finds and sizes them (PT K25x7: a 1.2mm floor and 5.8mm engaged)."""
    from aicad.kernel.fab_bom import bom_rows

    walls = [c for c in result.checks if "pilot wall" in c.name or "under seat" in c.name]
    assert len(walls) == 2 and all(c.passed for c in walls), [c.message for c in walls]
    rows, _ = bom_rows(result, result.profile)
    [screws] = [r for r in rows if r.designation.startswith("PT K25")]
    assert screws.designation == "PT K25x7 (EJOT WN 1452 pan head)" and screws.qty == 2
    assert "grip 1.2 + engagement 5.8" in screws.source
