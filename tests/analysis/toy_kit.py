"""A toy analysis kit, `toy` (analysis layer spec §2.8): the contract's proof. It adds, with zero edits outside this
file:

- a facet, `loudness[part]` in dB, with a fallback writer (`toy.quiet`: each leaf's declared `dba`, 30 dB unless its
  class says) read from a backbone view of its own (`toy_rating`, a kernel reader named by a string);
- a plugin a user asks for, `toy.noise(extra=)`: each leaf of its assembly at its rating plus `extra`, banded ±3 dB,
  stored by the facet store like any built-in kit's;
- a deferred check of its own, `toy.quiet_ok(part, below=)`, raising its own code `too-loud` (allowable, raised only
  by an analysis: never `unused-allow` in a build);
- a help topic (`aicad help toy`, `aicad://reference/toy`), a material property (`[materials.<name>] damping`),
  `aicad analyse`'s table (`loudness`, its own cell) and its JSON list (`noises`).

Not registered on import, so it never leaks into another test: `tests/analysis/test_kit_contract.py` registers it for
a block (`aicad.analysis.kits.registered`). A built-in kit would call `register` at its module's end and add one line
to `aicad.analysis.builtin_kits.BUILTIN`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError, Facet, Reader
from aicad.analysis.kits import (AnalysisKit, Code, MaterialProperty, Solver, Table, Topic, KitView, default_fallbacks)
from aicad.analysis.plugin import FacetValue
from aicad.checks import FAIL, PASS, Declaration, Input, Measured
from aicad.core.declaration import check_part, short_name
from aicad.errors import caller_source

QUIET_DBA = 30.0  # dB: a part whose class declares no `dba`


# --- the plugins (pure) ----------------------------------------------------------------------------------------------


def _ratings(view) -> dict:
    return {k: float(v) for k, (v, _) in view.attribute("toy_rating").items()}


@dataclass(frozen=True)
class Quiet:
    """`loudness`'s fallback: each leaf at its declared `dba` (a fallback a kit keeps in the store, as the electrics
    kit's are)."""

    name: ClassVar[str] = "toy.quiet"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("loudness",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("toy_rating",)

    def solve(self, view) -> dict:
        found = view.attribute("toy_rating")
        return {"loudness": FacetValue(_ratings(view), self.name, {k: o for k, (_, o) in found.items()})}


@dataclass(frozen=True)
class Noise:
    """`toy.noise`: each leaf of `scope` at its rating plus `extra` dB, banded ±3 dB."""

    scope: str
    extra: float
    source: str | None = None
    name: ClassVar[str] = "toy.noise"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("loudness",)
    views: ClassVar[tuple] = ("toy_rating",)

    def solve(self, view) -> dict:
        values = {k: v + self.extra for k, v in _ratings(view).items()
                  if k.path == self.scope or k.path.startswith(self.scope + ".")}
        return {"loudness": FacetValue(values, self.name, {k: self.name for k in values},
                                       (Input("extra", f"{self.extra:g} dB", "declared", "toy.noise(extra=)"),),
                                       bands={k: (v - 3.0, v + 3.0) for k, v in values.items()})}


# --- the declarations (pure) -----------------------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class NoiseAnalysis(Declaration):
    """`toy.noise(extra=)`: deferred, an analysis, never kept by the check cache (its solve is the facet store's)."""

    measured_by = Measured(f"{__name__}:measure_noise")

    extra: float = 10.0
    deferred = True
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "toy.noise"


@dataclass(frozen=True, eq=False)
class QuietOk(Declaration):
    """`toy.quiet_ok(part, below=)`: every leaf of `part` under `below` dB across its band (`too-loud` otherwise)."""

    measured_by = Measured(f"{__name__}:measure_quiet")

    part: object = None
    below: float = 0.0
    deferred = True
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"toy.quiet_ok({short_name(self.part)})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, NoiseAnalysis)]


def noise(*, extra: float = 10.0, name: str | None = None) -> NoiseAnalysis:
    return NoiseAnalysis(extra=float(extra), name=name, source=caller_source(), function="toy.noise")


def quiet_ok(part, *, below: float, name: str | None = None) -> QuietOk:
    line = caller_source()
    return QuietOk(part=check_part(part, "toy.quiet_ok", line), below=float(below), name=name, source=line,
                   function="toy.quiet_ok")


# --- the kernel side (named by strings in the kit) ---------------------------------------------------------------


def rating(sub) -> tuple:
    """The view `toy_rating`: each leaf's `(dB, origin)`, from its class's `dba`, else `QUIET_DBA`."""
    out = {}
    for b in sub.nodes:
        key = PartKey(b.part.path)
        if key in sub.leaves:
            declared = type(b.part).__dict__.get("dba")
            out[key] = (float(declared), f"{type(b.part).__name__}.dba") if declared is not None else \
                (QUIET_DBA, "toy: a quiet part")
    return out, {}


def solve(node, decl, profile) -> dict:
    """`decl` (a `toy.noise`) solved on `node`'s subtree: `{"loudness": FacetValue}`."""
    from aicad.analysis.kernel.subtree import analysis_backbone

    return analysis_backbone(node, profile).solve(("loudness",), plugins=(Noise(node.part.path, decl.extra,
                                                                                decl.source),),
                                                  fallbacks=default_fallbacks(("loudness",)))


def measure_noise(node, decl, call):
    from aicad.kernel.measure.base import _result

    loud = solve(node, decl, call.profile)["loudness"]
    top = max(loud.values, key=lambda k: loud.values[k])
    return _result(node, decl, PASS, f"{len(loud.values)} parts; loudest {top.path} {loud.values[top]:.0f} dB",
                   inputs=tuple(loud.assumed))


def measure_quiet(node, decl, call):
    from aicad.kernel.measure.base import _result

    nets = decl.depends_on(call.declared)
    if not nets:
        raise AnalysisError(f"{decl.label} reads loudness: add yield toy.noise() in the same checks()",
                            path=decl.part.path, source=decl.source, code="missing-input")
    loud = solve(node, nets[0], call.profile)["loudness"]
    keys = [k for k in loud.values if k.path == decl.part.path or k.path.startswith(decl.part.path + ".")]
    over = [k for k in keys if loud.bands[k][0] >= decl.below]
    if over:
        return _result(node, decl, FAIL, f"over {decl.below:g} dB across its band: {over[0].path}",
                       loud.values[over[0]], decl.below, code="too-loud")
    return _result(node, decl, PASS, f"under {decl.below:g} dB", inputs=tuple(loud.assumed))


def toy_text() -> str:
    return "aicad help toy: a toy kit's page: loudness[part] dB, toy.noise(extra=), toy.quiet_ok(part, below=)\n"


def damping_of(material) -> tuple | None:
    return (0.5, "toy: every material damps by half") if material is not None else None


def _damping(raw) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
        raise ValueError(f"expected a damping from 0 to 1, got {raw!r}")
    return float(raw)


KIT = AnalysisKit(
    name="toy", module=__name__, summary="a toy: each part's loudness, held under a limit",
    facets=(Facet("loudness", ("part",), "dB", fallback="toy.quiet", means="a part's loudness in use"),),
    fallbacks=(Quiet,), plugins=(Noise,),
    views=(KitView("toy_rating", f"{__name__}:rating"),),
    solvers=(Solver(NoiseAnalysis, f"{__name__}:solve", writes=("loudness",), plugins=("toy.noise",),
                    tables=("loudness",), kind="part", json_key="noises",
                    absent="no toy.noise in any checks(): yield toy.noise()"),),
    readers=(Reader("toy.quiet_ok", ("loudness[part]",), "each leaf of the part under below= dB across its band"),),
    codes=(Code("too-loud", "toy.quiet_ok: a part over its limit across its band"),),
    materials=(MaterialProperty("damping", "1", "how much a material damps", _damping, f"{__name__}:damping_of",
                                "0.5"),),
    topic=Topic("toy", f"{__name__}:toy_text", "a toy kit: loudness, toy.noise, toy.quiet_ok"),
    tables=(Table("loudness", cell=lambda v, band: f"{v:.0f} dB" + ("" if band is None else
                                                                    f" ({band[0]:.0f}..{band[1]:.0f})")),),
    asking="A toy noise is yielded from checks(): yield toy.noise(extra=10).",
    words=("toy_kit", "loudness", "too-loud"),
)


class _Namespace:
    """`toy.noise`, `toy.quiet_ok`: how a part file spells the kit (a real kit is its own package: `from aicad.kits
    import toy`)."""

    noise = staticmethod(noise)
    quiet_ok = staticmethod(quiet_ok)


toy = _Namespace()
