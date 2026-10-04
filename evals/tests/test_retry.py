"""Failed sessions: usage that is not known, and the re-run policy (1e spec Decision 32). A session that crashed for
a reason that is not aicad's (the service, the harness, a crash before its first aicad call) may be run again;
the first attempt's files are kept under `attempts/<n>/` and the manifest keeps the history. A crash or hang aicad
caused stays a failure. Runs are canned in `tmp_path`; no agent is started."""
import json
import shutil

import pytest

from evals import __main__ as cli
from evals import gates, model, report, runner, scoring, tasks
from evals.model import FAILED, HarnessError, Manifest, session_dir

from .test_report import BASELINE, FIXTURES, edit_json, results
from .test_runner import DATE, prepared_run

RECORD = json.dumps({"trace": 1, "command": "build", "target": "parts/plate.py", "source_hash": "sha256:a"})


def fail(manifest, rd, session="plate-1", *, calls=0, cause="the agent service dropped the connection"):
    """Leave a session as a crash would: some files in its directory, `calls` records in its trace, then failed."""
    sdir = session_dir(rd, session)
    (sdir / "project" / "parts").mkdir(parents=True, exist_ok=True)
    (sdir / "project" / "parts" / "plate.py").write_text(f"# attempt {len(manifest.entry(session).history) + 1}\n")
    (sdir / "trace.jsonl").write_text((RECORD + "\n") * calls)
    runner.collect(manifest, rd, session, failed=cause, tokens=None, tool_uses=None, wall_ms=None)


@pytest.fixture
def sandbox(runs, task_root, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs)
    monkeypatch.setattr(tasks, "TASKS_DIR", task_root)
    return runs


# -- usage that is not known -----------------------------------------------------------------------------

def test_a_failed_sessions_usage_is_null_when_not_given(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", failed="timed out", tokens=None, tool_uses=None, wall_ms=None)
    usage = json.loads((session_dir(rd, "plate-1") / "usage.json").read_text())
    assert usage == {"tokens": None, "tool_uses": None, "wall_ms": None, "failure": "timed out"}


def test_a_collected_session_still_needs_every_figure(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    with pytest.raises(HarnessError, match="tokens"):
        runner.collect(manifest, rd, "plate-1", report="x", tokens=None, tool_uses=1, wall_ms=1)


def test_collect_failed_records_what_the_agent_result_gave_and_notes_what_it_did_not(sandbox, checkout, capsys):
    assert cli.main(["plan", "--set", "held-out,modification", "--arm", "pilot", "--attempts", "1",
                     "--checkout", str(checkout), "--date", DATE]) == 0
    assert cli.main(["prepare", "--run", "2026-10-03-pilot"]) == 0
    capsys.readouterr()
    run = ["--run", "2026-10-03-pilot"]
    assert cli.main(["collect", *run, "--session", "plate-1", "--failed", "timed out"]) == 0
    assert "no recorded usage" in capsys.readouterr().out
    sdir = sandbox / "2026-10-03-pilot" / "sessions"
    assert json.loads((sdir / "plate-1" / "usage.json").read_text())["tokens"] is None
    assert cli.main(["collect", *run, "--session", "plate_wider-1", "--failed", "timed out", "--tokens", "5000",
                     "--tool-uses", "7", "--wall", "120000"]) == 0
    assert "no recorded usage" not in capsys.readouterr().out
    assert json.loads((sdir / "plate_wider-1" / "usage.json").read_text()) == {
        "tokens": 5000, "tool_uses": 7, "wall_ms": 120000, "failure": "timed out"}


# -- re-running a failed session -------------------------------------------------------------------------

def test_a_retry_keeps_the_first_attempt_and_plans_the_session_again(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=0)
    sdir = session_dir(rd, "plate-1")
    dest = runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="the agent died on its first message")
    assert dest == sdir / "attempts" / "1"
    assert (dest / "project" / "parts" / "plate.py").read_text() == "# attempt 1\n"
    assert json.loads((dest / "usage.json").read_text())["failure"] == "the agent service dropped the connection"
    assert (dest / "trace.jsonl").exists()
    assert not (sdir / "project").exists() and not (sdir / "usage.json").exists()
    assert not (sdir / "trace.jsonl").exists()  # a new trace starts empty: the wrapper appends
    entry = manifest.entry("plate-1")
    assert (entry.state, entry.failure) == ("planned", None)
    [record] = entry.history
    assert record == {"attempt": 1, "kind": "retry", "state": "failed",
                      "failure": "the agent service dropped the connection", "cause": "no-aicad-call",
                      "reason": "the agent died on its first message", "calls": 0,
                      "archived": ["project", "usage.json", "trace.jsonl"]}
    assert Manifest.load(rd / "manifest.json").entry("plate-1").history == [record]  # on disk

    prompts = runner.prepare(manifest, rd, task_root=task_root, session="plate-1")  # afresh
    assert len(prompts) == 1 and manifest.entry("plate-1").state == "prepared"
    assert (sdir / "project").is_dir() and not (sdir / "project" / "parts" / "plate.py").exists()
    assert (dest / "project" / "parts" / "plate.py").exists()  # the first attempt is untouched


def test_a_retry_keeps_the_rounds_a_rescore_set_aside(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=0)
    sdir = session_dir(rd, "plate-1")
    kept = sdir / "scoring-rounds" / "0"
    (kept / "verdicts").mkdir(parents=True)
    (kept / "verdicts" / "primary.json").write_text("{}")
    (kept / "round.json").write_text('{"round": 0}')
    dest = runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="the agent died on its first message")
    assert not (sdir / "scoring-rounds").exists()
    assert (dest / "scoring-rounds" / "0" / "verdicts" / "primary.json").read_text() == "{}"
    assert (dest / "scoring-rounds" / "0" / "round.json").is_file()
    assert "scoring-rounds" in manifest.entry("plate-1").history[0]["archived"]


def test_a_session_is_retried_at_most_once_and_a_second_failure_stands(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=3)
    runner.retry(manifest, rd, "plate-1", cause="api-error", reason="a 529 from the service")
    runner.prepare(manifest, rd, task_root=task_root, session="plate-1")
    fail(manifest, rd, calls=1, cause="the harness lost the agent")
    for cause in ("harness-error", "api-error", "no-aicad-call"):
        with pytest.raises(HarnessError, match="at most once"):
            runner.retry(manifest, rd, "plate-1", cause=cause, reason="again")
    assert manifest.entry("plate-1").state == FAILED  # it stays failed: nothing moved
    assert (session_dir(rd, "plate-1") / "project" / "parts" / "plate.py").read_text() == "# attempt 2\n"
    assert [h["attempt"] for h in manifest.entry("plate-1").history] == [1]


def test_a_recollection_is_not_a_retry_and_attempt_numbers_continue(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="first", tokens=1, tool_uses=1, wall_ms=1)
    runner.collect(manifest, rd, "plate-1", report="second", tokens=2, tool_uses=2, wall_ms=2, force=True)
    fail_after = session_dir(rd, "plate-1")
    (fail_after / "trace.jsonl").write_text("")
    runner.collect(manifest, rd, "plate-1", failed="then it crashed", tokens=None, tool_uses=None, wall_ms=None,
                   force=True)
    runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="it died on its first message")
    assert [(h["attempt"], h["kind"]) for h in manifest.entry("plate-1").history] == [
        (1, "recollect"), (2, "recollect"), (3, "retry")]
    assert (fail_after / "attempts" / "3").is_dir()


def test_a_crash_before_the_first_call_needs_an_empty_trace(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=2)
    with pytest.raises(HarnessError, match="2 aicad call"):
        runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="it died early")
    assert manifest.entry("plate-1").state == FAILED  # nothing moved
    assert (session_dir(rd, "plate-1") / "project").is_dir()
    runner.retry(manifest, rd, "plate-1", cause="api-error", reason="the service failed mid-session")  # the trace is data


def test_only_infrastructure_causes_may_retry_a_session(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=4)
    for cause in ("aicad-crash", "build-hang", "", "timeout"):
        with pytest.raises(HarnessError, match="not a cause"):
            runner.retry(manifest, rd, "plate-1", cause=cause, reason="whatever")
    with pytest.raises(HarnessError, match="reason"):
        runner.retry(manifest, rd, "plate-1", cause="api-error", reason="  ")
    assert manifest.entry("plate-1").state == FAILED and manifest.entry("plate-1").history == []


def test_only_a_failed_session_can_be_retried(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="done", tokens=1, tool_uses=1, wall_ms=1)
    for session in ("plate-1", "plate-2"):  # ran; prepared
        with pytest.raises(HarnessError, match="only a failed session"):
            runner.retry(manifest, rd, session, cause="api-error", reason="x")


def test_a_forced_recollection_keeps_what_it_replaces(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="first", tokens=1, tool_uses=1, wall_ms=1)
    assert manifest.entry("plate-1").history == []  # the first collection replaces nothing
    runner.collect(manifest, rd, "plate-1", report="second", tokens=2, tool_uses=2, wall_ms=2, force=True)
    sdir = session_dir(rd, "plate-1")
    assert (sdir / "report.md").read_text() == "second"
    assert (sdir / "attempts" / "1" / "report.md").read_text() == "first"
    assert json.loads((sdir / "attempts" / "1" / "usage.json").read_text())["tokens"] == 1
    [record] = manifest.entry("plate-1").history
    assert (record["kind"], record["state"], record["archived"]) == ("recollect", "ran", ["report.md", "usage.json"])


def test_the_retry_command_and_status(sandbox, checkout, capsys):
    assert cli.main(["plan", "--set", "held-out,modification", "--arm", "pilot", "--attempts", "1",
                     "--checkout", str(checkout), "--date", DATE]) == 0
    assert cli.main(["prepare", "--run", "2026-10-03-pilot"]) == 0
    run = ["--run", "2026-10-03-pilot"]
    assert cli.main(["collect", *run, "--session", "plate-1", "--failed", "api died"]) == 0
    capsys.readouterr()
    assert cli.main(["retry", *run, "--session", "plate-1", "--cause", "api-error", "--reason", "a 529"]) == 0
    out = capsys.readouterr().out
    assert "first attempt is kept" in out and "planned again" in out
    assert cli.main(["status", *run]) == 0
    out = capsys.readouterr().out
    assert "planned: 1" in out and "kept attempts" in out and "plate-1: 1 retry (api-error)" in out
    assert cli.main(["retry", *run, "--session", "plate-1", "--cause", "api-error", "--reason", "x"]) == 1  # planned
    assert "only a failed session" in capsys.readouterr().err
    with pytest.raises(SystemExit):  # an aicad-caused crash is not a choice
        cli.main(["retry", *run, "--session", "plate-1", "--cause", "aicad-crash", "--reason", "x"])


# -- what the report says ---------------------------------------------------------------------------------

def test_the_report_lists_every_kept_attempt_with_its_cause(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIXTURES, runs)
    history = [{"attempt": 1, "kind": "retry", "state": "failed", "failure": "x", "cause": "api-error",
                "reason": "a 529 from the service", "calls": 0, "archived": ["project"]}]
    edit_json(runs / BASELINE / "manifest.json", lambda d: d["sessions"][3].update(history=history))
    out = results(BASELINE, runs)
    assert out["reruns"] == [{"session": "plate_wider-2", "attempt": 1, "kind": "retry", "cause": "api-error",
                              "reason": "a 529 from the service", "calls": 0}]
    text = report.report_text(out)
    assert "plate_wider-2 attempt 1: retry, cause api-error: a 529 from the service (0 aicad call(s)" in text
    assert results(BASELINE)["reruns"] == []  # the canned run has none


# -- the guards --------------------------------------------------------------------------------------------

def aicad_failure(**changes) -> str:
    return json.dumps({"trace": 1, "command": "build", "target": "parts/plate.py", "source_hash": "sha256:a",
                       "error": None, "diagnostics": [], **changes})


@pytest.mark.parametrize("record", [
    {"error": "kernel-crash"}, {"error": "kernel-timeout"}, {"error": "worker-exit"},
    {"diagnostics": [{"code": "thin-wall", "level": "warning", "path": "P", "allowed": False},
                     {"code": "kernel-crash", "level": "error", "path": "P", "allowed": False}]},
    {"diagnostics": [{"code": "worker-exit", "level": "error", "path": "P", "allowed": True}]}])
@pytest.mark.parametrize("cause", ["api-error", "harness-error"])
def test_a_trace_with_an_aicad_failure_is_never_retried(runs, checkout, task_root, record, cause):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=1)
    trace = session_dir(rd, "plate-1") / "trace.jsonl"
    trace.write_text(RECORD + "\n" + aicad_failure(**record) + "\n")
    with pytest.raises(HarnessError, match="call 2 of its trace is an aicad failure"):
        runner.retry(manifest, rd, "plate-1", cause=cause, reason="the service failed")
    assert manifest.entry("plate-1").state == FAILED and manifest.entry("plate-1").history == []
    assert (session_dir(rd, "plate-1") / "project").is_dir()  # nothing moved


def test_other_codes_and_errors_in_the_trace_do_not_block_a_retry(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=0)
    (session_dir(rd, "plate-1") / "trace.jsonl").write_text(
        aicad_failure(error="bad-request", diagnostics=[{"code": "thin-wall", "level": "warning"}]) + "\n")
    runner.retry(manifest, rd, "plate-1", cause="api-error", reason="a 529 from the service")
    assert manifest.entry("plate-1").state == "planned"


def test_no_aicad_call_needs_a_trace_that_exists_and_is_empty(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    sdir = session_dir(rd, "plate-1")
    assert (sdir / "trace.jsonl").read_text() == ""  # `prepare` makes it, empty
    fail(manifest, rd, calls=0)
    (sdir / "trace.jsonl").unlink()  # missing: the agent may have bypassed bin/aicad
    with pytest.raises(HarnessError, match="does not exist.*bypassed"):
        runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="it died on its first message")
    (sdir / "trace.jsonl").write_text("not a record\n")  # not empty either
    with pytest.raises(HarnessError, match="aicad call"):
        runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="it died on its first message")
    assert manifest.entry("plate-1").state == FAILED
    (sdir / "trace.jsonl").write_text("")
    runner.retry(manifest, rd, "plate-1", cause="no-aicad-call", reason="it died on its first message")
    assert manifest.entry("plate-1").state == "planned"


def test_a_session_that_never_called_aicad_is_noted_at_collection(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="x", tokens=1, tool_uses=1, wall_ms=1)
    notes = runner.collection_notes(rd, "plate-1", tasks.find_task("held-out/plate", task_root))
    assert any("trace.jsonl is empty" in n for n in notes)


def test_attempts_are_evidence_and_never_reach_the_figures(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIXTURES, runs)
    before = results(BASELINE, runs)
    manifest = Manifest.load(runs / BASELINE / "manifest.json")
    for session in ("plate-2", "plate_wider-2"):  # a scored session and a failed one
        stale = session_dir(runs / BASELINE, session) / "attempts" / "1"
        (stale / "verdicts").mkdir(parents=True)
        # everything contradicts the live files: a failed gate, all-no verdicts, other usage and a regressing trace
        (stale / "gates.json").write_text(json.dumps({"gates": 1, "passed": False, "keeps": {}, "strict": None,
                                                      "build": {"passed": False}, "test": {"passed": False}}))
        (stale / "verdicts" / "primary.json").write_text(json.dumps({"verdict": 1, "packet": "b", "scorer": "primary",
                                                                     "items": []}))
        (stale / "usage.json").write_text(json.dumps({"tokens": 1, "tool_uses": 1, "wall_ms": 1}))
        (stale / "trace.jsonl").write_text(aicad_failure(error="kernel-crash") + "\n")
        (stale / "report.md").write_text("## Check items\n\n- `designing-an-object/intake`: **does not hold**.\n")
    assert results(BASELINE, runs) == before
    for entry in manifest.sessions:
        if entry.state == "scored":
            assert scoring.final_items(runs / BASELINE, entry) == scoring.final_items(FIXTURES / BASELINE, entry)
    assert scoring.double_scored(manifest, runs / BASELINE) == scoring.double_scored(manifest, FIXTURES / BASELINE)
    assert gates.run_gates(manifest, runs / BASELINE, task_root=None, session=None) == []  # none is `ran`


def test_the_report_counts_the_runs_retries(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIXTURES, runs)
    assert "- Retries: 0" in report.report_text(results(BASELINE))
    retry = {"attempt": 1, "kind": "retry", "state": "failed", "failure": "x", "cause": "api-error",
             "reason": "a 529", "calls": 0, "archived": []}
    recollect = {**retry, "attempt": 2, "kind": "recollect", "cause": None}
    edit_json(runs / BASELINE / "manifest.json", lambda d: d["sessions"][3].update(history=[retry, recollect]))
    assert "- Retries: 1 (a failed session is run again at most once" in report.report_text(results(BASELINE, runs))
