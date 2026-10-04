"""The baseline's record (1e Task 7), written before the run and failing until the record exists.

The record is `evals/bars/m3a.json` (written by `freeze --as m3a`) and the run it names, `evals/runs/<run>/`: the
manifest, every session's verdicts, `results.json` and `REPORT.md`. The run's directory name is read from the
bar, never written here, so the test follows the record whatever its date. Until Task 11 re-gates the projects
under `--strict`, a session's `check_quality` may be null: its key must be there, its value is not asserted.

A missing piece is a failed assertion that says what is missing, never a skip."""
import json
import re
from functools import cache
from pathlib import Path

from evals import scoring
from evals.model import RUNS, Manifest
from evals.report import BARS, read_acceptance
from evals.tasks import load_set

BAR = BARS / "m3a.json"
SETS = ("held-out", "modification")
ATTEMPTS = 2
SCORERS_SEEN = ("primary", "second", "recheck")
# the keys of `evals.metrics.session_metrics` (Task 4), and of the dicts inside it
SESSION_KEYS = ("session", "task", "set", "attempt", "state", "gates", "success", "must_haves", "check_items",
                "iterations", "regressions", "edits", "regression_rate", "cost", "calibration", "attribution",
                "check_quality", "trace")
NESTED_KEYS = {"gates": ("build", "test", "export", "determinism", "passed"),
               "must_haves": ("met", "total", "fraction"),
               "check_items": ("held", "applicable", "fraction"),
               "cost": ("tokens", "tool_uses", "wall_ms"),
               "calibration": ("claimed_holds", "agreed", "precision", "claimed_conventional"),
               "trace": ("calls", "bad_lines")}
TOP_KEYS = ("results", "run", "arm", "commit", "agent_model", "scorer_model", "sets", "sessions", "tasks",
            "headline", "agreement", "scored", "failed", "unscored", "unscored_sessions", "reruns")


def _need(condition, message: str) -> None:
    assert condition, message


def _json(path: Path, what: str):
    _need(path.is_file(), f"{what} is missing: no file at {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise AssertionError(f"{what} at {path} is not JSON ({error})") from None


@cache
def bar() -> dict:
    data = _json(BAR, "the M3a bar (`freeze --as m3a` writes it once the baseline is scored)")
    _need(isinstance(data.get("run"), str) and data["run"],
          f"the bar {BAR} names no baseline run (a non-empty string 'run' is expected)")
    return data


def run_dir() -> Path:
    path = RUNS / bar()["run"]
    _need(path.is_dir(), f"the baseline run the bar names, {bar()['run']!r}, is missing: no directory {path}")
    return path


@cache
def manifest() -> Manifest:
    path = run_dir() / "manifest.json"
    _need(path.is_file(), f"the baseline run's manifest is missing: no file at {path}")
    return Manifest.load(path)


@cache
def results() -> dict:
    return _json(run_dir() / "results.json", "the baseline's results.json (`metrics --run` writes it)")


def report_text() -> str:
    path = run_dir() / "REPORT.md"
    _need(path.is_file(), f"the baseline's REPORT.md is missing: no file at {path} (`report --run` writes it)")
    return path.read_text(encoding="utf-8")


def expected_tasks() -> set[str]:
    return {task.key for name in SETS for task in load_set(name)}


def verdict_files(entry) -> list[Path]:
    return sorted((run_dir() / "sessions" / entry.id / "verdicts").glob("*.json"))


# -- the run ----------------------------------------------------------------------------------------------

def test_the_bar_names_a_baseline_run_that_exists():
    data = bar()
    assert data.get("bar") == 1 and data.get("name") == "m3a", (
        f"{BAR} is not the m3a bar (expected \"bar\": 1 and \"name\": \"m3a\", got {data.get('bar')!r} and "
        f"{data.get('name')!r})")
    run_dir()
    assert manifest().run == data["run"], (
        f"the manifest's run name {manifest().run!r} is not the bar's {data['run']!r}")


def test_the_run_is_a_baseline_over_the_held_out_and_modification_sets():
    m = manifest()
    assert m.arm == "baseline", f"the run {m.run} is arm {m.arm!r}, not the baseline"
    assert sorted(m.sets) == sorted(SETS), f"the run {m.run} plans sets {m.sets}, not {list(SETS)}"
    assert m.attempts == ATTEMPTS, f"the run {m.run} plans {m.attempts} attempt(s) per task, not {ATTEMPTS}"
    assert re.fullmatch(r"[0-9a-f]{7,40}", m.commit or ""), (
        f"the run {m.run} records no commit B (its manifest's 'commit' is {m.commit!r})")
    assert (m.tasks is None) or set(m.tasks) == expected_tasks(), (
        f"the run {m.run} was planned on tasks {m.tasks}, not on every held-out and modification task")


def test_the_manifest_has_24_sessions_over_the_12_tasks_two_attempts_each():
    m = manifest()
    want = expected_tasks()
    assert len(want) == 12, f"the held-out and modification sets hold {len(want)} tasks, not 12: {sorted(want)}"
    assert len(m.sessions) == 24, f"the manifest of {m.run} has {len(m.sessions)} sessions, not 24"
    found = {e.task for e in m.sessions}
    assert found == want, (f"the manifest's tasks differ from the 12 held-out and modification tasks: missing "
                           f"{sorted(want - found)}, extra {sorted(found - want)}")
    for task in sorted(want):
        attempts = sorted(e.attempt for e in m.sessions if e.task == task)
        assert attempts == list(range(1, ATTEMPTS + 1)), (
            f"{task} has attempts {attempts} in the manifest, not 1 to {ATTEMPTS}")


def test_every_session_is_scored():
    m = manifest()
    not_scored = {e.id: e.state for e in m.sessions if e.state != "scored"}
    assert not not_scored, f"sessions of {m.run} not in state 'scored' (a failed one counts as not scored): {not_scored}"


# -- results.json -----------------------------------------------------------------------------------------

def test_results_json_is_this_run_with_every_session_scored():
    r, m = results(), manifest()
    missing = [k for k in TOP_KEYS if k not in r]
    assert not missing, f"results.json of {m.run} lacks top-level keys {missing}"
    assert r["results"] == 1, f"results.json of {m.run} is format {r['results']!r}, not 1"
    assert r["run"] == m.run and r["arm"] == "baseline", (
        f"results.json is of run {r['run']!r} arm {r['arm']!r}, not of {m.run} (baseline)")
    assert r["commit"] == m.commit, f"results.json commit {r['commit']!r} is not the manifest's {m.commit!r}"
    assert r["scored"] == 24 and r["failed"] == 0 and r["unscored"] == 0, (
        f"results.json counts {r['scored']} scored, {r['failed']} failed, {r['unscored']} unscored "
        f"({r['unscored_sessions']}); 24, 0 and 0 are expected (run `metrics` again after the last scoring)")
    ids = sorted(s["session"] for s in r["sessions"])
    assert ids == sorted(e.id for e in m.sessions), (
        f"results.json's sessions differ from the manifest's: only in results "
        f"{sorted(set(ids) - {e.id for e in m.sessions})}, only in the manifest "
        f"{sorted({e.id for e in m.sessions} - set(ids))}")
    assert all(s["state"] == "scored" for s in r["sessions"]), (
        f"results.json has sessions that are not scored: "
        f"{[s['session'] for s in r['sessions'] if s['state'] != 'scored']}")


def test_every_session_in_results_json_has_every_metric_key():
    problems = []
    for s in results()["sessions"]:
        for key in SESSION_KEYS:
            if key not in s:
                problems.append(f"{s.get('session')}: no {key!r}")
        for key, inner in NESTED_KEYS.items():
            block = s.get(key)
            if not isinstance(block, dict):
                problems.append(f"{s.get('session')}: {key!r} is {block!r}, not an object")
                continue
            problems += [f"{s.get('session')}: {key!r} lacks {name!r}" for name in inner if name not in block]
        # `check_quality` may be null until Task 11 re-gates the projects (the key is required, not the value)
        for key in ("regression_rate",):
            if key in s and s[key] is not None and not isinstance(s[key], (int, float)):
                problems.append(f"{s.get('session')}: {key!r} is {s[key]!r}, not a number or null")
        if not isinstance(s.get("attribution"), list):
            problems.append(f"{s.get('session')}: 'attribution' is {s.get('attribution')!r}, not a list")
        if not isinstance(s.get("success"), bool):
            problems.append(f"{s.get('session')}: 'success' is {s.get('success')!r}, not a boolean")
        for key in ("iterations", "regressions", "edits"):
            if key in s and (not isinstance(s[key], int) or isinstance(s[key], bool)):
                problems.append(f"{s.get('session')}: {key!r} is {s[key]!r}, not a whole number")
    assert not problems, "results.json sessions lack metrics:\n" + "\n".join(problems)


def test_results_json_has_a_row_for_each_task_and_the_headline():
    r = results()
    assert set(r["tasks"]) == expected_tasks(), (
        f"results.json's per-task rows differ from the 12 tasks: missing {sorted(expected_tasks() - set(r['tasks']))}, "
        f"extra {sorted(set(r['tasks']) - expected_tasks())}")
    short = {k: t["sessions"] for k, t in r["tasks"].items() if t["sessions"] != ATTEMPTS}
    assert not short, f"tasks in results.json without {ATTEMPTS} sessions each: {short}"
    h = r["headline"]
    assert h.get("rate") is not None, "results.json's headline has no rate (no held-out or modification session)"
    assert h["held_out"]["sessions"] == 14 and h["modification"]["sessions"] == 10, (
        f"the headline counts {h['held_out']['sessions']} held-out and {h['modification']['sessions']} "
        f"modification sessions, not 14 and 10")
    assert h["denominator"] == 34, f"the headline's denominator is {h['denominator']}, not 14 + 2 x 10 = 34"


# -- the verdicts -----------------------------------------------------------------------------------------

def test_every_session_has_a_primary_verdict_and_the_sampled_ones_a_second():
    m = manifest()
    missing = [e.id for e in m.sessions if not (run_dir() / "sessions" / e.id / "verdicts" / "primary.json").is_file()]
    assert not missing, f"sessions with no verdicts/primary.json: {missing}"
    second = [e for e in m.sessions if e.second]
    assert len(second) == 6, f"{len(second)} sessions are in the second scorer's sample, not 6 (a quarter of 24)"
    absent = [e.id for e in second if not (run_dir() / "sessions" / e.id / "verdicts" / "second.json").is_file()]
    assert not absent, f"sampled sessions with no verdicts/second.json: {absent}"


def test_every_verdict_file_has_evidence_that_carries_reran():
    problems, files, entries = [], 0, 0
    for entry in manifest().sessions:
        for path in verdict_files(entry):
            files += 1
            verdict = _json(path, f"the verdict {path.name} of {entry.id}")
            for item in verdict.get("items", []):
                for n, ev in enumerate(item.get("evidence", []), 1):
                    entries += 1
                    reran = ev.get("reran")
                    if not isinstance(reran, dict) or "matched" not in reran or "exit" not in reran:
                        problems.append(f"{entry.id}/{path.name} {item.get('id')} evidence {n}: no 'reran' "
                                        f"with 'exit' and 'matched' (got {reran!r})")
    assert files, f"no verdict files under {run_dir() / 'sessions'}/*/verdicts: nothing was scored"
    assert entries, f"the {files} verdict files hold no evidence at all (a yes or no needs evidence)"
    assert not problems, "evidence the harness did not re-run:\n" + "\n".join(problems)


# -- agreement --------------------------------------------------------------------------------------------

def test_agreement_in_results_json_passes_or_was_accepted():
    ag = results()["agreement"]
    assert ag["double_scored"] >= 6, (
        f"agreement compares {ag['double_scored']} double-scored sessions, fewer than the 6 sampled")
    accepted = read_acceptance(run_dir())
    if accepted is not None:  # the user's recorded decision (accept-agreement): it must match the run as it stands
        assert not ag["passes"] and accepted["failing"] == ag["failing"] and accepted["reason"].strip(), (
            f"the recorded acceptance {accepted['failing']} no longer matches the failing items {ag['failing']}")
        return
    assert ag["passes"], (
        f"the scorers' agreement does not pass: failing {ag['failing']}, overall {ag['overall']}, "
        f"kinds {ag['kinds']} (spec 8.3 needs 80% per item, per kind and overall: fix evals/briefs/scorer.md "
        f"and re-score the sample)")


def test_agreement_recomputed_from_the_verdict_files_passes_or_was_accepted():
    m = manifest()
    pairs = scoring.double_scored(m, run_dir())
    assert len(pairs) >= 6, f"only {len(pairs)} sessions have both a primary and a second verdict file, not 6"
    found = scoring.agreement(pairs)
    accepted = read_acceptance(run_dir())
    assert found.passes or (accepted is not None and accepted["failing"] == found.failing()), (
        f"agreement recomputed from the verdict files does not pass: failing {found.failing()}, "
                          f"overall {found.overall}")
    ag = results()["agreement"]
    assert list(found.overall) == ag["overall"], (
        f"results.json's agreement overall {ag['overall']} is stale: the verdict files give {list(found.overall)} "
        f"(run `metrics` again)")


# -- the bar and the report -------------------------------------------------------------------------------

def test_the_bars_tasks_equal_the_manifests():
    data, m, r = bar(), manifest(), results()
    assert set(data.get("tasks", {})) == {e.task for e in m.sessions}, (
        f"the bar's tasks differ from the manifest's: only in the bar "
        f"{sorted(set(data.get('tasks', {})) - {e.task for e in m.sessions})}, only in the manifest "
        f"{sorted({e.task for e in m.sessions} - set(data.get('tasks', {})))}")
    for key, row in data["tasks"].items():
        mine = r["tasks"].get(key)
        assert mine is not None, f"results.json has no row for the bar's task {key}"
        for field in ("sessions", "successes", "must_met", "must_total"):
            assert row.get(field) == mine[field], (
                f"the bar's {key} {field} is {row.get(field)!r}, results.json's is {mine[field]!r}")
    assert data.get("commit") == m.commit, f"the bar's commit {data.get('commit')!r} is not the manifest's {m.commit!r}"
    # the bar was frozen before Decision 37 added a `fresh` count; a results.json made since has it, at zero
    mine = dict(r["headline"])
    if "fresh" not in (data.get("headline") or {}) and mine.get("fresh") == {"successes": 0, "sessions": 0}:
        del mine["fresh"]
    assert data.get("headline") == mine, (
        f"the bar's headline {data.get('headline')} is not results.json's {r['headline']}")


def test_report_md_holds_a_noise_statement():
    text = report_text()
    match = re.search(r"^## Noise\s*\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"REPORT.md of {manifest().run} has no '## Noise' section"
    body = match.group(1).strip()
    assert "noise" in body.lower() and "90% interval" in body, (
        f"REPORT.md's Noise section holds no noise statement (expected it to say how far the run could be off "
        f"by chance, with a 90% interval): {body[:200]!r}")
    assert f"# Run {manifest().run}" in text, f"REPORT.md does not open with '# Run {manifest().run}'"
