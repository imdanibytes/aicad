"""M2c Task 2: `kill_tree` signals the group before reaping the child."""
import os
import signal
import subprocess
import sys

import pytest

from aicad import client

posix = pytest.mark.skipif(sys.platform == "win32", reason="process groups")


class _Proc:
    pid = 424242
    returncode = None
    stdin = None

    def __init__(self, calls):
        self.calls = calls

    def wait(self, *a, **k):
        self.calls.append(("wait",))

    def kill(self):
        self.calls.append(("kill",))


@posix
def test_the_group_is_killed_before_the_child_is_reaped(monkeypatch):
    calls = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: calls.append(("killpg", pid, sig)))
    client.kill_tree(_Proc(calls))
    assert calls[0] == ("killpg", 424242, signal.SIGKILL)
    assert ("wait",) in calls and calls.index(("wait",)) > 0


@posix
@pytest.mark.parametrize("exc", [ProcessLookupError, PermissionError])
def test_a_gone_or_foreign_group_is_swallowed_and_the_child_is_still_reaped(monkeypatch, exc):
    calls = []

    def killpg(pid, sig):
        calls.append(("killpg", pid, sig))
        raise exc()

    monkeypatch.setattr(os, "killpg", killpg)
    client.kill_tree(_Proc(calls))
    assert ("wait",) in calls


@posix
def test_a_real_child_is_killed_and_reaped():
    proc = subprocess.Popen(["sleep", "60"], start_new_session=True)
    try:
        client.kill_tree(proc)
        assert proc.returncode == -signal.SIGKILL
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


@posix
def test_a_reaped_child_s_pid_is_not_signalled_and_its_stdin_is_closed(monkeypatch):
    """Its number may be another process's by then (#107)."""
    proc = subprocess.Popen(["true"], stdin=subprocess.PIPE, start_new_session=True)
    proc.wait()
    monkeypatch.setattr(os, "killpg", lambda *a: pytest.fail("signalled a reaped pid"))
    client.kill_tree(proc)
    assert proc.stdin.closed


@posix
def test_a_worker_that_ended_by_itself_takes_what_it_started_with_it():
    """The client learns that its worker ended without reaping it, so the group is still the worker's to kill."""
    code = "import subprocess; print(subprocess.Popen(['sleep', '60']).pid, flush=True)"
    proc = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            start_new_session=True)
    proc.stdout.readline()
    worker = client.WorkerClient()
    worker._proc = proc
    try:
        while not client._ended(proc):
            pass
        assert proc.returncode is None and worker.pid is None
        assert worker._stop(kill=False) == 0  # its own exit, not the kill's
        assert proc.stdout.read() == b""  # its end is the last holder's: the sleep it started is gone too
    finally:
        proc.stdout.close()
