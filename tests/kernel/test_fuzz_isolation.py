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
from tests.kernel.fuzz_isolation import KNOWN_CRASHES, KnownCrashWarning, NativeCrash, note, run


def _segfault():
    import ctypes

    ctypes.string_at(0)


def crash_in(op):
    """A test-only op: note `op`, then crash in it."""
    note(op)
    _segfault()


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
    with pytest.warns(KnownCrashWarning, match=r"SIG(SEGV|BUS) in op 'fillet'"):
        assert run(crash_in, "fillet", isolate=True) is None
    [entry] = [json.loads(line) for line in log.read_text().splitlines()]
    assert entry["op"] == "fillet" and entry["known"] is True
    assert entry["signal"] in ("SIGSEGV", "SIGBUS")
    assert entry["call"] == "tests.kernel.test_fuzz_isolation:crash_in"
    assert entry["args"] == repr(("fillet",))
    assert run(add, 1, 1, isolate=True) == 2  # a fresh worker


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
