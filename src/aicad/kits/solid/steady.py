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
from aicad.core.graph import ModelError
from aicad.core.surroundings import HEAVY
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.kits.solid.asked import Joined, joined_parts
from aicad.kits.vibration import structure_key

MODE, BUCKLING = "first_mode", "buckling_factor"
MOST = 50  # modes one solve gives: each more costs time and memory
_KERNEL = "aicad.kits.solid.kernel.steady_solved"


class _Figure:
    """The plugin of both: the one facet it `writes` of the assembly at `scope`, from the view `figures` (its kernel's: each
    figure on the last two meshes, how far it may still fall on finer ones, how its bolts' grip may move it, its shape in
    words and the share of it that is sure, and what they rest on, or why there are none; and why no limit is shown to hold
    by it, or "")."""

    version = 4
    reads = ()

    @property
    def views(self) -> tuple:
        return (self.figures,)

    def solve(self, view) -> dict:
        [facet], key = self.writes, structure_key(self.scope)
        (rows, words, doubt), origin = view.attribute(self.figures)[key]
        if not rows:
            return {facet: FacetValue({}, self.name, missing={key: f"{facet}[{self.scope}]: {words}"})}
        bands = [((fine - left) * least * sure, fine * most) for _, fine, left, (least, most), _, sure in rows]
        coarse, fine, _, reach, _, sure = rows[0]
        grip = [Input("grip", f"how widely the screws press the parts together moves it {reach[0] - 1:+.1%} to {reach[1] - 1:+.1%}, "
                      f"the mesh {-abs(coarse / fine - 1):+.1%}", "derived", "the solve")] if reach != (1.0, 1.0) else []
        each = [Input(f"mode {i}", f"{fine:.4g}Hz ({low:.4g} to {high:.4g}), {shape}", "derived", "the solve")
                for i, ((low, high), (_, fine, _, _, shape, _)) in enumerate(zip(bands, rows), 1) if shape]
        return {facet: FacetValue({key: fine * sure}, self.name, {key: origin},
                                  (Input(facet, words, "derived", "the solve"), *grip, *each), bands={key: bands[0]},
                                  doubts={key: doubt} if doubt else {})}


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
    """`solid.modes(...)`'s declaration (`asked.Joined`): `first_mode` of the checking assembly, and the `count` lowest
    modes in its words."""

    surrounded_by = (HEAVY,)
    measured_by = Measured(f"{_KERNEL}:measure_steady")
    count: int = 1
    analysis = True
    typical_seconds = 30.0

    def facet_reads(self) -> tuple:
        return ()  # as built and tightened, whatever a case loads it with

    def said(self) -> tuple:
        return (*super().said(), self.count)

    def default_name(self) -> str:
        return f"solid.modes({', '.join(p.name for p in self.parts)})"


@dataclass(frozen=True, eq=False)
class SolidBuckling(Joined, Declaration):
    """`solid.buckling(...)`'s declaration (`asked.Joined`): `buckling_factor` of the checking assembly, in each case;
    `knockdown`, the share of a perfect wall's load the design says its walls are sure of (None: as published)."""

    surrounded_by = (HEAVY,)
    measured_by = Measured(f"{_KERNEL}:measure_steady")
    knockdown: float | None = None
    analysis = True
    typical_seconds = 60.0

    def said(self) -> tuple:
        return (*super().said(), self.knockdown)

    def default_name(self) -> str:
        return f"solid.buckling({', '.join(p.name for p in self.parts)})"


def modes(*parts, count: int = 1, moves_with=None, held=(), preload=None, friction=0.15, as_one=(), gripped=(),
          name: str | None = None, runs_at: str | None = None) -> SolidModes:
    """The lowest natural frequency of `parts`, solid parts that touch or are screwed together, as the `first_mode` of
    this assembly, their own weight on them where they are `held`; `count`: how many of the lowest to say, each with how
    the parts move in it. The other arguments are `solid.strong_ok`'s."""
    line = caller_source()
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MOST:
        raise ModelError(f"solid.modes(count=) is how many of the lowest frequencies to solve, 1 to {MOST}, got "
                         f"{value_text(count)}", code="bad-check-args", source=line)
    return moved(SolidModes(**joined_parts("solid.modes", parts, moves_with, held, preload, friction, as_one, gripped, line),
                            count=count, name=name, source=line, function="solid.modes"), runs_at)


def buckling(*parts, moves_with=None, held=(), mirrors=(), slides=(), knockdown=None, preload=None, friction=0.15, as_one=(), gripped=(),
             name: str | None = None, runs_at: str | None = None) -> SolidBuckling:
    """How many times each case's loads `parts` carry before they buckle, elastic, as the `buckling_factor` of this
    assembly; the other arguments are `solid.strong_ok`'s. Across `mirrors` they may also buckle opposite ways, and that is
    solved too. A thin round wall is held to what NASA SP-8007 says one with its dents and waves is sure of; `knockdown`
    is that share of a perfect one's load (0.8) where the walls as made were tested."""
    line = caller_source()
    if knockdown is not None and (isinstance(knockdown, bool) or not isinstance(knockdown, (int, float)) or not 0 < knockdown <= 1):
        raise ModelError(f"solid.buckling(knockdown=) is the share of a perfect wall's load that walls made like these were "
                         f"tested to carry, over 0 and up to 1; got {value_text(knockdown)}", code="bad-check-args", source=line)
    return moved(SolidBuckling(**joined_parts("solid.buckling", parts, moves_with, held, preload, friction, as_one, gripped,
                                              line, mirrors, slides), knockdown=knockdown, name=name, source=line, function="solid.buckling"), runs_at)
