"""M2d Task 1, perception of cuts (spec §4.3, §6): `aicad measure` of a
cut's faces (`box.side.cut_by[block]`), its removed volume
(`box.c1.removed`) and its box (`bbox(box.c1)`); `inspect` shows each cut
and each tool; the tree's `cuts`, `cut_by`, `kind: tool` and `approach`;
an unknown key is `unknown-path` listing the keys."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.cli import main
from aicad.paths import UnknownPathError, resolve

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2d_cut"
SCENE_FILE = SCENE / "parts" / "box.py"


def line(marker: str) -> str:
    for number, text in enumerate(SCENE_FILE.read_text().splitlines(), start=1):
        if marker in text:
            return number
    raise LookupError(marker)


@pytest.fixture
def scene(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(SCENE, tmp_path / "scene"))
    monkeypatch.chdir(root)
    return root


@pytest.fixture(scope="module")
def result():
    out = build_file("parts/box.py:Box", root=SCENE)
    assert out.ok, str(out)
    return out


def run(capsys, *args: str) -> str:
    code = main(list(args))
    out = capsys.readouterr().out
    assert code == 0, out
    return out


def measured(capsys, expr: str) -> dict:
    return json.loads(run(capsys, "measure", "parts/box.py:Box", expr, "--json"))


def test_measure_the_cut_faces_the_removed_volume_and_the_box(scene, capsys):
    out = measured(capsys, "box.side.cut_by[block].area")
    assert out["value"]["unit"] == "mm2" and out["value"]["value"] == pytest.approx(400.0, rel=1e-9), out
    out = measured(capsys, "box.c1.removed")
    assert out["value"] == {"value": pytest.approx(2000.0, rel=1e-9), "unit": "mm3"}, out
    out = measured(capsys, "bbox(box.c1)")
    assert [c["value"] for c in out["value"]["min"]] == pytest.approx([40, 15, 0], abs=1e-6)
    assert [c["value"] for c in out["value"]["max"]] == pytest.approx([50, 25, 20], abs=1e-6)
    out = measured(capsys, "box.c1.faces.count")
    assert out["value"] == 2


def test_inspect_shows_the_cuts_and_the_tool(scene, capsys):
    lines = run(capsys, "inspect", "parts/box.py:Box").splitlines()
    assert "  c1  Cut(side, by=block)  removes 2000mm³" in lines, lines
    assert "  c2  Cut(side, by=plug)  removes 2000mm³" in lines, lines
    assert "    plug  tool  approach +x" in lines, lines
    one = run(capsys, "inspect", "parts/box.py:Box", "c1").splitlines()
    assert one[0] == f"cut box.c1  Cut(side, by=block)  removes 2000mm³  parts/box.py:{line('self.c1 =')}", one


def test_the_tree_records_cuts_cut_by_and_tools(result):
    tree = result.tree
    assert [c["name"] for c in tree["cuts"]] == ["c1", "c2"]
    c1 = tree["cuts"][0]
    assert c1["target"] == "side" and c1["by"] == ["block"] and c1["kit"] is None
    assert c1["clearance"] == {"value": 0.0, "unit": "mm"}
    assert c1["source"].endswith(f"box.py:{line('self.c1 =')}")
    assert c1["removed"] == {"value": pytest.approx(2000.0, rel=1e-9), "unit": "mm3"}
    children = {c["path"]: c for c in tree["children"]}
    assert children["box.side"]["cut_by"] == ["box.c1", "box.c2"]
    assert children["box.block"]["cut_by"] == []
    plug = children["box.plug"]
    assert plug["kind"] == "tool" and plug["approach"] == [1.0, 0.0, 0.0]
    assert "process" not in plug and "material" not in plug
    assert children["box.block"]["kind"] == "part" and "approach" not in children["box.block"]


def test_an_unknown_key_is_unknown_path_listing_the_keys(result):
    root = result.built.part
    assert str(resolve(root, "box.side.cut_by[block]")) == "box.c1.cut_by[block]"
    assert str(resolve(root, "box.c1.cut_by[block]")) == "box.c1.cut_by[block]"
    assert str(resolve(root, "box.c1.faces")) == "box.c1.faces"
    with pytest.raises(UnknownPathError) as info:
        resolve(root, "box.side.cut_by[front]")
    assert "box.side.cut_by has no key 'front' (keys: block, plug)" in info.value.message, info.value.message
    with pytest.raises(UnknownPathError) as info:
        resolve(root, "box.block.cut_by[side]")
    assert "box.block is not cut by any part of box" in info.value.message, info.value.message


def test_query_and_highlight_take_cut_paths(result):
    from aicad.kernel.query import query

    out = query(result, "box.side.cut_by[plug]")
    assert len(out["faces"]) == 2, out
    out = query(result, "box.c1.faces")
    assert len(out["faces"]) == 2, out


def test_render_highlights_cut_faces(result):
    from aicad.kernel.render import render

    views = render(result, views=("iso",), size=(200, 150), highlight=["box.side.cut_by[block]", "box.c2.faces"])
    assert len(views) == 1 and views[0].png[:4] == b"\x89PNG"


def test_cut_by_is_on_part_nodes_only_and_removed_is_always_present(result):
    from aicad.tree import part_tree

    tree = result.tree
    assert "cut_by" not in tree  # an assembly cannot be cut
    children = {c["path"]: c for c in tree["children"]}
    assert "cut_by" not in children["box.plug"]  # nor can a tool
    unevaluated = part_tree(result.built.part)
    assert [c["removed"] for c in unevaluated["cuts"]] == [None, None]
