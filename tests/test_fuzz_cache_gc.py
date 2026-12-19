"""M6c Task 8 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §11, "Cache GC"): random entry sizes and access orders
keep the store under the cap and never delete the entry just stored. Two levels: `aicad.store_gc.collect` against a
model of the LRU (the deleted entries are the oldest, the survivors fit 80% of the cap), and `BuildCache` through
random builds of puts and gets, each ending in `after_build`. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""
import os
import tempfile
import time
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from aicad.cache import SUFFIX, BuildCache
from aicad.store_gc import LOW_WATER, collect, sentinel_of


@st.composite
def stores(draw):
    """`(sizes, mtimes, cap, keep)`: entries of random sizes, used in a random order (distinct mtimes), a cap and
    the index of the entry just stored (or None)."""
    n = draw(st.integers(0, 40))
    sizes = draw(st.lists(st.integers(0, 5000), min_size=n, max_size=n))
    order = draw(st.permutations(range(n)))
    cap = draw(st.integers(0, 60_000))
    keep = draw(st.none() | st.integers(0, n - 1)) if n else None
    return sizes, order, cap, keep


@given(stores())
def test_collection_keeps_the_newest_under_80_percent_and_the_entry_just_stored(store):
    sizes, order, cap, keep = store
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        start = time.time() - 100_000
        paths = []
        for i, size in enumerate(sizes):
            path = directory / f"{i:064x}{SUFFIX}"
            path.write_bytes(b"x" * size)
            os.utime(path, (start + order[i], start + order[i]))  # order[i]: when it was last used
            paths.append(path)
        kept = [paths[keep]] if keep is not None else []
        done = collect([directory], SUFFIX, cap, kept)
        alive = [p.exists() for p in paths]
        total = sum(s for s, a in zip(sizes, alive, strict=True) if a)
        assert done.bytes == total and done.entries == sum(alive)
        assert keep is None or alive[keep]
        if sum(sizes) <= cap:
            assert all(alive)
        else:
            target = int(cap * LOW_WATER)
            assert total <= target or (keep is not None and total == sizes[keep] and sum(alive) == 1)
            # the LRU: every entry deleted was used before every survivor but the one just stored
            dead = [order[i] for i, a in enumerate(alive) if not a]
            living = [order[i] for i, a in enumerate(alive) if a and i != keep]
            assert not dead or not living or max(dead) < min(living)
            # and no more than needed: restoring the newest deleted entry would put the store over 80%
            if dead:
                newest = max(range(len(paths)), key=lambda i: order[i] if not alive[i] else -1)
                assert total + sizes[newest] > target


@st.composite
def builds(draw):
    """Builds, each a list of `("put", key, size)` or `("get", key)` (keys from a small pool, so they repeat), and
    a cap."""
    cap = draw(st.integers(0, 40_000))
    key = st.integers(0, 15)
    op = st.one_of(st.tuples(st.just("put"), key, st.integers(0, 6000)), st.tuples(st.just("get"), key))
    return draw(st.lists(st.lists(op, max_size=8), min_size=1, max_size=6)), cap


@given(builds())
def test_builds_keep_the_store_under_its_cap_and_the_entry_just_stored(case):
    runs, cap = case
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp) / "cache"
        cache = BuildCache(directory, max_size=cap, max_memory_bytes=0)  # every get reads the disk (and touches)
        for ops in runs:
            last = None
            for op in ops:
                key = f"{op[1]:064x}"
                if op[0] == "put":
                    cache.put(key, b"x" * op[2])
                    last = key
                else:
                    data = cache.get(key)
                    assert data is None or set(data) <= {ord("x")}  # a hit is whole, a vanished entry a miss
            cache.after_build()
            entries = list(directory.glob(f"*{SUFFIX}")) if directory.exists() else []
            total = sum(p.stat().st_size for p in entries)
            if last is not None:
                assert cache._file(last).exists(), "the entry just stored was deleted"
                assert total <= cap or entries == [cache._file(last)]
            else:
                assert total <= cap or len(entries) <= 1
            assert cache._stores.pending == 0 and cache._stores.last is None
            if directory.exists():
                assert all(p.name.endswith(SUFFIX) for p in directory.iterdir())  # no temp files, no sentinel
        if entries:
            assert sentinel_of(directory).exists()
