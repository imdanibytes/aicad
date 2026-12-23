"""Meshes and fields: a result that varies over a body, as arrays. One form for every solver (solid stress, heat, flow),
a facet's value where its shape is `FIELD`:

- `FieldMesh`: its `points` (n x 3, mm, float64), its `cells` by type (`{"tet10": (m, 10) ints}`), and its `patches`: name
  -> the faces of the mesh on one face of the model, keyed by that face's own reference (`"arm.b.left"`), never by a
  face number, so a load stays where it was put after an edit. Two bodies share no point: a joint's two sides keep
  their own values. `digest` stands for all of it.
- `Field`: one array over one mesh's points, cells or patch's faces, a number, a vector or a tensor each, with its
  unit. It names its mesh by digest.
- `Reading`: one number taken from a field, with where it was read, its band and whether the mesh resolves it: a peak
  at a sharp inside corner grows as the mesh is refined, so it is no value.

Both are immutable, and are stored and compared by their bytes. Pure Python and numpy: never imports OCP or
`aicad.kernel`."""
import functools
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

import numpy as np

from aicad.analysis.facets import AnalysisError, Shape

CELLS = {"tri3": 3, "tri6": 6, "quad4": 4, "tet4": 4, "tet10": 10, "hex8": 8, "hex20": 20, "wedge6": 6, "pyramid5": 5,
         "line2": 2}  # each cell type's points; another solver's own polyhedra are a kit's to split into these


GROUPS = ("cells", "patches", "bodies")


def _frozen(a, dtype) -> np.ndarray:
    out = np.ascontiguousarray(a, dtype=dtype)
    if out is a or out.base is not None:
        out = out.copy()
    out.flags.writeable = False
    return out


def _digest(*arrays, words=()) -> str:
    h = hashlib.sha256("\0".join(words).encode())
    for a in arrays:
        h.update(f"{a.dtype.str}{a.shape}".encode())
        h.update(a.data)
    return h.hexdigest()


@dataclass(frozen=True, eq=False)
class FieldMesh:
    """The module docstring's. `patches`: name -> an (k, corners) int array of the mesh's faces there."""

    points: np.ndarray
    cells: Mapping
    patches: Mapping = field(default_factory=dict)
    bodies: Mapping = field(default_factory=dict)

    def __post_init__(self):
        points = _frozen(self.points, np.float64)
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise AnalysisError("a mesh's points are an n x 3 array of finite mm")
        cells = {k: _frozen(v, np.int64) for k, v in sorted(self.cells.items())}
        patches = {k: _frozen(v, np.int64) for k, v in sorted(self.patches.items())}
        for k, v in cells.items():
            if k not in CELLS or v.ndim != 2 or v.shape[1] != CELLS[k]:
                raise AnalysisError(f"a mesh's {k!r} cells are an array of m x its points ({', '.join(CELLS)})")
        for what, v in (*cells.items(), *patches.items()):
            if v.size and (v.min() < 0 or v.max() >= len(points)):
                raise AnalysisError(f"a mesh's {what!r} names a point it does not have")
        bodies = {k: _frozen(v, np.int64) for k, v in sorted(self.bodies.items())}
        count = sum(len(v) for v in cells.values())
        if bodies and not np.array_equal(np.sort(np.concatenate([v.ravel() for v in bodies.values()])),
                                         np.arange(count)):
            raise AnalysisError(f"a mesh's bodies share out its {count} cells, each to one body")
        for name, value in (("points", points), ("cells", MappingProxyType(cells)),
                            ("patches", MappingProxyType(patches)), ("bodies", MappingProxyType(bodies))):
            object.__setattr__(self, name, value)

    @functools.cached_property
    def digest(self) -> str:
        return _digest(self.points, *self.cells.values(), *self.patches.values(), *self.bodies.values(),
                       words=("mesh", *self.cells, "|", *self.patches, "|", *self.bodies))

    def size(self, on: str) -> int:
        """How many values a field `on` it has: "points", "cells" or a patch's name."""
        if on == "points":
            return len(self.points)
        if on == "cells":
            return sum(len(v) for v in self.cells.values())
        if on not in self.patches:
            raise AnalysisError(f"no patch {on!r} on this mesh ({', '.join(self.patches) or 'it has none'})")
        return len(self.patches[on])


@dataclass(frozen=True, eq=False)
class Field:
    """`values`: one row for each of `mesh`'s points, cells (in `FieldMesh.cells`' order) or a patch's faces (`on`): a number
    (n,), a vector (n, 3) or a symmetric tensor (n, 6: xx, yy, zz, xy, yz, zx), in `unit`."""

    mesh: FieldMesh
    values: np.ndarray
    unit: str
    on: str = "points"

    def __post_init__(self):
        values = _frozen(self.values, np.float64)
        n = self.mesh.size(self.on)
        if values.shape not in ((n,), (n, 3), (n, 6)):
            raise AnalysisError(f"a field on {n} {self.on} has {n} numbers, vectors (x 3) or tensors (x 6), got an "
                                f"array of {values.shape}")
        if not np.isfinite(values).all():
            raise AnalysisError(f"a field on {self.on} has a value that is not finite")
        object.__setattr__(self, "values", values)

    @functools.cached_property
    def digest(self) -> str:
        return _digest(self.values, words=("field", self.mesh.digest, self.unit, self.on))

    def __eq__(self, other) -> bool:
        return isinstance(other, Field) and self.digest == other.digest

    def __hash__(self) -> int:
        return hash(self.digest)


@dataclass(frozen=True)
class Reading:
    """One number read from a field: `value` in `unit` at `at` (mm), from `band` low to high; `resolved` False where
    refining the mesh does not settle it, `why` then saying so. A check never passes or fails on an unresolved one."""

    value: float
    unit: str
    at: tuple
    band: tuple | None = None
    resolved: bool = True
    why: str = ""


class _FieldShape(Shape):
    """A facet's shape where its value is a `Field`, whose size its mesh decides."""

    def valid(self, value) -> bool:
        return isinstance(value, Field)

    def flat(self, value) -> np.ndarray:
        return value.values.ravel()

    def like(self, value, numbers) -> Field:
        return Field(value.mesh, np.reshape(numbers, value.values.shape), value.unit, value.on)

    def band_ok(self, band) -> bool:
        return False  # a field's band is its readings'

    def magnitude(self, value) -> float:
        return float(np.abs(value.values).max(initial=0.0))

    def pack(self, values: list) -> dict:
        """The fields' arrays, each mesh among them once (a stress and a displacement are on one)."""
        meshes = {v.mesh.digest: v.mesh for v in values}
        out = {"meshes": len(meshes)}
        for i, mesh in enumerate(meshes.values()):
            out[f"mesh{i}.points"] = mesh.points
            for group in GROUPS:
                named = getattr(mesh, group)
                out[f"mesh{i}.{group}"] = np.array(list(named), dtype=str)
                out |= {f"mesh{i}.{group}{j}": a for j, a in enumerate(named.values())}
        for i, v in enumerate(values):
            out |= {f"{i}.value": v.values, f"{i}.on": np.array([v.unit, v.on]),
                    f"{i}.mesh": list(meshes).index(v.mesh.digest)}
        return out

    def unpack(self, data: Mapping, count: int) -> list:
        meshes = [FieldMesh(data[f"mesh{i}.points"], *({str(k): data[f"mesh{i}.{group}{j}"] for j, k in
                                                   enumerate(data[f"mesh{i}.{group}"])} for group in GROUPS))
                  for i in range(int(data["meshes"]))]
        return [Field(meshes[int(data[f"{i}.mesh"])], data[f"{i}.value"], *map(str, data[f"{i}.on"]))
                for i in range(count)]

    def cell(self, value, band) -> str:
        v = value.values
        return f"field on {len(v)} {value.on}, {v.min():.4g}..{v.max():.4g}"


FIELD = _FieldShape("field")
