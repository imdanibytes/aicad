"""The verdict schema, the reproduction rule and the evidence re-run, on the fixture task and project. The
aicad command is the test's own interpreter; nothing here starts an agent."""
import copy
import json
from pathlib import Path

import pytest

from evals import tasks
from evals.aicad import Aicad
from evals.verdicts import (CLASSES, COMMANDS, VERDICT_FORMAT, VERDICTS, VerdictError, expected_items, reproduces,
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


def test_reproduces_numbers_within_a_millionth():
    assert reproduces("38.10mm", "tenon 38.1mm long")
    assert reproduces("38.1000000001mm", "38.1mm")  # 1e-9 difference
    assert not reproduces("38.101mm", "38.1mm")  # 1e-3 difference
    assert reproduces("1e3mm", "1000mm") and reproduces("-0.5", "-0.50")


def test_reproduces_refuses_tokens_out_of_order_and_missing_ones():
    assert not reproduces("(40mm, 60mm)", "(60mm, 40mm)")
    assert not reproduces("size (60mm, 40mm, 4mm, 9mm)", "size (60mm, 40mm, 4mm)")
    assert not reproduces("width 60mm", "depth 60mm")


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
