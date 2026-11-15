"""The facet store (analysis layer spec §2.5, step P4, research R§4: a constructive trace): a plugin's solved facets
kept on disk across runs, under a key of everything its solve could read, so a second run replays it.

- **Where.** `<project>/.aicad/facets/`, beside the build cache, one `.npz` per key in the solve store's format
  (`aicad.npz_store`: atomic writes, read with `allow_pickle=False`, a damaged entry a miss), with the same LRU
  (`aicad.store_gc`: the project cache's cap, a hit touching its mtime) and listed by `aicad cache`.
- **The key** (`FacetStore.key`) is a sha256 over: the store's `base` (aicad's version and source digest, the
  profile: the kernel side gives it), the entry format, the plugin's name and version, its setup by value (its
  dataclass fields, `source` left out: a line moved is not a new setup), the version of every facet it reads and
  writes, the digest of the backbone's entities, and the **value digest** of each facet it reads (`value_digest`:
  values, bands and missing entries; never the upstream plugin's key, so a re-solve to equal values replays what
  reads it: early cutoff) and of each backbone view it reads (`Backbone.digest`: by value, or by what the view is
  made from where the kernel side says so: a scope's thermal nodes by its subtree's identity, never read to key).
- **Coupled reads** (`Coupled`, spec §2.4) are left out of the exact hash. An entry keeps up to `SLOTS` solves, each
  with the coupled inputs' values it was solved at; a lookup takes the newest whose every coupled value and band is
  within its facet's `tol` of the asked one (GEMSEO's tolerance cache, R§4 pitfall 4: exact floats never hit inside a
  loop).
- **An entry** holds each written facet's values, origins, bands, missing entries and assumptions; values are floats
  (or three for a vec3).
- **Only built-in plugins are stored** (`storable`: a plugin of aicad's own modules that declares the views it reads).
  A user-written plugin is user code, whose source no key sees: it is solved every run.
- **Counted.** `COUNTS` (`solves`, `replays`, by plugin name) counts every solve and replay in this process;
  `$AICAD_FACET_SOLVE_LOG` (a path) has each solve append `<pid> <plugin>` to it, so a test reads a check worker's.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
import hashlib
import json
import os
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from aicad import npz_store, store_gc
from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import KINDS, facet_named
from aicad.analysis.fallbacks import FALLBACKS
from aicad.analysis.plugin import Coupled, FacetValue, declared_views, read_name
from aicad.checks import Input
from aicad.errors import AicadError

FORMAT = 1
SLOTS = 32  # the solves an entry keeps for a coupled plugin, newest last
SUFFIX = npz_store.SUFFIX
LOG_ENV = "AICAD_FACET_SOLVE_LOG"
BUILTIN = ("aicad.",)  # the modules whose plugins are stored (a test adds its own)
COUNTS = {"solves": Counter(), "replays": Counter()}


class FacetUnkeyable(Exception):
    """A value the store cannot key or keep (an object that is not plain data): the plugin is solved, not stored."""


# --- counting ------------------------------------------------------------------------------------------------------


def counted(kind: str, plugin) -> None:
    """Count one `kind` ("solves" or "replays") of `plugin`; a solve is logged to `$AICAD_FACET_SOLVE_LOG` too."""
    COUNTS[kind][plugin.name] += 1
    log = os.environ.get(LOG_ENV)
    if kind == "solves" and log:
        try:
            with open(log, "a") as f:
                f.write(f"{os.getpid()} {plugin.name}\n")
        except OSError:
            pass


def solve_count() -> int:
    """How many plugins this process has solved since the last `reset_counts()`."""
    return sum(COUNTS["solves"].values())


def reset_counts() -> None:
    for c in COUNTS.values():
        c.clear()


# --- keys ----------------------------------------------------------------------------------------------------------


def canon(value) -> object:
    """`value` as JSON-able plain data, by value and type: numbers (a float by its repr), strings, None, tuples,
    lists, sets, dicts, entity keys and frozen dataclasses by their fields; `FacetUnkeyable` for anything else."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return ["i", str(value)]
    if isinstance(value, float):
        return ["f", repr(value)]
    if isinstance(value, EntityKey):
        return ["k", value.kind, value.path]
    if isinstance(value, (tuple, list)):
        return ["t" if isinstance(value, tuple) else "l", [canon(v) for v in value]]
    if isinstance(value, (set, frozenset)):
        return ["s", sorted((canon(v) for v in value), key=_sort_key)]
    if isinstance(value, Mapping):
        return ["d", sorted(([canon(k), canon(v)] for k, v in value.items()), key=_sort_key)]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        kind = type(value)
        return ["o", f"{kind.__module__}.{kind.__qualname__}",
                [[f.name, canon(getattr(value, f.name))] for f in dataclasses.fields(value)]]
    if isinstance(value, BaseException):
        return ["e", type(value).__name__, str(value), str(value.code if isinstance(value, AicadError) else "")]
    raise FacetUnkeyable(f"{type(value).__name__} is not plain data")


def _sort_key(item) -> str:
    return json.dumps(item, sort_keys=True)


def _hash(material) -> str:
    return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()


def value_digest(fv: FacetValue) -> str:
    """A facet's value digest: its values, bands and missing entries (its origins and assumptions are its words,
    which no plugin's values may depend on)."""
    return _hash(["facet", canon(dict(fv.values)), canon(dict(fv.bands)), canon(dict(fv.missing))])


def setup_of(plugin) -> list:
    """A plugin's setup by value: its type and its dataclass fields but `source` (the line that asked for it)."""
    kind = type(plugin)
    if not dataclasses.is_dataclass(plugin):
        raise FacetUnkeyable(f"plugin {plugin.name} is not a dataclass: its setup cannot be read by value")
    return [f"{kind.__module__}.{kind.__qualname__}",
            [[f.name, canon(getattr(plugin, f.name))] for f in dataclasses.fields(plugin) if f.name != "source"]]


def storable(plugin) -> bool:
    """Whether `plugin` is stored: one of aicad's own (`BUILTIN`) that declares its backbone `views`
    (`plugin.declared_views`), and not a declared fallback (`fallbacks.FALLBACKS`: its solve is the read its key would
    make, so there is nothing to save)."""
    module = type(plugin).__module__ or ""
    return (any(module.startswith(p) for p in BUILTIN) and plugin.name not in FALLBACKS
            and declared_views(plugin) is not None)


def entities_digest(backbone) -> str:
    return _hash([[k, [e.path for e in backbone.entities(k)]] for k in KINDS])


def plugin_key(base: str, plugin, inputs: Mapping, backbone) -> str:
    """The exact key of `plugin`'s solve on `backbone` with `inputs` (facet -> FacetValue): its `Coupled` reads left
    out (compared within tolerance on lookup)."""
    coupled = {r.facet for r in plugin.reads if isinstance(r, Coupled)}
    reads = sorted({read_name(r) for r in plugin.reads})
    material = ["facet-entry", FORMAT, base, plugin.name, int(plugin.version), setup_of(plugin),
                [[f, facet_named(f).version, "coupled" if f in coupled else value_digest(inputs[f])] for f in reads],
                [[f, facet_named(f).version] for f in sorted(plugin.writes)],
                [[v, backbone.digest(v)] for v in sorted(plugin.views)],
                entities_digest(backbone)]
    return _hash(material)


def within(asked: FacetValue, stored: FacetValue, tol: float) -> bool:
    """Whether `stored` stands for `asked` within `tol` (a coupled input's): the same keys valued and missing, each
    value and band end within `tol`."""
    if set(asked.values) != set(stored.values) or set(asked.missing) != set(stored.missing):
        return False
    if set(asked.bands) != set(stored.bands):
        return False

    def close(a, b) -> bool:
        a, b = np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(b, float))
        return a.shape == b.shape and bool(np.all(np.abs(a - b) <= tol))

    return (all(close(asked.values[k], stored.values[k]) for k in asked.values)
            and all(close(asked.bands[k], stored.bands[k]) for k in asked.bands))


# --- the entry format ---------------------------------------------------------------------------------------------


END = "|"  # every text stored ends in it, read off again: numpy's str arrays drop a text's trailing NULs


def _strs(texts) -> np.ndarray:
    return np.array([t + END for t in texts], dtype=str)


def _keys(prefix: str, keys) -> dict:
    keys = list(keys)
    return {f"{prefix}.kind": _strs(k.kind for k in keys), f"{prefix}.path": _strs(k.path for k in keys)}


def _texts(texts) -> np.ndarray:
    texts = list(texts)
    if not all(isinstance(t, str) for t in texts):
        raise FacetUnkeyable("an origin or a why that is not text")
    return _strs(texts)


def _input_value(value) -> tuple:
    if isinstance(value, bool):
        raise FacetUnkeyable("an assumed input's value that is a bool")
    if isinstance(value, str):
        return "s", value
    if isinstance(value, int):
        return "i", str(value)
    if isinstance(value, float):
        return "f", repr(value)
    raise FacetUnkeyable(f"an assumed input's value that is a {type(value).__name__}")


def pack(prefix: str, fv: FacetValue, shape: str = "scalar") -> dict:
    """`fv` as arrays under `prefix` (`unpack` reads it back)."""
    out: dict = {f"{prefix}.writer": fv.writer + END}
    keys = sorted(fv.values)
    out |= _keys(f"{prefix}.v", keys)
    width = 3 if shape == "vec3" else None
    rows = [tuple(float(x) for x in fv.values[k]) if width else float(fv.values[k]) for k in keys]
    out[f"{prefix}.v.value"] = np.array(rows, dtype=float).reshape((len(keys), 3) if width else (len(keys),))
    okeys = sorted(fv.origins)
    out |= _keys(f"{prefix}.o", okeys)
    out[f"{prefix}.o.text"] = _texts(fv.origins[k] for k in okeys)
    bkeys = sorted(fv.bands)
    out |= _keys(f"{prefix}.b", bkeys)
    out[f"{prefix}.b.value"] = np.array([[float(fv.bands[k][0]), float(fv.bands[k][1])] for k in bkeys],
                                        dtype=float).reshape((len(bkeys), 2))
    mkeys = sorted(fv.missing)
    out |= _keys(f"{prefix}.m", mkeys)
    out[f"{prefix}.m.text"] = _texts(fv.missing[k] for k in mkeys)
    names, kinds, values, provs, sources = [], [], [], [], []
    for a in fv.assumed:
        if not isinstance(a, Input) or not isinstance(a.source, str):
            raise FacetUnkeyable("an assumption that is not an Input with a text source")
        kind, value = _input_value(a.value)
        names.append(a.name), kinds.append(kind), values.append(value), provs.append(a.provenance)
        sources.append(a.source)
    for name, col in (("name", names), ("kind", kinds), ("value", values), ("provenance", provs),
                      ("source", sources)):
        out[f"{prefix}.a.{name}"] = _texts(col)
    return out


def _read_keys(data: dict, prefix: str) -> list:
    kinds, paths = data[f"{prefix}.kind"], data[f"{prefix}.path"]
    return [EntityKey(str(k)[:-1], str(p)[:-1]) for k, p in zip(np.atleast_1d(kinds), np.atleast_1d(paths))]


def _column(data: dict, name: str) -> list:
    return [str(x)[:-1] for x in np.atleast_1d(data[name])]


def unpack(data: dict, prefix: str, shape: str = "scalar") -> FacetValue:
    """The `FacetValue` `pack` wrote under `prefix`."""
    keys = _read_keys(data, f"{prefix}.v")
    raw = np.asarray(data[f"{prefix}.v.value"], dtype=float)
    if shape == "vec3":
        values = {k: tuple(float(x) for x in raw.reshape(-1, 3)[i]) for i, k in enumerate(keys)}
    else:
        values = {k: float(x) for k, x in zip(keys, raw.reshape(-1))}
    origins = dict(zip(_read_keys(data, f"{prefix}.o"), _column(data, f"{prefix}.o.text")))
    bk = _read_keys(data, f"{prefix}.b")
    braw = np.asarray(data[f"{prefix}.b.value"], dtype=float).reshape(-1, 2)
    bands = {k: (float(braw[i, 0]), float(braw[i, 1])) for i, k in enumerate(bk)}
    missing = dict(zip(_read_keys(data, f"{prefix}.m"), _column(data, f"{prefix}.m.text")))
    cols = [_column(data, f"{prefix}.a.{n}") for n in ("name", "kind", "value", "provenance", "source")]
    assumed = []
    for name, kind, value, prov, source in zip(*cols):
        assumed.append(Input(name, value if kind == "s" else int(value) if kind == "i" else float(value), prov,
                             source))
    return FacetValue(values, str(data[f"{prefix}.writer"])[:-1], origins, tuple(assumed), "", missing, bands)


def encode(slots: list) -> dict:
    """An entry: its `slots`, each `(written, coupled)` (facet -> FacetValue each), as arrays."""
    out: dict = {"format": FORMAT, "slots": len(slots)}
    for s, (written, coupled) in enumerate(slots):
        for group, values in (("w", written), ("c", coupled)):
            names = sorted(values)
            out[f"s{s}.{group}.names"] = _strs(names)
            for i, name in enumerate(names):
                out |= pack(f"s{s}.{group}{i}", values[name], facet_named(name).shape)
    return out


def decode(data: dict) -> list | None:
    """`encode`'s slots, or None for an entry this cannot read (another format, a damaged one)."""
    try:
        if int(data["format"]) != FORMAT:
            return None
        slots = []
        for s in range(int(data["slots"])):
            slot = []
            for group in ("w", "c"):
                names = _column(data, f"s{s}.{group}.names")
                slot.append({n: unpack(data, f"s{s}.{group}{i}", facet_named(n).shape) for i, n in enumerate(names)})
            slots.append(tuple(slot))
        return slots
    except Exception:  # noqa: BLE001: whatever a damaged or foreign entry raises is a miss
        return None


# --- the store -----------------------------------------------------------------------------------------------------


class FacetStore:
    """One run's facet store: `directory` (`<project>/.aicad/facets`, or None to key and count without a disk),
    `base` (the kernel side's digest of aicad's versions, source and the profile), `cap` (bytes, the LRU's), and
    `identity` (the kernel side's `node -> digest or None`, which views keyed by what they are made from read). It
    lists the plugins it `replayed` and `solved` this run."""

    def __init__(self, directory: Path | None, base: str, *, cap: int | None = None, identity=None):
        self.directory = None if directory is None else Path(directory)
        self.base = base
        self.cap = store_gc.cap_or_default(None) if cap is None else cap
        self.identity = identity
        self.replayed: list = []
        self.solved: list = []
        self._tracker = store_gc.Tracker()

    def _path(self, key: str) -> Path:
        return self.directory / f"{key}{SUFFIX}"

    def key(self, plugin, inputs: Mapping, backbone) -> str | None:
        """`plugin`'s key (`plugin_key`), or None when it is not stored (`storable`) or its key cannot be made."""
        if self.directory is None or not storable(plugin):
            return None
        try:
            return plugin_key(self.base, plugin, inputs, backbone)
        except FacetUnkeyable:
            return None

    def get(self, key: str, plugin, inputs: Mapping) -> dict | None:
        """The written facets stored under `key` whose coupled inputs are each within their facet's `tol` of
        `inputs`', newest first; else None."""
        data = npz_store.load(self._path(key))
        slots = decode(data) if data is not None else None
        for written, coupled in reversed(slots or []):
            if set(written) != set(plugin.writes):
                continue
            if all(f in inputs and within(inputs[f], coupled[f], facet_named(f).tol) for f in coupled):
                return written
        return None

    def put(self, key: str, plugin, written: Mapping, inputs: Mapping) -> None:
        """Store `written` under `key`, with the coupled inputs' values: a plugin with none keeps one slot, one with
        some up to `SLOTS`, the newest last. Skipped for a value the store cannot keep."""
        coupled = {r.facet: inputs[r.facet] for r in plugin.reads if isinstance(r, Coupled) and r.facet in inputs}
        slots = []
        if coupled:
            data = npz_store.load(self._path(key))
            slots = [s for s in (decode(data) or []) if set(s[1]) == set(coupled)
                     and not all(within(coupled[f], s[1][f], 0.0) for f in coupled)] if data is not None else []
        slots = [*slots, (dict(written), coupled)][-SLOTS:]
        try:
            npz_store.save(self._path(key), encode(slots), self._tracker, "a facet store entry")
        except (FacetUnkeyable, npz_store.StoreValueType):
            pass

    def after_run(self) -> None:
        """Once a run is done: collect the store when this run's writes may have taken it over its cap."""
        if self.directory is not None:
            self._tracker.after_stores(store_gc.sentinel_of(self.directory), [self.directory], SUFFIX, self.cap)


# --- `aicad cache` ------------------------------------------------------------------------------------------------


def info(directory: Path) -> "store_gc.Scan":
    return store_gc.scan([Path(directory)], SUFFIX)


def collect(directory: Path, cap: int) -> "store_gc.Collected":
    return store_gc.collect([Path(directory)], SUFFIX, cap, [])


def clear(directory: Path) -> "store_gc.Collected":
    done = store_gc.clear([Path(directory)], SUFFIX)
    store_gc._unlink(store_gc.sentinel_of(Path(directory)))
    return done


__all__ = ["COUNTS", "FacetStore", "LOG_ENV", "FacetUnkeyable", "canon", "decode", "encode", "pack", "plugin_key",
           "reset_counts", "solve_count", "storable", "unpack", "value_digest", "within"]
