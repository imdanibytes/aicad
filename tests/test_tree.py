"""`aicad.tree.part_tree` (plan 1d Task 2): the recorded part tree as plain
data (parts, params, ports, features, children), including the partial tree
a failed `build()` leaves behind, and `BuildResult.tree`."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import M3, M3_HEATSET, Bolt, Box, Holes, Length, Part, build, mate, mm
from aicad.core.features import Fillet, Shell
from aicad.project import build_file
from aicad.tree import part_tree

HERE = __file__
FIXTURES = Path(__file__).parent / "fixtures" / "projects"


def line_of(marker: str) -> int:
    for number, text in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in text and "line_of(" not in text:
            return number
    raise LookupError(marker)


def src(marker: str) -> str:
    return f"{HERE}:{line_of(marker)}"


class Lid(Part):  # marker: class Lid
    thickness: Length = 2 * mm

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, self.thickness)  # marker: lid plate
        self.round = Fillet(1 * mm, edges_between=(self.plate.top, self.plate.front))
        self.port("hinge", self.plate.bottom, hardware=M3_HEATSET)  # marker: lid hinge


class Enclosure(Part):  # marker: class Enclosure
    wall: Length = 2 * mm
    bolt: Bolt = M3

    def build(self):
        self.base = Box(60 * mm, 40 * mm, 20 * mm)  # marker: enclosure base
        self.shell = Shell(self.base.top, self.wall)
        self.holes = Holes(3 * mm).through(self.base.bottom)
        self.port("top", self.shell.rim)  # marker: enclosure top
        self.lid = Lid()
        self.port("hinge", self.lid.hinge)  # marker: enclosure hinge
        mate(self.top, self.lid.hinge)


def test_the_tree_of_a_nested_assembly():
    root = Enclosure()
    tree = part_tree(root.record())
    assert tree["path"] == "enclosure" and tree["class"] == "Enclosure"
    assert tree["source"] == src("marker: class Enclosure")
    assert "incomplete" not in tree
    assert tree["params"] == {"wall": {"value": 2.0, "unit": "mm"}, "bolt": "M3"}
    assert [f["name"] for f in tree["features"]] == ["base", "shell", "holes"]
    base = tree["features"][0]
    assert base == {"name": "base", "path": "enclosure.base", "type": "Box", "source": src("marker: enclosure base"),
                    "roles": ["top", "bottom", "front", "back", "left", "right"]}
    assert tree["features"][1]["roles"] == ["rim"]
    top, hinge = tree["ports"]
    assert top == {"name": "top", "path": "enclosure.top", "face": "enclosure.shell.rim",
                   "source": src("marker: enclosure top")}
    # a forwarded port names the port it forwards, and carries its hardware
    assert hinge == {"name": "hinge", "path": "enclosure.hinge", "face": "enclosure.lid.plate.bottom",
                     "via": "enclosure.lid.hinge", "hardware": str(M3_HEATSET),
                     "source": src("marker: enclosure hinge")}

    [lid] = tree["children"]
    assert lid["path"] == "enclosure.lid" and lid["class"] == "Lid" and lid["source"] == src("marker: class Lid")
    assert lid["params"] == {"thickness": {"value": 2.0, "unit": "mm"}}
    assert [f["path"] for f in lid["features"]] == ["enclosure.lid.plate", "enclosure.lid.round"]
    assert lid["ports"] == [{"name": "hinge", "path": "enclosure.lid.hinge", "face": "enclosure.lid.plate.bottom",
                             "hardware": str(M3_HEATSET), "source": src("marker: lid hinge")}]
    assert lid["children"] == []
    json.dumps(tree, allow_nan=False)


def test_the_tree_never_records_anything():
    root = Enclosure()
    tree = part_tree(root)
    assert tree["features"] == [] and tree["children"] == [] and tree["ports"] == []
    assert not root._recorded


# --- a partial tree after build() raises -------------------------------------------------------------------


class Broken(Part):
    def build(self):
        self.plate = Box(10 * mm, 10 * mm, 2 * mm)
        self.port("face", self.plate.top)
        raise ValueError("boom")  # marker: broken raise


class Holder(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.ok = Lid()
        self.bad = Broken()
        self.port("face", self.bad.face)  # records `bad`, which raises
        self.never = Box(1 * mm, 1 * mm, 1 * mm)


def test_a_failed_build_keeps_the_partial_tree():
    result = build(Holder())
    assert not result.ok and result.diagnostics[0].code == "user-code-error"
    tree = result.tree
    assert tree["incomplete"] is True
    # what was registered before the error is there; what came after is not
    assert [f["name"] for f in tree["features"]] == ["base"]
    assert tree["ports"] == []
    ok, bad = tree["children"]
    # `ok` was never recorded: registered, but nothing inside it is known
    assert ok["path"] == "holder.ok" and "incomplete" not in ok and ok["features"] == []
    assert bad["path"] == "holder.bad" and bad["incomplete"] is True
    assert [f["name"] for f in bad["features"]] == ["plate"]
    assert [p["name"] for p in bad["ports"]] == ["face"]
    assert result.to_dict()["tree"] == tree
    json.dumps(result.to_dict(), allow_nan=False)


def test_the_reset_after_a_failed_build_is_unchanged():
    part = Holder()
    build(part)
    assert not part._recorded and part._features == [] and part._children == {}
    assert "base" not in part.__dict__
    with pytest.raises(ValueError):
        part.record()


class Flaky(Part):
    fail = True

    def build(self):
        self.plate = Box(10 * mm, 10 * mm, 2 * mm)
        if type(self).fail:
            raise ValueError("first time")
        self.hole = Holes(2 * mm).through(self.plate.top)


def test_a_part_that_records_after_failing_is_complete_again():
    part = Flaky()
    with pytest.raises(ValueError):
        part.record()
    assert part_tree(part)["incomplete"] is True
    Flaky.fail = False
    try:
        tree = part_tree(part.record())
    finally:
        Flaky.fail = True
    assert "incomplete" not in tree and [f["name"] for f in tree["features"]] == ["plate", "hole"]


class Unbuildable(Part):
    def build(self):
        self.plate = Box(10 * mm, 10 * mm, 2 * mm)
        self.round = Fillet(50 * mm, edges_of=self.plate.top)


def test_an_evaluation_failure_keeps_the_whole_recorded_tree():
    result = build(Unbuildable())
    assert not result.ok and result.built is None
    assert "incomplete" not in result.tree
    assert [f["name"] for f in result.tree["features"]] == ["plate", "round"]


def test_a_successful_build_carries_the_tree():
    result = build(Enclosure())
    assert result.ok, str(result)
    assert result.tree == part_tree(result.built.part)
    assert result.to_dict()["tree"]["children"][0]["path"] == "enclosure.lid"


def test_build_file_carries_the_tree_and_none_for_a_load_error(tmp_path):
    project = Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))
    result = build_file("parts/enclosure.py", root=project)
    assert result.tree["path"] == "enclosure"
    assert [c["path"] for c in result.tree["children"]] == ["enclosure.lid", "enclosure.pcb"]
    missing = build_file("parts/nope.py", root=project)
    assert missing.tree is None and missing.to_dict()["tree"] is None
