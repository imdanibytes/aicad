"""The arms' record (1e Task 11), written before the runs and failing until the record exists.

The record is pinned by `evals/arms-1e.json`: it names the fresh baseline's run directory and each of the four arm
runs (`review`, `strict`, `reviewer`, `combined`), the way `test_baseline_record.py` pins the held-out baseline
through `evals/bars/m3a.json`. Each named run's manifest must say the arm it is named for (and the baseline's must
be on the fresh set), and each arm run has a `results.json` and an `adoption.json` (`report --against` writes it);
`evals/ADOPTION.md` holds the four decisions and the stacking. Any other run under `evals/runs/` (a later run of
an arm, a second fresh baseline, a later milestone's runs) is ignored, so a new experiment never breaks this
record. Decision 37 (Task 11a): the arms run on the fresh set (`evals/tasks/fresh/`), and the baseline they are
judged against is the **fresh baseline**, not the held-out baseline the bar `evals/bars/m3a.json` names, which
stays M3a's bar.
What ships is decided by `evals.report.stack` over the singles and the combined arm; the checkout of `1e-evals`
holds the module of each feature that ships and none of one that does not.

A missing piece is a failed assertion that says what to run, never a skip (as in `test_baseline_record.py`)."""
import json
import re
from functools import cache
from pathlib import Path

import pytest

from evals.model import REPO, RUNS, Manifest
from evals.report import BARS, Adoption, ArmStats, adopt, arm_stats, stack
from evals.tasks import load_set

FRESH = "fresh"
ADOPTION_MD = REPO / "evals" / "ADOPTION.md"
SINGLES = ("review", "strict", "reviewer")
ARMS = SINGLES + ("combined",)
SESSIONS = 12
TASKS = 6
ATTEMPTS = 2
# the module each single feature adds (Tasks 8 to 10); gone from `1e-evals` when the feature does not ship
MODULES = {"review": REPO / "src" / "aicad" / "review.py",
           "strict": REPO / "src" / "aicad" / "strict.py",
           "reviewer": REPO / "src" / "aicad" / "skills" / "reviewing-a-design"}


def _need(condition, message: str) -> None:
    assert condition, message


def _json(path: Path, what: str):
    _need(path.is_file(), f"{what} is missing: no file at {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise AssertionError(f"{what} at {path} is not JSON ({error})") from None


RECORD = REPO / "evals" / "arms-1e.json"


def _manifest_data(run_dir: Path) -> dict:
    data = _json(run_dir / "manifest.json", f"the manifest of run {run_dir.name}")
    _need(isinstance(data, dict), f"the manifest of run {run_dir.name} is not a JSON object")
    return data


def pinned_runs(record: dict, runs: Path) -> dict[str, Path]:
    """`{"baseline": dir, <arm>: dir, ...}`: the run directories `record` names (the format of
    `evals/arms-1e.json`), each checked against its manifest's `"arm"` (and the baseline's sets). Runs the
    record does not name are never read, so a later run of any arm cannot change the result."""
    _need(record.get("record") == 1, f"the arms record is format {record.get('record')!r}, not 1")
    names = {"baseline": record.get("baseline"), **(record.get("arms") or {})}
    _need(set(names) == {"baseline", *ARMS},
          f"the arms record names {sorted(names)}, not the baseline and the four arms {list(ARMS)}")
    found = {}
    for arm, name in names.items():
        _need(isinstance(name, str) and name and "/" not in name,
              f"the arms record names no run directory for {arm!r} ({name!r})")
        path = runs / name
        _need(path.is_dir(), f"the {arm} run the arms record names, {name!r}, is missing: no directory {path}")
        data = _manifest_data(path)
        _need(data.get("arm") == arm,
              f"the run {name} the arms record names for {arm!r} is of the arm {data.get('arm')!r}")
        if arm == "baseline":
            _need(FRESH in (data.get("sets") or []),
                  f"the baseline run {name} the arms record names is not on the fresh set: {data.get('sets')}")
        found[arm] = path
    return found


@cache
def record_runs() -> dict[str, Path]:
    return pinned_runs(_json(RECORD, "the arms record (evals/arms-1e.json: the five runs of Task 11)"), RUNS)


@cache
def baseline_name() -> str:
    """The fresh baseline (Decision 37), as the arms record names it."""
    return record_runs()["baseline"].name


@cache
def baseline_results() -> dict:
    path = RUNS / baseline_name() / "results.json"
    return _json(path, "the fresh baseline's results.json (`metrics --run` writes it)")


def arm_dir(arm: str) -> Path:
    return record_runs()[arm]


def arm_manifest(arm: str) -> Manifest:
    return Manifest.load(arm_dir(arm) / "manifest.json")


def arm_results(arm: str) -> dict:
    return _json(arm_dir(arm) / "results.json", f"the {arm} run's results.json (`metrics --run` writes it)")


def arm_adoption(arm: str) -> dict:
    return _json(arm_dir(arm) / "adoption.json", f"the {arm} run's adoption.json (`report --run <arm> --against "
                                                  f"<baseline>` writes it)")


def expected_tasks() -> list[str]:
    """The fresh set's six task keys (Decision 37), not the held-out baseline's worst."""
    return sorted(task.key for task in load_set(FRESH))


def recompute(arm: str) -> tuple[ArmStats, ArmStats, Adoption]:
    """`report --against` on the arm's own tasks: both stats and the rule's decision, from the two results.json."""
    sessions = arm_results(arm)["sessions"]
    tasks = {s["task"] for s in sessions}
    base = arm_stats(baseline_results()["sessions"], tasks)
    mine = arm_stats(sessions, tasks)
    return mine, base, adopt(mine, base)


def _decision(arm: str) -> Adoption:
    """The Adoption an arm's adoption.json records, with `ships` as recorded (a provisional record never ships)."""
    d = arm_adoption(arm)["decision"]
    return Adoption(d["ships"], d["success_gain"], d["must_gain"],
                    d["token_ratio"] if d["token_ratio"] is not None else float("inf"),
                    d["quality"], d["cost"], d["why"])


def shipping() -> list[str]:
    """The features that ship: `stack` over the three singles and the combined arm, from the recorded decisions."""
    decisions = {arm: _decision(arm) for arm in ARMS}
    stats = {arm: ArmStats(**arm_adoption(arm)["arm_stats"]) for arm in SINGLES}
    return stack(decisions["combined"], {arm: decisions[arm] for arm in SINGLES}, stats)


# -- the four runs ----------------------------------------------------------------------------------------

def test_four_arm_runs_exist_one_for_each_arm():
    for arm in ARMS:
        arm_dir(arm)


def _fake_run(runs: Path, name: str, arm: str, sets: list[str]) -> None:
    (runs / name).mkdir(parents=True)
    (runs / name / "manifest.json").write_text(json.dumps({"arm": arm, "sets": sets}), encoding="utf-8")


def test_a_later_run_of_an_arm_or_a_second_fresh_baseline_leaves_the_record_as_it_is(tmp_path):
    record = {"record": 1, "baseline": "1e-baseline", "arms": {arm: f"1e-{arm}" for arm in ARMS}}
    _fake_run(tmp_path, "1e-baseline", "baseline", [FRESH])
    for arm in ARMS:
        _fake_run(tmp_path, f"1e-{arm}", arm, [FRESH])
    want = {"baseline": tmp_path / "1e-baseline", **{arm: tmp_path / f"1e-{arm}" for arm in ARMS}}
    assert pinned_runs(record, tmp_path) == want
    _fake_run(tmp_path, "later-baseline", "baseline", [FRESH])
    for arm in ARMS:
        _fake_run(tmp_path, f"later-{arm}", arm, [FRESH])
    _fake_run(tmp_path, "later-web", "web", [FRESH])
    assert pinned_runs(record, tmp_path) == want


def test_the_record_refuses_a_run_named_for_the_wrong_arm(tmp_path):
    record = {"record": 1, "baseline": "1e-baseline", "arms": {arm: f"1e-{arm}" for arm in ARMS}}
    _fake_run(tmp_path, "1e-baseline", "baseline", [FRESH])
    for arm in ARMS:
        _fake_run(tmp_path, f"1e-{arm}", "review" if arm == "strict" else arm, [FRESH])
    with pytest.raises(AssertionError, match="strict"):
        pinned_runs(record, tmp_path)


def test_the_fresh_baseline_has_12_scored_sessions_on_the_fresh_set():
    want = expected_tasks()
    _need(len(want) == TASKS, f"the fresh set has {len(want)} tasks, not {TASKS}: {want}")
    m, r = Manifest.load(RUNS / baseline_name() / "manifest.json"), baseline_results()
    assert m.sets == [FRESH], f"the fresh baseline {m.run} is planned on {m.sets}, not on the fresh set alone"
    bar = json.loads((BARS / "m3a.json").read_text(encoding="utf-8"))  # M3a's bar: the held-out baseline at B
    assert m.commit == bar["commit"], (f"the fresh baseline {m.run} ran at {m.commit}, not at the baseline's "
                                       f"commit B {bar['commit']} (plan it with --checkout .worktrees/1e-baseline)")
    assert m.attempts == ATTEMPTS, f"the fresh baseline plans {m.attempts} attempt(s) per task, not {ATTEMPTS}"
    assert sorted({e.task for e in m.sessions}) == want, f"the fresh baseline's tasks differ from {want}"
    assert len(m.sessions) == SESSIONS, f"the fresh baseline {m.run} has {len(m.sessions)} sessions, not {SESSIONS}"
    assert r["unscored"] == 0 and r["scored"] + r["failed"] == SESSIONS, (
        f"results.json of the fresh baseline counts {r['scored']} scored, {r['failed']} failed, {r['unscored']} "
        f"unscored (run `metrics` again after the last scoring)")


def test_each_arm_run_has_12_scored_sessions_on_the_fresh_sets_six_tasks():
    want = expected_tasks()
    _need(len(want) == TASKS, f"the fresh set has {len(want)} tasks, not {TASKS}: {want}")
    for arm in ARMS:
        m, r = arm_manifest(arm), arm_results(arm)
        assert len(m.sessions) == SESSIONS, f"the {arm} run {m.run} has {len(m.sessions)} sessions, not {SESSIONS}"
        not_scored = {e.id: e.state for e in m.sessions if e.state != "scored"}
        assert not not_scored, f"sessions of the {arm} run {m.run} not in state 'scored': {not_scored}"
        assert r["scored"] == SESSIONS and r["failed"] == 0 and r["unscored"] == 0, (
            f"results.json of the {arm} run counts {r['scored']} scored, {r['failed']} failed, {r['unscored']} "
            f"unscored; {SESSIONS}, 0 and 0 are expected (run `metrics` again after the last scoring)")
        assert r["arm"] == arm and r["run"] == m.run, (
            f"results.json is of run {r['run']!r} arm {r['arm']!r}, not of {m.run} ({arm})")
        assert m.attempts == ATTEMPTS, f"the {arm} run plans {m.attempts} attempt(s) per task, not {ATTEMPTS}"
        found = sorted({s["task"] for s in r["sessions"]})
        assert found == want, (f"the {arm} run's tasks are not the fresh set's {TASKS}: missing "
                               f"{sorted(set(want) - set(found))}, extra {sorted(set(found) - set(want))}")
        assert sorted({e.task for e in m.sessions}) == want, f"the {arm} manifest's tasks differ from {want}"
        for task in want:
            n = sum(1 for s in r["sessions"] if s["task"] == task)
            assert n == ATTEMPTS, f"the {arm} run has {n} session(s) of {task}, not {ATTEMPTS}"


# -- the decisions ----------------------------------------------------------------------------------------

def test_each_arm_run_has_an_adoption_json_for_the_baseline_and_its_tasks():
    want = expected_tasks()
    for arm in ARMS:
        a = arm_adoption(arm)
        assert a.get("adoption") == 1, f"the {arm} adoption.json is format {a.get('adoption')!r}, not 1"
        run = arm_manifest(arm).run
        assert a["arm"] == run, f"the {arm} adoption.json is of run {a['arm']!r}, not {run!r}"
        assert a["baseline"] == baseline_name(), (
            f"the {arm} adoption.json is against {a['baseline']!r}, not the fresh baseline {baseline_name()!r}")
        assert sorted(a["tasks"]) == want, f"the {arm} adoption.json's tasks {a['tasks']} are not {want}"


def test_each_decision_recomputes_from_the_two_results_json_files_with_adopt():
    for arm in ARMS:
        mine, base, found = recompute(arm)
        a = arm_adoption(arm)
        assert a["arm_stats"] == _as_dict(mine), (
            f"the {arm} adoption.json's arm_stats {a['arm_stats']} are not recomputed from results.json "
            f"{_as_dict(mine)} (run `report --run <arm> --against <baseline>` again)")
        assert a["base_stats"] == _as_dict(base), (
            f"the {arm} adoption.json's base_stats {a['base_stats']} are not recomputed from the baseline's "
            f"results.json {_as_dict(base)} (run `report --run <arm> --against <baseline>` again)")
        d = a["decision"]
        assert d["computed_ships"] == found.ships, (
            f"the {arm} adoption.json says the rule alone ships={d['computed_ships']}, adopt() on the two "
            f"results.json says {found.ships} ({found.why})")
        assert (d["success_gain"], d["quality"], d["cost"]) == (found.success_gain, found.quality, found.cost), (
            f"the {arm} adoption.json's gain/quality/cost differ from adopt(): {d} against {found}")
        if a["provisional"]:  # a record that rests on an untrusted or unfinished baseline never ships
            assert d["ships"] is False, f"the {arm} adoption is provisional yet ships: {d}"
        else:
            assert d["ships"] == found.ships, (
                f"the {arm} adoption.json ships={d['ships']} but adopt() says {found.ships} ({found.why})")


def _as_dict(stats: ArmStats) -> dict:
    return {"sessions": stats.sessions, "successes": stats.successes, "must_met": stats.must_met,
            "must_total": stats.must_total, "tokens_mean": stats.tokens_mean, "tokens_unknown": stats.tokens_unknown}


def test_no_decision_rests_on_a_provisional_baseline():
    provisional = {arm: arm_adoption(arm)["provisional_reason"] for arm in ARMS if arm_adoption(arm)["provisional"]}
    assert not provisional, (f"adoption records that are provisional (the baseline is not final or trusted): "
                             f"{provisional}")


# -- ADOPTION.md ------------------------------------------------------------------------------------------

def _adoption_text() -> str:
    _need(ADOPTION_MD.is_file(), f"evals/ADOPTION.md is missing: no file at {ADOPTION_MD} (Task 11 writes the four "
                                 f"decisions and the stacking there)")
    return ADOPTION_MD.read_text(encoding="utf-8")


def test_adoption_md_names_each_arm_and_its_decision():
    text = _adoption_text()
    lines = text.splitlines()
    for arm in ARMS:
        ships = _decision(arm).ships
        mine = [ln for ln in lines if re.search(rf"\b{arm}\b", ln, re.IGNORECASE)]
        assert mine, f"evals/ADOPTION.md never names the {arm} arm"
        negative = re.compile(r"\bnot\s+(?:ship|stack|merge)|\bdoes not\b|\bno ship\b", re.IGNORECASE)
        positive = re.compile(r"\b(?:ships|shipped|stacks|stacked|adopted)\b", re.IGNORECASE)
        said_yes = any(positive.search(ln) and not negative.search(ln) for ln in mine)
        said_no = any(negative.search(ln) for ln in mine)
        if ships:
            assert said_yes, (f"the {arm} arm ships (adoption.json) but no line of evals/ADOPTION.md that names it "
                              f"says so: {mine}")
        else:
            assert said_no, (f"the {arm} arm does not ship (adoption.json) but no line of evals/ADOPTION.md that "
                             f"names it says so: {mine}")
    assert re.search(r"stack", text, re.IGNORECASE), "evals/ADOPTION.md says nothing of the stacking"


# -- what ships is in the checkout, what does not is gone --------------------------------------------------

def test_a_feature_that_does_not_ship_is_gone_from_this_checkout_and_one_that_ships_is_present():
    ships = set(shipping())
    wrong = []
    for arm in SINGLES:
        path = MODULES[arm]
        if arm in ships and not path.exists():
            wrong.append(f"{arm} ships but {path.relative_to(REPO)} is not in this checkout (a revert took it out?)")
        if arm not in ships and path.exists():
            wrong.append(f"{arm} does not ship but {path.relative_to(REPO)} is still in this checkout "
                         f"(`git revert --no-edit <its product commit>` on 1e-evals, newest first)")
    assert not wrong, "this checkout does not match the adoption record:\n" + "\n".join(wrong)
