"""`aicad.timing`: spans add their wall time per name, nested spans count
once in self time, and with timing off nothing is kept."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from aicad import timing


@pytest.fixture
def on():
    was = timing.enabled()
    timing.reset()
    timing.enable()
    yield
    timing.enable(was)
    timing.reset()


def test_off_keeps_nothing():
    was = timing.enabled()
    timing.enable(False)
    timing.reset()
    try:
        with timing.span("x"):
            pass
        assert timing.snapshot() == {}
    finally:
        timing.enable(was)


def test_nested_spans_split_self_time(on):
    with timing.span("outer"):
        with timing.span("inner"):
            sum(range(100000))
    spans = timing.snapshot()
    assert spans["outer"]["calls"] == spans["inner"]["calls"] == 1
    assert spans["outer"]["total_s"] >= spans["inner"]["total_s"]
    assert spans["outer"]["self_s"] == pytest.approx(spans["outer"]["total_s"] - spans["inner"]["total_s"], abs=1e-3)


def test_timed_counts_each_call_and_keeps_errors(on):
    @timing.timed("f")
    def f(fail=False):
        if fail:
            raise KeyError("x")  # builtin-ok: the test's own error
        return 3

    assert f() == 3
    with pytest.raises(KeyError):
        f(fail=True)
    assert timing.snapshot()["f"]["calls"] == 2
    assert "f" in timing.table()


def test_the_environment_writes_one_json_line_at_exit(tmp_path):
    out = tmp_path / "t.jsonl"
    code = "from aicad import timing\nwith timing.span('a'):\n    pass\n"
    subprocess.run([sys.executable, "-c", code], check=True, env={"AICAD_TIMING": str(out), "PATH": ""})
    record = json.loads(out.read_text())
    assert record["spans"]["a"]["calls"] == 1


def test_report_writes_now_and_the_exit_hook_only_what_came_after(tmp_path):
    out = tmp_path / "t.jsonl"
    code = ("from aicad import timing\nwith timing.span('a'):\n    pass\ntiming.report()\ntiming.report()\n"
            "with timing.span('b'):\n    pass\n")
    subprocess.run([sys.executable, "-c", code], check=True, env={"AICAD_TIMING": str(out), "PATH": ""})
    assert [sorted(json.loads(line)["spans"]) for line in out.read_text().splitlines()] == [["a"], ["b"]]


AICAD = str(Path(sys.executable).parent / "aicad")

CUBE = """from aicad import Box, Part, mm


class Cube(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
"""


@pytest.fixture
def cube(tmp_path) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "cube.py").write_text(CUBE)
    return root


def _cli_build(root: Path, value: str, *argv: str) -> tuple[subprocess.CompletedProcess, int]:
    """`aicad build parts/cube.py *argv` with `AICAD_TIMING=value`, and its pid."""
    env = {k: v for k, v in os.environ.items() if k != "AICAD_TIMEOUT"}
    env[timing.ENV] = value
    with subprocess.Popen([AICAD, "build", "parts/cube.py", *argv], cwd=root, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as proc:
        out, err = proc.communicate(timeout=120)
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err), proc.pid


@pytest.mark.parametrize("argv", [(), ("--timeout", "0")], ids=["forked", "in-process"])
def test_a_cli_build_appends_its_table_to_the_file(cube, tmp_path, argv):
    """The CLI builds in a forked child (`aicad.supervise`) that ends with
    `os._exit`, which runs no atexit hook: it writes its table itself. One
    line: the parent, which builds nothing, writes none."""
    out = tmp_path / "t.jsonl"
    proc, pid = _cli_build(cube, str(out), *argv)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    (record,) = [json.loads(line) for line in out.read_text().splitlines()]
    assert record["spans"]["build.evaluate"]["calls"] == 1
    assert record["argv"][1:] == ["build", "parts/cube.py", *argv]
    assert (record["pid"] != pid) == (argv == ())  # forked: the child's table


@pytest.mark.parametrize("argv", [(), ("--timeout", "0")], ids=["forked", "in-process"])
def test_a_cli_build_prints_its_table_to_stderr(cube, argv):
    proc, _ = _cli_build(cube, "1", *argv)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stderr.count("aicad timing (pid") == 1, proc.stderr
    assert "build.evaluate" in proc.stderr
    assert "aicad timing" not in proc.stdout

