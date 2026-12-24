"""Running build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §3, §6; plan T2): `aicad run` on a toy project,
its steps through the build, the flags winning over a task's fields, `up to date`, the order and the stop at the first
failure, the export step, `--dry-run`, the list, `--json`, the usage errors, each step under its own limit in the
`aicad` script, the MCP `run` tool and `aicad help tasks`.

The toy part's checks are `min_wall`s (cheap, measured by aicad's own code, so the check cache keeps them); `thick`
runs at heavy alone and fails when `wall` is overridden thin."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from aicad.cli import main

PART = '''
from aicad import Box, Length, Part, min_wall, mm


class Kit(Part):
    wall: Length = 10 * mm
    width: Length = 20 * mm

    def build(self):
        self.body = Box(self.width, 20 * mm, self.wall)

    def checks(self):
        yield min_wall(1 * mm)
        yield min_wall(5 * mm, runs_at="heavy", name="thick")


__main_part__ = Kit
'''

TASKS = '''
[tasks]
target = "parts/kit.py"

[tasks.walls]
description = "the walls alone"
only = ["min_wall"]

[tasks.thin]
description = "a thin wall, wide"
level = "heavy"
overrides = { wall = "3mm", width = "30mm" }

[tasks.release]
depends = ["thin"]
export = "step"

[tasks.twice]
depends = ["verify"]
level = "heavy"
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text(TASKS)
    (root / "parts" / "kit.py").write_text(PART)
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def _json(capsys, *argv) -> tuple[int, dict]:
    code, out = _run(capsys, *argv, "--json")
    return code, json.loads(out)


def _step_text(out: str) -> list[str]:
    """A run's output without its headers and `up to date` lines: what `aicad build` printed."""
    return [line for line in out.splitlines() if not line.startswith("> ") and line != "up to date"]


def test_run_build_prints_what_aicad_build_prints_and_exits_as_it(project, capsys):
    built, build_out = _run(capsys, "build", "parts/kit.py", "--no-skills", "--checks")
    ran, run_out = _run(capsys, "run", "build", "--no-skills", "--checks")
    assert run_out.splitlines()[0] == "> build: parts/kit.py at edit"
    assert ran == built == 0 and _step_text(run_out) == build_out.splitlines()
    code, reply = _json(capsys, "run", "build")
    _, build = _json(capsys, "build", "parts/kit.py")
    assert code == 0 and reply["steps"][0]["build"]["ok"] and reply["steps"][0]["build"]["level"] == "edit"
    assert reply["steps"][0]["build"]["failed_checks"] == sum(c["status"] != "pass" for c in build["checks"])
    code, reply = _json(capsys, "run", "verify", "-o", "wall=3mm")
    built, build = _json(capsys, "build", "parts/kit.py", "--level", "heavy", "-o", "wall=3mm")
    assert code == built == 1 and reply["steps"][0]["build"]["failed_checks"] == 1 and not build["ok"]


def test_a_task_s_only_or_a_line_s_on_is_partial_and_exits_3(project, capsys):
    code, out = _run(capsys, "run", "walls", "--no-skills")
    assert code == 3 and "partial — 2 of 2 checks run (--only min_wall)" in out
    code, reply = _json(capsys, "run", "build", "--on", "kit")
    assert code == 3 and reply["steps"][0]["build"]["partial"]["on"] == ["kit"] and reply["ok"] is False


def test_the_flags_on_the_line_win_over_the_task_s_fields(project, capsys):
    code, reply = _json(capsys, "run", "verify", "--level", "fast")
    assert code == 0 and reply["steps"][0]["level"] == "fast" and reply["steps"][0]["build"]["level"] == "fast"
    code, reply = _json(capsys, "run", "thin", "--level", "fast")  # thick runs at heavy alone: not at fast
    assert code == 0 and reply["steps"][0]["level"] == "fast"
    code, reply = _json(capsys, "run", "walls", "--only", "thick")
    assert code == 3 and reply["steps"][0]["build"]["partial"]["only"] == ["thick"]


def test_o_is_laid_over_the_task_s_overrides_key_by_key(project, capsys):
    code, out = _run(capsys, "run", "thin", "--no-skills")
    assert code == 1 and "kit  wall=3mm width=30mm" in out and "thick" in out
    code, out = _run(capsys, "run", "thin", "-o", "wall=12mm", "--no-skills")
    assert code == 0 and "kit  wall=12mm width=30mm" in out


def test_a_second_run_is_up_to_date_an_edit_is_not_and_a_tasks_edit_is(project, capsys):
    code, reply = _json(capsys, "run", "verify")
    assert code == 0 and reply["steps"][0]["up_to_date"] is False
    code, out = _run(capsys, "run", "verify", "--no-skills")
    assert code == 0 and out.splitlines()[:2] == ["> verify: parts/kit.py at heavy", "up to date"]
    code, reply = _json(capsys, "run", "walls")  # a partial run: each check replayed from the check cache
    assert code == 3 and reply["steps"][0]["up_to_date"] is True
    (project / "project.toml").write_text(TASKS + '\n[tasks.more]\ndescription = "a task added"\n')
    assert _json(capsys, "run", "verify")[1]["steps"][0]["up_to_date"] is True  # [tasks] is in no cache key
    (project / "parts" / "kit.py").write_text(PART.replace("min_wall(1 * mm)", "min_wall(2 * mm)"))
    code, out = _run(capsys, "run", "verify", "--no-skills")
    assert code == 0 and "up to date" not in out.splitlines()
    assert _json(capsys, "run", "verify")[1]["steps"][0]["up_to_date"] is True


def test_depends_run_first_and_the_first_failure_stops_the_run(project, capsys):
    code, out = _run(capsys, "run", "release", "--no-skills")
    assert code == 1 and "> thin: parts/kit.py at heavy" in out and "> release" not in out
    assert out.splitlines()[-1] == "not run: release (thin failed)"
    code, reply = _json(capsys, "run", "release")
    assert code == 1 and [s["task"] for s in reply["steps"]] == ["thin"] and reply["not_run"] == ["release"]
    assert reply["ok"] is False
    code, reply = _json(capsys, "run", "release", "-o", "wall=12mm")  # passing: thin, then release and its export
    assert code == 0 and reply["ok"] and reply["not_run"] == []
    assert [(s["task"], s["level"]) for s in reply["steps"]] == [("thin", "heavy"), ("release", "fast")]
    export = reply["steps"][1]["export"]
    assert export["format"] == "step" and export["build"]["ok"] and Path(export["files"][0]["path"]).is_file()


def test_fab_runs_verify_then_the_pack(project, capsys):
    code, out = _run(capsys, "run", "fab", "--brief")
    lines = out.splitlines()
    assert code == 0, out
    assert lines[0] == "> verify: parts/kit.py at heavy"
    assert "> fab: parts/kit.py at heavy, then the fab export" in lines
    assert lines[lines.index("> fab: parts/kit.py at heavy, then the fab export") + 1] == "up to date"
    assert any(line.startswith("fab/: ") for line in lines) and (project / "out" / "fab" / "README.md").is_file()


def test_dry_run_and_the_list_print_the_build_lines(project, capsys):
    code, out = _run(capsys, "run", "release", "--dry-run", "-o", "width=25mm")
    assert code == 0 and out.splitlines() == [
        "aicad build parts/kit.py --level heavy -o wall=3mm -o width=25mm",
        "aicad export parts/kit.py --format step -o width=25mm"]
    code, reply = _json(capsys, "run", "fab", "--dry-run")
    assert reply == {"task": "fab", "target": "parts/kit.py", "steps": [
        {"task": "verify", "target": "parts/kit.py", "level": "heavy", "line": "aicad build parts/kit.py --level heavy"},
        {"task": "fab", "target": "parts/kit.py", "level": "heavy",
         "line": "aicad export parts/kit.py --format fab --level heavy"}]}
    assert not (project / ".aicad").exists()  # nothing built
    code, out = _run(capsys, "run")
    lines = out.splitlines()
    assert code == 0 and lines[0].startswith("tasks (aicad run TASK")
    assert "  verify   built-in  a pass of the design: every check at its exact form" in lines
    walls = next(i for i, line in enumerate(lines) if line.startswith("  walls "))
    assert lines[walls].split() == ["walls", "the", "walls", "alone"]  # no built-in mark
    assert lines[walls + 1].strip() == "aicad build parts/kit.py --level fast --only min_wall"
    code, reply = _json(capsys, "run")
    names = [t["name"] for t in reply["tasks"]]
    assert names == ["build", "check", "verify", "fab", "walls", "thin", "release", "twice"]
    assert reply["tasks"][3] == {"name": "fab", "builtin": True, "description": "verify, then the fab pack",
                                 "depends": ["verify"], "target": "parts/kit.py",
                                 "line": "aicad export parts/kit.py --format fab --level heavy"}


def test_the_json_reply(project, capsys):
    code, reply = _json(capsys, "run", "twice")
    assert code == 0 and set(reply) == {"task", "target", "steps", "not_run", "ok"}
    assert reply["task"] == "twice" and reply["target"] == "parts/kit.py" and reply["ok"] is True
    first, second = reply["steps"]
    assert set(first) == {"task", "target", "level", "up_to_date", "build"}
    assert (first["task"], second["task"], second["up_to_date"]) == ("verify", "twice", True)
    assert first["build"] == {"ok": True, "errors": 0, "warnings": 0, "failed_checks": 0, "level": "heavy"}


def test_bad_usage_exits_2(project, capsys):
    assert main(["run", "verfy"]) == 2
    err = capsys.readouterr().err
    assert "no task 'verfy'" in err and "did you mean verify" in err
    (project / "parts" / "other.py").write_text(PART)
    (project / "project.toml").write_text("")
    assert main(["run", "build"]) == 2
    err = capsys.readouterr().err
    assert "no target for task 'build'" in err and "parts/kit.py, parts/other.py" in err and "[tasks] target" in err
    assert main(["run", "build", "parts/other.py", "--dry-run"]) == 0  # a TARGET on the line names it
    (project / "project.toml").write_text("[tasks.x]\nlevel = 3\n")
    assert main(["run"]) == 2 and "tasks.x.level" in capsys.readouterr().err
    (project / "project.toml").write_text("")
    with pytest.raises(SystemExit):
        main(["run", "build", "--level", "slow"])


def _script(project: Path, *argv) -> subprocess.CompletedProcess:
    """`aicad run ...` as the `aicad` script runs it (`main()` with no argv: each step supervised, forked)."""
    code = "import sys; from aicad.cli import main; sys.exit(main())"
    env = {k: v for k, v in os.environ.items() if k != "AICAD_TIMEOUT"}
    return subprocess.run([sys.executable, "-c", code, "run", *argv], cwd=project, capture_output=True, text=True,
                          env=env, timeout=300)


def test_the_script_supervises_each_step_under_its_own_limit(project):
    proc = _script(project, "twice", "--json")
    reply = json.loads(proc.stdout)
    assert proc.returncode == 0, proc.stderr
    assert [(s["task"], s["up_to_date"]) for s in reply["steps"]] == [("verify", False), ("twice", True)]
    assert "not forking" not in proc.stderr  # each step its own child: the kernel never loads in the run's process
    proc = _script(project, "fab", "--timeout", "0.01", "--json")
    reply = json.loads(proc.stdout)
    assert proc.returncode == 1 and reply["not_run"] == ["fab"]
    assert reply["steps"][0]["error"]["code"] == "kernel-timeout" and "aicad run was stopped" in \
        reply["steps"][0]["error"]["message"]
    proc = _script(project, "fab", "--timeout", "0.01")
    assert proc.returncode == 1 and "kernel-timeout" in proc.stdout and "not run: fab (verify failed)" in proc.stdout


@pytest.fixture(scope="module")
def tools():
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


def _call(tool, **params):
    import anyio

    return anyio.run(lambda: tool(**params))


def test_the_mcp_run_tool(tools, project):
    listed = _call(tools.run, root=str(project))
    assert not listed.is_error and [t["name"] for t in listed.structured_content["tasks"]][:4] == [
        "build", "check", "verify", "fab"]
    result = _call(tools.run, task="twice", root=str(project))
    reply = result.structured_content
    assert not result.is_error and reply["ok"] and [s["task"] for s in reply["steps"]] == ["verify", "twice"]
    assert reply["steps"][1]["up_to_date"] is True and result.content[0].text.splitlines()[0] == (
        "> verify: parts/kit.py at heavy")
    result = _call(tools.run, task="release", root=str(project), overrides={"wall": "12mm"}, level="medium")
    reply = result.structured_content
    assert reply["ok"] and [s["level"] for s in reply["steps"]] == ["medium", "medium"]
    assert reply["steps"][1]["export"]["format"] == "step"
    result = _call(tools.run, task="walls", root=str(project), only="thick")
    assert result.structured_content["steps"][0]["build"]["partial"]["only"] == ["thick"]
    result = _call(tools.run, task="verfy", root=str(project))
    assert result.is_error and result.structured_content["error"]["code"] == "unknown-task"


def test_aicad_help_tasks_and_the_pages_that_point_to_it(capsys):
    code, out = _run(capsys, "help", "tasks")
    assert code == 0 and out.startswith("build tasks:")
    for words in ("[tasks.sealing]", "depends", "export", "verify   level heavy", "Flags on the line win",
                  "up to date", "aicad run TASK --dry-run"):
        assert words in out, words
    assert "aicad help tasks" in _run(capsys, "help", "levels")[1]
    assert "aicad help tasks" in _run(capsys, "help", "project")[1]
    from aicad.skills import skill_text

    assert "aicad run verify" in skill_text("designing-an-object")


@pytest.mark.parametrize("example, tasks", [("router", ["probe-pose"]), ("engine", ["sealing", "valvetrain"])])
def test_the_examples_name_their_tasks(example, tasks, capsys):
    root = Path(__file__).resolve().parents[2] / "examples" / example
    code, reply = _json(capsys, "run", "--root", str(root))
    rows = {t["name"]: t for t in reply["tasks"]}
    assert code == 0 and list(rows)[4:] == tasks
    assert {t["target"] for t in rows.values()} == {f"parts/{example}.py"}
    for name in tasks:
        assert _json(capsys, "run", name, "--root", str(root), "--dry-run")[0] == 0


PLAIN = '''
from aicad import Box, Length, Part, check, mm


class Kit(Part):
    wall: Length = 10 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.wall)

    def checks(self):
        yield check("wall thick enough", self.wall > 5 * mm)


__main_part__ = Kit
'''


def test_a_plain_check_measured_is_never_up_to_date(project, capsys):
    """A plain `check(...)` is never keyed (`CheckStore.unkeyed`): a build that measured one, or evaluated a part,
    measured something, so it is not up to date; only the whole verdicts replayed are."""
    (project / "parts" / "kit.py").write_text(PLAIN)
    code, reply = _json(capsys, "run", "build")  # cold: the part evaluated, the check measured
    assert code == 0 and reply["steps"][0]["up_to_date"] is False
    assert _json(capsys, "run", "build")[1]["steps"][0]["up_to_date"] is True  # the whole verdicts replayed
    (project / "parts" / "kit.py").write_text(PLAIN.replace("> 5 * mm", "> 4 * mm"))
    assert _json(capsys, "run", "build")[1]["steps"][0]["up_to_date"] is False  # an edit
    assert _json(capsys, "run", "build", "-o", "wall=12mm")[1]["steps"][0]["up_to_date"] is False  # an -o change
    from aicad.cli.run_command import project_cache
    from aicad.project import build_file

    result = build_file(str(project / "parts" / "kit.py"), overrides={"wall": "13mm"}, root=project,
                        cache=project_cache(project))
    assert result.check_cache["unkeyed"] == ["kit: wall thick enough"] and not result.check_cache["misses"]


def test_an_export_runs_only_after_a_full_pass(project, capsys):
    (project / "project.toml").write_text(TASKS + '\n[tasks.walls-out]\nonly = ["min_wall"]\nexport = "step"\n')
    code, out = _run(capsys, "run", "walls-out", "--no-skills")
    assert code == 3 and "step export not run: a partial build (an export runs only after a full pass)" in out
    code, reply = _json(capsys, "run", "walls-out")
    assert code == 3 and reply["steps"][0]["export"] is None and reply["ok"] is False
    assert not (project / "out").exists()


def test_a_refused_step_is_the_same_record_forked_or_not(project, monkeypatch):
    """A step whose build the request validation refuses (exit 2): its record carries the refusal, in this process
    and handed back by a forked child through its record file alike (the child run here: no fork, no backstop)."""
    import argparse

    import aicad.cli.run_command
    from aicad.cli.run_command import _run_step, _supervised_step
    from aicad.tasks import plan, read_tasks

    def refuse(step, name, **extra):
        step.refusal = "build takes no 'nope'"
        return 2

    args = argparse.Namespace(json=True, debug=False, checks=False, brief=False, no_skills=True)
    task = plan(read_tasks(project), "walls")[-1]
    monkeypatch.setattr(aicad.cli.run_command, "supervised", lambda child, **_: child())
    code, record = _run_step(args, task, "parts/kit.py", project, refuse)
    forked = _supervised_step(args, task, "parts/kit.py", project, 60.0, refuse)
    assert code == forked[0] == 2 and record == forked[1] == {
        "task": "walls", "target": "parts/kit.py", "level": "fast", "up_to_date": False, "build": None,
        "error": {"code": "bad-request", "message": "build takes no 'nope'"}}
    assert list((project / ".aicad" / "run").glob("*.json")) == []


def test_a_forked_step_s_record_file_lives_in_the_project_and_a_dead_run_s_is_cleared(project):
    from aicad.cli.run_command import clear_stale, records_dir

    folder = records_dir(project)
    assert folder == project / ".aicad" / "run"
    folder.mkdir(parents=True)
    dead, live = folder / "999999999-abc.json", folder / f"{os.getpid()}-def.json"
    dead.write_text("{}")
    live.write_text("{}")
    clear_stale(folder)
    assert not dead.exists() and live.exists()
    live.unlink()
    dead.write_text("{}")
    proc = _script(project, "build", "--json")
    assert proc.returncode == 0, proc.stderr
    assert list(folder.glob("*")) == []  # the dead run's cleared, the step's own removed


def test_records_dir_outside_project_uses_private_tempdir(tmp_path):
    from aicad.cli.run_command import _record_dir, clear_stale, records_dir

    assert records_dir(tmp_path) is None
    with _record_dir(tmp_path) as folder:
        assert folder.is_dir()
        if os.name == "posix":
            assert (folder.stat().st_mode & 0o777) == 0o700
    assert not folder.exists()

    target = tmp_path / "outside.json"
    target.write_text("{}")
    link_dir = tmp_path / "linked-run"
    link_dir.symlink_to(tmp_path)
    clear_stale(link_dir)
    assert target.exists()


def test_clear_stale_ignores_symlinks_and_unrelated_files(tmp_path):
    from aicad.cli.run_command import clear_stale

    folder = tmp_path / "run"
    folder.mkdir()
    outside = tmp_path / "victim.json"
    outside.write_text("{}")
    symlink = folder / "999999999-abc.json"
    symlink.symlink_to(outside)
    unrelated = folder / "notes.json"
    unrelated.write_text("{}")
    non_hex = folder / "999999999-not_hex!.json"
    non_hex.write_text("{}")
    dead = folder / "999999999-deadbeef.json"
    dead.write_text("{}")

    clear_stale(folder)
    assert symlink.is_symlink() and outside.exists()
    assert unrelated.exists() and non_hex.exists()
    assert not dead.exists()


def test_supervised_step_handles_corrupt_report_json(project, monkeypatch):
    import argparse

    import aicad.cli.run_command
    from aicad.cli.run_command import _supervised_step
    from aicad.tasks import plan, read_tasks

    def crash_with_garbage(child, **kwargs):
        print("not json at all")
        return 1

    args = argparse.Namespace(json=True, debug=False, checks=False, brief=False, no_skills=True)
    task = plan(read_tasks(project), "walls")[-1]
    monkeypatch.setattr(aicad.cli.run_command, "supervised", crash_with_garbage)
    code, record = _supervised_step(args, task, "parts/kit.py", project, 60.0, lambda *a, **kw: (0, {}))
    assert code == 1 and record["build"] is None and record["error"]["code"] == "no-record", record
    assert "exit code 1" in record["error"]["message"]
    assert list((project / ".aicad" / "run").glob("*.json")) == []
