"""R2 fix H1 (the R2 after-probe's stuck point #12): `--only` and `--skip` also match a check's function name. The
after-probe named its checks (`tip_ok(..., name="wood")`, `feet_ok(..., name=...)`) and `--only tip_ok`, `--only
feet_ok` and `--skip tip,...` were `unknown-check`: a check is named by `name=`, and the filter read only names. Now a
prefix keeps a check when its name or the function that declared it (`Declaration.function`) starts with it; a
generic `check("...", ok)` is matched by its name alone (its name is all of it)."""
from pathlib import Path

import pytest

from aicad import Box, Part, build, check, max_overhang, min_wall, mm
from aicad.actions import run_tests
from aicad.checks import CheckFilter
from aicad.cli import PARTIAL_EXIT, main
from aicad.help.commands import ONLY_HELP, SKIP_HELP, TEST_ONLY_HELP
from aicad.errors import AicadError

KIT = """from aicad import Box, Part, check, max_overhang, min_wall, mm


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall(name="walls")
        yield max_overhang(name="wood")
        yield check("tip_ok by hand", True)
"""


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall(name="walls")
        yield max_overhang(name="wood")
        yield check("max_overhang by hand", True)


def _names(result) -> list[str]:
    return [c.name for c in result.checks]


def test_a_declared_check_knows_its_function_and_a_generic_check_has_none():
    assert min_wall(name="walls").function == "min_wall"
    assert max_overhang().function == "max_overhang"
    assert check("anything", True).function is None


def test_only_and_skip_match_a_checks_function_name_as_well_as_its_name():
    assert _names(build(Kit(), only="max_overhang")) == ["wood", "max_overhang by hand"]
    assert _names(build(Kit(), only="min_w")) == ["walls"]  # a prefix of the function's name
    assert _names(build(Kit(), skip="max_overhang")) == ["walls"]
    assert _names(build(Kit(), only="walls,wood")) == ["walls", "wood"]  # names still match as before
    f = CheckFilter(("tip_ok",))
    assert f.wants("wood", "tip_ok") and not f.wants("wood", "feet_ok") and f.wants("tip_ok wood")
    assert not CheckFilter((), ("tip",)).wants("wood", "tip_ok")


def test_a_prefix_no_name_nor_function_starts_is_refused_naming_the_functions():
    names, functions = ["walls", "wood", "turns x"], ["min_wall", "max_overhang", None]
    assert CheckFilter(("min_wall",)).refusal(names, "kit", functions) is None
    said = CheckFilter(("tip_ok",)).refusal(names, "kit", functions)
    assert said == ("--only tip_ok matches no check of kit, whose check names start with: turns (1), walls (1), "
                    "wood (1); give one of those prefixes, or the function a check is declared with: max_overhang, "
                    "min_wall (a build's --checks, MCP checks=\"all\", lists every check's full name)"), said
    result = build(Kit(), only="tip_ok")
    assert result.checks == [] and result.diagnostics[-1].code == "unknown-check"
    said = result.diagnostics[-1].message  # max_overhang is a name's prefix here (the check() by hand): said once
    assert "start with: max_overhang (1), walls (1), wood (1); " in said, said
    assert "the function a check is declared with: min_wall (" in said, said


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "kit.py").write_text(KIT)
    monkeypatch.chdir(root)
    return root


def test_the_cli_takes_a_function_name(project, capsys):
    code = main(["build", "parts/kit.py", "--only", "max_overhang", "--checks"])
    out = capsys.readouterr().out
    assert code == PARTIAL_EXIT and "1 of 3 checks run (--only max_overhang)" in out, out
    code = main(["build", "parts/kit.py", "--skip", "min_wall,max"])
    out = capsys.readouterr().out
    assert code == PARTIAL_EXIT and "1 of 3 checks run (--skip min_wall,max)" in out, out


def test_aicad_test_takes_a_function_name_and_refuses_one_no_file_has(project):
    out = run_tests(project, only="min_wall")
    assert out["partial"]["run"] == 1 and out["partial"]["of"] == 3
    with pytest.raises(AicadError) as info:
        run_tests(project, only="feet_ok")
    assert info.value.code == "unknown-check" and "max_overhang, min_wall" in info.value.message


def test_the_help_says_a_prefix_matches_a_function_name_too():
    for text in (ONLY_HELP, TEST_ONLY_HELP, SKIP_HELP):
        assert "function" in text and "tip_ok" in text, text
