"""An RF-shaped skeleton kit, `sk_rf` (analysis layer spec §2.8): the shape and plumbing of an antenna kit, no physics.
It adds, with zero edits outside this file:

- an entity kind of its own, `sk_antenna` (each part whose class says `antenna = True`), read on the subtree;
- `sk_pattern[sk_antenna]`, a (θ, φ) grid: the facet shape `("array", (3, 4))`, banded, in dB;
- `sk_rf.pattern()`: each antenna's grid, lowered by its feed port's shift. It reads `sk_shift[port]` by the facet's
  name alone: it imports nothing of the kit that writes it (the core composes that kit's plugin from a declaration of
  the same checks(), by facet name).

Not registered on import: `tests/analysis/test_skeleton_kits.py` registers it for a block."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import EntityKey, PortKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import KitView, Solver
from aicad.kit import Kit
from aicad.analysis.plugin import FacetValue
from aicad.checks import PASS, Declaration, Measured
from aicad.errors import caller_source

THETA, PHI = 3, 4


@dataclass(frozen=True)
class Pattern:
    """`sk_rf.pattern`: each antenna of `scope`, its grid lowered by 100 dB per mm its feed has moved."""

    scope: str
    source: str | None = None
    name: ClassVar[str] = "sk_rf.pattern"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("sk_shift",)
    writes: ClassVar[tuple] = ("sk_pattern",)
    views: ClassVar[tuple] = ("sk_feeds",)

    def solve(self, view) -> dict:
        shift = view.read("sk_shift")
        values, bands = {}, {}
        for antenna, (feed, _) in view.attribute("sk_feeds").items():
            moved = math.dist(shift.values.get(PortKey(feed), (0.0, 0.0, 0.0)), (0.0, 0.0, 0.0))
            grid = tuple(tuple(10.0 - i - j - 100.0 * moved for j in range(PHI)) for i in range(THETA))
            values[antenna] = grid
            bands[antenna] = (tuple(tuple(x - 1.0 for x in row) for row in grid),
                              tuple(tuple(x + 1.0 for x in row) for row in grid))
        return {"sk_pattern": FacetValue(values, self.name, {k: self.name for k in values}, shift.assumed,
                                         bands=bands)}


@dataclass(frozen=True, eq=False)
class PatternAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure_pattern")

    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_rf.pattern"


def pattern(*, name: str | None = None) -> PatternAnalysis:
    return PatternAnalysis(name=name, source=caller_source(), function="sk_rf.pattern")


# --- the kernel side ----------------------------------------------------------------------------------------------


def antennas(sub) -> list:
    """The entity kind `sk_antenna`: each part of the subtree whose class says `antenna = True`."""
    return [EntityKey("sk_antenna", b.part.path) for b in sub.nodes if type(b.part).__dict__.get("antenna") is True]


def feeds(sub) -> tuple:
    """The view `sk_feeds`: each antenna's feed port (its port named `feed`), as the core keys ports."""
    out = {}
    for b in sub.nodes:
        if type(b.part).__dict__.get("antenna") is True and "feed" in b.part.ports:
            out[EntityKey("sk_antenna", b.part.path)] = (str(b.part.ports["feed"]), "")
    return out, {}


def pattern_plugin(node, decl, profile, backbone) -> Pattern:
    return Pattern(node.part.path, decl.source)


def measure_pattern(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    grids = solved(node, decl, call)["sk_pattern"]
    top = {k.path: max(max(row) for row in v) for k, v in grids.values.items()}
    said = ", ".join(f"{p} peak {g:.3f} dB" for p, g in sorted(top.items()))
    return check_result(node, decl, PASS, f"{len(top)} antennas: {said}", inputs=tuple(grids.assumed))


KIT = Kit(
    name="sk_rf", module=__name__, summary="an RF-shaped skeleton: each antenna's pattern over (θ, φ)",
    entities={"sk_antenna": f"{__name__}:antennas"},
    facets=(Facet("sk_pattern", ("sk_antenna",), "dB", shape=("array", (THETA, PHI)), means="an antenna's grid"),),
    plugins=(Pattern,),
    views=(KitView("sk_feeds", f"{__name__}:feeds"),),
    solvers=(Solver(PatternAnalysis, f"{__name__}:pattern_plugin", writes=("sk_pattern",), plugins=("sk_rf.pattern",),
                    tables=("sk_pattern",), kind="sk_antenna", json_key="sk_patterns"),),
)


class _Namespace:
    pattern = staticmethod(pattern)


sk_rf = _Namespace()
