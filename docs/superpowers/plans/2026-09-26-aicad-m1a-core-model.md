# aicad Milestone 1a: Core Model — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the milestone 0 tag-tracking kernel into a usable modelling core: structured tags that point at feature-graph objects, a hardened and fuzz-tested kernel, unit-aware parameters, the `Part` DSL (features, refs, ports, `mate`, encapsulation), and an evaluator that builds DSL parts into tagged geometry.

**Architecture:** Three layers, dependencies pointing down:
- `aicad.core` is pure Python. It records a feature graph when `build()` runs and never touches geometry.
- `aicad.kernel` is the only code that imports OCP. It evaluates the graph with tagged ops, where tags point at graph *nodes* (by identity) and optionally carry a `source`.
- `aicad.refs` is pure Python. It resolves tags to face sets with cardinality errors.

Paths like `bracket.base.top` are only the display form of a tag (spec §5.2).

**Tech Stack:** Python ≥3.12, uv, build123d ≥0.13 (for its OCP/OCCT 8 bindings), pytest, Hypothesis ≥6.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. The relevant sections are §3 (Part), §5.2 (tag representation), §5.5 (kernel error codes), §8.7 (fuzzing), and §10 (the 1a scope and milestone 0 carry-overs).

**Status:** Every code block in this plan was run on 2026-09-26. The plan was replayed task by task onto a fresh checkout of `master` at `da97b25` (after the review and fuzz fixes of Task 2), and the full suite passed after every task. The pass counts below are measured, not estimated. Mutation checks confirmed that the tests catch three deliberate breakages: removing the mate transform, removing the encapsulation check, and removing shell blend-face tags.

**What fuzzing found while this plan was being written** (every case is now a named regression test in Task 2):
1. Shell can return an **invalid solid while reporting success** (10 mm cube with a hole, shelled from below).
2. A cut or fuse that changes nothing was silent. It is now a `no-effect` error.
3. A second fillet running into a first one makes OCCT generate a face from an edge *that was not filleted*. That face was left untagged.
4. Shell generates rounded inner faces from concave *edges*, which were also untagged.
5. A raw OCCT `Standard_Failure` escaped from Shell's history queries, after the build step had succeeded.
6. A second shell, open at the first shell's inner floor, produced an **inside-out solid with negative volume** that `BRepCheck` still called valid. Every op now requires a positive-volume result.
7. Primitives with non-positive sizes: OCCT raises on some (e.g. a negative box dimension) but **silently builds a degenerate shape** for others (e.g. a zero-radius cylinder). Primitives now validate their sizes.
8. A **segfault inside OCCT**, which is deterministic: filleting a thin-walled shell at a radius close to the wall thickness crashes `BRepFilletAPI_MakeFillet::Build`. No Python code can catch this. It is recorded as a strict-xfail subprocess test (`test_known_crashes.py`) until crash isolation lands in milestone 1c (spec §5.6).

A setup bug also surfaced: registering a Hypothesis profile named `"default"` mutates Hypothesis's built-in default, so the long `fuzz` profile inherited `derandomize=True` and ignored `--hypothesis-seed`. The profiles are now `ci` (loaded by default) and `fuzz` (with `derandomize=False` set explicitly).

## Global Constraints

- `requires-python = ">=3.12"`. Dependencies: `build123d>=0.13`; dev dependencies `pytest>=8` and `hypothesis>=6`. Run everything with `uv run`.
- **Only `src/aicad/kernel/` may import `OCP`.** `src/aicad/refs/` and `src/aicad/core/` are pure Python.
- **OCP 8 naming:** most static methods have **no** `_s` suffix (`TopoDS.Face`, `TopoDS.Edge`, `TopoDS.Vertex`), but some keep it (`BRepGProp.SurfaceProperties_s`, `BRepGProp.VolumeProperties_s`, `TopExp.MapShapes_s`, `TopExp.MapShapesAndAncestors_s`, `BRepBndLib.Add_s`). Collections live in `OCP.collections`, e.g. `List_TopoDS_Shape` and `IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher`. `Bnd_Box.Get()` is broken in these bindings; use `CornerMin()` and `CornerMax()` instead.
- **`TopoDS_Face.__eq__` is object identity.** Compare faces with `IsSame`: use `FaceKey`, or an `IndexedMap` for deduplication. Never deduplicate by raw `hash()`.
- **Python 3.14 evaluates annotations lazily.** Read class annotations with `inspect.get_annotations(cls)`, never `cls.__dict__["__annotations__"]`.
- **Box role convention (ours, not OCCT's):** top +Z, bottom −Z, front −Y, back +Y, left −X, right +X, in the box's local frame.
- **Face frame convention:** `n` is the outward normal; `v` is world +Z projected onto the face, or world +Y for horizontal faces; `u = v × n`.
- **Deterministic tests:** randomized sweeps use `random.Random(<fixed string seed>)`. The default Hypothesis profile is `derandomize=True`.
- Kernel ops never let a raw OCCT exception escape. They raise `KernelOpError(feature, message, code)` with `code` set to `"feature-failed"` or `"no-effect"`. A segfault inside OCCT cannot be caught in-process; see `test_known_crashes.py` and spec §5.6.
- Never register a Hypothesis profile named `"default"`.
- Commit after every task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Deviations from the spec's carry-over list (§10)

- **"Reject duplicate feature identities on `union()`"** is handled at *registration* instead. `Part.__setattr__` raises `DuplicateNameError` when a name is reassigned or a feature is assigned twice. Features are also compared by object identity, so two different features can never collide in a table. A check inside `union()` would wrongly reject legitimate cases, such as several hole tools that belong to one `Holes` feature.

## File Structure

```
src/aicad/__init__.py           public DSL: `from aicad import *` (Task 6)
src/aicad/refs/tags.py          Tag(feature, role, source), between(), TagTable (Task 1)
src/aicad/refs/faceset.py       FaceSet, resolve(), reference diagnostics (Task 1)
src/aicad/kernel/faces.py       FaceKey, IsSame-deduped iteration, geometry queries, bounds, shared_edges (Tasks 2, 5)
src/aicad/kernel/tagged.py      TaggedShape, KernelOpError(code) (Task 2)
src/aicad/kernel/history.py     propagate() (Task 2)
src/aicad/kernel/ops.py         box, cylinder, cut, fuse, fillet, shell, compound, moved (Tasks 2, 5)
src/aicad/kernel/frames.py      Frame, face_frame(), mate_transform() (Task 5)
src/aicad/kernel/evaluate.py    Built, evaluate() (Task 5)
src/aicad/core/units.py         Quantity, mm/cm/inch/deg, Length/Angle markers (Task 3)
src/aicad/core/graph.py         Node, Ref, Feature, ModelError, EncapsulationError (Task 4)
src/aicad/core/features.py      Box, Cylinder, Holes, Fillet, Shell (Task 4)
src/aicad/core/part.py          Part, Port, Mate, mate(), ParamError, DuplicateNameError (Task 4)
examples/wall_bracket.py        worked example (Task 6)
tests/conftest.py               Hypothesis profiles (Task 2)
tests/kernel/invariants.py      reusable post-op invariants (Task 2)
```

Every step below gives **complete file contents**. Where a task changes an existing file, replace the whole file with the block shown.

---

### Task 1: Tags that point at identities and carry a source

**Files:**
- Replace: `src/aicad/refs/tags.py`
- Replace: `src/aicad/refs/faceset.py`
- Test: `tests/refs/test_tags.py`

**Interfaces:**
- Produces:
  - `Tag(feature: Hashable, role: str, source: Tag | tuple[Tag, ...] | None = None)`: frozen and hashable, but **no longer orderable** (`order=True` is removed). `str()` renders as `feature.role[source, ...]`.
  - `between(a: Tag, b: Tag) -> tuple[Tag, Tag]`: an order-independent pair, sorted by `str`.
  - `TagTable.last_change` values are now any `Hashable` (feature identities). `advance()` re-attributes a tag that reappears after being consumed.
  - `ReferenceCardinalityError.cause` is any `Hashable`, rendered with `str()`.

**Why:** This is the representation decided in spec §5.2. Kernel code and the milestone 0 tests still pass plain strings as features, which remain valid hashables, so nothing else changes in this task.

- [ ] **Step 1: Write the failing tests**

`tests/refs/test_tags.py`:
```python
from aicad.refs.tags import Tag, TagTable, between

TOP = Tag("base", "top")
SIDE = Tag("base", "side")


def test_tag_str_is_dotted_path():
    assert str(TOP) == "base.top"


def test_advance_records_feature_when_count_changes():
    before = TagTable({"f1": frozenset({TOP}), "f2": frozenset({SIDE})})
    after = before.advance({"a": frozenset({TOP}), "b": frozenset({TOP}), "f2": frozenset({SIDE})}, "slot")
    assert after.count(TOP) == 2
    assert after.last_change == {TOP: "slot"}


def test_advance_keeps_previous_attribution_when_count_unchanged():
    before = TagTable({"f1": frozenset({TOP})}, {TOP: "old"})
    after = before.advance({"g1": frozenset({TOP})}, "fillet")
    assert after.last_change == {TOP: "old"}


def test_consumed_tag_stays_known():
    after = TagTable({"f1": frozenset({TOP})}).advance({}, "slab")
    assert after.is_known(TOP)
    assert after.last_change[TOP] == "slab"


def test_union_merges_faces_and_attribution():
    a = TagTable({"f1": frozenset({TOP})}, {TOP: "x"})
    b = TagTable({"f2": frozenset({SIDE})})
    u = a.union(b)
    assert set(u.faces) == {"f1", "f2"} and u.last_change == {TOP: "x"}


def test_tag_with_source_renders_in_brackets():
    inner = Tag("shell", "inner", Tag("base", "bottom"))
    assert str(inner) == "shell.inner[base.bottom]"


def test_tag_with_pair_source_renders_both():
    face = Tag("round", "face", (Tag("base", "front"), Tag("base", "top")))
    assert str(face) == "round.face[base.front, base.top]"


def test_between_is_order_independent():
    a, b = Tag("base", "top"), Tag("base", "front")
    assert between(a, b) == between(b, a) == (b, a)


def test_tags_with_different_sources_are_distinct():
    assert Tag("shell", "inner", TOP) != Tag("shell", "inner", SIDE)


def test_advance_reattributes_tag_that_reappears_after_consumption():
    consumed = TagTable({"f1": frozenset({TOP})}).advance({}, "slab")
    back = consumed.advance({"g1": frozenset({TOP})}, "patch")
    assert back.last_change[TOP] == "patch"
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/refs/test_tags.py`
Expected: collection error, `ImportError: cannot import name 'between' from 'aicad.refs.tags'`

- [ ] **Step 3: Implement**

`src/aicad/refs/tags.py`:
```python
"""Tags name faces by the feature that made them and their semantic role.

This module is pure Python. Face keys are opaque hashables supplied by the kernel.
"""
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Tag:
    """`feature` is any hashable identity: a feature-graph node in the DSL,
    or a plain string in kernel-level tests. `source` records which tag(s) a
    derived face came from, e.g. a shell's inner face or a fillet between two
    faces; it is data, never concatenated into the role."""

    feature: Hashable
    role: str
    source: "Tag | tuple[Tag, ...] | None" = None

    def __str__(self) -> str:
        base = f"{self.feature}.{self.role}"
        if self.source is None:
            return base
        sources = self.source if isinstance(self.source, tuple) else (self.source,)
        return f"{base}[{', '.join(map(str, sources))}]"


def between(a: Tag, b: Tag) -> tuple[Tag, Tag]:
    """Canonical (order-independent) source for a face lying between two faces."""
    return tuple(sorted((a, b), key=str))


@dataclass(frozen=True)
class TagTable:
    """Which faces carry which tags, plus which feature last changed each tag's face count."""

    faces: Mapping[Hashable, frozenset[Tag]] = field(default_factory=dict)
    last_change: Mapping[Tag, Hashable] = field(default_factory=dict)

    def faces_with(self, tag: Tag) -> list[Hashable]:
        return [key for key, tags in self.faces.items() if tag in tags]

    def count(self, tag: Tag) -> int:
        return len(self.faces_with(tag))

    def all_tags(self) -> set[Tag]:
        return {tag for tags in self.faces.values() for tag in tags}

    def is_known(self, tag: Tag) -> bool:
        return tag in self.all_tags() or tag in self.last_change

    def union(self, other: "TagTable") -> "TagTable":
        return TagTable({**self.faces, **other.faces}, {**self.last_change, **other.last_change})

    def advance(self, new_faces: Mapping[Hashable, frozenset[Tag]], feature: Hashable) -> "TagTable":
        """Return the table after `feature` ran, recording `feature` for every
        already-known tag whose face count changed (split, merge-away,
        consumed, or reappearing after being consumed)."""
        after = TagTable(dict(new_faces))
        last_change = dict(self.last_change)
        for tag in self.all_tags() | set(self.last_change):
            if after.count(tag) != self.count(tag):
                last_change[tag] = feature
        return TagTable(after.faces, last_change)
```

`src/aicad/refs/faceset.py`:
```python
"""Resolving tags to sets of faces, with explicit cardinality."""
from collections.abc import Hashable, Iterator
from dataclasses import dataclass

from aicad.refs.tags import Tag, TagTable


class ReferenceDiagnostic(Exception):
    """Base class for reference diagnostics. `code` is the diagnostic code."""

    code = "reference"


class UnknownReferenceError(ReferenceDiagnostic):
    code = "unknown-reference"

    def __init__(self, ref: Tag):
        self.ref = ref
        super().__init__(f"{ref}: no feature ever produced this reference")


class ReferenceCardinalityError(ReferenceDiagnostic):
    code = "reference-cardinality"

    def __init__(self, ref: Tag, expected: int, actual: int, cause: Hashable | None):
        self.ref, self.expected, self.actual, self.cause = ref, expected, actual, cause
        noun = "face" if expected == 1 else "faces"
        msg = f"{ref}: expected {expected} {noun}, got {actual}"
        if cause is not None:
            verb = "consumed by" if actual == 0 else "split by" if actual > expected else "changed by"
            msg += f" ({verb} '{cause}')"
        super().__init__(msg)


@dataclass(frozen=True)
class FaceSet:
    ref: Tag
    keys: tuple[Hashable, ...]
    cause: Hashable | None

    def __len__(self) -> int:
        return len(self.keys)

    def __iter__(self) -> Iterator[Hashable]:
        return iter(self.keys)

    def one(self) -> Hashable:
        if len(self.keys) != 1:
            raise ReferenceCardinalityError(self.ref, 1, len(self.keys), self.cause)
        return self.keys[0]


def resolve(table: TagTable, ref: Tag) -> FaceSet:
    if not table.is_known(ref):
        raise UnknownReferenceError(ref)
    return FaceSet(ref, tuple(table.faces_with(ref)), table.last_change.get(ref))
```

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: `153 passed`

- [ ] **Step 5: Commit**

```bash
git add src/aicad/refs/tags.py src/aicad/refs/faceset.py tests/refs/test_tags.py
git commit -m "feat(refs): tags point at identities and carry a source"
```

---

### Task 2: Kernel hardening, milestone 0 carry-overs, chained tests, and fuzzing

**Files:**
- Replace: `src/aicad/kernel/faces.py`
- Replace: `src/aicad/kernel/tagged.py`
- Replace: `src/aicad/kernel/history.py`
- Replace: `src/aicad/kernel/ops.py`
- Test: `tests/conftest.py`
- Test: `tests/kernel/invariants.py`
- Test: `tests/kernel/test_ops_hardening.py`
- Test: `tests/kernel/test_chains.py`
- Test: `tests/kernel/test_fuzz_ops.py`
- Test: `tests/kernel/test_failures.py`
- Test: `tests/kernel/test_known_crashes.py`
- Test: `tests/kernel/scenarios.py`

**Interfaces:**
- Consumes: `Tag`, `between`, `TagTable` (Task 1).
- Produces:
  - `faces.py`:
    - `vertices_of(shape)`
    - `bounds(shape) -> (xmin, ymin, zmin, xmax, ymax, zmax)`
    - `volume(shape)`
    - `faces_of`, `edges_of` and `edges_of_keys` now deduplicate with `IsSame`.
  - `KernelOpError(feature: Hashable, message: str, code: str = "feature-failed")` with `.feature` and `.code`.
  - Every op's last parameter is now `feature: Hashable`, renamed from `path: str`:
    - `box(feature, dx, dy, dz, at=(0,0,0), frame: gp_Ax2 | None = None)`
    - `cylinder(feature, r, h, at=(0,0,0), axis=(0,0,1), side_role="side")`
    - `cut(target, tool, feature)`, `fuse(a, b, feature)`
    - `fillet(target, edges, r, feature)`, `shell(target, openings, thickness, feature)`
  - `TaggedShape.ref(feature, role, source=None)`.
  - New derived tags:
    - Fillet: `Tag(f, "faces")` on every new face, plus `Tag(f, "face", between(A, B))` on faces that round the A|B edge.
    - Shell: `Tag(f, "inner", <source tag>)` for offset walls, `Tag(f, "inner", between(A, B))` for rounded concave-edge faces, a plain `Tag(f, "inner")` for faces generated from vertices, and `Tag(f, "rim")`.
  - Ops validate their inputs and results:
    - `box`/`cylinder` reject non-positive sizes (`feature-failed`, "sizes must be positive").
    - An invalid solid, or one with non-positive volume, raises `feature-failed`.
    - An unchanged volume raises `no-effect`.
    - Every OCCT call in every op, primitives included, runs inside `_kernel_errors`.
  - `tests/kernel/invariants.py`: `assert_all_faces_tagged`, `assert_planes_preserved`, `assert_volume(before, after, "down"|"up"|"changed")`.
  - `tests/kernel/test_fuzz_ops.py`: `run_program(program)` and `REGRESSIONS`.
  - `tests/kernel/test_known_crashes.py`: `run_in_subprocess(program)`, plus one strict-xfail segfault reproducer.
  - Hypothesis profiles: `ci` (loaded by default: 25 examples, derandomized) and `fuzz` (1000 examples, random).

**Why:** These tests encode the final review's findings and everything fuzzing found (see the Status notes at the top). The RED step for this task is an `ImportError`, because the tests use the new `bounds()` helper. The *behavioural* failures these tests guard against are the fuzz findings listed above; `REGRESSIONS` in `test_fuzz_ops.py` replays each one.

Long fuzz run, on demand; this is not part of the normal suite:
```bash
AICAD_FUZZ_TRACE=1 uv run pytest -q -s tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz --hypothesis-seed=<n>
```
Each seed explores different programs; omit `--hypothesis-seed` for a fresh random run. If a new failure appears, add its minimized program to `REGRESSIONS` before fixing it. If it is a segfault (exit code −11), take the last `PROGRAM` line from the trace and add it to `test_known_crashes.py`.

- [ ] **Step 1: Add the dependency**

```bash
uv add --dev "hypothesis>=6"
```

- [ ] **Step 2: Write the failing tests**

`tests/conftest.py`:
```python
"""Hypothesis profiles. `ci` (loaded by default) is small and derandomized so
the normal suite stays fast and deterministic (spec §5.4); `fuzz` is a long
random hunt, different on every run unless `--hypothesis-seed` is given:

    uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz

Do not register a profile named "default": that mutates Hypothesis's built-in
default, which every other profile then inherits (e.g. derandomize=True).
"""
from hypothesis import HealthCheck, settings

settings.register_profile(
    "ci", max_examples=25, deadline=None, derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "fuzz", max_examples=1000, deadline=None, derandomize=False,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("ci")
```

`tests/kernel/invariants.py`:
```python
"""Generic invariants that must hold after any tagged op, for any inputs."""
import pytest

from aicad.kernel.faces import centroid, is_planar, plane_normal, volume


def assert_all_faces_tagged(part):
    for key, tags in part.table.faces.items():
        assert tags, f"face at {centroid(key.face)} has no tags"


def _planes(part, tag):
    """(normal, offset) of every planar face carrying `tag`."""
    planes = []
    for key in part.table.faces_with(tag):
        if is_planar(key.face):
            n = plane_normal(key.face)
            planes.append((n, sum(a * b for a, b in zip(n, centroid(key.face)))))
    return planes


def _same_plane(p, q, tol=1e-6):
    (n1, d1), (n2, d2) = p, q
    return all(abs(a - b) <= tol for a, b in zip(n1, n2)) and abs(d1 - d2) <= tol * max(1.0, abs(d1))


def assert_planes_preserved(before, after):
    """No surviving tag may jump to a different plane: a tagged planar face
    can shrink or split, but its plane (normal + offset) is fixed."""
    for tag in before.table.all_tags() & after.table.all_tags():
        old, new = _planes(before, tag), _planes(after, tag)
        if old:
            for plane in new:
                assert any(_same_plane(plane, o) for o in old), f"{tag} moved from {old} to {plane}"


def assert_volume(before, after, direction):
    """`direction` is "down", "up", or "changed" (either way, e.g. a fillet
    that rounds both convex and concave edges)."""
    change = volume(after.shape) - volume(before.shape)
    expected = {"down": change < 0, "up": change > 0, "changed": change != 0}[direction]
    assert expected, f"volume change {change}, expected {direction}"
```

`tests/kernel/test_ops_hardening.py`:
```python
"""Milestone 0 carry-overs: dedupe by IsSame, single boolean build,
merge fallback, and derived-face sources."""
import pytest

from aicad.kernel import ops
from aicad.kernel.faces import edges_of_keys, faces_of, is_planar
from aicad.kernel.ops import _shape_or_raise, box, cut, fillet, fuse
from aicad.kernel.tagged import KernelOpError
from aicad.refs.tags import Tag, between


class FakeOp:
    def __init__(self, done=True):
        self.builds, self.done = 0, done

    def Build(self):
        self.builds += 1

    def IsDone(self):
        return self.done

    def Shape(self):
        return "shape"


def test_shape_or_raise_skips_build_when_asked():
    op = FakeOp()
    assert _shape_or_raise(op, "f", "msg", build=False, check=False) == "shape"
    assert op.builds == 0


def test_shape_or_raise_builds_by_default_and_checks_done():
    op = FakeOp(done=False)
    with pytest.raises(KernelOpError, match="f: msg"):
        _shape_or_raise(op, "f", "msg")
    assert op.builds == 1


def test_edges_of_adjacent_faces_are_deduped():
    b = box("base", 10, 20, 30)
    keys = [*b.ref("base", "top"), *b.ref("base", "front")]
    assert len(edges_of_keys(keys)) == 7  # 4 + 4, minus the shared edge


def test_fuse_keeps_unmerged_union_when_merge_is_invalid(monkeypatch):
    verdicts = iter([True, False])  # the boolean result is valid, the merge is not
    monkeypatch.setattr(ops, "is_valid", lambda shape: next(verdicts))
    part = fuse(box("a", 10, 10, 10), box("b", 10, 10, 10, at=(10, 0, 0)), "join")
    assert len(part.ref("a", "top")) == 1
    assert not part.ref("a", "top").one().face.IsSame(part.ref("b", "top").one().face)


def test_fillet_face_between_two_tagged_faces():
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "top")), 3, "round")
    face = part.ref("round", "face", between(Tag("base", "top"), Tag("base", "front"))).one().face
    assert not is_planar(face)
    assert len(part.ref("round", "faces")) == 4


def test_feature_identity_may_be_any_hashable():
    node = object()
    b = box(node, 10, 10, 10)
    assert len(b.ref(node, "top")) == 1


def test_shape_or_raise_rejects_invalid_result(monkeypatch):
    monkeypatch.setattr(ops, "is_valid", lambda shape: False)
    with pytest.raises(KernelOpError, match="f: msg: result is not a valid solid"):
        _shape_or_raise(FakeOp(), "f", "msg")


def test_cut_that_misses_raises_no_effect():
    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError) as exc:
        cut(base, box("tool", 2, 2, 2, at=(20, 20, 20)), "miss")
    assert exc.value.code == "no-effect"


def test_fuse_of_contained_solid_raises_no_effect():
    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError) as exc:
        fuse(base, box("inner", 2, 2, 2, at=(4, 4, 4)), "inner")
    assert exc.value.code == "no-effect"


def test_shape_or_raise_rejects_inside_out_solid(monkeypatch):
    """Found by fuzzing: BRepCheck passes an inside-out solid (negative volume)."""
    monkeypatch.setattr(ops, "is_valid", lambda shape: True)
    monkeypatch.setattr(ops, "volume", lambda shape: -433.0)
    with pytest.raises(KernelOpError, match="f: msg: result is not a valid solid"):
        _shape_or_raise(FakeOp(), "f", "msg")
```

`tests/kernel/test_chains.py`:
```python
"""Chained operations (milestone 0 only tested each op in isolation).
Each step must keep every face tagged, move no tag to a new plane, and change
volume in the expected direction; key references must resolve afterwards."""
import random

import pytest

from aicad.kernel.faces import edges_of_keys, is_valid
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
from aicad.refs.tags import Tag, between
from tests.kernel.invariants import assert_all_faces_tagged, assert_planes_preserved, assert_volume


def step(before, after, direction):
    assert is_valid(after.shape)
    assert_all_faces_tagged(after)
    assert_planes_preserved(before, after)
    assert_volume(before, after, direction)
    return after


def chain_fillet_then_shell(w, d, h, r, t):
    t = min(t, r * 0.8)  # a shell thicker than the fillet radius cannot offset it (see test_failures)
    base = box("base", w, d, h)
    rounded = step(base, fillet(base, edges_of_keys(base.ref("base", "top")), r, "round"), "down")
    hollow = step(rounded, shell(rounded, rounded.ref("base", "bottom"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("base", "top"))) == 1
    assert len(hollow.ref("shell", "inner", Tag("round", "faces"))) == 4


def chain_cut_then_fillet(w, d, h, r, t):
    base = box("base", w, d, h)
    holed = step(base, cut(base, cylinder("hole", r, h + 2, at=(w / 2, d / 2, -1)), "hole"), "down")
    rounded = step(holed, fillet(holed, edges_of_keys(holed.ref("base", "top")), t / 2, "round"), "down")
    assert len(rounded.ref("base", "top")) == 1
    assert len(rounded.ref("hole", "side")) == 1


def chain_fuse_then_shell(w, d, h, r, t):
    a = box("a", w, d, h)
    joined = step(a, fuse(a, box("b", w, d, h / 2, at=(w, 0, 0)), "join"), "up")
    hollow = step(joined, shell(joined, joined.ref("a", "top"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("a", "front"))) == 1
    assert len(hollow.ref("shell", "inner", Tag("b", "front"))) == 1
    step_blend = hollow.ref("shell", "inner", between(Tag("a", "right"), Tag("b", "top")))
    assert len(step_blend) == 1


def chain_cut_then_shell(w, d, h, r, t):
    base = box("base", w, d, h)
    holed = step(base, cut(base, cylinder("hole", r, h + 2, at=(w / 2, d / 2, -1)), "hole"), "down")
    hollow = step(holed, shell(holed, holed.ref("base", "top"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("hole", "side"))) == 1


CHAINS = {
    "fillet_then_shell": chain_fillet_then_shell,
    "cut_then_fillet": chain_cut_then_fillet,
    "fuse_then_shell": chain_fuse_then_shell,
    "cut_then_shell": chain_cut_then_shell,
}


@pytest.mark.parametrize("name", CHAINS)
def test_chain_default_dims(name):
    CHAINS[name](40, 30, 20, 3, 2)


@pytest.mark.parametrize("name", CHAINS)
@pytest.mark.parametrize("seed", range(10))
def test_chain_sweep(name, seed):
    rng = random.Random(f"{name}-{seed}")
    w, d, h = (rng.uniform(15, 60) for _ in range(3))
    smallest = min(w, d, h)
    CHAINS[name](w, d, h, r=rng.uniform(1, smallest / 6), t=rng.uniform(0.8, smallest / 10))
```

`tests/kernel/test_fuzz_ops.py`:
```python
"""Property-based fuzzing: random sequences of tagged ops on random sizes.

A step may legitimately fail with KernelOpError (e.g. a fillet too big for
its edge) — that step is skipped. It must never raise anything else, and
every successful step must keep the solid valid, every face tagged, every
surviving tag on its original plane, and move volume the right way."""
import os
import sys

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.faces import bounds, edges_of_keys, is_planar, is_valid
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
from aicad.kernel.tagged import KernelOpError
from tests.kernel.invariants import assert_all_faces_tagged, assert_planes_preserved, assert_volume

size = st.floats(10, 60)
frac = st.floats(0.2, 0.8)
op_choice = st.sampled_from(["hole", "boss", "fillet", "shell"])


def planar_tags(part):
    """Tags whose faces are all planar, sorted for determinism."""
    tags = [t for t in part.table.all_tags() if all(is_planar(k.face) for k in part.table.faces_with(t))]
    return sorted(tags, key=str)


@st.composite
def programs(draw):
    base = (draw(size), draw(size), draw(size))
    steps = draw(st.lists(st.tuples(op_choice, frac, frac, st.floats(0.5, 4), st.integers(0, 1000)), max_size=5))
    return base, steps


def apply(part, i, op, u, v, amount, pick):
    x0, y0, z0, x1, y1, z1 = bounds(part.shape)
    name = f"{op}{i}"
    if op == "hole":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z0 - 1)
        return cut(part, cylinder(name, amount, z1 - z0 + 2, at=at), name), "down"
    if op == "boss":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z1)
        return fuse(part, box(name, 5 + amount * 2, 5 + amount * 2, 5 + amount, at=at), name), "up"
    tags = planar_tags(part)
    if not tags:
        return None, None
    tag = tags[pick % len(tags)]
    faces = part.ref(tag.feature, tag.role, tag.source)
    if op == "fillet":
        return fillet(part, edges_of_keys(faces), amount / 2, name), "changed"  # concave edges add material
    return shell(part, faces, amount / 2, name), "down"


def run_program(program):
    """Apply a fuzz program step by step, checking invariants after each step."""
    (w, d, h), steps = program
    part = box("base", w, d, h)
    for i, (op, u, v, amount, pick) in enumerate(steps):
        try:
            after, direction = apply(part, i, op, u, v, amount, pick)
        except KernelOpError:
            continue
        if after is None:
            continue
        assert is_valid(after.shape), f"step {i} {op} produced an invalid solid"
        assert_all_faces_tagged(after)
        assert_planes_preserved(part, after)
        assert_volume(part, after, direction)
        part = after


# Minimal programs the fuzzer found; each once broke an invariant.
REGRESSIONS = {
    "shell_returns_invalid_solid": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.75, 1.0, 0), ("shell", 0.5, 0.5, 2.0, 1)]),
    "second_hole_is_a_no_op": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.5, 1.0, 0), ("hole", 0.5, 0.5, 1.0, 0)]),
    "fillet_into_fillet_untagged": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "concave_fillet_adds_volume": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("shell", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "second_shell_inside_out": (
        (10.0, 10.0, 10.0),
        [("shell", 0.5, 0.5, 2.0, 0), ("shell", 0.5, 0.5, 0.5, 533), ("hole", 0.5, 0.5, 1.0, 0)],
    ),
    "raw_occt_error_from_shell_history": (
        (10.0, 33.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("boss", 0.5, 0.25, 1.0, 0), ("fillet", 0.5, 0.5, 2.0, 117), ("shell", 0.5, 0.5, 1.0, 0)],
    ),
}


@pytest.mark.parametrize("name", REGRESSIONS)
def test_fuzz_regression(name):
    run_program(REGRESSIONS[name])


@given(programs())
def test_random_op_sequences_keep_invariants(program):
    if os.environ.get("AICAD_FUZZ_TRACE"):  # a segfault can't be shrunk: log each program first
        print("PROGRAM", repr(program), file=sys.stderr, flush=True)
    run_program(program)
```

`tests/kernel/test_failures.py`:
```python
"""Kernel ops must raise KernelOpError, never a raw OCCT exception, and must
never silently no-op. Each case reproduces a failure the whole-branch review
found."""
import pytest

from aicad.kernel.faces import edges_of, edges_of_keys, is_valid
from aicad.kernel.ops import box, cut, cylinder, fillet, shell
from aicad.kernel.tagged import KernelOpError


def test_shell_noop_on_solid_box_raises():
    base = box("base", 40, 30, 20)
    with pytest.raises(KernelOpError) as exc:
        shell(base, base.ref("base", "top"), 16, "shell")
    assert exc.value.feature == "shell"
    assert exc.value.code == "no-effect"


def test_shell_noop_after_fillet_raises():
    base = box("base", 40, 30, 20)
    edges = edges_of_keys(base.ref("base", "front"))
    part = fillet(base, edges, 2, "round")
    with pytest.raises(KernelOpError) as exc:
        shell(part, part.ref("base", "top"), 2, "shell")
    assert exc.value.feature == "shell"


def test_fillet_radius_too_large_raises():
    base = box("base", 40, 30, 20)
    edges = edges_of_keys(base.ref("base", "top"))
    with pytest.raises(KernelOpError) as exc:
        fillet(base, edges, 50, "round")
    assert exc.value.feature == "round"


def test_shell_noop_after_bottom_fillet_raises():
    base = box("base", 40, 30, 20)
    edges = edges_of_keys(base.ref("base", "bottom"))
    part = fillet(base, edges, 2, "round")
    with pytest.raises(KernelOpError) as exc:
        shell(part, part.ref("base", "top"), 2, "shell")
    assert exc.value.feature == "shell"


def test_fillet_all_edges_tags_every_face():
    base = box("base", 40, 30, 20)
    edges = edges_of(base.shape)
    part = fillet(base, edges, 2, "round")
    assert is_valid(part.shape)
    assert all(part.table.faces[key] for key in part.table.faces)
    assert len(part.ref("round", "faces")) == 20


def test_shell_thicker_than_fillet_radius_raises():
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "top")), 2, "round")
    with pytest.raises(KernelOpError) as exc:
        shell(part, part.ref("base", "bottom"), 3, "shell")
    assert exc.value.feature == "shell"


def test_shell_producing_invalid_solid_raises():
    """Found by fuzzing: OCCT reports success but returns an invalid solid."""
    base = box("base", 10, 10, 10)
    holed = cut(base, cylinder("hole", 1, 12, at=(5, 7.5, -1)), "hole")
    with pytest.raises(KernelOpError) as exc:
        shell(holed, holed.ref("base", "bottom"), 1, "shell")
    assert exc.value.feature == "shell"


def test_second_fillet_meeting_first_tags_every_face():
    """Found by fuzzing: where a new fillet runs into an old one, OCCT generates
    a face from an edge that was not filleted; it must still be tagged."""
    from aicad.kernel.faces import edges_of_keys
    base = box("base", 10, 10, 10)
    first = fillet(base, edges_of_keys(base.ref("base", "back")), 0.5, "round1")
    second = fillet(first, edges_of_keys(first.ref("base", "left")), 0.25, "round2")
    assert all(tags for tags in second.table.faces.values())


@pytest.mark.parametrize(
    "make, args, bad",
    [
        (box, ("b", -5, 10, 10), "dx=-5"),  # OCCT raises Standard_Failure
        (box, ("b", 10, 0, 10), "dy=0"),
        (cylinder, ("c", 0, 10), "r=0"),  # OCCT silently builds a degenerate shape
        (cylinder, ("c", 2, -1), "h=-1"),
    ],
)
def test_primitive_with_non_positive_size_raises(make, args, bad):
    with pytest.raises(KernelOpError, match=f"sizes must be positive, got {bad}") as exc:
        make(*args)
    assert exc.value.feature == args[0]
```

`tests/kernel/test_known_crashes.py`:
```python
"""Inputs that crash OpenCascade itself (a segfault inside OCCT, which no
Python code can catch). Each runs in a subprocess and asserts it exits
cleanly; today they are expected to fail. Crash isolation in milestone 1c
(spec §5.6) runs the kernel in a worker process and turns these into a
`kernel-crash` diagnostic; update these tests to go through that worker
then, and drop the xfail.
"""
import subprocess
import sys
import textwrap

import pytest

# Found by fuzzing (random seed 41): fillet on a thin-walled shell with a
# radius about equal to the wall thickness segfaults in
# BRepFilletAPI_MakeFillet::Build.
FILLET_ON_THIN_SHELL = (
    (25.4, 10.000000000000002, 41.229577010335525),
    [
        ("shell", 0.6398828076131597, 0.8, 3.713418323542908, 442),
        ("fillet", 0.6398828076131597, 0.8, 3.713418323542908, 442),
    ],
)


def run_in_subprocess(program) -> subprocess.CompletedProcess:
    code = textwrap.dedent(f"""
        from tests.kernel.test_fuzz_ops import run_program
        run_program({program!r})
    """)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)


@pytest.mark.xfail(strict=True, reason="OCCT segfault; needs worker-process isolation (spec §5.6, milestone 1c)")
def test_fillet_on_thin_shell_does_not_crash_the_process():
    result = run_in_subprocess(FILLET_ON_THIN_SHELL)
    assert result.returncode == 0, f"exit {result.returncode}: {result.stderr[-500:]}"
```

`tests/kernel/scenarios.py`:
```python
"""Milestone 0 exit scenarios. Each `run_*` builds the model for given dims and
asserts both the tag resolution and the geometry it must point at, so a
silently retargeted reference fails loudly. Shared by the fixed-size tests and
the randomized sweep."""
import math
from dataclasses import dataclass

import pytest

from aicad.kernel.faces import area, centroid, edges_of_keys, is_planar, is_valid, plane_normal
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
from aicad.refs.faceset import ReferenceCardinalityError
from aicad.refs.tags import Tag, between

UP = (0, 0, 1)
SIDES = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}


@dataclass(frozen=True)
class Dims:
    w: float  # x
    d: float  # y
    h: float  # z
    r: float  # hole / fillet radius
    t: float  # slot width / shell thickness


def _one(ts, feature, role):
    return ts.ref(feature, role).one().face


def _assert_up_at(face, z):
    assert plane_normal(face) == pytest.approx(UP, abs=1e-9)
    assert centroid(face)[2] == pytest.approx(z)


def _assert_all_faces_tagged(part):
    """Every face in the result must carry at least one tag: an untagged face
    is a reference silently dropped somewhere in the op that made it."""
    for key, tags in part.table.faces.items():
        assert tags, f"face {key} has no tags"


def run_survive_cut(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = cut(base, cylinder("hole", d.r, d.h + 2, at=(d.w / 2, d.d / 2, -1)), "hole")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top = _one(part, "base", "top")
    _assert_up_at(top, d.h)
    assert area(top) == pytest.approx(d.w * d.d - math.pi * d.r**2, rel=1e-6)
    wall = _one(part, "hole", "side")
    assert not is_planar(wall)
    assert centroid(wall)[:2] == pytest.approx((d.w / 2, d.d / 2))


def run_split(d: Dims):
    base = box("base", d.w, d.d, d.h)
    slot = box("slot_tool", d.w + 2, d.t, d.h, at=(-1, (d.d - d.t) / 2, d.h / 2))
    part = cut(base, slot, "slot")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    tops = part.ref("base", "top")
    assert len(tops) == 2
    for key in tops:
        _assert_up_at(key.face, d.h)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'slot'"):
        tops.one()


def run_delete(d: Dims):
    base = box("base", d.w, d.d, d.h)
    slab = box("slab_tool", d.w + 2, d.d + 2, d.h, at=(-1, -1, d.h / 2))
    part = cut(base, slab, "slab")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    assert len(part.ref("base", "top")) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'slab'"):
        part.ref("base", "top").one()
    # The cutter's bottom face is now the part's top: reversed, so outward is +Z.
    _assert_up_at(_one(part, "slab_tool", "bottom"), d.h / 2)


def run_merge(d: Dims):
    part = fuse(box("a", d.w, d.d, d.h), box("b", d.w, d.d, d.h, at=(d.w, 0, 0)), "join")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top_a, top_b = _one(part, "a", "top"), _one(part, "b", "top")
    assert top_a.IsSame(top_b)
    _assert_up_at(top_a, d.h)
    assert area(top_a) == pytest.approx(2 * d.w * d.d)


def run_fillet(d: Dims):
    base = box("base", d.w, d.d, d.h)
    edges = edges_of_keys(base.ref("base", "top"))
    part = fillet(base, edges, d.r, "round")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top = _one(part, "base", "top")
    _assert_up_at(top, d.h)
    assert area(top) == pytest.approx((d.w - 2 * d.r) * (d.d - 2 * d.r), rel=1e-6)
    rounds = part.ref("round", "faces")
    assert len(rounds) == 4
    assert not any(is_planar(k.face) for k in rounds)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)


def run_shell(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = shell(base, base.ref("base", "top"), d.t, "shell")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        part.ref("base", "top").one()
    _assert_up_at(part.ref("shell", "inner", Tag("base", "bottom")).one().face, d.t)
    rim = _one(part, "shell", "rim")
    _assert_up_at(rim, d.h)
    assert area(rim) == pytest.approx(d.w * d.d - (d.w - 2 * d.t) * (d.d - 2 * d.t), rel=1e-6)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)
        inner = plane_normal(part.ref("shell", "inner", Tag("base", role)).one().face)
        assert inner == pytest.approx(tuple(-n for n in normal), abs=1e-9)


SCENARIOS = {
    "survive_cut": run_survive_cut,
    "split": run_split,
    "delete": run_delete,
    "merge": run_merge,
    "fillet": run_fillet,
    "shell": run_shell,
}
```

- [ ] **Step 3: Run them to verify they fail**

Run: `uv run pytest -q tests/kernel/test_ops_hardening.py tests/kernel/test_chains.py tests/kernel/test_fuzz_ops.py tests/kernel/test_failures.py tests/kernel/test_known_crashes.py`
Expected: collection error, `ImportError: cannot import name 'bounds' from 'aicad.kernel.faces'`

- [ ] **Step 4: Implement**

`src/aicad/kernel/faces.py`:
```python
"""Face identity and geometry queries over OpenCascade shapes."""
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shape, TopoDS_Vertex


class FaceKey:
    """Hashable face identity. Two keys are equal when the faces are the same
    topological face (orientation ignored), which is what tag tracking needs."""

    __slots__ = ("face",)

    def __init__(self, face: TopoDS_Face):
        self.face = face

    def __hash__(self) -> int:
        return hash(self.face)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FaceKey) and self.face.IsSame(other.face)


def faces_of(shape: TopoDS_Shape) -> list[TopoDS_Face]:
    return _unique(shape, TopAbs_FACE, TopoDS.Face)


def edges_of(shape: TopoDS_Shape) -> list[TopoDS_Edge]:
    return _unique(shape, TopAbs_EDGE, TopoDS.Edge)


def vertices_of(shape: TopoDS_Shape) -> list[TopoDS_Vertex]:
    return _unique(shape, TopAbs_VERTEX, TopoDS.Vertex)


def edges_of_keys(keys) -> list[TopoDS_Edge]:
    """Unique edges of the faces behind `keys` (FaceKeys), deduped by `IsSame`."""
    edges = ShapeMap()
    for key in keys:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, edges)
    return [TopoDS.Edge(edges.FindKey(i)) for i in range(1, edges.Extent() + 1)]


def _unique(shape, kind, cast):
    """Sub-shapes of `kind`, deduped by `IsSame` (not by hash), in explorer order."""
    found = ShapeMap()
    TopExp.MapShapes_s(shape, kind, found)
    return [cast(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def _props(face: TopoDS_Face) -> GProp_GProps:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props


def area(face: TopoDS_Face) -> float:
    return _props(face).Mass()


def centroid(face: TopoDS_Face) -> tuple[float, float, float]:
    c = _props(face).CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def is_planar(face: TopoDS_Face) -> bool:
    return BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane


def plane_normal(face: TopoDS_Face) -> tuple[float, float, float]:
    """Outward unit normal of a planar face."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        raise ValueError("plane_normal() needs a planar face")
    d = surface.Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * d.X(), sign * d.Y(), sign * d.Z())


def is_valid(shape: TopoDS_Shape) -> bool:
    return BRepCheck_Analyzer(shape).IsValid()


def volume(shape: TopoDS_Shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def bounds(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    """Axis-aligned bounds (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())
```

`src/aicad/kernel/tagged.py`:
```python
"""A kernel shape together with its tag table."""
from collections.abc import Hashable
from dataclasses import dataclass

from OCP.TopoDS import TopoDS_Shape

from aicad.refs.faceset import FaceSet, resolve
from aicad.refs.tags import Tag, TagTable


class KernelOpError(Exception):
    """A kernel op failed or had no effect. `code` is the diagnostic code:
    "feature-failed" (the kernel could not do it) or "no-effect" (it ran but
    changed nothing, e.g. a hole cut into empty space)."""

    def __init__(self, feature: Hashable, message: str, code: str = "feature-failed"):
        self.feature, self.code = feature, code
        super().__init__(f"{feature}: {message}")


@dataclass(frozen=True)
class TaggedShape:
    shape: TopoDS_Shape
    table: TagTable

    def ref(self, feature: Hashable, role: str, source: "Tag | tuple[Tag, ...] | None" = None) -> FaceSet:
        return resolve(self.table, Tag(feature, role, source))
```

`src/aicad/kernel/history.py`:
```python
"""Carry tags across a kernel operation using OpenCascade's modification history."""
from collections.abc import Hashable, Iterable, Mapping

from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS, TopoDS_Shape

from aicad.kernel.faces import FaceKey, faces_of
from aicad.refs.tags import Tag, TagTable


def propagate(
    table: TagTable,
    history,
    result: TopoDS_Shape,
    feature: Hashable,
    extra: Mapping[FaceKey, Iterable[Tag]] | None = None,
    consumed: Iterable[FaceKey] = (),
) -> TagTable:
    """Map every tagged input face to its image in `result`.

    `history` is any OCCT object with Modified() plus IsDeleted() (algorithm
    builders) or IsRemoved() (BRepTools_History). Unchanged faces keep their
    identity. `extra` adds tags to result faces (e.g. generated fillet faces);
    `consumed` input faces are dropped even if the history maps them forward.
    """
    is_deleted = getattr(history, "IsDeleted", None) or history.IsRemoved
    consumed = set(consumed)
    new: dict[FaceKey, set[Tag]] = {FaceKey(f): set() for f in faces_of(result)}
    for key, tags in table.faces.items():
        if key in consumed or is_deleted(key.face):
            continue
        images = [FaceKey(TopoDS.Face(s)) for s in history.Modified(key.face) if s.ShapeType() == TopAbs_FACE]
        for image in images or [key]:
            if image in new:
                new[image] |= tags
    for key, tags in (extra or {}).items():
        if key in new:
            new[key] |= set(tags)
    return table.advance({k: frozenset(v) for k, v in new.items()}, feature)
```

`src/aicad/kernel/ops.py`:
```python
"""Tagged primitives and operations. Every op returns a new TaggedShape.

`feature` is the identity recorded in tags and change attribution: a
feature-graph node in the DSL, or a plain string in kernel-level tests.
"""
from collections.abc import Hashable
from contextlib import contextmanager

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge

from aicad.kernel.faces import FaceKey, centroid, edges_of, faces_of, is_planar, is_valid, vertices_of, volume
from aicad.kernel.history import propagate
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable, between

Vec = tuple[float, float, float]


def _shape_or_raise(op, feature: Hashable, message: str, build: bool = True, check: bool = True):
    """Optionally run `op.Build()`, then fetch `op.Shape()`, translating a raw
    OCCT failure (not-done flag, exception, or — with `check` — an invalid
    result shape, which OCCT can return while reporting success) into
    `KernelOpError`.

    Boolean builders compute their result in the constructor, so they pass
    `build=False`; building them again would redo the whole boolean. With
    `check`, the result must be a valid solid with positive volume. Some
    builders (e.g. `ShapeUpgrade_UnifySameDomain`) have no `IsDone()`."""
    is_done = getattr(op, "IsDone", None)
    try:
        if build:
            op.Build()
        if is_done is not None and not is_done():
            raise KernelOpError(feature, message)
        shape = op.Shape()
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(feature, message) from err
    if check and (not is_valid(shape) or volume(shape) <= 0):
        # BRepCheck can pass an inside-out solid, whose volume is negative.
        raise KernelOpError(feature, f"{message}: result is not a valid solid")
    return shape


@contextmanager
def _kernel_errors(feature: Hashable, message: str):
    """Translate any raw OCCT exception raised inside the block (building,
    or later history queries such as Modified/Generated) into KernelOpError."""
    try:
        yield
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(feature, message) from err


def _require_effect(before, after, feature: Hashable, what: str) -> None:
    """Raise `no-effect` when an op left the volume unchanged."""
    if abs(volume(after) - volume(before)) <= 1e-9 * max(volume(before), 1.0):
        raise KernelOpError(feature, f"{what} had no effect", code="no-effect")


def _require_positive(feature: Hashable, **sizes: float) -> None:
    """OCCT raises on some bad sizes but silently builds degenerate shapes for
    others (e.g. a zero-radius cylinder), so primitives check sizes first."""
    bad = [f"{name}={value:g}" for name, value in sizes.items() if not value > 0]
    if bad:
        raise KernelOpError(feature, f"sizes must be positive, got {', '.join(bad)}")


def _new(shape, feature: Hashable, roles: dict) -> TaggedShape:
    faces = {FaceKey(f): frozenset() for f in faces_of(shape)}
    for role, face in roles.items():
        faces[FaceKey(face)] = frozenset({Tag(feature, role)})
    return TaggedShape(shape, TagTable(faces))


def box(feature: Hashable, dx: float, dy: float, dz: float, at: Vec = (0, 0, 0), frame: gp_Ax2 | None = None) -> TaggedShape:
    """Box with its minimum corner at `at` (or at `frame`'s origin, extending
    along its X/Y/Z axes). Roles by outward normal in that frame:
    top +Z, bottom -Z, front -Y, back +Y, left -X, right +X."""
    _require_positive(feature, dx=dx, dy=dy, dz=dz)
    with _kernel_errors(feature, "box failed"):
        mb = BRepPrimAPI_MakeBox(frame if frame is not None else gp_Ax2(gp_Pnt(*at), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), dx, dy, dz)
        shape = mb.Shape()
    # OCCT names faces differently (its "Front" is local +X, "Left" local -Y,
    # "Back" local -X, "Right" local +Y); map to ours explicitly.
    roles = {
        "top": mb.TopFace(), "bottom": mb.BottomFace(),
        "front": mb.LeftFace(), "back": mb.RightFace(),
        "left": mb.BackFace(), "right": mb.FrontFace(),
    }
    return _new(shape, feature, roles)


def cylinder(feature: Hashable, r: float, h: float, at: Vec = (0, 0, 0), axis: Vec = (0, 0, 1), side_role: str = "side") -> TaggedShape:
    """Cylinder with its base centred on `at`. Roles: `side_role` (default
    "side"), bottom (at `at`), top."""
    _require_positive(feature, r=r, h=h)
    with _kernel_errors(feature, "cylinder failed"):
        shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, h).Shape()
    roles = {}
    for face in faces_of(shape):
        if not is_planar(face):
            roles[side_role] = face
        else:
            offset = sum((c - a) * n for c, a, n in zip(centroid(face), at, axis))
            roles["bottom" if abs(offset) < 1e-9 else "top"] = face
    return _new(shape, feature, roles)


def cut(target: TaggedShape, tool: TaggedShape, feature: Hashable) -> TaggedShape:
    with _kernel_errors(feature, "boolean cut failed"):
        op = BRepAlgoAPI_Cut(target.shape, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False)
        _require_effect(target.shape, shape, feature, "cut")
        table = propagate(target.table.union(tool.table), op, shape, feature)
        return TaggedShape(shape, table)


def fuse(a: TaggedShape, b: TaggedShape, feature: Hashable) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face.
    If the merge produces an invalid shape, keep the valid un-merged union."""
    with _kernel_errors(feature, "boolean fuse failed"):
        op = BRepAlgoAPI_Fuse(a.shape, b.shape)
        shape = _shape_or_raise(op, feature, "boolean fuse failed", build=False)
        _require_effect(a.shape, shape, feature, "fuse")
        table = propagate(a.table.union(b.table), op, shape, feature)
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
        unified = _shape_or_raise(unify, feature, "coplanar-face merge failed", check=False)
        if not is_valid(unified):
            return TaggedShape(shape, table)
        return TaggedShape(unified, propagate(table, unify.History(), unified, feature))


def _blend_tags(op, target: TaggedShape, feature: Hashable, role: str) -> dict[FaceKey, set[Tag]]:
    """Tags for faces OCCT generated from an *edge or vertex* of `target`
    (fillet faces, vertex-blend corners, a shell's rounded inner edges). OCCT
    may generate such faces from sub-shapes the caller never passed in (e.g.
    where a new fillet runs into an old one), so every edge and vertex is
    asked. A face from the edge between faces A and B gets
    `Tag(feature, role, between(A, B))` for each tag pair; a face from a vertex
    (or from an edge with an untagged side) gets a plain `Tag(feature, role)`."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    extra: dict[FaceKey, set[Tag]] = {}
    for edge in edges_of(target.shape):
        faces = [TopoDS.Face(f) for f in ancestors.FindFromKey(edge)]
        tag_sets = [target.table.faces.get(FaceKey(f), frozenset()) for f in faces]
        sources = {between(a, b) for a in tag_sets[0] for b in tag_sets[1]} if len(tag_sets) == 2 else set()
        for image in op.Generated(edge):
            if image.ShapeType() == TopAbs_FACE:
                tags = {Tag(feature, role, src) for src in sources} or {Tag(feature, role)}
                extra.setdefault(FaceKey(image), set()).update(tags)
    for vertex in vertices_of(target.shape):
        for image in op.Generated(vertex):
            if image.ShapeType() == TopAbs_FACE:
                extra.setdefault(FaceKey(image), set()).add(Tag(feature, role))
    return extra


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable) -> TaggedShape:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`)."""
    with _kernel_errors(feature, f"fillet r={r} failed"):
        op = BRepFilletAPI_MakeFillet(target.shape)
        for edge in edges:
            op.Add(r, edge)
        shape = _shape_or_raise(op, feature, f"fillet r={r} failed")
        extra = _blend_tags(op, target, feature, "face")
        for tags in extra.values():
            tags.discard(Tag(feature, "face"))  # a sourceless blend is only one of the `faces`
            tags.add(Tag(feature, "faces"))
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra))


def shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`.

    Each new inner face is tagged `<feature>.inner[<tag>]` for every tag on the
    outer face it offsets from. At a concave outer edge OCCT inserts a rounded
    inner face generated from that *edge*; it is tagged
    `<feature>.inner[between(A, B)]` for the two faces meeting there. Faces
    generated from vertices get a plain `<feature>.inner`. The ring left where
    an opening was is tagged `<feature>.rim`. OCCT reports an opening as
    *modified into* the rim, so openings are passed as `consumed`: their tags
    end here and resolve empty, attributed to `feature`.
    """
    with _kernel_errors(feature, f"shell thickness={thickness} failed"):
        removed = List_TopoDS_Shape()
        for key in openings:
            removed.Append(key.face)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(target.shape, removed, -thickness, 1e-3)
        shape = _shape_or_raise(op, feature, f"shell thickness={thickness} failed")
        generated_any = any(True for f in faces_of(target.shape) for _ in op.Generated(f))
        if not generated_any or volume(shape) >= volume(target.shape):
            raise KernelOpError(feature, f"shell thickness={thickness} did not hollow the solid", code="no-effect")
        opening_keys = set(openings)
        extra = _blend_tags(op, target, feature, "inner")
        for key, tags in target.table.faces.items():
            if key in opening_keys:
                images, new_tags = op.Modified(key.face), {Tag(feature, "rim")}
            else:
                images, new_tags = op.Generated(key.face), {Tag(feature, "inner", t) for t in tags}
            for image in images:
                if image.ShapeType() == TopAbs_FACE:
                    extra.setdefault(FaceKey(image), set()).update(new_tags)
        table = propagate(target.table, op, shape, feature, extra, consumed=opening_keys)
        return TaggedShape(shape, table)
```

- [ ] **Step 5: Run the full suite**

Run: `uv run pytest -q`
Expected: `221 passed, 1 xfailed`

- [ ] **Step 6: Commit**

```bash
git add src/aicad/kernel/faces.py src/aicad/kernel/tagged.py src/aicad/kernel/history.py src/aicad/kernel/ops.py tests/conftest.py tests/kernel/invariants.py tests/kernel/test_ops_hardening.py tests/kernel/test_chains.py tests/kernel/test_fuzz_ops.py tests/kernel/test_failures.py tests/kernel/test_known_crashes.py tests/kernel/scenarios.py pyproject.toml uv.lock
git commit -m "fix(kernel): harden ops, tag every blend face, add chained tests and fuzzing"
```

---

### Task 3: Units

**Files:**
- Create: `src/aicad/core/__init__.py`
- Create: `src/aicad/core/units.py`
- Test: `tests/core/__init__.py`
- Test: `tests/core/test_units.py`

**Interfaces:**
- Produces:
  - `Quantity(value: float, dim: "length" | "angle")`, with `+`/`-` between the same dimension, `*`/`/` by plain numbers, `Quantity / Quantity` of the same dimension returning a `float`, comparisons, and `str()` such as `2.5mm`.
  - The constants `mm`, `cm`, `inch`, `deg`.
  - Annotation markers `Length` and `Angle`, each with a `.dim`.
  - `UnitError(TypeError)` with `code = "unit-mismatch"`.
  - `require(value, dim, what) -> Quantity` and `to_mm(value, what) -> float`.

**Why:** Bare numbers are deliberately *not* treated as lengths (spec §3.2: mixing incompatible units is an error). The error message shows an example of the right form (`40*mm`) so the AI can fix it in one step.

- [ ] **Step 1: Write the failing tests**

`tests/core/__init__.py` (empty file)

`tests/core/test_units.py`:
```python
import pytest

from aicad.core.units import UnitError, cm, deg, inch, mm, require, to_mm


def test_lengths_convert_to_mm():
    assert to_mm(2 * cm, "x") == 20
    assert to_mm(1 * inch, "x") == pytest.approx(25.4)


def test_arithmetic_keeps_units():
    assert 2 * mm + 3 * mm == 5 * mm
    assert (10 * mm) / 4 == 2.5 * mm
    assert (10 * mm) / (5 * mm) == 2
    assert -(2 * mm) == -2 * mm
    assert 3 * mm > 2 * mm


def test_mixing_dimensions_raises():
    with pytest.raises(UnitError, match="cannot add 2mm"):
        2 * mm + 3 * deg
    with pytest.raises(UnitError):
        2 * mm + 3


def test_multiplying_two_lengths_raises():
    with pytest.raises(UnitError, match="only by plain numbers"):
        (2 * mm) * (3 * mm)


def test_bare_number_is_not_a_length():
    with pytest.raises(UnitError, match=r"wall: expected a length like 40\*mm, got 40"):
        require(40, "length", "wall")


def test_str_shows_unit():
    assert str(2.5 * mm) == "2.5mm"
    assert str(30 * deg) == "30deg"


def test_reflected_mixing_raises_unit_error():
    with pytest.raises(UnitError, match="cannot add"):
        3 + 2 * mm
    with pytest.raises(UnitError, match="cannot subtract"):
        3 - 2 * mm


def test_sum_needs_a_length_start():
    assert sum([1 * mm, 2 * mm], 0 * mm) == 3 * mm
    with pytest.raises(UnitError):
        sum([1 * mm, 2 * mm])


def test_wrong_dimension_is_shown_readably():
    with pytest.raises(UnitError, match=r"expected a length like 40\*mm, got 30deg"):
        require(30 * deg, "length", "wall")
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/core/test_units.py`
Expected: collection error, `ModuleNotFoundError: No module named 'aicad.core'`

- [ ] **Step 3: Implement**

`src/aicad/core/__init__.py` (empty file)

`src/aicad/core/units.py`:
```python
"""Unit-carrying quantities. Lengths are stored in millimetres, angles in
degrees. Bare numbers are never silently treated as lengths: `40` is an
error where a length is expected, `40*mm` is not."""
from dataclasses import dataclass


class UnitError(TypeError):
    code = "unit-mismatch"


_SYMBOL = {"length": "mm", "angle": "deg"}


@dataclass(frozen=True)
class Quantity:
    value: float
    dim: str  # "length" | "angle"

    def _same(self, other: object, op: str) -> "Quantity":
        if not isinstance(other, Quantity) or other.dim != self.dim:
            raise UnitError(f"cannot {op} {self} and {other!r}")
        return other

    def __add__(self, other):
        return Quantity(self.value + self._same(other, "add").value, self.dim)

    def __sub__(self, other):
        return Quantity(self.value - self._same(other, "subtract").value, self.dim)

    def __radd__(self, other):
        # `3 + 2*mm` must raise UnitError, not Python's generic TypeError.
        # Summing quantities needs an explicit start: sum(widths, 0 * mm).
        return Quantity(self._same(other, "add").value + self.value, self.dim)

    def __rsub__(self, other):
        return Quantity(self._same(other, "subtract").value - self.value, self.dim)

    def __neg__(self):
        return Quantity(-self.value, self.dim)

    def __mul__(self, k):
        if isinstance(k, Quantity):
            raise UnitError(f"cannot multiply {self} by {k} (only by plain numbers)")
        return Quantity(self.value * k, self.dim)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Quantity):
            return self.value / self._same(k, "divide").value
        return Quantity(self.value / k, self.dim)

    def __lt__(self, other):
        return self.value < self._same(other, "compare").value

    def __le__(self, other):
        return self.value <= self._same(other, "compare").value

    def __gt__(self, other):
        return self.value > self._same(other, "compare").value

    def __ge__(self, other):
        return self.value >= self._same(other, "compare").value

    def __str__(self) -> str:
        return f"{self.value:g}{_SYMBOL[self.dim]}"


mm = Quantity(1.0, "length")
cm = 10 * mm
inch = 25.4 * mm
deg = Quantity(1.0, "angle")


class Length:
    """Annotation marker for a length parameter: `wall: Length = 2*mm`."""

    dim = "length"


class Angle:
    """Annotation marker for an angle parameter: `draft: Angle = 3*deg`."""

    dim = "angle"


def require(value: object, dim: str, what: str) -> Quantity:
    """Return `value` if it is a Quantity of `dim`, else raise UnitError."""
    if not isinstance(value, Quantity) or value.dim != dim:
        example = "40*mm" if dim == "length" else "30*deg"
        shown = str(value) if isinstance(value, Quantity) else repr(value)
        raise UnitError(f"{what}: expected a {dim} like {example}, got {shown}")
    return value


def to_mm(value: object, what: str) -> float:
    return require(value, "length", what).value
```

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: `230 passed, 1 xfailed`

- [ ] **Step 5: Commit**

```bash
git add src/aicad/core/__init__.py src/aicad/core/units.py tests/core/__init__.py tests/core/test_units.py
git commit -m "feat(core): unit-carrying quantities"
```

---

### Task 4: The Part DSL: feature graph, refs, ports, mate, encapsulation

**Files:**
- Create: `src/aicad/core/graph.py`
- Create: `src/aicad/core/features.py`
- Create: `src/aicad/core/part.py`
- Test: `tests/core/test_part.py`

**Interfaces:**
- Consumes: `Tag`, `between` (Task 1); units (Task 3).
- Produces:
  - `graph.py`:
    - `Node`, which has `.path` and `str()` gives the path.
    - `Ref(node, role, source: Ref | tuple[Ref, Ref] | None)`, with `.tag -> Tag` and `.refs()`.
    - `Feature`, where `feature.<role>` returns a `Ref` and `inputs()` lists the refs the feature consumes.
    - `ModelError`, `EncapsulationError`.
  - `features.py`:
    - `Box(dx, dy, dz)` and `Cylinder(r, h)`, both with `.on(face_ref, offset=(u, v))`.
    - `Holes(diameter, at=[(u, v), ...]).through(face_ref)`, with role `wall`.
    - `Fillet(r, edges_of=ref | edges_between=(a, b))`, with role `faces` and `.between(a, b)`.
    - `Shell(openings_ref, thickness)`, with role `rim` and `.inner(ref)`.
    - Lengths are stored in mm as `.size`, `.r`, `.h`, `.thickness`, `.at`, `.offset`.
  - `part.py`:
    - `Part` with parameters declared as annotated class attributes.
    - `.record()`, `.features`, `.children`, `.ports`, `.mates`, `.params()`, `.port(name, ref) -> Port`.
    - `Port(owner, name, ref)`, `Mate(anchor, moving)`, and `mate(anchor: Port, moving: Port)` (only inside `build()`).
    - `ParamError`, `DuplicateNameError`.

**Why:** This is pure Python and involves no geometry. The feature graph is recorded by assigning to `self.<name>` in `build()`, in timeline order (spec §3.2, invariant 1). Encapsulation is checked when a feature or port is registered and when `mate()` is called.

- [ ] **Step 1: Write the failing tests**

`tests/core/test_part.py`:
```python
import pytest

from aicad.core.features import Box, Fillet, Holes, Shell
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, ParamError, Part, mate
from aicad.core.units import Length, UnitError, mm
from aicad.refs.tags import Tag


class Plate(Part):
    width: Length = 40 * mm
    thick: Length = 3 * mm

    def build(self):
        self.base = Box(self.width, 20 * mm, self.thick)
        self.mount = Holes(3.4 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.base.top)
        self.port("bottom", self.base.bottom)


def test_params_have_defaults_and_overrides():
    assert Plate().params() == {"width": 40 * mm, "thick": 3 * mm}
    assert Plate(width=60 * mm).width == 60 * mm


def test_unknown_param_lists_valid_ones():
    with pytest.raises(ParamError, match=r"unknown parameter\(s\) \['wdth'\] \(parameters: thick, width\)"):
        Plate(wdth=1 * mm)


def test_param_needs_units():
    with pytest.raises(UnitError, match="Plate.width: expected a length"):
        Plate(width=60)


def test_features_are_named_by_attribute_in_timeline_order():
    plate = Plate()
    assert [f.path for f in plate.features] == ["plate.base", "plate.mount"]


def test_refs_carry_node_identity_and_display_as_paths():
    plate = Plate().record()
    ref = plate.base.top
    assert ref.tag == Tag(plate.base, "top")
    assert str(ref) == "plate.base.top"


def test_unknown_face_role_lists_valid_roles():
    plate = Plate().record()
    with pytest.raises(AttributeError, match=r"has no face 'tpo' \(faces: top, bottom"):
        plate.base.tpo


def test_derived_refs_render_with_sources():
    class Cup(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.hollow = Shell(self.body.top, 2 * mm)
            self.round = Fillet(1 * mm, edges_between=(self.body.front, self.body.left))

    cup = Cup().record()
    assert str(cup.hollow.inner(cup.body.bottom)) == "cup.hollow.inner[cup.body.bottom]"
    assert str(cup.round.between(cup.body.left, cup.body.front)) == "cup.round.face[cup.body.front, cup.body.left]"


def test_reassigning_a_name_is_an_error():
    class Twice(Part):
        def build(self):
            self.a = Box(1 * mm, 1 * mm, 1 * mm)
            self.a = Box(2 * mm, 2 * mm, 2 * mm)

    with pytest.raises(DuplicateNameError, match="'a' is already defined"):
        Twice().record()


def test_using_an_unassigned_feature_is_an_error():
    class Loose(Part):
        def build(self):
            tmp = Box(1 * mm, 1 * mm, 1 * mm)
            self.b = Box(1 * mm, 1 * mm, 1 * mm).on(tmp.top)

    with pytest.raises(ModelError, match="assign that feature to self.<name> first"):
        Loose().record()


class Shelf(Part):
    def build(self):
        self.left = Plate()
        self.right = Plate(width=30 * mm)
        mate(self.left.bottom, self.right.bottom)


def test_children_and_mates_are_recorded():
    shelf = Shelf()
    assert list(shelf.children) == ["left", "right"]
    (m,) = shelf.mates
    assert (str(m.anchor), str(m.moving)) == ("shelf.left.bottom", "shelf.right.bottom")


def test_parent_cannot_use_child_internals():
    class Peek(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(5 * mm, 5 * mm, 5 * mm).on(self.left.base.top)

    with pytest.raises(EncapsulationError, match=r"internal to peek.left; use one of its ports \(bottom\)"):
        Peek().record()


def test_mate_requires_child_ports():
    class Bad(Part):
        def build(self):
            self.left = Plate()
            self.right = Plate()
            mate(self.left.base.top, self.right.bottom)

    with pytest.raises(EncapsulationError, match="mate\\(\\) takes ports"):
        Bad().record()


def test_a_child_can_only_be_placed_once():
    class Twice(Part):
        def build(self):
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            mate(self.a.bottom, self.c.bottom)
            mate(self.b.bottom, self.c.bottom)

    with pytest.raises(ModelError, match="already placed by another mate"):
        Twice().record()


def test_mate_outside_build_is_an_error():
    with pytest.raises(ModelError, match="only be called inside build"):
        mate(Plate().bottom, Plate().bottom)
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/core/test_part.py`
Expected: collection error, `ModuleNotFoundError: No module named 'aicad.core.features'`

- [ ] **Step 3: Implement**

`src/aicad/core/graph.py`:
```python
"""Feature-graph nodes and lazy references. Pure Python: nothing here
touches geometry. A reference names *which* faces (feature + role + source);
the kernel resolves it to actual faces during evaluation."""
from dataclasses import dataclass

from aicad.refs.tags import Tag, between


class ModelError(Exception):
    code = "model-error"


class EncapsulationError(ModelError):
    code = "encapsulation"


class Node:
    """Anything that gets a name by assignment to `self.<name>` in a Part.
    Identity (not name) is what tags point at; the path is for display."""

    _name: str | None = None
    _owner: "Node | None" = None

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or f"<unassigned {type(self).__name__}>"
        return f"{self._owner.path}.{self._name}"

    def __str__(self) -> str:
        return self.path


@dataclass(frozen=True, eq=False)
class Ref:
    """A lazy reference to faces: `self.base.top`, `self.shell.inner(ref)`."""

    node: Node
    role: str
    source: "Ref | tuple[Ref, Ref] | None" = None

    @property
    def tag(self) -> Tag:
        if self.source is None:
            return Tag(self.node, self.role)
        if isinstance(self.source, tuple):
            return Tag(self.node, self.role, between(self.source[0].tag, self.source[1].tag))
        return Tag(self.node, self.role, self.source.tag)

    def refs(self) -> list["Ref"]:
        """This ref plus every ref it is derived from."""
        sources = self.source if isinstance(self.source, tuple) else (self.source,) if self.source else ()
        return [self, *(r for s in sources for r in s.refs())]

    def __str__(self) -> str:
        return str(self.tag)


class Feature(Node):
    """A step in a part's feature timeline. Subclasses list their face roles
    in ROLES; `feature.<role>` returns a Ref."""

    ROLES: tuple[str, ...] = ()

    def __getattr__(self, name: str) -> Ref:
        if name in type(self).ROLES:
            return Ref(self, name)
        roles = ", ".join(type(self).ROLES) or "none"
        raise AttributeError(f"{type(self).__name__} '{self}' has no face '{name}' (faces: {roles})")

    def inputs(self) -> list[Ref]:
        """Refs this feature consumes; they must belong to the same part."""
        return []
```

`src/aicad/core/features.py`:
```python
"""The v1 feature set. Constructors only record intent and validate units;
geometry happens in `aicad.kernel.evaluate`."""
from aicad.core.graph import Feature, Ref
from aicad.core.units import Quantity, mm, require, to_mm

Offset = tuple[Quantity, Quantity]


class Placed(Feature):
    """A primitive that is added to the part's body. Without `.on()` it sits
    on the world XY plane, centred on the origin; `.on(face, offset=(u, v))`
    stands it on a planar face, centred at the face centre plus `offset` along
    the face frame (see `kernel.frames.face_frame`)."""

    def __init__(self):
        self.on_ref: Ref | None = None
        self.offset: tuple[float, float] = (0.0, 0.0)

    def on(self, face: Ref, offset: Offset = (0 * mm, 0 * mm)) -> "Placed":
        self.on_ref = face
        self.offset = (to_mm(offset[0], "offset u"), to_mm(offset[1], "offset v"))
        return self

    def inputs(self) -> list[Ref]:
        return self.on_ref.refs() if self.on_ref else []


class Box(Placed):
    ROLES = ("top", "bottom", "front", "back", "left", "right")

    def __init__(self, dx: Quantity, dy: Quantity, dz: Quantity):
        super().__init__()
        self.size = (to_mm(dx, "Box dx"), to_mm(dy, "Box dy"), to_mm(dz, "Box dz"))


class Cylinder(Placed):
    ROLES = ("side", "top", "bottom")

    def __init__(self, r: Quantity, h: Quantity):
        super().__init__()
        self.r, self.h = to_mm(r, "Cylinder r"), to_mm(h, "Cylinder h")


class Holes(Feature):
    """Through-holes drilled into a planar face, at `at` offsets (u, v) from
    the face centre in the face frame. Faces: `wall` (all hole walls)."""

    ROLES = ("wall",)

    def __init__(self, diameter: Quantity, at: list[Offset] | None = None):
        self.r = to_mm(diameter, "Holes diameter") / 2
        self.at = [(to_mm(u, "hole u"), to_mm(v, "hole v")) for u, v in (at or [(0 * mm, 0 * mm)])]
        self.face: Ref | None = None

    def through(self, face: Ref) -> "Holes":
        self.face = face
        return self

    def inputs(self) -> list[Ref]:
        if self.face is None:
            raise ValueError(f"Holes '{self}' needs .through(face)")
        return self.face.refs()


class Fillet(Feature):
    """Round edges: every edge of `edges_of`, or the edges shared by the two
    face refs in `edges_between`. Faces: `faces` (all new faces);
    `between(a, b)` is the rounded face that replaced the a|b edge."""

    ROLES = ("faces",)

    def __init__(self, r: Quantity, edges_of: Ref | None = None, edges_between: tuple[Ref, Ref] | None = None):
        if (edges_of is None) == (edges_between is None):
            raise ValueError("Fillet needs exactly one of edges_of= or edges_between=")
        self.r = to_mm(r, "Fillet r")
        self.edges_of, self.edges_between = edges_of, edges_between

    def between(self, a: Ref, b: Ref) -> Ref:
        return Ref(self, "face", (a, b))

    def inputs(self) -> list[Ref]:
        refs = [self.edges_of] if self.edges_of else list(self.edges_between)
        return [r for ref in refs for r in ref.refs()]


class Shell(Feature):
    """Hollow the body inward by `thickness`, open at `openings`.
    Faces: `rim`; `inner(ref)` is the inner wall offset from `ref`."""

    ROLES = ("rim",)

    def __init__(self, openings: Ref, thickness: Quantity):
        self.openings = openings
        self.thickness = to_mm(thickness, "Shell thickness")

    def inner(self, ref: Ref) -> Ref:
        return Ref(self, "inner", ref)

    def inputs(self) -> list[Ref]:
        return self.openings.refs()
```

`src/aicad/core/part.py`:
```python
"""`Part`: the one modelling concept (like torch's nn.Module). Parameters are
annotated class attributes; features and child parts are registered by
assigning them to `self.<name>` inside `build()`, in timeline order."""
import inspect
import re
from contextvars import ContextVar
from dataclasses import dataclass

from aicad.core.graph import EncapsulationError, Feature, ModelError, Node, Ref
from aicad.core.units import Angle, Length, UnitError, require


class ParamError(ModelError):
    code = "unknown-param"


class DuplicateNameError(ModelError):
    code = "duplicate-name"


_recording: ContextVar["Part | None"] = ContextVar("recording", default=None)


@dataclass(frozen=True, eq=False)
class Port:
    """A named interface a part exposes to its parent: a face ref."""

    owner: "Part"
    name: str
    ref: Ref

    def __str__(self) -> str:
        return f"{self.owner.path}.{self.name}"


@dataclass(frozen=True)
class Mate:
    """Place `moving.owner` so its port face sits on `anchor`'s port face."""

    anchor: Port
    moving: Port


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class Part(Node):
    _param_specs: dict[str, tuple[str, object]] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        specs = dict(cls._param_specs)
        for name, annotation in inspect.get_annotations(cls).items():  # lazy-annotation safe (3.14)
            if annotation in (Length, Angle):
                specs[name] = (annotation.dim, cls.__dict__.get(name))
        cls._param_specs = specs

    def __init__(self, **overrides):
        unknown = set(overrides) - set(self._param_specs)
        if unknown:
            valid = ", ".join(sorted(self._param_specs)) or "none"
            raise ParamError(f"{type(self).__name__}: unknown parameter(s) {sorted(unknown)} (parameters: {valid})")
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_mates", [])
        object.__setattr__(self, "_recorded", False)
        for name, (dim, default) in self._param_specs.items():
            value = overrides.get(name, default)
            object.__setattr__(self, name, require(value, dim, f"{type(self).__name__}.{name}"))

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or _snake(type(self).__name__)
        return f"{self._owner.path}.{self._name}"

    def build(self) -> None:
        raise NotImplementedError(f"{type(self).__name__} must define build()")

    def record(self) -> "Part":
        """Run `build()` once, recording the feature graph (no geometry)."""
        if not self._recorded:
            object.__setattr__(self, "_recorded", True)
            token = _recording.set(self)
            try:
                self.build()
            finally:
                _recording.reset(token)
        return self

    def __setattr__(self, name: str, value) -> None:
        if isinstance(value, (Feature, Part)) and not name.startswith("_"):
            if name in self.__dict__:
                raise DuplicateNameError(f"{self.path}: '{name}' is already defined")
            if value._owner is not None:
                raise DuplicateNameError(f"{self.path}.{name}: already assigned as '{value.path}'")
            object.__setattr__(value, "_name", name)
            object.__setattr__(value, "_owner", self)
            if isinstance(value, Feature):
                for ref in value.inputs():
                    self._check_local(ref, f"{value.path} uses")
                self._features.append(value)
            else:
                self._children[name] = value
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str):
        # Only reached for missing attributes: features/ports not yet recorded.
        if name.startswith("_"):
            raise AttributeError(name)
        self.record()
        if name in self.__dict__:
            return self.__dict__[name]
        if name in self._ports:
            return self._ports[name]
        ports = ", ".join(self._ports) or "none"
        raise AttributeError(f"{self.path} has no feature, part, or port '{name}' (ports: {ports})")

    def _check_local(self, ref: Ref, what: str) -> None:
        owner = ref.node._owner
        if owner is None:
            raise ModelError(f"{what} {ref}: assign that feature to self.<name> first")
        if owner is not self:
            ports = ", ".join(owner._ports) if isinstance(owner, Part) else ""
            raise EncapsulationError(
                f"{what} {ref}, which is internal to {owner.path}; use one of its ports ({ports or 'none'})"
            )

    def port(self, name: str, ref: Ref) -> Port:
        self._check_local(ref, f"port {self.path}.{name} uses")
        if name in self._ports:
            raise DuplicateNameError(f"{self.path}: port '{name}' is already defined")
        self._ports[name] = Port(self, name, ref)
        return self._ports[name]

    def params(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in self._param_specs}

    @property
    def features(self) -> list[Feature]:
        return list(self.record()._features)

    @property
    def children(self) -> dict[str, "Part"]:
        return dict(self.record()._children)

    @property
    def ports(self) -> dict[str, Port]:
        return dict(self.record()._ports)

    @property
    def mates(self) -> list[Mate]:
        return list(self.record()._mates)


def mate(anchor: Port, moving: Port) -> None:
    """Inside `build()`: move `moving`'s part so its port face sits flush on
    `anchor`'s port face (normals opposed, face centres coincident). Both must
    be ports of direct children; each child can be moved by at most one mate."""
    part = _recording.get()
    if part is None:
        raise ModelError("mate() can only be called inside build()")
    for p in (anchor, moving):
        if not isinstance(p, Port):
            raise EncapsulationError(f"{part.path}: mate() takes ports, got {p}")
        if p.owner._owner is not part:
            raise EncapsulationError(f"{part.path}: mate() needs ports of its own children, got {p}")
    if any(m.moving.owner is moving.owner for m in part._mates):
        raise ModelError(f"{part.path}: {moving.owner.path} is already placed by another mate")
    part._mates.append(Mate(anchor, moving))
```

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: `244 passed, 1 xfailed`

- [ ] **Step 5: Commit**

```bash
git add src/aicad/core/graph.py src/aicad/core/features.py src/aicad/core/part.py tests/core/test_part.py
git commit -m "feat(core): Part DSL with feature graph, refs, ports, mate"
```

---

### Task 5: Evaluate parts into tagged geometry

**Files:**
- Create: `src/aicad/kernel/frames.py`
- Create: `src/aicad/kernel/evaluate.py`
- Replace: `src/aicad/kernel/faces.py`
- Replace: `src/aicad/kernel/ops.py`
- Test: `tests/kernel/test_frames.py`
- Test: `tests/kernel/test_evaluate.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `frames.py`:
    - `Frame(origin, u, v, n)` with `.point(du, dv, dn)`, `.ax2(du, dv, dn)`, `.ax3()`, `.flipped()`.
    - `WORLD`, `face_frame(face)`, and `mate_transform(anchor: Frame, moving: Frame) -> gp_Trsf`.
  - `faces.py`: `shared_edges(keys_a, keys_b)`.
  - `ops.py`: `compound(parts) -> TaggedShape` and `moved(part, trsf) -> TaggedShape`.
  - `evaluate.py`:
    - `evaluate(part) -> Built`.
    - `Built(part, body, children)` with `.faces(ref) -> FaceSet` (resolves anywhere in the tree), `.solids()`, `.shape` (a compound), and `.moved(trsf)`.
    - Placement with `.on()`, `Holes.through()`, and mates need a flat face. A curved one raises `KernelOpError(code="not-planar")` naming the reference, e.g. `peg.knob: peg.body.side is curved; this needs a flat face`.

**Why:** Placement is built directly in the target frame with `BRepPrimAPI_MakeBox(gp_Ax2, ...)`, so nothing is transformed after construction and face identities stay stable. Mated children are moved with `Moved(TopLoc_Location)`; `moved()` relocates each tagged `FaceKey`, which stays `IsSame` with the corresponding face of the moved shape. An assembly keeps its children as separate solids.

- [ ] **Step 1: Write the failing tests**

`tests/kernel/test_frames.py`:
```python
import pytest

from aicad.kernel.frames import face_frame
from aicad.kernel.ops import box

EXPECTED = {  # role: (u, v, n)
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "bottom": ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
    "front": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "right": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
}


@pytest.mark.parametrize("role", EXPECTED)
def test_face_frame_axes(role):
    frame = face_frame(box("b", 10, 20, 30).ref("b", role).one().face)
    for got, want in zip((frame.u, frame.v, frame.n), EXPECTED[role]):
        assert got == pytest.approx(want, abs=1e-12)


def test_face_frame_origin_is_face_centre():
    frame = face_frame(box("b", 10, 20, 30).ref("b", "top").one().face)
    assert frame.origin == pytest.approx((5, 10, 30))
```

`tests/kernel/test_evaluate.py`:
```python
"""Evaluating DSL parts: placement, holes, fillets, shells, mates."""
import math

import pytest

from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import Length, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, bounds, centroid, is_planar, is_valid, plane_normal, volume
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceCardinalityError
from tests.kernel.invariants import assert_all_faces_tagged


def one(built, ref):
    return built.faces(ref).one().face


class Bracket(Part):
    width: Length = 40 * mm
    wall: Length = 3 * mm

    def build(self):
        self.base = Box(self.width, 20 * mm, self.wall)
        self.upright = Box(self.width, self.wall, 30 * mm).on(self.base.top, offset=(0 * mm, 10 * mm - self.wall / 2))
        self.mount = Holes(4 * mm, at=[(-12 * mm, -3 * mm), (12 * mm, -3 * mm)]).through(self.base.top)
        self.round = Fillet(2 * mm, edges_between=(self.upright.front, self.base.top))
        self.port("mount", self.base.bottom)
        self.port("shelf", self.upright.front)


def test_box_defaults_to_world_origin_centred_in_xy():
    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 20 * mm, 5 * mm)

    built = evaluate(Block())
    assert bounds(built.body.shape) == pytest.approx((-5, -10, 0, 5, 10, 5), abs=1e-6)


def test_bracket_builds_valid_and_fully_tagged():
    built = evaluate(Bracket())
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)


def test_on_places_box_on_face_with_offset():
    b = Bracket().record()
    built = evaluate(b)
    top = one(built, b.upright.top)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert centroid(top)[2] == pytest.approx(3 + 30)
    back = one(built, b.upright.back)
    assert plane_normal(back) == pytest.approx((0, 1, 0))
    assert centroid(back)[1] == pytest.approx(10)  # flush with the base's back face


def test_base_top_survives_upright_holes_and_fillet():
    b = Bracket().record()
    built = evaluate(b)
    top = one(built, b.base.top)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert centroid(top)[2] == pytest.approx(3)


def test_holes_have_walls_at_offsets():
    b = Bracket().record()
    built = evaluate(b)
    walls = built.faces(b.mount.wall)
    assert len(walls) == 2
    xs = sorted(round(centroid(k.face)[0], 6) for k in walls)
    assert xs == [-12, 12]
    assert all(not is_planar(k.face) for k in walls)


def test_fillet_between_named_faces():
    b = Bracket().record()
    built = evaluate(b)
    face = one(built, b.round.between(b.base.top, b.upright.front))
    assert not is_planar(face)
    assert len(built.faces(b.round.faces)) == 1


def test_fillet_on_faces_that_share_no_edge_is_no_effect():
    class Apart(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.round = Fillet(1 * mm, edges_between=(self.body.top, self.body.bottom))

    with pytest.raises(KernelOpError) as exc:
        evaluate(Apart())
    assert exc.value.code == "no-effect"


def test_cylinder_on_side_face_points_along_normal():
    class Peg(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.peg = Cylinder(3 * mm, 5 * mm).on(self.body.right)

    p = Peg().record()
    built = evaluate(p)
    end = one(built, p.peg.top)
    assert plane_normal(end) == pytest.approx((1, 0, 0))
    assert centroid(end) == pytest.approx((15, 0, 10))


def test_shell_inner_faces_by_source():
    class Cup(Part):
        wall: Length = 2 * mm

        def build(self):
            self.body = Box(30 * mm, 20 * mm, 15 * mm)
            self.hollow = Shell(self.body.top, self.wall)

    c = Cup().record()
    built = evaluate(c)
    floor = one(built, c.hollow.inner(c.body.bottom))
    assert plane_normal(floor) == pytest.approx((0, 0, 1))
    assert centroid(floor)[2] == pytest.approx(2)
    assert str(c.hollow.inner(c.body.bottom)) == "cup.hollow.inner[cup.body.bottom]"


def test_split_reference_error_names_paths():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)  # splits body.top in two
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Ribbed())
    assert str(exc.value) == "ribbed.body.top: expected 1 face, got 2 (split by 'ribbed.rib')"


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 3 * mm)
        self.port("bottom", self.base.bottom)
        self.port("top", self.base.top)


class Stack(Part):
    def build(self):
        self.lower = Plate()
        self.upper = Plate()
        mate(self.lower.top, self.upper.bottom)


def test_mate_puts_faces_together():
    s = Stack().record()
    built = evaluate(s)
    lower_top = one(built, s.lower.top.ref)
    upper_bottom = one(built, s.upper.bottom.ref)
    assert centroid(upper_bottom) == pytest.approx(centroid(lower_top))
    assert plane_normal(upper_bottom) == pytest.approx(tuple(-n for n in plane_normal(lower_top)))
    assert bounds(built.shape)[5] == pytest.approx(6, abs=1e-6)


def test_assembly_keeps_children_as_separate_solids():
    built = evaluate(Stack())
    assert len(built.solids()) == 2
    assert sum(volume(s.shape) for s in built.solids()) == pytest.approx(2 * 40 * 20 * 3)


@pytest.mark.parametrize("width", [30, 40, 55, 80])
@pytest.mark.parametrize("wall", [2, 3, 5])
def test_bracket_references_stable_across_params(width, wall):
    b = Bracket(width=width * mm, wall=wall * mm).record()
    built = evaluate(b)
    assert_all_faces_tagged(built.body)
    assert centroid(one(built, b.base.top))[2] == pytest.approx(wall)
    assert centroid(one(built, b.upright.top))[2] == pytest.approx(wall + 30)
    assert len(built.faces(b.mount.wall)) == 2
    assert not is_planar(one(built, b.round.between(b.base.top, b.upright.front)))


class Rod(Part):
    def build(self):
        self.body = Cylinder(5 * mm, 20 * mm)
        self.port("side", self.body.side)
        self.port("end", self.body.top)


def test_on_curved_face_is_not_planar_error():
    class Peg(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 20 * mm)
            self.knob = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.side)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Peg())
    assert exc.value.code == "not-planar"
    assert str(exc.value) == "peg.knob: peg.body.side is curved; this needs a flat face"


def test_holes_through_curved_face_is_not_planar_error():
    class Drilled(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 20 * mm)
            self.hole = Holes(2 * mm).through(self.body.side)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Drilled())
    assert exc.value.code == "not-planar"


def test_mate_on_curved_port_is_not_planar_error():
    class Pair(Part):
        def build(self):
            self.a, self.b = Rod(), Rod()
            mate(self.a.side, self.b.end)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Pair())
    assert exc.value.code == "not-planar"
    assert "pair.a.body.side is curved" in str(exc.value)
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/kernel/test_frames.py tests/kernel/test_evaluate.py`
Expected: 2 collection errors, `ModuleNotFoundError: No module named 'aicad.kernel.frames'` and `... 'aicad.kernel.evaluate'`

- [ ] **Step 3: Implement**

`src/aicad/kernel/frames.py`:
```python
"""Local frames on planar faces, used to place features and mate parts."""
from dataclasses import dataclass

from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf

from aicad.kernel.faces import centroid, is_planar, plane_normal

Vec = tuple[float, float, float]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    n = sum(x * x for x in a) ** 0.5
    return tuple(x / n for x in a)


@dataclass(frozen=True)
class Frame:
    """Right-handed frame on a face: origin at the face centre, `n` the
    outward normal, `v` "up" (world +Z projected onto the face, or world +Y
    for horizontal faces), `u = v x n` (so u, v, n is right-handed)."""

    origin: Vec
    u: Vec
    v: Vec
    n: Vec

    def point(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0) -> Vec:
        return tuple(o + du * a + dv * b + dn * c for o, a, b, c in zip(self.origin, self.u, self.v, self.n))

    def ax2(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0) -> gp_Ax2:
        """OCCT frame at an offset point: local Z = n, local X = u."""
        return gp_Ax2(gp_Pnt(*self.point(du, dv, dn)), gp_Dir(*self.n), gp_Dir(*self.u))

    def ax3(self) -> gp_Ax3:
        return gp_Ax3(gp_Pnt(*self.origin), gp_Dir(*self.n), gp_Dir(*self.u))

    def flipped(self) -> "Frame":
        """Same origin, facing the other way (normal and u reversed)."""
        return Frame(self.origin, tuple(-x for x in self.u), self.v, tuple(-x for x in self.n))


WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def face_frame(face) -> Frame:
    if not is_planar(face):
        raise ValueError("face_frame() needs a planar face")
    n = plane_normal(face)
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, n))
    v = _cross(n, u)
    return Frame(centroid(face), u, v, n)


def mate_transform(anchor: Frame, moving: Frame) -> gp_Trsf:
    """Rigid motion taking `moving` onto `anchor.flipped()`: the moving face
    centre lands on the anchor centre and the two faces point at each other."""
    trsf = gp_Trsf()
    trsf.SetDisplacement(moving.ax3(), anchor.flipped().ax3())
    return trsf
```

`src/aicad/kernel/evaluate.py`:
```python
"""Evaluate a recorded Part into tagged geometry.

Each part's features run in timeline order against its body; child parts are
evaluated on their own and then placed by the parent's mates. Tags point at
feature-graph nodes, so references resolve by identity, never by name."""
from dataclasses import dataclass, field

from aicad.core.features import Box, Cylinder, Fillet, Holes, Placed, Shell
from aicad.core.graph import Feature, ModelError, Ref
from aicad.core.part import Part
from aicad.kernel.faces import bounds, edges_of_keys, is_planar, shared_edges
from aicad.kernel.frames import WORLD, Frame, face_frame, mate_transform
from aicad.kernel.ops import box, compound, cut, cylinder, fillet, fuse, moved, shell
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet, resolve


@dataclass
class Built:
    """An evaluated part: its own body plus evaluated, placed children."""

    part: Part
    body: TaggedShape | None
    children: dict[str, "Built"] = field(default_factory=dict)

    def owner_of(self, ref: Ref) -> "Built":
        owner = ref.node._owner
        if owner is self.part:
            return self
        for child in self.children.values():
            try:
                return child.owner_of(ref)
            except KeyError:
                continue
        raise KeyError(str(ref))

    def faces(self, ref: Ref) -> FaceSet:
        """Resolve a reference anywhere in this part tree to its faces."""
        built = self.owner_of(ref)
        if built.body is None:
            raise ModelError(f"{ref}: {built.part.path} has no body")
        return resolve(built.body.table, ref.tag)

    def solids(self) -> list[TaggedShape]:
        own = [self.body] if self.body is not None else []
        return own + [s for child in self.children.values() for s in child.solids()]

    @property
    def shape(self):
        return compound(self.solids()).shape

    def moved(self, trsf) -> "Built":
        return Built(
            self.part,
            moved(self.body, trsf) if self.body is not None else None,
            {name: child.moved(trsf) for name, child in self.children.items()},
        )


def _face(body: TaggedShape | None, ref: Ref, feature: Feature):
    if body is None:
        raise ModelError(f"{feature}: needs an existing body to use {ref}")
    return resolve(body.table, ref.tag)


def _flat_frame(faces: FaceSet, ref: Ref, owner) -> Frame:
    """Frame of the single flat face `ref` resolves to. Placement, holes and
    mates need a flat face; a curved one is a `not-planar` error naming `ref`."""
    face = faces.one().face
    if not is_planar(face):
        raise KernelOpError(owner, f"{ref} is curved; this needs a flat face", code="not-planar")
    return face_frame(face)


def _placement(body: TaggedShape | None, feature: Placed) -> Frame:
    if feature.on_ref is None:
        return WORLD
    return _flat_frame(_face(body, feature.on_ref, feature), feature.on_ref, feature)


def _apply(feature: Feature, body: TaggedShape | None) -> TaggedShape:
    if isinstance(feature, Box):
        frame = _placement(body, feature)
        dx, dy, dz = feature.size
        du, dv = feature.offset
        new = box(feature, dx, dy, dz, frame=frame.ax2(du - dx / 2, dv - dy / 2))
        return new if body is None else fuse(body, new, feature)
    if isinstance(feature, Cylinder):
        frame = _placement(body, feature)
        new = cylinder(feature, feature.r, feature.h, at=frame.point(*feature.offset), axis=frame.n)
        return new if body is None else fuse(body, new, feature)
    if isinstance(feature, Holes):
        frame = _flat_frame(_face(body, feature.face, feature), feature.face, feature)
        x0, y0, z0, x1, y1, z1 = bounds(body.shape)
        depth = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5 + 2
        minus_n = tuple(-c for c in frame.n)
        tools = [
            cylinder(feature, feature.r, depth, at=frame.point(u, v, 1.0), axis=minus_n, side_role="wall")
            for u, v in feature.at
        ]
        return cut(body, compound(tools), feature)
    if isinstance(feature, Fillet):
        if feature.edges_of is not None:
            edges = edges_of_keys(_face(body, feature.edges_of, feature))
        else:
            a, b = (_face(body, ref, feature) for ref in feature.edges_between)
            edges = shared_edges(a, b)
            if not edges:
                names = " and ".join(map(str, feature.edges_between))
                raise KernelOpError(feature, f"{names} share no edge", code="no-effect")
        return fillet(body, edges, feature.r, feature)
    if isinstance(feature, Shell):
        return shell(body, _face(body, feature.openings, feature), feature.thickness, feature)
    raise ModelError(f"{feature}: unsupported feature type {type(feature).__name__}")


def evaluate(part: Part) -> Built:
    part.record()
    body = None
    for feature in part.features:
        body = _apply(feature, body)
    built = Built(part, body)
    for name, child in part.children.items():
        built.children[name] = evaluate(child)
    for m in part.mates:
        anchor = _flat_frame(built.faces(m.anchor.ref), m.anchor.ref, part)
        moving_built = built.children[m.moving.owner._name]
        moving = _flat_frame(moving_built.faces(m.moving.ref), m.moving.ref, part)
        built.children[m.moving.owner._name] = moving_built.moved(mate_transform(anchor, moving))
    return built
```

`src/aicad/kernel/faces.py`:
```python
"""Face identity and geometry queries over OpenCascade shapes."""
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shape, TopoDS_Vertex


class FaceKey:
    """Hashable face identity. Two keys are equal when the faces are the same
    topological face (orientation ignored), which is what tag tracking needs."""

    __slots__ = ("face",)

    def __init__(self, face: TopoDS_Face):
        self.face = face

    def __hash__(self) -> int:
        return hash(self.face)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FaceKey) and self.face.IsSame(other.face)


def faces_of(shape: TopoDS_Shape) -> list[TopoDS_Face]:
    return _unique(shape, TopAbs_FACE, TopoDS.Face)


def edges_of(shape: TopoDS_Shape) -> list[TopoDS_Edge]:
    return _unique(shape, TopAbs_EDGE, TopoDS.Edge)


def vertices_of(shape: TopoDS_Shape) -> list[TopoDS_Vertex]:
    return _unique(shape, TopAbs_VERTEX, TopoDS.Vertex)


def edges_of_keys(keys) -> list[TopoDS_Edge]:
    """Unique edges of the faces behind `keys` (FaceKeys), deduped by `IsSame`."""
    edges = ShapeMap()
    for key in keys:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, edges)
    return [TopoDS.Edge(edges.FindKey(i)) for i in range(1, edges.Extent() + 1)]


def _unique(shape, kind, cast):
    """Sub-shapes of `kind`, deduped by `IsSame` (not by hash), in explorer order."""
    found = ShapeMap()
    TopExp.MapShapes_s(shape, kind, found)
    return [cast(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def _props(face: TopoDS_Face) -> GProp_GProps:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props


def area(face: TopoDS_Face) -> float:
    return _props(face).Mass()


def centroid(face: TopoDS_Face) -> tuple[float, float, float]:
    c = _props(face).CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def is_planar(face: TopoDS_Face) -> bool:
    return BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane


def plane_normal(face: TopoDS_Face) -> tuple[float, float, float]:
    """Outward unit normal of a planar face."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        raise ValueError("plane_normal() needs a planar face")
    d = surface.Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * d.X(), sign * d.Y(), sign * d.Z())


def is_valid(shape: TopoDS_Shape) -> bool:
    return BRepCheck_Analyzer(shape).IsValid()


def volume(shape: TopoDS_Shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def bounds(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    """Axis-aligned bounds (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def shared_edges(keys_a, keys_b) -> list[TopoDS_Edge]:
    """Edges that lie on both face sets (by `IsSame`)."""
    b_edges = ShapeMap()
    for key in keys_b:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, b_edges)
    return [e for e in edges_of_keys(keys_a) if b_edges.Contains(e)]
```

`src/aicad/kernel/ops.py`:
```python
"""Tagged primitives and operations. Every op returns a new TaggedShape.

`feature` is the identity recorded in tags and change attribution: a
feature-graph node in the DSL, or a plain string in kernel-level tests.
"""
from collections.abc import Hashable
from contextlib import contextmanager

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge

from aicad.kernel.faces import FaceKey, centroid, edges_of, faces_of, is_planar, is_valid, vertices_of, volume
from aicad.kernel.history import propagate
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable, between

Vec = tuple[float, float, float]


def _shape_or_raise(op, feature: Hashable, message: str, build: bool = True, check: bool = True):
    """Optionally run `op.Build()`, then fetch `op.Shape()`, translating a raw
    OCCT failure (not-done flag, exception, or — with `check` — an invalid
    result shape, which OCCT can return while reporting success) into
    `KernelOpError`.

    Boolean builders compute their result in the constructor, so they pass
    `build=False`; building them again would redo the whole boolean. With
    `check`, the result must be a valid solid with positive volume. Some
    builders (e.g. `ShapeUpgrade_UnifySameDomain`) have no `IsDone()`."""
    is_done = getattr(op, "IsDone", None)
    try:
        if build:
            op.Build()
        if is_done is not None and not is_done():
            raise KernelOpError(feature, message)
        shape = op.Shape()
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(feature, message) from err
    if check and (not is_valid(shape) or volume(shape) <= 0):
        # BRepCheck can pass an inside-out solid, whose volume is negative.
        raise KernelOpError(feature, f"{message}: result is not a valid solid")
    return shape


@contextmanager
def _kernel_errors(feature: Hashable, message: str):
    """Translate any raw OCCT exception raised inside the block (building,
    or later history queries such as Modified/Generated) into KernelOpError."""
    try:
        yield
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(feature, message) from err


def _require_effect(before, after, feature: Hashable, what: str) -> None:
    """Raise `no-effect` when an op left the volume unchanged."""
    if abs(volume(after) - volume(before)) <= 1e-9 * max(volume(before), 1.0):
        raise KernelOpError(feature, f"{what} had no effect", code="no-effect")


def _require_positive(feature: Hashable, **sizes: float) -> None:
    """OCCT raises on some bad sizes but silently builds degenerate shapes for
    others (e.g. a zero-radius cylinder), so primitives check sizes first."""
    bad = [f"{name}={value:g}" for name, value in sizes.items() if not value > 0]
    if bad:
        raise KernelOpError(feature, f"sizes must be positive, got {', '.join(bad)}")


def _new(shape, feature: Hashable, roles: dict) -> TaggedShape:
    faces = {FaceKey(f): frozenset() for f in faces_of(shape)}
    for role, face in roles.items():
        faces[FaceKey(face)] = frozenset({Tag(feature, role)})
    return TaggedShape(shape, TagTable(faces))


def box(feature: Hashable, dx: float, dy: float, dz: float, at: Vec = (0, 0, 0), frame: gp_Ax2 | None = None) -> TaggedShape:
    """Box with its minimum corner at `at` (or at `frame`'s origin, extending
    along its X/Y/Z axes). Roles by outward normal in that frame:
    top +Z, bottom -Z, front -Y, back +Y, left -X, right +X."""
    _require_positive(feature, dx=dx, dy=dy, dz=dz)
    with _kernel_errors(feature, "box failed"):
        mb = BRepPrimAPI_MakeBox(frame if frame is not None else gp_Ax2(gp_Pnt(*at), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), dx, dy, dz)
        shape = mb.Shape()
    # OCCT names faces differently (its "Front" is local +X, "Left" local -Y,
    # "Back" local -X, "Right" local +Y); map to ours explicitly.
    roles = {
        "top": mb.TopFace(), "bottom": mb.BottomFace(),
        "front": mb.LeftFace(), "back": mb.RightFace(),
        "left": mb.BackFace(), "right": mb.FrontFace(),
    }
    return _new(shape, feature, roles)


def cylinder(feature: Hashable, r: float, h: float, at: Vec = (0, 0, 0), axis: Vec = (0, 0, 1), side_role: str = "side") -> TaggedShape:
    """Cylinder with its base centred on `at`. Roles: `side_role` (default
    "side"), bottom (at `at`), top."""
    _require_positive(feature, r=r, h=h)
    with _kernel_errors(feature, "cylinder failed"):
        shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, h).Shape()
    roles = {}
    for face in faces_of(shape):
        if not is_planar(face):
            roles[side_role] = face
        else:
            offset = sum((c - a) * n for c, a, n in zip(centroid(face), at, axis))
            roles["bottom" if abs(offset) < 1e-9 else "top"] = face
    return _new(shape, feature, roles)


def cut(target: TaggedShape, tool: TaggedShape, feature: Hashable) -> TaggedShape:
    with _kernel_errors(feature, "boolean cut failed"):
        op = BRepAlgoAPI_Cut(target.shape, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False)
        _require_effect(target.shape, shape, feature, "cut")
        table = propagate(target.table.union(tool.table), op, shape, feature)
        return TaggedShape(shape, table)


def fuse(a: TaggedShape, b: TaggedShape, feature: Hashable) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face.
    If the merge produces an invalid shape, keep the valid un-merged union."""
    with _kernel_errors(feature, "boolean fuse failed"):
        op = BRepAlgoAPI_Fuse(a.shape, b.shape)
        shape = _shape_or_raise(op, feature, "boolean fuse failed", build=False)
        _require_effect(a.shape, shape, feature, "fuse")
        table = propagate(a.table.union(b.table), op, shape, feature)
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
        unified = _shape_or_raise(unify, feature, "coplanar-face merge failed", check=False)
        if not is_valid(unified):
            return TaggedShape(shape, table)
        return TaggedShape(unified, propagate(table, unify.History(), unified, feature))


def _blend_tags(op, target: TaggedShape, feature: Hashable, role: str) -> dict[FaceKey, set[Tag]]:
    """Tags for faces OCCT generated from an *edge or vertex* of `target`
    (fillet faces, vertex-blend corners, a shell's rounded inner edges). OCCT
    may generate such faces from sub-shapes the caller never passed in (e.g.
    where a new fillet runs into an old one), so every edge and vertex is
    asked. A face from the edge between faces A and B gets
    `Tag(feature, role, between(A, B))` for each tag pair; a face from a vertex
    (or from an edge with an untagged side) gets a plain `Tag(feature, role)`."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    extra: dict[FaceKey, set[Tag]] = {}
    for edge in edges_of(target.shape):
        faces = [TopoDS.Face(f) for f in ancestors.FindFromKey(edge)]
        tag_sets = [target.table.faces.get(FaceKey(f), frozenset()) for f in faces]
        sources = {between(a, b) for a in tag_sets[0] for b in tag_sets[1]} if len(tag_sets) == 2 else set()
        for image in op.Generated(edge):
            if image.ShapeType() == TopAbs_FACE:
                tags = {Tag(feature, role, src) for src in sources} or {Tag(feature, role)}
                extra.setdefault(FaceKey(image), set()).update(tags)
    for vertex in vertices_of(target.shape):
        for image in op.Generated(vertex):
            if image.ShapeType() == TopAbs_FACE:
                extra.setdefault(FaceKey(image), set()).add(Tag(feature, role))
    return extra


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable) -> TaggedShape:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`)."""
    with _kernel_errors(feature, f"fillet r={r} failed"):
        op = BRepFilletAPI_MakeFillet(target.shape)
        for edge in edges:
            op.Add(r, edge)
        shape = _shape_or_raise(op, feature, f"fillet r={r} failed")
        extra = _blend_tags(op, target, feature, "face")
        for tags in extra.values():
            tags.discard(Tag(feature, "face"))  # a sourceless blend is only one of the `faces`
            tags.add(Tag(feature, "faces"))
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra))


def shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`.

    Each new inner face is tagged `<feature>.inner[<tag>]` for every tag on the
    outer face it offsets from. At a concave outer edge OCCT inserts a rounded
    inner face generated from that *edge*; it is tagged
    `<feature>.inner[between(A, B)]` for the two faces meeting there. Faces
    generated from vertices get a plain `<feature>.inner`. The ring left where
    an opening was is tagged `<feature>.rim`. OCCT reports an opening as
    *modified into* the rim, so openings are passed as `consumed`: their tags
    end here and resolve empty, attributed to `feature`.
    """
    with _kernel_errors(feature, f"shell thickness={thickness} failed"):
        removed = List_TopoDS_Shape()
        for key in openings:
            removed.Append(key.face)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(target.shape, removed, -thickness, 1e-3)
        shape = _shape_or_raise(op, feature, f"shell thickness={thickness} failed")
        generated_any = any(True for f in faces_of(target.shape) for _ in op.Generated(f))
        if not generated_any or volume(shape) >= volume(target.shape):
            raise KernelOpError(feature, f"shell thickness={thickness} did not hollow the solid", code="no-effect")
        opening_keys = set(openings)
        extra = _blend_tags(op, target, feature, "inner")
        for key, tags in target.table.faces.items():
            if key in opening_keys:
                images, new_tags = op.Modified(key.face), {Tag(feature, "rim")}
            else:
                images, new_tags = op.Generated(key.face), {Tag(feature, "inner", t) for t in tags}
            for image in images:
                if image.ShapeType() == TopAbs_FACE:
                    extra.setdefault(FaceKey(image), set()).update(new_tags)
        table = propagate(target.table, op, shape, feature, extra, consumed=opening_keys)
        return TaggedShape(shape, table)


def compound(parts: list[TaggedShape]) -> TaggedShape:
    """Several disjoint tagged solids as one shape (e.g. a set of hole tools)."""
    builder, result = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(result)
    table = TagTable()
    for part in parts:
        builder.Add(result, part.shape)
        table = table.union(part.table)
    return TaggedShape(result, table)


def moved(part: TaggedShape, trsf) -> TaggedShape:
    """Rigidly move a tagged shape; tags follow their (relocated) faces."""
    loc = TopLoc_Location(trsf)
    faces = {FaceKey(TopoDS.Face(k.face.Moved(loc))): tags for k, tags in part.table.faces.items()}
    return TaggedShape(part.shape.Moved(loc), TagTable(faces, part.table.last_change))
```

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: `276 passed, 1 xfailed`

- [ ] **Step 5: Commit**

```bash
git add src/aicad/kernel/frames.py src/aicad/kernel/evaluate.py src/aicad/kernel/faces.py src/aicad/kernel/ops.py tests/kernel/test_frames.py tests/kernel/test_evaluate.py
git commit -m "feat(kernel): evaluate Parts into tagged geometry"
```

---

### Task 6: Public API and a worked example

**Files:**
- Create: `examples/wall_bracket.py`
- Replace: `src/aicad/__init__.py`
- Test: `tests/test_examples.py`

**Interfaces:**
- Produces: `from aicad import *`, which exports `Angle, Box, Built, Cylinder, Fillet, Holes, Length, Part, Shell, cm, deg, evaluate, inch, mate, mm`.

**Why:** This matches the `from aicad import *` style in the spec's examples. The example doubles as an end-to-end test.

- [ ] **Step 1: Write the failing tests**

`tests/test_examples.py`:
```python
"""The public DSL surface and the shipped example."""
import runpy
from pathlib import Path

import aicad
from aicad.kernel.faces import is_valid, plane_normal
from tests.kernel.invariants import assert_all_faces_tagged

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_star_import_exposes_the_dsl():
    for name in ["Part", "Box", "Cylinder", "Holes", "Fillet", "Shell", "mate", "evaluate", "mm", "Length"]:
        assert name in aicad.__all__


def test_wall_bracket_example_builds(capsys):
    runpy.run_path(str(EXAMPLES / "wall_bracket.py"), run_name="__main__")
    out = capsys.readouterr().out
    assert "wall_bracket: volume" in out
    assert "wall_bracket.corner Fillet" in out
    assert "ports: wall_bracket.wall, wall_bracket.shelf" in out


def test_shelf_port_faces_up():
    module = runpy.run_path(str(EXAMPLES / "wall_bracket.py"))
    bracket = module["WallBracket"]()
    built = aicad.evaluate(bracket)
    shelf = built.faces(bracket.shelf.ref).one().face
    assert plane_normal(shelf) == (0.0, 0.0, 1.0)


def test_wall_bracket_is_valid_and_fully_tagged():
    module = runpy.run_path(str(EXAMPLES / "wall_bracket.py"))
    built = aicad.evaluate(module["WallBracket"]())
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/test_examples.py`
Expected: 4 failed: `AttributeError: module 'aicad' has no attribute '__all__'`, and `FileNotFoundError` for `examples/wall_bracket.py`

- [ ] **Step 3: Implement**

`examples/wall_bracket.py`:
```python
"""A printable wall bracket: an L of two plates, two screw holes in the base
(to screw up into the shelf), and a fillet in the inside corner. The upright's
back face mounts to the wall; the base's top carries the shelf.
Run: uv run python examples/wall_bracket.py"""
from aicad import Box, Fillet, Holes, Length, Part, evaluate, mm


class WallBracket(Part):
    width: Length = 40 * mm
    depth: Length = 30 * mm
    height: Length = 50 * mm
    wall: Length = 4 * mm
    screw_hole: Length = 4.5 * mm

    def build(self):
        self.base = Box(self.width, self.depth, self.wall)
        self.upright = Box(self.width, self.wall, self.height).on(
            self.base.top, offset=(0 * mm, self.depth / 2 - self.wall / 2)
        )
        self.screws = Holes(
            self.screw_hole, at=[(-self.width / 4, -self.wall), (self.width / 4, -self.wall)]
        ).through(self.base.top)
        self.corner = Fillet(3 * mm, edges_between=(self.upright.front, self.base.top))
        self.port("wall", self.upright.back)
        self.port("shelf", self.base.top)  # a shelf rests on top of the arm


if __name__ == "__main__":
    from aicad.kernel.faces import volume

    bracket = WallBracket()
    built = evaluate(bracket)
    print(f"{bracket.path}: volume {volume(built.body.shape):.0f} mm^3")
    for feature in bracket.features:
        print(" ", feature.path, type(feature).__name__)
    print("  ports:", ", ".join(map(str, bracket.ports.values())))
```

`src/aicad/__init__.py`:
```python
"""aicad: AI-native parametric CAD. `from aicad import *` gives the DSL."""
from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import Angle, Length, cm, deg, inch, mm
from aicad.kernel.evaluate import Built, evaluate

__all__ = [
    "Angle", "Box", "Built", "Cylinder", "Fillet", "Holes", "Length", "Part", "Shell",
    "cm", "deg", "evaluate", "inch", "mate", "mm",
]
```

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: `280 passed, 1 xfailed`

- [ ] **Step 5: Commit**

```bash
git add examples/wall_bracket.py src/aicad/__init__.py tests/test_examples.py
git commit -m "feat: public DSL exports and wall bracket example"
```

---

## Out of scope for 1a (later sub-milestones, spec §10)

- **1b:** diagnostics beyond kernel and reference errors (`thin-wall`, `potential-overhang`, `port-mismatch`, …), part tests (`checks()`), the catalog, and the printer profile.
- **1c:** the build pipeline and caching (including the rule that tag tables are identities in memory and paths on disk), determinism checks, mapping errors to source lines, and crash isolation in a worker process.
- **1d:** the CLI and MCP server, render, and export.
- **1e:** AI evals.
- Edge references (`EdgeSet`) and chamfers use the same `source` pattern; they arrive with the features that need them.
