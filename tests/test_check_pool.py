"""Parallel checks (`aicad.kernel.check_pool`, perf track C): a build's checks spread over check workers give the
results a serial build gives, field by field and in order, whatever the partition and whether or not a worker fails;
the check cache then holds and replays them as after a serial build.

The machine is `tests/test_check_cache.py`'s (two slide axes and a base, a `turns`, a `reach`, walls, pilots), on
disk with a disk cache, as `aicad build` builds it. The suite runs checks serially (`tests/conftest.py`); these
tests ask for workers, and a minimum of 0s so the small machine spreads."""
import json
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.board import WorkBoard, running, words
from aicad.cache import BuildCache
from aicad.kernel import check_pool, workers
from aicad.project import build_file
from tests.test_check_cache import EDITS, START, _budget, _results, _write
from tests.helpers import leave_checks_to_workers


def _build(root: Path, cache=None):
    return build_file("parts/machine.py", root=root, cache=cache, spread=True)  # as the CLI builds


@pytest.fixture
def spread(monkeypatch):
    """Workers on (three processes, no minimum), and the pools a build made, each with what its workers finished,
    what they left and how any failed."""
    monkeypatch.setenv(check_pool.ENV, "3")
    monkeypatch.setenv(check_pool.MIN_ENV, "0")
    leave_checks_to_workers(monkeypatch)
    pools = []
    real = check_pool.Pool.collect

    def collect(self):
        done, left = real(self)
        pools.append((len(done), len(left), self.workers.failed))
        return done, left

    monkeypatch.setattr(check_pool.Pool, "collect", collect)
    return pools


def _serial(root: Path) -> list:
    """The machine's results built serially, with no cache."""
    import os

    old = os.environ.get(check_pool.ENV)
    os.environ[check_pool.ENV] = "1"
    try:
        return _results(_build(root))
    finally:
        if old is None:
            del os.environ[check_pool.ENV]
        else:
            os.environ[check_pool.ENV] = old


# --- the plan --------------------------------------------------------------------------------------------------------


def test_the_plan_puts_the_longest_first_onto_the_least_loaded():
    shares = check_pool.plan([1.0, 30.0, 2.0, 20.0, 3.0], 3, startup=5.0)
    assert shares[0][0] == 1  # the parent, starting at once, takes the longest
    assert shares[1][0] == 3  # the next onto a worker (5s of startup beats the parent's 30s)
    assert sorted(i for s in shares for i in s) == [0, 1, 2, 3, 4]


def test_one_process_takes_every_task_longest_first():
    assert check_pool.plan([1.0, 3.0, 2.0], 1) == [[1, 2, 0]]


@given(costs=st.lists(st.floats(0, 100), max_size=40), processes=st.integers(1, 6),
       startup=st.floats(0, 10))
def test_the_plan_takes_each_task_once_and_balances_within_the_longest(costs, processes, startup):
    """LPT's own bound: no process ends later than the least loaded one did when it took its last task, plus that
    task; so the makespan is within one task of the best spread."""
    shares = check_pool.plan(costs, processes, startup)
    assert len(shares) == processes
    assert sorted(i for s in shares for i in s) == list(range(len(costs)))
    for share in shares:
        assert [costs[i] for i in share] == sorted((costs[i] for i in share), reverse=True)
    ends = [sum(costs[i] for i in s) + (startup if p else 0.0) for p, s in enumerate(shares) if s]
    total = sum(costs) + startup * (processes - 1)
    assert max(ends, default=0.0) <= total / processes + max(costs, default=0.0) + 1e-6


def test_tasks_that_share_a_reading_are_one_unit():
    assert check_pool.units([1.0, 5.0, 2.0, 4.5], [None, None, "chambers", "chambers"]) == [[2, 3], [1], [0]]


def test_each_unit_is_taken_once_and_the_board_says_what_runs(tmp_path):
    """Two processes' views of one board: neither takes what the other has, and from outside it says what each is
    measuring and since when (#259), nothing once all is done."""
    mine, theirs = (WorkBoard(str(tmp_path), [[1], [0, 2]], ["a: x", "b: y", "c: z"]) for _ in range(2))
    first, second = mine.tasks(), theirs.tasks()
    assert next(first) == 1 and next(second) == 0
    assert {label for label, _ in running(str(tmp_path))} == {"a: x", "b: y"}
    assert "b: y (0:0" in words(str(tmp_path))
    assert next(second) == 2 and list(first) == [] and list(second) == []
    assert running(str(tmp_path)) == [] and mine.taken == {1} and theirs.taken == {0, 2}


def test_a_checks_time_is_kept_by_its_parts_name_and_another_targets_is_kept(tmp_path):
    """#263: a sub-assembly's checks timed inside its machine plan its own build too, and a build of one target does
    not drop another's; a check its part no longer declares goes."""
    key = check_pool.time_key
    assert key("fan.head.unit: turns(rotor)") == key("unit: turns(rotor)") == "unit: turns(rotor)"
    check_pool.write_times(tmp_path, {"unit: a": 1.0, "unit: b": 2.0, "stand: a": 3.0}, {"unit: a", "unit: b", "stand: a"})
    check_pool.write_times(tmp_path, {"unit: a": 4.0}, {"unit: a"})
    assert check_pool.read_times(tmp_path) == {"unit: a": 4.0, "stand: a": 3.0}


def test_an_estimate_is_the_last_measured_time_else_the_types_default():
    assert check_pool.estimate("m: turns(car)", "Swept", {"m: turns(car)": 4.5}) == 4.5
    assert check_pool.estimate("m: turns(car)", "Swept", {}) == check_pool.DEFAULTS["Swept"]
    assert check_pool.estimate("m: min_wall", "MinWall", {"m: min_wall": "bad"}) == check_pool.DEFAULT


def test_the_workers_wanted_read_the_setting(monkeypatch):
    monkeypatch.setenv(check_pool.ENV, "1")
    assert check_pool.wanted() == 1
    monkeypatch.setenv(check_pool.ENV, "3")
    assert check_pool.wanted() == 3
    monkeypatch.setenv(check_pool.ENV, "nonsense")
    assert check_pool.wanted() == 1
    monkeypatch.setenv(check_pool.ENV, "auto")
    assert 1 <= check_pool.wanted() <= check_pool.AUTO_MAX


# --- a build ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def machine(tmp_path):
    root = tmp_path / "machine"
    _write(root, START)
    return root


def test_a_spread_build_gives_the_serial_results(machine, spread):
    got = _build(machine, BuildCache.for_root(machine))
    assert got.ok, str(got)
    assert spread and spread[0][0] > 0 and spread[0][1:] == (0, [])  # the workers measured their shares
    assert _results(got) == _serial(machine)


def test_a_spread_build_stores_every_check_and_the_next_replays_them(machine, spread):
    first = _build(machine, BuildCache.for_root(machine))
    measured = set(first.check_cache["misses"])
    assert measured and not first.check_cache["uncached"]
    _write(machine, {**START, "gap": 1})  # one check's argument: the whole verdicts miss, every other check replays
    again = _build(machine, BuildCache.for_root(machine))
    assert set(again.check_cache["misses"]) == {"machine: gap(x.car.top, base.top)"}
    assert set(again.check_cache["hits"]) == measured - {"machine: gap(x.car.top, base.top)"}
    assert _results(again) == _serial(machine)


def test_a_spread_build_records_each_checks_time(machine, spread):
    _build(machine, BuildCache.for_root(machine))
    times = json.loads((machine / ".aicad" / check_pool.TIMES).read_text())
    assert "machine: turns(x.car)" in times and all(v >= 0 for v in times.values())


def test_a_failed_worker_leaves_its_share_to_the_parent(machine, spread, monkeypatch):
    monkeypatch.setattr(sys, "executable", "/bin/false")  # every worker exits at once, having measured nothing
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0][0] == 0 and spread[0][1] > 0
    assert spread[0][2] == ["ended with exit code 1"] * 2
    assert _results(got) == _serial(machine)


def test_a_worker_killed_part_way_loses_only_the_check_it_was_on(machine, spread, monkeypatch, capfd):
    """#38: what it had finished is kept, and the build says how it ended, with its last words."""
    monkeypatch.setenv("DIES", "1")
    _edit(machine, "from aicad import", """import os
import signal
import sys

import aicad.kernel.workers as _w

if os.environ.get("DIES") and os.environ.get(_w.PARENT_ENV):
    _write = _w.Writer.write

    def _once(self, result):
        _write(self, result)
        print("out of memory, say", file=sys.stderr, flush=True)
        os.kill(os.getpid(), signal.SIGKILL)

    _w.Writer.write = _once

from aicad import""")
    got = _build(machine, BuildCache.for_root(machine))
    [(done, _, failed)] = spread
    assert done == 2 and failed == ["ended with SIGKILL:\nout of memory, say"] * 2
    assert "aicad: a check worker ended with SIGKILL:\nout of memory, say\n(the build did that work itself)" in capfd.readouterr().err
    assert _results(got) == _serial(machine)


def test_a_worker_measures_though_the_verdicts_were_stored_meanwhile(machine, spread, monkeypatch):
    """#38: another build of the same tree may store its verdicts before a worker reads them; replaying them, the
    worker measured nothing and failed."""
    from aicad import _build as B

    assert _build(machine, BuildCache.for_root(machine)).ok
    monkeypatch.setattr(B, "_stored_verdicts", lambda cache, key: None)  # the parent alone finds none
    monkeypatch.setattr("aicad.check_cache.CheckStore.load", lambda self, key, label: None)
    spread.clear()
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0][0] > 0 and spread[0][1:] == (0, [])
    assert _results(got) == _serial(machine)


def _edit(root: Path, old: str, new: str) -> None:
    machine = root / "parts" / "machine.py"
    text = machine.read_text()
    assert old in text
    machine.write_text(text.replace(old, new, 1))


def _sent(monkeypatch) -> list:
    """`(label, piece)` of each task the build's pools were given."""
    sent = []
    real = check_pool.Pool.__init__

    def init(self, recipe, tasks, *rest):
        sent.extend((t.label, t.part) for t in tasks)
        real(self, recipe, tasks, *rest)

    monkeypatch.setattr(check_pool.Pool, "__init__", init)
    return sent


def test_a_swept_of_several_slides_spreads_one_task_per_sweep(machine, spread, monkeypatch):
    """Spec §7 (C2): a `turns` over the x and y slides is three sweeps (along x, along y, the rectangle), each a task
    of its own; joined, the check's result is the serial one."""
    _edit(machine, "class Machine(Assembly):", 'class AxisY(Axis):\n    along = "+y"\n\n\nclass Machine(Assembly):')
    _edit(machine, 'along="+x"', "along=self.along")
    _edit(machine, "class Axis(Assembly):\n", 'class Axis(Assembly):\n    along = "+x"\n\n')
    _edit(machine, "self.y = Axis()", "self.y = AxisY()")
    _edit(machine, "        yield reach(", '        yield mech.turns_ok(self, [self.x.travel, self.y.travel], name="both")\n'
                                           "        yield reach(")
    monkeypatch.setattr(check_pool, "SPLIT_MIN", 0.0)
    sent = _sent(monkeypatch)
    got = _build(machine, BuildCache.for_root(machine))
    assert got.ok, str(got)
    assert len({k for label, k in sent if label == "machine: both" and k is not None}) >= 2, sent
    assert _results(got) == _serial(machine)


def test_a_worker_that_declares_otherwise_leaves_its_share_to_the_parent(machine, spread):
    """Spec §2.3: user code that declares differently in a worker (here: reading the worker's environment) gives
    another label at a task's index; the worker measures nothing, and the parent measures its share."""
    _edit(machine, "from aicad import", "import os\n\nfrom aicad import")
    _edit(machine, "        yield no_interference(", f"        if os.environ.get({workers.PARENT_ENV!r}):\n"
                                                    "            yield gap(self.y.car.top, self.base.top)\n"
                                                    "        yield no_interference(")
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0][0] == 0 and spread[0][1] > 0
    assert _results(got) == _serial(machine)


def test_only_and_skip_spread_as_the_parent_declares(machine, spread):
    """The recipe carries `--only`/`--skip`: a worker declares what the parent did."""
    def build(**kw):
        return build_file("parts/machine.py", root=machine, cache=BuildCache.for_root(machine), spread=True, **kw)

    got = build(only=["turns"])
    assert spread and spread[-1][0] > 0 and spread[-1][1:] == (0, [])
    assert {c.name.split("(")[0] for c in got.checks} == {"turns"}
    assert _results(got) == _results(build_file("parts/machine.py", root=machine, only=["turns"]))
    got = build(skip=["turns"])
    assert "turns" not in {c.name.split("(")[0] for c in got.checks}
    assert _results(got) == _results(build_file("parts/machine.py", root=machine, skip=["turns"]))


def test_a_filter_reads_a_default_label_as_the_serial_build_does(machine, spread):
    """A default label names a part below a direct child by its path (`no_interference(x.car, base)`, A1): `--only`
    and `--skip` read it so when the checks spread, as a serial build reads it."""
    def build(**kw):
        return build_file("parts/machine.py", root=machine, cache=BuildCache.for_root(machine), spread=True, **kw)

    got = build(only=["no_interference(x.car"])
    assert [c.name for c in got.checks] == ["no_interference(x.car, base)"]
    got = build(skip=["no_interference(x.car"])
    assert "no_interference(x.car, base)" not in [c.name for c in got.checks]
    assert _results(got) == _results(build_file("parts/machine.py", root=machine, skip=["no_interference(x.car"]))


def test_no_temporary_directory_leaves_every_share_to_the_parent(machine, spread, monkeypatch):
    def refuse(*a, **kw):
        raise OSError("no space")

    monkeypatch.setattr(check_pool.tempfile, "mkdtemp", refuse)
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0][0] == 0 and spread[0][1] > 0
    assert _results(got) == _serial(machine)


def test_a_build_inside_a_checks_run_never_spreads(machine, spread, monkeypatch):
    """A build a check makes (inside another build's checks: a run is current) measures its own checks serially."""
    from aicad.check_run import CheckRun, running

    monkeypatch.setattr(check_pool, "Pool", None)
    with running(CheckRun()):
        assert _build(machine, BuildCache.for_root(machine)).ok


def test_one_worker_wanted_never_spawns(machine, monkeypatch):
    monkeypatch.setenv(check_pool.ENV, "1")
    monkeypatch.setenv(check_pool.MIN_ENV, "0")
    monkeypatch.setattr(check_pool, "Pool", None)  # any use would raise
    assert _build(machine, BuildCache.for_root(machine)).ok


def test_without_a_disk_cache_the_checks_stay_serial(machine, spread, monkeypatch):
    monkeypatch.setattr(check_pool, "Pool", None)
    assert _build(machine, BuildCache(None)).ok and _build(machine).ok


def test_a_build_under_the_minimum_stays_serial(machine, spread, monkeypatch):
    monkeypatch.setenv(check_pool.MIN_ENV, "1e9")
    monkeypatch.setattr(check_pool, "Pool", None)
    got = _build(machine, BuildCache.for_root(machine))
    assert got.ok and _results(got) == _serial(machine)


# --- the property ----------------------------------------------------------------------------------------------------


@settings(max_examples=_budget(4), deadline=None)
@given(edits=st.lists(EDITS, max_size=2), data=st.data())
def test_any_partition_gives_the_serial_results(edits, data):
    """The machine, edited at random (so some checks fail), its checks spread at random over up to four
    processes: the results are the serial build's, field by field."""
    import os

    old = {k: os.environ.get(k) for k in (check_pool.ENV, check_pool.MIN_ENV)}
    take, collect = WorkBoard._take, check_pool.Pool.collect
    whole = []

    def counted(self):
        done, left = collect(self)
        whole.append(len(done) + len(self.board.taken) == len(self.tasks) and not left)
        return done, left

    def some(self, u):  # the parent's own: the workers, other processes, take the rest
        return data.draw(st.booleans()) and take(self, u)

    try:
        os.environ[check_pool.ENV] = str(data.draw(st.integers(2, 4)))
        os.environ[check_pool.MIN_ENV] = "0"
        WorkBoard._take, check_pool.Pool.collect = some, counted
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "machine"
            state = dict(START)
            state.update(dict(edits))
            _write(root, state)
            got = _results(_build(root, BuildCache.for_root(root)))
            assert got == _serial(root), edits
            assert whole and all(whole)  # every task was measured by the one process that took it
    finally:
        WorkBoard._take, check_pool.Pool.collect = take, collect
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


HELD = """from dataclasses import dataclass

from aicad import Box, Part, checks, mm
from aicad.checks import MinWall, declares


@dataclass(frozen=True)
class GradedWall(MinWall):
    levels = ("fast", "heavy")


@declares
def graded(t, *, name=None):
    return GradedWall(t, name=name)


class Machine(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)

    def checks(self):
        yield checks.min_wall(6 * mm)
        for k in range(4):
            yield graded(1 * mm, name=f"w{k}")
"""


def test_a_held_check_is_measured_at_its_lighter_form_by_a_worker_too(tmp_path, spread):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "machine.py").write_text(HELD)
    cache = BuildCache(tmp_path / ".aicad" / "cache")
    result = build_file("parts/machine.py", root=tmp_path, cache=cache, spread=True, level="heavy")
    assert [(c.name, c.status, c.level) for c in result.checks if c.name.startswith("w")] == [
        (f"w{k}", "pass", "fast") for k in range(4)]
    assert {a.name for a in result.above if a.held} == {f"w{k}" for k in range(4)}
    done, left, failed = spread[-1]
    assert done and not left and not failed
