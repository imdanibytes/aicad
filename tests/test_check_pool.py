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

from aicad.cache import BuildCache
from aicad.kernel import check_pool
from aicad.project import build_file
from tests.test_check_cache import EDITS, START, _budget, _results, _write


def _build(root: Path, cache=None):
    return build_file("parts/machine.py", root=root, cache=cache)


@pytest.fixture
def spread(monkeypatch):
    """Workers on (three processes, no minimum), and the pools a build made, each with what its workers finished."""
    monkeypatch.setenv(check_pool.ENV, "3")
    monkeypatch.setenv(check_pool.MIN_ENV, "0")
    monkeypatch.setattr(check_pool, "STARTUP", 0.0)  # the small machine's checks are quicker than a worker's start
    pools = []
    real = check_pool.Pool.collect

    def collect(self):
        done, left = real(self)
        pools.append((len(done), len(left)))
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
    assert spread and spread[0][0] > 0 and spread[0][1] == 0  # the workers measured their shares
    assert _results(got) == _serial(machine)


def test_a_spread_build_stores_every_check_and_the_next_replays_them(machine, spread):
    first = _build(machine, BuildCache.for_root(machine))
    measured = set(first.check_cache["misses"])
    assert measured and not first.check_cache["uncached"]
    _write(machine, {**START, "gap": 1})  # one check's argument: the whole verdicts miss, every other check replays
    again = _build(machine, BuildCache.for_root(machine))
    assert set(again.check_cache["misses"]) == {"machine: gap(car.top, base.top)"}
    assert set(again.check_cache["hits"]) == measured - {"machine: gap(car.top, base.top)"}
    assert _results(again) == _serial(machine)


def test_a_spread_build_records_each_checks_time(machine, spread):
    _build(machine, BuildCache.for_root(machine))
    times = json.loads((machine / ".aicad" / check_pool.TIMES).read_text())
    assert "machine: turns(x.car)" in times and all(v >= 0 for v in times.values())


def test_a_failed_worker_leaves_its_share_to_the_parent(machine, spread, monkeypatch):
    monkeypatch.setattr(sys, "executable", "/bin/false")  # every worker exits at once, having measured nothing
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0][0] == 0 and spread[0][1] > 0
    assert _results(got) == _serial(machine)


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
    """The machine, edited at random (so some checks fail), its checks spread by a random partition over up to four
    processes: the results are the serial build's, field by field."""
    import os

    old = {k: os.environ.get(k) for k in (check_pool.ENV, check_pool.MIN_ENV)}
    real, collect = check_pool.plan, check_pool.Pool.collect
    sent, finished = [], []

    def counted(self):
        done, left = collect(self)
        finished.append(len(done))
        return done, left

    def random_plan(costs, processes, startup=None):
        owner = data.draw(st.lists(st.integers(0, processes - 1), min_size=len(costs), max_size=len(costs)))
        shares = [[i for i in range(len(costs)) if owner[i] == p] for p in range(processes)]
        sent.append(sum(len(s) for s in shares[1:]))
        return shares

    try:
        os.environ[check_pool.ENV] = str(data.draw(st.integers(2, 4)))
        os.environ[check_pool.MIN_ENV] = "0"
        check_pool.plan, check_pool.Pool.collect = random_plan, counted
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "machine"
            state = dict(START)
            state.update(dict(edits))
            _write(root, state)
            got = _results(_build(root, BuildCache.for_root(root)))
            assert got == _serial(root), edits
            assert sum(finished) == sum(sent)  # every task sent to a worker came back from it
    finally:
        check_pool.plan, check_pool.Pool.collect = real, collect
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
