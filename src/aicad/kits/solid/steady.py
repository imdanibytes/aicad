"""`solid.modes` and `solid.buckling`: analyses of solid parts, alone or screwed together, that write a figure other
checks and limits read, `first_mode` (the vibration kit's facet) and `buckling_factor`. `solid.strong_ok` judges; these
only solve, and the design says what it needs of them:

    def build(self):
        ...
        limit(self, "first_mode", at_least=80 * Hz)
        limit(self, "buckling_factor", at_least=3)
    def checks(self):
        yield solid.modes(self.arm, held=[self.arm.foot])
        yield solid.buckling(self.arm, held=[self.arm.foot])

Pure Python: `aicad.kits.solid.kernel.steady_solved` meshes and solves."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.plugin import FacetValue
from aicad.checks import Declaration, Input, Measured, moved
from aicad.errors import caller_source
from aicad.kits.solid.asked import Joined, joined_parts
from aicad.kits.vibration import structure_key

MODE, BUCKLING = "first_mode", "buckling_factor"
_KERNEL = "aicad.kits.solid.kernel.steady_solved"


class _Figure:
    """The plugin of both: the one facet it `writes` of the assembly at `scope`, from the view `figures` (its kernel's:
    the figure on the last two meshes and what it rests on in words, or why there is none)."""

    version = 1
    reads = ()

    @property
    def views(self) -> tuple:
        return (self.figures,)

    def solve(self, view) -> dict:
        [facet], key = self.writes, structure_key(self.scope)
        (coarse, fine, words), origin = view.attribute(self.figures)[key]
        if fine is None:
            return {facet: FacetValue({}, self.name, missing={key: f"{facet}[{self.scope}]: {words}"})}
        off = abs(coarse - fine)  # a finer mesh is softer: what is left to fall is under what the last one took off
        return {facet: FacetValue({key: fine}, self.name, {key: origin}, (Input(facet, words, "derived", "the solve"),),
                                       bands={key: (fine - off, fine)})}


@dataclass(frozen=True)
class ModeSolve(_Figure):
    scope: str
    figures: str
    source: str | None = None
    name: ClassVar[str] = "solid.modes"
    writes: ClassVar[tuple] = (MODE,)


@dataclass(frozen=True)
class BucklingSolve(_Figure):
    scope: str
    figures: str
    source: str | None = None
    name: ClassVar[str] = "solid.buckling"
    writes: ClassVar[tuple] = (BUCKLING,)


@dataclass(frozen=True, eq=False)
class SolidModes(Joined, Declaration):
    """`solid.modes(...)`'s declaration (`asked.Joined`): `first_mode` of the checking assembly."""

    measured_by = Measured(f"{_KERNEL}:measure_steady")
    analysis = True
    typical_seconds = 30.0

    def facet_reads(self) -> tuple:
        return ()  # as built and tightened, whatever a case loads it with

    def default_name(self) -> str:
        return f"solid.modes({', '.join(p.name for p in self.parts)})"


@dataclass(frozen=True, eq=False)
class SolidBuckling(Joined, Declaration):
    """`solid.buckling(...)`'s declaration (`asked.Joined`): `buckling_factor` of the checking assembly, in each case."""

    measured_by = Measured(f"{_KERNEL}:measure_steady")
    analysis = True
    typical_seconds = 60.0

    def default_name(self) -> str:
        return f"solid.buckling({', '.join(p.name for p in self.parts)})"


def modes(*parts, moves_with=None, held=(), preload=None, friction=0.15, as_one=(), name: str | None = None,
          runs_at: str | None = None) -> SolidModes:
    """The lowest natural frequency of `parts`, solid parts that touch or are screwed together, as the `first_mode` of
    this assembly; the arguments are `solid.strong_ok`'s."""
    line = caller_source()
    return moved(SolidModes(**joined_parts("solid.modes", parts, moves_with, held, preload, friction, as_one, line), name=name,
                       source=line, function="solid.modes"), runs_at)


def buckling(*parts, moves_with=None, held=(), preload=None, friction=0.15, as_one=(), name: str | None = None,
             runs_at: str | None = None) -> SolidBuckling:
    """How many times each case's loads `parts` carry before they buckle, elastic and as drawn, as the
    `buckling_factor` of this assembly; the arguments are `solid.strong_ok`'s."""
    line = caller_source()
    return moved(SolidBuckling(**joined_parts("solid.buckling", parts, moves_with, held, preload, friction, as_one, line), name=name,
                          source=line, function="solid.buckling"), runs_at)
