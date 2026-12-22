"""M6c Task 8 (spec 2026-10-24-aicad-m6c-scale-design.md §8): the build cache's and the solve store's size cap, the
LRU collection (`aicad.store_gc`), the hit's mtime touch, the per-build trigger, `[cache] max_size` /
`$AICAD_CACHE_MAX`, and `aicad cache [--gc|--clear]`."""
import json
import os
import time
from pathlib import Path

import pytest

from aicad import store_gc
from aicad.cache import SUFFIX, BuildCache
from aicad.cli import main
from aicad.kernel import solve_store
from aicad.profile import cache_max_size, load_profile
from aicad.settings import ProfileError
from aicad.project import build_file
from aicad.store_gc import (
    LOW_WATER,
    STALE_TMP,
    TOUCH_AFTER,
    SizeError,
    Tracker,
    cap_or_default,
    collect,
    format_size,
    parse_size,
    scan,
    sentinel_of,
)

PART = """
from aicad import Box, Part, mm


class A(Part):
    def build(self):
        self.b = Box(5 * mm, 10 * mm, 10 * mm)
"""


@pytest.fixture(autouse=True)
def _no_env_cap(monkeypatch):
    monkeypatch.delenv(store_gc.ENV, raising=False)


def _entries(directory: Path, sizes: list[int], start: float | None = None) -> list[Path]:
    """Files of `sizes` bytes in `directory`, the first the oldest (a second apart), as cache entries."""
    directory.mkdir(parents=True, exist_ok=True)
    start = time.time() - 10 * len(sizes) - 3600 if start is None else start
    out = []
    for i, size in enumerate(sizes):
        path = directory / f"{i:064x}{SUFFIX}"
        path.write_bytes(b"x" * size)
        os.utime(path, (start + i, start + i))
        out.append(path)
    return out


def _total(directory: Path) -> int:
    return sum(p.stat().st_size for p in directory.glob(f"*{SUFFIX}"))


def _age(path: Path, seconds: float) -> float:
    old = time.time() - seconds
    os.utime(path, (old, old))
    return old


# --- sizes ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, n", [("2GB", 2 * 10**9), ("500MB", 500 * 10**6), ("500 mb", 500 * 10**6),
                                     ("1.5GB", 1_500_000_000), ("1GiB", 2**30), ("10KiB", 10240), ("0", 0),
                                     ("1024", 1024), ("12B", 12), (" 3 TB ", 3 * 10**12), (".5KB", 500), (7, 7)])
def test_sizes_parse(text, n):
    assert parse_size(text) == n


@pytest.mark.parametrize("text", ["", "GB", "-1GB", "2 GBs", "2G", "1e3MB", "two GB", None, 1.5, True, -3, [1]])
def test_bad_sizes_are_refused_with_the_units(text):
    with pytest.raises(SizeError, match="size"):
        parse_size(text)


def test_sizes_print_in_decimal_units():
    assert [format_size(n) for n in (0, 840, 1000, 312_400_000, 2 * 10**9, 1_500_000_000, 12_345_678)] == [
        "0 B", "840 B", "1 KB", "312 MB", "2 GB", "1.5 GB", "12.3 MB"]


# --- the cap --------------------------------------------------------------------------------------------------------

def test_the_cap_is_the_project_s_else_the_default_and_the_environment_wins(tmp_path, monkeypatch):
    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "500MB"\n')
    assert cache_max_size(tmp_path) == 500 * 10**6
    assert BuildCache.for_root(tmp_path).cap == 500 * 10**6
    assert BuildCache(tmp_path / "c").cap == store_gc.DEFAULT_MAX == 2 * 10**9
    monkeypatch.setenv(store_gc.ENV, "1GB")
    assert BuildCache.for_root(tmp_path).cap == 10**9 and solve_store.cap() == 10**9
    monkeypatch.setenv(store_gc.ENV, "lots")  # a bad setting never fails a build: the project's, else the default
    assert BuildCache.for_root(tmp_path).cap == 500 * 10**6 and cap_or_default(None) == store_gc.DEFAULT_MAX
    monkeypatch.setenv(store_gc.ENV, "")  # empty is unset
    assert solve_store.cap() == store_gc.DEFAULT_MAX


def test_a_bad_max_size_is_bad_profile_and_the_cap_does_not_key(tmp_path):
    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "huge"\n')
    with pytest.raises(ProfileError) as err:
        load_profile(tmp_path / "project.toml")
    assert err.value.path == "cache.max_size" and "2GB" in str(err.value)
    assert cache_max_size(tmp_path) is None  # lenient for the cache: the build reports the file
    with pytest.raises(ProfileError):
        cache_max_size(tmp_path, strict=True)
    (tmp_path / "project.toml").write_text('[cache]\nsize = "1GB"\n')
    with pytest.raises(ProfileError, match="max_size"):
        load_profile(tmp_path / "project.toml")
    # the cap decides what is kept, never a result: it is no Profile field, so a changed cap misses nothing
    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "1GB"\n')
    one = load_profile(tmp_path / "project.toml")
    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "3GB"\n')
    assert load_profile(tmp_path / "project.toml") == one


# --- collection -----------------------------------------------------------------------------------------------------

def test_an_over_cap_store_is_collected_to_80_percent_oldest_first(tmp_path):
    directory = tmp_path / "cache"
    paths = _entries(directory, [100] * 20)  # 2,000 bytes
    done = collect([directory], SUFFIX, 1500)
    assert _total(directory) <= 1500 * LOW_WATER == done.bytes == 1200
    assert done.removed == 8 and done.removed_bytes == 800 and done.entries == 12
    assert [p.exists() for p in paths] == [False] * 8 + [True] * 12  # the most recent kept


def test_a_store_under_its_cap_is_left_alone(tmp_path):
    directory = tmp_path / "cache"
    paths = _entries(directory, [100] * 10)
    done = collect([directory], SUFFIX, 1000)  # at the cap is not over it
    assert done.removed == 0 and all(p.exists() for p in paths)


def test_the_entry_just_stored_is_never_deleted(tmp_path):
    directory = tmp_path / "cache"
    paths = _entries(directory, [100] * 10)
    done = collect([directory], SUFFIX, 300, keep=[paths[0]])  # the oldest mtime, but just stored
    assert paths[0].exists() and done.bytes == 200 and sum(p.exists() for p in paths) == 2
    big = _entries(tmp_path / "big", [5000])  # one entry over the cap alone stays
    assert collect([tmp_path / "big"], SUFFIX, 1000, keep=big).removed == 0 and big[0].exists()


def test_a_file_another_process_deleted_is_skipped(tmp_path):
    directory = tmp_path / "cache"
    paths = _entries(directory, [100] * 10)
    found = scan([directory], SUFFIX)
    for p in paths[:3]:
        p.unlink()  # another process's collection got there first
    done = collect([directory], SUFFIX, 500, found=found)
    assert done.removed == 3 and done.bytes == 400  # down to 400: the three vanished counted as gone, three deleted
    assert sum(p.exists() for p in paths) == 4


def test_only_entries_count_and_stale_temp_files_go(tmp_path):
    directory = tmp_path / "cache"
    _entries(directory, [100] * 3)
    (directory / "notes.txt").write_bytes(b"x" * 10_000)
    stale, fresh = directory / ".k.abc.tmp", directory / ".k.def.tmp"
    stale.write_bytes(b"half")
    fresh.write_bytes(b"writing")
    _age(stale, STALE_TMP + 60)
    done = collect([directory], SUFFIX, 10**6)
    assert done.bytes == 300 and done.tmp_removed == 1
    assert not stale.exists() and fresh.exists() and (directory / "notes.txt").exists()


def test_missing_directories_are_empty_stores(tmp_path):
    done = collect([tmp_path / "nope", tmp_path / "nor"], SUFFIX, 0)
    assert (done.entries, done.bytes, done.removed) == (0, 0, 0)


def test_a_10000_entry_scan_and_collection_are_quick(tmp_path):
    directory = tmp_path / "cache"
    directory.mkdir()
    start = time.time() - 7200
    for i in range(10_000):
        path = directory / f"{i:064x}{SUFFIX}"
        path.write_bytes(b"x" * 64)
        os.utime(path, (start + i * 0.1, start + i * 0.1))
    t = time.process_time()
    found = scan([directory], SUFFIX)
    scanned = time.process_time() - t
    assert len(found.entries) == 10_000 and found.bytes == 640_000
    assert scanned < 1.0, f"a 10,000-entry scan took {scanned:.3f}s"
    t = time.process_time()
    done = collect([directory], SUFFIX, 320_000)  # over: deletes 6,000 to reach 80% of the cap
    collected = time.process_time() - t
    assert done.entries == 4_000 and done.bytes == 256_000
    assert collected < 3.0, f"collecting 6,000 of 10,000 entries took {collected:.3f}s"
    assert not (directory / f"{5_999:064x}{SUFFIX}").exists() and (directory / f"{6_000:064x}{SUFFIX}").exists()


# --- touch on hit ---------------------------------------------------------------------------------------------------

def test_a_disk_hit_refreshes_an_old_entry_s_mtime(tmp_path):
    cache = BuildCache(tmp_path / "cache")
    cache.put("k", b"data")
    old = _age(cache._file("k"), 3600)
    fresh = BuildCache(tmp_path / "cache")  # another process: a disk read
    assert fresh.get("k") == b"data"
    assert cache._file("k").stat().st_mtime > old + 3000


def test_a_recent_entry_is_not_touched_and_a_memory_hit_touches_at_most_once_a_minute(tmp_path, monkeypatch):
    cache = BuildCache(tmp_path / "cache")
    cache.put("k", b"data")
    recent = _age(cache._file("k"), TOUCH_AFTER / 2)
    assert BuildCache(tmp_path / "cache").get("k") == b"data"
    assert cache._file("k").stat().st_mtime == pytest.approx(recent)  # under a minute old: left alone
    calls = []
    real = store_gc.touch
    monkeypatch.setattr(store_gc, "touch", lambda *a, **k: (calls.append(a), real(*a, **k)))
    for _ in range(100):
        assert cache.get("k") == b"data"  # memory hits within the minute of the put: no syscall
    assert calls == []
    cache._touched[cache._file("k")] -= TOUCH_AFTER + 1  # a minute on
    old = _age(cache._file("k"), 3600)
    for _ in range(100):
        cache.get("k")
    assert len(calls) == 1 and cache._file("k").stat().st_mtime > old + 3000


def test_a_vanished_entry_is_a_miss_even_when_remembered(tmp_path):
    cache = BuildCache(tmp_path / "cache", max_memory_bytes=0)  # nothing in memory: every get reads the disk
    cache.put("k", b"data")
    cache._file("k").unlink()  # collected by another process
    assert cache.get("k") is None
    cache = BuildCache(tmp_path / "cache")
    cache.put("j", b"data")
    cache._file("j").unlink()
    assert cache.get("j") == b"data"  # still in this process's memory: the bytes are whole


# --- when to collect ------------------------------------------------------------------------------------------------

@pytest.fixture
def scans(monkeypatch):
    calls = []
    real = store_gc.scan
    monkeypatch.setattr(store_gc, "scan", lambda *a, **k: (calls.append(a), real(*a, **k))[1])
    return calls


def test_a_build_that_stores_nothing_costs_nothing(tmp_path, scans):
    cache = BuildCache(tmp_path / "cache")
    assert cache.after_build() is None and scans == []
    assert not sentinel_of(tmp_path / "cache").exists()


def test_stores_under_the_cap_add_to_the_sentinel_and_a_pass_scans(tmp_path, scans):
    directory = tmp_path / "cache"
    cache = BuildCache(directory, max_size=10_000)
    cache.put("a" * 64, b"x" * 1000)
    first = cache.after_build()  # no sentinel yet: a scan
    assert first is not None and first.bytes == 1000 and len(scans) == 1
    sentinel = json.loads(sentinel_of(directory).read_text())
    assert sentinel["bytes"] == 1000 and sentinel["entries"] == 1
    for i in range(5):
        cache.put(f"{i:064x}", b"x" * 1000)
        assert cache.after_build() is None  # the estimate is under the cap: no scan
    assert len(scans) == 1 and json.loads(sentinel_of(directory).read_text())["bytes"] == 6000
    other = BuildCache(directory, max_size=10_000)  # another process adds to the same estimate
    for i in range(5, 10):
        other.put(f"{i:064x}", b"x" * 1000)
    done = other.after_build()  # 11,000 > 10,000: a scan, and a collection to 8,000
    assert len(scans) == 2 and done.bytes <= 8000 and _total(directory) <= 8000
    assert other._file(f"{9:064x}").exists()  # the entry just stored
    assert json.loads(sentinel_of(directory).read_text())["bytes"] == done.bytes


def test_an_old_or_corrupt_sentinel_rescans(tmp_path, scans):
    directory = tmp_path / "cache"
    cache = BuildCache(directory, max_size=10**6)
    cache.put("a" * 64, b"x")
    cache.after_build()
    sentinel = sentinel_of(directory)
    data = json.loads(sentinel.read_text())
    sentinel.write_text(json.dumps({**data, "scanned": time.time() - store_gc.RESCAN_AFTER - 10}))
    cache.put("b" * 64, b"x")
    assert cache.after_build() is not None and len(scans) == 2
    sentinel.write_text("{not json")
    cache.put("c" * 64, b"x")
    assert cache.after_build() is not None and len(scans) == 3
    sentinel.write_text(json.dumps({"bytes": "lots", "entries": 1, "scanned": time.time()}))
    cache.put("d" * 64, b"x")
    assert cache.after_build() is not None and len(scans) == 4


def test_a_build_collects_its_project_s_cache_to_the_cap(tmp_path):
    root = tmp_path / "p"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "a.py").write_text(PART)
    (root / "project.toml").write_text('[cache]\nmax_size = "1KB"\n')
    directory = root / ".aicad" / "cache"
    stale = _entries(directory, [400] * 5)  # an old store, 2,000 bytes, over the 1,000-byte cap
    cache = BuildCache.for_root(root)
    result = build_file("parts/a.py", root=root, cache=cache)
    assert result.ok, str(result)
    assert not any(p.exists() for p in stale)  # least recently used first
    assert cache._stores.pending == 0 and sentinel_of(directory).exists()
    kept = list(directory.glob(f"*{SUFFIX}"))
    assert kept, "the build's own entries"  # the entry stored last stays, even when it alone passes 80%
    assert _total(directory) <= 1000 or len(kept) == 1


def test_switching_a_worker_s_project_reads_its_cap(tmp_path):
    from aicad.actions import use_cache_of

    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir()
    two.mkdir()
    (one / "project.toml").write_text('[cache]\nmax_size = "5MB"\n')
    (two / "project.toml").write_text("")
    cache = BuildCache(None)
    use_cache_of(cache, one)
    assert cache.dir == one / ".aicad" / "cache" and cache.cap == 5 * 10**6
    cache.put("a" * 64, b"x" * 10)
    use_cache_of(cache, two)  # what was stored to one is accounted to it first
    assert cache._stores.pending == 0 and sentinel_of(one / ".aicad" / "cache").exists()
    assert cache.dir == two / ".aicad" / "cache" and cache.cap == store_gc.DEFAULT_MAX
    use_cache_of(cache, tmp_path)
    assert cache.dir is None


def test_a_tracker_with_nothing_pending_does_not_touch_the_disk(tmp_path):
    assert Tracker().after_stores(tmp_path / ".gc", [tmp_path], SUFFIX, 0) is None
    assert not (tmp_path / ".gc").exists()


# --- the solve store ------------------------------------------------------------------------------------------------

@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("AICAD_CACHE_DIR", str(tmp_path / "store"))
    monkeypatch.setattr(solve_store, "_stores", Tracker())
    monkeypatch.setattr(solve_store, "_touched", {})
    return tmp_path / "store"


def test_the_solve_store_touches_on_a_hit_and_collects_past_its_cap(store, monkeypatch):
    import numpy as np

    keys = [solve_store.digest(str(i)) for i in range(12)]
    for i, key in enumerate(keys):
        solve_store.put("sections" if i % 2 else "plates", key, {"a": np.zeros(100)})
    size = solve_store.info().bytes // 12
    for i, key in enumerate(keys):
        path = solve_store._path("sections" if i % 2 else "plates", key)
        os.utime(path, (time.time() - 3600 + i, time.time() - 3600 + i))
    solve_store._touched.clear()
    assert solve_store.get("plates", keys[0]) is not None  # the oldest, used now
    monkeypatch.setenv(store_gc.ENV, str(size * 6))
    done = solve_store.after_build()  # 12 entries over a 6-entry cap: down to 4.8
    assert done is not None and done.bytes <= size * 6 * LOW_WATER
    assert solve_store.get("plates", keys[0]) is not None  # touched: kept
    assert solve_store.get("sections", keys[11]) is not None  # the entry just stored: kept
    assert solve_store.get("sections", keys[1]) is None  # the least recently used: gone, a miss
    assert (store / store_gc.SENTINEL).exists()
    assert solve_store.clear().removed == done.entries and not solve_store.info().entries


def test_the_suite_s_solve_store_is_its_own(store):
    assert solve_store.store_dir() == store


# --- aicad cache ----------------------------------------------------------------------------------------------------

@pytest.fixture
def project(tmp_path, store):
    root = tmp_path / "p"
    root.mkdir()
    (root / "project.toml").write_text('[cache]\nmax_size = "1KB"\n')
    _entries(root / ".aicad" / "cache", [100] * 15)
    return root


def test_aicad_cache_reports_both_stores(project, store, capsys):
    assert main(["cache", "--root", str(project)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [".aicad/cache: 15 entries, 1.5 KB, cap 1 KB",
                   # the analysis layer's facet store (P4), under the cache's one cap
                   ".aicad/facets: 0 entries, 0 B, cap 1 KB (shared with .aicad/cache)",
                   f"solve store ({store}): 0 entries, 0 B, cap 2 GB"]
    assert main(["cache", "--root", str(project), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["schema"] == 1 and reply["cache"]["entries"] == 15 and reply["cache"]["bytes"] == 1500
    assert reply["cache"]["cap"] == 1000 and reply["solve_store"]["dir"] == str(store)
    assert reply["facets"]["entries"] == 0 and reply["facets"]["dir"] == str(project / ".aicad" / "facets")
    assert reply["facets"]["cap_shared"] == "cache"
    assert len(list((project / ".aicad" / "cache").iterdir())) == 15  # a report changes nothing


def test_aicad_cache_gc_collects_now(project, capsys):
    assert main(["cache", "--root", str(project), "--gc"]) == 0
    out = capsys.readouterr().out.splitlines()
    # one collection of the cache and the facet store beside it (P4), under their one cap
    assert out[0] == ".aicad/cache and .aicad/facets: collected 7 entries (700 B)"
    assert out[1] == ".aicad/cache: 8 entries, 800 B, cap 1 KB"
    assert out[2] == ".aicad/facets: 0 entries, 0 B, cap 1 KB (shared with .aicad/cache)"
    assert out[3].endswith("collected nothing")
    assert main(["cache", "--root", str(project), "--gc", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["cache"]["removed"] == 0 and reply["cache"]["entries"] == 8


def test_aicad_cache_clear_empties_the_project_s_and_keeps_the_solve_store(project, store, capsys):
    import numpy as np

    solve_store.put("sections", solve_store.digest("s"), {"a": np.zeros(3)})
    assert main(["cache", "--root", str(project), "--clear"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == ".aicad/cache: cleared 15 entries (1.5 KB)"
    assert out[1] == ".aicad/cache: 0 entries, 0 B, cap 1 KB"
    assert out[2] == ".aicad/facets: cleared nothing"
    assert "1 entries" in out[-1] and out[-1].endswith("kept: every project shares it")
    assert not list((project / ".aicad" / "cache").iterdir()) and len(solve_store.info().entries) == 1


def test_aicad_cache_outside_a_project_and_bad_settings(tmp_path, store, capsys, monkeypatch):
    assert main(["cache", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == f"{tmp_path}: not a project (no project.toml), so no build cache" and len(out) == 2
    assert main(["cache", "--root", str(tmp_path), "--clear"]) == 0
    capsys.readouterr()
    monkeypatch.setenv(store_gc.ENV, "big")
    assert main(["cache", "--root", str(tmp_path)]) == 2
    assert "$AICAD_CACHE_MAX" in capsys.readouterr().err
    monkeypatch.delenv(store_gc.ENV)
    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "big"\n')
    assert main(["cache", "--root", str(tmp_path)]) == 2
    assert "cache.max_size" in capsys.readouterr().err
    with pytest.raises(SystemExit) as code:
        main(["cache", "--gc", "--clear"])
    assert code.value.code == 2


def test_aicad_cache_is_in_the_command_list_and_the_help():
    from aicad import cli
    from aicad.help.pages import help_index_text, project_text

    assert "aicad cache" in cli.__doc__ and "aicad cache" in help_index_text()
    assert "[cache]" in project_text() and 'max_size = "2GB"' in project_text()


@pytest.mark.parametrize("linked", ["", "cache", "facets"])
@pytest.mark.parametrize("flag", ["--clear", "--gc"])
def test_a_linked_store_is_never_collected(tmp_path, store, capsys, linked, flag, monkeypatch):
    """A link in `.aicad` (it can come with a project) would clean up some other folder."""
    monkeypatch.setenv(store_gc.ENV, "0")
    root, outside = tmp_path / "linked", tmp_path / "outside"
    (root / ".aicad" / linked).parent.mkdir(parents=True)
    (root / "project.toml").write_text("")
    for folder in (outside, outside / "cache", outside / "facets"):
        folder.mkdir(exist_ok=True)
        for name in ("a.npz", "b.aicb", "c.tmp"):
            (folder / name).write_text("mine")
            os.utime(folder / name, (1, 1))
    (root / ".aicad" / linked).symlink_to(outside)
    assert main(["cache", "--root", str(root), flag]) == 2
    assert "is a link" in capsys.readouterr().err
    cache = BuildCache.for_root(root)
    cache.collect()  # as a build's end does
    if linked != "facets":
        cache.clear()
    assert len([p for p in outside.rglob("*") if p.is_file() and p.suffix in (".npz", ".aicb", ".tmp")]) == 9


def test_clear_removes_what_the_store_keeps_of_its_entries(tmp_path):
    from aicad import check_index

    cache = BuildCache(tmp_path / "cache")
    check_index.write(check_index.index_path(cache), "root", [("p", "min_wall", "fast", "k", "pass", 1.0)])
    store_gc.sentinel_of(cache.dir).write_text("{}")
    cache.clear()
    assert not check_index.index_path(cache).exists() and not store_gc.sentinel_of(cache.dir).exists()
