"""The CLI's time limit (spec §6, "Timeout"; `aicad.supervise`): the `aicad`
script runs a command that builds in a forked child and kills it when the
kernel has not finished within `--timeout` (else `AICAD_TIMEOUT`, else
120s), with a `kernel-timeout` error and exit code 1. A normal build's
output and exit code are unchanged.

The hangs here are parts whose `build()` never returns: a Python loop, and
`sum(itertools.repeat(...))`, a C loop that holds the GIL and never checks
for signals, as OpenCascade spinning in native code does (Ctrl-C cannot
stop it). Each writes its process id first, so the test can check that no
process is left behind. Every process runs in its own session, so a
Ctrl-C sent to it never reaches pytest."""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from aicad.cli import main

AICAD = str(Path(sys.executable).parent / "aicad")

HANG = """import os
from aicad import Part


class Hang(Part):
    def build(self):
        open(os.environ["HANG_PID_FILE"], "w").write(str(os.getpid()))
        {loop}
"""
PYTHON_LOOP = "while True:\n            pass"
NATIVE_LOOP = "import itertools\n        sum(itertools.repeat(1, 10**15))"

SLEEPY = """import time
from aicad import Box, Part, mm


class {name}(Part):
    def build(self):
        time.sleep({seconds})
        self.body = Box(4 * mm, 4 * mm, 4 * mm)
"""

GOOD = """from aicad import Box, Length, Part, mm


class Good(Part):
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)
"""

BAD = """from aicad import Box, Part, mm


class Bad(Part):
    def build(self):
        self.body = Box(-1 * mm, 2 * mm, 2 * mm)
"""


@pytest.fixture
def project(tmp_path) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "py_hang.py").write_text(HANG.format(loop=PYTHON_LOOP))
    (root / "parts" / "native_hang.py").write_text(HANG.format(loop=NATIVE_LOOP))
    (root / "parts" / "good.py").write_text(GOOD)
    (root / "parts" / "bad.py").write_text(BAD)
    return root


def _env(root: Path, **extra) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "AICAD_TIMEOUT"}
    env["HANG_PID_FILE"] = str(root / "hang.pid")
    env.update(extra)
    return env


def _aicad(root: Path, *argv, env=None, timeout=60) -> tuple[subprocess.CompletedProcess, float]:
    start = time.monotonic()
    proc = subprocess.run([AICAD, *argv], cwd=root, env=env or _env(root), capture_output=True, text=True,
                          timeout=timeout, start_new_session=True)
    return proc, time.monotonic() - start


def _assert_gone(root: Path) -> None:
    """The process that ran the hanging build() no longer exists."""
    pid = int((root / "hang.pid").read_text())
    for _ in range(100):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    out = subprocess.run(["ps", "-p", str(pid), "-o", "stat=,command="], capture_output=True, text=True).stdout
    pytest.fail(f"the build's process {pid} is still there: {out}")


def test_a_python_loop_in_build_times_out(project):
    proc, elapsed = _aicad(project, "build", "parts/py_hang.py", "--timeout", "4")
    assert proc.returncode == 1, proc.stderr
    assert "kernel-timeout" in proc.stdout
    assert "the kernel did not finish within 4s while running build() of hang" in proc.stdout
    assert "--timeout SECONDS, or AICAD_TIMEOUT" in proc.stdout
    assert "FAILED" in proc.stdout.splitlines()[-1]
    assert "Traceback" not in proc.stderr
    assert elapsed < 30
    _assert_gone(project)


def test_a_native_spin_holding_the_gil_times_out_from_the_environment(project):
    proc, elapsed = _aicad(project, "build", "parts/native_hang.py", env=_env(project, AICAD_TIMEOUT="4"))
    assert proc.returncode == 1, proc.stderr
    assert "the kernel did not finish within 4s while running build() of hang" in proc.stdout
    assert elapsed < 30
    _assert_gone(project)


def test_the_flag_overrides_the_environment_and_debug_dumps_the_stack(project):
    proc, _ = _aicad(project, "measure", "parts/native_hang.py", "hang.volume", "--timeout", "4", "--debug",
                     env=_env(project, AICAD_TIMEOUT="600"))
    assert proc.returncode == 1, proc.stderr
    assert "within 4s" in proc.stdout
    assert "most recent call first" in proc.stderr  # faulthandler's dump of the spinning child
    assert "native_hang.py" in proc.stderr
    _assert_gone(project)


def test_json_reports_the_timeout_in_the_shape_of_an_unanswered_build(project):
    proc, _ = _aicad(project, "build", "parts/py_hang.py", "--timeout", "4", "--json")
    assert proc.returncode == 1, proc.stderr
    reply = json.loads(proc.stdout)
    assert reply["schema"] == 1 and reply["ok"] is False and reply["tree"] is None
    [diagnostic] = reply["diagnostics"]
    assert diagnostic["code"] == "kernel-timeout" and diagnostic["path"] == "hang"
    assert diagnostic["source"].endswith("parts/py_hang.py:5")  # the class line

    proc, _ = _aicad(project, "inspect", "parts/py_hang.py", "--timeout", "4", "--json")
    assert proc.returncode == 1, proc.stderr
    reply = json.loads(proc.stdout)
    assert reply["error"]["code"] == "kernel-timeout"
    assert reply["error"]["message"].startswith("hang: the kernel did not finish within 4s")
    assert reply["build"] == {"ok": False, "errors": 1, "warnings": 0, "failed_checks": 0}
    _assert_gone(project)


def test_ctrl_c_stops_a_native_spin(project):
    proc = subprocess.Popen([AICAD, "build", "parts/native_hang.py", "--timeout", "600"], cwd=project,
                            env=_env(project), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        for _ in range(600):
            if (project / "hang.pid").exists() and (project / "hang.pid").read_text():
                break
            time.sleep(0.05)
        else:
            pytest.fail("the build never started")
        start = time.monotonic()
        os.killpg(proc.pid, signal.SIGINT)  # what the terminal does: both processes get it
        _, err = proc.communicate(timeout=30)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    assert proc.returncode == -signal.SIGINT
    assert time.monotonic() - start < 15
    assert "interrupted; the kernel did not stop" in err
    _assert_gone(project)


def test_ctrl_c_in_python_code_ends_as_it_always_did(project):
    proc = subprocess.Popen([AICAD, "build", "parts/py_hang.py"], cwd=project, env=_env(project),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        for _ in range(600):
            if (project / "hang.pid").exists() and (project / "hang.pid").read_text():
                break
            time.sleep(0.05)
        os.killpg(proc.pid, signal.SIGINT)
        _, err = proc.communicate(timeout=30)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    assert proc.returncode == -signal.SIGINT
    assert "KeyboardInterrupt" in err and "interrupted; the kernel did not stop" not in err
    _assert_gone(project)


def test_aicad_test_restarts_the_clock_for_each_part_file(tmp_path):
    root = tmp_path / "slow"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    for name in ("a", "b"):
        (root / "parts" / f"{name}.py").write_text(SLEEPY.format(name=name.upper(), seconds=2.5))
    proc, _ = _aicad(root, "test", "--timeout", "4")  # 5s in all, 2.5s each
    assert proc.returncode == 0, proc.stdout + proc.stderr

    (root / "parts" / "b.py").write_text(SLEEPY.format(name="B", seconds=60))
    proc, elapsed = _aicad(root, "test", "--timeout", "4", "--json")
    assert proc.returncode == 1
    reply = json.loads(proc.stdout)
    assert reply["error"]["code"] == "kernel-timeout"
    assert reply["error"]["message"].startswith("b: the kernel did not finish within 4s while running build() of b")
    assert elapsed < 30


@pytest.mark.parametrize("argv", [("build", "parts/good.py"), ("build", "parts/bad.py"),
                                  ("measure", "parts/good.py", "good.volume", "--json")])
def test_a_normal_build_prints_and_exits_as_in_process(project, argv, monkeypatch, capsys):
    proc, _ = _aicad(project, *argv)
    monkeypatch.chdir(project)
    code = main(list(argv))
    out, err = capsys.readouterr()
    assert (proc.returncode, proc.stdout, proc.stderr) == (code, out, err)
    unlimited, _ = _aicad(project, *argv, "--timeout", "0")
    assert (unlimited.returncode, unlimited.stdout) == (code, out)


def test_bad_timeouts_are_usage_errors(project, monkeypatch, capsys):
    monkeypatch.chdir(project)
    with pytest.raises(SystemExit) as exc:
        main(["build", "parts/good.py", "--timeout", "-1"])
    assert exc.value.code == 2
    assert "--timeout must be a number of seconds (0 for no limit), got '-1'" in capsys.readouterr().err
    monkeypatch.setenv("AICAD_TIMEOUT", "soon")
    assert main(["build", "parts/good.py"]) == 2
    assert "aicad build: AICAD_TIMEOUT must be a number of seconds (0 for no limit), got 'soon'" in \
        capsys.readouterr().err
    assert main(["build", "parts/good.py", "--timeout", "30"]) == 0  # the flag wins over a bad variable
