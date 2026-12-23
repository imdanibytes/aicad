"""A thermostat as a kit's own plugin, in time, on the redesign branch: 100 W into 1000 J/K with 2 W/K to a 20 C room, on under
38 C, off over 42 C. By hand it is on 66.8 s and off 100.3 s, and never over 42 C.

    python stress/thermostat.py          # in the redesign's environment"""
import sys
import time
from dataclasses import dataclass
from typing import ClassVar

from intime import Room, reading

from aicad import Assembly, Sim, W, build, connect, degC, given, hour, limit, minute
from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import Solver
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.kit import Kit, registered
from aicad.kits import thermal


@dataclass(frozen=True)
class Switch:
    """`stress_on`: 1 while it heats. With `jumps`, it says that it switches."""

    path: str
    jumps: bool
    source: str | None = None
    name: ClassVar[str] = "stress.switch"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = (Coupled("temperature", why="it switches what warms it"),)
    writes: ClassVar[tuple] = ("stress_on",)
    remembers: ClassVar[tuple] = ("stress_on",)
    views: ClassVar[tuple] = ()

    @property
    def switches(self):
        return ("stress_on",) if self.jumps else ()

    def solve(self, view):
        k = EntityKey("thing", self.path)
        t = view.read("temperature").values.get(k, 20.0)
        was = 0.0 if view.now is None else view.now.before["stress_on"].values.get(k, 0.0)
        return {"stress_on": FacetValue({k: 1.0 if t < 38 else 0.0 if t > 42 else was}, self.name)}


@dataclass(frozen=True)
class Element:
    path: str
    source: str | None = None
    name: ClassVar[str] = "stress.element"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("stress_on",)
    writes: ClassVar[tuple] = ("heat",)
    views: ClassVar[tuple] = ()

    def solve(self, view):
        k = EntityKey("thing", self.path)
        return {"heat": FacetValue({k: 100.0 * view.read("stress_on").values.get(k, 0.0)}, self.name)}


JUMPS = [True]


def switch(tree):
    return Switch("boiler.tank", JUMPS[0])


def element(tree):
    return Element("boiler.tank")


KIT = Kit(name="stressstat", module=__name__, summary="a thermostat",
          facets=(Facet("stress_on", ("thing",), "1", tol=0.01, means="1 while it heats"),),
          solvers=(Solver(None, f"{__name__}:switch", writes=("stress_on",), reads=("temperature",), level="heavy"),
                   Solver(None, f"{__name__}:element", writes=("heat",), reads=("stress_on",), level="heavy")))


def boiler(over, top, low=None, holds=1000.0):
    class Boiler(Assembly):
        def build(self):
            self.room, self.tank, self.wall = Room(), thermal.HeatMass(holds=holds), thermal.HeatPath(conductance=2.0)
            connect(self.tank.skin, self.wall.a)
            connect(self.wall.b, self.room.air)
            limit(self.tank, "temperature", at_most=top * degC, **({} if low is None else {"at_least": low * degC}))

        def sims(self):
            yield Sim("run", given(self.room, temperature=20 * degC), over=over,
                      start=given(self.tank, temperature=39 * degC) + given(self.tank, stress_on=1.0))
    return Boiler()


def main():
    for what, over, jumps, holds in (("10 min", 10 * minute, True, 1000.0), ("8 h", 8 * hour, True, 1000.0),
                                     ("3 days", 72 * hour, True, 1000.0), ("30 days, 10 J/K", 720 * hour, True, 10.0),
                                     ("10 min, never saying that it switches", 10 * minute, False, 1000.0)):
        if len(sys.argv) > 1 and sys.argv[1] not in what:
            continue
        JUMPS[0] = jumps
        t = time.process_time()
        with registered(KIT):
            row = reading(build(boiler(over, 42.1, 37.9, holds), level="heavy"), "tank", "run")
        print(f"{what}: {row.status} {row.code or ''} {round(time.process_time() - t, 1)}s | {row.message[-330:]}")


if __name__ == "__main__":
    sys.exit(main())
