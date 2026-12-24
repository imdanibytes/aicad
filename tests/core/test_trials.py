"""`aicad mutate` and `aicad fuzz` (`aicad.trials`): the breaks a source has, the values fuzz tries, and both commands run
on a small design whose gaps are known: its wall is checked, its rib is not, and one default is never used."""
import ast
import json
from types import SimpleNamespace

import pytest

from aicad import trials
from aicad.cli import main
from aicad.trials import Bench, Break, TrialBuild, TrialError, breaks, broken, least, outcome, points, ranges

DESIGN = '''"""A plate 5 * mm thick."""
from aicad import Assembly, Box, Holes, Length, Part, check, min_wall, mm
from aicad.catalog import M4
from aicad import hole


class Plate(Part):
    wall: Length = 9 * mm

    def build(self):
        self.body = Box(30 * mm, 30 * mm, self.wall)
        self.holes = Holes(hole.clearance(M4)).through(self.body.top)

    def checks(self):
        yield min_wall(2 * mm)


class Rig(Assembly):
    wall: Length = 2.5 * mm
    off: Length = 0 * mm

    def build(self):
        self.plate = Plate(wall=self.wall)
        self.rib = Plate(wall=6 * mm).at(-50 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield check("low", self.wall < 2.9 * mm)


__main_part__ = Rig
'''


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "rig"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "none"\n')
    (root / "parts" / "rig.py").write_text(DESIGN)
    return root


# --- breaks ---------------------------------------------------------------------------------------------------------


def test_the_breaks_of_a_design_leave_its_checks_and_imports_alone():
    found = breaks(DESIGN, "rig.py")
    lines = DESIGN.splitlines()
    assert {b.what for b in found if b.line == 8} == {"9 mm -> 6.3 mm", "9 mm -> 11.7 mm"}
    assert "M4 -> M3" in {b.what for b in found}
    assert not [b for b in found if "min_wall" in lines[b.line - 1] or "import" in lines[b.line - 1]
                or "check(" in lines[b.line - 1] or b.what.startswith("0 mm")]
    for b in found:
        after = broken(DESIGN, b)
        ast.parse(after)
        assert after != DESIGN and len(after.splitlines()) == len(lines)  # every other line stays where it was


def test_a_smaller_screw_is_imported_and_a_negative_length_keeps_its_sign():
    texts = {b.what: broken(DESIGN, b) for b in breaks(DESIGN)}
    assert "from aicad.catalog import M4, M3\n" in texts["M4 -> M3"] and "clearance(M3)" in texts["M4 -> M3"]
    assert ".at(-35 * mm," in texts["50 mm -> 35 mm"]


def test_a_step_is_left_out_whole_and_an_allow_is_not():
    text = ("def build(self):\n    super().build()\n    self.allow('x', reason='é')\n    self.join(\n        1,\n"
            "    )\n    self.end()\n")
    left_out = [b for b in breaks(text) if b.what.startswith("without")]
    assert [b.what for b in left_out] == ["without self.join(...)", "without self.end(...)"]
    assert broken(text, left_out[0]).splitlines()[3:] == ["    pass", "", "", "    self.end()"]


# --- what a build said ------------------------------------------------------------------------------------------------


def _reply(**given) -> dict:
    return {"ok": True, "diagnostics": [], "checks": [], "partial": None, **given}


def test_only_a_build_that_finished_and_ran_every_check_has_passed():
    partial = {"passed": True, "run": 3, "of": 3}
    assert outcome(_reply()).state == trials.PASSED
    assert outcome(_reply(ok=False, partial=partial)).state == trials.PASSED  # --fail-fast says partial at the end too
    assert outcome(_reply(ok=False, partial={**partial, "run": 2})).state == trials.STOPPED
    slow = {"level": "error", "code": "kernel-timeout", "path": "rig", "message": "stopped"}
    assert outcome(_reply(ok=False, diagnostics=[slow])).state == trials.STOPPED
    wrong = {"path": "rig", "name": "wall", "status": "fail", "message": "thin", "code": None}
    assert outcome(_reply(ok=False, checks=[wrong])).state == trials.FAILED
    known = {"heavy": {"current": [{"path": "rig", "name": "sweep", "status": "fail", "message": "hit"}]}}
    assert outcome(_reply(ok=False, above=known)).what == "rig: sweep"


def test_a_break_that_only_adds_an_info_finding_is_noted_with_it(project, monkeypatch):
    def finding(level, code, **more):
        return {"level": level, "code": code, "path": "rig", "message": "", **more}

    old, new = finding("info", "cnc-setups"), finding("info", "hole-edge")
    allowed = finding("info", "sharp", suppressed_reason="meant")
    for added, how, by in (([new], trials.NOTED, "hole-edge rig"), ([], trials.SILENT, ""), ([allowed], trials.SILENT, ""),
                           ([new, finding("warning", "thin")], trials.WARNED, "thin rig")):
        replies = iter([_reply(diagnostics=[old]), _reply(diagnostics=[old, *added], tree="changed")])
        with Bench(project, "parts/rig.py", level="fast") as bench:
            monkeypatch.setattr(Bench, "_run", lambda self, *argv: next(replies))
            monkeypatch.setattr(Bench, "shape", lambda self: "")
            [tried], _ = trials.mutate(bench, 1, 1)
        assert (tried.how, tried.by) == (how, by)


# --- the values fuzz tries ----------------------------------------------------------------------------------------------


PARAMS = {"wall": {"value": 2.5, "unit": "mm"}, "off": {"value": 0.0, "unit": "mm"}, "n": 3, "lid": True, "kind": "a"}


def test_each_kind_of_parameter_has_its_own_range_and_the_rest_are_named():
    over, alone = ranges(PARAMS, [])
    assert [r.text() for r in over] == ["wall 2mm to 3mm", "n 2 to 4", "lid false, true"] and alone == ["off", "kind"]
    asked, _ = ranges(PARAMS, [("off", "-1mm..4mm"), ("kind", "a,b"), ("n", "1..9")])
    assert [r.text() for r in asked] == ["off -1mm to 4mm", "kind a, b", "n 1 to 9"]


@pytest.mark.parametrize("name, text, said", [
    ("nope", "", "no parameter nope"), ("off", "", "gives no range"), ("wall", "3mm..2mm", "the lower first"),
    ("wall", "2mm..3cm", "in one unit"), ("wall", "a..b", "two numbers")])
def test_a_range_that_says_nothing_is_refused(name, text, said):
    with pytest.raises(TrialError, match=said):
        ranges(PARAMS, [(name, text)])


def test_the_points_try_each_end_alone_first_and_a_seed_gives_the_same_ones():
    over, _ = ranges(PARAMS, [])
    got = points(over, 9, 1)
    assert got[:5] == [{"wall": "2mm"}, {"wall": "3mm"}, {"n": "2"}, {"n": "4"}, {"lid": "false"}]
    assert len(got) == 9 and all(set(p) == {"wall", "n", "lid"} for p in got[5:])
    assert got == points(over, 9, 1) != points(over, 9, 2) and len(points(over, 3, 1)) == 3


def test_a_failure_is_brought_back_to_the_parameters_it_needs():
    def build(at):
        return TrialBuild(trials.FAILED, "x") if at.get("a") == "1" and at.get("c") == "3" else TrialBuild(trials.PASSED)

    at = {"a": "1", "b": "2", "c": "3", "d": "4"}
    assert least(SimpleNamespace(build=build), at, build(at)) == {"a": "1", "c": "3"}


# --- the commands -------------------------------------------------------------------------------------------------------


def _json(capsys, *argv) -> tuple[int, dict]:
    code = main([*argv, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_mutate_names_what_caught_each_break_and_leaves_the_project_alone(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    wanted = {"9 mm -> 6.3 mm", "2.5 mm -> 1.75 mm", "6 mm -> 7.8 mm"}
    monkeypatch.setattr(trials, "breaks", lambda text, file="": [b for b in breaks(text, file) if b.what in wanted])
    code, reply = _json(capsys, "mutate", "parts/rig.py")
    assert code == 0 and reply["of"] == 3
    said = {b["what"]: (b["how"], b["by"]) for b in reply["breaks"]}
    assert said == {"9 mm -> 6.3 mm": ("unused", None), "2.5 mm -> 1.75 mm": ("caught", "rig.plate: min_wall"),
                    "6 mm -> 7.8 mm": ("silent", None)}
    assert (project / "parts" / "rig.py").read_text() == DESIGN and not (project / ".aicad").exists()


def test_fuzz_finds_where_the_design_stops_and_says_how_to_see_it(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    code, reply = _json(capsys, "fuzz", "parts/rig.py", "--vary", "wall=1.5mm..2.5mm", "--vary", "off=0mm..1mm",
                        "--count", "2")
    assert code == 1 and reply["tried"] == 2 and reply["passed"] == 1
    [found] = reply["found"]
    assert found["what"] == "rig.plate: min_wall" and list(found["at"]) == ["wall"] and found["state"] == "failed"
    assert not (project / ".aicad").exists()


def test_the_time_limit_stops_one_trial_and_the_rest_still_run(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    path = project / "parts" / "rig.py"
    path.write_text(DESIGN.replace("        self.plate = ", "        while self.off > 0.5 * mm:\n            pass\n"
                                   "        self.plate = "))
    code, reply = _json(capsys, "fuzz", "parts/rig.py", "--vary", "off=0mm..1mm", "--vary", "wall=2.2mm..2.5mm",
                        "--count", "2", "--timeout", "5")
    assert code == 1 and reply["tried"] == 2 and reply["passed"] == 1
    [found] = reply["found"]
    assert found["state"] == "unknown" and "kernel-timeout" in found["what"] and found["at"] == {"off": "1mm"}


def test_the_copy_holds_the_project_without_its_outputs(project):
    for name in ("out/a.stl", "lib/out/mod.py", ".aicad/cache/x", ".aicad/jobs/1/log"):
        (project / name).parent.mkdir(parents=True)
        (project / name).write_text("")
    with Bench(project, "parts/rig.py", level="fast") as bench:
        there = {name for name in ("out", "lib/out/mod.py", ".aicad/cache/x", ".aicad/jobs") if
                 (bench.root / name).exists()}
        assert there == {"lib/out/mod.py", ".aicad/cache/x"}
        where = bench.root
    assert not where.exists()


def test_a_design_that_fails_or_has_no_project_is_refused(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    path = project / "parts" / "rig.py"
    path.write_text(DESIGN.replace("2.5 * mm", "1.5 * mm"))
    assert main(["mutate", "parts/rig.py"]) == 2
    assert "does not pass at fast as it stands (rig.plate: min_wall)" in capsys.readouterr().err
    (project / "project.toml").unlink()
    assert main(["fuzz", "parts/rig.py"]) == 2 and "no project.toml" in capsys.readouterr().err


def test_a_build_that_answers_nothing_is_unknown_never_caught(project, monkeypatch):
    with Bench(project, "parts/rig.py", level="fast") as bench:
        base = TrialBuild(trials.PASSED)
        monkeypatch.setattr(Bench, "passing", lambda self: base)
        monkeypatch.setattr(Bench, "shape", lambda self: "")
        monkeypatch.setattr(Bench, "_run", lambda self, *argv: None)
        [tried], _ = trials.mutate(bench, 1, 1)
        assert isinstance(tried.broken, Break) and tried.how == trials.STOPPED
