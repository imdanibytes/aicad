"""`measure` and `render` skip the model's checks by default (plotter
after-probe 3, stuck point 10), and so do `inspect` and `query`, which read
the tree and the geometry as they do: the geometry and the lints still run,
the checks and the card rules do not, and the reply says so (`checked` false
in the JSON, `checks not run` on the counts line). `--checks` runs them
(`--no-checks` is the default spelled out); `render --highlight diagnostics`
runs them, since it marks the failed checks. `build`, `test`, `export` and
`compare` always run them. Underneath, `aicad.build(part, checks=False)`
and `build_file(..., checks=False)`. And a part's `.bbox_center` in
`measure`."""
import json
from pathlib import Path

import pytest

from aicad import Assembly, Box, Part, build, check, gap, mm
from aicad.cache import BuildCache
from aicad.cli import main
from aicad.diagnostics import format_result
from aicad.project import build_file

FAILING = """from aicad import Box, Part, check, mm


class Failing(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("screw reach", False, measured=3.1 * mm, expected=">= 4mm")
"""

BAD = """from aicad import Box, Part, mm


class Bad(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        1 / 0
"""


class Failing(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("screw reach", False, measured=3.1 * mm, expected=">= 4mm")


class Block(Part):
    def build(self):
        self.box = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("right", self.box.right)
        self.port("left", self.box.left)


class Pair(Assembly):
    """Two blocks whose facing ports only a gap check uses."""

    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(14 * mm, 0 * mm)

    def checks(self):
        yield gap(self.a.right, self.b.left, at_least=2 * mm)


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "failing.py").write_text(FAILING)
    (root / "parts" / "bad.py").write_text(BAD)
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


# --- the build ----------------------------------------------------------------------------------------


def test_a_build_without_checks_runs_none_and_says_so():
    result = build(Failing(), checks=False)
    assert result.checks == [] and result.ok and not result.checked
    assert format_result(result) == "ok — checks not run"
    assert result.to_dict()["checked"] is False


def test_a_build_runs_its_checks_by_default_and_its_reply_is_unchanged():
    result = build(Failing())
    assert result.checked and not result.ok
    assert "checked" not in result.to_dict()
    assert format_result(result).splitlines()[0] == "FAILED — 0 checks passed at fast, 1 failed"


def test_without_checks_no_port_is_called_unused_nor_any_allow():
    """A gap check uses its ends, and a check's warning uses an allow: with
    the checks skipped neither is known, so neither is reported."""
    def unused(result) -> set[str]:
        return {d.path for d in result.diagnostics if d.code == "unused-port"}

    assert unused(build(Pair())) == {"pair.a.left", "pair.b.right"}  # the gap's ends are used
    assert unused(build(Pair(), checks=False)) == set()

    class Quiet(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow("thin-wall", reason="just in case")

    assert any(d.code == "unused-allow" for d in build(Quiet()).diagnostics)
    assert not any(d.code == "unused-allow" for d in build(Quiet(), checks=False).diagnostics)


def test_a_build_without_checks_neither_replays_nor_stores_the_verdicts(project):
    cache = BuildCache.for_root(project)
    skipped = build_file("parts/failing.py", root=project, cache=cache, checks=False)
    assert skipped.checks == [] and skipped.ok
    full = build_file("parts/failing.py", root=project, cache=cache)
    assert [c.status for c in full.checks] == ["fail"]
    again = build_file("parts/failing.py", root=project, cache=cache, checks=False)
    assert again.checks == [] and again.ok and not again.checked


# --- the CLI ------------------------------------------------------------------------------------------


def test_measure_skips_the_checks_by_default(project, capsys):
    code, out = _run(capsys, "measure", "parts/failing.py", "failing.volume")
    assert code == 0
    assert out == "failing.volume = 4000mm³  at (0, 0, 5)\n"
    assert _run(capsys, "measure", "parts/failing.py", "failing.volume", "--no-checks") == (code, out)


def test_measure_checks_runs_them_and_prints_the_failures(project, capsys):
    code, out = _run(capsys, "measure", "parts/failing.py", "failing.volume", "--checks")
    assert code == 1
    lines = out.splitlines()
    assert lines[:2] == ["failing.volume = 4000mm³  at (0, 0, 5)", "FAILED — 0 checks passed at fast, 1 failed"]
    assert "screw reach" in lines[2]


def test_measure_json_says_the_checks_did_not_run(project, capsys):
    code, out = _run(capsys, "measure", "parts/failing.py", "failing.volume", "--json")
    assert code == 0
    assert json.loads(out)["build"] == {"ok": True, "errors": 0, "warnings": 0, "failed_checks": 0,
                                        "checked": False}
    code, out = _run(capsys, "measure", "parts/failing.py", "failing.volume", "--json", "--checks")
    assert code == 1
    assert json.loads(out)["build"] == {"ok": False, "errors": 0, "warnings": 0, "failed_checks": 1, "level": "fast"}


def test_measure_on_a_failed_build_still_reports_its_error(project, capsys):
    code, out = _run(capsys, "measure", "parts/bad.py", "bad.volume")
    assert code == 1
    assert "FAILED — 1 error (user-code-error), checks not run" in out.splitlines()
    assert "user-code-error" in out


def test_render_skips_the_checks_unless_asked(project, capsys):
    args = ("render", "parts/failing.py", "--views", "iso", "--size", "120x90")
    code, out = _run(capsys, *args)
    assert code == 0 and "screw reach" not in out
    code, out = _run(capsys, *args, "--checks")
    assert code == 1 and "screw reach" in out


def test_render_highlight_diagnostics_runs_the_checks_it_marks(project, capsys):
    args = ("render", "parts/failing.py", "--views", "iso", "--size", "120x90", "--highlight", "diagnostics")
    code, out = _run(capsys, *args)
    assert code == 1 and "screw reach" in out
    code, out = _run(capsys, *args, "--no-checks")
    assert code == 0 and "screw reach" not in out


@pytest.mark.parametrize("argv", [
    ("inspect", "parts/failing.py"),
    ("inspect", "parts/failing.py", "failing.body"),
    ("query", "parts/failing.py", "faces(failing, normal=+z)"),
])
def test_inspect_and_query_skip_the_checks_unless_asked(project, capsys, argv):
    code, out = _run(capsys, *argv)
    assert code == 0 and "screw reach" not in out and "FAILED" not in out
    assert _run(capsys, *argv, "--no-checks") == (code, out)
    code, reply = _run(capsys, *argv, "--json")
    assert json.loads(reply)["build"]["checked"] is False
    code, out = _run(capsys, *argv, "--checks")
    assert code == 1 and "screw reach" in out


def test_export_still_runs_the_checks(project, capsys):
    code, out = _run(capsys, "export", "parts/failing.py", "--format", "stl")
    assert code == 1 and "screw reach" in out


# --- a part's .bbox_center ----------------------------------------------------------------------------


def _measure(capsys, expr: str) -> dict:
    code, out = _run(capsys, "measure", "parts/failing.py", expr, "--json")
    return json.loads(out)


def test_a_parts_bbox_center_is_the_middle_of_its_box(project, capsys):
    reply = _measure(capsys, "failing.bbox_center")
    assert "error" not in reply, reply
    assert reply["value"] == [{"value": 0.0, "unit": "mm"}, {"value": 0.0, "unit": "mm"},
                              {"value": 5.0, "unit": "mm"}]
    assert reply["location"] == _measure(capsys, "failing.bbox")["location"] == [0.0, 0.0, 5.0]


def test_a_bare_part_path_keeps_its_three_measures(project, capsys):
    value = _measure(capsys, "failing")["value"]
    assert set(value) == {"volume", "mass", "bbox", "process", "material"}


def test_a_parts_center_points_at_bbox_center(project, capsys):
    message = _measure(capsys, "failing.center")["error"]["message"]
    assert "failing.bbox_center" in message
