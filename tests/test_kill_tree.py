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
