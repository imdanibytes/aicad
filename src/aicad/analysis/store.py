"""The facet store (analysis layer spec §2.5, step P4, research R§4: a constructive trace): a plugin's solved facets
kept on disk across runs, under a key of everything its solve could read, so a second run replays it.

- **Where.** `<project>/.aicad/facets/`, beside the build cache, one `.npz` per key in the solve store's format
  (`aicad.npz_store`: atomic writes, read with `allow_pickle=False`, a damaged entry a miss), with the same LRU
  (`aicad.store_gc`: the project cache's cap, a hit touching its mtime) and listed by `aicad cache`.
- **The key** (`FacetStore.key`) is a sha256 over: the store's `base` (aicad's version and source digest, the source of
  every other kit, the profile: the kernel side gives it), the entry format, the plugin's name and version, the outside program it asks and that program's version, its setup by value (its
  dataclass fields, `source` left out: a line moved is not a new setup), the version of every facet it reads and
  writes, the digest of the backbone's entities, and the **value digest** of each facet it reads (`value_digest`:
  values, bands and missing entries; never the upstream plugin's key, so a re-solve to equal values replays what
  reads it: early cutoff) and of each backbone view it reads (`Backbone.digest`: by value, or by what the view is
  made from where the kernel side says so: a view its kit keys by the subtree's identity, never read to key).
- **Coupled reads** (`Coupled`, spec §2.4) are left out of the exact hash. An entry keeps up to `SLOTS` solves, each
  with the coupled inputs' values it was solved at; a lookup takes the newest whose every coupled value and band is
  within its facet's `tol` of the asked one (GEMSEO's tolerance cache, R§4 pitfall 4: exact floats never hit inside a
  loop).
- **An entry** holds each written facet's values, origins, bands, missing entries and assumptions; values are floats
  in their facet's shape (`facets.Shape`: a number, a vec3, an n-d grid).
- **Only kits' plugins are stored** (`storable`: a plugin of aicad's own modules, or of a registered kit's module,
  that declares the views it reads: the source of both is in `base`). A plugin of no
  kit is user code, whose source no key sees: it is solved every run.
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
from aicad.analysis.facets import facet_named, shape_of
from aicad.analysis.kits import kit_of_plugin
from aicad.analysis.field_mesh import Field, FieldMesh
from aicad.analysis.plugin import Coupled, FacetValue, declared_views, kinds_of, read_name
from aicad.analysis.program import program_of
from aicad.checks import Input
from aicad.errors import AicadError
from aicad.kit import outside
from aicad.whole import alone

FORMAT = 3
SLOTS = 32  # the solves an entry keeps for a coupled plugin, newest last
SUFFIX = npz_store.SUFFIX
LOG_ENV = "AICAD_FACET_SOLVE_LOG"
BUILTIN = ("aicad.",)  # the modules whose plugins are stored, beside every registered kit's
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
    if isinstance(value, (FieldMesh, Field)):  # its arrays' bytes, hashed once
        return ["a", type(value).__name__, value.digest]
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


def _number(value):
    """A facet value as the store keeps it: a number (an int, a numpy float: never a bool) as a float, a vec3 as a
    tuple of floats, so a value solved and the same value replayed key what reads them alike."""
    if isinstance(value, (tuple, list, np.ndarray)):
        return tuple(_number(v) for v in value)
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)):
        return float(value)
    return value


def value_digest(fv: FacetValue) -> str:
    """A facet's value digest: its values and bands (numbers as floats, `_number`) and missing entries (its origins
    and assumptions are its words, which no plugin's values may depend on)."""
    return _hash(["facet", canon({k: _number(v) for k, v in fv.values.items()}),
                  canon({k: _number(v) for k, v in fv.bands.items()}), canon(dict(fv.missing)), canon(dict(fv.doubts))])


def setup_of(plugin) -> list:
    """A plugin's setup by value: its type and its dataclass fields but `source` (the line that asked for it)."""
    kind = type(plugin)
    if not dataclasses.is_dataclass(plugin):
        raise FacetUnkeyable(f"plugin {plugin.name} is not a dataclass: its setup cannot be read by value")
    return [f"{kind.__module__}.{kind.__qualname__}",
            [[f.name, canon(getattr(plugin, f.name))] for f in dataclasses.fields(plugin) if f.name != "source"]]


def storable(plugin) -> bool:
    """Whether `plugin` is stored: one of aicad's own (`BUILTIN`) or of a registered kit's module (the source of both
    in the store's `base`), that declares its backbone `views` (`plugin.declared_views`), and not a fallback of a
    kit that keeps none (`Kit.stored`: the core's declared fallbacks, whose solve is the read its key would
    make, so there is nothing to save)."""
    module = type(plugin).__module__ or ""
    kit = kit_of_plugin(plugin.name)
    ours = any(module.startswith(p) for p in BUILTIN) or (kit is not None and _within(module, kit.module))
    if not ours or declared_views(plugin) is None:
        return False
    return kit is None or kit.stored or plugin.name not in {c.name for c in kit.fallbacks}


def _within(module: str, package: str) -> bool:
    return module == package or module.startswith(package + ".")


def entities_digest(backbone, kinds) -> str:
    return _hash([[k, [e.path for e in backbone.entities(k)]] for k in kinds])


def plugin_key(base: str, plugin, inputs: Mapping, backbone, inside: tuple = ()) -> str:
    """The exact key of `plugin`'s solve on `backbone` with `inputs` (facet -> FacetValue): its `Coupled` reads left
    out (compared within tolerance on lookup), and those of facets its coupling group writes itself (`inside`)."""
    coupled = {r.facet for r in plugin.reads if isinstance(r, Coupled)} | set(inside)
    reads = sorted({read_name(r) for r in plugin.reads})
    material = ["facet-entry", FORMAT, base, plugin.name, int(plugin.version), setup_of(plugin),
                [[f, facet_named(f).version, "coupled" if f in coupled else value_digest(inputs[f])] for f in reads],
                [[f, facet_named(f).version, value_digest(inputs[f])] for f in sorted(set(inputs) - set(reads))],
                [[f, facet_named(f).version] for f in sorted(plugin.writes)],
                [[v, backbone.digest(v)] for v in sorted(plugin.views)],
                entities_digest(backbone, kinds_of(plugin))]
    if (program := program_of(plugin)) is not None:
        material.append([program.name, program.version])
    return _hash(material)


def distance(asked: FacetValue, stored: FacetValue) -> float:
    """The largest difference between `asked` and `stored` (a coupled input's) over every value and band end, or
    infinity where they do not compare: other keys valued or banded, other missing entries (keys or texts)."""
    if set(asked.values) != set(stored.values) or set(asked.bands) != set(stored.bands) \
            or dict(asked.missing) != dict(stored.missing) or dict(asked.doubts) != dict(stored.doubts):
        return float("inf")
    worst = 0.0
    for a, b in [*((asked.values[k], stored.values[k]) for k in asked.values),
                 *((asked.bands[k], stored.bands[k]) for k in asked.bands)]:
        if isinstance(a, Field) and isinstance(b, Field):
            if (a.mesh.digest, a.unit, a.on) != (b.mesh.digest, b.unit, b.on):
                return float("inf")
            a, b = a.values, b.values
        else:
            a, b = np.atleast_1d(np.asarray(_number(a), float)), np.atleast_1d(np.asarray(_number(b), float))
        if a.shape != b.shape:
            return float("inf")
        if a.size:
            worst = max(worst, float(np.max(np.abs(a - b))))
    return worst


def within(asked: FacetValue, stored: FacetValue, tol: float) -> bool:
    """Whether `stored` stands for `asked` within `tol` (a coupled input's): the same keys valued and banded, the same
    missing entries, each value and band end within `tol` (inclusive)."""
    return distance(asked, stored) <= tol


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


def pack(prefix: str, fv: FacetValue, shape="scalar") -> dict:
    """`fv` as arrays under `prefix` (`unpack` reads it back): its values `(keys, *dims)` and bands `(keys, 2, *dims)`
    by its facet's `shape` (`facets.shape_of`: a number, a vec3, an n-d grid, a field over a mesh)."""
    form = shape_of(shape)
    out: dict = {f"{prefix}.writer": fv.writer + END}
    keys = sorted(fv.values)
    out |= _keys(f"{prefix}.v", keys)
    out |= {f"{prefix}.v.{name}": a for name, a in form.pack([fv.values[k] for k in keys]).items()}
    okeys = sorted(fv.origins)
    out |= _keys(f"{prefix}.o", okeys)
    out[f"{prefix}.o.text"] = _texts(fv.origins[k] for k in okeys)
    bkeys = sorted(fv.bands)
    out |= _keys(f"{prefix}.b", bkeys)
    out |= {f"{prefix}.b.{name}": a for name, a in form.pack([end for k in bkeys for end in fv.bands[k]]).items()}
    mkeys = sorted(fv.missing)
    out |= _keys(f"{prefix}.m", mkeys)
    out[f"{prefix}.m.text"] = _texts(fv.missing[k] for k in mkeys)
    dkeys = sorted(fv.doubts)
    out |= _keys(f"{prefix}.d", dkeys)
    out[f"{prefix}.d.text"] = _texts(fv.doubts[k] for k in dkeys)
    out[f"{prefix}.figures"] = _texts(fv.figures)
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
    kinds, paths = np.atleast_1d(data[f"{prefix}.kind"]), np.atleast_1d(data[f"{prefix}.path"])
    _same(len(kinds), len(paths))
    return [EntityKey(str(k)[:-1], str(p)[:-1]) for k, p in zip(kinds, paths)]


def _column(data: dict, name: str) -> list:
    return [str(x)[:-1] for x in np.atleast_1d(data[name])]


class _Damaged(ValueError):
    """An entry whose arrays do not fit together: a miss, never a partial replay."""


def _same(*lengths) -> None:
    if len(set(lengths)) > 1:
        raise _Damaged(f"columns of {lengths} rows")


def _under(data: dict, prefix: str) -> dict:
    return {k.removeprefix(prefix): v for k, v in data.items() if k.startswith(prefix)}


def unpack(data: dict, prefix: str, shape="scalar") -> FacetValue:
    """The `FacetValue` `pack` wrote under `prefix`; `_Damaged` where its keys, values, bands or columns do not fit
    together (a different count, a value of another shape)."""
    form = shape_of(shape)
    keys = _read_keys(data, f"{prefix}.v")
    values = dict(zip(keys, form.unpack(_under(data, f"{prefix}.v."), len(keys))))
    okeys, otexts = _read_keys(data, f"{prefix}.o"), _column(data, f"{prefix}.o.text")
    _same(len(okeys), len(otexts))
    origins = dict(zip(okeys, otexts))
    bk = _read_keys(data, f"{prefix}.b")
    ends = form.unpack(_under(data, f"{prefix}.b."), 2 * len(bk))
    bands = dict(zip(bk, zip(ends[::2], ends[1::2])))
    mkeys, mtexts = _read_keys(data, f"{prefix}.m"), _column(data, f"{prefix}.m.text")
    _same(len(mkeys), len(mtexts))
    missing = dict(zip(mkeys, mtexts))
    dkeys, dtexts = _read_keys(data, f"{prefix}.d"), _column(data, f"{prefix}.d.text")
    _same(len(dkeys), len(dtexts))
    cols = [_column(data, f"{prefix}.a.{n}") for n in ("name", "kind", "value", "provenance", "source")]
    _same(*map(len, cols))
    assumed = []
    for name, kind, value, prov, source in zip(*cols):
        assumed.append(Input(name, value if kind == "s" else int(value) if kind == "i" else float(value), prov,
                             source))
    return FacetValue(values, str(data[f"{prefix}.writer"])[:-1], origins, tuple(assumed), "", missing, bands,
                      dict(zip(dkeys, dtexts)), tuple(_column(data, f"{prefix}.figures")))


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
    except Exception:  # builtin-ok: whatever a damaged or foreign entry raises is a miss
        return None


# --- the store -----------------------------------------------------------------------------------------------------


class FacetStore:
    """One run's facet store: `directory` (`<project>/.aicad/facets`, or None to key and count without a disk),
    `base` (the kernel side's digest of aicad's versions, source and the profile), `cap` (bytes, the LRU's), and
    `identity` (the kernel side's `node -> digest or None`, which views keyed by what they are made from read). It
    lists the plugins it `replayed` and `solved` this run."""

    def __init__(self, directory: Path | None, base: str, *, cap: int | None = None, identity=None,
                 shared: tuple | None = None):
        self.directory = None if directory is None else Path(directory)
        self.base = base
        self.cap = store_gc.cap_or_default(None) if cap is None else cap
        self.identity = identity
        # `(sentinel, dirs, suffixes)` of a cap shared with another store (the build cache's `gc_scope`); else its own
        self.shared = shared
        self._kits = outside()  # those `base` holds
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
        except Exception:  # builtin-ok: a key that cannot be made is a miss: the plugin is solved, as without a store
            return None

    def alone(self, key: str):
        """Holds `key` for a block, against the other processes of the run that are to solve the same."""
        return alone(self._path(key).with_suffix(".solving"))

    def group_key(self, group, inputs: Mapping, beside: Mapping, backbone, ends: tuple | None = None) -> str | None:
        """The key of a coupling group's settled answer: its members', each by what it reads from outside the group,
        what stands `beside` them on the facets they write (a name -> `FacetValue`), and the `ends` of the bands it is
        settled at; None where any of them is not stored."""
        if self.directory is None or not all(storable(p) for p in group.members):
            return None
        try:
            return _hash(["group", None if ends is None else [[f, str(k), e] for f, k, e in ends], [plugin_key(self.base, p, {f: inputs[f] for f in map(read_name, p.reads) if f in inputs},
                                               backbone, group.writes) for p in group.members],
                          [[name, value_digest(v)] for name, v in sorted(beside.items())]])
        except Exception:  # builtin-ok: a key that cannot be made is a miss: the group is solved, as without a store
            return None

    def group(self, key: str) -> list | None:
        """What `put_group` kept under `key`, else None."""
        try:
            data = npz_store.load(self._path(key))
            slots = decode(data) if data is not None else None
            return [written for written, _ in slots] if slots else None
        except Exception:  # builtin-ok: a lookup that fails is a miss
            return None

    def put_group(self, key: str, settled: list) -> None:
        """Keep the group's settled facets, then what each member wrote of them."""
        try:
            npz_store.save(self._path(key), encode([(dict(x), {}) for x in settled]), self._tracker, "a facet store entry")
        except Exception:  # builtin-ok: a value the store cannot keep, or a store that fails: not stored
            pass

    def get(self, key: str, plugin, inputs: Mapping) -> dict | None:
        """The written facets stored under `key` whose coupled inputs are each within their facet's `tol` of
        `inputs`' (the same missing entries, texts and all), the nearest such slot (by its largest difference over
        its facet's `tol`, the newest of equals); else None. A damaged or unreadable entry is a miss."""
        try:
            data = npz_store.load(self._path(key))
            slots = decode(data) if data is not None else None
            best, found = float("inf"), None
            for written, coupled in reversed(slots or []):
                if set(written) != set(plugin.writes):
                    continue
                if any(f not in inputs for f in coupled):
                    continue
                gaps = [(distance(inputs[f], coupled[f]), facet_named(f).tol) for f in coupled]
                if any(d > tol for d, tol in gaps):
                    continue
                score = max((d / tol if tol > 0 else 0.0 for d, tol in gaps), default=0.0)
                if score < best:
                    best, found = score, written
            return found
        except Exception:  # builtin-ok: a lookup that fails is a miss
            return None

    def put(self, key: str, plugin, written: Mapping, inputs: Mapping) -> None:
        """Store `written` under `key`, with the coupled inputs' values: a plugin with none keeps one slot, one with
        some up to `SLOTS`, the newest last. Skipped for a value the store cannot keep, and once a kit that `base`
        lacks has loaded."""
        if outside() != self._kits:
            return
        try:
            coupled = {r.facet: inputs[r.facet] for r in plugin.reads if isinstance(r, Coupled) and r.facet in inputs}
            slots = []
            if coupled:
                data = npz_store.load(self._path(key))
                slots = [s for s in (decode(data) or []) if set(s[1]) == set(coupled)
                         and not all(within(coupled[f], s[1][f], 0.0) for f in coupled)] if data is not None else []
            slots = [*slots, (dict(written), coupled)][-SLOTS:]
            npz_store.save(self._path(key), encode(slots), self._tracker, "a facet store entry")
        except Exception:  # builtin-ok: a value the store cannot keep, or a store that fails: not stored
            pass

    def after_run(self) -> None:
        """Once a run is done: collect the store when this run's writes may have taken it over its cap."""
        if self.directory is None:
            return
        sentinel, dirs, suffixes = self.shared or (store_gc.sentinel_of(self.directory), [self.directory], SUFFIX)
        self._tracker.after_stores(sentinel, dirs, suffixes, self.cap)


# --- `aicad cache` ------------------------------------------------------------------------------------------------


def info(directory: Path) -> "store_gc.Scan":
    return store_gc.scan([Path(directory)], SUFFIX)


def clear(directory: Path) -> "store_gc.Collected":
    done = store_gc.clear([Path(directory)], SUFFIX)
    store_gc._unlink(store_gc.sentinel_of(Path(directory)))
    return done


__all__ = ["COUNTS", "FacetStore", "LOG_ENV", "FacetUnkeyable", "canon", "decode", "encode", "pack", "plugin_key",
           "reset_counts", "solve_count", "storable", "unpack", "value_digest", "within"]
