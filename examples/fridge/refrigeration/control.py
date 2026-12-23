"""What has no shape and still decides how the fridge behaves: the plug, the thermostat's rule, and the door."""
from dataclasses import dataclass
from typing import ClassVar

from aicad import Thing, degC
from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.core.part import Part
from aicad.core.thing import things_of
from aicad.kits import thermal


class Plug(Thing):
    """Where the power comes in; `works_from` V."""

    works_from = 190.0


class Thermostat(Thing):
    """It switches the compressor it `runs`: on when what it `feels` is over `on_above`, off when it is under `off_below`, as it was between them."""

    runs: object = None
    feels: object = None
    plug: object = None
    on_above = 5 * degC
    off_below = 3 * degC


class Door(thermal.HeatPath):
    """The opening from the room to the inside: shut, its seal `passes` some W/K; wide open, `open_passes`."""

    passes = 0.1
    open_passes = 12.0


def _key(node) -> EntityKey:
    return PartKey(node.path) if isinstance(node, Part) else EntityKey("thing", node.path)


def _all(kind):
    def view(sub) -> tuple:
        return {_key(t): (t, "") for t in things_of(sub.top) if isinstance(t, kind)}, {}
    return view


plugs, thermostats, doors = _all(Plug), _all(Thermostat), _all(Door)


@dataclass(frozen=True)
class Unplugged:
    """`mains`' fallback: 0 V, a design at rest."""

    name: ClassVar[str] = "refrigeration.unplugged"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("mains",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("plugs",)

    def solve(self, view) -> dict:
        return {"mains": FacetValue(dict.fromkeys(view.attribute("plugs"), 0.0), self.name)}


@dataclass(frozen=True)
class Shut:
    """`openness`' fallback: every door shut."""

    name: ClassVar[str] = "refrigeration.shut"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("openness",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("doors",)

    def solve(self, view) -> dict:
        return {"openness": FacetValue(dict.fromkeys(view.attribute("doors"), 0.0), self.name)}


@dataclass(frozen=True)
class DoorOpen:
    """`conductance` of a door: its seal's, and its opening's as far as it is open."""

    source: str | None = None
    name: ClassVar[str] = "refrigeration.door"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("openness",)
    writes: ClassVar[tuple] = ("conductance",)
    views: ClassVar[tuple] = ("doors",)

    def solve(self, view) -> dict:
        opened = view.read("openness").values
        doors = {k: d for k, (d, _) in view.attribute("doors").items()}
        got = {k: d.passes + opened[k] * (d.open_passes - d.passes) for k, d in doors.items()}
        return {"conductance": FacetValue(got, self.name, bands={k: (g * (1 - doors[k].within), g * (1 + doors[k].within))
                                                                 for k, g in got.items() if doors[k].within})}


@dataclass(frozen=True)
class ThermostatRule:
    """`running` of each thermostat, by its rule."""

    source: str | None = None
    name: ClassVar[str] = "refrigeration.thermostat"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("mains", Coupled("temperature", why="what it switches cools what it feels"))
    writes: ClassVar[tuple] = ("running",)
    remembers: ClassVar[tuple] = ("running",)
    switches: ClassVar[tuple] = ("running",)
    views: ClassVar[tuple] = ("thermostats",)

    def solve(self, view) -> dict:
        mains, warmth, out = view.read("mains").values, view.read("temperature").values, {}
        for key, (rule, _) in view.attribute("thermostats").items():
            was = 0.0 if view.now is None else view.now.before["running"].values[key]
            felt = warmth.get(_key(rule.feels), rule.on_above)
            on = 1.0 if felt > rule.on_above else 0.0 if felt < rule.off_below else was
            out[key] = on if mains[_key(rule.plug)] >= rule.plug.works_from else 0.0
        return {"running": FacetValue(out, self.name)}


def thermostat_plugin(sub) -> ThermostatRule | None:
    return ThermostatRule() if thermostats(sub)[0] else None


def door_plugin(sub) -> DoorOpen | None:
    return DoorOpen() if doors(sub)[0] else None
