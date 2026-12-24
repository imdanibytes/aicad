"""Build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §2, §5): `[tasks]` read into `aicad.tasks.Task`s, the
built-ins, the defaults laid under, the refusals, a run's plan and the command line a task stands for."""
import pytest

from aicad.profile import load_profile
from aicad.settings import ProfileError
from aicad.tasks import (
    BUILTIN,
    Task,
    UnknownTaskError,
    build_line,
    default_target,
    plan,
    read_tasks,
)


def _project(tmp_path, text: str):
    (tmp_path / "project.toml").write_text(text)
    return tmp_path


def _refused(tmp_path, text: str, key: str, words: str):
    with pytest.raises(ProfileError) as err:
        read_tasks(_project(tmp_path, text))
    assert err.value.code == "bad-profile"
    assert err.value.path == key
    assert err.value.source == "project.toml"
    assert words in err.value.message, err.value.message
    assert str(err.value).startswith(f"project.toml: {key}: ")
    return err.value


def test_no_file_and_no_table_are_the_builtins(tmp_path):
    for root in (tmp_path, _project(tmp_path, '[project]\nprocess = "none"\n')):
        tasks = read_tasks(root)
        assert list(tasks) == ["build", "check", "verify", "fab"]
        assert {n: t.level for n, t in tasks.items()} == {"build": "edit", "check": "medium", "verify": "heavy",
                                                         "fab": "heavy"}
        assert tasks["fab"].depends == ("verify",) and tasks["fab"].export == "fab"
        assert all(t.builtin for t in tasks.values())
        assert tasks.target is None
        assert dict(tasks) == BUILTIN


def test_each_field_read(tmp_path):
    tasks = read_tasks(_project(tmp_path, """
[tasks.sealing]
description = "the coolant and oil passages, exactly"
target = "parts/engine.py:Block"
level = "heavy"
only = ["passages_ok", "walls_ok"]
skip = ["reach"]
on = ["engine.cooling", "engine.lubrication"]
fail_fast = true
timeout = "60min"
overrides = { x_pos = "150mm", count = 3 }
depends = ["check"]
export = "step"
"""))
    assert tasks["sealing"] == Task(
        "sealing", "the coolant and oil passages, exactly", "parts/engine.py:Block", "heavy",
        ("passages_ok", "walls_ok"), ("reach",), ("engine.cooling", "engine.lubrication"), True, 3600.0,
        {"x_pos": "150mm", "count": "3"}, ("check",), "step", False)
    assert list(tasks)[-1] == "sealing"


@pytest.mark.parametrize("raw, seconds", [("90s", 90.0), ("20min", 1200.0), ("2h", 7200.0), (45, 45.0),
                                          (1.5, 1.5), (0, 0.0), ('"0"', 0.0)])
def test_timeouts(tmp_path, raw, seconds):
    raw = f'"{raw}"' if isinstance(raw, str) and not raw.startswith('"') else raw
    assert read_tasks(_project(tmp_path, f"[tasks.t]\ntimeout = {raw}\n"))["t"].timeout == seconds


def test_a_kit_export_format_is_taken(tmp_path):
    assert read_tasks(_project(tmp_path, '[tasks.flat]\nexport = "flat"\n'))["flat"].export == "flat"


def test_overrides_stripped_as_o_strips_them(tmp_path):
    tasks = read_tasks(_project(tmp_path, '[tasks.t]\noverrides = { " x_pos " = " 150mm ", n = 3, f = 1.5 }\n'))
    assert tasks["t"].overrides == {"x_pos": "150mm", "n": "3", "f": "1.5"}


def test_a_tasks_overrides_table_is_the_shared_overrides(tmp_path):
    tasks = read_tasks(_project(tmp_path, '[tasks.overrides]\nx_pos = "150mm"\n[tasks.t]\nlevel = "fast"\n'))
    assert "overrides" not in tasks
    assert tasks["t"].overrides == {"x_pos": "150mm"}


_KILN = """from aicad import kit as registry
from aicad.process import Process

KIT = registry.register(registry.Kit(name="kiln_tk", module=__name__, processes=(
    Process("slipcast_tk", "slip casting, a test kit's", None, exports=(("glaze_tk", "kiln_tk:export"),)),)))


def export(*args, **kwargs):
    pass
"""


@pytest.fixture
def kiln_project(tmp_path):
    """A project whose own kit, `kiln_tk.py`, adds the export format `glaze_tk`; its module dropped and the kit
    unregistered after the test."""
    import sys

    from aicad import kit as registry

    (tmp_path / "kiln_tk.py").write_text(_KILN)
    _project(tmp_path, '[project]\nkits = ["kiln_tk"]\n\n[tasks.release]\nexport = "glaze_tk"\n')
    yield tmp_path
    sys.modules.pop("kiln_tk", None)
    if "kiln_tk" in registry.KITS:
        registry.unregister("kiln_tk")


def test_a_project_kits_export_format_is_taken(kiln_project):
    """`read_tasks` imports the project's own kits first, as `load_profile` does, so the two agree on a format only a
    project kit adds (the review's finding: `read_tasks` refused what `load_profile` took)."""
    load_profile(kiln_project / "project.toml")
    assert read_tasks(kiln_project)["release"].export == "glaze_tk"


def test_read_tasks_alone_imports_the_project_kits(kiln_project):
    assert read_tasks(kiln_project)["release"].export == "glaze_tk"


def test_a_builtin_changed(tmp_path):
    tasks = read_tasks(_project(tmp_path, '[tasks.build]\nskip = ["reach"]\n[tasks.verify]\nfail_fast = true\n'))
    assert tasks["build"] == Task("build", BUILTIN["build"].description, level="edit", skip=("reach",), builtin=True)
    assert tasks["verify"].fail_fast and tasks["verify"].level == "heavy" and tasks["verify"].builtin
    assert list(tasks) == ["build", "check", "verify", "fab"]
    assert read_tasks(_project(tmp_path, '[tasks.build]\nlevel = "medium"\n'))["build"].level == "medium"


def test_defaults_laid_under(tmp_path):
    tasks = read_tasks(_project(tmp_path, """
[tasks]
target = "parts/router.py"
level = "medium"
timeout = 120
fail_fast = true
overrides = { x_pos = "150mm" }

[tasks.mine]
description = "mine"

[tasks.other]
target = "parts/other.py"
level = "fast"
overrides = { y_pos = "1mm" }
"""))
    assert tasks.target == "parts/router.py"
    mine, other = tasks["mine"], tasks["other"]
    assert (mine.target, mine.level, mine.timeout, mine.fail_fast, mine.overrides) == \
        ("parts/router.py", "medium", 120.0, True, {"x_pos": "150mm"})
    assert (other.target, other.level, other.overrides) == ("parts/other.py", "fast", {"x_pos": "150mm", "y_pos": "1mm"})
    # a built-in keeps its own level over [tasks] level, and takes the other defaults
    assert (tasks["build"].level, tasks["verify"].level) == ("edit", "heavy")
    assert (tasks["build"].target, tasks["build"].timeout) == ("parts/router.py", 120.0)


def test_fab_export_forces_heavy(tmp_path):
    tasks = read_tasks(_project(tmp_path, '[tasks.pack]\nlevel = "fast"\nexport = "fab"\n'
                                          '[tasks.fab]\nlevel = "medium"\n'))
    assert tasks["pack"].level == "heavy" and tasks["fab"].level == "heavy"


@pytest.mark.parametrize("text, key, words", [
    ('[tasks.t]\nlevels = "fast"\n', "tasks.t.levels", "unknown key (keys: description, target, level"),
    ('[tasks]\ndescription = "x"\n', "tasks.description", "unknown key (keys: target, level, timeout"),
    ('[tasks]\nonly = "x"\n', "tasks.only", "unknown key"),
    ('[tasks.t]\nlevel = "exact"\n', "tasks.t.level", "expected one of edit, fast, medium, heavy, got 'exact'"),
    ('[tasks]\nlevel = 3\n', "tasks.level", "expected one of edit, fast, medium, heavy"),
    ('[tasks.t]\nonly = "walls_ok"\n', "tasks.t.only", "expected a list of names"),
    ('[tasks.t]\nskip = [""]\n', "tasks.t.skip", "expected a list of names"),
    ('[tasks.t]\non = [3]\n', "tasks.t.on", "expected a list of names"),
    ('[tasks.t]\nfail_fast = "yes"\n', "tasks.t.fail_fast", "expected true or false"),
    ('[tasks.t]\ntimeout = "soon"\n', "tasks.t.timeout", "timeout must be a number of seconds or a time like"),
    ('[tasks.t]\ntimeout = -1\n', "tasks.t.timeout", "got -1"),
    ('[tasks.t]\ntimeout = true\n', "tasks.t.timeout", "got True"),
    ('[tasks]\ntimeout = "5 weeks"\n', "tasks.timeout", "got '5 weeks'"),
    ('[tasks.t]\noverrides = ["x=1"]\n', "tasks.t.overrides", "expected a table of params"),
    ('[tasks.t]\noverrides = { x = true }\n', "tasks.t.overrides", "expected a table of params"),
    ('[tasks.t]\ndescription = 3\n', "tasks.t.description", "expected a string"),
    ('[tasks.t]\ntarget = ""\n', "tasks.t.target", "expected a string like target"),
    ('[tasks.t]\nexport = "gcode"\n', "tasks.t.export", "unknown export format 'gcode' (formats: stl, 3mf, step"),
    ('[tasks.Release]\nlevel = "fast"\n', "tasks.Release", "a task's name is lower-case letters"),
    ('[tasks."a b"]\nlevel = "fast"\n', "tasks.a b", "a task's name is lower-case letters"),
    ('[tasks.t]\ndepends = ["verfy"]\n', "tasks.t.depends", "no task 'verfy' (did you mean verify?)"),
    ('[tasks.t]\ndepends = "verify"\n', "tasks.t.depends", "expected a list of names"),
    ('[tasks.release]\ndepends = ["verify"]\n[tasks.verify]\ndepends = ["release"]\n', "tasks.release.depends",
     "a cycle of depends: release -> verify -> release"),
    ('[tasks.t]\ndepends = ["t"]\n', "tasks.t.depends", "a cycle of depends: t -> t"),
    ('[tasks.t]\noverrides = { " " = "1" }\n', "tasks.t.overrides", "a param's name is empty"),
    ('[tasks.t]\noverrides = { "" = "1" }\n', "tasks.t.overrides", "a param's name is empty"),
    ('[tasks.t]\noverrides = { x = "" }\n', "tasks.t.overrides", "x: an empty value"),
    ('[tasks.t]\noverrides = { x = "  " }\n', "tasks.t.overrides", "x: an empty value"),
    ('[tasks.t]\noverrides = { x = nan }\n', "tasks.t.overrides", "x = nan: expected a finite number"),
    ('[tasks.t]\noverrides = { x = inf }\n', "tasks.t.overrides", "x = inf: expected a finite number"),
    ('[tasks]\noverrides = { x = -inf }\n', "tasks.overrides", "x = -inf: expected a finite number"),
    ('[tasks.t]\noverrides = { x = "3mm -o y=2mm" }\n', "tasks.t.overrides", "several overrides in one value"),
    ('[tasks.t]\noverrides = { "a=b" = "1" }\n', "tasks.t.overrides", "a param's name holds no ="),
    *((f'[tasks.{key}]\nlevel = "heavy"\n', f"tasks.{key}",
       f"'{key}' is a key of [tasks], not a task name (reserved: target, level, timeout, fail_fast; "
       "[tasks.overrides] is the shared overrides)") for key in ("target", "level", "timeout", "fail_fast")),
])
def test_refused(tmp_path, text, key, words):
    _refused(tmp_path, text, key, words)


def test_a_cycle_is_named_from_the_first_task_on_it(tmp_path):
    err = _refused(tmp_path, '[tasks.a]\ndepends = ["b"]\n[tasks.b]\ndepends = ["c"]\n[tasks.c]\ndepends = ["a"]\n',
                   "tasks.a.depends", "a -> b -> c -> a")
    assert err.message == "a cycle of depends: a -> b -> c -> a"


def test_bad_toml_and_a_non_table(tmp_path):
    with pytest.raises(ProfileError, match="invalid TOML"):
        read_tasks(_project(tmp_path, "[tasks\n"))
    _refused(tmp_path, 'tasks = "x"\n', "tasks", "expected a table like [tasks]")


def test_plan_order_runs_a_shared_dependency_once(tmp_path):
    tasks = read_tasks(_project(tmp_path, """
[tasks.lint]
[tasks.a]
depends = ["lint", "check"]
[tasks.b]
depends = ["lint"]
[tasks.release]
depends = ["a", "b", "verify"]
export = "fab"
"""))
    assert [t.name for t in plan(tasks, "release")] == ["lint", "check", "a", "b", "verify", "release"]
    assert [t.name for t in plan(tasks, "fab")] == ["verify", "fab"]
    assert [t.name for t in plan(tasks, "build")] == ["build"]


def test_plan_refuses_a_cycle_built_by_hand():
    tasks = {"x": Task("x", depends=("y",)), "y": Task("y", depends=("x",))}
    with pytest.raises(ProfileError, match=r"a cycle of depends: x -> y -> x") as err:
        plan(tasks, "x")
    assert err.value.path == "tasks.x.depends"


def test_unknown_task_names_near_matches(tmp_path):
    tasks = read_tasks(_project(tmp_path, "[tasks.probe-pose]\n"))
    with pytest.raises(UnknownTaskError) as err:
        plan(tasks, "verfy")
    assert err.value.code == "unknown-task"
    assert "no task 'verfy' (did you mean verify?)" in err.value.message
    assert "tasks: build, check, verify, fab, probe-pose" in err.value.message
    with pytest.raises(UnknownTaskError, match=r"no task 'zzz' \(tasks"):
        plan(tasks, "zzz")


def test_default_target(tmp_path):
    tasks = read_tasks(tmp_path)
    assert default_target(tmp_path, tasks) is None  # no parts/
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "__init__.py").write_text("")
    (tmp_path / "parts" / "box.py").write_text("")
    assert default_target(tmp_path, tasks) == "parts/box.py"
    (tmp_path / "parts" / "lid.py").write_text("")
    assert default_target(tmp_path, tasks) is None  # two: the run asks
    tasks = read_tasks(_project(tmp_path, '[tasks]\ntarget = "parts/lid.py"\n[tasks.own]\ntarget = "parts/box.py"\n'))
    assert default_target(tmp_path, tasks) == "parts/lid.py"
    assert default_target(tmp_path, tasks, tasks["own"]) == "parts/box.py"
    assert default_target(tmp_path, tasks, tasks["check"]) == "parts/lid.py"


def test_build_line():
    assert build_line(BUILTIN["build"], "parts/a.py") == "aicad build parts/a.py"
    assert build_line(BUILTIN["verify"]) == "aicad build TARGET --level heavy"
    task = Task("sealing", target="parts/engine.py", level="heavy", only=("passages_ok", "walls_ok"),
                skip=("reach",), on=("engine.cooling",), fail_fast=True, timeout=3600.0,
                overrides={"x_pos": "150mm", "name": "a b"})
    assert build_line(task) == ("aicad build parts/engine.py --level heavy -o x_pos=150mm -o 'name=a b' "
                                "--timeout 3600 --only passages_ok,walls_ok --skip reach --on engine.cooling "
                                "--fail-fast")
    assert build_line(Task("t", timeout=0.0), "p.py") == "aicad build p.py --level fast --timeout 0"
    assert build_line(BUILTIN["fab"], "parts/a.py") == "aicad export parts/a.py --format fab --level heavy"
    assert build_line(Task("s", export="step", skip=("reach",)), "p.py") == \
        "aicad build p.py --level fast --skip reach && aicad export p.py --format step"


def test_a_project_with_tasks_still_loads_its_profile(tmp_path):
    root = _project(tmp_path, """
[project]
process = "none"

[tasks]
target = "parts/a.py"

[tasks.sealing]
level = "heavy"
""")
    profile = load_profile(root / "project.toml")
    assert profile.process == "none"
    assert not any("tasks" in f for f in profile.__dataclass_fields__)


def test_the_profile_refuses_a_bad_tasks_section(tmp_path):
    root = _project(tmp_path, '[tasks.t]\nlevel = "exact"\n')
    with pytest.raises(ProfileError) as err:
        load_profile(root / "project.toml")
    assert err.value.path == "tasks.t.level"
