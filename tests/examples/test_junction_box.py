"""The junction box example (`examples/junction_box`): it builds, the moulding lints finding only its bosses' long core
pins (the slide frees the cable entry, the lifter the catch, the stepped parting surface the hinge end's rim; the
ribs and bosses neither sink nor overreach); the fab pack writes its mould: the two halves, the slide, the lifter and
the parting surface, each a solid STEP, the pieces and the part filling the block, and `mould.md`'s travel and pins."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

BOX = Path(__file__).parents[2] / "examples" / "junction_box"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(BOX, tmp_path_factory.mktemp("j") / "junction_box", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/junction_box.py", root=root)


def test_it_builds_and_reports_only_the_long_pins(result):
    assert result.built is not None
    assert not [d for d in result.diagnostics if d.level == "error"]
    warned = [d for d in result.diagnostics if d.level == "warning"]
    # one finding per pin, each instance its own subject (findings and allows round two): the rim's two, the back's four
    assert [d.code for d in warned] == ["mould-core-pin"] * 6, [(d.code, d.message[:150]) for d in warned]
    assert sorted(d.subject for d in warned) == [("bores[0]",), ("bores[1]",), ("plugs[0]",), ("plugs[1]",),
                                                 ("plugs[2]",), ("plugs[3]",)], [d.subject for d in warned]
    for d in warned:
        deep = "14.8mm deep, 5.95 x" if ".bores[" in d.message else "25.2mm deep, 10.2 x"
        assert deep in d.message and "holes)" not in d.message, d.message
    assert [d.code for d in result.diagnostics if d.level == "info"] == ["cut-stops-at-wall"]


def test_its_actions(result):
    acts = result.built.part.actions
    assert [(a.kind, a.name) for a in acts] == [("slide", "slide"), ("lifter", "lifter"), ("lifter", "lifter")]
    assert acts[0].way == (1.0, 0.0, 0.0) and acts[1].angle == acts[2].angle == 8.0  # the catch and its root's fillet


def test_the_fab_pack_has_its_mould(root):
    from aicad.cli import main

    assert main(["export", "parts/junction_box.py", "--root", str(root), "--format", "fab", "--no-skills"]) == 0
    pack = next((root / "out").glob("**/mould.md")).parent
    names = sorted(p.name for p in (pack / "mould").glob("*.step"))
    assert names == ["P01-base-half-against.step", "P01-base-half-along.step", "P01-base-lifter-lifter.step",
                     "P01-base-parting.step", "P01-base-slide-slide.step"]
    for name in names:  # the pieces solids, the parting surface faces
        data = (pack / "mould" / name).read_text()
        assert ("MANIFOLD_SOLID_BREP" in data) == (not name.endswith("parting.step")), name
    text = (pack / "mould.md").read_text()
    filled = re.search(r"the pieces and the part fill the block: ([\d.]+) of ([\d.]+) cm3", text)
    assert filled and filled.group(1) == filled.group(2), text
    assert "shrinkage: 0.5%" in text and "stepped to 8mm" in text
    assert "push it at least 8.27mm" in text and "at least 3.35mm" in text  # the lifter's stroke, the slide's depth
    assert "4 x d 2.48mm, 25.2mm through" in text


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("junction_box/parts/junction_box.py")
