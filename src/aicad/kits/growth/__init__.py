"""The growth kit, `from aicad.kits import growth` (analysis layer spec §2.8, §4 row P5): free thermal expansion and hot
clearances in `checks()`, registered as the `growth` analysis kit (`KIT`).

    from aicad.kits import growth

    class Bed(Assembly):
        def checks(self):
            yield thermal.network(ambient=30)                                 # optional: solved temperatures
            yield growth.free(anchor=self.frame)                              # strain[part], shift[port]
            yield growth.gap_hot_ok(self.plate.end, self.stop.face, min=0.1 * mm)

- `free(anchor=, t_ref=20, network=None)`: each part's strain α·(T − t_ref) and each port's shift (a vec3, mm) from
  `anchor` (a part, held at its middle, or a port, held at its point) along the joints between parts (screws, contacts,
  joints), each part growing about the point its path enters it (`aicad.kits.growth.growth_model`). T is `mean_temperature` by
  facet name: a `thermal.network` of the same checks() where there is one (the core composes it; `network=` names one
  of several), else each part's `service_temp`. α is the part class's `expansion`, else the project's
  `[materials.<name>] expansion`, else the registry's (the kit gives the built-in materials theirs: `growth_data`,
  sourced, with a band). **Free expansion only**: no thermal stress, no bowing, no constrained mismatch where two
  paths meet.
- `gap_hot_ok(a, b, min=)`: the gap between two ports as drawn (the core's `kernel.measure.static.cold_gap`) plus their
  ends' free growth along its normal, over its band: pass, fail (`hot-gap`) or a pass that warns `hot-gap-band`.

Both are analyses: a plain build declares them and runs none; `aicad analyse FILE` and `aicad build --only growth`
run them. The kit imports no other kit: it reads `temperature` by name. Its kernel side is
`aicad.kits.growth.kernel.growth_reader`, its page `aicad.kits.growth.help`. Pure Python."""
from dataclasses import dataclass

from aicad.analysis.facets import Facet, Reader
from aicad.materials import Property
from aicad.kits.growth.growth_data import VALUES
from aicad.analysis.kits import Code, Solver, Table, solver_for
from aicad.kit import Kit, register
from aicad.checks import Declaration, Measured, _face_name, moved
from aicad.core.declaration import check_part
from aicad.core.graph import ModelError
from aicad.core.part import Port
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.growth.growth_model import T_REF, FreeGrowth

_KERNEL = "aicad.kits.growth.kernel.growth_reader"
PLACED = ("face", "datum", "frame", "pattern")  # the port kinds with a place (a power or motion port has none)


def _name(value, what: str, line) -> str | None:
    if value is not None and not (isinstance(value, str) and value):
        raise ModelError(f"{what} takes the name of an analysis of the same checks() (name=\"bay\"), got "
                         f"{value_text(value)}", code="bad-check-args", source=line)
    return value


def _temperature(value, what: str, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -50 <= value <= 300:
        raise ModelError(f"{what} is a temperature in °C, a plain number from -50 to 300 (t_ref=20), got "
                         f"{value_text(value)}", code="bad-check-args", source=line)
    return float(value)


def temperature_writers(declared: list, network: str | None = None) -> list:
    """The declarations of `declared` whose kit's solver writes `temperature` (a `thermal.network`, by facet name: this
    kit imports none), those labelled `network` where it is given."""
    return [d for d in declared if (s := solver_for(d)) is not None and "temperature" in s.writes
            and (network is None or d.label == network)]


@dataclass(frozen=True, eq=False)
class FreeAnalysis(Declaration):
    """`growth.free(anchor=, t_ref=, network=)`: the free thermal expansion of the checking assembly's parts from
    `anchor` at `t_ref` °C. Heavy alone and unkept by the check cache (the facet store keeps its solve); it reads
    `temperature` by name (`network=` names which of several analyses that write it)."""

    measured_by = Measured(f"{_KERNEL}:measure_free")

    anchor: object = None
    t_ref: float = T_REF
    network: str | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "growth.free"

    def depends_on(self, declared: list) -> list:
        return temperature_writers(declared, self.network) if self.network is not None else []


def free(*, anchor, t_ref=T_REF, network: str | None = None, name: str | None = None,
         runs_at: str | None = None) -> FreeAnalysis:
    """The free thermal expansion of this assembly's parts, in `checks()`: `yield growth.free(anchor=self.frame)`.
    Each part's strain α·(T − t_ref) and each port's shift from `anchor` (a part: held at its middle; a port: held at
    its point) along the joints between parts, each part growing about the point its path enters it. T from this
    checks()' `thermal.network` (`network=` names one of several), else each part's service_temp. Free expansion only:
    no thermal stress, no bowing. Heavy alone: `aicad analyse FILE` or `aicad build --level heavy` runs it."""
    line = caller_source()
    if isinstance(anchor, Port):
        if anchor.kind not in PLACED:
            raise ModelError(f"growth.free(anchor=) takes a part or a port with a place (a face, datum or frame "
                             f"port), got the {anchor.kind} port {anchor}", code="bad-check-args", source=line)
        target = anchor
    else:
        target = check_part(anchor, "growth.free anchor", line)
    return moved(FreeAnalysis(anchor=target, t_ref=_temperature(t_ref, "growth.free(t_ref=)", line),
                              network=_name(network, "growth.free(network=)", line), name=name, source=line,
                              function="growth.free"), runs_at)


@dataclass(frozen=True, eq=False)
class GapHotOk(Declaration):
    """`growth.gap_hot_ok(a, b, min=)`: the gap between ports `a` and `b` as drawn, plus their parts' free growth along
    its normal (the `growth.free` of the same checks()), at least `at_least` across its band. An analysis, unkept by
    the check cache."""

    measured_by = Measured(f"{_KERNEL}:measure_gap_hot")

    a: object = None
    b: object = None
    at_least: Quantity | None = None
    growth: str | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"growth.gap_hot_ok({_face_name(self.a)}, {_face_name(self.b)})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, FreeAnalysis) and (self.growth is None or d.label == self.growth)]


def gap_hot_ok(a, b, *, min=None, at_least=None, growth: str | None = None,  # noqa: A002 - the spec's spelling
               name: str | None = None, runs_at: str | None = None) -> GapHotOk:
    """The gap between ports `a` and `b` (faces, or datum and frame ports' planes, as `gap()` takes them) stays at
    least `min` (a length; `at_least=` is the same) once the parts have grown: the cold gap and its normal from the
    model as drawn (no body is rebuilt hot), plus the difference of the two ends' free-expansion shifts along that
    normal (this checks()' `growth.free`; `growth=` names one of several). A pass when its whole band is at or over
    `min`; a failure (`hot-gap`) when its whole band is under it; else a pass that warns `hot-gap-band` (the assumed
    figures decide it: narrow them, or `allow('hot-gap-band', reason=...)`)."""
    line = caller_source()
    if (min is None) == (at_least is None):
        raise ModelError("growth.gap_hot_ok(a, b, min=0.2 * mm): give min= (or at_least=, its other spelling), "
                         "one of them", code="bad-check-args", source=line)
    bound = require(min if min is not None else at_least, "length", "growth.gap_hot_ok min", line)
    if bound.value < 0:
        raise ModelError(f"growth.gap_hot_ok min is a gap, 0mm or more, got {bound}", code="bad-check-args",
                         source=line)
    for end, what in ((a, "a"), (b, "b")):
        if not isinstance(end, Port) or end.kind not in ("face", "datum", "frame"):
            raise ModelError(f"growth.gap_hot_ok({what}) takes a port: a face port, or a datum or frame port's plane "
                             f"(self.lid.lip), got {value_text(end)}", code="bad-check-args", source=line)
    return moved(GapHotOk(a=a, b=b, at_least=bound, growth=_name(growth, "growth.gap_hot_ok(growth=)", line),
                          name=name, source=line, function="growth.gap_hot_ok"), runs_at)


def _micro(value, band) -> str:
    """A strain's cell in µε, with its band."""
    if value is None:
        return "-"
    said = f"{value * 1e6:.1f}µε"
    return said if band is None else f"{said} ({band[0] * 1e6:.1f} to {band[1] * 1e6:.1f})"


KIT = register(Kit(
    name="growth", module=__name__, requires=("wood",),
    summary="free thermal expansion from an anchor: each part's strain, each port's shift; clearances checked hot",
    facets=(Facet("strain", ("part",), "m/m", fallback=None,
                  means="a part's free thermal strain α·(T − t_ref) (a wood's across its grain); growth.free"),
            Facet("shift", ("port",), "mm", shape="vec3",
                  means="a port's free thermal shift from growth.free's anchor, in the model's axes")),
    plugins=(FreeGrowth,),
    solvers=(Solver(FreeAnalysis, f"{_KERNEL}:free_plugin", writes=("strain", "shift"), reads=("temperature",), plugins=("growth.free",),
                    tables=("shift", "strain"), json_key="growths",
                    absent="no growth.free in any checks(): yield growth.free(anchor=self.frame) (aicad help "
                           "growth)"),),
    readers=(Reader("growth.gap_hot_ok", ("shift[port]", "strain[part]", "mean_temperature[part]"),
                    "the cold gap (cold_gap) plus its ends' free growth along its normal, against min= across the "
                    "band"),),
    codes=(Code("hot-gap", "growth.gap_hot_ok: a gap under its limit once grown, across its band"),
           Code("hot-gap-band", "growth.gap_hot_ok: a hot gap's band that straddles its limit (the assumed figures "
                                "decide it)")),
    properties=(Property("expansion_along", "1/K", "a wood's linear thermal expansion along its grain (its expansion is "
                         "across it): growth.free's strain and shifts", "growth", sourced=True),),
    material_values=VALUES,
    tables=(Table("shift"), Table("strain", cell=_micro)),
    asking="Free thermal growth is yielded from checks(): yield growth.free(anchor=self.frame) (from aicad.kits import "
           "growth), with growth.gap_hot_ok(a, b, min=) to hold a clearance hot (aicad help growth).",
))


__all__ = ["KIT", "FreeAnalysis", "GapHotOk", "free", "gap_hot_ok", "temperature_writers"]
