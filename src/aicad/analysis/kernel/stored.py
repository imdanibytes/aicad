"""The facet store's kernel side (analysis layer spec §2.5, step P4): the `FacetStore` of a run, made from the build
cache it runs with (`<project>/.aicad/facets`, beside `.aicad/cache`, under its one cap: `BuildCache.gc_scope`), keyed on aicad's versions and
source digest and the profile (`aicad.cache._versions`, `check_dump`), with the check cache's subtree identities
(`check_cache._Identities`) for the views that are keyed by what they are made from (a kit's `KitView(keyed="identity")`, or a solver's per-scope
views), never read to make a key.

- `facet_store_for(cache, versions, identities)`: the store, or None for a cache with no directory.
- `identity(node)`: the run's subtree identity of `node` (an evaluated `Built`), or None where there is none (no
  store in the run, a part with no stored body, a part in the subtree that names one above it): then the view is
  keyed by its value."""
import hashlib
import json
from pathlib import Path

from aicad.analysis.store import FacetStore, clear, info  # noqa: F401 - `aicad cache`'s
from aicad.check_run import current


def facet_dir(cache) -> Path | None:
    """The facet store's directory for `cache` (a `BuildCache`): `<its directory's parent>/facets`."""
    return cache.facets_dir()


class ByKey:
    """A build cache seen through its keys (`check_cache._Identities` reads `get(key)` for a body's bytes): each key
    stands for its body, as the build cache's own replay trusts it to, so a subtree's identity needs no body read
    from disk, nor a cut body the cache no longer holds (the router's base, cut by its assembly)."""

    def __init__(self, cache):
        self._cache = cache

    def get(self, key: str) -> bytes | None:
        return None if key is None else f"key:{key}".encode()


def facet_store_for(cache, versions, identities) -> FacetStore | None:
    """The facet store a run with `cache` solves through, or None for no disk cache or no `versions`. `versions`: JSON-able data of
    aicad's versions, source digest, the other kits' sources and the profile (`CheckStore.facet_base`, None where a
    kit's source cannot be keyed: `cache._versions()`, `cache.kit_sources()`, the profile's
    `check_dump` and its material properties);
    `identities(cache)`: the check cache's `_Identities` for the run's profile, made here over
    `ByKey(cache)`."""
    directory = facet_dir(cache)
    if directory is None or versions is None:
        return None
    base = hashlib.sha256(json.dumps(["facets", versions], sort_keys=True,
                                     default=str).encode()).hexdigest()

    ids = identities(ByKey(cache))

    def subtree(node) -> str | None:
        sub = ids.subtree(node)
        if isinstance(sub, str) or sub.reach > 0:
            return None
        return sub.digest

    # one cap with the build cache (`BuildCache.gc_scope`): a run's facet writes count against `[cache] max_size`
    return FacetStore(directory, base, cap=cache.cap, identity=subtree, shared=cache.gc_scope())


def identity(node) -> str | None:
    """`node`'s subtree identity in this run's facet store, or None."""
    run = current()
    store = None if run is None else run.facets
    if store is None or store.identity is None:
        return None
    try:
        made = store.identity(node)
    except Exception:  # builtin-ok: a view with no identity is keyed by its value
        return None
    return None if made is None else f"{node.part.path}:{made}"


def run_store():
    """The current run's facet store, or None."""
    run = current()
    return None if run is None else run.facets
