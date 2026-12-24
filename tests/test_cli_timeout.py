"""The CLI's time limit (spec §6, "Timeout"; `aicad.supervise`): the `aicad`
script runs a command that builds in a forked child and kills it when the
kernel has not finished within `--timeout` (else `AICAD_TIMEOUT`, else
600s), with a `kernel-timeout` error and exit code 1. A normal build's
output and exit code are unchanged.

The hangs here are parts whose `build()` never returns: a Python loop, and
`sum(itertools.repeat(...))`, a C loop that holds the GIL and never checks
for signals, as OpenCascade spinning in native code does (Ctrl-C cannot
stop it). Each writes its process id, so the test can check that no
process is left behind; the C loop writes it from inside itself (`os.write`
called by `map`, chained before the spin), so once it is there the process
is spinning, not about to. Every process runs in its own session, so a
Ctrl-C sent to it never reaches pytest, and a test that times out kills
its whole group."""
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
        {loop}
"""
_WRITE_PID = 'open(os.environ["HANG_PID_FILE"], "w").write(str(os.getpid()))\n        '
PYTHON_LOOP = _WRITE_PID + "while True:\n            pass"
SLEEP_LOOP = _WRITE_PID + "import time\n        while True:\n            time.sleep(0.1)"
NATIVE_LOOP = ("import itertools\n"
               "        fd = os.open(os.environ['HANG_PID_FILE'], os.O_WRONLY | os.O_CREAT | os.O_TRUNC)\n"
               "        sum(itertools.chain(map(os.write, [fd], [str(os.getpid()).encode()]), "
               "itertools.repeat(0, 10**15)))")

CRASH = """import os
import signal
from aicad import Part


class Crash(Part):
    def build(self):
        os.kill(os.getpid(), signal.SIGSEGV)
"""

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
    (root / "parts" / "sleep_hang.py").write_text(HANG.format(loop=SLEEP_LOOP))
    (root / "parts" / "crash.py").write_text(CRASH)
    return root


def _env(root: Path, **extra) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "AICAD_TIMEOUT"}
    env["HANG_PID_FILE"] = str(root / "hang.pid")
    env.update(extra)
    return env


def _default_sigint() -> None:
    """In each spawned aicad: SIGINT back to its default, as at a terminal; a
    suite run as a background job inherits it ignored, and the Ctrl-C tests
    would then wait out their timeout."""
    signal.signal(signal.SIGINT, signal.SIG_DFL)


def _run(cmd: list[str], cwd: Path, env: dict, timeout: float) -> subprocess.CompletedProcess:
    """`subprocess.run` in a session of its own; on its timeout the whole
    group is killed (the supervisor and its child), then reaped."""
    with subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          start_new_session=True,
                          preexec_fn=_default_sigint) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            raise
        except BaseException:
            _kill_group(proc)
            raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _kill_group(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def _aicad(root: Path, *argv, env=None, timeout=60) -> tuple[subprocess.CompletedProcess, float]:
    start = time.monotonic()
    proc = _run([AICAD, *argv], root, env or _env(root), timeout)
    return proc, time.monotonic() - start


def _python(root: Path, script: str, *argv, env=None, timeout=60) -> tuple[subprocess.CompletedProcess, float]:
    """`script` run as the `aicad` script would be, with `sys.argv` set to
    `["aicad", *argv]`: for a test that changes the process first."""
    start = time.monotonic()
    code = (f"import sys\nsys.argv = ['aicad', *{list(argv)!r}]\n{script}\n"
            "from aicad.cli import main\nsys.exit(main())\n")
    proc = _run([sys.executable, "-c", code], root, env or _env(root), timeout)
    return proc, time.monotonic() - start


def _started(proc: subprocess.Popen, root: Path) -> None:
    """Wait until the hanging build() has written its pid (the C loop: is spinning)."""
    for _ in range(600):
        if (root / "hang.pid").exists() and (root / "hang.pid").read_text():
            return
        if proc.poll() is not None:
            break
        time.sleep(0.05)
    pytest.fail("the build never started")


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
    assert "the kernel did not finish within 4s while running build() of hang; aicad build was stopped." \
        in proc.stdout
    assert "--timeout SECONDS, or AICAD_TIMEOUT" in proc.stdout
    assert any(line.startswith("FAILED — ") for line in proc.stdout.splitlines())  # L1: the counts line is first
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
                            start_new_session=True,
                            preexec_fn=_default_sigint)
    try:
        _started(proc, project)
        start = time.monotonic()
        os.killpg(proc.pid, signal.SIGINT)  # what the terminal does: both processes get it
        _, err = proc.communicate(timeout=30)
    finally:
        _kill_group(proc)
    assert proc.returncode == -signal.SIGINT
    assert time.monotonic() - start < 15
    assert "interrupted; the kernel did not stop" in err
    _assert_gone(project)


def test_ctrl_c_in_python_code_ends_as_it_always_did(project):
    proc = subprocess.Popen([AICAD, "build", "parts/py_hang.py"], cwd=project, env=_env(project),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                            preexec_fn=_default_sigint)
    try:
        _started(proc, project)
        os.killpg(proc.pid, signal.SIGINT)
        _, err = proc.communicate(timeout=30)
    finally:
        _kill_group(proc)
    assert proc.returncode == -signal.SIGINT
    assert "KeyboardInterrupt" in err and "interrupted; the kernel did not stop" not in err
    _assert_gone(project)


def test_aicad_test_restarts_the_clock_for_each_part_file(tmp_path):
    root = tmp_path / "slow"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    for name in "abcde":
        (root / "parts" / f"{name}.py").write_text(SLEEPY.format(name=name.upper(), seconds=1))
    proc, _ = _aicad(root, "test", "--timeout", "4")  # 5s in all, 1s each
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
    assert ("--timeout must be a number of seconds or a time like 90s, 20min or 2h (0 for no limit), got '-1'"
            in capsys.readouterr().err)
    monkeypatch.setenv("AICAD_TIMEOUT", "soon")
    assert main(["build", "parts/good.py"]) == 2
    assert ("aicad build: AICAD_TIMEOUT must be a number of seconds or a time like 90s, 20min or 2h (0 for no "
            "limit), got 'soon'" in capsys.readouterr().err)
    assert main(["build", "parts/good.py", "--timeout", "30"]) == 0  # the flag wins over a bad variable


def test_aicad_test_text_on_a_timeout_is_relative_to_the_root_it_tests(tmp_path):
    root = tmp_path / "slow"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "b.py").write_text(SLEEPY.format(name="B", seconds=60))
    proc, _ = _aicad(root / "parts", "test", "--timeout", "3")  # run from inside the project: walked up
    assert proc.returncode == 1
    assert "kernel-timeout" in proc.stdout
    assert "parts/b.py:5" in proc.stdout, proc.stdout


@pytest.mark.parametrize("value", ["1e13", "1e300"])
def test_a_huge_timeout_is_no_limit(project, value):
    proc, _ = _aicad(project, "build", "parts/good.py", "--timeout", value)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc, _ = _aicad(project, "build", "parts/good.py", env=_env(project, AICAD_TIMEOUT=value))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_cap_on_the_limit(monkeypatch):
    from aicad.errors import AicadError
    from aicad.supervise import MAX_TIMEOUT, TimeoutSettingError, resolve_timeout

    assert resolve_timeout(MAX_TIMEOUT) == MAX_TIMEOUT
    assert resolve_timeout(MAX_TIMEOUT * 2) is None
    assert resolve_timeout(0.0) is None
    monkeypatch.setenv("AICAD_TIMEOUT", "1e13")
    assert resolve_timeout(None) is None
    monkeypatch.setenv("AICAD_TIMEOUT", "nan")
    with pytest.raises(TimeoutSettingError) as exc:
        resolve_timeout(None)
    assert isinstance(exc.value, AicadError) and isinstance(exc.value, ValueError)


FORK_STATE = """import json, os, threading
_fork = os.fork
def _recording_fork():
    open(os.environ["FORK_STATE"], "w").write(json.dumps({
        "threads": threading.active_count(),
        "modules": sorted(m for m in sys.modules if m.split(".")[0] in ("OCP", "OCC", "vtkmodules", "vtk", "objc")
                          or m.startswith("aicad.kernel")),
    }))
    return _fork()
os.fork = _recording_fork"""


def test_the_cli_forks_with_one_thread_and_no_kernel_loaded(project):
    """The real pre-fork path (`parser`, `parse_args`, `resolve_timeout`,
    `supervised`), with `os.fork` recording the process's state as it is
    called."""
    state = project / "fork.json"
    proc, _ = _python(project, FORK_STATE, "build", "parts/good.py", env=_env(project, FORK_STATE=str(state)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "not forking" not in proc.stderr
    assert json.loads(state.read_text()) == {"threads": 1, "modules": []}


@pytest.mark.parametrize("hazard, why", [
    ("import threading, time\nthreading.Thread(target=time.sleep, args=(30,), daemon=True).start()",
     "2 threads are running"),
    ("import OCP.TopoDS", "is loaded"),
])
def test_an_unsafe_fork_falls_back_to_the_in_process_backstop(project, hazard, why):
    state = project / "fork.json"
    script = FORK_STATE + "\n" + hazard
    proc, _ = _python(project, script, "build", "parts/good.py", env=_env(project, FORK_STATE=str(state)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not state.exists()  # never forked
    [note] = proc.stderr.splitlines()
    assert note.startswith("aicad build: note: not forking (") and why in note
    assert "the time limit is only the in-process backstop" in note
    unforked, _ = _aicad(project, "build", "parts/good.py")
    assert proc.stdout == unforked.stdout


NO_FORK = "import os\ndel os.fork"


def test_without_fork_aicad_test_rearms_the_backstop_for_each_file(tmp_path):
    root = tmp_path / "slow"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    for name in "abcde":
        (root / "parts" / f"{name}.py").write_text(SLEEPY.format(name=name.upper(), seconds=1))
    proc, _ = _python(root, NO_FORK, "test", "--timeout", "4")  # 5s in all, 1s each
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stderr == ""

    (root / "parts" / "c.py").write_text(SLEEPY.format(name="C", seconds=60))
    proc, elapsed = _python(root, NO_FORK, "test", "--timeout", "4")
    assert proc.returncode == 1
    assert "Timeout (0:00:04)!" in proc.stderr  # faulthandler's backstop, at the limit itself
    assert "c.py" in proc.stderr
    assert elapsed < 30


def test_a_crash_is_reported_as_kernel_crash_keeping_its_exit_code(project):
    crash_code = 11 if sys.platform == "darwin" else 128 + signal.SIGSEGV
    proc, _ = _aicad(project, "build", "parts/crash.py")
    assert proc.returncode == crash_code, proc.stderr
    assert "kernel-crash" in proc.stdout
    assert "aicad build crashed while running build() of crash (SIGSEGV)" in proc.stdout
    assert any(line.startswith("FAILED — ") for line in proc.stdout.splitlines())  # L1: the counts line is first
    assert "Segmentation fault" in proc.stderr  # faulthandler's dump, as before

    proc, _ = _aicad(project, "build", "parts/crash.py", "--json")
    assert proc.returncode == crash_code
    [diagnostic] = json.loads(proc.stdout)["diagnostics"]
    assert diagnostic["code"] == "kernel-crash" and diagnostic["path"] == "crash"
    proc, _ = _aicad(project, "measure", "parts/crash.py", "crash.volume", "--json")
    assert proc.returncode == crash_code
    reply = json.loads(proc.stdout)
    assert reply["error"]["code"] == "kernel-crash"
    assert reply["build"] == {"ok": False, "errors": 1, "warnings": 0, "failed_checks": 0}


def test_crash_diagnostics_blame_opencascade_only_while_evaluating():
    from aicad.supervise import crash_diagnostic

    evaluating = {"stage": "evaluate", "part": "lid", "feature": "lid.round", "source": "/p/parts/lid.py:9"}
    d = crash_diagnostic(evaluating, "parts/lid.py", -signal.SIGSEGV, "measure")
    assert (d.code, d.path, d.source) == ("kernel-crash", "lid.round", "/p/parts/lid.py:9")
    assert d.message.startswith("OpenCascade crashed while evaluating lid.round (SIGSEGV); aicad measure was "
                                "stopped.")
    d = crash_diagnostic({"stage": "checks", "part": "lid"}, "parts/lid.py", -signal.SIGBUS, "build")
    assert d.message.startswith("aicad build crashed while running checks() of lid (SIGBUS).")
    d = crash_diagnostic(None, "parts/lid.py", -signal.SIGKILL, "test")
    assert d.path == "parts/lid.py" and "while loading parts/lid.py (SIGKILL)" in d.message


def _popen(project: Path, *argv) -> subprocess.Popen:
    return subprocess.Popen([AICAD, *argv], cwd=project, env=_env(project), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True,
                            preexec_fn=_default_sigint)


def test_sigint_to_the_parent_alone_is_forwarded(project):
    """As `kill -INT <aicad's pid>` (no terminal): the child, sleeping in a
    Python loop, gets it from the parent and stops as Ctrl-C always stopped it."""
    proc = _popen(project, "build", "parts/sleep_hang.py", "--timeout", "600")
    try:
        _started(proc, project)
        os.kill(proc.pid, signal.SIGINT)
        _, err = proc.communicate(timeout=30)
    finally:
        _kill_group(proc)
    assert proc.returncode == -signal.SIGINT
    # stopped by the forwarded SIGINT, not killed after the grace: the kill would have printed "did not stop" (a
    # wall-clock bound here only measured how loaded the machine was)
    assert err.rstrip().endswith("KeyboardInterrupt") and "interrupted; the kernel did not stop" not in err
    assert "time.sleep(0.1)" in err
    _assert_gone(project)


def test_sigterm_to_the_parent_kills_the_child_first(project):
    proc = _popen(project, "build", "parts/native_hang.py", "--timeout", "600")
    try:
        _started(proc, project)
        os.kill(proc.pid, signal.SIGTERM)
        proc.communicate(timeout=30)
    finally:
        _kill_group(proc)
    assert proc.returncode == -signal.SIGTERM
    _assert_gone(project)


def test_an_unknown_child_status_is_a_failure():
    """A child reaped elsewhere (its status lost) is not reported as a success."""
    from aicad.supervise import _Parent

    parent = _Parent(os.getpid(), -1, 1.0, command="build", target="x.py", root=None, json_out=False, debug=False)
    parent._reap(os.WNOHANG)  # not our child: ECHILD
    assert parent.status == 1


def test_every_command_that_takes_a_time_limit_runs_under_it():
    """#110: read off the parser, so a new command cannot take --timeout and ignore it."""
    import argparse

    from aicad.cli import parser

    [sub] = [a for a in parser()._actions if isinstance(a, argparse._SubParsersAction)]
    takes = {name for name, cmd in sub.choices.items() if "--timeout" in cmd._option_string_actions}
    limited = {name for name, cmd in sub.choices.items() if cmd.get_default("limited")}
    assert {"build", "sim", "analyse", "compare", "test"} <= limited
    # run gives it to each step, mutate and fuzz to each trial's build (tests/core/test_trials.py: one that runs over is
    # stopped); jobs wait's bounds the wait itself
    assert takes - limited == {"run", "jobs", "mutate", "fuzz"}


def test_loading_the_kernel_is_not_counted_in_the_limit(tmp_path):
    """The clock starts when the child says the kernel is loaded: a child still loading past the limit is waited for."""
    from aicad import supervise

    read_fd, write_fd = os.pipe()
    child = subprocess.Popen([sys.executable, "-c", "import sys, time; time.sleep(1); sys.exit(3)"])
    parent = supervise._Parent(child.pid, read_fd, 0.1, command="build", target="x.py", root=tmp_path, json_out=False,
                               debug=False)
    try:
        assert parent.wait(write_fd, signal.pthread_sigmask(signal.SIG_BLOCK, []), None) == 3
    finally:
        child.returncode = parent.status  # reaped there
