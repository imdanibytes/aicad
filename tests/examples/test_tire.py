"""The car tire example (`examples/tire`), built at a coarse pitch (`-o tire.casing.pitch=150mm`: 13 pitches in place
of 64, the tread's features a fifth as many): every check passes but its mass (a pinned miss: about 20% heavy) and
every warning is allowed with its reason; its moulded casing reads no moulding lint but those allowed; the layers are
set into it, each its own material, and they and the casing share no volume."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

TIRE = Path(__file__).parents[2] / "examples" / "tire"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(TIRE, tmp_path_factory.mktemp("t") / "tire", ignore=IGNORE))
    return build_file("parts/tire.py", root=root, overrides={"tire.casing.pitch": "150mm"})


def test_it_builds_clean_but_for_its_mass(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    # a pinned miss (no fitting): the model weighs about 20% over Goodyear's 21lb (the findings); it stays a failed
    # check until the model's gauges are Goodyear's
    assert [c.name.split(":")[0] for c in bad] == ["it weighs Goodyear's 21lb (9.53kg) within 5%"], bad
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    # the sink lint reads the sidewall as a feature standing on the raised size code's sides (freeform round two's
    # carry-over: a misreading of raised lettering, left visible)
    assert [(d.code, d.message.split(" (")[0]) for d in loud] == [("mould-sink", "tire.casing.body.side[mirror[side]]")], \
        [(d.code, d.message[:200]) for d in loud]
    assert "standing on tire.casing.size_code.side" in loud[0].message


def test_the_casing_is_moulded_and_the_layers_are_not(result):
    parts = {n.part.path: n.part for n in result.built.children.values()}
    assert parts["tire.casing"].process == "mould"
    assert {p.process for path, p in parts.items() if path != "tire.casing"} == {"none"}
    assert {p.material for p in parts.values()} == {
        "tread_compound", "liner_compound", "polyester_ply", "steel_belt", "nylon_cap", "bead_wire", "apex_compound"}


def test_no_layer_overlaps_another_or_the_casing(result):
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]


def test_the_mass_miss_is_reported_and_the_cord_shares_pass(result):
    [weight] = [c for c in result.checks if "21lb" in c.name]
    assert "kg (+" in weight.name
    cords = [c for c in result.checks if "steel" in c.name or "other cord" in c.name]
    assert len(cords) == 2 and all(c.passed for c in cords)


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("tire/parts/tire.py")
