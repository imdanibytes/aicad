"""Parallel part bodies (`aicad.kernel.part_pool`): a cold build whose part bodies are spread over part workers gives
the results a serial build gives, check for check and hit for miss, whatever the partition and whether or not a worker
fails; the bodies it built are the cache's, so the next build hits every one.

The machine is `tests/test_check_cache.py`'s, on disk with a disk cache, as `aicad build` builds it. The suite runs
serially (`tests/conftest.py`); these tests ask for workers, and a minimum of 0s so the small machine's bodies
spread."""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.cache import BuildCache
from aicad.kernel import check_pool, part_pool
from aicad.project import build_file, recorded
from tests.test_check_cache import EDITS, START, _budget, _results, _write


def _build(root: Path, cache=None):
    return build_file("parts/machine.py", root=root, cache=cache, spread=True)  # as the CLI builds


def _outcome(result) -> tuple:
    """What a reply compares: every check's fields, and the build cache's hits and misses."""
    return _results(result), sorted(result.cache["hits"]), sorted(result.cache["misses"])


def _serial(root: Path) -> tuple:
    """The machine built serially, cold, into a cache of its own."""
    old = os.environ.get(check_pool.ENV)
    os.environ[check_pool.ENV] = "1"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            return _outcome(_build(root, BuildCache(Path(tmp) / "cache")))
    finally:
        if old is None:
            del os.environ[check_pool.ENV]
        else:
            os.environ[check_pool.ENV] = old


@pytest.fixture
def machine(tmp_path):
    root = tmp_path / "machine"
    _write(root, START)
    return root


@pytest.fixture
def spread(monkeypatch):
    """Workers on (three processes, no minimum: the checks stay serial), and the fetches a build made."""
    monkeypatch.setenv(check_pool.ENV, "3")
    monkeypatch.setenv(part_pool.MIN_ENV, "0")
    monkeypatch.setattr(part_pool, "plan", lambda costs, processes: check_pool.plan(costs, processes, startup=0.0))
    fetches = []
    real = part_pool.Fetch.finish

    def finish(self):
        fetches.append(self)
        real(self)

    monkeypatch.setattr(part_pool.Fetch, "finish", finish)
    return fetches


def test_a_spread_build_gives_the_serial_results(machine, spread):
    got = _build(machine, BuildCache.for_root(machine))
    assert got.ok, str(got)
    assert spread and spread[0].owner and all(d.ok for d in spread[0].done.values())  # the workers built theirs
    assert _outcome(got) == _serial(machine)


def test_the_next_build_hits_every_body_and_spawns_none(machine, spread, monkeypatch):
    _build(machine, BuildCache.for_root(machine))
    monkeypatch.setattr(part_pool, "Fetch", None)  # any use would raise
    again = _build(machine, BuildCache.for_root(machine))
    assert again.ok and not again.cache["misses"]


def test_a_spread_build_records_each_bodys_time(machine, spread):
    got = _build(machine, BuildCache.for_root(machine))
    times = json.loads((machine / ".aicad" / part_pool.TIMES).read_text())
    assert set(spread[0].took()) <= set(times) and all(v >= 0 for v in times.values())
    assert set(times) <= set(got.cache["misses"])


def test_a_failed_worker_leaves_its_share_to_the_parent(machine, spread, monkeypatch):
    failing = machine / "failing"  # every worker takes its share (or the parent could not hand it one), then fails
    failing.write_text(f"#!/bin/sh\nexec '{sys.executable}' -c 'import pickle, sys; pickle.load(sys.stdin.buffer); sys.exit(1)'\n")
    failing.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(failing))
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and spread[0].owner and not spread[0].done
    assert _outcome(got) == _serial(machine)


def test_a_worker_given_another_key_leaves_it_to_the_parent(machine, spread, monkeypatch):
    """A body keyed otherwise in the worker's tree than in the parent's (a source saved between the two loads): the
    worker leaves it, and the parent builds it."""
    missing = part_pool.missing
    monkeypatch.setattr(part_pool, "missing", lambda root_part, cache: [
        (part, "0" * 64) for part, _ in missing(root_part, cache)])
    got = _build(machine, BuildCache.for_root(machine))
    assert spread and not any(d.ok for d in spread[0].done.values())
    assert _outcome(got) == _serial(machine)


def test_the_bodies_missing_are_one_per_key_and_none_once_cached(machine):
    cache = BuildCache.for_root(machine)
    with recorded("parts/machine.py", root=machine) as part:
        todo = part_pool.missing(part, cache)
        keys = [key for _, key in todo]
        assert keys and len(keys) == len(set(keys))
    _build(machine, cache)
    with recorded("parts/machine.py", root=machine) as part:
        assert part_pool.missing(part, BuildCache.for_root(machine)) == []


def test_one_worker_wanted_never_spawns(machine, monkeypatch):
    monkeypatch.setenv(check_pool.ENV, "1")
    monkeypatch.setenv(part_pool.MIN_ENV, "0")
    monkeypatch.setattr(part_pool, "Fetch", None)
    assert _build(machine, BuildCache.for_root(machine)).ok


def test_without_a_disk_cache_the_bodies_stay_serial(machine, spread, monkeypatch):
    monkeypatch.setattr(part_pool, "Fetch", None)
    assert _build(machine, BuildCache(None)).ok and _build(machine).ok


def test_a_build_under_the_minimum_stays_serial(machine, spread, monkeypatch):
    monkeypatch.setenv(part_pool.MIN_ENV, "1e9")
    monkeypatch.setattr(part_pool, "Fetch", None)
    got = _build(machine, BuildCache.for_root(machine))
    assert got.ok and _outcome(got) == _serial(machine)


def test_an_estimate_is_the_last_measured_time_else_the_features_default():
    class Feature:
        pass

    class Grow:
        pass

    class Part:
        path = "m.a"
        features = [Feature(), Grow()]

    assert part_pool.estimate(Part(), {"m.a": 2.5}) == 2.5
    assert part_pool.estimate(Part(), {}) == part_pool.DEFAULTS["Grow"]
    Part.features = [Feature()]
    assert part_pool.estimate(Part(), {"m.a": "x"}) == part_pool.DEFAULT


# --- the property ----------------------------------------------------------------------------------------------------


@settings(max_examples=_budget(4), deadline=None)
@given(edits=st.lists(EDITS, max_size=2), data=st.data())
def test_any_partition_gives_the_serial_results(edits, data):
    """The machine, edited at random, its bodies spread by a random partition over up to four processes: the results
    are the serial build's, check for check and hit for miss, and every body sent to a worker is in the cache."""
    old = {k: os.environ.get(k) for k in (check_pool.ENV, part_pool.MIN_ENV)}
    real, finish = part_pool.plan, part_pool.Fetch.finish
    fetches = []

    def kept(self):
        fetches.append(self)
        finish(self)

    def random_plan(costs, processes):
        owner = data.draw(st.lists(st.integers(0, processes - 1), min_size=len(costs), max_size=len(costs)))
        return [[i for i in range(len(costs)) if owner[i] == p] for p in range(processes)]

    try:
        os.environ[check_pool.ENV] = str(data.draw(st.integers(2, 4)))
        os.environ[part_pool.MIN_ENV] = "0"
        part_pool.plan, part_pool.Fetch.finish = random_plan, kept
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "machine"
            state = dict(START)
            state.update(dict(edits))
            _write(root, state)
            cache = BuildCache.for_root(root)
            got = _outcome(_build(root, cache))
            assert got == _serial(root), edits
            assert all(cache.has(key) for fetch in fetches for key in fetch.owner)
    finally:
        part_pool.plan, part_pool.Fetch.finish = real, finish
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
