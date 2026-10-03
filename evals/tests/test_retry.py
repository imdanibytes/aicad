"""Failed sessions: usage that is not known, and the re-run policy (1e spec Decision 32). A session that crashed for
a reason that is not aicad's (the service, the harness, a crash before its first aicad call) may be run again;
the first attempt's files are kept under `attempts/<n>/` and the manifest keeps the history. A crash or hang aicad
caused stays a failure. Runs are canned in `tmp_path`; no agent is started."""
import json
import shutil

import pytest

from evals import __main__ as cli
from evals import model, report, runner, tasks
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


def test_a_second_retry_keeps_the_second_attempt_beside_the_first(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    fail(manifest, rd, calls=3)
    runner.retry(manifest, rd, "plate-1", cause="api-error", reason="a 529 from the service")
    runner.prepare(manifest, rd, task_root=task_root, session="plate-1")
    fail(manifest, rd, calls=1, cause="the harness lost the agent")
    runner.retry(manifest, rd, "plate-1", cause="harness-error", reason="the dispatcher restarted")
    sdir = session_dir(rd, "plate-1")
    assert (sdir / "attempts" / "1" / "project" / "parts" / "plate.py").read_text() == "# attempt 1\n"
    assert (sdir / "attempts" / "2" / "project" / "parts" / "plate.py").read_text() == "# attempt 2\n"
    history = manifest.entry("plate-1").history
    assert [(h["attempt"], h["cause"], h["calls"]) for h in history] == [(1, "api-error", 3), (2, "harness-error", 1)]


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
