"""The freeform mouse example (`examples/mouse`): it builds, every check passing, its only warnings the moulding lints'
true findings (the solid posts' sink, the wheel's straight axle pin); the top shell is the smooth offset (OCCT-160), its rim on the floor; its size is the one the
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
    assert {d.code for d in loud} == {"mould-sink", "mould-core-pin"}, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 7


def test_its_mouldings_read_only_the_posts_sink_and_the_axle_pin_and_the_shell_says_how_it_was_built(result):
    found = sorted((d.code, d.message.split(":")[0]) for d in result.diagnostics if d.code.startswith("mould-"))
    assert found == [("mould-core-pin", "mouse.wheel.axle.wall"), ("mould-sink", "mouse.shell.post_l.side"),
                     ("mould-sink", "mouse.shell.post_r.side")], found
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
