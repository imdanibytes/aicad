"""A large assembly as definitions and occurrences: each different part or sub-assembly worked out once, in its own
frame, and every copy of it only a placement.

`aicad.kernel.evaluate` gives every copy of a part its own node, so whatever walks the tree costs what the copies
cost: a line of 3,000 parts of 7 kinds is linted 3,000 times. Here a `Definition` is one part key (`aicad.cache`: its
class, params, sources and children) and holds its evaluated body, its `Occurrence`s (a child's name, its definition
and where it stands) and its findings, all in its own frame. A design is then a graph of its definitions, the work of
a build is that of its different parts and of the different ways two of them meet, and an edit remakes the edited
definition and those that hold it.

- `compile_design(part, profile, cache)` is the `Compiled`. A pattern's copies are never recorded: they are the first
  by construction (one class, one set of params). A sub-assembly's copies placed one by one record their own level.
- `Definition.box` bounds it in its own frame; `Compiled.meeting(a, b, relative)` finds the leaf pairs of two placed
  definitions whose boxes meet, by descending both trees together, once per pair and relative place.
- `Compiled.findings()` are the body lints, `port-obstructed` and `parts-overlap`, each found once and told once with how
  many places it holds in (`Finding.count`). What it stores goes by definition key in a `Store`, so the next build
  reads what an edit left alone.

Not covered: the lints over a whole tree but those two, checks, per-instance overrides, an allow above the finding's
own definition. `docs/guide/assemblies.md` is about `aicad build`, which does not use this."""
import pickle
from dataclasses import dataclass, field, replace
from functools import cached_property
from pathlib import Path

import numpy as np
from OCP.gp import gp_Trsf

from aicad.cache import part_key
from aicad.core.part import Part
from aicad.diagnostics import Diagnostic
from aicad.kernel import overlaps
from aicad.kernel.boxes import overlapping_pairs
from aicad.kernel.evaluate import Built, evaluate
from aicad.kernel.lint import body_findings, body_lints
from aicad.kernel.port_lints import _forwards, _obstructed
from aicad.kernel.serialize import brep_digest
from aicad.profile import Profile

ROUND = 1e6  # a relative placement's entries to 1e-6 (mm, and unitless for the rotation), as `PlacedPairs`
IDENTITY = np.eye(4)


def matrix(trsf: gp_Trsf | None) -> np.ndarray:
    """A rigid placement as a 4 x 4 matrix (None: the identity)."""
    m = np.eye(4)
    if trsf is not None:
        for r in range(3):
            for c in range(4):
                m[r, c] = trsf.Value(r + 1, c + 1)
    return m


def trsf_of(m: np.ndarray) -> gp_Trsf:
    """The rigid placement of a 4 x 4 matrix (its rotation made exact, as OpenCascade asks)."""
    out = gp_Trsf()
    out.SetValues(*(float(v) for v in m[:3].ravel()))
    return out


def inverted(m: np.ndarray) -> np.ndarray:
    out = np.eye(4)
    out[:3, :3] = m[:3, :3].T
    out[:3, 3] = -m[:3, :3].T @ m[:3, 3]
    return out


def boxes_in(places: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """Boxes `(n, 6)`, each in its own frame, bounded by boxes in the frame `places` (`(n, 4, 4)`) puts them in."""
    centre, half = (boxes[:, :3] + boxes[:, 3:]) / 2, (boxes[:, 3:] - boxes[:, :3]) / 2
    c = np.einsum("nij,nj->ni", places[:, :3, :3], centre) + places[:, :3, 3]
    h = np.einsum("nij,nj->ni", np.abs(places[:, :3, :3]), half)
    return np.concatenate([c - h, c + h], axis=1)


class StandIn(Built):
    """A sub-assembly met before, not evaluated until something reads inside it: `make` evaluates it in its own
    frame (its own level only, its sub-assemblies stand-ins in turn)."""

    def __init__(self, part: Part, key: str | None, make, placement=None, within=None):
        vars(self).update(part=part, key=key, own_key=key, _make=make, placement=placement, within=within,
                          body=None, local_body=None, own=None, unit=None, whole=None, notes=())

    def __getattr__(self, name: str):
        if name.startswith("__") or name in Built.__dataclass_fields__ and name in vars(self):
            raise AttributeError(name)  # builtin-ok: the attribute protocol
        full = self._make()
        if self.placement is not None:
            full = full._carried(self.placement)
        for key, value in vars(full).items():
            vars(self).setdefault(key, value)
        try:
            return vars(self)[name]
        except KeyError:
            raise AttributeError(name) from None  # builtin-ok: the attribute protocol

    def _carried(self, trsf) -> "StandIn":
        return StandIn(self.part, self.key, self._make,
                       trsf if self.placement is None else trsf.Multiplied(self.placement), self.within)

    def moved(self, trsf) -> "StandIn":
        out = self._carried(trsf)
        vars(out)["within"] = trsf if self.within is None else trsf.Multiplied(self.within)
        return out


@dataclass(frozen=True)
class Finding:
    """One finding of a definition, at `path` below it, held in `count` places of the design."""

    path: str
    diagnostic: Diagnostic
    count: int = 1


@dataclass(eq=False)
class Definition:
    """One different part or sub-assembly. `built` is it evaluated in its own frame; `names`, `held` and `places` are
    its occurrences (a child's name, its definition, its 4 x 4 placement), empty for a leaf."""

    key: str
    part: Part
    built: Built
    box: np.ndarray | None  # (6,), None with no body anywhere in it
    names: list[str] = field(default_factory=list)
    held: list["Definition"] = field(default_factory=list)
    places: np.ndarray = field(default_factory=lambda: np.zeros((0, 4, 4)))

    @cached_property
    def count(self) -> int:
        """How many bodies it holds."""
        return (self.built.body is not None) + sum(d.count for d in self.held)

    @cached_property
    def shape(self) -> str:
        """Its body by what it is, not by what made it: an edit to its file that leaves the body alone keeps it."""
        return brep_digest(self.built.local_body.shape)

    @cached_property
    def index(self) -> dict[str, int]:
        return {name: i for i, name in enumerate(self.names)}

    @cached_property
    def boxes(self) -> np.ndarray:
        """Each occurrence's box in this definition's frame; a bodiless one's is inverted, and meets nothing."""
        empty = np.array([np.inf] * 3 + [-np.inf] * 3)
        out = np.tile(empty, (len(self.held), 1))
        solid = [i for i, d in enumerate(self.held) if d.box is not None]
        if solid:
            out[solid] = boxes_in(self.places[solid], np.array([self.held[i].box for i in solid]))
        return out

    def node(self, path: tuple) -> Built:
        """The evaluated node at `path` (names) below this definition, placed in its frame."""
        node = self.built
        for name in path:
            node = node.children[name]
        return node


class Store:
    """What was found, by the keys it depends on: in memory, and in one file when given one."""

    def __init__(self, file: Path | None = None):
        self.file, self.values, self.used = file, {}, {}
        if file is not None and file.exists():
            self.values = pickle.loads(file.read_bytes())

    def get(self, key, make):
        if key not in self.values:
            self.values[key] = make()
        self.used[key] = self.values[key]
        return self.used[key]

    def has(self, key) -> bool:
        return key in self.values

    def save(self) -> None:
        if self.file is not None:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            # a pair found clear is read only where its assembly changed, so an unread one is still wanted
            kept = {k: v for k, v in self.values.items() if k in self.used or k[0] == "clear"}
            self.file.write_bytes(pickle.dumps(kept))


def compile_design(part: Part, profile: Profile, cache, store: Store | None = None) -> "Compiled":
    """`part`'s definitions, evaluated under the active `profile`."""
    return Compiled(part, profile, cache, store or Store())


class Compiled:
    def __init__(self, part: Part, profile: Profile, cache, store: Store):
        self.profile, self.cache, self.store = profile, cache, store
        self.definitions: dict[str, Definition] = {}  # children before the assemblies that hold them
        self._memo: dict = {}  # `evaluate`'s and `part_key`'s, for this build
        self._levels: dict[str, Built] = {}
        self._meet: dict = {}
        self.booleans = 0
        self.top = self._assembly(part)

    # --- the graph ------------------------------------------------------------------------------------------------

    def key(self, part: Part) -> str:
        """`part`'s own key; a pattern's copy takes its first's, unrecorded."""
        first = self._first(part)
        if first is not part and id(part) not in self._memo:
            self._memo[id(part)] = (part, self.key(first))
        if id(part) not in self._memo:
            for child in part.children.values():
                self.key(child)
        key = part_key(part, self.profile, self._memo)
        return key if key is not None else f"unkeyed-{id(part)}"

    @staticmethod
    def _first(part: Part) -> Part:
        pattern = vars(part).get("_pattern")
        return part if pattern is None else pattern[0].instances[0]

    def _level(self, part: Part) -> Built:
        """`part` evaluated, its own level only: a sub-assembly's children stand in."""
        return evaluate(part, self.cache, _memo=self._memo, child_built=self._child)

    def _child(self, child: Part) -> Built:
        if self._first(child).children:
            return StandIn(child, self.key(child), lambda: self._level(child))
        return evaluate(child, self.cache, _memo=self._memo)

    def _assembly(self, part: Part) -> Definition:
        key = self.key(part)
        got = self.definitions.get(key)
        if got is not None:
            return got
        built = self._level(part)
        names, held, places = [], [], []
        for name, node in built.children.items():
            if node.part.kind == "tool":
                continue
            names.append(name)
            held.append(self._assembly(self._first(node.part)) if isinstance(node, StandIn) else self._leaf(node))
            places.append(matrix(node.placement))
        if not names:
            return self._leaf(built)
        out = Definition(key, part, built, None, names, held, np.array(places))
        solid = out.boxes[np.isfinite(out.boxes[:, 0])]
        if len(solid):
            out.box = np.concatenate([solid[:, :3].min(axis=0), solid[:, 3:].max(axis=0)])
        self.definitions[key] = out
        return out

    def _leaf(self, node: Built) -> Definition:
        """A part's definition by its effective key: cut or drilled by its assembly, it is another part."""
        key = node.key if node.key is not None else f"unkeyed-{id(node)}"
        got = self.definitions.get(key)
        if got is None:
            box = None
            if node.local_body is not None:
                lo, hi = overlaps._tight([node.local_body.shape])
                box = np.concatenate([lo[0], hi[0]])
            own = replace(node, body=node.local_body, placement=None, within=None)
            got = self.definitions[key] = Definition(key, node.part, own, box)
        return got

    def uses(self) -> dict[str, int]:
        """How many places each definition stands in."""
        out = {self.top.key: 1}
        for d in reversed(self.definitions.values()):  # an assembly before what it holds
            for child in d.held:
                out[child.key] = out.get(child.key, 0) + out.get(d.key, 0)
        return out

    # --- where two things meet ------------------------------------------------------------------------------------

    def meeting(self, a: Definition, b: Definition, relative: np.ndarray) -> list[tuple]:
        """The pairs of leaf paths `(in a, in b)` whose boxes overlap by more than `overlaps.TOUCH`, `b` standing at
        `relative` in `a`'s frame."""
        if a.box is None or b.box is None:
            return []
        key = (a.key, b.key, tuple(np.rint(relative[:3] * ROUND).astype(np.int64).ravel()))
        got = self._meet.get(key)
        if got is None:
            got = self._meet[key] = self._descend(a, b, relative)
        return got

    def _descend(self, a: Definition, b: Definition, relative: np.ndarray) -> list[tuple]:
        if not a.held and not b.held:
            return [((), ())]
        if a.held and (not b.held or a.count >= b.count):  # open the larger
            other = boxes_in(relative[None], b.box[None])
            return [((a.names[i], *p), q) for i, _ in overlapping_pairs_of(a.boxes, other)
                    for p, q in self.meeting(a.held[i], b, inverted(a.places[i]) @ relative)]
        other = boxes_in(inverted(relative)[None], a.box[None])
        return [(p, (b.names[i], *q)) for i, _ in overlapping_pairs_of(b.boxes, other)
                for p, q in self.meeting(a, b.held[i], relative @ b.places[i])]

    # --- what is wrong with it -----------------------------------------------------------------------------------

    def findings(self) -> list[Finding]:
        """Every finding of every definition, with how many places it holds in."""
        uses, lints, out = self.uses(), body_lints(), []
        for d in self.definitions.values():
            own = self.store.get(("part", d.key), lambda d=d: self._of_part(d, lints))
            out += [replace(f, count=uses.get(d.key, 0)) for f in own]
            if d.held:
                met = self.store.get(("assembly", d.key), lambda d=d: self._ports(d) + self._overlaps(d))
                out += [replace(f, count=uses.get(d.key, 0)) for f in met]
        self.store.save()
        return out

    def _of_part(self, d: Definition, lints: dict) -> list[Finding]:
        if d.held:
            return []
        found = body_findings(d.built, self.profile, lints)
        for port in d.part.ports.values():
            if port.via is None and port.kind == "face" and d.built.local_body is not None:
                found += _obstructed(d.built, port, [])
        return [Finding("", _plain(x)) for x in found]

    def _ports(self, d: Definition) -> list[Finding]:
        """`port-obstructed` again on each port of a direct child something of `d` is joined to: its mates may clear
        what stands on the face."""
        out, by_part = [], {id(node.part): node for node in d.built.children.values()}
        ends = [(x, y) for j in d.part.joints for x, y in ((j.anchor, j.moving), (j.moving, j.anchor))]
        ends += [(vars(c)["_placement"].ref, c) for c in d.part.children.values()
                 if vars(c).get("_placement") is not None]
        for name, node in d.built.children.items():
            if isinstance(node, StandIn) or node.local_body is None:
                continue
            for port in node.part.ports.values():
                if port.via is not None or port.kind != "face":
                    continue
                mates = [by_part[id(o)] for x, y in ends if _forwards(x, port)
                         and id(o := getattr(y, "owner", None) if not isinstance(y, Part) else y) in by_part]
                if mates:
                    out += [Finding(name, _plain(x)) for x in _obstructed(node, port, mates)]
        return out

    def _overlaps(self, d: Definition) -> list[Finding]:
        """`parts-overlap` between any two bodies whose nearest common assembly is `d`."""
        pairs = []
        for i, j in overlapping_pairs(np.nan_to_num(d.boxes, posinf=1e300, neginf=-1e300), tol=-overlaps.TOUCH):
            relative = inverted(d.places[i]) @ d.places[j]
            pairs += [((d.names[i], *p), (d.names[j], *q), d.held[i], d.held[j], relative, p, q)
                      for p, q in self.meeting(d.held[i], d.held[j], relative)]
        related, out = {}, []
        for left, right, da, db, relative, p, q in pairs:
            (ka, ma), (kb, mb) = _leaf_at(da, p), _leaf_at(db, q)
            rel = inverted(ma) @ relative @ mb
            like = (ka.shape, kb.shape, tuple(np.rint(rel[:3] * ROUND).astype(np.int64).ravel()))
            if self.store.has(("clear", like)):  # two shapes so placed are clear whatever holds them
                continue
            a, b = d.node(left), d.node(right)
            if overlaps._left_out(a.part) or overlaps._left_out(b.part) or overlaps._exempt(d.built, a.part, b.part):
                continue
            lo, hi = overlaps._tight([a.body.shape, b.body.shape])
            if (np.minimum(hi[0], hi[1]) - np.maximum(lo[0], lo[1])).min() <= overlaps.TOUCH:
                self.store.get(("clear", like), float)
                continue
            shapes = tuple(overlaps._read(d.built, x.part, y.part, x.body.shape) for x, y in ((a, b), (b, a)))
            self.booleans += 1
            pair = left[0], right[0]
            if pair not in related:  # what the two children say of each other: the rest of `d` is not opened for it
                two = replace(d.built, children={name: d.built.children[name] for name in pair})
                related[pair] = two, overlaps._Related(two)
            got = overlaps._finding(related[pair][0], a, b, shapes, related[pair][1])
            if isinstance(got, float):
                if shapes == (a.body.shape, b.body.shape):  # a member is read less what sits on it here
                    self.store.get(("clear", like), lambda got=got: got)
            elif got is not None:
                out.append(Finding(" and ".join((".".join(left), ".".join(right))), _plain(got)))
        return out


def _leaf_at(d: Definition, path: tuple) -> tuple[Definition, np.ndarray]:
    at = IDENTITY
    for name in path:
        i = d.index[name]
        at, d = at @ d.places[i], d.held[i]
    return d, at


def _plain(d: Diagnostic) -> Diagnostic:
    """`d` without the nodes it flags, so it can be stored."""
    return replace(d, flags=frozenset())


def overlapping_pairs_of(boxes: np.ndarray, one: np.ndarray) -> list[tuple[int, int]]:
    """`(i, 0)` for each of `boxes` that overlaps box `one` by more than `overlaps.TOUCH`."""
    depth = np.minimum(boxes[:, 3:], one[:, 3:]) - np.maximum(boxes[:, :3], one[:, :3])
    return [(int(i), 0) for i in np.nonzero((depth > overlaps.TOUCH).all(axis=1))[0]]
