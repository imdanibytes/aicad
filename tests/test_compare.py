"""`aicad.compare` (M2d Task 7), the pure half of `aicad compare`: reading
an `--option`, naming the options, the key numbers of one option's reply,
the differences between the options' trees, and the sheet's text. The
trees and replies here are written by hand; `tests/test_m2d_compare_cli.py`
builds real ones."""
import pytest

from aicad.compare import (MAX_PER_KIND, Option, OptionError, difference_groups, differences, named, numbers,
                           options_from, overrides_of, parse_option, sheet_markdown, sheet_text, shown_differences)
from aicad.errors import AicadError


def q(value, unit="mm"):
    return {"value": value, "unit": unit}


# --- parse_option ------------------------------------------------------------------------------------


@pytest.mark.parametrize("text, option", [
    ("rebated parts/box.py", Option("rebated", "parts/box.py", ())),
    ("rebated parts/box.py:Box", Option("rebated", "parts/box.py:Box", ())),
    ("thick parts/box.py -o wall=3mm -o t=2mm", Option("thick", "parts/box.py", ("wall=3mm", "t=2mm"))),
    ("thick parts/box.py --override wall=3mm", Option("thick", "parts/box.py", ("wall=3mm",))),
    ("thick parts/box.py -owall=3mm --override=t=2mm", Option("thick", "parts/box.py", ("wall=3mm", "t=2mm"))),
    ("'with lid' 'parts/my box.py' -o 'label=a b'", Option("with lid", "parts/my box.py", ("label=a b",))),
    ("  spaced   parts/box.py   -o   a=1  ", Option("spaced", "parts/box.py", ("a=1",))),
    ("eq parts/box.py -o expr=a=b", Option("eq", "parts/box.py", ("expr=a=b",))),
])
def test_parse_option_spellings(text, option):
    assert parse_option(text) == option


@pytest.mark.parametrize("text, words", [
    ("", "a name and a file"),
    ("   ", "a name and a file"),
    ("lonely", "a name and a file"),
    ("a parts/box.py -o", "-o needs KEY=VALUE"),
    ("a parts/box.py -o wall", "-o needs KEY=VALUE"),
    ("a parts/box.py -o =3mm", "-o needs KEY=VALUE"),
    ("a parts/box.py extra", "'extra'"),
    ("a 'parts/box.py", "quot"),
    ("-o parts/box.py", "a name"),
    ("a -o", "a name and a file"),
])
def test_parse_option_errors(text, words):
    with pytest.raises(OptionError) as caught:
        parse_option(text)
    err = caught.value
    assert isinstance(err, AicadError) and err.code == "bad-request"
    assert words in str(err), str(err)
    assert str(err).startswith("--option"), str(err)


def test_overrides_of():
    assert overrides_of(Option("a", "f.py", ("wall=3mm", "lid.t=2mm"))) == {"wall": "3mm", "lid.t": "2mm"}
    assert overrides_of(Option("a", "f.py", ())) == {}
    with pytest.raises(OptionError, match="KEY=VALUE"):
        overrides_of(Option("a", "f.py", ("wall",)))


# --- naming and the list of options --------------------------------------------------------------------


def test_positional_options_are_named_after_the_file_stem():
    options = named([Option(None, "parts/kit_box.py:KitBox", ()), Option(None, "other/kit_box.py", ()),
                     Option("rebated", "parts/r.py", ()), Option(None, "/abs/path/kit_box.py", ())])
    assert [o.name for o in options] == ["kit_box", "kit_box-2", "rebated", "kit_box-3"]


def test_a_stem_dodges_a_given_name():
    options = named([Option("box", "a.py", ()), Option(None, "parts/box.py", ())])
    assert [o.name for o in options] == ["box", "box-2"]


def test_two_options_given_one_name_are_refused():
    with pytest.raises(OptionError, match="'same'.*twice"):
        named([Option("same", "a.py", ()), Option("same", "b.py", ())])


def test_options_from_requests():
    options = options_from([{"name": None, "file": "parts/a.py", "overrides": []},
                            {"name": "thick", "file": "parts/a.py", "overrides": ["wall=3mm"]},
                            {"file": "parts/b.py"}])
    assert options == [Option("a", "parts/a.py", ()), Option("thick", "parts/a.py", ("wall=3mm",)),
                       Option("b", "parts/b.py", ())]


@pytest.mark.parametrize("items, words", [
    ([{"file": "parts/a.py"}], "two or more options, got 1"),
    ([], "two or more options, got 0"),
    ([{"file": "parts/a.py"}, {"name": "b"}], "options[1]"),
    ([{"file": "parts/a.py"}, {"file": "parts/b.py", "overrides": ["wall"]}], "KEY=VALUE"),
    ([{"file": "parts/a.py"}, {"file": "parts/b.py", "colour": "red"}], "'colour'"),
    ([{"file": "parts/a.py"}, {"file": ""}], "options[1]"),
    ([{"file": "parts/a.py"}, {"file": "parts/b.py", "name": ""}], "options[1]"),
])
def test_options_from_refuses(items, words):
    with pytest.raises(OptionError) as caught:
        options_from(items)
    assert caught.value.code == "bad-request"
    assert words in str(caught.value), str(caught.value)


# --- numbers --------------------------------------------------------------------------------------------


def diag(code, level="warning", suppressed=None, path="box.front"):
    return {"level": level, "code": code, "path": path, "source": None, "message": "m", "measured": None,
            "expected": None, "location": None, "suppressed_reason": suppressed}


def check(name, status):
    return {"status": status, "name": name, "path": "box", "source": None, "message": "", "measured": None,
            "expected": None, "code": None, "location": None}


def node(path, kind="part", *, params=None, process="none", material="plywood", features=(), children=(),
         kit_calls=None):
    out = {"path": path, "class": "C", "source": None, "params": params or {}, "ports": [],
           "features": [{"name": f"f{i}", "path": f"{path}.f{i}", "type": t} for i, t in enumerate(features)],
           "children": list(children), "kind": kind, "placement": None}
    if kind != "tool":
        out["process"] = {"value": process, "inherited": False, "from": "own"}
        out["material"] = {"value": material, "inherited": False, "from": "own"}
    if kind == "assembly":
        out["cuts"], out["meetings"], out["kit_calls"] = [], [], [
            {"name": name, "call": call, "args": {}, "reason": None, "made": [], "source": None, "code": []}
            for name, call in (kit_calls or {}).items()]
    return out


def box(root="box", *, length=120.0, lid=False, calls=None, front_features=("Box",), material="plywood"):
    children = [node(f"{root}.front", params={"length": q(length)}, features=front_features, material=material),
                node(f"{root}.left", params={"length": q(80.0)}, features=("Box",))]
    if lid:
        children.append(node(f"{root}.lid", features=("Box",)))
    return node(root, "assembly", children=children,
                kit_calls=calls if calls is not None else {"fl": "wood.finger_joint"})


FIXTURE_REPLY = {
    "result": {
        "schema": 1, "ok": False,
        "diagnostics": [diag("thin-wall"), diag("thin-wall"), diag("thin-wall", suppressed="a veneer"),
                        diag("unused-port", "info"), diag("deprecated"), diag("bad-joinery", "error")],
        "checks": [check("no_interference(front, left)", "pass"), check("fits(lid, inside=box)", "fail"),
                   check("gap(a, b)", "pass")],
        "tree": node("box", "assembly", children=[
            node("box.front"), node("box.left"), node("box.plug", "tool"),
            node("box.case", "assembly", children=[node("box.case.wall"), node("box.case.floor")])]),
    },
    "size": [q(120.0), q(80.0), q(60.0)],
    "mass": q(140.7024, "g"),
}


def test_numbers_of_a_reply():
    assert numbers(FIXTURE_REPLY) == {
        "size": [q(120.0), q(80.0), q(60.0)],
        "mass": q(140.7024, "g"),
        "parts": 4,  # front, left, case.wall, case.floor: no assemblies, no tool
        "checks": {"passed": 2, "total": 3, "failed": ["fits(lid, inside=box)"]},
        "lints": {"thin-wall": 2, "unused-port": 1},  # unsuppressed lints only; `deprecated` is no lint
        "allowed": 1,  # the suppressed thin-wall (M2d Task 8)
    }


def test_numbers_of_a_file_that_did_not_load():
    reply = {"result": {"schema": 1, "ok": False, "diagnostics": [diag("bad-target", "error", path="x.py")],
                        "checks": [], "tree": None}, "size": None, "mass": None}
    assert numbers(reply) == {"size": None, "mass": None, "parts": None,
                              "checks": {"passed": 0, "total": 0, "failed": []}, "lints": {}, "allowed": 0}


def test_a_single_part_counts_one():
    reply = {"result": {"schema": 1, "ok": True, "diagnostics": [], "checks": [], "tree": node("hook")},
             "size": None, "mass": None}
    assert numbers(reply)["parts"] == 1


# --- differences ----------------------------------------------------------------------------------------


def test_identical_options_have_no_differences():
    assert differences({"a": box(), "b": box()}) == []


def test_the_root_is_compared_by_relative_path():
    """Two files with different root classes (kit_box, rebated_box) still
    compare part by part."""
    assert differences({"a": box("kit_box"), "b": box("rebated_box")}) == []


def test_parts_present_in_only_some_options():
    assert differences({"a": box(lid=True), "b": box(), "c": box(lid=True)}) == ["part lid: only in a, c"]


def test_a_process_or_material_that_differs():
    a, b = box(), box(material="oak")
    b["children"][1]["process"]["value"] = "cnc"
    assert differences({"a": a, "b": b}) == ["front: material plywood (a) vs oak (b)",
                                             "left: process none (a) vs cnc (b)"]


def test_params_that_differ_grouped_by_value():
    trees = {"a": box(length=120.0), "b": box(length=111.0), "c": box(length=120.0)}
    trees["b"]["params"]["wall"] = q(3.0)
    assert differences(trees) == ["wall: - (a, c) vs 3mm (b)", "front.length: 120mm (a, c) vs 111mm (b)"]


def test_feature_counts_that_differ():
    trees = {"a": box(front_features=("Box",)), "b": box(front_features=("Box", "Holes", "Holes"))}
    assert differences(trees) == ["front features: Holes 0 (a) vs 2 (b)"]


def test_kit_calls_that_differ():
    trees = {"kit_box": box(calls={"fl": "wood.finger_joint", "gl": "wood.groove"}),
             "rebated": box(calls={"fl": "wood.rebate"})}
    assert differences(trees) == ["fl: wood.finger_joint (kit_box) vs wood.rebate (rebated)",
                                  "gl: wood.groove (kit_box) vs none (rebated)"]


def test_kit_calls_in_a_sub_assembly_are_named_by_their_path():
    def outer(call):
        return node("shelf", "assembly", children=[node("shelf.box", "assembly", kit_calls={"fl": call})])

    assert differences({"a": outer("wood.finger_joint"), "b": outer("wood.rebate")}) == [
        "box.fl: wood.finger_joint (a) vs wood.rebate (b)"]


def test_size_or_mass_beyond_one_percent():
    trees = {"a": box(), "b": box(), "c": box()}
    figures = {"a": {"size": [q(120.0), q(80.0), q(60.0)], "mass": q(140.7024, "g")},
               "b": {"size": [q(120.0), q(80.5), q(60.0)], "mass": q(141.0, "g")},  # within 1%: the same
               "c": {"size": [q(120.0), q(71.0), q(60.0)], "mass": q(120.0, "g")}}
    assert differences(trees, figures) == [
        "size: 120 x 80 x 60mm (a) vs 120 x 80.5 x 60mm (b) vs 120 x 71 x 60mm (c)",
        "mass: 140.702g (a) vs 141g (b) vs 120g (c)"]
    assert differences({"a": box(), "b": box()}, {k: figures[k] for k in "ab"}) == []


def test_an_option_that_did_not_load_is_left_out():
    assert differences({"a": box(), "b": None, "c": box(length=100.0)}) == [
        "front.length: 120mm (a) vs 100mm (c)"]
    assert differences({"a": box(), "b": None}) == []


def test_the_kinds_come_in_order():
    a, b = box(lid=True, calls={"fl": "wood.finger_joint"}), box(length=99.0, material="oak", calls={},
                                                                  front_features=("Box", "Chamfer"))
    figures = {"a": {"size": None, "mass": q(100.0, "g")}, "b": {"size": None, "mass": q(90.0, "g")}}
    assert differences({"a": a, "b": b}, figures) == [  # M2d Task 8: the numbers first, kit calls before params
        "mass: 100g (a) vs 90g (b)",
        "part lid: only in a",
        "front: material plywood (a) vs oak (b)",
        "fl: wood.finger_joint (a) vs none (b)",
        "front.length: 120mm (a) vs 99mm (b)",
        "front features: Chamfer 0 (a) vs 1 (b)"]


def test_every_line_is_returned_and_the_text_caps_each_kind():
    """M2d Task 8: the JSON keeps every difference; the text shows at most
    `MAX_PER_KIND` of each kind, so params cannot push the kit calls out."""
    a, b = box(calls={"fl": "wood.finger_joint"}), box(calls={"fl": "wood.rebate"})
    for i in range(25):
        a["params"][f"p{i:02d}"] = q(1.0)
        b["params"][f"p{i:02d}"] = q(2.0)
    groups = difference_groups({"a": a, "b": b})
    lines, kinds = [line for _, line in groups], [kind for kind, _ in groups]
    assert lines == differences({"a": a, "b": b}) and len(lines) == 26
    assert lines[0] == "fl: wood.finger_joint (a) vs wood.rebate (b)" and kinds[0] == "kits"
    shown = shown_differences(lines, kinds)
    assert shown[0] == "fl: wood.finger_joint (a) vs wood.rebate (b)"
    assert shown[1:] == [f"p{i:02d}: 1mm (a) vs 2mm (b)" for i in range(MAX_PER_KIND)] + [
        f"… {25 - MAX_PER_KIND} more param differences"]


# --- the sheet ------------------------------------------------------------------------------------------

ROWS = [
    {"name": "kit_box", "status": "ok", "size": [q(120.0), q(80.0), q(60.0)], "mass": q(140.7024, "g"),
     "parts": 5, "checks": {"passed": 10, "total": 10, "failed": []}, "lints": {}, "errors": []},
    {"name": "rebated", "status": "ok", "size": [q(120.0), q(71.0), q(60.0)], "mass": q(131.5, "g"),
     "parts": 5, "checks": {"passed": 9, "total": 10, "failed": ["no_interference(front, left)"]},
     "lints": {"thin-wall": 2, "unused-port": 1}, "errors": []},
    {"name": "broken", "status": "FAILED", "size": None, "mass": None, "parts": None,
     "checks": {"passed": 0, "total": 0, "failed": []}, "lints": {},
     "errors": [{"code": "bad-target", "path": "parts/missing.py", "message": "no such file\nsecond line"}]},
]
DIFFERENCES = ["fl: wood.finger_joint (kit_box) vs wood.rebate (rebated)"]


def test_sheet_text_exactly():
    assert sheet_text(ROWS, DIFFERENCES) == """\
option   status  size             mass      parts  checks  lints
kit_box  ok      120 x 80 x 60mm  140.702g  5      10/10   none
rebated  ok      120 x 71 x 60mm  131.5g    5      9/10    thin-wall ×2, unused-port ×1
broken   FAILED  -                -         -      -       -
errors:
  broken  bad-target  parts/missing.py: no such file
failed checks:
  rebated  no_interference(front, left)
differences:
  fl: wood.finger_joint (kit_box) vs wood.rebate (rebated)"""


def test_sheet_text_with_no_differences():
    assert sheet_text(ROWS[:1], []).splitlines()[-1] == "differences: none"


def test_sheet_markdown():
    rows = [{**r, "file": f"parts/{r['name']}.py", "overrides": ["wall=3mm"] if r["name"] == "rebated" else []}
            for r in ROWS]
    text = sheet_markdown(rows, DIFFERENCES, "compare.png")
    assert text.startswith("# Comparison\n\n![the options side by side](compare.png)\n")
    assert "| option | status | size | mass | parts | checks | lints |" in text
    assert "| rebated | ok | 120 x 71 x 60mm | 131.5g | 5 | 9/10 | thin-wall ×2, unused-port ×1 |" in text
    assert "- rebated: `parts/rebated.py -o wall=3mm`" in text
    assert "- broken: `bad-target` parts/missing.py: no such file" in text
    assert "- rebated: no_interference(front, left)" in text
    assert text.endswith("## Differences\n\n- fl: wood.finger_joint (kit_box) vs wood.rebate (rebated)\n")


# --- M2d Task 8: the review's follow-ups ---------------------------------------------------------------


def _with_call(name, call, a="front", b="left", owner=None, **args):
    tree = box(calls={})
    target = tree if owner is None else next(c for c in tree["children"] if c["path"].endswith(owner))
    target.setdefault("kit_calls", []).append(
        {"name": name, "call": call, "args": {"a": a, "b": b, **args}, "reason": None, "made": [], "source": None,
         "code": []})
    return tree


def test_kit_calls_are_matched_by_the_parts_they_join():
    trees = {"A": _with_call("fl", "wood.finger_joint"), "B": _with_call("corner", "wood.rebate", a="left",
                                                                         b="front")}
    assert differences(trees) == ["front+left: wood.finger_joint (A) vs wood.rebate (B)"]


def test_the_same_kit_call_with_different_arguments_shows_them():
    trees = {"A": _with_call("fl", "wood.finger_joint", fingers=5), "B": _with_call("fl", "wood.finger_joint",
                                                                                  fingers=7)}
    assert differences(trees) == ["front+left: wood.finger_joint fingers=5 (A) vs wood.finger_joint fingers=7 (B)"]
    same = {"A": _with_call("fl", "wood.finger_joint", fingers=5), "B": _with_call("x", "wood.finger_joint",
                                                                                 fingers=5)}
    assert differences(same) == []


def test_several_kit_calls_on_one_pair_are_all_kept():
    """Two calls joining the same pair in one option (a rebate and a groove
    at one corner) are both shown, in recording order, joined by ", "."""
    a = _with_call("corner", "wood.rebate")
    a["kit_calls"].append({**a["kit_calls"][0], "name": "slot", "call": "wood.groove"})
    trees = {"A": a, "B": _with_call("fl", "wood.finger_joint")}
    assert differences(trees) == ["front+left: wood.rebate, wood.groove (A) vs wood.finger_joint (B)"]
    same = {"A": a, "B": _with_call("corner", "wood.rebate")}
    same["B"]["kit_calls"].append({**same["B"]["kit_calls"][0], "name": "slot", "call": "wood.groove"})
    assert differences(same) == []


def test_an_option_that_did_not_build_shows_dashes_and_no_differences():
    rows = [{**ROWS[0]}, {**ROWS[1], "status": "FAILED", "allowed": 2,
                          "errors": [{"code": "bad-joinery", "path": "box.fl", "message": "too few fingers"}]}]
    text = sheet_text(rows, [])
    failed_line = text.splitlines()[2]
    assert failed_line.split()[:2] == ["rebated", "FAILED"] and failed_line.split()[-2:] == ["9/10", "-"]
    assert text.splitlines()[-1] == "differences: none (1 option did not build)"
    assert "None (1 option did not build)." in sheet_markdown(rows, [], "compare.png")
    assert differences({"a": box(), "b": None}, {"a": {"mass": q(1.0, "g")}, "b": {"mass": q(2.0, "g")}}) == []


def test_allowed_lints_have_their_own_count():
    rows = [{**ROWS[1], "allowed": 3}]
    assert sheet_text(rows, []).splitlines()[1].endswith("thin-wall ×2, unused-port ×1, allowed ×3")
    assert sheet_text([{**ROWS[0], "allowed": 1}], []).splitlines()[1].endswith("10/10   allowed ×1")


def test_option_file_names_clash_without_case():
    from aicad.actions import _file_name

    taken: set = set()
    assert [_file_name(n, taken) for n in ("Thick", "thick", "THICK")] == ["Thick", "thick-2", "THICK-3"]


def test_an_option_whose_checks_fail_still_compares():
    rows = [{**ROWS[0]}, {**ROWS[1], "status": "FAILED"}]  # failed checks, no errors: it built
    assert sheet_text(rows, []).splitlines()[2].endswith("9/10    thin-wall ×2, unused-port ×1")
    assert sheet_text(rows, []).splitlines()[-1] == "differences: none"
