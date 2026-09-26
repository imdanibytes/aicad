# aicad Milestone 0: Reference-Tracking Spike — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove that semantic face tags (`base.top`) survive cut, fuse, fillet, and shell operations in OpenCascade. This is the go/no-go gate in spec §10 before any DSL work starts.

**Architecture:** A pure-Python `aicad.refs` layer holds tags, tag tables, and set-valued references with cardinality errors. It treats face keys as opaque. An `aicad.kernel` layer is the only code that imports OCP (OpenCascade). It wraps faces in hashable `FaceKey`s, builds tagged primitives, and after every operation carries tags forward through OCCT's modification history (`Modified` / `IsDeleted` / `Generated`). Scenario tests assert both how a reference resolves *and* the geometry it points at, so a silent retarget fails the test.

**Tech Stack:** Python ≥3.12, uv, build123d ≥0.13 (used here only for the OCP/OCCT 8 bindings it installs), pytest.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md` (§5.2, §10)

**Status:** Every code block in this plan was run in a throwaway workspace on 2026-09-26: 143 tests passed. A mutation check confirmed that the scenario tests fail when history tracking, rim tagging, or box role mapping is broken.

## Global Constraints

- `requires-python = ">=3.12"`, dependency `build123d>=0.13`, dev dependency `pytest>=8`. Run everything with `uv run`.
- **Only `src/aicad/kernel/` may import `OCP`.** `src/aicad/refs/` is pure Python and must not import OCP or build123d.
- **OCP 8 naming:** most static methods have **no** `_s` suffix (`TopoDS.Face`, `TopoDS.Edge`), but some still do (`BRepGProp.SurfaceProperties_s`). Shape lists are `OCP.collections.List_TopoDS_Shape`, not `TopTools_ListOfShape`.
- **`TopoDS_Face.__eq__` is object identity.** Always compare faces with `IsSame`, via `FaceKey`. `hash(face)` is stable across `IsSame`, including reversed orientation.
- **Box role convention (ours, not OCCT's):** top +Z, bottom −Z, front −Y, back +Y, left −X, right +X.
- **Deterministic tests:** randomized sweeps use `random.Random(<fixed string seed>)`, never global randomness.
- Commit after every task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## File Structure

```
pyproject.toml                  project + pytest config
.gitignore
src/aicad/__init__.py
src/aicad/refs/__init__.py
src/aicad/refs/tags.py          Tag, TagTable (tag→faces, last-change attribution)
src/aicad/refs/faceset.py       FaceSet, resolve(), reference diagnostics
src/aicad/kernel/__init__.py
src/aicad/kernel/faces.py       FaceKey, face/edge iteration, area/centroid/normal, validity
src/aicad/kernel/tagged.py      TaggedShape, KernelOpError
src/aicad/kernel/history.py     propagate(): carry tags through OCCT history
src/aicad/kernel/ops.py         box, cylinder, cut, fuse, fillet, shell
tests/__init__.py
tests/refs/__init__.py
tests/refs/test_tags.py
tests/refs/test_faceset.py
tests/kernel/__init__.py
tests/kernel/test_primitives.py
tests/kernel/scenarios.py       spec §10 scenarios as reusable run_*(dims) functions
tests/kernel/test_scenarios.py  default dims + randomized sweep
docs/milestone-0-results.md     go/no-go record (Task 8)
```

---

### Task 1: Project scaffold and `TagTable`

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/aicad/__init__.py`, `src/aicad/refs/__init__.py`, `src/aicad/refs/tags.py`, `tests/__init__.py`, `tests/refs/__init__.py`
- Test: `tests/refs/test_tags.py`

**Interfaces:**
- Produces:
  - `Tag(feature: str, role: str)`: frozen, ordered; `str(tag) == "feature.role"`
  - `TagTable(faces: Mapping[Hashable, frozenset[Tag]] = {}, last_change: Mapping[Tag, str] = {})`: frozen, with methods:
    - `.faces_with(tag) -> list[Hashable]`
    - `.count(tag) -> int`
    - `.all_tags() -> set[Tag]`
    - `.is_known(tag) -> bool`
    - `.union(other) -> TagTable`
    - `.advance(new_faces, feature: str) -> TagTable`

- [ ] **Step 1: Create the scaffold**

`pyproject.toml`:
```toml
[project]
name = "aicad"
version = "0.0.1"
description = "AI-native parametric CAD"
requires-python = ">=3.12"
dependencies = ["build123d>=0.13"]

[dependency-groups]
dev = ["pytest>=8"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/aicad"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

`.gitignore`:
```
.venv/
__pycache__/
.pytest_cache/
```

Then:
```bash
mkdir -p src/aicad/refs src/aicad/kernel tests/refs tests/kernel
touch src/aicad/__init__.py src/aicad/refs/__init__.py src/aicad/kernel/__init__.py tests/__init__.py tests/refs/__init__.py tests/kernel/__init__.py
uv sync
```
Expected: uv creates `.venv` and installs build123d (and with it OCP) plus pytest.

- [ ] **Step 2: Write the failing test** — `tests/refs/test_tags.py`

```python
from aicad.refs.tags import Tag, TagTable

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
```

- [ ] **Step 3: Run it to verify it fails**

Run: `uv run pytest tests/refs/test_tags.py -v`
Expected: collection error, `ModuleNotFoundError: No module named 'aicad.refs.tags'`

- [ ] **Step 4: Implement** — `src/aicad/refs/tags.py`

```python
"""Tags name faces by the feature that made them and their semantic role.

This module is pure Python. Face keys are opaque hashables supplied by the kernel.
"""
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, order=True)
class Tag:
    feature: str
    role: str

    def __str__(self) -> str:
        return f"{self.feature}.{self.role}"


@dataclass(frozen=True)
class TagTable:
    """Which faces carry which tags, plus which feature last changed each tag's face count."""

    faces: Mapping[Hashable, frozenset[Tag]] = field(default_factory=dict)
    last_change: Mapping[Tag, str] = field(default_factory=dict)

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

    def advance(self, new_faces: Mapping[Hashable, frozenset[Tag]], feature: str) -> "TagTable":
        """Return the table after `feature` ran, recording `feature` for every
        pre-existing tag whose face count changed (split, merge-away, or consumed)."""
        after = TagTable(dict(new_faces))
        last_change = dict(self.last_change)
        for tag in self.all_tags():
            if after.count(tag) != self.count(tag):
                last_change[tag] = feature
        return TagTable(after.faces, last_change)
```

- [ ] **Step 5: Run it to verify it passes**

Run: `uv run pytest tests/refs/test_tags.py -v`
Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml uv.lock .gitignore src tests
git commit -m "feat(refs): Tag and TagTable with change attribution"
```

---

### Task 2: `FaceSet`, `resolve()`, and reference diagnostics

**Files:**
- Create: `src/aicad/refs/faceset.py`
- Test: `tests/refs/test_faceset.py`

**Interfaces:**
- Consumes: `Tag`, `TagTable` (Task 1)
- Produces:
  - `ReferenceDiagnostic(Exception)`, with a class attribute `code: str`
  - `UnknownReferenceError(ref: Tag)`, with `code = "unknown-reference"`
  - `ReferenceCardinalityError(ref: Tag, expected: int, actual: int, cause: str | None)`, with `code = "reference-cardinality"`
  - `FaceSet(ref: Tag, keys: tuple[Hashable, ...], cause: str | None)`, supporting `len()`, iteration, and `.one() -> Hashable`
  - `resolve(table: TagTable, ref: Tag) -> FaceSet`

- [ ] **Step 1: Write the failing test** — `tests/refs/test_faceset.py`

```python
import pytest

from aicad.refs.faceset import ReferenceCardinalityError, UnknownReferenceError, resolve
from aicad.refs.tags import Tag, TagTable

TOP = Tag("base", "top")


def test_resolve_one_returns_single_key():
    assert resolve(TagTable({"f1": frozenset({TOP})}), TOP).one() == "f1"


def test_resolve_unknown_raises():
    with pytest.raises(UnknownReferenceError) as err:
        resolve(TagTable(), TOP)
    assert err.value.code == "unknown-reference"


def test_one_on_split_names_cause():
    table = TagTable({"a": frozenset({TOP}), "b": frozenset({TOP})}, {TOP: "slot"})
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(table, TOP).one()
    assert err.value.code == "reference-cardinality"
    assert (err.value.expected, err.value.actual, err.value.cause) == (1, 2, "slot")
    assert str(err.value) == "base.top: expected 1 face, got 2 (split by 'slot')"


def test_one_on_consumed_names_cause():
    table = TagTable({}, {TOP: "slab"})
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(table, TOP).one()
    assert str(err.value) == "base.top: expected 1 face, got 0 (consumed by 'slab')"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/refs/test_faceset.py -v`
Expected: collection error, `ModuleNotFoundError: No module named 'aicad.refs.faceset'`

- [ ] **Step 3: Implement** — `src/aicad/refs/faceset.py`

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

    def __init__(self, ref: Tag, expected: int, actual: int, cause: str | None):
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
    cause: str | None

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

- [ ] **Step 4: Run it to verify it passes**

Run: `uv run pytest tests/refs -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add src/aicad/refs/faceset.py tests/refs/test_faceset.py
git commit -m "feat(refs): set-valued references with cardinality diagnostics"
```

---

### Task 3: Kernel face utilities and tagged primitives

**Files:**
- Create: `src/aicad/kernel/faces.py`, `src/aicad/kernel/tagged.py`, `src/aicad/kernel/ops.py`
- Test: `tests/kernel/test_primitives.py`

**Interfaces:**
- Consumes: `Tag`, `TagTable`, `FaceSet`, `resolve` (Tasks 1–2)
- Produces:
  - `FaceKey(face)`: hashable; equality via `IsSame`; `.face` is the `TopoDS_Face`
  - Face and edge iteration: `faces_of(shape) -> list[TopoDS_Face]`, `edges_of(shape) -> list[TopoDS_Edge]`, `edges_of_keys(keys) -> list[TopoDS_Edge]` (unique)
  - Face geometry: `area(face) -> float`, `centroid(face) -> tuple[float, float, float]`, `is_planar(face) -> bool`, `plane_normal(face) -> tuple[float, float, float]` (outward)
  - `is_valid(shape) -> bool`
  - `TaggedShape(shape, table)`, with `.ref(feature, role) -> FaceSet`
  - `KernelOpError(feature: str, message: str)`, with `.feature`
  - `box(path, dx, dy, dz, at=(0,0,0)) -> TaggedShape`: roles top/bottom/front/back/left/right
  - `cylinder(path, r, h, at=(0,0,0), axis=(0,0,1)) -> TaggedShape`: roles side/bottom/top

- [ ] **Step 1: Write the failing test** — `tests/kernel/test_primitives.py`

```python
import pytest

from aicad.kernel.faces import area, centroid, is_planar, is_valid, plane_normal
from aicad.kernel.ops import box, cylinder

BOX_ROLES = {
    "top": (0, 0, 1), "bottom": (0, 0, -1),
    "front": (0, -1, 0), "back": (0, 1, 0),
    "left": (-1, 0, 0), "right": (1, 0, 0),
}


@pytest.mark.parametrize("role,normal", BOX_ROLES.items())
def test_box_roles_follow_outward_normals(role, normal):
    b = box("base", 10, 20, 30, at=(1, 2, 3))
    face = b.ref("base", role).one().face
    assert plane_normal(face) == pytest.approx(normal)


def test_box_is_valid_with_six_tagged_faces():
    b = box("base", 10, 20, 30)
    assert is_valid(b.shape)
    assert len(b.table.all_tags()) == 6


def test_cylinder_roles():
    c = cylinder("hole", r=2, h=10, at=(5, 5, 0))
    side = c.ref("hole", "side").one().face
    top = c.ref("hole", "top").one().face
    bottom = c.ref("hole", "bottom").one().face
    assert not is_planar(side)
    assert centroid(top)[2] == pytest.approx(10)
    assert centroid(bottom)[2] == pytest.approx(0)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert area(side) == pytest.approx(2 * 3.141592653589793 * 2 * 10, rel=1e-6)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/kernel/test_primitives.py -v`
Expected: collection error, `ModuleNotFoundError: No module named 'aicad.kernel.faces'`

- [ ] **Step 3: Implement `src/aicad/kernel/faces.py`**

```python
"""Face identity and geometry queries over OpenCascade shapes."""
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shape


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


def edges_of_keys(keys) -> list[TopoDS_Edge]:
    seen, out = set(), []
    for key in keys:
        for edge in edges_of(key.face):
            if hash(edge) not in seen:
                seen.add(hash(edge))
                out.append(edge)
    return out


def _unique(shape, kind, cast):
    explorer, seen, out = TopExp_Explorer(shape, kind), set(), []
    while explorer.More():
        item = cast(explorer.Current())
        if hash(item) not in seen:
            seen.add(hash(item))
            out.append(item)
        explorer.Next()
    return out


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
```

- [ ] **Step 4: Implement `src/aicad/kernel/tagged.py`**

```python
"""A kernel shape together with its tag table."""
from dataclasses import dataclass

from OCP.TopoDS import TopoDS_Shape

from aicad.refs.faceset import FaceSet, resolve
from aicad.refs.tags import Tag, TagTable


class KernelOpError(Exception):
    def __init__(self, feature: str, message: str):
        self.feature = feature
        super().__init__(f"{feature}: {message}")


@dataclass(frozen=True)
class TaggedShape:
    shape: TopoDS_Shape
    table: TagTable

    def ref(self, feature: str, role: str) -> FaceSet:
        return resolve(self.table, Tag(feature, role))
```

- [ ] **Step 5: Implement `src/aicad/kernel/ops.py` (primitives only)**

```python
"""Tagged primitives and operations. Every op returns a new TaggedShape."""
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar
from aicad.kernel.tagged import TaggedShape
from aicad.refs.tags import Tag, TagTable

Vec = tuple[float, float, float]


def _new(shape, path: str, roles: dict) -> TaggedShape:
    faces = {FaceKey(f): frozenset() for f in faces_of(shape)}
    for role, face in roles.items():
        faces[FaceKey(face)] = frozenset({Tag(path, role)})
    return TaggedShape(shape, TagTable(faces))


def box(path: str, dx: float, dy: float, dz: float, at: Vec = (0, 0, 0)) -> TaggedShape:
    """Axis-aligned box from `at`. Roles by outward normal:
    top +Z, bottom -Z, front -Y, back +Y, left -X, right +X."""
    mb = BRepPrimAPI_MakeBox(gp_Pnt(*at), dx, dy, dz)
    shape = mb.Shape()
    # OCCT names faces differently (its "Front" is +X); map to ours explicitly.
    roles = {
        "top": mb.TopFace(), "bottom": mb.BottomFace(),
        "front": mb.LeftFace(), "back": mb.RightFace(),
        "left": mb.BackFace(), "right": mb.FrontFace(),
    }
    return _new(shape, path, roles)


def cylinder(path: str, r: float, h: float, at: Vec = (0, 0, 0), axis: Vec = (0, 0, 1)) -> TaggedShape:
    """Cylinder with its base centred on `at`. Roles: side, bottom (at `at`), top."""
    shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, h).Shape()
    roles = {}
    for face in faces_of(shape):
        if not is_planar(face):
            roles["side"] = face
        else:
            offset = sum((c - a) * n for c, a, n in zip(centroid(face), at, axis))
            roles["bottom" if abs(offset) < 1e-9 else "top"] = face
    return _new(shape, path, roles)
```

- [ ] **Step 6: Run it to verify it passes**

Run: `uv run pytest tests/kernel/test_primitives.py -v`
Expected: 8 passed

- [ ] **Step 7: Commit**

```bash
git add src/aicad/kernel tests/kernel/test_primitives.py
git commit -m "feat(kernel): FaceKey, face geometry, tagged box and cylinder"
```

---

### Task 4: History propagation and `cut` (scenarios 1, 2, 4)

**Files:**
- Create: `src/aicad/kernel/history.py`, `tests/kernel/scenarios.py`, `tests/kernel/test_scenarios.py`
- Modify: `src/aicad/kernel/ops.py` (add imports, append `cut`)

**Interfaces:**
- Consumes: Task 3 exports
- Produces:
  - `propagate(table, history, result, feature, extra=None, consumed=()) -> TagTable`. `history` is any OCCT object with `Modified()` plus either `IsDeleted()` or `IsRemoved()`.
  - `cut(target: TaggedShape, tool: TaggedShape, path: str) -> TaggedShape`. The tool's tags carry into the result.
  - In `tests/kernel/scenarios.py`:
    - `Dims(w, d, h, r, t)`
    - `run_survive_cut(d)`, `run_split(d)`, `run_delete(d)`
    - the `SCENARIOS: dict[str, Callable[[Dims], None]]` registry

- [ ] **Step 1: Write the failing scenarios** — `tests/kernel/scenarios.py`

```python
"""Milestone 0 exit scenarios. Each `run_*` builds the model for given dims and
asserts both the tag resolution and the geometry it must point at, so a
silently retargeted reference fails loudly. Shared by the fixed-size tests and
the randomized sweep."""
import math
from dataclasses import dataclass

import pytest

from aicad.kernel.faces import area, centroid, is_planar, is_valid, plane_normal
from aicad.kernel.ops import box, cut, cylinder
from aicad.refs.faceset import ReferenceCardinalityError

UP = (0, 0, 1)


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


def run_survive_cut(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = cut(base, cylinder("hole", d.r, d.h + 2, at=(d.w / 2, d.d / 2, -1)), "hole")
    assert is_valid(part.shape)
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
    assert len(part.ref("base", "top")) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'slab'"):
        part.ref("base", "top").one()
    # The cutter's bottom face is now the part's top: reversed, so outward is +Z.
    _assert_up_at(_one(part, "slab_tool", "bottom"), d.h / 2)


SCENARIOS = {
    "survive_cut": run_survive_cut,
    "split": run_split,
    "delete": run_delete,
}
```

`tests/kernel/test_scenarios.py`:
```python
import pytest

from tests.kernel.scenarios import SCENARIOS, Dims

DEFAULT = Dims(w=40, d=30, h=20, r=3, t=2)


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_default_dims(name):
    SCENARIOS[name](DEFAULT)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/kernel/test_scenarios.py -v`
Expected: collection error, `ImportError: cannot import name 'cut' from 'aicad.kernel.ops'`

- [ ] **Step 3: Implement `src/aicad/kernel/history.py`**

```python
"""Carry tags across a kernel operation using OpenCascade's modification history."""
from collections.abc import Iterable, Mapping

from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS, TopoDS_Shape

from aicad.kernel.faces import FaceKey, faces_of
from aicad.refs.tags import Tag, TagTable


def propagate(
    table: TagTable,
    history,
    result: TopoDS_Shape,
    feature: str,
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

- [ ] **Step 4: Add `cut` to `src/aicad/kernel/ops.py`**

Add these imports (keep them sorted with the existing ones):
```python
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from aicad.kernel.history import propagate
```
and change `from aicad.kernel.tagged import TaggedShape` to:
```python
from aicad.kernel.tagged import KernelOpError, TaggedShape
```

Then append:
```python
def cut(target: TaggedShape, tool: TaggedShape, path: str) -> TaggedShape:
    op = BRepAlgoAPI_Cut(target.shape, tool.shape)
    if not op.IsDone():
        raise KernelOpError(path, "boolean cut failed")
    table = propagate(target.table.union(tool.table), op, op.Shape(), path)
    return TaggedShape(op.Shape(), table)
```

- [ ] **Step 5: Run it to verify it passes**

Run: `uv run pytest -v`
Expected: 20 passed (9 refs + 8 primitives + 3 scenarios)

- [ ] **Step 6: Commit**

```bash
git add src/aicad/kernel tests/kernel
git commit -m "feat(kernel): propagate tags through history; tagged cut"
```

---

### Task 5: `fuse` with coplanar merge (scenario 3)

**Files:**
- Modify: `src/aicad/kernel/ops.py`, `tests/kernel/scenarios.py`

**Interfaces:**
- Consumes: `propagate`, `TaggedShape`, `KernelOpError`
- Produces: `fuse(a: TaggedShape, b: TaggedShape, path: str) -> TaggedShape`. It unions the shapes, then unifies coplanar faces; a merged face carries every source tag.

- [ ] **Step 1: Add the failing scenario** to `tests/kernel/scenarios.py`

Change the ops import to:
```python
from aicad.kernel.ops import box, cut, cylinder, fuse
```
Append before `SCENARIOS`:
```python
def run_merge(d: Dims):
    part = fuse(box("a", d.w, d.d, d.h), box("b", d.w, d.d, d.h, at=(d.w, 0, 0)), "join")
    assert is_valid(part.shape)
    top_a, top_b = _one(part, "a", "top"), _one(part, "b", "top")
    assert top_a.IsSame(top_b)
    _assert_up_at(top_a, d.h)
    assert area(top_a) == pytest.approx(2 * d.w * d.d)
```
Add `"merge": run_merge,` to `SCENARIOS`.

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/kernel/test_scenarios.py -v`
Expected: collection error, `ImportError: cannot import name 'fuse' from 'aicad.kernel.ops'`

- [ ] **Step 3: Implement `fuse`** in `src/aicad/kernel/ops.py`

Change the BRepAlgoAPI import to `from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse`, and add `from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain`. Then append:
```python
def fuse(a: TaggedShape, b: TaggedShape, path: str) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face."""
    op = BRepAlgoAPI_Fuse(a.shape, b.shape)
    if not op.IsDone():
        raise KernelOpError(path, "boolean fuse failed")
    table = propagate(a.table.union(b.table), op, op.Shape(), path)
    unify = ShapeUpgrade_UnifySameDomain(op.Shape(), True, True, True)
    unify.Build()
    table = propagate(table, unify.History(), unify.Shape(), path)
    return TaggedShape(unify.Shape(), table)
```

- [ ] **Step 4: Run it to verify it passes**

Run: `uv run pytest -v`
Expected: 21 passed

- [ ] **Step 5: Commit**

```bash
git add src/aicad/kernel/ops.py tests/kernel/scenarios.py
git commit -m "feat(kernel): tagged fuse with coplanar face merge"
```

---

### Task 6: `fillet` (scenario 5)

**Files:**
- Modify: `src/aicad/kernel/ops.py`, `tests/kernel/scenarios.py`

**Interfaces:**
- Consumes: `edges_of_keys` (Task 3), `propagate`
- Produces: `fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, path: str) -> TaggedShape`. The new rounded faces are tagged `Tag(path, "faces")`.

- [ ] **Step 1: Add the failing scenario** to `tests/kernel/scenarios.py`

Change the imports to:
```python
from aicad.kernel.faces import area, centroid, edges_of_keys, is_planar, is_valid, plane_normal
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse
```
Below `UP = (0, 0, 1)` add:
```python
SIDES = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}
```
Append before `SCENARIOS`:
```python
def run_fillet(d: Dims):
    base = box("base", d.w, d.d, d.h)
    edges = edges_of_keys(base.ref("base", "top"))
    part = fillet(base, edges, d.r, "round")
    assert is_valid(part.shape)
    top = _one(part, "base", "top")
    _assert_up_at(top, d.h)
    assert area(top) == pytest.approx((d.w - 2 * d.r) * (d.d - 2 * d.r), rel=1e-6)
    rounds = part.ref("round", "faces")
    assert len(rounds) == 4
    assert not any(is_planar(k.face) for k in rounds)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)
```
Add `"fillet": run_fillet,` to `SCENARIOS`.

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/kernel/test_scenarios.py -v`
Expected: collection error, `ImportError: cannot import name 'fillet' from 'aicad.kernel.ops'`

- [ ] **Step 3: Implement `fillet`** in `src/aicad/kernel/ops.py`

Add these imports:
```python
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS_Edge
```
Then append:
```python
def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, path: str) -> TaggedShape:
    """Round `edges`. New faces are tagged `<path>.faces`."""
    op = BRepFilletAPI_MakeFillet(target.shape)
    for edge in edges:
        op.Add(r, edge)
    op.Build()
    if not op.IsDone():
        raise KernelOpError(path, f"fillet r={r} failed")
    extra = {
        FaceKey(g): {Tag(path, "faces")}
        for edge in edges
        for g in op.Generated(edge)
        if g.ShapeType() == TopAbs_FACE
    }
    return TaggedShape(op.Shape(), propagate(target.table, op, op.Shape(), path, extra))
```

- [ ] **Step 4: Run it to verify it passes**

Run: `uv run pytest -v`
Expected: 22 passed

- [ ] **Step 5: Commit**

```bash
git add src/aicad/kernel/ops.py tests/kernel/scenarios.py
git commit -m "feat(kernel): tagged fillet"
```

---

### Task 7: `shell` (scenario 6)

**Files:**
- Modify: `src/aicad/kernel/ops.py`, `tests/kernel/scenarios.py`

**Interfaces:**
- Consumes: `FaceSet` (Task 2), `propagate(..., extra, consumed)`
- Produces: `shell(target: TaggedShape, openings: FaceSet, thickness: float, path: str) -> TaggedShape`, which tags:
  - inner faces as `Tag(path, f"inner.{role}")`
  - the opening ring as `Tag(path, "rim")`
  - opening tags as consumed, attributed to `path`

**Known OCCT behavior (verified):** `BRepOffsetAPI_MakeThickSolid` reports a removed opening face as *modified into the rim*, not deleted. Plain history propagation would therefore leave `base.top` pointing at the rim, which is a silent retarget. `shell` prevents this by passing the openings as `consumed`.

- [ ] **Step 1: Add the failing scenario** to `tests/kernel/scenarios.py`

Change the ops import to:
```python
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
```
Append before `SCENARIOS`:
```python
def run_shell(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = shell(base, base.ref("base", "top"), d.t, "shell")
    assert is_valid(part.shape)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        part.ref("base", "top").one()
    _assert_up_at(_one(part, "shell", "inner.bottom"), d.t)
    rim = _one(part, "shell", "rim")
    _assert_up_at(rim, d.h)
    assert area(rim) == pytest.approx(d.w * d.d - (d.w - 2 * d.t) * (d.d - 2 * d.t), rel=1e-6)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)
        inner = plane_normal(_one(part, "shell", f"inner.{role}"))
        assert inner == pytest.approx(tuple(-n for n in normal), abs=1e-9)
```
Add `"shell": run_shell,` to `SCENARIOS`.

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/kernel/test_scenarios.py -v`
Expected: collection error, `ImportError: cannot import name 'shell' from 'aicad.kernel.ops'`

- [ ] **Step 3: Implement `shell`** in `src/aicad/kernel/ops.py`

Add these imports:
```python
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.collections import List_TopoDS_Shape
from aicad.refs.faceset import FaceSet
```
Then append:
```python
def shell(target: TaggedShape, openings: FaceSet, thickness: float, path: str) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`.

    New inner faces are tagged `<path>.inner.<role>` after the outer face they
    offset from; the ring left where an opening was is tagged `<path>.rim`.
    OCCT reports an opening as *modified into* the rim, so openings are passed
    as `consumed`: their tags end here and resolve empty, attributed to `path`.
    """
    removed = List_TopoDS_Shape()
    for key in openings:
        removed.Append(key.face)
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(target.shape, removed, -thickness, 1e-3)
    op.Build()
    if not op.IsDone():
        raise KernelOpError(path, f"shell thickness={thickness} failed")
    opening_keys = set(openings)
    extra: dict[FaceKey, set[Tag]] = {}
    for key, tags in target.table.faces.items():
        if key in opening_keys:
            images, new_tags = op.Modified(key.face), {Tag(path, "rim")}
        else:
            images, new_tags = op.Generated(key.face), {Tag(path, f"inner.{t.role}") for t in tags}
        for image in images:
            if image.ShapeType() == TopAbs_FACE:
                extra.setdefault(FaceKey(image), set()).update(new_tags)
    table = propagate(target.table, op, op.Shape(), path, extra, consumed=opening_keys)
    return TaggedShape(op.Shape(), table)
```

- [ ] **Step 4: Run it to verify it passes**

Run: `uv run pytest -v`
Expected: 23 passed

- [ ] **Step 5: Commit**

```bash
git add src/aicad/kernel/ops.py tests/kernel/scenarios.py
git commit -m "feat(kernel): tagged shell with rim and inner-face tags"
```

---

### Task 8: Parameter sweep (scenario 7) and the go/no-go record

**Files:**
- Modify: `tests/kernel/test_scenarios.py`
- Create: `docs/milestone-0-results.md`

**Interfaces:**
- Consumes: `SCENARIOS`, `Dims`

- [ ] **Step 1: Add the sweep.** Replace `tests/kernel/test_scenarios.py` with:

```python
import random

import pytest

from tests.kernel.scenarios import SCENARIOS, Dims

DEFAULT = Dims(w=40, d=30, h=20, r=3, t=2)
SWEEP_SIZE = 20


def random_dims(rng: random.Random) -> Dims:
    w, d, h = (rng.uniform(8, 60) for _ in range(3))
    smallest = min(w, d, h)
    return Dims(w, d, h, r=rng.uniform(0.5, smallest / 4), t=rng.uniform(0.5, smallest / 6))


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_default_dims(name):
    SCENARIOS[name](DEFAULT)


@pytest.mark.parametrize("name", SCENARIOS)
@pytest.mark.parametrize("seed", range(SWEEP_SIZE))
def test_scenario_sweep(name, seed):
    SCENARIOS[name](random_dims(random.Random(f"{name}-{seed}")))
```

- [ ] **Step 2: Run the full suite**

Run: `uv run pytest -q`
Expected: `143 passed` (9 refs + 8 primitives + 6 default scenarios + 120 sweep cases)

- [ ] **Step 3: Mutation check: prove the scenarios can fail.** Temporarily break tracking, confirm the failures, then restore:

```bash
sed -i.bak 's/for image in images or \[key\]:/for image in [key]:/' src/aicad/kernel/history.py
uv run pytest -q -k default
mv src/aicad/kernel/history.py.bak src/aicad/kernel/history.py
uv run pytest -q
```
Expected: the mutant run reports `5 failed, 1 passed`, and the restored run reports `143 passed`. If the mutant run reports 0 failures, the scenarios are not testing history, and this is a blocker.

- [ ] **Step 4: Record the gate result** — `docs/milestone-0-results.md`

Fill in the actual numbers from Steps 2–3:
```markdown
# Milestone 0 results: reference tracking

**Date:** <run date>  **OCCT/OCP:** <`uv pip show cadquery-ocp-novtk` version>  **Verdict:** GO / NO-GO

| # | Scenario | Default dims | Sweep (20) |
|---|---|---|---|
| 1 | Survive a cut | pass/fail | n/20 |
| 2 | Split | | |
| 3 | Merge | | |
| 4 | Delete | | |
| 5 | Fillet | | |
| 6 | Shell | | |
| 7 | Parameter sweep: zero silent retargets | — | total n/120 |

**Mutation check:** history mutant → <n> failures (must be > 0).

**Geometric-matching fallback used:** none / <cases>

**OCCT behaviors worth knowing:**
- Shell reports a removed opening as *modified into the rim*; `shell()` consumes opening tags explicitly (spec §5.2 "Deleted").
- OCCT's MakeBox face names differ from ours (its Front is +X); `box()` maps them explicitly.
- Coplanar faces only merge after `ShapeUpgrade_UnifySameDomain`; `fuse()` always unifies.
```

The spec's kill criterion: if any sweep case fails because OCCT history is wrong (not a test bug), write NO-GO. List the failing cases and stop before milestone 1.

- [ ] **Step 5: Commit**

```bash
git add tests/kernel/test_scenarios.py docs/milestone-0-results.md
git commit -m "test: randomized reference-stability sweep; milestone 0 results"
```

---

## Out of scope for this plan (milestone 1, separate plan)

`Part`/params/units DSL, ports and mates, diagnostics beyond reference errors, `Holes` (which names the hole wall `wall` on top of `cylinder`'s `side`), CLI, MCP server, render, export, catalog.
