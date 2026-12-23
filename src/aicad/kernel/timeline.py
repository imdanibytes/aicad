"""A part's timeline as data: each step's key, and the saved steps a build resumes from.

A part's cache key (`aicad.cache.part_key`) covers its source text, so any edit to its file, or to a file it imports,
runs every feature again. A step's key covers what the kernel is given: the features recorded up to it, by value
(`canon`), the profile and what the part inherits. Two builds whose timelines start alike share those keys, whatever
changed in the text, so a build resumes from the last step they share (`Timeline.resume`).

A step is saved (`Timeline.done`) when `EVERY` seconds of work passed since the last one saved, at the step before the
first one that differs from the part's last build (the feature being worked on: the next edit to it resumes right
there), and at the end. A feature whose inputs are not plain data (a function, a shape) has no key, nor has any after
it: they are run, never resumed. A part whose whole timeline takes under `EVERY` saves nothing: running it again costs
less than its files would."""
import dataclasses
import hashlib
import json
import time

from aicad.cache import Unkeyable, _profile_dump, _versions, inherited, kit_sources, plain_key
from aicad.core.graph import Feature, ModelError, Node, Ref, SelectorRef
from aicad.core.part import Part
from aicad.core.placement import Placement
from aicad.core.sketch import Sketch
from aicad.kernel.serialize import dump_tagged, graph_paths, load_local
from aicad.kernel.evaluate import _own_body
from aicad.kernel.tagged import SavedStep, TaggedShape

EVERY = 0.5  # s of work between two saved steps
# what a feature holds for messages and bookkeeping, never read by the kernel
_ASIDE = frozenset({"_source", "_owner", "_name", "_frozen"})


def canon(value, part: Part) -> object:
    """`value`, one of a feature's inputs, as JSON-ready data: a node of `part` by its name, a face reference by its
    node's name, role, key and instance, a sketch or placement by what it says, anything else as `cache.plain_key`
    writes it; `Unkeyable` for the rest."""
    if isinstance(value, Ref):
        return ["ref", canon(value.node, part), value.role, canon(value.key, part), canon(value.index, part),
                canon(value.source, part), canon(value.direction, part) if isinstance(value, SelectorRef) else None]
    if isinstance(value, Node):
        if value.owner is not part and not _origin_of(value, part):
            raise Unkeyable(f"{value} belongs to another part")
        return ["node", type(value).__name__, value.name]
    if isinstance(value, (tuple, list)):
        return [type(value).__name__, [canon(v, part) for v in value]]
    if isinstance(value, dict):
        rows = [[canon(k, part), canon(v, part)] for k, v in value.items()]
        return ["dict", sorted(rows, key=lambda row: json.dumps(row[0], sort_keys=True))]
    if type(value).__module__ == "numpy":
        return ["numpy", str(value.dtype), list(value.shape), hashlib.sha256(value.tobytes()).hexdigest()]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        aside = {"source"} if isinstance(value, (Placement, Sketch)) else set()  # the user's line, for messages
        return ["data", f"{type(value).__module__}.{type(value).__qualname__}",
                [[f.name, canon(getattr(value, f.name), part)] for f in dataclasses.fields(value) if f.name not in aside]]
    return plain_key(value, "a feature input")


def _origin_of(node: Node, part: Part) -> bool:
    return node is part.__dict__.get("origin") or getattr(node, "part", None) is part


def feature_data(feature: Feature, part: Part) -> list:
    """What `feature` tells the kernel, as data: its class (aicad's own: a class of the user's may hold code), its name
    (its faces are tagged by it) and its inputs."""
    kind = type(feature)
    if not kind.__module__.startswith("aicad."):
        raise Unkeyable(f"{kind.__qualname__} is not one of aicad's features")
    inputs = {k: v for k, v in vars(feature).items() if k not in _ASIDE}
    return [f"{kind.__module__}.{kind.__qualname__}", feature.name, canon(inputs, part)]


def _digest(*rows) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def step_keys(part: Part, profile, memo: dict | None = None) -> list[str]:
    """The key after each feature of `part` (recorded), in order, up to the first that has none."""
    keys: list[str] = []
    try:
        key = _digest("steps", _versions(), kit_sources(memo), _profile_dump(profile), inherited(part, profile),
                      sorted(map(list, part.__dict__.get("_data_deps", ()))))
        for feature in part.features:
            key = _digest(key, feature_data(feature, part))
            keys.append(key)
    except Unkeyable:
        pass
    return keys


def _written(step: SavedStep, path_of) -> bytes:
    local = step.local
    rows = [dump_tagged(local.body, path_of, local.datums, local.roles, local.notes, local.tools, local.drilled,
                        local.points, consumed=True),
            *(dump_tagged(body, path_of, consumed=True) for body in step.apart.values())]
    head = json.dumps({"sizes": [len(row) for row in rows], "apart": [path_of(f) for f in step.apart],
                       "homes": [[path_of(f), h and path_of(h)] for f, h in step.homes.items()]}).encode()
    return b"".join([len(head).to_bytes(8, "big"), head, *rows])


def _read(data: bytes, node_of) -> SavedStep:
    at = 8 + int.from_bytes(data[:8], "big")
    head, bodies = json.loads(data[8:at]), []
    for size in head["sizes"]:
        bodies.append(load_local(data[at:at + size], node_of))
        at += size
    return SavedStep(bodies[0], {node_of(f): b.body for f, b in zip(head["apart"], bodies[1:])},
                     {node_of(f): h and node_of(h) for f, h in head["homes"]})


@dataclasses.dataclass
class Timeline:
    """One build of `part` against `cache`: where it resumes and which steps it saves."""

    part: Part
    cache: object
    keys: list[str]
    slot: str  # where the part's keys of its last build are kept
    shared: int  # how many steps it shares with that build
    whole: str | None = None  # every step and what the ports are on: a build with the same made the same body
    made: str | None = None  # the entry the last build kept its finished body in, if it was the same whole
    resumed: int = 0  # how many steps were not run
    _since: float = 0.0
    _spent: float = 0.0  # s of work since the build started or resumed

    @classmethod
    def of(cls, part: Part, cache, profile, memo: dict | None = None) -> "Timeline":
        keys = step_keys(part, profile, memo)
        slot = _digest("steps kept", type(part).__module__, type(part).__qualname__, part.path)
        last = json.loads(cache.get(slot) or b"{}")
        before = last.get("keys", [])
        ports = sorted(str(port.ref) for port in part.ports.values() if port.via is None and port.kind == "face")
        whole = _digest(keys[-1], ports) if len(keys) == len(part.features) else None
        shared = next((i for i, (a, b) in enumerate(zip(keys, before)) if a != b), min(len(keys), len(before)))
        return cls(part, cache, keys, slot, shared, whole, last.get("made") if whole == last.get("whole") else None)

    def again(self, key: str) -> bool:
        """Whether the finished body is the last build's, now the entry `key` too, byte for byte: a body read back and
        written again may differ in the sign of a zero, and what is keyed by its bytes would be measured again."""
        data = None if self.whole is None or self.made is None else self.cache.get(self.made)
        if data is None:
            return False
        self.cache.put(key, data)
        self.kept(key)
        return True

    def to(self, feature: Feature) -> "Timeline":
        """The timeline up to `feature`."""
        return dataclasses.replace(self, keys=self.keys[:self.part.features.index(feature) + 1])

    def resume(self) -> SavedStep | None:
        """The state after the last saved step, its count in `resumed`; None when the build starts at the first."""
        self._since = time.process_time()
        for n in range(len(self.keys), 0, -1):
            data = self.cache.get(self.keys[n - 1])
            if data is None:
                continue
            try:
                step = _read(data, graph_paths(self.part)[1])
            except Exception:  # an unreadable entry is a miss, as `BuildCache.load` has it
                self.cache.discard(self.keys[n - 1])
                continue
            self.resumed, self._since = n, time.process_time()
            return step
        return None

    def done(self, n: int, step) -> None:
        """Step `n` (from 1) is done; `step()` is the `SavedStep` after it."""
        if n > len(self.keys):
            return
        since = time.process_time() - self._since
        if since < EVERY and (n not in (self.shared, len(self.keys)) or not self._slow(since)):
            return
        try:
            data = _written(step(), graph_paths(self.part)[0])
        except Exception:  # not every state can be written, as `BuildCache.store` has it
            return
        self.cache.put(self.keys[n - 1], data)
        self._spent += since
        self._since = time.process_time()

    def _slow(self, since: float) -> bool:
        """Whether the part is worth a file: it resumed from one, or has taken `EVERY`."""
        return self.resumed > 0 or self._spent + since >= EVERY

    def finished(self) -> None:
        if self._slow(time.process_time() - self._since):
            self.cache.put(self.slot, json.dumps({"keys": self.keys}).encode())

    def kept(self, key: str) -> None:
        """The finished body is kept in the entry `key`."""
        if self._slow(time.process_time() - self._since) or self.made is not None:
            self.cache.put(self.slot, json.dumps({"keys": self.keys, "whole": self.whole, "made": key}).encode())


def body_after(part: Part, feature: Feature, cache=None) -> TaggedShape:
    """The body `feature` worked on, as it stood when it was done, faces named as they were then: a casting before it
    is machined, a workpiece between two setups, a core before it is taken away. With a `cache`, from the nearest step
    a build saved."""
    part.record()
    if feature not in part.features:
        raise ModelError(f"{feature} is not one of {part.path or part}'s features", code="foreign-reference")
    timeline = None if cache is None else Timeline.of(part, cache, part.__dict__["_profile"]).to(feature)
    step = _own_body(part, timeline, until=feature)
    body = step.apart.get(step.homes.get(feature), step.local.body)
    if body is None:
        raise ModelError(f"{part.path or part} has no body yet after {feature}", code="needs-body", path=feature.path,
                         source=feature._source)
    return body
