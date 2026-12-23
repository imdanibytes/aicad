"""Heat along what a design says it is joined by: the `"heat"` kind of connection, the things it passes through, and the
analysis that solves them.

    self.room = Room(temperature=24 * degC)                       # a Thing with a FlowPort("heat")
    self.food = thermal.HeatMass(holds=20_000)                    # J/K
    self.wall = thermal.Insulation(area=1.2 * m * m, thickness=40 * mm, conductivity=0.022)
    connect(self.room.air, self.wall.a)
    connect(self.wall.b, self.food.skin, self.liner.skin)

`thermal.network` finds the bodies that touch and sheds them to still air. This one is for heat whose way the model is told:
through insulation, into a liquid, to a room behind a wall. Flow ports joined together are at one temperature, and so is
everything that has one there (a part, a tank of water); between junctions heat passes through a `HeatPath`, as many
watts for each degree as it `passes` (its `conductance`, W/K). A junction whose temperature is given or stated (a room's) is held there; heat a part or a thing gives
(the `heat` facet) goes in where its flow port is. It stands ready: a design with a `HeatPath` in it needs no line in checks().
In a sim in time each junction holds what its parts and things do.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input
from aicad.core.connect import Flow, FlowPort
from aicad.core.graph import ModelError
from aicad.core.thing import Thing
from aicad.core.units import Quantity, mm
from aicad.kits.thermal.thermal_network import heat_home

HEAT = Flow("heat", across=("temperature",), through=("heat_flow",),
            help="two things at one temperature where they meet, and the heat that passes between them")


class HeatPath(Thing):
    """What heat passes through from `a` to `b`: it `passes` so many W/K, give or take the share `within` of them."""

    passes: float = 0.0
    within: float = 0.0

    def build(self):
        self.a = FlowPort("heat")
        self.b = FlowPort("heat")
        if not self.passes >= 0 or not 0 <= self.within < 1:
            raise ModelError(f"a {type(self).__name__} passes {self.passes:g} W/K, within={self.within:g} of it: passes= is 0 or more, and within= "
                             "a share from 0 to under 1 (0.2: a fifth either way)", path=self.path, code="bad-call-args",
                             source=self._source)


class Insulation(HeatPath):
    """A layer: `area` × `conductivity` (W/(m·K)) / `thickness`."""

    area: Quantity = 1.0 * mm * mm
    thickness: Quantity = 1.0 * mm
    conductivity: float = 0.03

    def build(self):
        super().build()
        if not self.area.value > 0 or not self.thickness.value > 0 or not self.conductivity > 0:
            raise ModelError("an Insulation has an area=, a thickness= and a conductivity= over 0", code="bad-call-args",
                             source=self._source)
        object.__setattr__(self, "passes", self.conductivity * self.area.value / self.thickness.value * 1e-3)


class HeatMass(Thing):
    """Something that warms as one, with no shape in the model: it `holds` so many J/K, and is joined at its `skin`."""

    holds: float = 0.0

    def build(self):
        self.skin = FlowPort("heat")


@dataclass(frozen=True)
class HeatNode:
    """A junction: the `keys` at its temperature (parts, things, flow ports) and what they hold together, J/K (None: `unknown`,
    the part whose material does not say)."""

    keys: tuple
    holds: float | None
    unknown: str = ""


@dataclass(frozen=True)
class HeatLink:
    """A `HeatPath`, `path` (its key), from node `a` to node `b`, by its flow ports' keys."""

    path: object
    a: int
    b: int
    ends: tuple


@dataclass(frozen=True)
class DeclaredConductance:
    """`conductance`'s fallback: each `HeatPath`'s own."""

    name: ClassVar[str] = "thermal.declared_conductance"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("conductance",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("heat_conductances",)

    def solve(self, view) -> dict:
        got = view.attribute("heat_conductances")
        return {"conductance": FacetValue({k: g for k, ((g, _), _) in got.items()}, self.name,
                                          {k: said for k, (_, said) in got.items()},
                                          bands={k: (g * (1 - w), g * (1 + w)) for k, ((g, w), _) in got.items() if w})}


@dataclass(frozen=True)
class HeatPaths:
    """The module's analysis: G·T = q over the junctions, settled or a step of time (backward Euler)."""

    source: str | None = None
    name: ClassVar[str] = "thermal.paths"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("heat", "conductance")
    writes: ClassVar[tuple] = ("temperature", "heat_flow")
    takes: ClassVar[tuple] = ("temperature",)
    remembers: ClassVar[tuple] = ("temperature",)
    rises: ClassVar[tuple] = ("heat", "temperature")
    views: ClassVar[tuple] = ("heat_nodes", "heat_links")

    def solve(self, view) -> dict:
        nodes = [n for n, _ in view.attribute("heat_nodes").values()]
        links = [link for link, _ in view.attribute("heat_links").values()]
        heat, through, given = view.read("heat"), view.read("conductance").values, view.given("temperature")
        n = len(nodes)
        g, q, held = np.zeros((n, n)), self._sources(nodes, heat), {}
        for i, node in enumerate(nodes):
            for k in node.keys:
                if k in given:
                    if abs(held.get(i, given[k]) - given[k]) > 1e-9:
                        raise AnalysisError(f"{k} is given {given[k]:g}°C and what it is joined to {held[i]:g}°C",
                                            path=k.path, code="bad-sim")
                    held[i] = given[k]
        for link in links:
            c = through[link.path]
            for i, j in ((link.a, link.b), (link.b, link.a)):
                g[i, i] += c
                g[i, j] -= c
        if view.now is not None:
            before = view.now.before["temperature"].values
            for i, node in enumerate(nodes):
                if i in held:
                    continue
                if node.holds is None:
                    raise AnalysisError(f"{self.name}: how fast {node.unknown} warms is not known: its material gives no "
                                        f"specific_heat or no density (project.toml, [materials.NAME])", path=node.unknown,
                                        code="missing-input")
                g[i, i] += node.holds / view.now.lasting
                q[i] += node.holds / view.now.lasting * before[node.keys[0]]
        self._determined(g, held, nodes)
        for i, t in held.items():
            g[i, :], g[i, i], q[i] = 0.0, 1.0, t
        t = np.linalg.solve(g, q)
        values = {k: float(t[i]) for i, node in enumerate(nodes) for k in node.keys if k not in given}
        passing = {}
        for link in links:
            w = through[link.path] * float(t[link.a] - t[link.b])
            passing |= {link.ends[0]: w, link.ends[1]: -w}
        said = Input("heat paths", f"{len(nodes)} junctions, {len(links)} paths", "declared", "connect() (aicad help thermal)")
        return {"temperature": FacetValue(values, self.name, assumed=(said,)), "heat_flow": FacetValue(passing, self.name)}

    def _sources(self, nodes: list, heat) -> np.ndarray:
        """Each junction's heat, W. A heat known and over 0, or not known, that reaches no junction is refused: the
        temperatures would be solved without it."""
        homes = {k: i for i, node in enumerate(nodes) for k in node.keys}
        q = np.zeros(len(nodes))
        for k in (*heat.values, *heat.missing):
            home = heat_home(k, homes)
            if k in heat.missing:
                raise AnalysisError(f"{self.name}: {heat.missing[k]}", path=k.path, code="missing-input")
            if home is not None:
                q[homes[home]] += heat.values[k]
            elif heat.values[k] > 0:
                raise AnalysisError(f"{self.name}: the {heat.values[k]:g}W of {k} reach no junction: give it a "
                                    f"FlowPort(\"heat\") and connect it to what it warms", path=k.path, source=self.source,
                                    code="missing-input")
        return q

    def _determined(self, g, held: dict, nodes: list) -> None:
        """Refuse a junction with no way to one whose temperature is known: it warms for ever, or could be at any."""
        reached = {i for i in range(len(nodes)) if i in held or g[i].sum() > 1e-12 * max(g[i, i], 1e-30)}
        todo = list(reached)
        while todo:
            i = todo.pop()
            for j in np.nonzero(g[:, i])[0]:
                if int(j) not in reached:
                    reached.add(int(j))
                    todo.append(int(j))
        lost = next((n for i, n in enumerate(nodes) if i not in reached), None)
        if lost is not None:
            raise AnalysisError(f"{self.name}: nothing {lost.keys[0]} is joined to has a temperature given: connect it, through a "
                                f"HeatPath, to a room (temperature = 21 * degC)", path=lost.keys[0].path, source=self.source,
                                code="missing-input")
