"""Gates the harness re-runs with a session's own checkout; keeps measured before and after. The aicad
command is the test's own interpreter running `aicad.cli.main`; the project is the fixture `start/`."""
import json
import os
import sys
import time
from pathlib import Path

import pytest

from evals import gates, runner, tasks
from evals.aicad import Aicad, Completed, cause
from evals.gates import GATES_FORMAT, gate_project, gate_session, measure_keeps, run_gates, values_equal
from evals.model import HarnessError, Manifest, run_dir, session_dir

from .conftest import AICAD_COMMAND, TASK_ROOT, copy_project

PLATE = "parts/plate.py"


@pytest.fixture(scope="module")
def aicad() -> Aicad:
    return Aicad(list(AICAD_COMMAND))


@pytest.fixture(scope="module")
def finished(tmp_path_factory, aicad):
    """The four gates on a finished copy of the fixture project, run once for the module."""
    base = tmp_path_factory.mktemp("finished")
    project = copy_project(base / "project")
    return project, base / "export", gate_project(project, PLATE, aicad, base / "export")


def edit(project: Path, old: str, new: str) -> None:
    path = project / PLATE
    text = path.read_text()
    assert old in text, old
    path.write_text(text.replace(old, new))


def test_all_four_gates_pass_on_a_finished_project(finished):
    project, export, result = finished
    assert result["gates"] == GATES_FORMAT == 1
    assert result["passed"] is True and result["strict"] is None and result["keeps"] == {}
    assert list(result) == ["gates", "build", "test", "export", "determinism", "passed", "keeps", "strict"]
    build = result["build"]
    assert (build["passed"], build["errors"], build["deprecated"], build["checks"]) == (True, 0, 0, 1)
    assert build["follows"] == [] and build["follows_checks"] == {"passed": [], "failed": []}  # no card here
    assert result["test"] == {"passed": True}
    assert result["determinism"]["passed"] is True
    assert result["export"]["passed"] is True
    assert [Path(f).name for f in result["export"]["files"]] == ["plate.step"]
    assert (export / "plate.step").is_file() and Path(result["export"]["files"][0]).is_file()
    json.dumps(result)  # plain data, ready for gates.json


def test_the_build_gate_records_the_skills_and_their_check_items(finished):
    skills = finished[2]["build"]["skills"]
    names = [s["name"] for s in skills]
    assert "designing-an-object" in names
    first = skills[names.index("designing-an-object")]
    assert set(first) == {"name", "why", "checks"}
    assert first["why"] and all(set(c) == {"id", "text"} for c in first["checks"])
    assert "intake" in [c["id"] for c in first["checks"]]


def test_a_part_that_raises_fails_every_gate(tmp_path, aicad):
    project = copy_project(tmp_path / "project")
    edit(project, "self.body = Box(self.width, self.depth, self.thick)", 'raise RuntimeError("boom")')
    result = gate_project(project, PLATE, aicad, tmp_path / "export")
    assert result["passed"] is False
    assert result["build"]["passed"] is False and result["build"]["errors"] >= 1
    assert result["test"]["passed"] is False
    assert result["export"]["passed"] is False and result["export"]["files"] == []
    assert result["determinism"]["passed"] is False
    assert not (tmp_path / "export" / "plate.step").exists()


def test_a_missing_main_file_fails_without_crashing_the_harness(tmp_path, aicad):
    (tmp_path / "project").mkdir()
    result = gate_project(tmp_path / "project", PLATE, aicad, tmp_path / "export")
    assert result["passed"] is False
    assert result["build"]["passed"] is False and result["build"]["errors"] >= 1
    assert result["export"]["passed"] is False


def test_a_failed_check_is_counted_and_a_deprecated_diagnostic_fails_the_build():
    build = gates.build_gate({"diagnostics": [], "checks": [{"status": "fail"}, {"status": "pass"}], "skills": []})
    assert build["passed"] is True and build["checks"] == 2 and build["failed_checks"] == 1
    dep = gates.build_gate({"diagnostics": [{"level": "warning", "code": "deprecated", "suppressed_reason": None}],
                            "checks": [], "skills": []})
    assert dep["passed"] is False and dep["deprecated"] == 1
    allowed_error = gates.build_gate({"diagnostics": [
        {"level": "error", "code": "x", "suppressed_reason": "because"},
        {"level": "error", "code": "y", "suppressed_reason": None}], "checks": [], "skills": []})
    assert allowed_error["errors"] == 1 and allowed_error["passed"] is False
    only_allowed = gates.build_gate({"diagnostics": [{"level": "error", "code": "x", "suppressed_reason": "r"}],
                                     "checks": [], "skills": []})
    assert only_allowed["passed"] is True
    assert gates.build_gate(None)["passed"] is False


def _rule(name, status, path="kit.bracket", code="follows-rule"):
    return {"name": name, "status": status, "path": path, "code": code}


def test_the_build_gate_records_the_cards_the_tree_follows_and_the_card_rules_checks():
    tree = {"name": "kit", "path": "kit",
            "follows": [{"card": "vesa", "spec": "vesa MIS-D 100", "roles": {}, "source": "k.py:9"}],
            "children": [{"name": "bracket", "path": "kit.bracket", "children": [], "follows": [
                {"card": "vesa", "spec": "vesa MIS-D 100", "roles": {}, "source": "b.py:7"},
                {"card": "wood_screws", "spec": "wood_screws No. 8", "roles": {}, "source": "b.py:8"}]},
                {"name": "plain", "path": "kit.plain", "children": []}]}
    build = gates.build_gate({"diagnostics": [], "skills": [], "tree": tree, "checks": [
        _rule("vesa MIS-D 100: holes on a 100mm square", "pass"),
        _rule("vesa MIS-D 100: holes clear an M4 screw", "fail"),
        # a rule that raised fails with its error's code, or none (`on_error`): known by its name on its part
        _rule("vesa MIS-D 100: screw reach", "fail", code="not-measurable"),
        _rule("wood_screws No. 8: pilot hole", "fail", code="bad-card"),
        _rule("wood_screws No. 8: head clears", "fail", code=None),
        _rule("vesa MIS-D 100: on the root", "pass", path="kit", code=None),
        # a part that follows nothing, and an ordinary check: not card rules
        _rule("wood_screws No. 8: elsewhere", "fail", path="kit.plain", code=None),
        _rule("width at least 30mm", "fail", code=None)]})
    # each card and spec once, in tree order (the root first)
    assert build["follows"] == [{"card": "vesa", "spec": "vesa MIS-D 100"},
                                {"card": "wood_screws", "spec": "wood_screws No. 8"}]
    assert build["follows_checks"] == {
        "passed": ["kit.bracket: vesa MIS-D 100: holes on a 100mm square", "kit: vesa MIS-D 100: on the root"],
        "failed": ["kit.bracket: vesa MIS-D 100: holes clear an M4 screw", "kit.bracket: vesa MIS-D 100: screw reach",
                   "kit.bracket: wood_screws No. 8: pilot hole", "kit.bracket: wood_screws No. 8: head clears"]}
    assert build["checks"] == 8 and build["failed_checks"] == 6  # the counts are unchanged


def test_a_build_with_no_tree_or_no_reply_follows_nothing():
    for reply in ({"diagnostics": [], "checks": [], "skills": []}, {"diagnostics": [], "checks": [], "skills": [],
                                                                     "tree": None}, None):
        build = gates.build_gate(reply)
        assert build["follows"] == [] and build["follows_checks"] == {"passed": [], "failed": []}


def test_a_determinism_finding_fails_that_gate():
    assert gates.determinism_gate({"ok": True, "parts": [{"determinism": []}, {"determinism": []}]})["passed"]
    found = gates.determinism_gate({"ok": True, "parts": [{"determinism": [{"code": "nondeterministic"}]}]})
    assert found["passed"] is False and found["findings"] == 1
    assert gates.determinism_gate({"ok": False, "parts": []})["passed"] is False
    assert gates.determinism_gate(None)["passed"] is False


# -- a call with no reply keeps its cause -----------------------------------------------------------------

def stub(done: Completed) -> Aicad:
    """An `Aicad` whose every call ends as `done` (a timeout, a crash)."""
    class Stub(Aicad):
        def run(self, args, *, timeout=1800):
            return done
    return Stub(["stub"])


def test_a_timed_out_call_is_recorded_with_its_cause(tmp_path):
    done = Completed(124, "", "building...\ntimed out after 5s")
    result = gate_project(tmp_path, PLATE, stub(done), tmp_path / "export")
    assert result["passed"] is False
    for name in ("build", "test", "export", "determinism"):
        note = result[name]["note"]
        assert "no JSON reply" in note and "exit 124" in note and "timed out after 5s" in note, name


def test_a_crashed_call_is_recorded_with_its_exit_code_and_stderr(tmp_path):
    done = Completed(139, "", "Traceback (most recent call last):\n  File x\nSegmentation fault")
    result = gate_project(tmp_path, PLATE, stub(done), tmp_path / "export")
    assert result["passed"] is False
    for name in ("build", "test", "export", "determinism"):
        assert "exit 139" in result[name]["note"] and "Segmentation fault" in result[name]["note"], name


def test_a_call_that_printed_no_json_keeps_its_cause_in_a_keep_too(tmp_path, plate_task):
    done = Completed(1, "not json\n", "boom: the aicad crashed")
    keeps = measure_keeps(plate_task, tmp_path, stub(done))
    for keep in keeps.values():
        assert keep["equal"] is None
        assert keep["after"]["error"]["code"] == "no-reply"
        assert "exit 1" in keep["after"]["error"]["message"] and "the aicad crashed" in keep["after"]["error"]["message"]


def test_cause_keeps_the_tail_of_a_long_stderr():
    text = cause(Completed(2, "", "x" * 1000 + "THE END"), limit=50)
    assert text.startswith("exit 2: ...") and text.endswith("THE END") and len(text) < 80
    assert cause(Completed(3, "", "")) == "exit 3"


def test_call_returns_the_reply_and_what_the_process_did():
    reply, done = Aicad([sys.executable, "-c", "print('noise'); print('{\"ok\": true}')"]).call([])
    assert reply == {"ok": True} and done.code == 0
    reply, done = Aicad([sys.executable, "-c", "print('[1]')"]).call([])
    assert reply is None and done.stdout.strip() == "[1]"


def test_a_real_timeout_says_so_and_kills_what_the_call_started(tmp_path):
    pidfile = tmp_path / "pid"
    script = f"sleep 60 & echo $! > {pidfile}; wait"
    done = Aicad(["sh", "-c", script]).run([], timeout=1)
    assert done.code == 124 and "timed out after 1s" in done.stderr
    pid = int(pidfile.read_text())
    for _ in range(50):  # the kill is a signal: give the process a moment to go
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        os.kill(pid, 9)  # ours (started by this test); do not leave it
        pytest.fail("the call's background process survived the timeout")


# -- keeps ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def plate_task():
    return tasks.find_task("modification/plate_wider", TASK_ROOT)


def test_an_unchanged_copy_keeps_every_keep(tmp_path, aicad, plate_task):
    project = copy_project(tmp_path / "project")
    keeps = measure_keeps(plate_task, project, aicad)
    assert list(keeps) == ["holes-fixed", "corner-hole-fixed"]
    assert all(k["equal"] is True for k in keeps.values())
    center = keeps["holes-fixed"]["before"]
    assert [q["value"] for q in center] == [-24.0, -14.0, 2.0]
    assert keeps["holes-fixed"]["after"] == center
    assert not (plate_task.start / ".aicad").exists() and not (plate_task.start / "out").exists()


def test_a_hole_that_moved_one_millimetre_is_not_kept(tmp_path, aicad, plate_task):
    project = copy_project(tmp_path / "project")
    edit(project, "inset: Length = 6 * mm", "inset: Length = 7 * mm")
    keeps = measure_keeps(plate_task, project, aicad)
    assert keeps["holes-fixed"]["equal"] is False and keeps["corner-hole-fixed"]["equal"] is False
    assert [q["value"] for q in keeps["holes-fixed"]["after"]] == [-23.0, -13.0, 2.0]


def test_a_keep_that_cannot_be_measured_is_null_with_its_error(tmp_path, aicad, plate_task):
    project = copy_project(tmp_path / "project")
    edit(project, "        self.holes = Holes", "        self.drills = Holes")
    edit(project, "self.port(\"fixings\", self.holes, hardware=self.screw)", "pass")
    keeps = measure_keeps(plate_task, project, aicad)
    for keep in keeps.values():
        assert keep["equal"] is None
        assert keep["after"]["error"]["code"] == "unknown-path"
        assert isinstance(keep["before"], list)  # the start still measures


def test_values_equal_compares_numbers_within_a_tolerance_and_units_exactly():
    a = {"min": [{"value": -30.0, "unit": "mm"}, {"value": 0.0, "unit": "mm"}], "name": "plate"}
    same = {"min": [{"value": -30.005, "unit": "mm"}, {"value": 0.0, "unit": "mm"}], "name": "plate"}
    assert values_equal(a, same)
    assert values_equal(a, a)
    assert not values_equal(a, {"min": [{"value": -30.02, "unit": "mm"}, {"value": 0.0, "unit": "mm"}],
                                "name": "plate"})
    assert not values_equal({"value": 1.0, "unit": "mm"}, {"value": 1.0, "unit": "deg"})
    assert not values_equal([{"value": 1.0, "unit": "mm"}], [{"value": 1.0, "unit": "mm"}] * 2)
    assert not values_equal({"min": 1}, {"max": 1})
    assert not values_equal(a, {**a, "name": "other"})
    assert values_equal(1.0, 1.0 + 0.009) and not values_equal(1.0, 1.0 + 0.011)
    assert values_equal(1.0, 1.05, tol=0.1) and not values_equal(1.0, 1.05, tol=0.01)
    assert values_equal([1, 2], [1.0, 2.0]) and not values_equal([1, 2], (1, 3))
    assert not values_equal(True, 1.0) and values_equal(True, True)
    assert not values_equal({"value": 1.0}, [1.0]) and not values_equal("a", 1.0)
    assert values_equal(None, None)


# -- the harness's own calls are never traced -------------------------------------------------------------

def test_the_gates_and_keeps_write_nothing_to_the_trace(tmp_path, aicad, plate_task, monkeypatch):
    trace = tmp_path / "trace.jsonl"
    monkeypatch.setenv("AICAD_TRACE", str(trace))
    project = copy_project(tmp_path / "project")
    result = gate_project(project, PLATE, aicad, tmp_path / "export")
    measure_keeps(plate_task, project, aicad)
    assert result["passed"] is True  # the commands ran
    assert not trace.exists()


# -- a session, and the gate command's states -------------------------------------------------------------

def collected_run(runs, checkout, task_root):
    manifest = runner.plan(sets=["held-out", "modification"], arm="pilot", attempts=1, checkout=checkout,
                           date="2026-10-03", runs=runs, task_root=task_root)
    manifest.aicad = list(AICAD_COMMAND)  # the test's own interpreter, not `uv run`
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=task_root)
    return manifest, rd


def test_gate_session_writes_gates_json_with_keeps(runs, checkout, task_root):
    manifest, rd = collected_run(runs, checkout, task_root)
    entry = manifest.entry("plate_wider-1")
    result = gate_session(manifest, rd, entry, task_root=task_root)
    on_disk = json.loads((session_dir(rd, "plate_wider-1") / "gates.json").read_text())
    assert on_disk == result
    assert result["passed"] is True
    assert {k: v["equal"] for k, v in result["keeps"].items()} == {"holes-fixed": True, "corner-hole-fixed": True}
    export = Path(result["export"]["files"][0])
    assert export == session_dir(rd, "plate_wider-1") / "gates" / "export" / "plate.step" and export.is_file()


def test_the_gate_command_acts_on_ran_sessions_only(runs, checkout, task_root):
    manifest, rd = collected_run(runs, checkout, task_root)
    for sid in ("plate-1", "plate_wider-1"):
        runner.collect(manifest, rd, sid, report="r", tokens=1, tool_uses=1, wall_ms=1)
    assert run_gates(manifest, rd, task_root=task_root, session="plate_wider-1") == ["plate_wider-1"]
    assert [s.state for s in manifest.sessions] == ["ran", "gated"]
    assert Manifest.load(rd / "manifest.json").entry("plate_wider-1").state == "gated"
    gate_file = session_dir(rd, "plate_wider-1") / "gates.json"
    before = gate_file.read_bytes()
    assert run_gates(manifest, rd, task_root=task_root, session="plate_wider-1") == []  # already past it
    assert gate_file.read_bytes() == before

    # the empty held-out project fails its gates, and is gated all the same
    assert run_gates(manifest, rd, task_root=task_root) == ["plate-1"]
    failed = json.loads((session_dir(rd, "plate-1") / "gates.json").read_text())
    assert failed["passed"] is False and failed["keeps"] == {}
    assert [s.state for s in manifest.sessions] == ["gated", "gated"]


def test_gate_refuses_a_session_not_yet_collected_and_force_needs_one_session(runs, checkout, task_root):
    manifest, rd = collected_run(runs, checkout, task_root)
    with pytest.raises(HarnessError, match="prepared"):
        run_gates(manifest, rd, task_root=task_root, session="plate-1")
    with pytest.raises(HarnessError, match="no-such"):
        run_gates(manifest, rd, task_root=task_root, session="no-such")
    with pytest.raises(HarnessError, match="--session"):
        run_gates(manifest, rd, task_root=task_root, force=True)
    assert run_gates(manifest, rd, task_root=task_root) == []  # nothing is `ran`


def test_force_regates_one_session_and_rewinds_what_came_after(runs, checkout, task_root):
    manifest, rd = collected_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate_wider-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    run_gates(manifest, rd, task_root=task_root)
    manifest.entry("plate_wider-1").state = "scored"
    manifest.save(rd / "manifest.json")
    project = session_dir(rd, "plate_wider-1") / "project"
    (project / "parts" / "plate.py").write_text("raise SystemExit(3)\n")
    assert run_gates(manifest, rd, task_root=task_root, session="plate_wider-1", force=True) == ["plate_wider-1"]
    assert manifest.entry("plate_wider-1").state == "gated"
    assert json.loads((session_dir(rd, "plate_wider-1") / "gates.json").read_text())["passed"] is False


def test_a_session_collected_again_during_a_long_gate_is_not_gated_on_its_old_project(runs, checkout, task_root,
                                                                                     monkeypatch):
    """Another command's `collect --failed` (or `--force`) lands while `gate` works: each save refreshes the
    manifest in memory, and a session no longer in the state it was chosen in is skipped."""
    manifest, rd = collected_run(runs, checkout, task_root)
    for sid in ("plate-1", "plate_wider-1"):
        runner.collect(manifest, rd, sid, report="r", tokens=1, tool_uses=1, wall_ms=1)
    gated = []

    def stub(m, run, entry, **kwargs):
        gated.append(entry.id)
        if len(gated) == 1:  # while the first is gated, another process fails the second
            runner.collect(Manifest.load(rd / "manifest.json"), rd, "plate_wider-1", failed="timed out", force=True)
        return {}

    monkeypatch.setattr(gates, "gate_session", stub)
    assert run_gates(manifest, rd, task_root=task_root) == ["plate-1"]
    assert gated == ["plate-1"]  # the second was not gated
    assert manifest.entry("plate_wider-1").state == "failed"
    assert Manifest.load(rd / "manifest.json").entry("plate_wider-1").state == "failed"
    assert Manifest.load(rd / "manifest.json").entry("plate-1").state == "gated"


def test_a_forced_regate_is_not_skipped_by_that_check(runs, checkout, task_root, monkeypatch):
    manifest, rd = collected_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    monkeypatch.setattr(gates, "gate_session", lambda *a, **k: {})
    assert run_gates(manifest, rd, task_root=task_root) == ["plate-1"]
    manifest.entry("plate-1").state = "scored"
    assert run_gates(manifest, rd, task_root=task_root, session="plate-1", force=True) == ["plate-1"]
    assert manifest.entry("plate-1").state == "gated"
