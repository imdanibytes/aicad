"""A growth-shaped skeleton kit, `sk_growth` (analysis layer spec §2.8): the shape and plumbing of P5's thermal growth,
no physics. It adds, with zero edits outside this file:

- `sk_shift[port]`, a vec3 in mm on the core's port entities (every part's own ports), banded;
- a material key, `[materials.<name>] sk_expansion` (1/K), with its own table as the default;
- `sk_growth.grow(t_ref=)`: each port shifted by its part's α × (temperature − t_ref) × where it sits; it reads
  `temperature` by name: a `thermal.network` of the same checks() where there is one (the core composes it), else the
  core's fallback (each part's `service_temp`, a view every subtree has);
- `sk_growth.gap_hot_ok(a, b, at_least=)`: the cold gap between two frame ports (`kernel.measure.static.cold_gap`,
  the public query) plus its ends' shifts along its normal, `sk-hot-gap` when under; it depends on the growth, which
  depends (by facet) on the network: gap_hot_ok -> grow -> network all solve.

Not registered on import: `tests/analysis/test_skeleton_kits.py` registers it for a block."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import PartKey, PortKey
from aicad.analysis.facets import AnalysisError, Facet
from aicad.materials import Property
from aicad.analysis.kits import Code, KitView, Solver
from aicad.kit import Kit
from aicad.analysis.plugin import FacetValue
from aicad.checks import FAIL, PASS, Declaration, Measured
from aicad.errors import caller_source


@dataclass(frozen=True)
class Growth:
    """`sk_growth.grow`: each port of `scope` at α (T − t_ref) × its place."""

    scope: str
    t_ref: float
    source: str | None = None
    name: ClassVar[str] = "sk_growth.grow"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("sk_shift",)
    views: ClassVar[tuple] = ("sk_ports", "sk_alpha")

    def solve(self, view) -> dict:
        temps = view.read("temperature")
        alpha = {k: a for k, (a, _) in view.attribute("sk_alpha").items()}
        values, bands = {}, {}
        for key, ((owner, place), _) in view.attribute("sk_ports").items():
            if not (key.path.startswith(self.scope + ".")):
                continue
            part = PartKey(owner)
            if part not in temps.values or part not in alpha:
                continue
            k = alpha[part] * (temps.values[part] - self.t_ref)
            v = tuple(k * x for x in place)
            values[key] = v
            bands[key] = (tuple(min(0.9 * x, 1.1 * x) for x in v), tuple(max(0.9 * x, 1.1 * x) for x in v))
        return {"sk_shift": FacetValue(values, self.name, {k: self.name for k in values}, temps.assumed,
                                       bands=bands)}


@dataclass(frozen=True, eq=False)
class GrowAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure_grow")

    t_ref: float = 20.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_growth.grow"


@dataclass(frozen=True, eq=False)
class GapHotOk(Declaration):
    measured_by = Measured(f"{__name__}:measure_gap_hot")

    a: object = None
    b: object = None
    at_least: float = 0.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"sk_growth.gap_hot_ok({self.a.name}, {self.b.name})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, GrowAnalysis)]


def grow(*, t_ref: float = 20.0, name: str | None = None) -> GrowAnalysis:
    return GrowAnalysis(t_ref=float(t_ref), name=name, source=caller_source(), function="sk_growth.grow")


def gap_hot_ok(a, b, *, at_least: float, name: str | None = None) -> GapHotOk:
    return GapHotOk(a=a, b=b, at_least=float(at_least), name=name, source=caller_source(),
                    function="sk_growth.gap_hot_ok")


# --- the kernel side ----------------------------------------------------------------------------------------------


def ports(sub) -> tuple:
    """The view `sk_ports`: each own port's `(owner's path, its place)`, keyed as the core keys ports."""
    from aicad.kernel.evaluate import port_frame

    out = {}
    for b in sub.nodes:
        for p in b.part.ports.values():
            if p.via is None and p.kind in ("datum", "frame", "face"):
                place = tuple(float(x) for x in port_frame(b, p).frame.origin)
                out[PortKey(str(p))] = ((b.part.path, place), "")
    return out, {}


def alphas(sub) -> tuple:
    """The view `sk_alpha`: each part's α from the kit's material key (`material_property`)."""
    from aicad.analysis.kits import material_property
    from aicad.process import material_of

    out = {}
    for b in sub.nodes:
        name = material_of(b.part, sub.profile, strict=False).value
        found = material_property("sk_expansion", name, sub.profile)
        if found is not None:
            out[PartKey(b.part.path)] = (float(found[0]), found[1])
    return out, {}


def grow_plugin(node, decl, profile, backbone) -> Growth:
    return Growth(node.part.path, decl.t_ref, decl.source)


def measure_grow(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    shift = solved(node, decl, call)["sk_shift"]
    return check_result(node, decl, PASS, f"{len(shift.values)} ports shifted", inputs=tuple(shift.assumed))


def measure_gap_hot(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result
    from aicad.kernel.measure.static import cold_gap

    grown = decl.depends_on(call.declared)
    if not grown:
        raise AnalysisError(f"{decl.label} reads sk_shift: yield sk_growth.grow() in the same checks()",
                            path=node.part.path, source=decl.source, code="missing-input")
    gap = cold_gap(node, decl.a, decl.b, label=decl.label, source=decl.source)
    shift = solved(node, grown[0], call)["sk_shift"]
    sa, sb = (shift.of(PortKey(str(end))) for end in (decl.a, decl.b))
    hot = gap.value + sum((y - x) * n for x, y, n in zip(sa, sb, gap.normal))
    if hot < decl.at_least:
        return check_result(node, decl, FAIL, f"hot {hot:.6f}mm from {gap.value:.3f}mm cold", hot, decl.at_least,
                       code="sk-hot-gap")
    return check_result(node, decl, PASS, f"hot {hot:.6f}mm from {gap.value:.3f}mm cold", hot, decl.at_least)


def expansion_of(material) -> tuple | None:
    return (23e-6, "sk_growth: a typical metal's") if material is not None else None


def _expansion(raw) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 < raw < 1e-3:
        raise ValueError(f"expected an expansion in 1/K like 23e-6, got {raw!r}")
    return float(raw)


KIT = Kit(
    name="sk_growth", module=__name__, summary="a growth-shaped skeleton: ports shifted by their part's temperature",
    facets=(Facet("sk_shift", ("port",), "mm", shape="vec3", means="a port's shift"),),
    plugins=(Growth,),
    views=(KitView("sk_ports", f"{__name__}:ports"), KitView("sk_alpha", f"{__name__}:alphas")),
    solvers=(Solver(GrowAnalysis, f"{__name__}:grow_plugin", writes=("sk_shift",), plugins=("sk_growth.grow",),
                    tables=("sk_shift",), kind="port", json_key="sk_growths"),),
    codes=(Code("sk-hot-gap", "sk_growth.gap_hot_ok: a gap under its limit hot"),),
    properties=(Property("sk_expansion", "1/K", "a skeleton's expansion", "sk_growth", parse=_expansion,
                         default=f"{__name__}:expansion_of", example="23e-6"),),
)


class _Namespace:
    grow = staticmethod(grow)
    gap_hot_ok = staticmethod(gap_hot_ok)


sk_growth = _Namespace()
