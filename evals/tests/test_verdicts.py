"""The verdict schema, the reproduction rule and the evidence re-run, on the fixture task and project. The
aicad command is the test's own interpreter; nothing here starts an agent."""
import copy
import json
from pathlib import Path

import pytest

from evals import tasks
from evals.aicad import Aicad
from evals.verdicts import (ALLOWED_FLAGS, CLASSES, COMMANDS, VERDICT_FORMAT, VERDICTS, VerdictError, expected_items, reproduces,
                            rerun, validate)

from .conftest import AICAD_COMMAND, TASK_ROOT, copy_project

VERDICTS_DIR = Path(__file__).parent / "fixtures" / "verdicts"

SKILLS = [
    {"name": "designing-an-object", "why": ["every build"],
     "checks": [{"id": "intake", "text": "The docstring records the intake."},
                {"id": "loads", "text": "Every port states its load."}]},
    {"name": "designing-for-fdm", "why": ["process fdm"],
     "checks": [{"id": "walls", "text": "Every wall is at least min_wall."}]},
]


@pytest.fixture(scope="module")
def plate_task():
    return tasks.find_task("held-out/plate", TASK_ROOT)


@pytest.fixture(scope="module")
def expected(plate_task):
    return expected_items(plate_task, SKILLS)


def load(name: str) -> dict:
    return json.loads((VERDICTS_DIR / f"{name}.json").read_text())


def test_the_constants():
    assert VERDICT_FORMAT == 1
    assert VERDICTS == ("yes", "no", "n/a")
    assert CLASSES == ("language", "guidance", "author")
    assert COMMANDS == ("build", "measure", "inspect", "query", "test")


# -- expected_items -----------------------------------------------------------------------------------------

def test_expected_items_lists_every_must_keep_and_check(plate_task, expected):
    assert list(expected) == [
        "must/four-holes", "must/edge-distance", "must/size",
        "check/designing-an-object/intake", "check/designing-an-object/loads", "check/designing-for-fdm/walls"]
    assert expected["check/designing-an-object/loads"] == "Every port states its load."
    assert expected["check/designing-for-fdm/walls"] == "Every wall is at least min_wall."
    assert "Four screw holes, one near each corner" in expected["must/four-holes"]
    assert "3.2 to 3.6mm across" in expected["must/four-holes"]  # the requirement's own bullets travel with it


def test_expected_items_of_a_modification_task_adds_the_keeps():
    task = tasks.find_task("modification/plate_wider", TASK_ROOT)
    items = expected_items(task, [])
    assert list(items) == ["must/wider", "must/holes-stay-put", "keep/holes-fixed", "keep/corner-hole-fixed"]
    assert "plate.holes[0].center" in items["keep/holes-fixed"]


def test_expected_items_with_no_skills_has_no_checks(plate_task):
    assert [i for i in expected_items(plate_task, []) if i.startswith("check/")] == []


# -- validate -----------------------------------------------------------------------------------------------

def test_the_valid_fixture_validates(expected):
    data = load("valid")
    clean = validate(data, expected, scorer="primary", packet="b3f9a1c2e")
    assert clean["verdict"] == 1 and clean["scorer"] == "primary" and clean["packet"] == "b3f9a1c2e"
    assert [i["id"] for i in clean["items"]] == list(expected)
    assert clean["items"][4]["class"] == "guidance"
    assert clean["items"][5]["evidence"] == []
    assert data == load("valid")  # the input is not changed


MALFORMED = {
    "missing-id": ("must/size", "not judged"),
    "extra-id": ("must/invented", "not an item"),
    "duplicate": ("must/size", "twice"),
    "partially": ("must/size", "partially"),
    "na-on-must": ("must/size", "never n/a"),
    "no-without-class": ("check/designing-an-object/loads", "needs a class"),
    "yes-with-class": ("must/size", "class must be null"),
    "yes-without-evidence": ("must/size", "needs at least one piece of evidence"),
    "render-command": ("must/size", "render"),
    "root-in-args": ("must/size", "--root"),
    "file-dotdot": ("must/size", "'..'"),
    "empty-saw": ("must/size", "'saw'"),
    "wrong-scorer": ("verdict", "scorer is 'second'"),
}


@pytest.mark.parametrize("name", sorted(MALFORMED))
def test_each_malformed_fixture_is_refused_naming_its_item(name, expected):
    item, fragment = MALFORMED[name]
    with pytest.raises(VerdictError) as error:
        validate(load(name), expected, scorer="primary")
    assert str(error.value).startswith(f"{item}: ")
    assert fragment in str(error.value)


def edit(change):
    data = copy.deepcopy(load("valid"))
    change(data)
    return data


def item_of(data, ident):
    return next(i for i in data["items"] if i["id"] == ident)


def test_the_packet_must_match_when_given(expected):
    with pytest.raises(VerdictError, match="packet is 'b3f9a1c2e', expected 'b00000000'"):
        validate(load("valid"), expected, scorer="primary", packet="b00000000")


def test_the_format_number_must_be_one(expected):
    for bad in (2, "1", True, None):
        with pytest.raises(VerdictError, match="verdict: .*expected"):
            validate(edit(lambda d: d.update(verdict=bad)), expected, scorer="primary")


@pytest.mark.parametrize("flag", ["--json", "--out", "--root=/x", "--out=/x"])
def test_the_flags_the_harness_supplies_are_refused(flag, expected):
    bad = edit(lambda d: item_of(d, "must/size").update(evidence=[
        {"args": ["measure", "parts/plate.py", "bbox(plate)", flag], "saw": "size (60mm"}]))
    with pytest.raises(VerdictError, match="must/size: .*must not hold"):
        validate(bad, expected, scorer="primary")


def one_args(args, saw="size (60mm"):
    return edit(lambda d: item_of(d, "must/size").update(evidence=[{"args": args, "saw": saw}]))


@pytest.mark.parametrize("flag", ["-o", "--override", "--override=width=120mm", "-owidth=120mm", "-o=width=120mm"])
def test_an_override_is_refused_since_it_measures_a_variant_not_the_project(flag, expected):
    args = ["measure", "parts/plate.py", "bbox(plate)", flag] + (["width=120mm"] if flag in ("-o", "--override") else [])
    with pytest.raises(VerdictError, match="must/size: .*(override|not a flag evidence may use)"):
        validate(one_args(args), expected, scorer="primary")


@pytest.mark.parametrize("flags", [
    ["--overr", "width=120mm"], ["--ov=width=120mm"], ["--o", "width=120mm"], ["--over", "width=120mm"],
    ["--js"], ["--jso"], ["--roo", "parts"], ["--ro=/tmp"], ["--ou", "x"], ["--debu"], ["--time", "60"], ["-d"],
    ["--render"], ["--size", "10x10"], ["--determinism"], ["--debug=1"], ["--Debug"],
])
def test_an_abbreviated_or_unlisted_flag_is_refused_because_argparse_would_accept_the_abbreviation(flags, expected):
    """`--overr width=120mm` runs as `--override` and measures a 120mm variant; only exact, listed flags pass."""
    with pytest.raises(VerdictError, match=r"must/size: .*(not a flag evidence may use|must not hold|takes no value)"):
        validate(one_args(["measure", "parts/plate.py", "bbox(plate)", *flags]), expected, scorer="primary")


def test_the_flags_on_the_list_pass_spelt_in_full(expected):
    for args in (["measure", "parts/plate.py", "bbox(plate)", "--timeout", "60"],
                 ["measure", "parts/plate.py", "bbox(plate)", "--timeout=60"],
                 ["build", "parts/plate.py", "--debug", "--timeout", "0.5"],
                 ["inspect", "parts/plate.py", "--debug"],
                 ["query", "parts/plate.py", "plate.holes", "--timeout", "120", "--debug"],
                 ["test", "--determinism", "--timeout", "60"], ["test", "--debug"]):
        validate(one_args(args), expected, scorer="primary")
    assert set(ALLOWED_FLAGS) == set(COMMANDS) and ALLOWED_FLAGS["test"]["--determinism"] is False


@pytest.mark.parametrize("tail", [["--timeout"], ["--timeout", "-5"], ["--timeout", "soon"], ["--timeout", "nan"],
                                  ["--timeout=", "x"], ["--timeout", "-o"]])
def test_a_timeout_takes_a_number_of_seconds_and_cannot_carry_a_flag(tail, expected):
    with pytest.raises(VerdictError, match="must/size: .*(--timeout takes a number|not a flag evidence)"):
        validate(one_args(["measure", "parts/plate.py", "bbox(plate)", *tail]), expected, scorer="primary")


def test_a_measures_saw_must_hold_a_number(expected):
    validate(one_args(["measure", "parts/plate.py", "bbox(plate)"], saw="size (60mm, 40mm, 4mm)"), expected,
             scorer="primary")
    for saw in ("bbox(plate) = min", "size", "at ( , , )"):
        with pytest.raises(VerdictError, match="must/size: a measure's 'saw' must hold at least one number"):
            validate(one_args(["measure", "parts/plate.py", "bbox(plate)"], saw=saw), expected, scorer="primary")
    # the rule is about measure: another command's fixed text, or a file quote, needs no number
    validate(one_args(["inspect", "parts/plate.py"], saw="plate  width="), expected, scorer="primary")
    validate(edit(lambda d: item_of(d, "must/size").update(evidence=[{"file": "parts/plate.py", "saw": "class Plate"}])),
             expected, scorer="primary")


@pytest.mark.parametrize("path", ["/other/parts/plate.py", "../other/parts/plate.py", "parts/../../x.py", "~/x.py",
                                  "/etc/hosts"])
def test_a_path_outside_the_project_is_refused_in_args(path, expected):
    with pytest.raises(VerdictError, match="must/size: .*outside the project"):
        validate(one_args(["measure", path, "1"]), expected, scorer="primary")


def test_an_expression_that_merely_contains_slashes_or_dots_is_not_a_path(expected):
    for fine in ("bbox(plate).size[0] / 2", "plate.holes[0].center", "1.5 * 2", "[0..2]"):
        validate(one_args(["measure", "parts/plate.py", fine]), expected, scorer="primary")


def test_a_test_takes_no_positional_argument(expected):
    validate(one_args(["test"]), expected, scorer="primary")
    validate(one_args(["test", "--determinism"]), expected, scorer="primary")
    for args in (["test", "project"], ["test", "parts/plate.py"], ["test", "--determinism", "extra"]):
        with pytest.raises(VerdictError, match=r"must/size: a test's 'args' is just \[\"test\"\]"):
            validate(one_args(args), expected, scorer="primary")


def test_a_file_must_be_relative_and_an_entry_must_be_one_kind(expected):
    for entry, fragment in (({"file": "/etc/passwd", "saw": "root"}, "relative"),
                            ({"file": "parts/plate.py", "args": ["build"], "saw": "ok"}, "not keys"),
                            ({"saw": "ok"}, "not keys"),
                            ({"args": [], "saw": "ok"}, "non-empty list"),
                            ({"args": ["measure", 3], "saw": "ok"}, "list of strings"),
                            ("a string", "must be an object")):
        bad = edit(lambda d: item_of(d, "must/size").update(evidence=[entry]))
        with pytest.raises(VerdictError, match=fragment):
            validate(bad, expected, scorer="primary")


def test_a_reason_is_required_and_a_gap_is_a_string_or_null(expected):
    with pytest.raises(VerdictError, match="must/size: reason"):
        validate(edit(lambda d: item_of(d, "must/size").update(reason=" ")), expected, scorer="primary")
    with pytest.raises(VerdictError, match="must/size: gap"):
        validate(edit(lambda d: item_of(d, "must/size").update(gap=3)), expected, scorer="primary")
    ok = edit(lambda d: item_of(d, "must/size").update(gap="a string is fine for a yes too"))
    validate(ok, expected, scorer="primary")


def test_a_class_outside_the_three_is_refused_and_n_a_may_be_a_check(expected):
    with pytest.raises(VerdictError, match="must/size: a no needs a class"):
        validate(edit(lambda d: item_of(d, "must/size").update(verdict="no", **{"class": "bad"})), expected,
                 scorer="primary")
    with pytest.raises(VerdictError, match="check/designing-for-fdm/walls: class must be null for a n/a"):
        validate(edit(lambda d: item_of(d, "check/designing-for-fdm/walls").update(**{"class": "author"})),
                 expected, scorer="primary")


def test_a_second_and_a_recheck_scorer_validate_under_their_own_name(expected):
    data = edit(lambda d: d.update(scorer="second"))
    assert validate(data, expected, scorer="second")["scorer"] == "second"
    with pytest.raises(VerdictError, match="scorer is 'second', expected 'recheck'"):
        validate(data, expected, scorer="recheck")


def test_a_recheck_verdict_covers_only_the_items_asked(expected):
    only = {"must/size": expected["must/size"]}
    data = edit(lambda d: d.update(items=[item_of(d, "must/size")], scorer="recheck"))
    assert [i["id"] for i in validate(data, only, scorer="recheck")["items"]] == ["must/size"]
    with pytest.raises(VerdictError, match="must/four-holes: not an item of this packet"):
        validate(edit(lambda d: d.update(scorer="recheck")), only, scorer="recheck")


# -- reproduces ---------------------------------------------------------------------------------------------

def test_reproduces_exactly():
    assert reproduces("size (60mm, 40mm, 4mm)", "bbox = min (0) max (1)  size (60mm, 40mm, 4mm)  at (0, 0, 2)")


def test_reproduces_ignores_whitespace_and_line_breaks():
    assert reproduces("size  (60mm,\n 40mm, 4mm)", "x size (60mm, 40mm,\n\n   4mm) y")
    assert reproduces("size (60mm,   40mm,\t4mm)", "size (60mm, 40mm, 4mm)")
    assert reproduces("size(60mm,40mm,4mm)", "size (60mm, 40mm, 4mm)")  # punctuation is its own token


def test_reproduces_numbers_within_a_millionth():
    assert reproduces("38.10mm", "tenon 38.1mm long")
    assert reproduces("38.1000000001mm", "38.1mm")  # 1e-9 difference
    assert not reproduces("38.101mm", "38.1mm")  # 1e-3 difference
    assert reproduces("1e3mm", "1000mm") and reproduces("-0.5", "-0.50")


def test_reproduces_refuses_tokens_out_of_order_and_missing_ones():
    assert not reproduces("(40mm, 60mm)", "(60mm, 40mm)")
    assert not reproduces("size (60mm, 40mm, 4mm, 9mm)", "size (60mm, 40mm, 4mm)")
    assert not reproduces("width 60mm", "depth 60mm")


BBOX = "bbox(plate) = min (-30mm, -20mm, 0mm)  max (30mm, 20mm, 4mm)  size (60mm, 40mm, 4mm)  at (0, 0, 2)"
HOLE = "plate.holes[0].center = (-24mm, -14mm, 2mm)  at (-24, -14, 2)"
VOLUME = "volume(plate) = 9427.97mm\u00b3  at (0, 0, 2)"
QUERY = "  plate #6  cylinder  area 46.4956mm\u00b2  center (-24mm, -14mm, 2mm)  tags plate.holes.wall"


@pytest.mark.parametrize("saw, output", [
    ("60mm", BBOX), ("size (60mm, 40mm, 4mm)", BBOX), ("(60mm, 40mm, 4mm)", BBOX), ("40mm, 4mm)", BBOX),
    ("min (-30mm, -20mm, 0mm)", BBOX), ("-30mm", BBOX), ("-24mm", HOLE), ("(-24mm, -14mm, 2mm)", HOLE),
    ("center = (-24mm", HOLE), ("at (0, 0, 2)", BBOX), ("9427.97mm\u00b3", VOLUME), ("volume(plate) = 9427.97", VOLUME),
    ("area 46.4956mm\u00b2", QUERY), ("cylinder area 46.4956mm\u00b2 center", QUERY),
    ("tags plate.holes.wall", QUERY), ("60mm by 40mm", "the plate is 60mm by 40mm by 4mm"),
    ("the holes are 6mm in from each edge", 'Assumed: the holes are 6mm in from each edge."""'),
    ("edge.", 'from each edge."""'), ("inset: Length = 6 * mm", "    inset: Length = 6 * mm  # from each edge"),
    ("4mm thick, PLA.", "Given: 60mm by 40mm, 4mm thick, PLA. Assumed"),
])
def test_natural_quotes_of_real_output_reproduce(saw, output):
    assert reproduces(saw, output), (saw, output)


@pytest.mark.parametrize("saw, output", [
    ("-30mm", "(30mm, 20mm)"), ("30mm", "(-30mm, 20mm)"), ("30mm", BBOX.replace("(30mm", "(-30mm")),
    ("-24mm", "(24mm, 14mm)"), ("(40mm, 60mm)", "(60mm, 40mm)"), ("size (60mm, 40mm, 5mm)", BBOX),
    ("60.001mm", BBOX), ("9427mm\u00b3", VOLUME), ("9427.97mm", VOLUME), ("60 mm", "60 m"),
    ("40mm 60mm", "size (60mm, 40mm"), ("mm", "60 cm"), ("x = 4", "x = 4.5"),
])
def test_what_is_not_there_does_not_reproduce(saw, output):
    assert not reproduces(saw, output), (saw, output)


def test_a_cubed_unit_is_one_word_and_a_sign_belongs_to_its_number():
    from evals.verdicts import _TOKEN
    assert _TOKEN.findall("9427.97mm\u00b3") == ["9427.97", "mm\u00b3"]
    assert _TOKEN.findall("(-24mm, 2e-3)") == ["(", "-24", "mm", ",", "2e-3", ")"]
    assert _TOKEN.findall("x-3 - 4") == ["x", "-3", "-", "4"]


def test_reproduces_refuses_an_empty_saw():
    assert not reproduces("", "anything at all")
    assert not reproduces("   \n", "anything at all")


def test_reproduces_finds_a_match_in_the_middle_of_a_long_output():
    output = "\n".join(f"line {i}: part{i} = {i}.5mm" for i in range(400)) + "\ntenon = 38.1mm\n" + "tail\n" * 50
    assert reproduces("tenon = 38.1mm", output)
    assert reproduces("line 200: part200 = 200.5mm\nline 201:", output)
    assert not reproduces("line 200: part200 = 201.5mm", output)


def test_reproduces_treats_a_digit_run_as_one_number():
    assert not reproduces("12", "1 2")  # "12" is one number; "1 2" are two
    assert reproduces("1 2", "1 2")


# -- rerun --------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def aicad() -> Aicad:
    return Aicad(list(AICAD_COMMAND))


@pytest.fixture(scope="module")
def project(tmp_path_factory) -> Path:
    return copy_project(tmp_path_factory.mktemp("rerun") / "project")


def one(entries, verdict="yes", ident="must/size"):
    return {"verdict": 1, "packet": "b1", "scorer": "primary",
            "items": [{"id": ident, "verdict": verdict, "class": None, "reason": "r", "gap": None,
                       "evidence": entries}]}


def test_a_measure_whose_saw_is_right_reproduces(aicad, project):
    verdict = one([{"args": ["measure", "parts/plate.py", "bbox(plate)"], "saw": "size (60mm, 40mm, 4mm)"}])
    done = rerun(verdict, aicad, project)
    item = done["items"][0]
    assert item["reproduced"] is True
    assert item["evidence"][0]["reran"] == {"exit": 0, "matched": True}


def test_a_measure_whose_number_is_wrong_does_not(aicad, project):
    verdict = one([{"args": ["measure", "parts/plate.py", "bbox(plate)"], "saw": "size (60mm, 40mm, 5mm)"}])
    item = rerun(verdict, aicad, project)["items"][0]
    assert item["reproduced"] is False
    assert item["evidence"][0]["reran"] == {"exit": 0, "matched": False}


def test_a_failing_command_records_its_exit_and_does_not_match(aicad, project):
    verdict = one([{"args": ["measure", "parts/plate.py", "no_such_thing"], "saw": "size (60mm"}])
    item = rerun(verdict, aicad, project)["items"][0]
    assert item["reproduced"] is False
    assert item["evidence"][0]["reran"]["exit"] not in (0, None)


def test_a_real_measure_bbox_and_query_line_reproduces_a_piece_of_it(aicad, project):
    cases = [(["measure", "parts/plate.py", "bbox(plate)"], "size (60mm, 40mm, 4mm)"),
             (["measure", "parts/plate.py", "bbox(plate)"], "60mm"),
             (["measure", "parts/plate.py", "plate.holes[0].center"], "(-24mm, -14mm, 2mm)"),
             (["measure", "parts/plate.py", "volume(plate)"], "mm\u00b3"),
             (["query", "parts/plate.py", "plate.holes"], "4 faces"),
             (["query", "parts/plate.py", "plate.holes"], "center (24mm, 14mm, 2mm)")]
    for args, saw in cases:
        item = rerun(one([{"args": args, "saw": saw}]), aicad, project)["items"][0]
        assert item["reproduced"] is True, (args, saw)


def test_an_override_variant_would_reproduce_but_is_never_run(aicad, project, expected):
    """The hole: `-o width=120mm` makes the output say 120mm. `validate` refuses it, so `rerun` never sees it."""
    bad = edit(lambda d: item_of(d, "must/size").update(evidence=[{
        "args": ["measure", "parts/plate.py", "bbox(plate)", "-o", "width=120mm"], "saw": "size (120mm, 40mm, 4mm)"}]))
    with pytest.raises(VerdictError, match="override"):
        validate(bad, expected, scorer="primary")
    direct = rerun(one(bad["items"][2]["evidence"]), aicad, project)["items"][0]
    assert direct["reproduced"] is True  # what the refusal protects against: the variant does print 120mm


def test_a_measure_of_a_path_outside_the_project_is_refused_before_it_runs(expected):
    bad = edit(lambda d: item_of(d, "must/size").update(evidence=[{
        "args": ["measure", "/elsewhere/parts/plate.py", "bbox(plate)"], "saw": "size (60mm"}]))
    with pytest.raises(VerdictError, match="outside the project"):
        validate(bad, expected, scorer="primary")


def test_a_saw_that_only_echoes_the_scorers_own_arguments_is_not_a_match(aicad, project):
    # the error message quotes the expression back; the claim is the expression itself
    entry = {"args": ["measure", "parts/plate.py", "no_such_thing"], "saw": "no_such_thing"}
    assert rerun(one([entry]), aicad, project)["items"][0]["evidence"][0]["reran"]["matched"] is False
    # the same claim about a number the model prints is a real match
    entry = {"args": ["measure", "parts/plate.py", "bbox(plate)"], "saw": "bbox(plate) = min (-30mm"}
    assert rerun(one([entry]), aicad, project)["items"][0]["evidence"][0]["reran"]["matched"] is True
    # a literal expression is echoed too: "120mm wide" proves nothing about the plate
    entry = {"args": ["measure", "parts/plate.py", "\"the plate is 120mm wide\""], "saw": "the plate is 120mm wide"}
    assert rerun(one([entry]), aicad, project)["items"][0]["reproduced"] is False


def test_a_build_that_fails_only_echoes_its_target_so_quoting_the_target_is_no_match(aicad, project):
    echo = {"args": ["build", "parts/nothing.py"], "saw": "parts/nothing.py"}
    assert rerun(one([echo], verdict="no"), aicad, project)["items"][0]["evidence"][0]["reran"] == {
        "exit": 1, "matched": False}
    cause = {"args": ["build", "parts/nothing.py"], "saw": "bad-target no such file"}  # what it says, not what was asked
    assert rerun(one([cause], verdict="no"), aicad, project)["items"][0]["reproduced"] is True


def test_a_measure_inspect_or_query_must_exit_zero_but_a_build_or_test_may_fail(aicad, project, tmp_path):
    # a failing measure whose error text is quoted: the scorer saw an error, which shows no value
    failing = {"args": ["measure", "parts/plate.py", "no_such_thing"], "saw": "unknown-path"}
    done = rerun(one([failing]), aicad, project)["items"][0]["evidence"][0]["reran"]
    assert done["exit"] == 1 and done["matched"] is False
    broken = copy_project(tmp_path / "broken")
    path = broken / "parts" / "plate.py"
    path.write_text(path.read_text().replace("self.body = Box", 'raise RuntimeError("boom"); self.body = Box'))
    for args in (["measure", "parts/plate.py", "bbox(plate)"], ["inspect", "parts/plate.py"],
                 ["query", "parts/plate.py", "plate"]):
        item = rerun(one([{"args": args, "saw": "RuntimeError: boom"}]), aicad, broken)["items"][0]
        assert item["evidence"][0]["reran"]["exit"] != 0 and item["reproduced"] is False, args
    # a build that fails is evidence of a no
    item = rerun(one([{"args": ["build", "parts/plate.py"], "saw": "RuntimeError: boom"}], verdict="no"),
                 aicad, broken)["items"][0]
    assert item["evidence"][0]["reran"]["exit"] != 0 and item["reproduced"] is True


def test_a_yes_cannot_rest_on_a_command_that_failed(aicad, project, tmp_path):
    broken = copy_project(tmp_path / "broken")
    path = broken / "parts" / "plate.py"
    path.write_text(path.read_text().replace("self.body = Box", 'raise RuntimeError("boom"); self.body = Box'))
    for args in (["build", "parts/plate.py"], ["test"]):
        entry = {"args": args, "saw": "RuntimeError: boom"}
        yes = rerun(one([entry], verdict="yes"), aicad, broken)["items"][0]
        no = rerun(one([entry], verdict="no"), aicad, broken)["items"][0]
        assert yes["evidence"][0]["reran"]["exit"] != 0 and yes["reproduced"] is False, args
        assert no["reproduced"] is True, args  # the same failing command still shows a no
    # a yes whose command succeeded is untouched
    ok = {"args": ["build", "parts/plate.py"], "saw": "plate width=60mm"}
    assert rerun(one([ok], verdict="yes"), aicad, project)["items"][0]["reproduced"] is True


def test_a_symlink_that_leaves_the_project_is_never_followed(aicad, project, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "plate.py").write_text((project / "parts" / "plate.py").read_text().replace("60 * mm", "120 * mm"))
    (outside / "project.toml").write_text((project / "project.toml").read_text())
    (outside / "parts").mkdir()
    (outside / "parts" / "plate.py").write_text((outside / "plate.py").read_text())
    link = project / "parts" / "link.py"
    link.symlink_to(outside / "plate.py")
    dirlink = project / "elsewhere"
    dirlink.symlink_to(outside, target_is_directory=True)
    inside = project / "parts" / "inside.py"
    inside.symlink_to(project / "parts" / "plate.py")  # a symlink within the project is fine
    try:
        for target in ("parts/link.py", "parts/link.py:Plate", "elsewhere/parts/plate.py"):
            entry = {"args": ["measure", target, "bbox(plate)"], "saw": "size (120mm, 40mm, 4mm)"}
            item = rerun(one([entry]), aicad, project)["items"][0]
            assert item["reproduced"] is False, target
            assert item["evidence"][0]["reran"] == {"exit": None, "matched": False,
                                                    "note": f"{target!r} leaves the project"}
        # without the guard the variant would have "reproduced": the outside file does say 120mm
        done = aicad.run(["measure", "parts/link.py", "bbox(plate)", "--root", str(project)])
        assert "120mm" in done.stdout
        entry = {"args": ["measure", "parts/inside.py", "bbox(plate)"], "saw": "size (60mm, 40mm, 4mm)"}
        assert rerun(one([entry]), aicad, project)["items"][0]["reproduced"] is True
    finally:
        for name in (link, dirlink, inside):
            name.unlink()


def test_a_test_runs_with_the_project_last(aicad, project):
    verdict = one([{"args": ["test"], "saw": "1 part passed"}])
    item = rerun(verdict, aicad, project)["items"][0]
    assert item["evidence"][0]["reran"] == {"exit": 0, "matched": True}


def test_a_file_quote_present_and_absent(aicad, project):
    present = one([{"file": "parts/plate.py", "saw": "inset: Length = 6 * mm"}])
    assert rerun(present, aicad, project)["items"][0]["evidence"][0]["reran"] == {"exit": None, "matched": True}
    absent = one([{"file": "parts/plate.py", "saw": "inset: Length = 9 * mm"}])
    assert rerun(absent, aicad, project)["items"][0]["reproduced"] is False
    missing = one([{"file": "parts/nothing.py", "saw": "x"}])
    assert rerun(missing, aicad, project)["items"][0]["evidence"][0]["reran"] == {"exit": None, "matched": False}


def test_a_file_outside_the_project_is_never_read(aicad, project, tmp_path):
    (tmp_path / "secret.txt").write_text("the secret text")
    link = project / "parts" / "escape.txt"
    link.symlink_to(tmp_path / "secret.txt")
    try:
        item = rerun(one([{"file": "parts/escape.txt", "saw": "the secret text"}]), aicad, project)["items"][0]
    finally:
        link.unlink()
    assert item["reproduced"] is False


def test_an_item_reproduces_only_when_every_entry_does(aicad, project):
    good = {"file": "parts/plate.py", "saw": "inset: Length = 6 * mm"}
    bad = {"file": "parts/plate.py", "saw": "inset: Length = 7 * mm"}
    assert rerun(one([good, good]), aicad, project)["items"][0]["reproduced"] is True
    assert rerun(one([good, bad]), aicad, project)["items"][0]["reproduced"] is False


def test_an_item_with_no_evidence_is_reproduced(aicad, project):
    item = rerun(one([], verdict="n/a", ident="check/x/y"), aicad, project)["items"][0]
    assert item["reproduced"] is True and item["evidence"] == []


def test_the_processed_valid_fixture_reproduces_completely_and_the_input_is_unchanged(aicad, project, expected):
    verdict = validate(load("valid"), expected, scorer="primary")
    before = copy.deepcopy(verdict)
    done = rerun(verdict, aicad, project)
    assert verdict == before
    assert [i["reproduced"] for i in done["items"]] == [True] * 6
    assert all("reran" in e for i in done["items"] for e in i["evidence"])
    json.dumps(done)


def test_rerun_uses_the_command_it_is_given_never_the_environment(project, tmp_path):
    seen = tmp_path / "seen"
    stub = tmp_path / "stub"
    stub.write_text(f"#!/bin/sh\necho \"$@\" > {seen}\necho 'size (1mm)'\n")
    stub.chmod(0o755)
    verdict = one([{"args": ["measure", "parts/plate.py", "x"], "saw": "size (1mm)"}])
    done = rerun(verdict, Aicad([str(stub)]), project)
    assert done["items"][0]["reproduced"] is True
    assert seen.read_text().split() == ["measure", "parts/plate.py", "x", "--root", str(project)]
