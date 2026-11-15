"""The facet registry (analysis layer spec §2.2): every named, unit-carrying value an analysis can write per entity,
in one place, and the checks that read them (`READERS`, which `aicad help analyses` prints and a test holds to the
code's own reader calls).

A facet has exactly one writer in a run (OpenMDAO's promotion rule): a plugin a check asks for, else its declared
fallback, which stands for the numbers aicad read before the layer existed (a part's `service_temp`, `cables_ok`'s
`ambient=`, `structure.data`'s modulus), so every existing result stays identical. One canonical unit per facet,
checked by name: temperatures are plain °C floats, as `service_temp` and `ambient` always were.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError

KINDS = ("part", "port", "cable", "member", "coordinate", "antenna", "structure")
SHAPES = ("scalar", "vec3")
MAPPINGS = ("consistent", "conservative")


class AnalysisError(AicadError):
    """A refused analysis: two writers of one facet, an undeclared loop, an undeclared read, a missing input, or a
    plugin that broke its own declaration (`bad-analysis`)."""

    code = "bad-analysis"


@dataclass(frozen=True)
class Facet:
    """One registry entry: `name`, the entity kinds it is given `per` (a part's and a cable's temperature are one
    facet), its one canonical `unit` (by name), its `shape` ("scalar" or "vec3"), its `mapping` ("consistent":
    temperature, a shift; "conservative": heat, force; R§1 preCICE), the `fallback` writer's name (used when no
    requested plugin writes it; None: none, a reader then refuses with `missing-input`), `tol` (equality within a
    coupling group, P7) and `version` (in every cache key: a changed meaning bumps it)."""

    name: str
    per: tuple
    unit: str
    shape: str = "scalar"
    mapping: str = "consistent"
    fallback: str | None = None
    tol: float = 0.0
    version: int = 1
    means: str = ""

    def __post_init__(self):
        bad = [k for k in self.per if k not in KINDS]
        if not self.per or bad or self.shape not in SHAPES or self.mapping not in MAPPINGS:
            raise AnalysisError(f"facet {self.name!r}: per is some of {', '.join(KINDS)}, shape one of "
                                f"{', '.join(SHAPES)}, mapping one of {', '.join(MAPPINGS)}")


@dataclass(frozen=True)
class Reader:
    """A check that reads facets (`aicad help analyses`): its `check` name, the `facets` it reads (as
    `name[kind]`), and how it reads them."""

    check: str
    facets: tuple
    how: str
    modules: tuple = ()  # the modules that read them on its behalf (a test holds this list to the code's calls)


FACETS = {f.name: f for f in (
    Facet("temperature", ("part", "cable"), "°C", fallback="declared.temperature",
          means="a part's or a cable's temperature in use; by default a part's service_temp (25°C when none is "
                "declared) and a cable's cables_ok(ambient=)"),
    Facet("modulus", ("part",), "MPa", fallback="declared.modulus",
          means="a part's Young's modulus; by default its material's in aicad.structure.data (aicad help materials)"),
    # P2: the electrics adapters, each read from the W3 circuits (aicad.analysis.electrics)
    Facet("current", ("cable",), "A", fallback="electrics.current",
          means="a cable's current: the circuit walk's (the loads beyond it), else its Cable(current=), as cables_ok "
                "reads it"),
    Facet("resistance", ("cable",), "Ω", fallback="electrics.resistance",
          means="a cable's loop resistance at 20°C, out and back over its length (IEC 60228 class 5 per km)"),
    Facet("heat", ("part",), "W", mapping="conservative", fallback="electrics.losses",
          means="the heat a part gives off in use: a cable's I²R, a pass-through's (1 − η)/η × its output (a supply's "
                "or a Power.into(efficiency=)'s), plus any thermal.source(part, W) stated; a powered part with no "
                "loss figure has none until it is stated (missing-input)"),
)}

READERS = (
    Reader("cables_ok: current", ("temperature[cable]",),
           "each conductor's, terminal's and socket's rating read at the cable's temperature (ambient= by default)",
           ("aicad.cables.kernel.cable_lengths",)),
    Reader("cables_ok: clip rules and span offers", ("temperature[part]",),
           "a clip's host's temperature against the clip's and its adhesive's range (a stepper's 50°C beside one)",
           ("aicad.cables.kernel.clip_measured", "aicad.cables.kernel.span_measured")),
    Reader("holds_ok, belt_ok: frame", ("temperature[part]",),
           "each printed member's k_temp below its HDT (a stepper's 50°C beside one, unless declared)",
           ("aicad.structure.kernel.structure_measured",)),
    Reader("thermal.temps_ok", ("temperature[part]",),
           "each leaf of the part under below= °C across the band thermal.network solved (P3)"),
)


def facet_named(name: str) -> Facet:
    """The registry's `name`, else `bad-analysis` naming the known facets."""
    found = FACETS.get(name)
    if found is None:
        raise AnalysisError(f"no facet {name!r}: aicad has {', '.join(sorted(FACETS))} (aicad help analyses)")
    return found
