"""Quiet check reports (L1 spec §6): the text form leads with one counts line, `18 checks passed at fast, 1 failed, 1
warning, 1 info`, spells each failed check out (measured, required, its fix in its message), and lists passing
checks only with `--checks` (CLI) or `checks="all"` (MCP). The JSON reply and `aicad test`'s exit codes are
unchanged."""
import json
from pathlib import Path

import pytest

from aicad import Box, BuildResult, CheckResult, Diagnostic, Part, build, check, format_result, mm
from aicad.cli import main
from aicad.replies import build_status, test_text

PROJECT = '''from aicad import Box, Part, check, min_wall, mm


class Plate(Part):
    """A 40 x 20 x 0.6mm plate: under the default 0.8mm min_wall, so it warns; one check of three fails."""

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 0.6 * mm)

    def checks(self):
        yield min_wall(0.5 * mm)
        yield check("wide enough", self.body is not None)
        yield check("thick enough", False, measured=0.6 * mm, expected=">= 2mm")


__main_part__ = Plate
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "plate"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "plate.py").write_text(PROJECT)
    monkeypatch.chdir(root)
    return root


def result_of(checks=(), diagnostics=()):
    return BuildResult(built=None, diagnostics=list(diagnostics), checks=list(checks))


def test_the_counts_line_comes_first_and_counts_as_the_spec_writes_it():
    passed = [CheckResult(f"c{i}", "a", "pass", "passed") for i in range(18)]
    failed = CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", source="a.py:9")
    warning = Diagnostic("warning", "thin-wall", "a", "wall is 0.5mm thick", source="a.py:3")
    info = Diagnostic("info", "unused-port", "a.tip", "port 'tip' is not used", source="a.py:7")
    lines = format_result(result_of([*passed, failed], [warning, info])).splitlines()
    assert lines[0] == "FAILED — 18 checks passed, 1 failed, 1 warning, 1 info"
    assert [line.split()[2] for line in lines[1:]] == ["FAIL", "warning", "info"]


def test_a_passing_build_is_one_line():
    passed = [CheckResult(f"c{i}", "a", "pass", "passed") for i in range(18)]
    assert format_result(result_of(passed)) == "ok — 18 checks passed"


def test_errors_lead_the_counts():
    error = Diagnostic("error", "feature-failed", "a.round", "fillet r=3mm failed", source="a.py:4")
    assert format_result(result_of([], [error])).splitlines()[0] == "FAILED — 1 error (feature-failed), 0 checks passed"


def test_a_failed_check_gives_measured_and_required_when_its_message_does_not():
    bare = CheckResult("gap", "a", "fail", "too close", measured=0.1 * mm, expected=">= 0.15mm", source="a.py:2")
    lines = format_result(result_of([bare])).splitlines()
    assert lines[1].startswith("a.py:2") and lines[1].endswith("too close")
    assert lines[2] == "    measured 0.1mm; required >= 0.15mm"


def test_a_message_that_already_says_both_gets_no_detail_line():
    said = CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", measured=3.1 * mm,
                       expected=">= 4mm", source="a.py:9")
    assert len(format_result(result_of([said])).splitlines()) == 2


def test_passing_checks_are_listed_only_on_request():
    checks = [CheckResult("wide", "a", "pass", "passed", source="a.py:1"),
              CheckResult("reach", "a", "fail", "measured 3.1mm, expected >= 4mm", source="a.py:2")]
    quiet = format_result(result_of(checks)).splitlines()
    loud = format_result(result_of(checks), passed=True).splitlines()
    assert not any("  pass  " in line for line in quiet)
    assert [line.split()[2] for line in loud[1:]] == ["FAIL", "pass"]


def test_build_status_and_test_text_read_the_first_line():
    text = "FAILED — 0 checks passed at fast, 1 failed\na.py:2  a  FAIL  reach  measured 3.1mm, expected >= 4mm"
    assert build_status(text) == "build FAILED — 0 checks passed at fast, 1 failed"
    out = {"root": "/r", "skipped": [], "parts": [
        {"target": "parts/a.py", "ok": False, "text": text, "result": {}},
        {"target": "parts/b.py", "ok": True, "text": "ok — 2 checks passed at fast\nb.py:1  b  pass  wide  passed",
         "result": {}}]}
    assert test_text(out) == ["parts/a.py  FAILED — 0 checks passed at fast, 1 failed",
                              "  a.py:2  a  FAIL  reach  measured 3.1mm, expected >= 4mm",
                              "parts/b.py  ok — 2 checks passed at fast",
                              "FAILED — 1 of 2 parts failed"]
    assert "  b.py:1  b  pass  wide  passed" in test_text(out, checks=True)


def test_the_first_errors_code_reaches_the_status_line_and_each_files_line():
    # `aicad test` prints a file's counts line after its name and MCP labels a build's, so the code travels with it
    errors = [Diagnostic("error", "bad-override", "a", "x", source="a.py:2"),
              Diagnostic("error", "unknown-param", "b", "y", source="a.py:3"),
              Diagnostic("error", "bad-override", "c", "z", source="a.py:4")]
    text = format_result(result_of([], errors))
    assert text.splitlines()[0] == "FAILED — 3 errors (bad-override, +2), 0 checks passed"
    assert build_status(text) == "build FAILED — 3 errors (bad-override, +2), 0 checks passed"
    one = format_result(result_of([], errors[:1]))
    out = {"root": "/r", "skipped": [], "parts": [
        {"target": "parts/a.py", "ok": False, "text": text, "result": {}},
        {"target": "parts/b.py", "ok": False, "text": one, "result": {}}]}
    lines = test_text(out)
    assert "parts/a.py  FAILED — 3 errors (bad-override, +2), 0 checks passed" in lines
    assert "parts/b.py  FAILED — 1 error (bad-override), 0 checks passed" in lines


def test_the_cli_build_and_test_take_checks(project, capsys):
    assert main(["build", "parts/plate.py"]) == 1
    quiet = capsys.readouterr().out.splitlines()
    status = quiet[1]  # the tree's one line, then the counts line
    assert status == "FAILED — 2 checks passed at fast, 1 failed, 1 warning", quiet
    assert not any("  pass  " in line for line in quiet)
    assert main(["build", "parts/plate.py", "--checks"]) == 1
    loud = capsys.readouterr().out.splitlines()
    assert sum("  pass  " in line for line in loud) == 2
    assert main(["test", "--checks"]) == 1  # exit codes unchanged
    tested = capsys.readouterr().out.splitlines()
    assert tested[0] == "parts/plate.py  FAILED — 2 checks passed at fast, 1 failed, 1 warning"
    assert sum("  pass  " in line for line in tested) == 2


def test_the_json_reply_is_unchanged(project, capsys):
    assert main(["build", "parts/plate.py", "--json"]) == 1
    reply = json.loads(capsys.readouterr().out)
    assert [c["status"] for c in reply["checks"]] == ["pass", "pass", "fail"]
    assert set(reply) >= {"schema", "ok", "diagnostics", "checks"} and "text" not in reply


def test_the_mcp_build_and_test_take_checks(project):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    with WorkerClient(timeout=120) as client:
        tools = AicadTools(client)
        quiet = anyio.run(lambda: tools.build(file="parts/plate.py")).content[0].text.splitlines()
        loud = anyio.run(lambda: tools.build(file="parts/plate.py", checks="all")).content[0].text.splitlines()
        tested = anyio.run(lambda: tools.test(checks="all")).content[0].text.splitlines()
    assert quiet[0] == "build FAILED — 2 checks passed at fast, 1 failed, 1 warning"
    assert not any("  pass  " in line for line in quiet)
    assert sum("  pass  " in line for line in loud) == 2
    assert sum("  pass  " in line for line in tested) == 2
