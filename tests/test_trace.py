"""The developer trace (1e Task 1; 1e spec §2): `AICAD_TRACE=<path>` appends one JSON line per
CLI command; unset, nothing is written and nothing changes; a failed write is never an error."""
import json
from pathlib import Path

import pytest

from aicad import trace
from aicad.cli import main

REPO = Path(__file__).parents[1]
PART = '''"""A plate with one check."""
from aicad import Box, Length, Part, check, mm


class Plate(Part):
    width: Length = 40 * mm

    def build(self):
        self.base = Box(self.width, 30 * mm, 4 * mm)

    def checks(self):
        yield check("width at least 30mm", self.width >= 30 * mm, measured=self.width, expected=">= 30mm")
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "plate"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "petg"\n')
    (root / "parts" / "plate.py").write_text(PART)
    monkeypatch.chdir(root)
    monkeypatch.delenv(trace.ENV, raising=False)
    return root


def records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_unset_writes_nothing(project, tmp_path):
    assert main(["build", "parts/plate.py"]) == 0
    assert trace.start("cli", "build", "parts/plate.py") is None
    assert not list(tmp_path.rglob("*.jsonl"))


def test_a_build_appends_one_record(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    assert main(["build", "parts/plate.py", "-o", "width=35mm"]) == 0
    [record] = records(log)
    assert tuple(record) == trace.RECORD_KEYS
    assert (record["trace"], record["surface"], record["command"]) == (1, "cli", "build")
    assert (record["target"], record["overrides"]) == ("parts/plate.py", {"width": "35mm"})
    assert record["root"] == str(project.resolve())
    assert (record["ok"], record["exit"], record["error"]) == (True, 0, None)
    assert record["checks"] == {"passed": ["plate: width at least 30mm"], "failed": [], "codes": {}}
    assert "designing-an-object" in record["skills"]
    assert record["source_hash"].startswith("sha256:") and record["duration_ms"] >= 0
    assert record["time"].endswith("Z")


def test_a_failed_check_is_recorded(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    assert main(["build", "parts/plate.py", "-o", "width=20mm"]) == 1
    [record] = records(log)
    assert (record["ok"], record["exit"]) == (False, 1)
    assert record["checks"] == {"passed": [], "failed": ["plate: width at least 30mm"], "codes": {}}


def test_the_source_hash_follows_part_sources_only(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    main(["build", "parts/plate.py"])
    (project / "NOTES.md").write_text("not a part source")
    main(["build", "parts/plate.py"])
    (project / "parts" / "plate.py").write_text(PART.replace("30 * mm, 4 * mm", "30 * mm, 5 * mm"))
    main(["build", "parts/plate.py"])
    first, unchanged, edited = (r["source_hash"] for r in records(log))
    assert first == unchanged != edited


def test_the_output_is_the_same_with_and_without_it(project, tmp_path, monkeypatch, capsys):
    for argv in (["build", "parts/plate.py"], ["build", "parts/plate.py", "--json"], ["test", "."]):
        code = main(argv)
        plain = capsys.readouterr()
        monkeypatch.setenv(trace.ENV, str(tmp_path / "trace.jsonl"))
        assert main(argv) == code
        traced = capsys.readouterr()
        monkeypatch.delenv(trace.ENV)
        if "--json" in argv:  # the cache's hits and misses differ between a first and second build
            a, b = json.loads(plain.out), json.loads(traced.out)
            a.pop("cache"), b.pop("cache")
            assert a == b
        else:
            assert traced.out == plain.out and traced.err == plain.err


@pytest.mark.parametrize("where", ["a directory", "a missing directory"])
def test_a_failed_write_is_not_an_error(project, tmp_path, monkeypatch, capsys, where):
    main(["build", "parts/plate.py"])
    plain = capsys.readouterr()
    bad = tmp_path if where == "a directory" else tmp_path / "missing" / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(bad))
    assert main(["build", "parts/plate.py"]) == 0
    traced = capsys.readouterr()
    assert traced.out == plain.out and traced.err == ""


def test_a_usage_error_is_not_traced(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    assert main(["skill", "no-such-skill"]) == 2
    assert not log.exists()


def test_skill_reads_are_traced(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    main(["skill", "designing-an-object"])
    main(["skill", "designing-an-object", "resources/numbers.md"])
    main(["skill", "designing-an-object", "--example"])
    main(["skill"])
    assert [(r["command"], r["target"], r["exit"], r["root"]) for r in records(log)] == [
        ("skill", "designing-an-object", 0, None), ("skill", "designing-an-object/numbers.md", 0, None),
        ("skill", "designing-an-object/example", 0, None), ("skill", "", 0, None)]


def test_a_test_run_records_every_part_file(project, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    assert main(["test", str(project)]) == 0
    [record] = records(log)
    assert (record["command"], record["target"], record["root"]) == ("test", str(project.resolve()),
                                                                    str(project.resolve()))
    assert record["checks"]["passed"] == ["plate: width at least 30mm"]


def test_a_build_the_cli_stopped_is_recorded(project, tmp_path, monkeypatch, capsys):
    from aicad.supervise import _report, timeout_diagnostic

    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    call = trace.start("cli", "build", "parts/plate.py", {}, project)
    _report(timeout_diagnostic(None, "parts/plate.py", 5.0, "build"), command="build",
            target="parts/plate.py", root=str(project), json_out=False, trace=call, exit_code=1)
    [record] = records(log)
    assert (record["ok"], record["exit"]) == (False, 1)
    assert [d["code"] for d in record["diagnostics"]] == ["kernel-timeout"]


def test_the_trace_is_documented_for_developers_only():
    assert "AICAD_TRACE" in (REPO / "evals" / "README.md").read_text(encoding="utf-8")
    for path in (REPO / "README.md", *(REPO / "docs" / "guide").glob("*.md")):  # the user README and its guides
        assert "AICAD_TRACE" not in path.read_text(encoding="utf-8"), path
    for path in (REPO / "src" / "aicad" / "skills").rglob("*.md"):
        assert "AICAD_TRACE" not in path.read_text(encoding="utf-8"), path


# --- the pure parts: facts, exit_code, source_hash ---------------------------------------------------------


def _diag(code, level="warning", path="plate", reason=None):
    return {"level": level, "code": code, "path": path, "message": "m", "suppressed_reason": reason}


def _check(name, status, path="plate"):
    return {"name": name, "status": status, "path": path}


def test_facts_of_a_build_reply():
    result = {"ok": False, "diagnostics": [_diag("thin-wall"), _diag("floating-part", "error", "kit", "by design")],
              "checks": [_check("a", "pass"), _check("b", "fail", "kit.lid")],
              "skills": [{"name": "s1"}, {"name": "s2"}, {"name": "s1"}]}
    found = trace.facts("build", result, None)
    assert found["diagnostics"] == [{"code": "thin-wall", "level": "warning", "path": "plate", "allowed": False},
                                    {"code": "floating-part", "level": "error", "path": "kit", "allowed": True}]
    assert found["checks"] == {"passed": ["plate: a"], "failed": ["kit.lid: b"], "codes": {}}
    assert found["skills"] == ["s1", "s2"] and found["error"] is None


def test_facts_keep_the_code_of_every_check_that_has_one():
    """M2e Task 12: a card rule's check carries `follows-rule`, and a check that failed on an error carries that
    error's code; `codes` maps such a check's entry to its code, so a reader can tell a card rule's failure."""
    rule = {**_check("vesa MIS-D 100: holes on a 100mm square", "fail", "kit.bracket"), "code": "follows-rule"}
    kept = {**_check("vesa MIS-D 100: holes clear M4", "pass", "kit.bracket"), "code": "follows-rule"}
    broken = {**_check("fits", "fail"), "code": "encapsulation"}
    found = trace.facts("build", {"diagnostics": [], "checks": [rule, kept, broken, _check("a", "pass")],
                                  "skills": []}, None)
    assert found["checks"] == {
        "passed": ["kit.bracket: vesa MIS-D 100: holes clear M4", "plate: a"],
        "failed": ["kit.bracket: vesa MIS-D 100: holes on a 100mm square", "plate: fits"],
        "codes": {"kit.bracket: vesa MIS-D 100: holes on a 100mm square": "follows-rule",
                  "kit.bracket: vesa MIS-D 100: holes clear M4": "follows-rule", "plate: fits": "encapsulation"}}


def test_facts_of_a_test_reply_cover_every_part_and_the_determinism_findings():
    out = {"ok": False, "parts": [
        {"result": {"diagnostics": [_diag("thin-wall")], "checks": [_check("a", "pass", "x")], "skills": []},
         "determinism": [{"code": "nondeterministic", "level": "error", "path": "x", "message": "m"}]},
        {"result": {"diagnostics": [], "checks": [_check("b", "fail", "y")], "skills": [{"name": "s"}]},
         "determinism": None},
        {"result": None}]}
    found = trace.facts("test", None, out)
    assert [(d["code"], d["allowed"]) for d in found["diagnostics"]] == [("thin-wall", False),
                                                                        ("nondeterministic", False)]
    assert found["checks"] == {"passed": ["x: a"], "failed": ["y: b"], "codes": {}} and found["skills"] == ["s"]


def test_facts_of_a_compare_reply_and_an_action_error():
    out = {"options": [{"status": "error", "errors": [{"code": "feature-failed", "path": "a.hole",
                                                      "message": "m"}]}, {"status": "ok", "errors": []}]}
    assert trace.facts("compare", None, out)["diagnostics"] == [
        {"code": "feature-failed", "level": "error", "path": "a.hole", "allowed": False}]
    error = {"schema": 1, "error": {"code": "unknown-path", "message": "m"}}
    assert trace.facts("measure", {"ok": True, "diagnostics": []}, error)["error"] == "unknown-path"


def test_exit_code_of_each_command():
    ok, bad = {"ok": True}, {"ok": False}
    assert trace.exit_code("build", ok, None) == 0 and trace.exit_code("build", bad, None) == 1
    # a crash reply: the worker never answered a measure
    assert trace.exit_code("measure", bad, None) == 1
    assert trace.exit_code("measure", ok, {"results": [{"value": 1}]}) == 0
    assert trace.exit_code("measure", ok, {"results": [{"value": 1}, {"error": {"code": "x"}}]}) == 1
    assert trace.exit_code("query", ok, {"error": {"code": "x"}}) == 1
    assert trace.exit_code("render", bad, {"png": 1}) == 1  # the build failed
    assert trace.exit_code("test", None, {"ok": True}) == 0 and trace.exit_code("test", None, {"ok": False}) == 1
    assert trace.exit_code("catalog", None, {"rows": []}) == 0
    assert trace.exit_code("catalog", None, {"error": {"code": "x"}}) == 1
    assert trace.exit_code("compare", None, {"options": []}) == 0
    assert trace.exit_code("compare", None, {"error": {"code": "bad-request"}}) == 2
    assert trace.exit_code("compare", None, {"error": {"code": "write-failed"}}) == 1
    assert trace.exit_code("catalog", bad, None) == 1  # a reply the worker never answered
    assert trace.exit_code("skill", None, None) == 0
    # `aicad card`'s rule: a name no card has is bad usage (2), any other error 1
    assert trace.exit_code("card", None, {"cards": []}) == 0
    assert trace.exit_code("card", None, {"error": {"code": "unknown-card"}}) == 2
    assert trace.exit_code("card", None, {"error": {"code": "bad-card"}}) == 1


def test_source_hash(tmp_path):
    assert trace.source_hash(None) is None
    assert trace.source_hash(tmp_path) is None  # neither project.toml nor parts
    (tmp_path / "parts" / "sub").mkdir(parents=True)
    (tmp_path / "parts" / "a.py").write_text("a")
    first = trace.source_hash(tmp_path)
    assert first.startswith("sha256:")
    (tmp_path / "parts" / "sub" / "x.py").write_text("x")  # nested: not hashed
    (tmp_path / "parts" / "notes.txt").write_text("x")
    assert trace.source_hash(tmp_path) == first
    (tmp_path / "project.toml").write_text("[project]\n")
    assert trace.source_hash(tmp_path) != first


def test_skill_target():
    assert trace.skill_target(None) == "" and trace.skill_target("a") == "a"
    assert trace.skill_target("a", "resources/n.md") == "a/n.md" and trace.skill_target("a", example=True) == "a/example"


def test_an_empty_variable_is_unset(monkeypatch):
    monkeypatch.setenv(trace.ENV, "")
    assert not trace.enabled() and trace.start("cli", "build", "x") is None
    monkeypatch.setenv(trace.ENV, "x.jsonl")
    assert trace.start("cli", "help", "") is None and trace.start("cli", "build", "x") is not None


# --- the `aicad` script, under the time limit (a forked child) ---------------------------------------------


def _script(root: Path, log: Path, *argv: str):
    from tests.test_cli_timeout import AICAD, _env, _run

    return _run([AICAD, *argv], root, _env(root, **{trace.ENV: str(log)}), 90)


def test_a_supervised_build_has_one_record_written_by_its_child(project, tmp_path):
    log = tmp_path / "trace.jsonl"
    done = _script(project, log, "build", "parts/plate.py")
    assert done.returncode == 0, done.stderr
    [record] = records(log)
    assert (record["command"], record["ok"], record["exit"]) == ("build", True, 0)


@pytest.mark.parametrize("kind, code", [("hang", "kernel-timeout"), ("crash", "kernel-crash")])
def test_a_build_the_parent_stopped_or_saw_crash_has_one_record(project, tmp_path, kind, code):
    from tests.test_cli_timeout import CRASH, HANG, PYTHON_LOOP

    source = HANG.format(loop=PYTHON_LOOP.replace('open(os.environ["HANG_PID_FILE"], "w").write(str(os.getpid()))\n'
                                                  '        ', "")) if kind == "hang" else CRASH
    (project / "parts" / "bad.py").write_text(source)
    log = tmp_path / "trace.jsonl"
    done = _script(project, log, "build", "parts/bad.py", "--timeout", "3")
    assert done.returncode != 0
    [record] = records(log)
    assert (record["command"], record["ok"], record["exit"]) == ("build", False, done.returncode)
    assert [d["code"] for d in record["diagnostics"]] == [code]
    assert record["root"] == str(project.resolve())  # the parent's record names the project, as the child's does
    assert record["source_hash"] == trace.source_hash(project) and record["source_hash"] is not None


def test_nothing_is_computed_for_the_trace_when_it_is_unset(project, monkeypatch):
    from aicad._build import BuildResult

    calls = []
    real = BuildResult.to_dict
    monkeypatch.setattr(BuildResult, "to_dict", lambda self, *a, **k: calls.append(1) or real(self, *a, **k))
    assert main(["measure", "parts/plate.py", "plate.volume"]) == 0
    assert main(["inspect", "parts/plate.py"]) == 0
    assert calls == []
    monkeypatch.setenv(trace.ENV, str(project / "t.jsonl"))
    assert main(["measure", "parts/plate.py", "plate.volume"]) == 0
    assert calls  # traced: the record needs the build's facts


def test_a_trace_side_failure_is_not_an_error(project, tmp_path, monkeypatch):
    from aicad import cli

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setenv(trace.ENV, str(tmp_path / "trace.jsonl"))
    monkeypatch.setattr(cli, "test_dir", boom)
    assert cli._trace_call(cli.parser().parse_args(["test", "."])) is None


def test_a_failing_to_dict_for_the_trace_is_not_an_error(project, tmp_path, monkeypatch, capsys):
    """Only a traced build calls `to_dict()` for `measure` and `inspect` in text mode,
    so if it raised, the trace would make the command fail (1e spec §2)."""
    from aicad._build import BuildResult

    assert main(["measure", "parts/plate.py", "plate.volume"]) == 0
    untraced = capsys.readouterr().out

    def boom(self, *args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(BuildResult, "to_dict", boom)
    monkeypatch.setenv(trace.ENV, str(tmp_path / "trace.jsonl"))
    assert main(["measure", "parts/plate.py", "plate.volume"]) == 0
    assert capsys.readouterr().out == untraced
