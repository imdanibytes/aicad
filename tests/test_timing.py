"""`aicad.timing`: spans add their wall time per name, nested spans count
once in self time, and with timing off nothing is kept."""
import json
import subprocess
import sys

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
