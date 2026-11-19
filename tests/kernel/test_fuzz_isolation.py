"""The fuzz isolation harness (`tests/kernel/fuzz_isolation.py`): a native
crash in a known crash class is logged and passes; one anywhere else fails
(and Hypothesis shrinks it); an ordinary failure in the worker is re-raised
in the test process, so Hypothesis shrinks it as before.

The functions the worker runs live at module level here, so the worker can
import them by name. Each crash is deliberate: a read of address 0."""
import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.kernel import fuzz_isolation
from tests.kernel.fuzz_isolation import KNOWN_CRASHES, FuzzHang, KnownCrashWarning, NativeCrash, note, run


def _segfault():
    import ctypes

    ctypes._string_at(0, -1)  # the C function: this frame is the innermost


def crash_in(op):
    """A test-only op: note `op`, then crash in it (in our own code, not
    at an OCCT call)."""
    note(op)
    _segfault()


class _CrashingFilletBuilder:
    """Stands in for `BRepFilletAPI_MakeFillet`: its `Build` reads address
    0 from C (a partial of ctypes' C function: no Python frame of its own),
    so the crash stands where OCCT's would, at `ops._shape_or_raise`'s
    `op.Build()` called from `ops.fillet`."""

    def __init__(self, shape):
        pass

    def Add(self, r, edge):  # noqa: N802 - OCCT's name
        pass


def crash_in_fillet_build():
    """A crash at the fillet builder's own call site (`KNOWN_SITES`)."""
    import ctypes
    import functools
    from types import SimpleNamespace

    from aicad.kernel import blend_ops, ops

    _CrashingFilletBuilder.Build = staticmethod(functools.partial(ctypes._string_at, 0, -1))
    blend_ops.BRepFilletAPI_MakeFillet = _CrashingFilletBuilder  # fillet builds in blend_ops
    note("fillet")
    blend_ops.fillet(SimpleNamespace(shape=None), [object()], 1.0, "fillet0")


def add(a, b):
    note("add")
    return a + b


def fails_at_ten(x):
    note("check")
    assert x < 10, f"x = {x} broke the invariant"


def bare_assert(x):
    assert x < 10


def crashes_at_ten(x):
    note("extrude_injected")
    if x >= 10:
        _segfault()


def _spin():
    import re

    re.match(r"(a+)+$", "a" * 60 + "b")  # hours in C, holding the GIL, as OCCT can spin


def hangs_in(op, pids):
    """Note `op`, start a child process, write the worker's and the
    child's pids to `pids`, then spin."""
    import os
    import subprocess
    import sys

    note(op)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    pids.write_text(f"{os.getpid()} {child.pid}")
    _spin()


def hangs_past_its_watchdog(pids):
    """A hang the worker's own watchdog does not end (it is cancelled)."""
    import faulthandler
    import os
    import time

    note("loft")
    faulthandler.cancel_dump_traceback_later()
    pids.write_text(str(os.getpid()))
    time.sleep(60)


def _gone(pid, within=10.0):
    """Whether process `pid` has gone (or is a zombie), waiting up to `within` seconds."""
    import os
    import subprocess
    import time

    deadline = time.monotonic() + within
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        if subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.startswith("Z"):
            return True
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)


@pytest.fixture
def log(tmp_path, monkeypatch):
    path = tmp_path / "crashes.jsonl"
    monkeypatch.setattr(fuzz_isolation, "CRASH_LOG", path)
    return path


def test_the_known_crash_classes_are_fillet_shell_and_draft():
    assert set(KNOWN_CRASHES) == {"fillet", "shell", "draft"}


def test_a_result_comes_back_from_the_worker(log):
    assert run(add, 2, 3, isolate=True) == 5
    assert not log.exists()


def test_a_known_crash_is_logged_and_passes_and_the_worker_restarts(log):
    with pytest.warns(KnownCrashWarning, match=r"SIG(SEGV|BUS) in op 'fillet' at op_guards\.py:\d+ in _shape_or_raise"):
        assert run(crash_in_fillet_build, isolate=True) is None
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert entry["op"] == "fillet" and entry["known"] is True
    assert entry["signal"] in ("SIGSEGV", "SIGBUS")
    assert entry["call"] == "tests.kernel.test_fuzz_isolation:crash_in_fillet_build"
    assert entry["args"] == repr(())
    assert entry["at"].startswith("op_guards.py:") and entry["at"].endswith(" in _shape_or_raise")
    assert run(add, 1, 1, isolate=True) == 2  # a fresh worker


@pytest.mark.parametrize("op", ["fillet", "shell", "draft"])
def test_a_crash_in_a_known_op_but_not_at_its_occt_call_fails(log, op):
    """The last note alone does not make a crash known: one in our own
    code while `op` runs (a query of ours on its result) is a finding."""
    with pytest.raises(NativeCrash, match=rf"in op '{op}' at test_fuzz_isolation\.py:\d+ in _segfault: not at a "
                                          rf"known OCCT call of {op}"):
        run(crash_in, op, isolate=True)
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert entry["known"] is False


def test_known_sites_match_only_the_builder_calls():
    from tests.kernel.fuzz_isolation import known_site
    import aicad.kernel.faceops as faceops
    import aicad.kernel.blend_ops as blends  # fillet, chamfer and shell
    import aicad.kernel.op_guards as guards  # _shape_or_raise

    def line_of(module, text, after=0):
        lines = open(module.__file__).read().splitlines()
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    draft_build = line_of(faceops, "        op.Build()", after=line_of(faceops, "def draft("))
    assert known_site("draft", [(faceops.__file__, draft_build, "draft")])
    assert not known_site("draft", [(faceops.__file__, draft_build + 1, "draft")])  # our own query after it
    assert not known_site("fillet", [(faceops.__file__, draft_build, "draft")])
    thick = line_of(blends, "op.MakeThickSolidByJoin(")
    assert known_site("shell", [(blends.__file__, thick, "shell")])
    assert not known_site("shell", [(blends.__file__, thick + 1, "shell")])
    build = line_of(guards, "            op.Build()", after=line_of(guards, "def _shape_or_raise("))
    call = line_of(blends, "shape = _shape_or_raise(op, feature, head)", after=line_of(blends, "def fillet("))
    assert known_site("fillet", [(guards.__file__, build, "_shape_or_raise"), (blends.__file__, call, "fillet")])
    chamfer = line_of(blends, "shape = _shape_or_raise(op, feature, head)", after=line_of(blends, "def chamfer("))
    assert not known_site("fillet", [(guards.__file__, build, "_shape_or_raise"),
                                     (blends.__file__, chamfer, "chamfer")])
    assert not known_site("fillet", [])


def test_a_crash_in_an_op_not_known_to_crash_fails(log):
    with pytest.raises(NativeCrash, match=r"SIG(SEGV|BUS) in op 'extrude_injected'"):
        run(crash_in, "extrude_injected", isolate=True)
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert entry["known"] is False


def test_an_assertion_in_the_worker_is_raised_here(log):
    with pytest.raises(AssertionError, match="x = 12 broke the invariant"):
        run(fails_at_ten, 12, isolate=True)


def test_asserts_in_test_modules_are_rewritten_in_the_worker_too(log):
    with pytest.raises(AssertionError, match=r"assert 12 < 10"):
        run(bare_assert, 12, isolate=True)


def test_an_injected_invariant_failure_still_shrinks(log):
    seen = []

    @settings(max_examples=100, derandomize=True, database=None)
    @given(st.integers(0, 1000))
    def prop(x):
        seen.append(x)
        run(fails_at_ten, x, isolate=True)

    with pytest.raises(AssertionError, match="broke the invariant"):
        prop()
    assert seen[-1] == 10  # the minimal failing example, replayed last


def test_an_injected_crash_in_an_unknown_op_fails_the_test_and_shrinks(log):
    seen = []

    @settings(max_examples=100, derandomize=True, database=None)
    @given(st.integers(0, 1000))
    def prop(x):
        seen.append(x)
        run(crashes_at_ten, x, isolate=True)

    with pytest.raises(NativeCrash, match="extrude_injected"):
        prop()
    assert seen[-1] == 10


def test_a_hang_is_a_failure_of_its_own_never_a_known_crash(log, tmp_path):
    """A call past its timeout, even in a known crash op, spinning in C
    with the GIL held: the worker's watchdog ends it, its child goes with
    it, and the test fails with `FuzzHang` naming where it stood."""
    pids = tmp_path / "pids"
    with pytest.raises(FuzzHang, match=r"^hang: no result within 1\.5s, in op 'shell' at __init__\.py:\d+ "
                                       r"in match; the worker's watchdog ended it, and its process group was killed. "
                                       r"A hang is never a known crash") as caught:
        run(hangs_in, "shell", pids, isolate=True, timeout=1.5)
    assert not isinstance(caught.value, NativeCrash)
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert (entry["hang"], entry["known"], entry["op"]) == (True, False, "shell")
    assert entry["stack"][0].endswith(" in match") and entry["stack"][1].endswith(" in _spin")  # re's, then ours
    worker, child = map(int, pids.read_text().split())
    assert _gone(worker) and _gone(child)
    assert run(add, 1, 1, isolate=True) == 2  # a fresh worker


def test_a_worker_past_its_watchdog_is_killed_here(log, tmp_path, monkeypatch):
    monkeypatch.setattr(fuzz_isolation, "GRACE", 0.5)
    pids = tmp_path / "pids"
    with pytest.raises(FuzzHang, match=r"^hang: no result within 1s, in op 'loft' at no Python stack; the worker did "
                                       r"not answer and was killed, and its process group was killed"):
        run(hangs_past_its_watchdog, pids, isolate=True, timeout=1)
    assert _gone(int(pids.read_text()))
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert (entry["hang"], entry["known"], entry["signal"]) == (True, False, "no reply")


def test_the_default_timeout_is_generous_and_set_by_env():
    assert fuzz_isolation.TIMEOUT == float(__import__("os").environ.get("AICAD_FUZZ_TIMEOUT") or 120)


def test_on_unless_turned_off_by_env(monkeypatch):
    monkeypatch.delenv("AICAD_FUZZ_ISOLATE", raising=False)
    assert fuzz_isolation.enabled()
    monkeypatch.setenv("AICAD_FUZZ_ISOLATE", "1")
    assert fuzz_isolation.enabled()
    monkeypatch.setenv("AICAD_FUZZ_ISOLATE", "0")
    assert not fuzz_isolation.enabled()
    assert run(add, 2, 3) == 5  # in process


def test_note_is_a_no_op_in_process():
    note("fillet", 3)
    assert run(add, 2, 3, isolate=False) == 5
