"""A flow problem, declared: a `FlowCase` is a mesh of the fluid, the `Fluid` in it, and what happens at each patch of its
boundary (`Inlet`, `Outlet`, `WallSide`, `Mirror`, `FlatSide`). It says nothing of how it is solved; `aicad.kits.flow.foam_run`
hands it to a solver, a separate program, and gives back a `FlowResult`.

Lengths are mm, as everywhere in aicad; velocities m/s, pressures Pa, temperatures °C, heat flux W/m², traction N/mm²
(MPa: what a stress solver takes). Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import Field, FieldMesh
from aicad.kits.flow.mesh_geometry import cell_shapes, total


@dataclass(frozen=True)
class Fluid:
    """A fluid of constant properties: `density` kg/m³, `viscosity` Pa·s, `conductivity` W/(m·K), `heat_capacity`
    J/(kg·K), `expansion` 1/K about `reference` °C (its buoyancy, Boussinesq's)."""

    density: float
    viscosity: float
    conductivity: float = 0.0
    heat_capacity: float = 0.0
    expansion: float = 0.0
    reference: float = 20.0
    name: str = ""

    @property
    def kinematic(self) -> float:
        """Its kinematic viscosity, m²/s."""
        return self.viscosity / self.density

    @property
    def prandtl(self) -> float:
        return self.viscosity * self.heat_capacity / self.conductivity


def _held(value):
    """A boundary's value: a number or a vector as floats, or an array of one per face, read-only."""
    if value is None:
        return None
    a = np.array(value, float)
    a.setflags(write=False)
    return float(a) if a.ndim == 0 else a


class _Boundary:
    temperature = flux = None  # nothing is said of either, unless a boundary has it as a field

    def __post_init__(self):
        for f in dataclasses.fields(self):
            object.__setattr__(self, f.name, _held(getattr(self, f.name)))


@dataclass(frozen=True, eq=False)
class Inlet(_Boundary):
    """Flow comes in at `velocity` m/s, a vector or one per face, at `temperature` °C; `intensity` its turbulence and
    `scale` (mm) that turbulence's length, read only by a turbulent case."""

    velocity: object
    temperature: object = None
    intensity: float = 0.05
    scale: float = 1.0


@dataclass(frozen=True, eq=False)
class Outlet(_Boundary):
    """Flow goes out against `pressure` Pa."""

    pressure: float = 0.0


@dataclass(frozen=True, eq=False)
class WallSide(_Boundary):
    """The fluid sticks to it, at `velocity` m/s (None: still). Heat: held at `temperature` °C, or fed `flux` W/m² into
    the fluid, or neither (insulated); each a number or one per face."""

    velocity: object = None
    temperature: object = None
    flux: object = None


@dataclass(frozen=True, eq=False)
class Mirror(_Boundary):
    """A plane of symmetry: no flow through it, no drag on it."""


@dataclass(frozen=True, eq=False)
class FlatSide(_Boundary):
    """The front and back of a mesh one cell thick: a two-dimensional flow."""


@dataclass(frozen=True)
class Clock:
    """A flow that changes with time: `end` and the largest `step` in s, results kept every `every` s; the step is cut
    so that no cell is crossed in more than `courant` of one."""

    end: float
    step: float
    every: float
    courant: float = 0.8


@dataclass(frozen=True, eq=False)
class FlowCase:
    """One flow problem. `clock` None asks for the settled flow. `turbulent` False solves it as laminar, which is only
    right where it is. `gravity` m/s². `start` (a `FlowResult` on a mesh of the same cells) is where the solve begins: it
    changes how long a settled solve takes and never its answer beyond `tolerance`, so it is not part of `digest`; a
    `clock`ed case starts from it, so there it is. `steady` (a share) also takes a settled flow once the force on each
    wall and the heat from it have a mean, over many looks, that no longer drifts by more than that share, and gives
    that mean: a turbulent flow round a blunt part goes on trembling in its wake long after what it does to the part is decided.
    None: only `tolerance` counts. `heeds`: the direction whose push must have stood still (None: all three): the lift of a
    blunt body wanders several times as far as its drag, and is given with how far (`FlowResult.wobbles`)."""

    mesh: FieldMesh
    fluid: Fluid
    boundaries: Mapping
    turbulent: bool = False
    gravity: tuple = (0.0, 0.0, 0.0)
    clock: Clock | None = None
    tolerance: float = 1e-6
    steady: float | None = None
    heeds: tuple | None = None
    start: "FlowResult | None" = None

    def __post_init__(self):
        object.__setattr__(self, "boundaries", dict(self.boundaries))
        missing = sorted(set(self.mesh.patches) ^ set(self.boundaries))
        if missing:
            raise AnalysisError(f"a flow case says what happens at each patch of its mesh, no more and no less: check "
                                f"{', '.join(missing)}")
        if self.thermal and not (self.fluid.conductivity > 0 and self.fluid.heat_capacity > 0):
            raise AnalysisError(f"a boundary gives a temperature or a heat flux: the fluid {self.fluid.name!r} needs its "
                                f"conductivity and heat_capacity")

    @property
    def thermal(self) -> bool:
        """Whether any boundary says a temperature or a flux."""
        return any(not (b.temperature is None and b.flux is None) for b in self.boundaries.values())

    @property
    def buoyant(self) -> bool:
        """Whether the fluid's own heat moves it. Where not, the heat is carried by a flow it does not change."""
        return self.thermal and any(self.gravity) and self.fluid.expansion != 0

    @property
    def digest(self) -> str:
        h = hashlib.sha256(self.mesh.digest.encode())
        for x in (self.fluid, self.turbulent, tuple(self.gravity), self.clock, self.tolerance, self.steady, self.heeds,
                  None if self.clock is None or self.start is None else self.start.digest):
            h.update(f"\0{x!r}".encode())
        for name in sorted(self.boundaries):
            b = self.boundaries[name]
            h.update(f"\0{name}\0{type(b).__name__}".encode())
            for f in dataclasses.fields(b):
                v = getattr(b, f.name)
                h.update(f"\0{f.name}".encode())
                h.update(v.tobytes() if isinstance(v, np.ndarray) else repr(v).encode())
        return h.hexdigest()


@dataclass(frozen=True, eq=False)
class FlowResult:
    """A solved `FlowCase`: `velocity` m/s and `pressure` Pa (gauge, less gravity's own ρgh in a buoyant case) in each cell,
    `temperature` °C or None, and at each patch its `traction` on the wall (N/mm², pressure and shear), its heat
    `flux` into the fluid (W/m²) and its `surface_temperature` °C. `time` s (None: settled). `solver` names the program
    and its version, `iterations` how many it took, `residual` its last largest one."""

    velocity: Field
    pressure: Field
    temperature: Field | None
    traction: Mapping
    flux: Mapping
    surface_temperature: Mapping
    through: Mapping  # patch -> m³/s out of the fluid through each face
    extra: Mapping  # the turbulence model's own cell values, for a start
    solver: str
    iterations: int
    residual: float
    time: float | None = None
    trembles: float = 0.0  # the share its forces and heats still moved by when it was taken as settled
    wobbles: Mapping = dataclasses.field(default_factory=dict)  # wall -> how far each way its mean force still moved then, N

    @property
    def digest(self) -> str:
        h = hashlib.sha256(self.velocity.digest.encode())
        h.update(self.pressure.digest.encode())
        h.update(b"" if self.temperature is None else self.temperature.digest.encode())
        return h.hexdigest()

    def force(self, *patches) -> np.ndarray:
        """The force on the walls `patches`, N."""
        return sum((total(self.traction[p]) for p in patches), np.zeros(3))

    def heat(self, *patches) -> float:
        """The heat the fluid takes from `patches`, W."""
        return float(sum(total(self.flux[p]) for p in patches)) * 1e-6

    def onto(self, mesh: FieldMesh) -> "FlowResult":
        """This flow's cell values carried to `mesh` (each cell's from the four nearest, by distance): where a solve on
        a finer mesh of the same space begins. It is a guess, not a result: it has nothing on any patch."""
        far, near = cKDTree(cell_shapes(self.velocity.mesh)[1]).query(cell_shapes(mesh)[1], k=4)
        w = 1 / np.maximum(far, 1e-9)
        w /= w.sum(axis=1, keepdims=True)

        def carried(v):
            return np.einsum("ij,ij...->i...", w, v[near])

        def field_(f):
            return None if f is None else Field(mesh, carried(f.values), f.unit, "cells")
        return dataclasses.replace(self, velocity=field_(self.velocity), pressure=field_(self.pressure),
                                   temperature=field_(self.temperature), traction={}, flux={}, surface_temperature={},
                                   through={}, extra={n: carried(v) for n, v in self.extra.items()})
