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
                    "roles": ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"],
                    "aliases": {"top": "end", "bottom": "start", "front": "side[-v]", "back": "side[+v]",
                                "left": "side[-u]", "right": "side[+u]"}}
    assert tree["features"][1]["roles"] == ["rim"]
    top, hinge = tree["ports"]
    assert top == {"name": "top", "path": "enclosure.top", "face": "enclosure.shell.rim",
                   "source": src("marker: enclosure top"), "kind": "face", "ref": "enclosure.shell.rim", "load": None}
    # a forwarded port names the port it forwards, and carries its hardware
    assert hinge == {"name": "hinge", "path": "enclosure.hinge", "face": "enclosure.lid.plate.bottom",
                     "via": "enclosure.lid.hinge", "hardware": str(M3_HEATSET), "hardware_kind": "insert",
                     "source": src("marker: enclosure hinge"), "kind": "face", "ref": "enclosure.lid.plate.bottom",
                     "load": None}

    [lid] = tree["children"]
    assert lid["path"] == "enclosure.lid" and lid["class"] == "Lid" and lid["source"] == src("marker: class Lid")
    assert lid["params"] == {"thickness": {"value": 2.0, "unit": "mm"}}
    assert [f["path"] for f in lid["features"]] == ["enclosure.lid.plate", "enclosure.lid.round"]
    assert lid["ports"] == [{"name": "hinge", "path": "enclosure.lid.hinge", "face": "enclosure.lid.plate.bottom",
                             "hardware": str(M3_HEATSET), "hardware_kind": "insert", "source": src("marker: lid hinge"),
                             "kind": "face",
                             "ref": "enclosure.lid.plate.bottom", "load": None}]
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


# --- M2a: the additive keys (spec §4.3) --------------------------------------------------------------------

SCENE = FIXTURES / "m2a_scene"
SCENE_FILE = str(SCENE / "parts" / "scene.py")

# The tree of the 1d `Enclosure` above as it read before M2a (sources relative to this file).
TREE_1D = json.loads("""
{"path": "enclosure", "class": "Enclosure", "source": "<HERE>:39", "params": {"wall": {"value": 2.0, "unit": "mm"},
 "bolt": "M3"}, "process": {"value": "none", "inherited": true, "from": "project"}, "material": {"value": "default",
 "inherited": true, "from": "project", "density": {"value": 1.24, "unit": "g/cm3"}}, "ports": [{"name": "top",
 "path": "enclosure.top", "face": "enclosure.shell.rim", "source": "<HERE>:47"}, {"name": "hinge",
 "path": "enclosure.hinge", "face": "enclosure.lid.plate.bottom", "via": "enclosure.lid.hinge",
 "hardware": "M3_HEATSET", "source": "<HERE>:49"}], "features": [{"name": "base", "path": "enclosure.base",
 "type": "Box", "source": "<HERE>:44", "roles": ["top", "bottom", "front", "back", "left", "right"]},
 {"name": "shell", "path": "enclosure.shell", "type": "Shell", "source": "<HERE>:45", "roles": ["rim"]},
 {"name": "holes", "path": "enclosure.holes", "type": "Holes", "source": "<HERE>:46",
 "roles": ["wall", "bottom", "start"]}], "children": [{"path": "enclosure.lid", "class": "Lid",
 "source": "<HERE>:30", "params": {"thickness": {"value": 2.0, "unit": "mm"}}, "process": {"value": "none",
 "inherited": true, "from": "project"}, "material": {"value": "default", "inherited": true, "from": "project",
 "density": {"value": 1.24, "unit": "g/cm3"}}, "ports": [{"name": "hinge", "path": "enclosure.lid.hinge",
 "face": "enclosure.lid.plate.bottom", "hardware": "M3_HEATSET", "source": "<HERE>:36"}], "features":
 [{"name": "plate", "path": "enclosure.lid.plate", "type": "Box", "source": "<HERE>:34",
 "roles": ["top", "bottom", "front", "back", "left", "right"]}, {"name": "round", "path": "enclosure.lid.round",
 "type": "Fillet", "source": "<HERE>:35", "roles": ["faces"]}], "children": []}]}
""".replace("<HERE>", HERE.replace("\\", "\\\\")))

M2A_NODE_KEYS = {"kind", "placement", "pattern", "index", "cut_by", "cuts", "approach"}
M2A_FEATURE_KEYS = {"aliases", "count"}
M2A_PORT_KEYS = {"kind", "ref", "count", "load", "hardware_kind"}  # hardware_kind: M2d round 2 revisions


def _as_1d(node: dict) -> dict:
    """`node` with the M2a keys taken out. A Box's or Cylinder's `roles`
    are canonical from M2a; its 1d list is its `aliases`' names, in order."""
    out = {k: v for k, v in node.items() if k not in M2A_NODE_KEYS}
    out["ports"] = [{k: v for k, v in p.items() if k not in M2A_PORT_KEYS} for p in node["ports"]]
    out["features"] = [
        {**{k: v for k, v in f.items() if k not in M2A_FEATURE_KEYS},
         "roles": list(f["aliases"]) if "aliases" in f else f["roles"]}
        for f in node["features"]
    ]
    out["children"] = [_as_1d(c) for c in node["children"]]
    return out


def test_the_1d_keys_are_unchanged_or_recoverable_from_aliases():
    tree = part_tree(Enclosure().record())
    assert _as_1d(tree) == TREE_1D
    # and the new keys are all there
    assert tree["kind"] == "part" and tree["placement"] is None
    assert tree["children"][0]["kind"] == "part"
    assert tree["children"][0]["placement"]["by"] == "joint"  # the 1d mate() is a joint
    assert tree["features"][0]["aliases"] == {"top": "end", "bottom": "start", "front": "side[-v]",
                                              "back": "side[+v]", "left": "side[-u]", "right": "side[+u]"}
    assert tree["features"][0]["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert [p["kind"] for p in tree["ports"]] == ["face", "face"]
    assert [p["ref"] for p in tree["ports"]] == [p["face"] for p in tree["ports"]]


def _q(value, unit="mm"):
    return {"value": value, "unit": unit}


def _scene_line(marker: str) -> str:
    for number, text in enumerate(Path(SCENE_FILE).read_text().splitlines(), start=1):
        if marker in text:
            return f"{SCENE_FILE}:{number}"
    raise LookupError(marker)


@pytest.fixture(scope="module")
def bookshelf():
    result = build_file("parts/scene.py:Bookshelf", root=SCENE)
    assert result.ok, str(result)
    return result


def test_an_assembly_node_has_its_kind_and_no_placement(bookshelf):
    tree = bookshelf.tree
    assert tree["kind"] == "assembly" and tree["placement"] is None
    json.dumps(bookshelf.to_dict(), allow_nan=False)


def test_datums_are_features(bookshelf):
    levels, back = bookshelf.tree["features"]
    assert levels == {"name": "levels", "path": "bookshelf.levels", "type": "Datum",
                      "source": _scene_line("self.levels ="), "roles": [], "count": 4}
    assert back == {"name": "back_plane", "path": "bookshelf.back_plane", "type": "Datum",
                    "source": _scene_line("self.back_plane ="), "roles": []}


def test_a_part_pattern_is_a_child_per_instance(bookshelf):
    children = bookshelf.tree["children"]
    assert [c["path"] for c in children] == [
        "bookshelf.posts[0]", "bookshelf.posts[1]", "bookshelf.posts[2]", "bookshelf.posts[3]", "bookshelf.shelf",
        "bookshelf.side", "bookshelf.spare", "bookshelf.case", "bookshelf.pcb"]
    posts = children[:4]
    assert [(c["pattern"], c["index"]) for c in posts] == [("bookshelf.posts", i) for i in range(4)]
    assert all(c["kind"] == "part" and c["class"] == "Post" for c in posts)
    assert posts[1]["placement"] == {"by": "at", "at": [_q(570.0), _q(0.0), _q(0.0)], "turn": _q(0.0, "deg"),
                                     "source": _scene_line("self.posts =")}
    assert all("pattern" not in c and "index" not in c for c in children[4:])


def test_each_placement_record(bookshelf):
    by = {c["path"].rpartition(".")[2]: c["placement"] for c in bookshelf.tree["children"]}
    assert by["shelf"] == {"by": "on", "ref": "bookshelf.levels[2]", "offset": [_q(0.0), _q(0.0)], "lift": _q(0.0),
                           "turn": _q(0.0, "deg"), "source": _scene_line("self.shelf =")}
    assert by["side"] == {"by": "at", "at": [_q(600.0), _q(0.0), _q(0.0)], "turn": _q(0.0, "deg"),
                          "source": _scene_line("self.side =")}
    assert by["spare"] == {"by": "origin"}
    assert by["case"] == {"by": "origin"}
    assert by["pcb"] == {"by": "joint", "anchor": "bookshelf.case.board", "moving": "bookshelf.pcb.mount",
                         "offset": [_q(0.0), _q(0.0), _q(0.0)], "turn": _q(0.0, "deg"), "flip": False,
                         "source": _scene_line("joint(")}
    # the same records the evaluator made
    for child in bookshelf.tree["children"]:
        name = child["path"].rpartition(".")[2]
        assert bookshelf.built.placement_of(name) == child["placement"]


def test_ports_carry_their_kind_ref_and_count(bookshelf):
    mid, back = bookshelf.tree["ports"]
    assert (mid["kind"], mid["ref"], mid["face"]) == ("datum", "bookshelf.levels[2]", "bookshelf.levels[2]")
    assert (back["kind"], back["ref"], back["face"]) == ("frame", "bookshelf.back_plane", "bookshelf.back_plane")
    assert "count" not in mid and "count" not in back
    case = next(c for c in bookshelf.tree["children"] if c["path"] == "bookshelf.case")
    [board] = case["ports"]
    assert board == {"name": "board", "path": "bookshelf.case.board", "face": "bookshelf.case.inserts",
                     "source": _scene_line('self.port("board"'), "kind": "pattern", "ref": "bookshelf.case.inserts",
                     "count": 4, "load": None}
    pcb = next(c for c in bookshelf.tree["children"] if c["path"] == "bookshelf.pcb")
    assert pcb["ports"][0]["kind"] == "pattern" and pcb["ports"][0]["count"] == 4


def test_feature_roles_aliases_and_count(bookshelf):
    case = next(c for c in bookshelf.tree["children"] if c["path"] == "bookshelf.case")
    body, cavity, standoffs, inserts = case["features"]
    assert body["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert body["aliases"]["top"] == "end" and "count" not in body
    assert cavity["roles"] == ["rim"] and "aliases" not in cavity
    assert standoffs["type"] == "Cylinder" and standoffs["count"] == 4
    assert standoffs["roles"] == ["start", "end", "side"]
    assert standoffs["aliases"] == {"side": "side", "top": "end", "bottom": "start"}
    assert inserts["type"] == "Holes" and inserts["count"] == 4 and inserts["roles"] == ["wall", "bottom", "start"]
    post = bookshelf.tree["children"][0]
    assert post["features"][0]["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert "aliases" not in post["features"][0]


def test_the_recorded_tree_needs_no_evaluation(bookshelf):
    assert part_tree(bookshelf.built.part) == bookshelf.tree


def test_a_pattern_joint_without_turn_shows_the_turn_it_took():
    """The recorded tree cannot know the one candidate turn of a pattern
    joint given no `turn=`; the build's tree shows the turn applied."""
    from tests.kernel.test_pattern_joints import _UNSET, LBoard, LCase, enclosure

    enc = enclosure(turn=_UNSET, board=LBoard, case=LCase)
    result = build(enc)
    assert result.built is not None, str(result)  # its fits() check fails: the L case is not a box around it
    [_, pcb] = result.tree["children"]
    assert pcb["placement"]["turn"] == result.built.placement_of("pcb")["turn"]
    assert pcb["placement"]["turn"]["value"] in (pytest.approx(90.0), pytest.approx(270.0))


def test_an_unevaluated_pattern_joint_without_turn_has_no_turn():
    """No `turn=` on a hole-pattern joint: the turn is the build's to find
    (or `ambiguous-joint`), so a tree the build never evaluated says null."""
    result = build_file("parts/scene.py:Loose", root=SCENE)
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["ambiguous-joint"]
    [_, pcb] = result.tree["children"]
    assert pcb["placement"]["turn"] is None
    assert pcb["placement"]["by"] == "joint" and pcb["placement"]["offset"] == [_q(0.0), _q(0.0), _q(0.0)]
    json.dumps(result.to_dict(), allow_nan=False)
