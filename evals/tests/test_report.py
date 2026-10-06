"""Run results, the adoption rule, stacking, the worst tasks, the headline, the noise statistic, `REPORT.md`, the
bar and the four commands. The canned runs are in `fixtures/runs/`: a baseline of four sessions (three scored,
one `failed` with stale files left behind) and a review arm (three scored, one still `ran`)."""
import dataclasses
import json
import math
import shutil
from pathlib import Path

import pytest

from evals import __main__ as cli
from evals import model, report, tasks
from evals.model import HarnessError, Manifest
from evals.report import (Adoption, ArmStats, adopt, arm_stats, arm_task_note, bootstrap_interval, card_figures,
                          fisher_exact, freeze, headline, noise_for, report_text, results_for, select_worst, stack,
                          worst_tasks)

from .conftest import TASK_ROOT

FIXTURES = Path(__file__).parent / "fixtures" / "runs"
BASELINE, REVIEW = "2026-01-01-baseline", "2026-01-02-review"
PLATE, WIDER = "held-out/plate", "modification/plate_wider"


def results(run, root=FIXTURES):
    rd = Path(root) / run
    return results_for(Manifest.load(rd / "manifest.json"), rd, task_root=TASK_ROOT)


@pytest.fixture
def runs_copy(tmp_path):
    """The canned runs, copied where a test may change and write them."""
    dest = tmp_path / "runs"
    shutil.copytree(FIXTURES, dest)
    return dest


def edit_json(path, change):
    data = json.loads(Path(path).read_text())
    change(data)
    Path(path).write_text(json.dumps(data, indent=2))


def session(task, met, total, *, success=False, state="scored", tokens=1000, set_=None, mfrac=None):
    """A session record, with only what the report functions read."""
    return {"session": f"{task.split('/')[1]}-x", "task": task, "set": set_ or task.split("/")[0], "state": state,
            "success": success, "must_haves": {"met": met, "total": total, "fraction": met / total},
            "cost": {"tokens": tokens, "tool_uses": 1, "wall_ms": 1}}


# -- the adoption rule ------------------------------------------------------------------------------------

BASE = ArmStats(sessions=12, successes=4, must_met=60, must_total=100, tokens_mean=1000.0)


def arm(successes=4, must_met=60, tokens=1000.0, sessions=12, must_total=100):
    return ArmStats(sessions, successes, must_met, must_total, tokens)


def test_arm_stats_is_frozen_and_has_a_must_fraction():
    assert BASE.must_fraction == 0.6
    assert ArmStats(0, 0, 0, 0, 0.0).must_fraction == 0.0
    with pytest.raises(dataclasses.FrozenInstanceError):
        BASE.successes = 5


def test_two_more_successes_ship():
    out = adopt(arm(successes=6), BASE)
    assert out.ships and out.quality and out.cost and out.success_gain == 2


def test_exactly_plus_two_ships_and_plus_one_alone_does_not():
    assert adopt(arm(successes=6), BASE).ships
    assert not adopt(arm(successes=5), BASE).ships


def test_one_more_success_and_twelve_points_of_must_haves_ships():
    out = adopt(arm(successes=5, must_met=72), BASE)
    assert out.ships and out.must_gain == pytest.approx(0.12)


def test_twelve_points_with_one_fewer_success_does_not_ship():
    out = adopt(arm(successes=3, must_met=72), BASE)
    assert not out.ships and not out.quality and out.cost


def test_twelve_points_with_no_change_in_successes_ships():
    assert adopt(arm(successes=4, must_met=72), BASE).ships


def test_nine_points_with_no_change_does_not_ship():
    assert not adopt(arm(successes=4, must_met=69), BASE).ships


def test_exactly_ten_points_ships_though_floating_point_says_a_hair_less():
    assert 0.70 - 0.60 < 0.10  # why the rule compares exactly
    assert adopt(arm(successes=4, must_met=70), BASE).ships


def test_two_more_successes_at_tokens_times_1_6_does_not_ship():
    out = adopt(arm(successes=6, tokens=1600.0), BASE)
    assert out.quality and not out.cost and not out.ships and out.token_ratio == pytest.approx(1.6)


def test_exactly_times_1_5_ships():
    out = adopt(arm(successes=6, tokens=1500.0), BASE)
    assert out.cost and out.ships and out.token_ratio == 1.5


def test_a_baseline_with_no_tokens_cannot_be_compared_and_does_not_ship():
    out = adopt(arm(successes=8), ArmStats(12, 4, 60, 100, 0.0))
    assert out.token_ratio == math.inf and not out.cost and not out.ships


def test_tokens_just_over_1_5_times_do_not_ship():
    assert not adopt(arm(successes=6, tokens=1500.1), BASE).ships  # x1.5001
    assert adopt(arm(successes=6, tokens=1500.0), BASE).ships


def test_must_haves_are_compared_across_different_totals():
    # the arm's 60 must-haves against the baseline's 100: 42/60 = 70% against 60% is exactly 10 points
    base = ArmStats(12, 4, 60, 100, 1000.0)
    assert adopt(ArmStats(12, 4, 42, 60, 1000.0), base).ships  # +10 points, +0 successes
    assert not adopt(ArmStats(12, 4, 41, 60, 1000.0), base).ships  # 68.3%: +8.3 points
    assert adopt(ArmStats(12, 4, 45, 60, 1000.0), base).ships  # 75%
    assert not adopt(ArmStats(12, 3, 45, 60, 1000.0), base).ships  # +15 points but one fewer success
    # and the gain is the share's, not the counts': 50 more must-haves met of 200 against 100 of 300
    assert not adopt(ArmStats(12, 4, 70, 200, 1000.0), ArmStats(12, 4, 100, 300, 1000.0)).ships  # 35% against 33%


def test_sessions_with_no_recorded_usage_are_left_out_of_the_token_mean_and_counted():
    sessions = [session("held-out/a", 1, 2, tokens=100), session("held-out/a", 0, 2, state="failed", tokens=None),
                session("held-out/a", 0, 2, state="failed", tokens=0),  # an old zero default means unknown too
                session("held-out/a", 0, 2, state="failed", tokens=300)]
    out = arm_stats(sessions, {"held-out/a"})
    assert (out.sessions, out.tokens_mean, out.tokens_unknown) == (4, 200.0, 2)  # (100 + 300) / 2


def test_an_arm_or_baseline_with_no_known_tokens_cannot_pass_the_cost_test():
    known = ArmStats(4, 2, 4, 8, 1000.0)
    silent = ArmStats(4, 4, 8, 8, 0.0, tokens_unknown=4)
    for arm_, base_ in ((silent, known), (known, silent)):
        out = adopt(arm_, base_)
        assert out.token_ratio == math.inf and not out.cost and not out.ships
    assert "no usage recorded for 4 arm and 0 baseline" in adopt(silent, known).why


def test_the_why_line_gives_every_number():
    out = adopt(arm(successes=6, must_met=72, tokens=1250.0), BASE)
    assert out.why == ("successes 4 -> 6 of 12 (+2); must-haves 60% -> 72% (+12 points); tokens x1.25")
    assert isinstance(out, Adoption) and out.ships


def test_a_must_total_of_zero_counts_as_no_must_haves_met():
    assert adopt(ArmStats(2, 0, 0, 0, 1.0), ArmStats(2, 0, 0, 0, 1.0)).must_gain == 0.0


# -- stacking ---------------------------------------------------------------------------------------------

def decision(successes=6, must_met=60, tokens=1000.0):
    return adopt(arm(successes, must_met, tokens), BASE)


def test_when_the_combined_arm_ships_every_winner_stacks():
    singles = {"review": decision(6), "strict": decision(7), "reviewer": decision(4)}  # reviewer does not ship
    stats = {"review": arm(6), "strict": arm(7), "reviewer": arm(4)}
    assert stack(decision(8), singles, stats) == ["review", "strict"]


def test_when_the_combined_arm_fails_only_the_best_single_ships():
    singles = {"review": decision(6), "strict": decision(7), "reviewer": decision(4)}
    stats = {"review": arm(6), "strict": arm(7), "reviewer": arm(4)}
    assert stack(decision(4), singles, stats) == ["strict"]  # the most successes


def test_the_best_single_is_chosen_by_successes_then_must_haves_then_the_lower_token_ratio_then_name():
    base = {"a": decision(6), "b": decision(6), "c": decision(6)}
    fail = decision(4)
    assert stack(fail, base, {"a": arm(6, 60), "b": arm(6, 70), "c": arm(5, 90)}) == ["b"]  # successes, then must-haves
    assert stack(fail, base, {"a": arm(6, 70), "b": arm(6, 70), "c": arm(6, 70)}) == ["a"]  # all equal: first by name
    tokens = {"a": decision(6, tokens=1400.0), "b": decision(6, tokens=1100.0), "c": decision(6, tokens=1300.0)}
    assert stack(fail, tokens, {"a": arm(6, 70), "b": arm(6, 70), "c": arm(6, 70)}) == ["b"]  # the lower ratio


def test_with_no_winner_nothing_ships_even_if_the_combined_arm_does():
    singles = {"review": decision(4), "strict": decision(4)}
    assert stack(decision(9), singles, {"review": arm(4), "strict": arm(4)}) == []


def test_a_lone_winner_ships_when_the_combined_arm_fails():
    singles = {"review": decision(6), "strict": decision(4)}
    assert stack(decision(4), singles, {"review": arm(6), "strict": arm(4)}) == ["review"]


# -- arm_stats, the worst tasks, the headline -------------------------------------------------------------

def test_arm_stats_pools_the_sessions_of_the_given_tasks_and_counts_a_failed_one():
    sessions = [session("held-out/a", 3, 4, success=True, tokens=100), session("held-out/a", 1, 4, tokens=300),
                session("held-out/b", 0, 4, state="failed", tokens=50), session("held-out/c", 4, 4, success=True),
                session("held-out/a", 4, 4, success=True, state="ran")]  # not scored: never counted
    out = arm_stats(sessions, {"held-out/a", "held-out/b"})
    assert out == ArmStats(sessions=3, successes=1, must_met=4, must_total=12, tokens_mean=150.0)


def test_arm_stats_of_nothing_is_empty():
    assert arm_stats([], {"held-out/a"}) == ArmStats(0, 0, 0, 0, 0.0)


def test_worst_tasks_orders_by_the_pooled_share_of_must_haves_met():
    sessions = [session("held-out/a", 3, 4), session("held-out/a", 3, 4),    # 6 of 8 = 75%
                session("held-out/b", 1, 2), session("held-out/b", 0, 2),    # 1 of 4 = 25%
                session("held-out/c", 9, 10), session("held-out/c", 1, 10)]  # 10 of 20 = 50%, the lowest count is b's
    assert worst_tasks(sessions) == ["held-out/b", "held-out/c", "held-out/a"]
    assert worst_tasks(sessions, n=2) == ["held-out/b", "held-out/c"]


def test_ties_go_to_modification_tasks_then_to_fewer_successes_then_to_the_key():
    sessions = [session("held-out/a", 1, 2, success=True), session("held-out/b", 1, 2),
                session("modification/m", 1, 2, success=True), session("held-out/c", 1, 2),
                session("modification/n", 1, 2)]
    # all 50%: modification first (n has no success, m has one), then the held-out, fewer successes first, then key
    assert worst_tasks(sessions) == ["modification/n", "modification/m", "held-out/b", "held-out/c", "held-out/a"]


def test_worst_tasks_counts_a_failed_session_as_nothing_met_and_leaves_dev_tasks_out():
    sessions = [session("held-out/a", 2, 2, success=True), session("held-out/a", 0, 2, state="failed"),
                session("held-out/b", 1, 2), session("dev/x", 0, 5), session("held-out/b", 1, 2, state="ran")]
    # a: 2 of 4 = 50%; b: 1 of 2 = 50% (its unscored session is left out); a tie on the share, neither is a
    # modification task, a has one success and b none: b first. dev/x is not a candidate.
    assert worst_tasks(sessions) == ["held-out/b", "held-out/a"]


def test_the_headline_counts_modification_sessions_double():
    sessions = ([session("held-out/a", 1, 1, success=True)] * 2 + [session("held-out/b", 0, 1)]   # 2 of 3
                + [session("modification/m", 1, 1, success=True), session("modification/m", 0, 1)]  # 1 of 2
                + [session("dev/x", 1, 1, success=True)])                                          # not counted
    out = headline(sessions)
    assert (out["numerator"], out["denominator"]) == (2 + 2 * 1, 3 + 2 * 2)
    assert out["rate"] == pytest.approx(4 / 7)
    assert out["held_out"] == {"successes": 2, "sessions": 3}
    assert out["modification"] == {"successes": 1, "sessions": 2}
    assert out["fresh"] == {"successes": 0, "sessions": 0}


def test_the_headline_counts_fresh_sessions_once_and_on_their_own():
    sessions = ([session("held-out/a", 1, 1, success=True), session("held-out/b", 0, 1)]          # 1 of 2
                + [session("fresh/f", 1, 1, success=True)] * 2 + [session("fresh/g", 0, 1),
                   session("fresh/g", 0, 1, state="failed")]                                      # 2 of 4
                + [session("modification/m", 1, 1, success=True)])                               # 1 of 1
    out = headline(sessions)
    assert (out["numerator"], out["denominator"]) == (1 + 2 + 2 * 1, 2 + 4 + 2 * 1)
    assert out["fresh"] == {"successes": 2, "sessions": 4}
    assert out["held_out"] == {"successes": 1, "sessions": 2}
    assert out["modification"] == {"successes": 1, "sessions": 1}
    assert headline([session("fresh/f", 1, 1, success=True), session("fresh/g", 0, 1)])["rate"] == 0.5


def test_fresh_sessions_leave_the_held_out_and_modification_figures_as_they_were():
    before = [session("held-out/a", 1, 1, success=True), session("modification/m", 0, 1)]
    out = headline(before)
    assert (out["rate"], out["numerator"], out["denominator"]) == (pytest.approx(1 / 3), 1, 3)
    with_fresh = headline(before + [session("fresh/f", 1, 1, success=True)])
    assert (with_fresh["held_out"], with_fresh["modification"]) == (out["held_out"], out["modification"])


def test_the_report_gives_the_fresh_count_in_the_headline_when_there_is_one():
    r = results(BASELINE)
    r["headline"] = headline(r["sessions"] + [dict(r["sessions"][0], task="fresh/f", set="fresh", success=True)])
    h = r["headline"]
    text = report_text(r)
    assert "held-out, fresh and modification" in text
    assert (f"({h['held_out']['successes']} + 1 + 2 x {h['modification']['successes']}) / "
            f"({h['held_out']['sessions']} + 1 + 2 x {h['modification']['sessions']})") in text


def test_the_headline_counts_m2e_sessions_once_and_on_their_own():
    sessions = ([session("held-out/a", 1, 1, success=True)]                                      # 1 of 1
                + [session("fresh/f", 0, 1)]                                                      # 0 of 1
                + [session("m2e/e", 1, 1, success=True)] * 2 + [session("m2e/g", 0, 1, state="failed")]  # 2 of 3
                + [session("modification/m", 0, 1)])                                              # 0 of 1
    out = headline(sessions)
    assert (out["numerator"], out["denominator"]) == (1 + 0 + 2 + 2 * 0, 1 + 1 + 3 + 2 * 1)
    assert out["m2e"] == {"successes": 2, "sessions": 3}
    assert (out["held_out"], out["fresh"]) == ({"successes": 1, "sessions": 1}, {"successes": 0, "sessions": 1})
    assert headline([session("m2e/e", 1, 1, success=True), session("m2e/g", 0, 1)])["rate"] == 0.5
    assert headline([session("held-out/a", 1, 1)])["m2e"] == {"successes": 0, "sessions": 0}


def test_an_m2e_task_can_be_among_the_worst():
    assert worst_tasks([session("m2e/e", 0, 2), session("held-out/a", 2, 2, success=True)]) == ["m2e/e", "held-out/a"]


def test_the_report_gives_the_m2e_count_in_the_headline_when_there_is_one():
    r = results(BASELINE)
    m2e = [dict(r["sessions"][0], task="m2e/e", set="m2e", success=True)] * 2
    r["headline"] = headline(r["sessions"] + m2e)
    h = r["headline"]
    text = report_text(r)
    assert "held-out, m2e and modification" in text
    assert (f"({h['held_out']['successes']} + 2 + 2 x {h['modification']['successes']}) / "
            f"({h['held_out']['sessions']} + 2 + 2 x {h['modification']['sessions']})") in text
    r["headline"] = headline(r["sessions"] + m2e + [dict(r["sessions"][0], task="fresh/f", set="fresh")])
    assert "held-out, fresh, m2e and modification" in report_text(r)


def test_a_results_json_from_before_m2e_still_reports_its_headline():
    r = results(BASELINE)
    del r["headline"]["m2e"]
    assert "held-out and modification" in report_text(r)


def test_a_failed_session_is_in_the_headline_as_a_failure():
    sessions = [session("held-out/a", 1, 1, success=True), session("held-out/a", 0, 1, state="failed")]
    assert headline(sessions)["rate"] == 0.5


def test_a_headline_with_no_sessions_has_no_rate():
    assert headline([])["rate"] is None
    assert headline([session("dev/x", 1, 1, success=True)])["rate"] is None


# -- noise ------------------------------------------------------------------------------------------------

def hyper(a, b, c, d):
    """Fisher's two-sided p by the hypergeometric formula, written out in full."""
    n1, n2, k = a + b, c + d, a + c
    probs = {x: math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n1 + n2, k)
             for x in range(max(0, k - n2), min(k, n1) + 1)}
    return sum(p for p in probs.values() if p <= probs[a] * (1 + 1e-9))


def test_fisher_exact_against_the_hypergeometric_formula():
    # [[3, 9], [9, 3]]: by hand, 2 * (1 + 144 + 4356 + 48400) / C(24, 12)
    assert fisher_exact(3, 9, 9, 3) == pytest.approx(2 * (1 + 144 + 4356 + 48400) / 2704156)
    assert fisher_exact(3, 9, 9, 3) == pytest.approx(hyper(3, 9, 9, 3))
    assert fisher_exact(6, 6, 6, 6) == 1.0
    assert fisher_exact(5, 0, 0, 5) == pytest.approx(2 / 252)
    for table in [(1, 2, 3, 4), (0, 7, 5, 2), (4, 4, 1, 6), (2, 10, 0, 12), (3, 0, 2, 2)]:
        assert fisher_exact(*table) == pytest.approx(hyper(*table))
        assert fisher_exact(*table) == pytest.approx(fisher_exact(table[2], table[3], table[0], table[1]))  # rows swap


def test_fisher_exact_of_an_empty_table_is_one():
    assert fisher_exact(0, 0, 0, 0) == 1.0


def test_bootstrap_is_stable_for_a_seed_and_differs_for_another():
    arm_, base = [1.0, 0.5, 0.75, 1.0, 0.25, 0.9], [0.5, 0.4, 0.8, 0.3, 0.6, 0.2]
    one = bootstrap_interval(arm_, base, seed="a:b:must")
    assert one == bootstrap_interval(arm_, base, seed="a:b:must")
    assert one != bootstrap_interval(arm_, base, seed="a:b:tokens")
    assert one[0] <= one[1]


def test_the_interval_of_equal_samples_holds_zero_and_a_clear_difference_does_not():
    same = [0.2, 0.5, 0.9, 0.4, 0.7, 0.6]
    low, high = bootstrap_interval(same, list(same), seed="x")
    assert low <= 0 <= high
    low, high = bootstrap_interval([1.0] * 12, [0.0, 0.1] * 6, seed="x")
    assert low > 0
    assert bootstrap_interval([2.0] * 5, [2.0] * 5, seed="x") == (0.0, 0.0)


def test_the_interval_is_the_requested_level_and_empty_samples_are_refused():
    arm_, base = [1.0, 0.0, 1.0, 0.0, 1.0, 1.0], [0.0, 1.0, 0.0, 0.0, 1.0, 0.0]
    narrow = bootstrap_interval(arm_, base, seed="s", level=0.5)
    wide = bootstrap_interval(arm_, base, seed="s", level=0.9)
    assert wide[0] <= narrow[0] and narrow[1] <= wide[1]
    with pytest.raises(ValueError):
        bootstrap_interval([], [1.0], seed="s")


def test_noise_for_says_which_side_of_the_noise_each_difference_is_on():
    arm_s = [session("held-out/a", 4, 4, success=True, tokens=900) for _ in range(12)]
    base_s = [session("held-out/a", 1, 4, success=False, tokens=1000) for _ in range(12)]
    out = noise_for(arm_s, base_s, arm_run="r-arm", base_run="r-base")
    assert out["successes"]["inside"] is False and out["successes"]["p"] < 0.001
    assert out["successes"]["difference"] == 12
    assert out["must_haves"]["inside"] is False and out["must_haves"]["interval"][0] > 0
    assert out["tokens"]["inside"] is False and out["tokens"]["interval"][1] < 0
    same = noise_for(base_s, list(base_s), arm_run="r-arm", base_run="r-base")
    assert all(same[k]["inside"] for k in ("successes", "must_haves", "tokens"))
    assert same["successes"]["p"] == 1.0


def test_noise_for_seeds_the_bootstrap_with_the_runs_and_the_metric():
    arm_s = [session("held-out/a", m, 4, tokens=100 * m) for m in (1, 2, 3, 4, 2, 3)]
    base_s = [session("held-out/a", m, 4, tokens=100 * m) for m in (0, 1, 1, 2, 4, 1)]
    out = noise_for(arm_s, base_s, arm_run="r-arm", base_run="r-base")
    assert tuple(out["must_haves"]["interval"]) == bootstrap_interval(
        [s["must_haves"]["fraction"] for s in arm_s], [s["must_haves"]["fraction"] for s in base_s],
        seed="r-arm:r-base:must_haves")
    assert tuple(out["tokens"]["interval"]) == bootstrap_interval(
        [s["cost"]["tokens"] for s in arm_s], [s["cost"]["tokens"] for s in base_s], seed="r-arm:r-base:tokens")


# -- results_for ------------------------------------------------------------------------------------------

def test_results_hold_the_runs_identity_and_every_scored_or_failed_session():
    out = results(BASELINE)
    assert out["results"] == 1
    assert (out["run"], out["arm"], out["commit"]) == (BASELINE, "baseline", "0" * 40)
    assert (out["agent_model"], out["scorer_model"]) == ("sonnet", "opus")
    assert [s["session"] for s in out["sessions"]] == ["plate-1", "plate-2", "plate_wider-1", "plate_wider-2"]
    assert (out["scored"], out["failed"], out["unscored"], out["unscored_sessions"]) == (3, 1, 0, [])
    json.dumps(out)  # it goes into results.json


def test_a_failed_session_is_unsuccessful_and_its_stale_files_are_never_read(tmp_path):
    failed = {s["session"]: s for s in results(BASELINE)["sessions"]}["plate_wider-2"]
    # the fixture leaves a passing gates.json, an all-yes verdict and a trace behind it (as `collect --force` can)
    assert failed["state"] == "failed" and failed["success"] is False
    assert failed["failure"] == "the agent timed out after 30 minutes"
    assert failed["must_haves"] == {"met": 0, "total": 4, "fraction": 0.0}  # two must-haves and two keeps
    assert failed["cost"] == {"tokens": 5000, "tool_uses": 3, "wall_ms": 1800000}
    for key in ("gates", "check_items", "iterations", "regressions", "edits", "regression_rate", "calibration",
                "check_quality", "trace"):
        assert failed[key] is None, key
    assert failed["attribution"] == []
    # the same result with the stale files gone
    clean = tmp_path / "runs"
    shutil.copytree(FIXTURES, clean)
    stale = clean / BASELINE / "sessions" / "plate_wider-2"
    for name in ("gates.json", "report.md", "trace.jsonl"):
        (stale / name).unlink()
    shutil.rmtree(stale / "verdicts")
    assert results(BASELINE, clean) == results(BASELINE)


def test_a_failed_session_with_no_usage_is_flagged_and_its_tokens_are_left_out(runs_copy):
    path = runs_copy / BASELINE / "sessions" / "plate_wider-2" / "usage.json"
    edit_json(path, lambda d: d.update(tokens=None, tool_uses=None, wall_ms=None))
    out = results(BASELINE, runs_copy)
    failed = {s["session"]: s for s in out["sessions"]}["plate_wider-2"]
    assert failed["cost"] == {"tokens": None, "tool_uses": None, "wall_ms": None}
    wider = out["tasks"][WIDER]
    assert (wider["tokens_mean"], wider["tokens_unknown"]) == (110000.0, 1)  # wider-1's alone
    assert out["tasks"][PLATE]["tokens_unknown"] == 0
    text = report_text(out)
    assert "plate_wider-2: the agent timed out after 30 minutes (NO USAGE RECORDED" in text
    against = report_text(results(REVIEW, runs_copy), against=out)
    assert "1 failed baseline session(s) have no recorded usage (plate_wider-2)" in against
    assert "(0 arm and 1 baseline session(s) have no recorded usage and are left out)" in against
    # a zero is as unknown as a null
    edit_json(path, lambda d: d.update(tokens=0))
    assert "NO USAGE RECORDED" in report_text(results(BASELINE, runs_copy))


def test_a_failed_session_with_recorded_usage_is_not_flagged():
    assert "NO USAGE RECORDED" not in report_text(results(BASELINE))


def test_tasks_pool_their_sessions_with_failed_ones_counted():
    tasks_ = results(BASELINE)["tasks"]
    assert list(tasks_) == [PLATE, WIDER]
    plate = tasks_[PLATE]
    assert (plate["sessions"], plate["successes"], plate["must_met"], plate["must_total"]) == (2, 1, 4, 6)
    # iterations 2 and 2; regression rates 0.0 and 1.0; tokens 100000 and 120000
    assert (plate["iterations_mean"], plate["regression_rate_mean"], plate["tokens_mean"]) == (2.0, 0.5, 110000.0)
    wider = tasks_[WIDER]
    assert (wider["sessions"], wider["successes"], wider["must_met"], wider["must_total"]) == (2, 1, 4, 8)
    # the failed session adds 5000 tokens but no iterations and no rate
    assert (wider["iterations_mean"], wider["regression_rate_mean"], wider["tokens_mean"]) == (2.0, 0.0, 57500.0)
    assert plate["check_quality"] is None


def test_the_headline_counts_the_failed_session_as_a_failure():
    out = results(BASELINE)["headline"]
    # held-out 1 of 2, modification 1 of 2 (the failed one counts): (1 + 2) / (2 + 4)
    assert (out["numerator"], out["denominator"], out["rate"]) == (3, 6, 0.5)


def test_agreement_is_over_the_double_scored_sessions_that_are_scored():
    out = results(BASELINE)["agreement"]
    assert out["passes"] is True and out["failing"] == [] and out["double_scored"] == 1
    assert out["overall"] == [6, 6] and out["kinds"] == {"must": [3, 3], "check": [3, 3]}


def test_a_run_with_nothing_double_scored_does_not_pass_agreement():
    out = results(REVIEW)["agreement"]
    assert out["passes"] is False and out["double_scored"] == 0 and out["overall"] == [0, 0]


def test_an_unscored_session_is_counted_and_left_out_of_every_figure():
    out = results(REVIEW)
    assert (out["scored"], out["failed"], out["unscored"], out["unscored_sessions"]) == (3, 0, 1, ["plate_wider-2"])
    assert [s["session"] for s in out["sessions"]] == ["plate-1", "plate-2", "plate_wider-1"]
    assert out["tasks"][WIDER]["sessions"] == 1
    assert out["headline"]["modification"] == {"successes": 1, "sessions": 1}


def test_a_scored_session_with_an_unresolved_item_is_refused(runs_copy):
    path = runs_copy / BASELINE / "sessions" / "plate-2" / "verdicts" / "primary.json"
    edit_json(path, lambda d: d["items"][1].update(reproduced=False))  # no recheck, no ruling
    with pytest.raises(HarnessError, match="plate-2.*unresolved|unresolved.*plate-2"):
        results(BASELINE, runs_copy)


def test_a_ruled_item_is_not_unresolved(runs_copy):
    rd = runs_copy / BASELINE
    edit_json(rd / "sessions" / "plate-2" / "verdicts" / "primary.json",
              lambda d: d["items"][1].update(reproduced=False))
    recheck = json.loads((rd / "sessions" / "plate-2" / "verdicts" / "primary.json").read_text())
    recheck["scorer"] = "recheck"
    (rd / "sessions" / "plate-2" / "verdicts" / "recheck.json").write_text(json.dumps(recheck))
    (rd / "sessions" / "plate-2" / "rulings.json").write_text(json.dumps([
        {"item": "must/edge-distance", "verdict": "yes", "class": None, "reason": "ruled"}]))
    out = {s["session"]: s for s in results(BASELINE, runs_copy)["sessions"]}["plate-2"]
    assert out["must_haves"]["met"] == 2  # the ruling's yes replaces the scorer's no


def test_a_scored_session_with_no_primary_verdict_is_refused(runs_copy):
    (runs_copy / BASELINE / "sessions" / "plate-2" / "verdicts" / "primary.json").unlink()
    with pytest.raises(HarnessError, match="plate-2"):
        results(BASELINE, runs_copy)


def test_a_scored_session_with_no_usage_is_refused(runs_copy):
    (runs_copy / BASELINE / "sessions" / "plate-2" / "usage.json").unlink()
    with pytest.raises(HarnessError, match="usage"):
        results(BASELINE, runs_copy)


def test_a_session_with_no_trace_has_nothing_to_count(runs_copy):
    (runs_copy / BASELINE / "sessions" / "plate-1" / "trace.jsonl").unlink()
    out = {s["session"]: s for s in results(BASELINE, runs_copy)["sessions"]}["plate-1"]
    assert (out["iterations"], out["edits"], out["regression_rate"], out["trace"]) == (
        0, 0, None, {"calls": 0, "bad_lines": 0})


def test_the_keys_decide_the_state_not_the_files(runs_copy):
    # a session left `gated` in the manifest is unscored even though its verdicts exist
    mpath = runs_copy / BASELINE / "manifest.json"
    edit_json(mpath, lambda d: d["sessions"][1].update(state="gated"))
    out = results(BASELINE, runs_copy)
    assert out["unscored_sessions"] == ["plate-2"] and out["scored"] == 2
    # and a double-scored session that is not scored is out of the agreement
    edit_json(mpath, lambda d: d["sessions"][0].update(state="gated"))
    out = results(BASELINE, runs_copy)
    assert out["agreement"]["double_scored"] == 0 and out["agreement"]["passes"] is False


# -- agreement before arms --------------------------------------------------------------------------------

def test_the_worst_tasks_of_the_baseline():
    # plate: 4 of 6 must-haves; plate_wider: 4 of 8 (the failed session meets none)
    assert select_worst(results(BASELINE)) == [WIDER, PLATE]
    assert select_worst(results(BASELINE), n=1) == [WIDER]


def break_agreement(runs_copy):
    edit_json(runs_copy / BASELINE / "sessions" / "plate-1" / "verdicts" / "second.json",
              lambda d: d["items"][2].update(verdict="no", **{"class": "author"}))  # must/size: 2 of 3 must agree


def test_worst_refuses_when_the_baselines_agreement_did_not_pass(runs_copy):
    break_agreement(runs_copy)
    out = results(BASELINE, runs_copy)
    assert out["agreement"]["passes"] is False and "must" in out["agreement"]["failing"]
    with pytest.raises(HarnessError, match="agreement"):
        select_worst(out)


def test_worst_refuses_a_run_with_nothing_double_scored(runs_copy):
    (runs_copy / BASELINE / "sessions" / "plate-1" / "verdicts" / "second.json").unlink()
    with pytest.raises(HarnessError, match="agreement"):
        select_worst(results(BASELINE, runs_copy))


def test_worst_refuses_a_run_that_is_not_the_baseline():
    with pytest.raises(HarnessError, match="baseline.*review|review.*baseline"):
        select_worst(results(REVIEW))


def test_worst_refuses_a_baseline_with_unscored_sessions(runs_copy):
    edit_json(runs_copy / BASELINE / "manifest.json", lambda d: d["sessions"][2].update(state="ran"))
    with pytest.raises(HarnessError, match="plate_wider-1"):
        select_worst(results(BASELINE, runs_copy))


# -- the report -------------------------------------------------------------------------------------------

HEADINGS = ["## Headline", "## Agreement", "## Tasks", "## Gates", "## Misses", "## Attribution", "## Calibration",
            "## Noise"]


def test_the_baseline_report_has_every_section():
    text = report_text(results(BASELINE))
    assert text.startswith(f"# Run {BASELINE}")
    for heading in HEADINGS:
        assert heading in text, heading
    assert "baseline" in text and "0" * 10 in text  # the arm and the commit


def test_the_report_gives_the_headline_with_its_parts():
    text = report_text(results(BASELINE))
    assert "50%" in text and "(1 + 2 x 1) / (2 + 2 x 2)" in text


def test_the_report_names_the_failed_and_the_unscored_sessions():
    text = report_text(results(BASELINE))
    assert "plate_wider-2" in text and "the agent timed out after 30 minutes" in text
    review = report_text(results(REVIEW))
    assert "1 session not yet scored" in review and "plate_wider-2" in review


def test_the_report_shows_the_agreement_result():
    assert "Agreement: passes" in report_text(results(BASELINE))
    review = report_text(results(REVIEW))
    assert "Agreement: DOES NOT PASS" in review and "nothing was compared" in review


def test_the_task_table_has_a_row_per_task_with_its_numbers():
    text = report_text(results(BASELINE))
    header = "| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |"
    assert header in text
    assert "| held-out/plate | 2 | 1 | 4/6 (67%) | 2.0 | 50% | 110000 | n/a |" in text
    assert "| modification/plate_wider | 2 | 1 | 4/8 (50%) | 2.0 | 0% | 57500 | n/a |" in text


def test_the_misses_name_their_classes_and_the_gaps_are_named():
    text = report_text(results(BASELINE))
    # plate-2 misses: edge-distance (guidance), size (language), loads (guidance), walls (author)
    misses = text.split("## Misses")[1].split("## Attribution")[0]
    assert "guidance 2, language 1, author 1" in misses
    assert "plate-2" in misses and "must/edge-distance" in misses
    attribution = text.split("## Attribution")[1].split("## Calibration")[0]
    assert "none 1, ignored 2, acted 1" in attribution
    assert "A size given in words cannot be stated as a check." in attribution  # the `none`'s gap


def test_a_failed_check_quality_measurement_is_counted_apart_and_named_in_the_report(runs_copy):
    note = "no test reply: aicad: error: unrecognized arguments: --strict"
    edit_json(runs_copy / BASELINE / "sessions" / "plate-1" / "gates.json",
              lambda d: d.update(strict={"checks": 0, "tested": 0, "never_fail": 0, "rebuilds": 0, "note": note}))
    edit_json(runs_copy / BASELINE / "sessions" / "plate-2" / "gates.json",
              lambda d: d.update(strict={"checks": 3, "tested": 2, "never_fail": 1, "rebuilds": 6}))
    res = results(BASELINE, runs_copy)
    assert res["tasks"][PLATE]["check_quality"] == {"checks": 3, "tested": 2, "never_fail": 1, "share": 0.5,
                                                    "failed": 1}
    text = report_text(res)
    assert "1/2 never fail (50%); 1 measurement failed" in text
    gates = text.split("## Gates")[1].split("##")[0]
    assert f"plate-1: the check-quality measurement failed: {note}" in gates


def test_a_task_whose_every_check_quality_measurement_failed_reads_failed_not_zero(runs_copy):
    for sid in ("plate-1", "plate-2"):
        edit_json(runs_copy / BASELINE / "sessions" / sid / "gates.json",
                  lambda d: d.update(strict={"checks": 0, "tested": 0, "never_fail": 0, "rebuilds": 0,
                                             "note": "timed out"}))
    res = results(BASELINE, runs_copy)
    assert res["tasks"][PLATE]["check_quality"] == {"checks": 0, "tested": 0, "never_fail": 0, "share": None,
                                                    "failed": 2}
    row = next(ln for ln in report_text(res).splitlines() if ln.startswith(f"| {PLATE}"))
    assert "measurement failed (2)" in row and "0/0" not in row


def test_the_report_gives_calibration_and_gate_failures(runs_copy):
    text = report_text(results(BASELINE))
    assert "precision" in text.split("## Calibration")[1]
    assert "No gate failed" in text.split("## Gates")[1]
    edit_json(runs_copy / BASELINE / "sessions" / "plate-1" / "gates.json",
              lambda d: d["test"].update(passed=False) or d.update(passed=False))
    failing = report_text(results(BASELINE, runs_copy)).split("## Gates")[1]
    assert "plate-1" in failing and "test" in failing


def test_calibration_pools_the_claims():
    text = report_text(results(BASELINE))
    # claimed holds judged: plate-1 2 (2 agreed), plate-2 3 (1 agreed), plate_wider-1 1 (1 agreed): 4 of 6
    assert "4 of 6" in text.split("## Calibration")[1] and "67%" in text.split("## Calibration")[1]


def test_a_report_without_a_baseline_says_what_its_noise_is():
    noise = report_text(results(BASELINE)).split("## Noise")[1]
    assert "noise" in noise and "against" in noise


def test_the_arm_report_gives_both_arms_the_adoption_and_a_noise_line_for_each_difference():
    base = results(BASELINE)
    text = report_text(results(REVIEW), against=base)
    assert f"## Against {BASELINE}" in text
    assert f"Tasks: {PLATE}, {WIDER}" in text
    arm_ = ArmStats(3, 3, 10, 10, (90000 + 95000 + 105000) / 3)
    base_ = ArmStats(4, 2, 8, 14, 83750.0)
    decision = adopt(arm_, base_)
    assert decision.ships
    assert f"Adoption: ships ({decision.why})" in text
    assert "successes 2 -> 3 of 3 (+1)" in text
    for label in ("- Successes:", "- Must-haves met:", "- Tokens per session:"):
        line = next(line for line in text.splitlines() if line.startswith(label))
        assert "the noise" in line, line
    # 3 of 3 against 2 of 4: Fisher p = (3 + 6) / 21 = 0.43, inside the noise
    assert "- Successes: 3 of 3 against 2 of 4" in text and "p = 0.43" in text
    assert "inside the noise" in next(l for l in text.splitlines() if l.startswith("- Successes:"))
    assert "the arm has 3 sessions, the baseline 4" in text  # unlike for like: said so


def test_a_baseline_whose_agreement_did_not_pass_is_flagged_loudly_in_the_arm_report(runs_copy):
    break_agreement(runs_copy)
    text = report_text(results(REVIEW, runs_copy), against=results(BASELINE, runs_copy))
    assert "WARNING: the baseline's scorer agreement did not pass" in text
    assert text.index("WARNING") < text.index("Adoption:")


def test_the_arm_report_refuses_a_baseline_with_no_sessions_on_the_arms_tasks(runs_copy):
    edit_json(runs_copy / BASELINE / "manifest.json",
              lambda d: d["sessions"].__setitem__(slice(2, 4), []))  # the modification sessions are gone
    with pytest.raises(HarnessError, match="plate_wider"):
        report_text(results(REVIEW, runs_copy), against=results(BASELINE, runs_copy))


def test_a_baseline_that_failed_agreement_makes_the_adoption_provisional_and_never_a_ship(sandbox, capsys):
    break_agreement(sandbox)
    assert cli.main(["report", "--run", REVIEW, "--against", BASELINE]) == 0
    data = json.loads((sandbox / REVIEW / "adoption.json").read_text())
    assert data["provisional"] is True and "agreement did not pass" in data["provisional_reason"]
    assert data["decision"]["ships"] is False  # a reader of `ships` alone sees no false ship
    assert data["decision"]["computed_ships"] is True  # what the rule alone said is kept
    assert "provisional, not shipped" in data["decision"]["why"]
    assert data["warnings"] and "agreement" in data["warnings"][0]
    text = (sandbox / REVIEW / "REPORT.md").read_text()
    assert "Adoption: PROVISIONAL, does not ship" in text and "the rule alone would say: ships" in text
    assert "does not ship" in capsys.readouterr().out


def test_a_baseline_with_unscored_sessions_also_makes_it_provisional(sandbox):
    edit_json(sandbox / BASELINE / "manifest.json", lambda d: d["sessions"][2].update(state="ran"))
    assert cli.main(["report", "--run", REVIEW, "--against", BASELINE]) == 0
    data = json.loads((sandbox / REVIEW / "adoption.json").read_text())
    assert data["provisional"] is True and data["decision"]["ships"] is False
    assert "not yet scored" in data["provisional_reason"]


def test_a_note_says_when_the_arms_tasks_are_not_the_baselines_worst():
    sessions = [session("held-out/a", 0, 4), session("held-out/b", 1, 4), session("held-out/c", 4, 4)]
    assert arm_task_note({"held-out/a", "held-out/b"}, sessions) is None
    note = arm_task_note({"held-out/a", "held-out/c"}, sessions)
    assert "held-out/c" in note and "held-out/b" in note and "worst" in note


# -- the cards (M2e spec §7.4) ----------------------------------------------------------------------------

def carded(s, cards=("vesa",), followed=(), seen=(), fixed=()):
    """`s` with the card measures `metrics` gives it (M2e Task 12)."""
    return {**s, "cards_applicable": list(cards), "cards_followed": list(followed), "follows_failed_last": [],
            "follows_failed_seen": list(seen), "follows_fixed": list(fixed)}


def test_card_figures_split_the_must_haves_by_carded_tasks_and_count_follows_and_fixes():
    sessions = [carded(session("m2e/arm", 4, 5), followed=["vesa"], seen=["a", "b", "c"], fixed=["a", "b"]),
                carded(session("m2e/arm", 2, 5), followed=["timber"]),  # followed a card, not one that applies
                carded(session("m2e/bay", 0, 4, state="failed"), cards=["cells"]) | {"cards_followed": None,
                                                                                    "follows_failed_seen": None,
                                                                                    "follows_fixed": None},
                carded(session("m2e/hook", 3, 4), cards=(), seen=["d"]),
                carded(session("m2e/hook", 1, 4, state="ran"), cards=())]  # unscored: in no figure
    assert card_figures(sessions) == {
        "carded": {"sessions": 3, "met": 6, "total": 14, "fraction": 6 / 14},
        "uncarded": {"sessions": 1, "met": 3, "total": 4, "fraction": 0.75},
        "follow": {"followed": 1, "sessions": 3, "rate": 1 / 3},  # a failed session followed nothing
        "fix": {"fixed": 2, "seen": 4, "rate": 0.5}}


def test_card_figures_of_a_baseline_without_cards_read_zero_or_none():
    # a checkout with no cards, or a results.json from before M2e Task 12 (no card keys at all)
    old = [session("held-out/plate", 2, 3), session("held-out/plate", 3, 3)]
    assert card_figures(old) == {
        "carded": {"sessions": 0, "met": 0, "total": 0, "fraction": None},
        "uncarded": {"sessions": 2, "met": 5, "total": 6, "fraction": 5 / 6},
        "follow": {"followed": 0, "sessions": 0, "rate": None}, "fix": {"fixed": 0, "seen": 0, "rate": None}}
    base = [carded(session("m2e/arm", 2, 5)), carded(session("m2e/arm", 1, 5))]
    figures = card_figures(base)
    assert figures["follow"] == {"followed": 0, "sessions": 2, "rate": 0.0}
    assert figures["fix"] == {"fixed": 0, "seen": 0, "rate": None}


def make_plate_carded(arm_results, base_results):
    """The fixture runs with `held-out/plate` carded: the arm's plate-1 follows vesa and fixed two of three rule
    failures, its plate-2 followed nothing and fixed none of one; the baseline's checkout has no cards."""
    for res, rows in ((arm_results, {"plate-1": dict(followed=["vesa"], seen=["a", "b", "c"], fixed=["a", "b"]),
                                     "plate-2": dict(seen=["d"])}),
                      (base_results, {"plate-1": {}, "plate-2": {}})):
        res["sessions"] = [carded(s, **rows[s["session"]]) if s["task"] == PLATE else carded(s, cards=())
                           for s in res["sessions"]]


def test_the_arm_report_gives_the_card_lines_for_the_arm_and_the_baseline():
    arm_results, base = results(REVIEW), results(BASELINE)
    make_plate_carded(arm_results, base)
    text = report_text(arm_results, against=base)
    section = text.split("### Cards", 1)[1]
    # the arm: plate 3+3 of 3+3 over 2 sessions, plate_wider 4 of 4 over 1; the baseline: plate 3+1 of 6, plate_wider
    # 4+0 of 8 (its failed session met none)
    assert (f"- Must-haves met on carded tasks against uncarded: {REVIEW} 100% (6 of 6, 2 sessions) against 100% "
            f"(4 of 4, 1 session); {BASELINE} 67% (4 of 6, 2 sessions) against 50% (4 of 8, 2 sessions).") in section
    assert f"{REVIEW} 1 of 2 (50%); {BASELINE} 0 of 2 (0%)." in next(
        line for line in section.splitlines() if line.startswith("- Follow rate"))
    assert f"{REVIEW} 2 of 4 (50%); {BASELINE} n/a (none seen)." in next(
        line for line in section.splitlines() if line.startswith("- Fix rate"))
    assert text.index("- Tokens per session:") < text.index("### Cards")


def test_the_adoption_record_keeps_the_card_figures():
    arm_results, base = results(REVIEW), results(BASELINE)
    make_plate_carded(arm_results, base)
    record = report.adoption_record(arm_results, base)
    assert record["cards"]["arm"]["fix"] == {"fixed": 2, "seen": 4, "rate": 0.5}
    assert record["cards"]["base"]["follow"] == {"followed": 0, "sessions": 2, "rate": 0.0}
    json.dumps(record, allow_nan=False)


def test_with_no_carded_task_the_arm_report_has_no_card_lines():
    text = report_text(results(REVIEW), against=results(BASELINE))
    assert "### Cards" not in text and "Follow rate" not in text


def test_a_failed_session_carries_its_tasks_cards_and_no_measures():
    failed = {s["session"]: s for s in results(BASELINE)["sessions"]}["plate_wider-2"]
    assert failed["cards_applicable"] == []  # the fixture task names none
    assert failed["cards_followed"] is failed["follows_fixed"] is failed["follows_failed_seen"] is None
    assert failed["follows_failed_last"] is None


# -- freeze -----------------------------------------------------------------------------------------------

def test_freeze_writes_the_bar(tmp_path):
    out = freeze(results(BASELINE), "m3a", tmp_path / "bars")
    assert out == tmp_path / "bars" / "m3a.json"
    bar = json.loads(out.read_text())
    assert bar == {"bar": 1, "name": "m3a", "run": BASELINE, "commit": "0" * 40,
                   "tasks": {PLATE: {"sessions": 2, "successes": 1, "must_met": 4, "must_total": 6},
                             WIDER: {"sessions": 2, "successes": 1, "must_met": 4, "must_total": 8}},
                   "headline": results(BASELINE)["headline"]}


def test_freeze_refuses_what_is_not_a_finished_baseline_with_agreement(tmp_path, runs_copy):
    with pytest.raises(HarnessError, match="baseline"):
        freeze(results(REVIEW), "m3a", tmp_path / "bars")  # an arm run
    edit_json(runs_copy / BASELINE / "manifest.json", lambda d: d["sessions"][3].update(state="gated"))
    with pytest.raises(HarnessError, match="plate_wider-2"):
        freeze(results(BASELINE, runs_copy), "m3a", tmp_path / "bars")  # not every session is scored
    break_agreement(runs_copy)
    with pytest.raises(HarnessError, match="agreement"):  # the agreement is said first
        freeze(results(BASELINE, runs_copy), "m3a", tmp_path / "bars")
    assert not (tmp_path / "bars").exists()


def test_a_frozen_bar_is_not_overwritten_and_its_name_is_plain(tmp_path):
    freeze(results(BASELINE), "m3a", tmp_path)
    with pytest.raises(HarnessError, match="already"):
        freeze(results(BASELINE), "m3a", tmp_path)
    for bad in ("", "../x", "a/b", "M3A", ".hidden", "a b"):
        with pytest.raises(HarnessError, match="name"):
            freeze(results(BASELINE), bad, tmp_path)


# -- the commands -----------------------------------------------------------------------------------------

@pytest.fixture
def sandbox(runs_copy, tmp_path, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs_copy)
    monkeypatch.setattr(tasks, "TASKS_DIR", TASK_ROOT)
    monkeypatch.setattr(report, "BARS", tmp_path / "bars")
    return runs_copy


def test_metrics_writes_results_json(sandbox, capsys):
    assert cli.main(["metrics", "--run", BASELINE]) == 0
    printed = capsys.readouterr().out
    assert "3 scored, 1 failed, 0 not yet scored" in printed and "headline 50%" in printed
    assert "agreement passes" in printed
    assert json.loads((sandbox / BASELINE / "results.json").read_text()) == json.loads(
        json.dumps(results(BASELINE, sandbox)))


def test_report_writes_report_md_and_refreshes_results_json(sandbox):
    assert cli.main(["report", "--run", BASELINE]) == 0
    assert (sandbox / BASELINE / "REPORT.md").read_text() == report_text(results(BASELINE, sandbox))
    assert (sandbox / BASELINE / "REPORT.md").read_text().startswith(f"# Run {BASELINE}")
    assert json.loads((sandbox / BASELINE / "results.json").read_text())["run"] == BASELINE
    assert not (sandbox / BASELINE / "adoption.json").exists()


def test_report_against_writes_adoption_json_which_recomputes(sandbox):
    assert cli.main(["report", "--run", REVIEW, "--against", BASELINE]) == 0
    data = json.loads((sandbox / REVIEW / "adoption.json").read_text())
    assert data["adoption"] == 1 and data["arm"] == REVIEW and data["baseline"] == BASELINE
    assert data["tasks"] == [PLATE, WIDER]
    again = adopt(ArmStats(**data["arm_stats"]), ArmStats(**data["base_stats"]))
    assert data["decision"] == {**dataclasses.asdict(again), "computed_ships": True}
    assert data["decision"]["ships"] is True and data["provisional"] is False
    assert data["arm_stats"]["sessions"] == 3 and data["base_stats"]["sessions"] == 4
    assert data["agreement"] == {"baseline": True, "arm": False}
    assert set(data["noise"]) == {"successes", "must_haves", "tokens"}
    assert f"## Against {BASELINE}" in (sandbox / REVIEW / "REPORT.md").read_text()


def test_report_against_flags_a_baseline_whose_agreement_failed(sandbox, capsys):
    break_agreement(sandbox)
    assert cli.main(["report", "--run", REVIEW, "--against", BASELINE]) == 0
    assert "WARNING" in capsys.readouterr().err
    data = json.loads((sandbox / REVIEW / "adoption.json").read_text())
    assert data["agreement"]["baseline"] is False
    assert "WARNING: the baseline's scorer agreement did not pass" in (sandbox / REVIEW / "REPORT.md").read_text()


def test_report_against_refuses_a_run_that_is_not_of_the_baseline_arm(sandbox, capsys):
    with pytest.raises(HarnessError, match="baseline"):
        report.compare(results(BASELINE, sandbox), results(REVIEW, sandbox))
    assert cli.main(["report", "--run", BASELINE, "--against", REVIEW]) == 1
    assert "not a baseline" in capsys.readouterr().err
    assert not (sandbox / BASELINE / "adoption.json").exists()


def test_worst_prints_the_task_keys_one_a_line(sandbox, capsys):
    assert cli.main(["worst", "--run", BASELINE]) == 0
    assert capsys.readouterr().out.splitlines() == [WIDER, PLATE]
    assert cli.main(["worst", "--run", BASELINE, "--n", "1"]) == 0
    assert capsys.readouterr().out.splitlines() == [WIDER]


def test_worst_refuses_without_agreement(sandbox, capsys):
    break_agreement(sandbox)
    assert cli.main(["worst", "--run", BASELINE]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "agreement" in captured.err


def test_freeze_writes_the_bar_and_refuses_without_agreement(sandbox, tmp_path, capsys):
    assert cli.main(["freeze", "--run", BASELINE, "--as", "m3a"]) == 0
    assert json.loads((tmp_path / "bars" / "m3a.json").read_text())["run"] == BASELINE
    assert "m3a.json" in capsys.readouterr().out
    assert cli.main(["freeze", "--run", BASELINE, "--as", "m3a"]) == 1  # already frozen
    break_agreement(sandbox)
    assert cli.main(["freeze", "--run", BASELINE, "--as", "other"]) == 1
    assert not (tmp_path / "bars" / "other.json").exists()


def test_an_accepted_agreement_lets_worst_and_freeze_go_on_and_the_bar_records_it(sandbox, tmp_path, capsys):
    assert cli.main(["accept-agreement", "--run", BASELINE, "--reason", "it passes"]) == 1  # nothing to accept
    break_agreement(sandbox)
    assert cli.main(["accept-agreement", "--run", BASELINE, "--reason", "  "]) == 1  # a reason is needed
    assert cli.main(["accept-agreement", "--run", BASELINE, "--reason", "the user's call"]) == 0
    capsys.readouterr()
    assert cli.main(["worst", "--run", BASELINE]) == 0
    assert cli.main(["freeze", "--run", BASELINE, "--as", "m3a"]) == 0
    bar = json.loads((tmp_path / "bars" / "m3a.json").read_text())
    assert bar["agreement"]["passes"] is False and bar["agreement"]["accepted"] == "the user's call"
    assert bar["agreement"]["failing"]


def test_an_acceptance_is_void_once_the_failing_items_change(sandbox, capsys):
    break_agreement(sandbox)
    assert cli.main(["accept-agreement", "--run", BASELINE, "--reason", "the user's call"]) == 0
    edit_json(sandbox / BASELINE / report.ACCEPTANCE, lambda d: d.update(failing=["check/other/item"]))
    capsys.readouterr()
    assert cli.main(["worst", "--run", BASELINE]) == 1
    assert "accept again" in capsys.readouterr().err


def test_a_command_on_an_unknown_run_exits_1(sandbox, capsys):
    for command in ("metrics", "report", "worst"):
        assert cli.main([command, "--run", "nope"]) == 1
    assert "no run" in capsys.readouterr().err


def test_the_parser_knows_the_new_commands():
    parser = cli.build_parser()
    assert parser.parse_args(["worst", "--run", "r"]).n == 6
    assert parser.parse_args(["report", "--run", "r", "--against", "b"]).against == "b"
    assert parser.parse_args(["freeze", "--run", "r", "--as", "m3a"]).name == "m3a"


def test_the_report_says_an_accepted_agreement_and_its_reason(sandbox, capsys):
    break_agreement(sandbox)
    assert cli.main(["accept-agreement", "--run", BASELINE, "--reason", "the user's call"]) == 0
    text = report_text(results(BASELINE, sandbox))
    assert "ACCEPTED by the user" in text and "The user's reason: the user's call" in text
