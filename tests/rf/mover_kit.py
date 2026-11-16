"""A test-only kit, `sk_mover`, that writes `shift[port]` (a vec3 in mm, the model's axes) the way a growth kit
does: each own port moved by ε x where it sits (a uniform expansion about the model's origin). It stands in for the
growth kit while none is installed, so rf.pattern(deform=True) is tested on its own: rf imports nothing of it and
reads `shift` by name. Registered by `tests/rf/test_rf_deform.py` for a block, only where no kit owns `shift`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import PortKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import AnalysisKit, KitView, Solver
from aicad.analysis.plugin import FacetValue
from aicad.checks import PASS, Declaration, Measured
from aicad.errors import caller_source


@dataclass(frozen=True)
class Mover:
    scope: str
    eps: float
    source: str | None = None
    name: ClassVar[str] = "sk_mover.move"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("shift",)
    views: ClassVar[tuple] = ("sk_places",)

    def solve(self, view) -> dict:
        values, bands = {}, {}
        for key, (place, _) in view.attribute("sk_places").items():
            v = tuple(self.eps * x for x in place)
            values[key] = v
            bands[key] = (v, v)
        return {"shift": FacetValue(values, self.name, {k: self.name for k in values}, (), bands=bands)}


@dataclass(frozen=True, eq=False)
class MoveAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure_move")

    eps: float = 0.0
    deferred = True
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_mover.move"


def move(eps: float) -> MoveAnalysis:
    return MoveAnalysis(eps=float(eps), source=caller_source(), function="sk_mover.move")


def places(sub) -> tuple:
    from aicad.kernel.evaluate import port_frame

    out = {}
    for b in sub.nodes:
        for p in b.part.ports.values():
            if p.via is None and p.kind in ("datum", "frame"):
                out[PortKey(str(p))] = (tuple(float(x) for x in port_frame(b, p).frame.origin), "")
    return out, {}


def move_plugin(node, decl, profile, backbone) -> Mover:
    return Mover(node.part.path, decl.eps, decl.source)


def measure_move(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import _result

    return _result(node, decl, PASS, f"{len(solved(node, decl, call)['shift'].values)} ports moved")


KIT = AnalysisKit(
    name="sk_mover", module=__name__, summary="a test's stand-in for a growth kit: shift[port] = ε x place",
    facets=(Facet("shift", ("port",), "mm", shape="vec3", means="a port's shift"),),
    plugins=(Mover,),
    views=(KitView("sk_places", f"{__name__}:places"),),
    solvers=(Solver(MoveAnalysis, f"{__name__}:move_plugin", writes=("shift",), plugins=("sk_mover.move",),
                    kind="port", json_key="sk_moves"),),
)
