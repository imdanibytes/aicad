"""The per-session metrics (`evals.metrics`): iterations, regressions, calibration, attribution, check quality
and the whole session record. Records are made by hand, and each test says its expected numbers."""
import dataclasses
import json
import re
from pathlib import Path

import pytest

from evals import metrics, scoring
from evals.metrics import (SIGNALS, STATEFUL, attribution, calibration, card_measures, check_quality, iterations,
                           load_signals, regressions, session_metrics, signals_for)
from evals.model import HarnessError, Manifest
from evals.tasks import Signal, find_task
from evals.trace import read_trace

from .conftest import TASK_ROOT

RUNS = Path(__file__).parent / "fixtures" / "runs"
REPO = Path(__file__).resolve().parents[2]
A, B, C = "sha256:a", "sha256:b", "sha256:c"


def rec(command="build", target="parts/p.py", digest=A, *, ok=True, passed=(), failed=(), diags=(), skills=(),
        codes=None):
    """A trace record with the keys the metrics read. `diags` are `(code, level)` or `(code, level, allowed)`.
    `codes` (a check entry -> its code) is left out unless given, as in a trace from before M2e Task 12."""
    checks = {"passed": list(passed), "failed": list(failed)} | ({"codes": dict(codes)} if codes is not None else {})
    return {"trace": 1, "command": command, "target": target, "ok": ok, "source_hash": digest,
            "checks": checks, "skills": list(skills),
            "diagnostics": [{"code": d[0], "level": d[1], "path": "P", "allowed": d[2] if len(d) > 2 else False}
                            for d in diags]}


def skill_read(name):
    return rec("skill", name, None)


# -- iterations -------------------------------------------------------------------------------------------

def test_iterations_ignore_skill_reads_and_any_call_without_a_hash():
    assert iterations([skill_read("fitting-parts"), rec(digest=None, command="catalog")]) == 0
    assert iterations([skill_read("fitting-parts"), rec(digest=A)]) == 1  # the first build is the first cycle


def test_two_builds_of_one_hash_are_one_iteration():
    assert iterations([rec(digest=A), rec(digest=A), rec("test", ".", A)]) == 1


def test_an_edit_back_to_an_earlier_source_counts():
    assert iterations([rec(digest=A), rec(digest=B), rec(digest=A)]) == 3  # a, b, a


def test_a_session_with_no_calls_has_no_iterations():
    assert iterations([]) == 0


# -- regressions ------------------------------------------------------------------------------------------

def test_a_check_passing_then_failing_after_an_edit_is_one_of_one():
    records = [rec(digest=A, passed=["P: size", "P: holes"]), rec(digest=B, passed=["P: size"], failed=["P: holes"])]
    assert regressions(records) == (1, 1)


def test_a_failing_check_that_stays_failing_is_no_regression():
    records = [rec(digest=A, failed=["P: holes"]), rec(digest=B, failed=["P: holes"])]
    assert regressions(records) == (0, 1)


def test_an_ok_build_turning_into_an_error_is_a_regression():
    records = [rec(digest=A, ok=True), rec(digest=B, ok=False)]
    assert regressions(records) == (1, 1)


def test_an_error_that_is_fixed_is_not_a_regression():
    records = [rec(digest=A, ok=False), rec(digest=B, ok=True)]
    assert regressions(records) == (0, 1)


def test_two_targets_are_tracked_apart():
    # x passes `a` and y passes `b` at hash a. The edit to b is counted once, at its first call (x: fine). The
    # edit to c is y's first change: `b` passed before and fails now (1 of 2). The edit to d fails a check named
    # `b` on x, which never passed one of that name: y's state does not leak (still 1, of 3).
    records = [rec(target="x.py", digest=A, passed=["P: a"]),
               rec(target="y.py", digest=A, passed=["P: b"]),
               rec(target="x.py", digest=B, passed=["P: a"]),
               rec(target="y.py", digest=C, failed=["P: b"]),
               rec(target="x.py", digest="sha256:d", passed=["P: a"], failed=["P: b"])]
    assert regressions(records) == (1, 3)


def test_a_test_run_after_a_build_is_its_own_edit_observation():
    # the usual loop: build the part, test the project; edit; build, test. The edit shows on each target
    # on its own, so the project test's regression is seen (2 edits, 1 regression), not hidden behind the build
    records = [rec("build", "parts/x.py:P", A, passed=["P: a"]), rec("test", ".", A, passed=["P: a"]),
               rec("build", "parts/x.py:P", B, passed=["P: a"]), rec("test", ".", B, ok=False, failed=["P: a"])]
    assert regressions(records) == (1, 2)


def test_a_new_target_seen_first_after_an_edit_does_not_use_up_the_edit():
    # y.py is new after the edit (no earlier state: not an edit, not a regression); x.py then shows the edit
    records = [rec(target="x.py", digest=A, passed=["P: a"]),
               rec(target="y.py", digest=B, passed=["P: b"]),
               rec(target="x.py", digest=B, ok=False, failed=["P: a"])]
    assert regressions(records) == (1, 1)


def test_a_first_call_on_a_new_target_after_an_edit_is_not_an_edit():
    records = [rec(target="x.py", digest=A), rec(target="y.py", digest=B, ok=False)]
    assert regressions(records) == (0, 0)


def test_a_rebuild_with_no_edit_is_not_an_edit():
    records = [rec(digest=A, passed=["P: a"]), rec(digest=A, failed=["P: a"], ok=False)]
    assert regressions(records) == (0, 0)


def test_only_stateful_commands_are_tracked():
    assert {"build", "test", "inspect", "measure", "query", "render", "export", "review"} == STATEFUL
    records = [rec(digest=A, passed=["P: a"]), rec("compare", "x", B, ok=False), rec("skill", "s", None)]
    assert regressions(records) == (0, 0)


def test_a_session_with_no_edit_has_no_regressions():
    assert regressions([]) == (0, 0)
    assert regressions([rec(digest=A)]) == (0, 0)


def test_a_check_that_failed_before_and_passes_now_is_not_a_regression():
    records = [rec(digest=A, failed=["P: a"]), rec(digest=B, passed=["P: a"])]
    assert regressions(records) == (0, 1)


# -- calibration ------------------------------------------------------------------------------------------

REPORT = """# Plate (session x): fdm, pla

## Result

- **Matches the conventional design:** partially. The holes are too near the edge.

## Check items

One line for every Check item:

- `designing-an-object/intake`: **holds**. The docstring.
- `designing-an-object/loads`: **holds**. A load is stated.
- `designing-for-fdm/walls`: **holds**. 1.6mm.
- `designing-for-fdm/bridges`: **not applicable**. No bridges.
- `fitting-parts/reach`: **does not hold**. The reach is short.

## Measurements

- `not-an-item/here`: **holds**.
"""


def final(**verdicts):
    return {"check/" + k.replace("__", "/").replace("_", "-"): {"verdict": v} for k, v in verdicts.items()}


def test_calibration_counts_claimed_holds_the_scorer_judged_and_those_that_agreed():
    out = calibration(REPORT, final(designing_an_object__intake="yes", designing_an_object__loads="no",
                                    designing_for_fdm__walls="no"))
    # three holds were judged (yes, no, no): one agreed
    assert out == {"claimed_holds": 3, "agreed": 1, "precision": pytest.approx(1 / 3, abs=1e-3),
                   "claimed_conventional": "partially"}


def test_an_item_the_scorer_judged_not_applicable_is_left_out():
    out = calibration(REPORT, final(designing_an_object__intake="yes", designing_an_object__loads="yes",
                                    designing_for_fdm__walls="n/a"))
    assert (out["claimed_holds"], out["agreed"], out["precision"]) == (2, 2, 1.0)


def test_an_item_the_agent_marked_holds_but_the_scorer_never_saw_is_left_out():
    out = calibration(REPORT, final(designing_an_object__intake="yes"))  # loads, walls: no verdict
    assert (out["claimed_holds"], out["agreed"]) == (1, 1)


def test_only_lines_under_check_items_count_and_only_holds_claims():
    # `fitting-parts/reach` does not hold and `designing-for-fdm/bridges` is n/a: neither is a claimed hold
    out = calibration(REPORT, final(fitting_parts__reach="no", designing_for_fdm__bridges="yes"))
    assert out["claimed_holds"] == 0


def test_a_report_with_no_check_items_section_has_no_precision():
    out = calibration("# Plate\n\n## Result\n\n- **Matches the conventional design:** yes\n", final())
    assert out == {"claimed_holds": 0, "agreed": 0, "precision": None, "claimed_conventional": "yes"}


def test_an_item_written_with_its_check_prefix_is_still_read():
    report = "## Check items\n\n- `check/designing-an-object/intake`: **holds**. The docstring.\n"
    out = calibration(report, final(designing_an_object__intake="yes"))
    assert (out["claimed_holds"], out["agreed"]) == (1, 1)


def test_no_conventional_claim_is_none_and_an_empty_report_is_all_none():
    out = calibration("", {})
    assert out == {"claimed_holds": 0, "agreed": 0, "precision": None, "claimed_conventional": None}


# -- the table of signals ---------------------------------------------------------------------------------

def test_the_shipped_table_loads_and_names_real_skills_items_and_codes():
    table = load_signals()
    assert SIGNALS.name == "signals.toml" and table
    skills = {}
    for md in sorted((REPO / "src" / "aicad" / "skills").glob("*/SKILL.md")):
        skills[md.parent.name] = set(re.findall(r"^- \[ \] ([a-z0-9-]+):", md.read_text(encoding="utf-8"), re.M))
    source = "".join(p.read_text(encoding="utf-8") for p in (REPO / "src" / "aicad").glob("*.py"))
    for key, entry in table.items():
        skill, _, item = key.partition("/")
        assert item in skills.get(skill, ()), f"{key} is not a Check item of a skill"
        assert set(entry) <= {"codes", "checks", "warnings"}
        for code in entry.get("codes", []):
            assert f'"{code}"' in source, f"{key}: no diagnostic code {code}"


def test_a_bad_table_is_refused_with_its_path_and_key(tmp_path):
    for body in ['["a/b"]\ncodez = ["x"]\n', '["a/b"]\ncodes = "x"\n', '["a/b"]\nwarnings = "yes"\n',
                 '["a/b"]\nchecks = [1]\n', 'x = 1\n', 'not toml [\n']:
        path = tmp_path / "s.toml"
        path.write_text(body)
        with pytest.raises(HarnessError, match="s.toml"):
            load_signals(path)


def test_a_table_is_read_from_its_file(tmp_path):
    path = tmp_path / "s.toml"
    path.write_text('["fitting-parts/reach"]\ncodes = ["opening-too-small"]\nwarnings = true\n')
    assert load_signals(path) == {"fitting-parts/reach": {"codes": ["opening-too-small"], "warnings": True}}


# -- signals_for ------------------------------------------------------------------------------------------

TABLE = {"fitting-parts/reach": {"codes": ["opening-too-small"]},
         "housing-electronics/walls": {"codes": ["thin-wall"], "checks": ["min_wall"]},
         "designing-an-object/checks-pass": {"checks": ["*"], "warnings": True}}


@pytest.fixture(scope="module")
def plate():
    return find_task("held-out/plate", TASK_ROOT)


@pytest.fixture(scope="module")
def wider():
    return find_task("modification/plate_wider", TASK_ROOT)


def test_a_check_item_is_pointed_at_by_its_skill_and_by_its_table_entry(plate):
    assert signals_for("check/housing-electronics/walls", plate, TABLE) == [
        Signal("skill", "housing-electronics/walls"), Signal("code", "thin-wall"), Signal("check", "min_wall")]
    assert signals_for("check/designing-an-object/checks-pass", plate, TABLE) == [
        Signal("skill", "designing-an-object/checks-pass"), Signal("check", "*"), Signal("warning", "*")]


def test_a_check_item_with_no_table_entry_is_pointed_at_by_its_skill_alone(plate):
    assert signals_for("check/making-joints/corner-joint", plate, TABLE) == [
        Signal("skill", "making-joints/corner-joint")]


def test_a_must_have_is_pointed_at_by_its_reference_signals(plate, wider):
    assert signals_for("must/four-holes", plate, TABLE) == [Signal("check", "holes clear"),
                                                            Signal("skill", "designing-for-fdm/walls")]
    assert signals_for("must/holes-stay-put", wider, TABLE) == [Signal("skill", "fitting-parts")]
    assert signals_for("must/size", plate, TABLE) == []  # a must-have with no Signals line


def test_a_keep_has_no_signals(wider):
    assert signals_for("keep/holes-fixed", wider, TABLE) == []


def test_an_item_the_task_does_not_have_is_an_error(plate):
    with pytest.raises(HarnessError, match="must/nope"):
        signals_for("must/nope", plate, TABLE)
    with pytest.raises(HarnessError, match="check/oops"):
        signals_for("check/oops", plate, TABLE)


# -- attribution ------------------------------------------------------------------------------------------

def no(cls="guidance", gap="what aicad could have said"):
    return {"verdict": "no", "class": cls, "gap": gap}


def test_a_signal_fixed_by_an_edit_and_gone_from_the_final_build_is_acted(plate):
    records = [skill_read("fitting-parts"),
               rec(digest=A, diags=[("opening-too-small", "error")], skills=["fitting-parts"]),
               rec(digest=B, skills=["fitting-parts"]),
               rec("test", ".", B, skills=[])]
    [row] = attribution({"check/fitting-parts/reach": no()}, records, plate, TABLE)
    assert row == {"item": "check/fitting-parts/reach", "class": "guidance", "signal": "acted",
                   "pointers": [{"call": 2, "command": "build", "signal": "code opening-too-small"},
                                {"call": 3, "command": "build", "signal": "skill fitting-parts/reach"}],
                   "skill_read": True, "gap": "what aicad could have said"}


def test_the_same_signal_never_edited_is_ignored(plate):
    records = [rec(digest=A, diags=[("opening-too-small", "error")], skills=["fitting-parts"]),
               rec(digest=A, diags=[("opening-too-small", "error")], skills=["fitting-parts"])]
    [row] = attribution({"check/fitting-parts/reach": no()}, records, plate, TABLE)
    assert row["signal"] == "ignored"
    assert row["skill_read"] is False  # the skill was listed and never read


def test_an_edit_that_leaves_the_signal_standing_is_ignored(plate):
    records = [rec(digest=A, diags=[("opening-too-small", "error")]),
               rec(digest=B, diags=[("opening-too-small", "error")])]
    [row] = attribution({"check/fitting-parts/reach": no()}, records, plate, TABLE)
    assert row["signal"] == "ignored"


def test_an_allowed_diagnostic_does_not_point(plate):
    records = [rec(digest=A, diags=[("opening-too-small", "error", True)])]  # allowed: no skill listed either
    [row] = attribution({"check/fitting-parts/reach": no()}, records, plate, TABLE)
    assert row["signal"] == "none" and row["pointers"] == []


def test_a_must_have_whose_signals_match_nothing_is_none_with_the_gap(plate):
    records = [rec(digest=A, passed=["P: size"], diags=[("potential-overhang", "warning")],
                   skills=["designing-an-object"])]
    [row] = attribution({"must/four-holes": no("language", "aicad has no hole pattern helper")}, records, plate, TABLE)
    assert row == {"item": "must/four-holes", "class": "language", "signal": "none", "pointers": [],
                   "skill_read": False, "gap": "aicad has no hole pattern helper"}


def test_a_failed_check_points_by_its_name_prefix(plate):
    records = [rec(digest=A, failed=["Plate: holes clear of the edge"]),
               rec(digest=B, passed=["Plate: holes clear of the edge"])]
    [row] = attribution({"must/four-holes": no()}, records, plate, TABLE)
    assert row["signal"] == "acted"
    assert row["pointers"] == [{"call": 1, "command": "build", "signal": "check holes clear"}]


def test_a_passing_check_does_not_point(plate):
    records = [rec(digest=A, passed=["Plate: holes clear of the edge"])]
    [row] = attribution({"must/four-holes": no()}, records, plate, TABLE)
    assert row["signal"] == "none"


def test_a_star_check_signal_and_a_warning_signal(plate):
    table = {"designing-an-object/checks-pass": {"checks": ["*"], "warnings": True}}
    item = {"check/designing-an-object/checks-pass": no()}
    [row] = attribution(item, [rec(digest=A, failed=["P: anything"])], plate, table)
    assert row["signal"] == "ignored" and row["pointers"][0]["signal"] == "check *"
    [row] = attribution(item, [rec(digest=A, diags=[("thin-wall", "warning")])], plate, table)
    assert row["pointers"][0]["signal"] == "warning *" and row["signal"] == "ignored"
    [row] = attribution(item, [rec(digest=A, diags=[("thin-wall", "warning", True)])], plate, table)
    assert row["signal"] == "none"
    # an unallowed error is not a warning
    [row] = attribution(item, [rec(digest=A, diags=[("thin-wall", "error")])], plate, table)
    assert row["signal"] == "none"


def test_a_skill_only_signal_is_acted_once_an_edit_follows(plate):
    item = {"check/making-joints/corner-joint": no()}
    pointing = rec(digest=A, skills=["making-joints"])
    assert attribution(item, [pointing, rec(digest=B, skills=["making-joints"])], plate, TABLE)[0]["signal"] == "acted"
    found = attribution(item, [pointing, rec(digest=A, skills=["making-joints"])], plate, TABLE)
    assert found[0]["signal"] == "ignored"


def test_skill_read_is_true_when_a_skill_record_reads_the_skill_or_a_resource_or_its_example(plate):
    item = {"check/making-joints/corner-joint": no()}
    base = [rec(digest=A, skills=["making-joints"])]
    for target in ("making-joints", "making-joints/joints.md", "making-joints/example"):
        assert attribution(item, [skill_read(target), *base], plate, TABLE)[0]["skill_read"] is True
    for target in ("", "making-joints-extra", "fitting-parts"):  # the index, a longer name, another skill
        assert attribution(item, [skill_read(target), *base], plate, TABLE)[0]["skill_read"] is False


def test_skill_read_is_null_without_a_skill_signal(plate):
    [row] = attribution({"must/size": no("author", None)}, [rec(digest=A)], plate, TABLE)
    assert row["skill_read"] is None and row["gap"] is None


def test_only_the_items_judged_no_are_attributed_in_the_order_given(plate):
    items = {"must/four-holes": {"verdict": "yes", "class": None, "gap": None},
             "must/size": no("author", None),
             "check/making-joints/corner-joint": {"verdict": "n/a", "class": None, "gap": None},
             "must/edge-distance": no()}
    rows = attribution(items, [rec(digest=A)], plate, TABLE)
    assert [r["item"] for r in rows] == ["must/size", "must/edge-distance"]


# -- check quality ----------------------------------------------------------------------------------------

def test_check_quality_from_a_strict_block():
    gates = {"strict": {"checks": 12, "tested": 11, "never_fail": 3, "rebuilds": 40}}
    assert check_quality(gates) == {"checks": 12, "tested": 11, "never_fail": 3,
                                    "share": pytest.approx(3 / 11, abs=1e-3)}


def test_check_quality_is_null_without_a_strict_measurement():
    assert check_quality({"strict": None}) is None
    assert check_quality({}) is None


def test_check_quality_with_nothing_tested_has_no_share():
    gates = {"strict": {"checks": 2, "tested": 0, "never_fail": 0, "rebuilds": 0}}
    assert check_quality(gates)["share"] is None


def test_a_failed_strict_measurement_says_it_failed_and_is_not_no_checks():
    note = "no test reply: aicad: error: unrecognized arguments: --strict"
    gates = {"strict": {"checks": 0, "tested": 0, "never_fail": 0, "rebuilds": 0, "note": note}}
    assert check_quality(gates) == {"checks": 0, "tested": 0, "never_fail": 0, "share": None, "failed": note}


def test_a_malformed_strict_block_is_refused():
    for strict in ("yes", {"checks": 1}, {"checks": 1, "tested": "x", "never_fail": 0}):
        with pytest.raises(HarnessError, match="strict"):
            check_quality({"strict": strict})


# -- the card measures (M2e Task 12) ----------------------------------------------------------------------

RULE = "follows-rule"
HOLES = "vesa MIS-D 100: holes on a 100mm square"
CLEAR = "vesa MIS-D 100: holes clear an M4 screw"
REACH = "vesa MIS-D 100: screws reach 6mm"
PITCH = "nema_motor NEMA 17: bolt circle 31mm"
SPECS = {"vesa": "vesa MIS-D 100", "nema_motor": "nema_motor NEMA 17"}


def failing(*names, path="bracket", command="build", digest=A, code=RULE):
    """A record in which each of `names` fails with `code` (a card rule's own failure by default)."""
    entries = [f"{path}: {n}" for n in names]
    return rec(command, digest=digest, failed=entries, codes={e: code for e in entries})


def gates_with(follows=(), passed=(), failed=(), path="bracket"):
    """`gates.json` as `gate` writes it since M2e Task 12: the cards the final build's tree follows, and its card
    rules' checks."""
    return {"build": {"passed": True, "follows": [{"card": c, "spec": SPECS.get(c, f"{c} spec")} for c in follows],
                      "follows_checks": {"passed": [f"{path}: {n}" for n in passed],
                                         "failed": [f"{path}: {n}" for n in failed]}}}


@pytest.fixture
def carded(plate):
    return dataclasses.replace(plate, cards=("vesa", "wood_screws"))


def test_the_card_measures_of_a_session_that_followed_a_card_and_fixed_one_rule(carded):
    records = [failing(HOLES, CLEAR), failing(CLEAR, digest=B), rec(digest=C, passed=[f"bracket: {HOLES}"],
                                                                    codes={f"bracket: {HOLES}": RULE})]
    out = card_measures(carded, gates_with(["vesa"], passed=[HOLES], failed=[CLEAR]), records)
    assert out == {"cards_applicable": ["vesa", "wood_screws"], "cards_followed": ["vesa"],
                   "follows_failed_last": [CLEAR], "follows_failed_seen": [HOLES, CLEAR], "follows_fixed": [HOLES]}


def test_a_failure_whose_rule_is_gone_from_the_final_build_is_not_fixed(carded):
    # the agent dropped the follows(): the rule is neither failing nor passing at the end
    out = card_measures(carded, gates_with([]), [failing(HOLES)])
    assert out["follows_failed_seen"] == [HOLES] and out["follows_fixed"] == [] and out["follows_failed_last"] == []
    assert out["cards_followed"] == []


def test_a_rule_that_raised_is_known_by_its_name_and_counts_when_fixed(carded):
    # a rule that raised fails with its error's code (or none, through `on_error`): it is the final build's rule
    records = [failing(HOLES, code="not-measurable"), failing(CLEAR, code="bad-card", digest=B),
               failing(REACH, code=None, digest=C)]
    out = card_measures(carded, gates_with(["vesa"], passed=[HOLES, CLEAR, REACH]), records)
    assert out["follows_failed_seen"] == [HOLES, CLEAR, REACH] and out["follows_fixed"] == [HOLES, CLEAR, REACH]


def test_a_rule_that_raised_and_still_fails_is_seen_and_not_fixed(carded):
    records = [failing(HOLES, code="not-measurable"), failing(HOLES, code="not-measurable", digest=B)]
    out = card_measures(carded, gates_with(["vesa"], failed=[HOLES]), records)
    assert out["follows_failed_seen"] == [HOLES] and out["follows_failed_last"] == [HOLES]
    assert out["follows_fixed"] == []


def test_a_rule_of_a_followed_spec_is_known_by_its_prefix_though_gone_from_the_final_build(carded):
    # the final build follows vesa MIS-D 100 but no longer has this rule's check: seen, not fixed
    out = card_measures(carded, gates_with(["vesa"]), [failing(REACH, code="not-measurable")])
    assert out["follows_failed_seen"] == [REACH] and out["follows_fixed"] == []


def test_an_ordinary_failed_check_is_not_a_card_rule(carded):
    records = [rec(failed=["bracket: width at least 30mm"], codes={}), rec(failed=["bracket: vesa-ish: x"])]
    out = card_measures(carded, gates_with(["vesa"], passed=[HOLES]), records)
    assert out["follows_failed_seen"] == []


def test_every_record_that_carries_checks_counts(carded):
    records = [failing(HOLES, command=command, digest=d) for command, d in
               (("measure", A), ("render", B), ("export", C), ("inspect", A), ("query", B), ("test", C))]
    records.append(failing(CLEAR, command="query", path="kit.bracket"))
    out = card_measures(carded, gates_with(["vesa"], passed=[HOLES, CLEAR]), records)
    assert out["follows_failed_seen"] == [HOLES, CLEAR] and out["follows_fixed"] == [HOLES, CLEAR]


def test_a_check_is_identified_by_its_name_whatever_part_path_it_was_built_under(carded):
    # failed when the bracket was built alone, passes in the final build of the kit it sits in; seen once
    records = [failing(HOLES, path="bracket"), failing(HOLES, path="kit.bracket", digest=B)]
    out = card_measures(carded, gates_with(["vesa"], passed=[HOLES], path="kit.bracket"), records)
    assert out["follows_failed_seen"] == [HOLES] and out["follows_fixed"] == [HOLES]


def test_cards_followed_are_every_card_the_tree_follows_each_once_sorted(carded):
    gates = gates_with(["vesa", "nema_motor"])
    gates["build"]["follows"].append({"card": "vesa", "spec": "vesa MIS-D 75"})
    assert card_measures(carded, gates, [])["cards_followed"] == ["nema_motor", "vesa"]


def test_a_baselines_session_has_no_card_measures_and_does_not_fail(plate, carded):
    # a checkout without cards: its trace has no codes and its gates.json (or an older one) no follows
    records = [rec(failed=["bracket: width"]), rec(digest=B)]
    for gates in ({"build": {"passed": True}}, {"build": {"passed": False, "note": "no JSON reply"}}, {}):
        out = card_measures(carded, gates, records)
        assert out == {"cards_applicable": ["vesa", "wood_screws"], "cards_followed": [], "follows_failed_last": [],
                       "follows_failed_seen": [], "follows_fixed": []}
    assert card_measures(plate, {}, [])["cards_applicable"] == []  # an uncarded task


# -- a whole session --------------------------------------------------------------------------------------

EXAMPLE_KEYS = {"session", "task", "set", "attempt", "gates", "success", "must_haves", "check_items", "iterations",
                "regressions", "edits", "regression_rate", "cost", "calibration", "attribution", "check_quality",
                "trace", "cards_applicable", "cards_followed", "follows_failed_last", "follows_failed_seen",
                "follows_fixed"}


def canned(run, session):
    """Everything `session_metrics` takes, read from a canned run."""
    rd = RUNS / run
    manifest = Manifest.load(rd / "manifest.json")
    entry = manifest.entry(session)
    sdir = rd / "sessions" / session
    log = read_trace(sdir / "trace.jsonl")
    return dict(entry=entry, task=find_task(entry.task, TASK_ROOT),
                gates=json.loads((sdir / "gates.json").read_text()), final=scoring.final_items(rd, entry),
                records=log.records, report=(sdir / "report.md").read_text(),
                usage=json.loads((sdir / "usage.json").read_text()), table=load_signals(), bad_lines=log.bad_lines)


def test_a_session_record_holds_every_key_of_the_design():
    out = session_metrics(**canned("2026-01-01-baseline", "plate-2"))
    assert set(out) == EXAMPLE_KEYS | {"state"}
    assert out["state"] == "scored"
    assert (out["session"], out["task"], out["set"], out["attempt"]) == ("plate-2", "held-out/plate", "held-out", 2)
    assert out["gates"] == {"build": True, "test": True, "export": True, "determinism": True, "passed": True}
    json.dumps(out)  # it goes into results.json


def test_plate_2s_numbers_worked_out_by_hand():
    out = session_metrics(**canned("2026-01-01-baseline", "plate-2"))
    # three must-haves, one yes (four-holes); three Check items, one yes (intake); the loads and walls are no
    assert out["success"] is False
    assert out["must_haves"] == {"met": 1, "total": 3, "fraction": 0.333}
    assert out["check_items"] == {"held": 1, "applicable": 3, "fraction": 0.333}
    # hashes a, b: 2 iterations; the second build broke `holes`, which passed in the first: 1 of 1 edits
    assert (out["iterations"], out["regressions"], out["edits"], out["regression_rate"]) == (2, 1, 1, 1.0)
    assert out["cost"] == {"tokens": 120000, "tool_uses": 55, "wall_ms": 900000}
    # the report claims three holds; the scorer agreed with one (intake)
    assert out["calibration"] == {"claimed_holds": 3, "agreed": 1, "precision": 0.333,
                                  "claimed_conventional": "partially"}
    assert out["check_quality"] is None
    assert out["trace"] == {"calls": 4, "bad_lines": 0}
    rows = {r["item"]: r for r in out["attribution"]}
    assert list(rows) == ["must/edge-distance", "must/size", "check/designing-an-object/loads",
                          "check/designing-for-fdm/walls"]
    # thin-wall and min_wall pointed from the first build, an edit came, the final measure still has both
    assert rows["must/edge-distance"]["signal"] == "ignored"
    assert rows["must/size"]["signal"] == "none" and rows["must/size"]["gap"].startswith("A size given")
    # the skill was listed, and an edit followed; no code or check signal exists for it in the table
    assert rows["check/designing-an-object/loads"]["signal"] == "acted"
    assert rows["check/designing-an-object/loads"]["skill_read"] is True
    assert rows["check/designing-for-fdm/walls"]["signal"] == "ignored"
    assert rows["check/designing-for-fdm/walls"]["skill_read"] is False


def test_a_clean_session_succeeds_and_counts_the_bad_trace_line():
    out = session_metrics(**canned("2026-01-01-baseline", "plate-1"))
    # three of three must-haves, two of two applicable Check items (walls is n/a)
    assert out["success"] is True
    assert out["must_haves"] == {"met": 3, "total": 3, "fraction": 1.0}
    assert out["check_items"] == {"held": 2, "applicable": 2, "fraction": 1.0}
    assert out["attribution"] == []
    assert out["calibration"]["precision"] == 1.0
    assert (out["iterations"], out["regressions"], out["edits"], out["regression_rate"]) == (2, 0, 1, 0.0)
    assert out["trace"] == {"calls": 4, "bad_lines": 1}


def test_a_modification_session_counts_its_keeps_among_the_must_haves():
    out = session_metrics(**canned("2026-01-01-baseline", "plate_wider-1"))
    assert out["must_haves"] == {"met": 4, "total": 4, "fraction": 1.0}  # two must-haves and two keeps
    assert out["success"] is True and out["set"] == "modification"


def test_no_edit_means_a_null_regression_rate():
    args = canned("2026-01-01-baseline", "plate-1")
    args["records"] = [rec(digest=A)]
    assert session_metrics(**args)["regression_rate"] is None


def test_a_failing_gate_is_an_unsuccessful_session_whatever_the_verdicts_say():
    args = canned("2026-01-01-baseline", "plate-1")
    args["gates"] = {**args["gates"], "passed": False, "test": {"passed": False}}
    out = session_metrics(**args)
    assert out["success"] is False and out["gates"]["test"] is False and out["gates"]["passed"] is False


def test_one_applicable_check_item_that_is_no_stops_success_even_with_every_must_have_met():
    args = canned("2026-01-01-baseline", "plate-1")
    args["final"] = {**args["final"],
                     "check/designing-an-object/loads": {"verdict": "no", "class": "guidance", "gap": "x"}}
    out = session_metrics(**args)
    assert out["must_haves"]["met"] == out["must_haves"]["total"] == 3
    assert out["success"] is False  # Decision 31
    assert out["check_items"] == {"held": 1, "applicable": 2, "fraction": 0.5}


def test_a_keep_that_is_no_stops_success():
    args = canned("2026-01-01-baseline", "plate_wider-1")
    args["final"] = {**args["final"], "keep/holes-fixed": {"verdict": "no", "class": "author", "gap": None}}
    out = session_metrics(**args)
    assert out["success"] is False and out["must_haves"]["met"] == 3


def test_a_session_whose_check_items_are_all_not_applicable_has_a_null_fraction():
    args = canned("2026-01-01-baseline", "plate-1")
    args["final"] = {k: ({**v, "verdict": "n/a", "class": None} if k.startswith("check/") else v)
                     for k, v in args["final"].items()}
    out = session_metrics(**args)
    assert out["check_items"] == {"held": 0, "applicable": 0, "fraction": None}
    assert out["success"] is True


def test_check_quality_goes_into_the_record():
    args = canned("2026-01-01-baseline", "plate-1")
    args["gates"] = {**args["gates"], "strict": {"checks": 4, "tested": 4, "never_fail": 1, "rebuilds": 16}}
    assert session_metrics(**args)["check_quality"] == {"checks": 4, "tested": 4, "never_fail": 1, "share": 0.25}


def test_the_card_measures_go_into_the_record():
    args = canned("2026-01-01-baseline", "plate-1")
    out = session_metrics(**args)  # an uncarded task, a checkout with no cards
    assert (out["cards_applicable"], out["cards_followed"], out["follows_failed_last"], out["follows_failed_seen"],
            out["follows_fixed"]) == ([], [], [], [], [])
    args["task"] = dataclasses.replace(args["task"], cards=("vesa",))
    args["gates"] = {**args["gates"], **gates_with(["vesa"], passed=[HOLES])}
    args["records"] = args["records"] + [failing(HOLES, digest=C)]
    out = session_metrics(**args)
    assert out["cards_applicable"] == ["vesa"] and out["cards_followed"] == ["vesa"]
    assert out["follows_failed_seen"] == out["follows_fixed"] == [HOLES]


def test_a_usage_file_missing_a_number_is_refused():
    args = canned("2026-01-01-baseline", "plate-1")
    args["usage"] = {"tokens": 1}
    with pytest.raises(HarnessError, match="usage"):
        session_metrics(**args)
