"""The flow kit's three solves, each a plugin of its own (`aicad.kits.flow`): the air past the parts it wets
(`FlowPast`), the heat inside a part (`HeatInside`), and how a part bends (`Bends`). None knows of the others: each reads
and writes facets by name, and the core settles whatever loop they make.

What passes between them passes on the part's own points, as totals: `load` (N) and `heat_in` (W) at each point.
A pressure or a film value would have to be read at points that the air's mesh does not have. The heat is that at the
temperatures `heat_at`, falling by `film` as the part warms: once the loop agrees, `film` plays no part in the answer.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

import numpy as np

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import Field, FieldMesh
from aicad.analysis.mesh_geometry import face_vectors, moved
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.kits.flow.case import FlowCase, FlowResult, Fluid, Inlet, Outlet, WallSide
from aicad.kits.flow.conduct import Solid
from aicad.kits.flow.foam_run import solve, version
from aicad.kits.flow.transfer import Attachment, MeshFollower
from aicad.analysis import elements as el
from aicad.kits.solid import solid_statics

STEADY = 0.01  # the share a trembling flow's mean may still drift by
STEPS = 6000
GUIDE = 2.0  # times the air's own mean film: a guide that is too stiff only slows the loop, one too soft shakes it
AIR = ("air_velocity", "air_pressure", "air_temperature", "air_eddies")  # the air's own facets, on the assembly


@dataclass(frozen=True)
class Grid:
    """How finely the air is meshed: `size` mm at most away from the parts, `at_parts` on the ones it bends or warms,
    and `layers` wedges along every wall, the first `first` mm thick."""

    size: float
    at_parts: float
    first: float
    layers: int = 6

    def finer(self, by: float) -> "Grid":
        """The same grid with every length divided by `by`, its layers as thick together."""
        return Grid(self.size / by, self.at_parts / by, self.first / by, round(self.layers * by ** 0.7))


@dataclass(frozen=True, eq=False)
class MeshedPart:
    """A part as the solves see it: its solid mesh `el`, the same as a `FieldMesh` whose surface is the patch `skin`, and
    the points of it `held` where the air does not reach."""

    el: el.TetMesh
    mesh: FieldMesh
    held: np.ndarray


@dataclass(frozen=True, eq=False)
class Wet:
    """How the air's mesh meets a part, whose own mesh is `body`: the air's points on it (`nodes`) and its faces there,
    each attached to the part, whose own axes `turn` (3, 3) puts in the world: a field on the part is in its own."""

    body: FieldMesh
    nodes: np.ndarray
    points: Attachment
    faces: Attachment
    turn: np.ndarray


@dataclass(frozen=True, eq=False)
class FluidSpace:
    """The air's `mesh` as drawn, and how it meets each part (`wet`: `PartKey` -> `Wet`), whose patch bears its name."""

    mesh: FieldMesh
    wet: dict
    names: dict


@dataclass(frozen=True)
class FlowPast:
    """Air (or any `fluid`) in at `speed` m/s along `way` and `warm` °C at the patch `inlet`, out at `outlet`, past the
    parts of the view `space`; every other wall at `walls` °C (None: insulated)."""

    space: str
    scope: PartKey
    fluid: Fluid
    inlet: str
    outlet: str
    speed: float
    way: tuple
    warm: float
    walls: float | None
    turbulent: bool
    cores: int = field(default=1, compare=False)
    program: str = field(default_factory=lambda: version())
    source: str | None = field(default=None, compare=False)
    name = "flow.past"
    version = 1
    reads = (Coupled("movement", why="a part that bends turns the flow round it"),
             Coupled("temperature_inside", why="a part that warms takes less heat from the flow"))
    writes = ("load", "heat_in", "heat_at", "film", *AIR)

    @property
    def views(self) -> tuple:
        return (self.space,)

    def _before(self, last) -> FlowResult | None:
        if last is None:
            return None
        v, p, t, e = (last[f].values.get(self.scope) for f in AIR)
        k, omega, nut = e.values.T
        return FlowResult(v, p, t, {}, {}, {}, {}, {"k": k, "omega": omega, "nut": nut,
                                              "alphat": nut * self.fluid.density / 0.85}, "", 0, 0.0)

    def solve(self, view):
        space = view.attribute(self.space)[self.scope][0]
        mesh, move, skins = space.mesh, view["movement"].values, view["temperature_inside"].values
        moves = np.zeros_like(mesh.points)
        for k, wet in space.wet.items():
            if k in move:
                moves[wet.nodes] = wet.points.out(move[k].values) @ wet.turn.T
        now = moved(mesh, MeshFollower(mesh, flat=(self.inlet, self.outlet)).follow(moves))
        first = self.warm if self.walls is None else self.walls + 0.9 * (self.warm - self.walls)
        at = {k: skins[k] if k in skins else Field(wet.body, np.full(len(wet.body.points), first), "°C")
              for k, wet in space.wet.items()}
        skin = {k: wet.faces.out(at[k].values) for k, wet in space.wet.items()}
        walls = {n: WallSide(temperature=self.walls) for n in now.patches}
        case = FlowCase(now, self.fluid, {
            **walls, **{space.names[k]: WallSide(temperature=t) for k, t in skin.items()},
            self.inlet: Inlet(velocity=tuple(self.speed * x for x in self.way), temperature=self.warm),
            self.outlet: Outlet()}, turbulent=self.turbulent, tolerance=1e-5, steady=STEADY,
            start=self._before(view.last))
        flow = solve(case, steps=STEPS, cores=self.cores)
        out = {f: {} for f in ("load", "heat_in")}
        out |= {"heat_at": at, "film": {}}
        for k, wet in space.wet.items():
            name = space.names[k]
            area = np.linalg.norm(face_vectors(now, name), axis=1)
            warmed = -flow.flux[name].values * area * 1e-6
            out["load"][k] = Field(wet.body, wet.faces.back(flow.traction[name].values * area[:, None]) @ wet.turn, "N")
            out["heat_in"][k] = Field(wet.body, wet.faces.back(warmed), "W")
            out["film"][k] = self._film(view, k, warmed, area, skin[k])
        eddies = np.column_stack([flow.extra.get(n, np.zeros(now.size("cells"))) for n in ("k", "omega", "nut")])
        air = {"air_velocity": flow.velocity, "air_pressure": flow.pressure, "air_temperature": flow.temperature,
               "air_eddies": Field(now, eddies, "SI", "cells")}
        return {**{f: FacetValue(v, self.name) for f, v in out.items()},
                **{f: FacetValue({self.scope: v}, self.name) for f, v in air.items()}}

    def _film(self, view, k, warmed, area, skin) -> float:
        """The guide's film, W/(m²K), one for the part and kept through a loop: a map that changes as it is learnt
        teaches the loop nothing."""
        if view.last is not None and k in view.last["film"].values:
            return view.last["film"].values[k]
        cooler = np.maximum(np.abs(self.warm - skin), 1.0)
        return float(GUIDE * np.abs(warmed).sum() / (cooler * area * 1e-6).sum())


@dataclass(frozen=True)
class AsDrawn:
    """The fallback of a facet nothing here solves: no part has a value, so a reader takes it as drawn."""

    source = None
    version = 1
    reads = ()
    views = ()

    def solve(self, view):
        return {f: FacetValue({}, self.name) for f in self.writes}


class Rigid(AsDrawn):
    name = "flow.rigid"
    writes = ("movement",)


class Unwarmed(AsDrawn):
    name = "flow.unwarmed"
    writes = ("temperature_inside",)


@dataclass(frozen=True)
class HeatInside:
    """The temperature through each of `parts` (the view `bodies`), `held` °C where the flow does not reach it."""

    bodies: str
    parts: tuple
    conductivity: float
    capacity: float | None  # J/(m³K); None: its material does not say, and only the settled state can be solved
    held: float
    source: str | None = field(default=None, compare=False)
    name = "flow.heat_inside"
    version = 1
    reads = ("heat_in", "heat_at", "film")
    writes = ("temperature_inside",)
    remembers = ("temperature_inside",)

    @property
    def views(self) -> tuple:
        return (self.bodies,)

    def solve(self, view):
        out = {}
        for k in self.parts:
            body = view.attribute(self.bodies)[k][0]
            n = len(body.el.tets)
            if view.now is not None and self.capacity is None:
                raise AnalysisError(f"{k.path}: how fast it warms needs its material's specific_heat", path=k.path,
                                    code="missing-input")
            heat = Solid(body.el, np.full(n, self.conductivity), np.full(n, self.capacity or 0.0))
            film = np.full(len(body.el.tris), view["film"].values[k])
            how = {} if view.now is None else {"before": view.now.before["temperature_inside"].values[k].values,
                                               "step": view.now.lasting}
            out[k] = Field(body.mesh, heat.temperature(
                heat=view["heat_in"].values[k].values, film=film, at=view["heat_at"].values[k].values,
                held={int(i): self.held for i in body.held}, **how), "°C")
        return {"temperature_inside": FacetValue(out, self.name)}


def softened(curve: tuple, temperature: np.ndarray) -> np.ndarray:
    """The modulus (MPa) at each `temperature` °C, on straight lines between the points of `curve` ((°C, MPa), ...): held
    at its ends' values outside them."""
    return np.interp(temperature, *np.array(curve, float).T)


@dataclass(frozen=True)
class Bends:
    """How each of `parts` (the view `bodies`) bends under `load`, its foot held, as stiff at each place as `modulus`
    ((°C, MPa), ...) says at its `temperature_inside` there, and grown by `expansion` 1/K from `drawn` °C. Small
    movements: a part that bends by more than about a tenth of its length needs a solve that follows it."""

    bodies: str
    parts: tuple
    modulus: tuple
    poisson: float
    expansion: float
    drawn: float
    source: str | None = field(default=None, compare=False)
    name = "flow.bends"
    version = 1
    reads = ("load", "temperature_inside")
    writes = ("movement",)

    @property
    def views(self) -> tuple:
        return (self.bodies,)

    def solve(self, view):
        moves = {}
        for k in self.parts:
            body = view.attribute(self.bodies)[k][0]
            mesh, warmed = body.el, view["temperature_inside"].values.get(k)
            warm = np.full(len(mesh.points), self.drawn) if warmed is None else warmed.values
            each = solid_statics.at_gauss(mesh, warm)
            stiff = softened(self.modulus, each.mean(axis=1))[:, None, None] * el.isotropic(1.0, self.poisson)[None]
            held = np.zeros((len(mesh.points), 3), bool)
            held[body.held] = True
            model = solid_statics.SolidModel(mesh, stiff, np.zeros(len(mesh.tets)), held)
            grown = solid_statics.thermal_strain(np.full(len(mesh.tets), self.expansion), each - self.drawn)
            state = model.settle(np.array(view["load"].values[k].values), grown)
            moves[k] = Field(body.mesh, state.u, "mm")
        return {"movement": FacetValue(moves, self.name)}
