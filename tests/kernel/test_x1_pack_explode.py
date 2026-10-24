"""X1 final review: the fab pack's `explode-iso.png` is numbered as its `build-order.md` (one run across the plans,
sub-assemblies first, the same `exploded.number_steps`), each step headed by its BOM id where the `.md` heads it, every
step number a legend line; and what the picture leaves in place or draws through another part is said in the pack's
README, not dropped."""
import re
from dataclasses import replace

import pytest

from aicad import build
from aicad.kernel import fab_export
from aicad.kernel.export import export
from tests.kernel.test_x1_render_explode import Rig


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    """The Rig's pack (three plans: left, right, rig) and the exploded view it drew."""
    r = build(Rig(), deferred=True)
    seen = []
    real = fab_export._exploded_view

    def keep(*a, **k):
        seen.append(real(*a, **k))
        return seen[-1]

    out = tmp_path_factory.mktemp("rig")
    mp = pytest.MonkeyPatch()
    mp.setattr(fab_export, "_exploded_view", keep)
    try:
        export(r, "fab", out_dir=out)
    finally:
        mp.undo()
    [fab] = list(out.rglob("build-order.md"))
    return r, fab.parent, seen[0]


def test_the_pictures_numbers_and_ids_are_the_build_orders(pack):
    _, fab, view = pack
    steps = re.findall(r"^(\d+)\. (\S+(?: \S+)?) \(", (fab / "build-order.md").read_text(), re.MULTILINE)
    assert [n for n, _ in steps] == [str(i) for i in range(1, 9)]
    lines = {line.split("  ", 1)[0]: line for line in view.legend}
    assert sorted(lines, key=int) == [n for n, _ in steps]  # every step number has a line
    for n, head in steps:
        if re.match(r"[A-Z]\d\d ", head):  # the .md heads it with its BOM id: so does the legend
            bom_id, part = head.split(" ")
            assert re.match(rf"{n}  {bom_id} \w+\.{part}[ (]", lines[n]), (head, lines[n])
    assert lines["4"] == "4  B01 right.base  stays (base)"
    assert lines["2"] == "2  B02 left.bracket  off along +z, 10mm"
    assert {m.number for m in view.markers} <= {n for n, _ in steps}


def test_the_readme_says_what_the_picture_left_in_place_or_drew_through(pack, tmp_path, monkeypatch):
    r, _, view = pack
    said = replace(view, not_exploded=(("rig.left.lid", "no way off"),),
                   overlaps=(("rig.left.lid", "rig.right.base"),),
                   overlaps_unchecked=(("rig.left.top", "rig.right.lid"),))
    monkeypatch.setattr(fab_export, "_exploded_view", lambda *a, **k: said)
    export(r, "fab", out_dir=tmp_path)
    [readme] = list(tmp_path.rglob("README.md"))
    text = readme.read_text()
    assert ("`explode-iso.png` is drawn with these said rather than hidden:\n- not exploded: left.lid (no way off)\n"
            "- overlaps in the exploded view: left.lid / right.base\n"
            "- overlap not checked: left.top / right.lid") in text


def test_a_clean_picture_adds_no_readme_section(pack):
    _, fab, view = pack
    assert not view.not_exploded and not view.overlaps
    assert "drawn with these said" not in (fab / "README.md").read_text()
