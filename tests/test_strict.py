"""`aicad.strict.perturbations` (1e Task 9): which params `aicad test --strict`
perturbs, and how, on hand-made trees (the evaluated tree's `path`, `params`
and `children`)."""
import pytest

from aicad.strict import CODE, DEFAULT_REBUILDS, STEP, _named, kit_guard, perturbations


def q(value, unit="mm") -> dict:
    return {"value": value, "unit": unit}


def node(path: str, params: dict, *children) -> dict:
    return {"path": path, "params": params, "children": list(children)}


def test_the_constants():
    assert (CODE, DEFAULT_REBUILDS, STEP) == ("check-never-fails", 24, 0.10)


def test_root_first_then_children_depth_first_in_tree_order():
    tree = node("box", {"wall": q(2)},
                node("box.lid", {"thickness": q(3)}, node("box.lid.knob", {"height": q(10)})),
                node("box.base", {"height": q(20)}))
    keys = [key for _, _, key in perturbations(tree)]
    assert list(dict.fromkeys(keys)) == ["box.wall", "box.lid.thickness", "box.lid.knob.height", "box.base.height"]


def test_params_are_interleaved_across_the_parts_so_the_cap_reaches_each_part():
    """Each part's first param, then each part's second, and so on, parts in tree order: a cap spent on the
    root's params alone would never reach the lid's `gap`."""
    tree = node("box", {"wall": q(2), "floor": q(1.2), "depth": q(50)},
                node("box.lid", {"thickness": q(3), "gap": q(0.3)}, node("box.lid.knob", {"height": q(10)})),
                node("box.base", {"screw": "M3"}),  # nothing to perturb: not in the round
                *(node(f"box.feet[{i}]", {"height": q(5), "tilt": q(10, "deg")}) for i in range(2)))
    keys = list(dict.fromkeys(key for _, _, key in perturbations(tree)))
    assert keys == ["box.wall", "box.lid.thickness", "box.lid.knob.height", "box.feet.height",
                    "box.floor", "box.lid.gap", "box.feet.tilt", "box.depth"]


def test_each_param_gives_its_values_together():
    tree = node("box", {"wall": q(2), "floor": q(1)}, node("box.lid", {"tilt": q(10, "deg")}))
    assert perturbations(tree) == [
        ("box.wall", "1.8mm", "box.wall"), ("box.wall", "2.2mm", "box.wall"),
        ("box.lid.tilt", "9deg", "box.lid.tilt"), ("box.lid.tilt", "11deg", "box.lid.tilt"),
        ("box.lid.tilt", "-10deg", "box.lid.tilt"),
        ("box.floor", "0.9mm", "box.floor"), ("box.floor", "1.1mm", "box.floor")]


def test_ten_percent_down_then_up_each_one_override():
    assert perturbations(node("plate", {"width": q(40), "depth": q(30)})) == [
        ("plate.width", "36mm", "plate.width"), ("plate.width", "44mm", "plate.width"),
        ("plate.depth", "27mm", "plate.depth"), ("plate.depth", "33mm", "plate.depth")]


def test_values_are_written_to_six_significant_figures():
    assert [text for _, text, _ in perturbations(node("p", {"a": q(2.5)}))] == ["2.25mm", "2.75mm"]
    assert [text for _, text, _ in perturbations(node("p", {"a": q(1 / 3)}))] == ["0.3mm", "0.366667mm"]


def test_a_pattern_s_instances_share_one_key():
    tree = node("bookshelf", {}, *(node(f"bookshelf.posts[{i}]", {"height": q(100)}) for i in range(3)),
                node("bookshelf.posts[0].foot", {}))
    assert perturbations(tree) == [("bookshelf.posts.height", "90mm", "bookshelf.posts.height"),
                                   ("bookshelf.posts.height", "110mm", "bookshelf.posts.height")]


def test_an_angle_is_also_flipped():
    assert perturbations(node("hook", {"tilt": q(30, "deg")})) == [
        ("hook.tilt", "27deg", "hook.tilt"), ("hook.tilt", "33deg", "hook.tilt"), ("hook.tilt", "-30deg", "hook.tilt")]


def test_a_param_at_zero_moves_one_unit_each_way():
    assert perturbations(node("p", {"offset": q(0), "turn": q(0.0, "deg")})) == [
        ("p.offset", "1mm", "p.offset"), ("p.offset", "-1mm", "p.offset"),
        ("p.turn", "1deg", "p.turn"), ("p.turn", "-1deg", "p.turn")]


def test_catalog_types_numbers_strings_and_other_units_are_not_perturbed():
    tree = node("p", {"screw": "M3", "count": 4, "ratio": 0.5, "name": "left", "mass": q(10, "g"),
                      "fit": {"name": "M3"}, "width": q(10)})
    assert [key for _, _, key in perturbations(tree)] == ["p.width", "p.width"]


def test_a_node_without_params_or_children_is_fine():
    assert perturbations({"path": "p"}) == []


def test_the_kit_s_guards_are_matched_by_name():
    for name in ("min_wall", "min_wall on lip", "no_interference", "no_interference(lid, case)"):
        assert kit_guard(name), name
    for name in ("min_walls", "min_wall_ish", "lid min_wall", "gap(lid.seat, case.rim)", "no_interference_x", ""):
        assert not kit_guard(name), name


def test_the_keys_given_first_are_perturbed_first_then_the_rest_interleaved():
    tree = node("box", {"wall": q(2), "floor": q(1)},
                node("box.pcb", {"width": q(50), "hole_d": q(3.2)}), node("box.lid", {"tilt": q(10, "deg")}))
    keys = list(dict.fromkeys(key for _, _, key in perturbations(tree, first=["box.pcb.hole_d", "box.floor",
                                                                              "box.nowhere"])))
    assert keys == ["box.pcb.hole_d", "box.floor", "box.wall", "box.pcb.width", "box.lid.tilt"]
    assert perturbations(tree, first=["box.pcb.hole_d"])[:2] == [
        ("box.pcb.hole_d", "2.88mm", "box.pcb.hole_d"), ("box.pcb.hole_d", "3.52mm", "box.pcb.hole_d")]
    assert perturbations(tree, first=()) == perturbations(tree)


NAMED = '''class Box:
    def checks(self):
        wall = self.wall
        yield check("wall is thick", wall > 1 * mm)
        yield check("holes pass an M4", self.pcb.hole_d > 4.3 * mm and self.wall > 1 * mm,
                    measured=self.pcb.hole_d)
        yield gap(self.lid.seat, self.rim, at_least=self.clearance)
        yield check("posts", self.posts[1].height < 100 * mm)
        yield from (check("a", self.wall > 1 * mm), check("b", self.clearance > 1 * mm))
'''


@pytest.mark.parametrize(("line", "owner", "expected"), [
    (4, "box", []),  # a local variable: the call names no param
    (5, "box", ["box.pcb.hole_d", "box.wall"]),  # in the order they appear, each once
    (6, "box", ["box.pcb.hole_d", "box.wall"]),  # any line of the call
    (7, "box", ["box.clearance"]),  # a port's chain is no param
    (8, "box", ["box.posts.height"]),  # an index is stripped
    (8, "kit.box[2]", []),  # under another owner the keys are not params
    (3, "box", []),  # no call on the line
    (9, "box", []),  # two checks on one line: which names are whose is unknown, so neither names any
])
def test_a_check_names_the_self_params_its_call_reads(tmp_path, line, owner, expected):
    source = tmp_path / "box.py"
    source.write_text(NAMED)
    keys = {"box.wall", "box.pcb.hole_d", "box.pcb.width", "box.clearance", "box.posts.height"}
    assert _named(f"{source}:{line}", owner, keys, {}) == expected


def test_a_source_that_cannot_be_read_or_parsed_names_nothing(tmp_path):
    broken = tmp_path / "broken.py"
    broken.write_text("def checks(self:\n    yield check('x', self.wall > 1)\n")
    keys = {"p.wall"}
    assert _named(f"{broken}:2", "p", keys, {}) == []
    assert _named(f"{tmp_path / 'missing.py'}:2", "p", keys, {}) == []
    assert _named(None, "p", keys, {}) == []
    assert _named("no line number", "p", keys, {}) == []
