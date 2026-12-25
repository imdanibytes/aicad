"""R1 batch 9, fixer F3 (the router after-probes, COMPARISON.md §3-4): the CLI's default time limit fits a router-class
build and its timeout says how to raise it; a target relative to the working directory builds with --root; the help
pages' fdm import, structure's allowables and a skill's name given to aicad help; a tuple class attribute passed as a
parameter names itself and the subclass that varies it."""
import shutil
from pathlib import Path

import pytest

from aicad import Box, Length, Part, mm
from aicad.cli import main
from aicad.core.part import ParamError

FIXTURES = Path(__file__).parent / "fixtures" / "projects"


@pytest.fixture
def enclosure(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "project" / "enclosure"))
    monkeypatch.chdir(tmp_path)
    return root


# --- the time limit (R-10: a: "kernel-timeout ... 120s while running checks() of router.x.z") -------------------------


def test_the_default_limit_fits_a_router_class_build(monkeypatch):
    from aicad.supervise import DEFAULT_TIMEOUT, resolve_timeout

    # the after-probes' full router builds took 75s quiet and up to 5 minutes on a shared machine
    monkeypatch.delenv("AICAD_TIMEOUT", raising=False)
    assert DEFAULT_TIMEOUT >= 600 and resolve_timeout(None) == DEFAULT_TIMEOUT


def test_the_mcp_server_builds_under_the_same_default():
    from aicad.mcp_server import AicadTools
    from aicad.supervise import DEFAULT_TIMEOUT

    tools = AicadTools()
    assert tools.client.timeout == DEFAULT_TIMEOUT


def test_the_timeout_message_names_the_flag_and_a_longer_limit_to_rerun_with():
    from aicad.supervise import timeout_diagnostic

    checks = {"stage": "checks", "part": "router.x.z"}
    d = timeout_diagnostic(checks, "parts/router.py", 600.0, "build")
    assert d.code == "kernel-timeout"
    assert "the kernel did not finish within 600s while running checks() of router.x.z" in d.message
    assert "rerun with --timeout 1200" in d.message
    assert "--timeout SECONDS, or AICAD_TIMEOUT; 0 for no limit" in d.message
    # a short limit given on purpose: the rerun suggests the default at least
    short = timeout_diagnostic(checks, "parts/router.py", 4.0, "build")
    assert "rerun with --timeout 600" in short.message


# --- a target relative to the working directory, with --root (c: "bad-target: no such file") -------------------------


def _run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_a_target_relative_to_the_working_directory_builds_with_root(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "project/enclosure/parts/enclosure.py", "--root", "project/enclosure")
    assert code == 0, out
    assert out.startswith("enclosure  ")


def test_a_target_relative_to_root_still_builds(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--root", "project/enclosure")
    assert code == 0, out
    assert out.startswith("enclosure  ")


def test_a_target_in_neither_place_is_still_no_such_file(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/nope.py", "--root", "project/enclosure")
    assert code == 1
    assert "parts/nope.py  error  bad-target  no such file: paths are relative to --root project/enclosure" in out, out


def test_the_root_relative_file_wins_when_both_exist(enclosure, tmp_path, capsys):
    # the old reading is kept where it worked: a parts/enclosure.py in the working directory too is not taken
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "enclosure.py").write_text("raise SystemExit('the working directory copy was loaded')\n")
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--root", "project/enclosure")
    assert code == 0, out


def test_load_part_class_reads_it_as_the_cli_does(enclosure):
    from aicad.project import load_part_class, resolve_target

    assert load_part_class("project/enclosure/parts/enclosure.py", root="project/enclosure").__name__ == "Enclosure"
    target, root = resolve_target("project/enclosure/parts/enclosure.py", "project/enclosure")
    assert target == "parts/enclosure.py" and root == enclosure.resolve()


# --- the help pages ------------------------------------------------------------------------------------------------


def test_help_fdm_shows_the_kits_import():
    # a: "import-error: cannot import name 'fdm' from 'aicad'"
    from aicad.kits.fdm import fdm_text

    text = fdm_text()
    assert "from aicad.kits import fdm" in text
    assert text.index("from aicad.kits import fdm") < text.index("fdm.split(BasePlate()")


def test_help_structure_says_metals_are_rated():
    # b, c: "Wood, sheet metal and CNC frames have no allowables here", yet 6061 plates passed with allowables
    from aicad.kits.structure.structure_help import structure_text
    from aicad.strength import data as d

    text = " ".join(structure_text().split())
    assert "CNC frames have no allowables" not in text
    for name in d.metals():
        assert name in text, name
    assert "a machined aluminium_6061 plate is rated" in text
    assert "leave it off the path (a plywood board is a Support)" in text


def test_help_of_a_skills_name_points_at_aicad_skill(capsys):
    # c: "aicad help building-mechanisms" -> invalid choice
    code, out, err = _run(capsys, "help", "building-mechanisms")
    assert code == 2 and out == ""
    assert "building-mechanisms is a skill, not a help topic: aicad skill building-mechanisms" in err


def test_help_of_an_unknown_topic_is_still_a_usage_error_naming_the_topics(capsys):
    # quick fix 6: the argument takes an exported name too, so the refusal is aicad's, not argparse's invalid choice
    code, out, err = _run(capsys, "help", "no-such-topic")
    assert code == 2 and out == ""
    assert "no-such-topic is no help topic and no exported name" in err
    assert "The topics: features, frames, lints" in err and "aicad help --find no-such-topic" in err


# --- a tuple class attribute passed as a parameter (a: "unknown-param: YSide: unknown parameter(s) ['mount_xs']") ----


class YSide(Part):
    cs: Length = 100 * mm
    mount_xs = (-120 * mm, 165 * mm)

    def build(self):
        self.bed = Box(10 * mm, 10 * mm, 10 * mm)


def test_a_tuple_class_attribute_names_itself_and_its_subclass():
    with pytest.raises(ParamError) as err:
        YSide(mount_xs=(-100 * mm, 165 * mm))
    text = str(err.value)
    assert err.value.code == "unknown-param"
    assert "mount_xs: tuple is a plain class attribute of YSide, not a parameter" in text
    assert "class Other(YSide): mount_xs = ..." in text
    assert "a bool, int, str or tuple option" not in text  # it names this one, not the kinds

    class Other(YSide):  # the fix the message names works for this case
        mount_xs = (-100 * mm, 165 * mm)

    assert Other().mount_xs[0].value == pytest.approx(-100.0)
