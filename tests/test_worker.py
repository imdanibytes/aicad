"""The build worker and its client (plan 1c Task 4, spec §5.6): builds run in
a subprocess speaking JSON lines, with progress before each feature, so an
OpenCascade segfault or a hang becomes a `kernel-crash` / `kernel-timeout`
result naming the feature, and the next request gets a fresh worker."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from aicad.cache import BuildCache
from aicad.diagnostics import format_result
from aicad.project import build_file

FIXTURES = Path(__file__).parent / "fixtures" / "projects"


@pytest.fixture
def enclosure(tmp_path) -> Path:
    """A copy of the enclosure project (the worker writes its disk cache there)."""
    return Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))


@pytest.fixture
def worker_project(tmp_path) -> Path:
    return Path(shutil.copytree(FIXTURES / "worker", tmp_path / "worker"))


@pytest.fixture(scope="module")
def client():
    from aicad.client import WorkerClient

    with WorkerClient() as c:
        yield c


# --- the progress hooks ---------------------------------------------------------------------------


def test_evaluate_calls_the_progress_hooks_before_each_part_and_feature(enclosure):
    from aicad.kernel.evaluate import on_feature, on_part

    seen = []
    feature_token = on_feature.set(lambda f: seen.append(("feature", f.path, f._source)))
    part_token = on_part.set(lambda p: seen.append(("part", p.path)))
    try:
        result = build_file("parts/enclosure.py", root=enclosure)
    finally:
        on_feature.reset(feature_token)
        on_part.reset(part_token)
    assert result.ok, str(result)
    assert [s[:2] for s in seen] == [
        ("part", "enclosure"), ("feature", "enclosure.floor"), ("feature", "enclosure.holes"),
        ("part", "enclosure.lid"), ("feature", "enclosure.lid.plate"),
        ("part", "enclosure.pcb"), ("feature", "enclosure.pcb.board"),
    ]
    assert seen[1][2].endswith("enclosure.py:21")


def test_the_hooks_default_to_none():
    from aicad.kernel.evaluate import on_feature, on_part

    assert on_feature.get() is None and on_part.get() is None


# --- builds through the worker --------------------------------------------------------------------


def test_ping(client):
    reply = client.ping()
    assert reply["pong"] is True and reply["pid"] == client.pid


@pytest.mark.parametrize("overrides", [None, {"wall": "3mm", "pcb.thickness": "2mm"}])
def test_a_worker_build_equals_the_in_process_build(client, enclosure, overrides):
    local = build_file("parts/enclosure.py", root=enclosure, overrides=overrides, cache=BuildCache(None),
                       level="edit")
    remote = client.build("parts/enclosure.py", overrides=overrides, root=str(enclosure))
    assert remote["result"] == local.to_dict()
    assert remote["text"] == format_result(local, root=enclosure)
    assert remote["cache"]["dir"] == str(enclosure / ".aicad" / "cache")


def test_a_worker_build_of_a_broken_part_equals_the_in_process_build(client, tmp_path):
    root = Path(shutil.copytree(FIXTURES / "errors", tmp_path / "errors"))
    local = build_file("parts/two.py", root=root, cache=BuildCache(None))
    remote = client.build("parts/two.py", root=str(root))
    assert remote["result"] == local.to_dict() and not remote["result"]["ok"]
    assert remote["text"] == format_result(local, root=root)


def test_the_worker_keeps_its_cache_between_requests(client, enclosure):
    first = client.build("parts/enclosure.py", root=str(enclosure))
    second = client.build("parts/enclosure.py", root=str(enclosure))
    assert first["result"]["cache"]["misses"] == ["enclosure", "enclosure.lid", "enclosure.pcb"]
    assert second["result"]["cache"] == {"hits": ["enclosure", "enclosure.lid", "enclosure.pcb"], "misses": []}
    assert list((enclosure / ".aicad" / "cache").glob("*.aicb"))
    assert second["cache"]["entries"] >= 3 and second["cache"]["memory_bytes"] > 0


def test_a_relative_target_without_a_root_resolves_against_the_working_directory(client, enclosure):
    target = str(enclosure / "parts" / "enclosure.py")
    reply = client.build(target)
    assert reply["result"]["ok"], reply["text"]
    assert reply["cache"]["dir"] == str(enclosure / ".aicad" / "cache")


def test_user_prints_never_corrupt_the_protocol(client, worker_project):
    reply = client.build("parts/noisy.py", root=str(worker_project))
    assert reply["result"]["ok"], reply["text"]
    assert reply["text"].startswith("ok")
    assert client.ping()["pong"] is True  # still in step


def test_progress_lines_come_before_the_result(worker_project, enclosure):
    """Raw protocol: one progress line per feature, then the result."""
    request = {"id": 7, "action": "build", "target": "parts/enclosure.py", "overrides": {}, "root": str(enclosure)}
    proc = subprocess.run(
        [sys.executable, "-m", "aicad.worker"], input=json.dumps(request) + "\n", capture_output=True, text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    lines = [json.loads(line) for line in proc.stdout.splitlines()]
    assert lines[0]["ready"] is True
    progress = [m["progress"] for m in lines if "progress" in m]
    assert all(m["id"] == 7 for m in lines[1:])
    features = [p for p in progress if "feature" in p]
    assert [p["feature"] for p in features] == [
        "enclosure.floor", "enclosure.holes", "enclosure.lid.plate", "enclosure.pcb.board",
    ]
    assert features[1]["source"].endswith("parts/enclosure.py:22")
    assert progress[0]["part"] == "enclosure" and "feature" not in progress[0]
    assert "result" in lines[-1] and lines[-1]["result"]["ok"]


def test_a_bad_request_is_answered_and_the_worker_carries_on():
    requests = ["not json", json.dumps({"id": 1, "action": "fly"}), json.dumps({"id": 2, "action": "ping"})]
    proc = subprocess.run(
        [sys.executable, "-m", "aicad.worker"], input="\n".join(requests) + "\n", capture_output=True, text=True,
        timeout=300,
    )
    lines = [json.loads(line) for line in proc.stdout.splitlines()]
    assert lines[1]["id"] is None and lines[1]["error"]["code"] == "worker-error"
    assert lines[1]["error"]["message"].startswith("a request must be JSON")
    assert lines[2]["id"] == 1 and "unknown action" in lines[2]["error"]["message"]
    assert lines[3] == {"schema": 1, "id": 2, "pong": True, "pid": lines[0]["pid"]}


# --- timeouts and crashes -------------------------------------------------------------------------


def test_a_timeout_kills_the_worker_and_the_next_request_succeeds(worker_project, enclosure):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=2) as client:
        client.ping()  # started (startup is not timed)
        first_pid = client.pid
        reply = client.build("parts/sleepy.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert not reply["result"]["ok"]
        assert d["code"] == "kernel-timeout" and d["level"] == "error"
        assert d["path"] == "sleepy"  # the part whose build() was running
        assert d["source"] == f"{worker_project / 'parts' / 'sleepy.py'}:7"
        assert d["message"] == (
            "the build timed out after 2s while running build() of sleepy; the worker was stopped and restarted. "
            "Look for a loop or a slow call there, or use a longer timeout: AICAD_TIMEOUT=600 in the MCP server's "
            "environment, then restart it (seconds; 0 for no limit; the CLI takes --timeout 600)."
        )
        assert reply["text"].splitlines()[1].startswith("parts/sleepy.py:7  sleepy  error  kernel-timeout")
        client.timeout = 300
        again = client.build("parts/enclosure.py", root=str(enclosure))
        assert again["result"]["ok"], again["text"]
        assert client.pid != first_pid


def test_close_stops_the_worker():
    from aicad.client import WorkerClient

    client = WorkerClient()
    client.ping()
    proc = client._proc
    client.close()
    assert proc.poll() is not None
    client.close()  # idempotent


# Any fatal signal: SIGSEGV on macOS, but other systems may abort instead,
# and `signal_name` falls back to `signal N` for one Python has no name for.
FATAL_SIGNAL = re.compile(r"\((SIG[A-Z0-9]+|signal \d+)\)")


@pytest.mark.parametrize("returncode, name", [(-11, "SIGSEGV"), (-6, "SIGABRT"), (-9, "SIGKILL"), (-200, "signal 200")])
def test_any_negative_return_code_is_named_as_a_fatal_signal(returncode, name):
    from aicad.client import signal_name

    assert signal_name(returncode) == name
    assert FATAL_SIGNAL.search(f"crashed ({signal_name(returncode)}); restarted")


def test_signal_name_of_an_ordinary_exit():
    from aicad.client import signal_name

    assert signal_name(3) == "exit code 3"
    assert not FATAL_SIGNAL.search(f"({signal_name(3)})")


def test_a_worker_killed_mid_build_is_a_kernel_crash_with_its_signal(worker_project, enclosure):
    """The crash path without crashing OpenCascade (no crash dialog): the
    worker is killed from outside while it sleeps in `build()`."""
    from aicad.client import WorkerClient

    with WorkerClient(timeout=120) as client:
        client.ping()
        pid = client.pid
        killer = threading.Timer(2.0, os.kill, (pid, signal.SIGKILL))
        killer.start()
        try:
            reply = client.build("parts/sleepy.py", root=str(worker_project))
        finally:
            killer.cancel()
        [d] = reply["result"]["diagnostics"]
        assert d["code"] == "kernel-crash" and d["level"] == "error"
        assert FATAL_SIGNAL.search(d["message"]), d["message"]
        again = client.build("parts/enclosure.py", root=str(enclosure))
        assert again["result"]["ok"], again["text"]
        assert client.pid != pid


@pytest.mark.crash
def test_an_occt_segfault_is_a_kernel_crash_naming_the_feature(worker_project, enclosure):
    from aicad.client import WorkerClient

    with WorkerClient() as client:
        reply = client.build("parts/crash.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert not reply["result"]["ok"]
        assert d["code"] == "kernel-crash" and d["level"] == "error"
        assert d["path"] == "thin_shell_fillet.round"
        assert d["source"] == f"{worker_project / 'parts' / 'crash.py'}:15"
        assert FATAL_SIGNAL.search(d["message"]), d["message"]
        assert FATAL_SIGNAL.sub("(SIG)", d["message"]) == (
            "OpenCascade crashed while evaluating thin_shell_fillet.round (SIG); the worker was restarted. "
            "Try different dimensions for this feature."
        )
        assert reply["text"].splitlines()[1].startswith("parts/crash.py:15  thin_shell_fillet.round  error")
        again = client.build("parts/enclosure.py", root=str(enclosure))
        assert again["result"]["ok"], again["text"]


# --- user code that exits the process -------------------------------------------------------------

QUITTER = "parts/quitter.py"


def _line(root: Path, file: str, text: str) -> str:
    path = root / file
    number = next(i for i, line in enumerate(path.read_text().splitlines(), 1) if text in line)
    return f"{path}:{number}"


def test_sys_exit_in_build_is_a_user_code_error(worker_project):
    result = build_file(f"{QUITTER}:Quitter", root=worker_project)
    [d] = result.diagnostics
    assert (d.code, d.path) == ("user-code-error", "quitter")
    assert d.message == "SystemExit(3): build() must not exit the process"
    assert d.source == _line(worker_project, QUITTER, "sys.exit(3)")


def test_sys_exit_in_checks_fails_the_checks(worker_project):
    result = build_file(f"{QUITTER}:CheckQuitter", root=worker_project)
    assert result.diagnostics == []
    [check] = result.checks
    assert (check.name, check.code, check.passed) == ("checks", "user-code-error", False)
    assert check.message == "SystemExit('bye'): checks() must not exit the process"
    assert check.source == _line(worker_project, QUITTER, 'sys.exit("bye")')


def test_sys_exit_while_importing_a_part_file_is_a_user_code_error(worker_project):
    result = build_file("parts/exits_on_import.py", root=worker_project)
    [d] = result.diagnostics
    assert (d.code, d.path) == ("user-code-error", "parts/exits_on_import.py")
    assert d.message == "SystemExit(4): a part file must not exit the process"
    assert d.source == _line(worker_project, "parts/exits_on_import.py", "sys.exit(4)")


def test_keyboard_interrupt_still_propagates(worker_project):
    with pytest.raises(KeyboardInterrupt):
        build_file(f"{QUITTER}:Interrupted", root=worker_project)


def test_sys_exit_through_the_worker_is_the_same_user_code_error_without_a_restart(client, worker_project):
    pid = client.ping()["pid"]
    for target in (f"{QUITTER}:Quitter", f"{QUITTER}:CheckQuitter", "parts/exits_on_import.py"):
        local = build_file(target, root=worker_project, level="edit")
        reply = client.build(target, root=str(worker_project))
        codes = [d["code"] for d in reply["result"]["diagnostics"]] + [c["code"] for c in reply["result"]["checks"]]
        assert "kernel-crash" not in codes and "user-code-error" in codes
        assert {k: v for k, v in reply["result"].items() if k != "cache"} == {
            k: v for k, v in local.to_dict().items() if k != "cache"}
        assert client.pid == pid


def test_the_worker_turns_an_escaping_system_exit_into_a_user_code_error(monkeypatch, worker_project):
    """The second guard: even if `build_file` let a SystemExit out, the
    worker answers with a result and does not exit."""
    import io

    import aicad.project
    from aicad.worker import Worker

    def exits(*args, **kwargs):
        sys.exit(5)

    monkeypatch.setattr(aicad.project, "build_file", exits)
    out = io.StringIO()
    Worker(out).build(9, {"target": QUITTER, "root": str(worker_project)})
    reply = json.loads(out.getvalue().splitlines()[-1])
    [d] = reply["result"]["diagnostics"]
    assert reply["id"] == 9 and not reply["result"]["ok"]
    assert (d["code"], d["path"]) == ("user-code-error", QUITTER)
    assert d["message"] == "SystemExit(5): build() must not exit the process"


# --- stages: what the worker was doing when it died (m1c final review, item 4) -----------------------


def test_progress_names_the_stage(enclosure):
    """Raw protocol: record, evaluate (per part and per feature), lint, and
    checks (per part, declared then measured), each with the part."""
    request = {"id": 3, "action": "build", "target": "parts/enclosure.py", "root": str(enclosure)}
    proc = subprocess.run(
        [sys.executable, "-m", "aicad.worker"], input=json.dumps(request) + "\n", capture_output=True, text=True,
        timeout=300,
    )
    progress = [json.loads(line)["progress"] for line in proc.stdout.splitlines() if '"progress"' in line]
    assert {p["stage"] for p in progress} == {"record", "evaluate", "lint", "checks"}
    assert progress[0] == {"stage": "record", "part": "enclosure", "source": progress[0]["source"]}
    assert progress[0]["source"].endswith("parts/enclosure.py:16")
    floor = next(p for p in progress if p.get("feature") == "enclosure.floor")
    assert floor["stage"] == "evaluate" and floor["part"] == "enclosure"
    assert [p["part"] for p in progress if p["stage"] == "lint"] == ["enclosure"]
    parts = ["enclosure", "enclosure.lid", "enclosure.pcb"]  # each as it declares its checks, then as they are measured
    assert [p["part"] for p in progress if p["stage"] == "checks"] == parts + parts


def test_os_exit_in_build_is_a_worker_exit_not_a_kernel_crash(worker_project, enclosure):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=120) as client:
        reply = client.build("parts/exits_hard.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert (d["code"], d["level"], d["path"]) == ("worker-exit", "error", "exits_hard")
        assert d["message"] == (
            "the build worker exited (exit code 3) while running build() of exits_hard; "
            "this usually means os._exit() or a native library abort in user code"
        )
        assert client.build("parts/enclosure.py", root=str(enclosure))["result"]["ok"]


def test_a_hang_in_checks_is_a_timeout_naming_checks(worker_project):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=2) as client:
        client.ping()
        reply = client.build("parts/slow_checks.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert (d["code"], d["path"]) == ("kernel-timeout", "slow_checks")
        assert d["message"].startswith("the build timed out after 2s while running checks() of slow_checks; ")
        assert "dimensions" not in d["message"]


def _gone(pid: int, within: float = 10) -> bool:
    """Whether process `pid` has gone (or is a zombie), waiting up to `within` seconds."""
    import time

    deadline = time.monotonic() + within
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout
        if state.strip().startswith("Z"):
            return True
        if time.monotonic() > deadline:
            return False
        threading.Event().wait(0.1)


def test_a_timeout_kills_the_worker_and_every_process_it_started(worker_project):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=3) as client:
        client.ping()
        worker = client.pid
        reply = client.build("parts/spawns_and_hangs.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert (d["code"], d["path"]) == ("kernel-timeout", "spawns_and_hangs")
        assert d["message"].startswith("the build timed out after 3s while running build() of spawns_and_hangs; ")
        child = int((worker_project / "child.pid").read_text())
        assert _gone(worker) and _gone(child)


def test_a_worker_left_running_a_request_ends_itself_at_the_requests_timeout(worker_project):
    """The worker's own watchdog, for a client killed mid-request: nothing
    kills this worker, and its build spins in C holding the GIL, as
    OpenCascade can. It dumps its stack and exits with status 1."""
    from aicad.client import kill_tree

    proc = subprocess.Popen([sys.executable, "-m", "aicad.worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        assert json.loads(proc.stdout.readline())["ready"] is True
        bad = {"id": 1, "action": "ping", "timeout": "soon"}
        proc.stdin.write(json.dumps(bad) + "\n")
        proc.stdin.flush()
        error = json.loads(proc.stdout.readline())["error"]
        assert error["message"] == "timeout must be a positive number of seconds or null"
        spin = {"id": 2, "action": "build", "target": "parts/spins.py", "root": str(worker_project), "timeout": 2}
        proc.stdin.write(json.dumps(spin) + "\n")
        proc.stdin.flush()
        assert proc.wait(timeout=60) == 1
        stderr = proc.stderr.read()
        assert "Timeout (0:00:02)!" in stderr and "spins.py" in stderr
    finally:
        kill_tree(proc)
        proc.wait()


def test_a_worker_ended_by_its_watchdog_under_a_stalled_client_is_a_timeout_not_a_worker_exit(
    worker_project, monkeypatch
):
    """A client stalled past timeout + grace (Ctrl-Z) wakes to the worker's
    EOF: the watchdog ended an OCCT-style hang, so it is `kernel-timeout`,
    not a `worker-exit` blaming user code."""
    import aicad.client as client_module
    from aicad.client import WorkerClient

    monkeypatch.setattr(client_module, "WATCHDOG_GRACE", 1.0)
    with WorkerClient(timeout=2) as client:
        client.ping()
        proc, real = client._proc, client._lines

        class Stalled:
            """The client reads nothing until the worker is already gone."""

            def get(self, timeout=None):
                proc.wait(timeout=60)
                line = real.get()
                while line is not None and not real.empty():  # to the EOF, past any progress
                    line = real.get()
                return line

        client._lines = Stalled()
        reply = client.call("build", target="parts/spins.py", root=str(worker_project))
        [d] = reply["result"]["diagnostics"]
        assert (d["code"], d["path"]) == ("kernel-timeout", "parts/spins.py")
        assert proc.returncode == 1


def test_the_client_sets_the_requests_timeout():
    from aicad.client import WorkerClient, WorkerError

    with pytest.raises(WorkerError, match="'timeout' is not a param: the client sets the request's timeout"):
        WorkerClient().call("ping", timeout=5)


def _failure(**kwargs):
    from aicad.client import failure_diagnostic

    return failure_diagnostic(**kwargs)


EVALUATING = {"stage": "evaluate", "part": "box", "feature": "box.round", "source": "parts/box.py:9"}


def test_a_signal_while_evaluating_keeps_the_kernel_crash_wording():
    d = _failure(progress=EVALUATING, target="parts/box.py", returncode=-11)
    assert (d.code, d.path, d.source) == ("kernel-crash", "box.round", "parts/box.py:9")
    assert d.message == (
        "OpenCascade crashed while evaluating box.round (SIGSEGV); the worker was restarted. "
        "Try different dimensions for this feature."
    )
    # progress from before stages were reported reads the same
    old = _failure(progress={"feature": "box.round", "source": "parts/box.py:9"}, target="t.py", returncode=-11)
    assert old.message == d.message


@pytest.mark.parametrize("stage, part, activity", [
    ("record", "box", "running build() of box"),
    ("lint", "box", "linting box"),
    ("checks", "box.lid", "running checks() of box.lid"),
    ("cards", "box.lid", "running the card rules of box.lid"),
    (None, None, "loading parts/box.py"),
])
def test_crash_exit_and_timeout_messages_name_the_stage(stage, part, activity):
    progress = {"stage": stage, "part": part, "source": "parts/box.py:3"} if stage else None
    crash = _failure(progress=progress, target="parts/box.py", returncode=-6)
    assert crash.code == "kernel-crash"
    assert crash.message.startswith(f"the build worker crashed while {activity} (SIGABRT); the worker was restarted.")
    assert "OpenCascade crashed" not in crash.message and "dimensions" not in crash.message
    exited = _failure(progress=progress, target="parts/box.py", returncode=3)
    assert exited.code == "worker-exit"
    assert exited.message == (
        f"the build worker exited (exit code 3) while {activity}; "
        "this usually means os._exit() or a native library abort in user code"
    )
    timeout = _failure(progress=progress, target="parts/box.py", timeout=2.5)
    assert timeout.code == "kernel-timeout"
    assert timeout.message.startswith(f"the build timed out after 2.5s while {activity}; ")
    assert "dimensions" not in timeout.message
    assert crash.path == exited.path == timeout.path == (part or "parts/box.py")


def test_a_timeout_while_evaluating_suggests_other_dimensions():
    d = _failure(progress=EVALUATING, target="parts/box.py", timeout=2)
    assert d.message == (
        "the build timed out after 2s while evaluating box.round; the worker was stopped and restarted. "
        "Try different dimensions for this feature, or a longer timeout: AICAD_TIMEOUT=600 in the MCP server's "
        "environment, then restart it (seconds; 0 for no limit; the CLI takes --timeout 600)."
    )
    longer = _failure(progress=EVALUATING, target="parts/box.py", timeout=900)  # batch 10: twice a longer limit
    assert "AICAD_TIMEOUT=1800 in the MCP server's environment" in longer.message, longer.message


def test_the_mcp_servers_limit_is_aicad_timeout_else_the_clis_default(monkeypatch):
    """Batch 10 (a batch 9 leftover): the MCP server's limit was fixed at the CLI's default; it reads AICAD_TIMEOUT as
    the CLI does (0: no limit), and a value that is no number of seconds stops it at start, naming the variable."""
    pytest.importorskip("mcp")
    from aicad.mcp_server import serve_stdio, server_timeout
    from aicad.supervise import DEFAULT_TIMEOUT, MAX_TIMEOUT

    monkeypatch.delenv("AICAD_TIMEOUT", raising=False)
    assert server_timeout() == DEFAULT_TIMEOUT
    monkeypatch.setenv("AICAD_TIMEOUT", "1200")
    assert server_timeout() == 1200
    monkeypatch.setenv("AICAD_TIMEOUT", "0")
    assert server_timeout() == MAX_TIMEOUT
    monkeypatch.setenv("AICAD_TIMEOUT", "soon")
    assert serve_stdio() == 2


def test_worker_exit_is_stopping():
    from aicad.diagnostics import STOPPING

    assert "worker-exit" in STOPPING


# --- the worker's cache directory and request validation (m1c final review, items 7 and 8) ---------


def _handle(worker, request) -> dict:
    worker.out.seek(0)
    worker.out.truncate()
    worker.handle(request if isinstance(request, str) else json.dumps(request))
    return json.loads(worker.out.getvalue().splitlines()[-1])


@pytest.fixture
def worker():
    import io

    from aicad.worker import Worker

    return Worker(io.StringIO())


LOOSE = "from aicad import Box, Part, mm\n\n\nclass Loose(Part):\n    def build(self):\n" \
        "        self.b = Box(5 * mm, 5 * mm, 5 * mm)\n"


def test_a_target_outside_any_project_uses_a_memory_only_cache(worker, tmp_path):
    from aicad.project import find_root

    loose = tmp_path / "loose"
    loose.mkdir()
    (loose / "loose.py").write_text(LOOSE)
    assert not (find_root(loose) / "project.toml").exists()
    reply = _handle(worker, {"id": 1, "action": "build", "target": str(loose / "loose.py")})
    assert reply["result"]["ok"], reply["text"]
    assert reply["cache"]["dir"] is None
    assert not (loose / ".aicad").exists()
    again = _handle(worker, {"id": 2, "action": "build", "target": str(loose / "loose.py")})
    assert again["result"]["cache"] == {"hits": ["loose"], "misses": []}  # still cached, in memory


def test_a_project_target_still_caches_on_disk(worker, enclosure):
    reply = _handle(worker, {"id": 1, "action": "build", "target": "parts/enclosure.py", "root": str(enclosure)})
    assert reply["cache"]["dir"] == str(enclosure / ".aicad" / "cache")
    assert list((enclosure / ".aicad" / "cache").glob("*.aicb"))


@pytest.mark.parametrize("field, value, message", [
    ("overrides", [1, 2], "overrides must be an object"),
    ("overrides", "wall=3mm", "overrides must be an object"),
    ("target", 3, "build needs a 'target' string"),
    ("root", 5, "root must be a string or null"),
    ("cwd", ["x"], "cwd must be a string or null"),
    ("cwd", "/no/such/dir/aicad", "cwd /no/such/dir/aicad is not a directory"),
    ("debug", "yes", "debug must be true or false"),
])
def test_a_malformed_build_request_is_a_structured_worker_error(worker, enclosure, field, value, message):
    request = {"id": 4, "action": "build", "target": "parts/enclosure.py", "root": str(enclosure), field: value}
    reply = _handle(worker, request)
    assert reply == {"schema": 1, "id": 4,
                     "error": {"type": "WorkerError", "code": "worker-error", "message": message, "traceback": None}}
    assert _handle(worker, {"id": 5, "action": "ping"})["pong"] is True


def test_the_client_raises_a_worker_error_for_a_malformed_request(client):
    from aicad.client import WorkerError

    with pytest.raises(WorkerError, match="overrides must be an object"):
        client._request({"action": "build", "target": "x.py", "overrides": [1]})
    assert client.ping()["pong"] is True


def test_an_unexpected_error_still_carries_its_traceback(worker, monkeypatch):
    import aicad.project

    def broken(*args, **kwargs):
        raise RuntimeError("an aicad bug")

    monkeypatch.setattr(aicad.project, "build_file", broken)
    reply = _handle(worker, {"id": 6, "action": "build", "target": "x.py"})
    assert reply["error"]["type"] == "RuntimeError" and "an aicad bug" in reply["error"]["traceback"]


# --- edits between worker requests (m1c final review, item 9) -------------------------------------

EDIT_ASM = """\
from aicad import Box, Part, mm
from parts.a import A
from parts.d import D


class Asm(Part):
    def build(self):
        self.floor = Box(60 * mm, 40 * mm, 3 * mm)
        self.a = A()
        self.d = D()
"""
EDIT_A = """\
from aicad import Box, Part, mm


class A(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 5 * mm)
"""
EDIT_D = """\
import json

from aicad import Box, Part, mm, read_project_file


class D(Part):
    def build(self):
        height = json.loads(read_project_file("data/d.json"))["height_mm"]
        self.post = Box(6 * mm, 6 * mm, height * mm)
"""


def test_edits_between_worker_requests_miss_exactly_the_parts_they_touch(client, tmp_path):
    root = tmp_path / "edits"
    for rel, text in {"parts/asm.py": EDIT_ASM, "parts/a.py": EDIT_A, "parts/d.py": EDIT_D,
                      "data/d.json": '{"height_mm": 6}\n', "project.toml": ""}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)

    def stats() -> tuple[list[str], list[str]]:
        reply = client.build("parts/asm.py", root=str(root))
        assert reply["result"]["ok"], reply["text"]
        cache = reply["result"]["cache"]
        return sorted(cache["hits"]), sorted(cache["misses"])

    assert stats() == ([], ["asm", "asm.a", "asm.d"])
    assert stats() == (["asm", "asm.a", "asm.d"], [])
    (root / "parts" / "a.py").write_text(EDIT_A.replace("5 * mm", "7 * mm"))
    assert stats() == (["asm.d"], ["asm", "asm.a"])
    (root / "data" / "d.json").write_text('{"height_mm": 8}\n')
    assert stats() == (["asm.a"], ["asm", "asm.d"])
    (root / "parts" / "a.py").write_text(EDIT_A)
    (root / "data" / "d.json").write_text('{"height_mm": 6}\n')
    assert stats() == (["asm", "asm.a", "asm.d"], [])  # the first build's entries


def test_a_materials_only_change_keeps_the_cache_and_changes_the_mass(client, tmp_path):
    root = tmp_path / "kit"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "kit.py").write_text(
        "from aicad import Box, Part, mm\n\n\n"
        "class Kit(Part):\n"
        "    def build(self):\n"
        "        self.sheet = Box(10 * mm, 10 * mm, 10 * mm)\n"
    )
    toml = root / "project.toml"

    def mass(density: str) -> tuple[dict, float]:
        toml.write_text(f'[project]\nmaterial = "x"\n\n[materials.x]\ndensity = "{density}"\n')
        built = client.build("parts/kit.py", root=str(root))
        measured = client.measure("parts/kit.py", "mass(kit)", root=str(root))
        return built["result"]["cache"], measured["action"]["value"]["value"]

    first_cache, first = mass("2g/cm3")
    second_cache, second = mass("3g/cm3")
    assert first_cache["misses"] == ["kit"]
    assert second_cache == {"hits": ["kit"], "misses": []}  # the part key does not hold materials
    assert (first, second) == (pytest.approx(2.0), pytest.approx(3.0))  # but the mass is not stale


# On macOS a process killed by a fatal signal gets a crash report and the
# "report a problem" dialog; the worker exits with the signal number instead.
macos = pytest.mark.skipif(sys.platform != "darwin", reason="the quiet exit is macOS only")


@macos
def test_a_fatal_signal_in_the_worker_exits_quietly_with_its_number():
    code = ("from aicad.worker import quiet_fatal_signals; quiet_fatal_signals(); "
            "import ctypes; ctypes.string_at(0)")  # reads address 0: SIGSEGV
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=60)
    assert proc.returncode == signal.SIGSEGV, proc.stderr


@macos
def test_a_quiet_exit_code_reads_as_its_signal():
    from aicad.client import worker_returncode

    assert worker_returncode(int(signal.SIGSEGV)) == -signal.SIGSEGV
    assert worker_returncode(int(signal.SIGBUS)) == -signal.SIGBUS
    assert worker_returncode(3) == 3 and worker_returncode(0) == 0 and worker_returncode(None) is None
    assert worker_returncode(-signal.SIGKILL) == -signal.SIGKILL


def test_sys_exit_outside_a_build_is_answered_and_the_worker_carries_on(monkeypatch):
    """#114: an action that builds nothing itself (`test`, `compare`) may still run user code."""
    import io

    from aicad.actions import ACTIONS, ActionSpec
    from aicad.worker import Worker

    def leave(params, cache):
        raise SystemExit(9)

    monkeypatch.setitem(ACTIONS, "leave", ActionSpec(leave, {}, needs_build=False))
    worker = Worker(io.StringIO())
    worker.handle(json.dumps({"id": 1, "action": "leave"}))
    worker.handle(json.dumps({"id": 2, "action": "ping"}))
    error, pong = [json.loads(line) for line in worker.out.getvalue().splitlines()]
    assert error["id"] == 1 and "SystemExit(9)" in error["error"]["message"] and pong["pong"]


@pytest.mark.parametrize("stage, kept", [("lint", "checks"), ("run_checks", "lints"), ("run_follows", "checks")])
def test_sys_exit_in_any_stage_of_the_verdicts_is_a_user_code_error(monkeypatch, stage, kept):
    from aicad import Box, Part, _build, build, mm

    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def leave(*args, **kwargs):
        raise SystemExit(7)

    monkeypatch.setattr(_build, stage, leave)
    result = build(Plain())
    assert not result.ok and result.built is not None
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "user-code-error" and error.message.startswith("SystemExit(7): ")


@pytest.mark.parametrize("fault", [RuntimeError("no params"), SystemExit(3)])
def test_a_part_that_cannot_be_copied_for_a_second_build_is_a_diagnostic(fault):
    from aicad import Box, Part, build, mm
    from aicad.project import Overrides

    armed = []

    class Once(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def params(self):
            if armed:
                raise fault
            return super().params()

    part = Once()
    part.record()
    armed.append(True)
    result = build(part, overrides=Overrides({}, "once"))
    assert not result.ok and result.built is None
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["user-code-error"]
