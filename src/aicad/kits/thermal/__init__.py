"""The thermal kit, `from aicad.kits import thermal` (analysis layer spec §2.3, §2.8, steps P2-P3): heat and temperature in
`checks()`, registered as the `thermal` analysis kit (`KIT`).

    class Case(Assembly):
        def checks(self):
            yield thermal.source(self.board.regulator, 1.2 * W)         # a stated heat where no loss figure exists
            yield thermal.network(ambient=30)                            # the leaf parts as nodes, in still room air
            yield thermal.temps_ok(self.board, below=85)                 # °C: pass, fail, or straddle (its band)

- `source(part, watts)`: a record (as `buy` is), never a check: the heat a part gives off, beside what the circuits
  give (a cable's I²R, a supply's (1 − η)/η × its output). `aicad analyse FILE --facet heat` lists every part's.
- `network(ambient=, convection=FREE_AIR)`: the steady-state lumped network of the checking assembly's leaf parts
  (`aicad.kits.thermal.thermal_network`): contacts by h_c·A, convection and linearised radiation to the ambient, the band
  over each assumed figure's range. Heavy alone, as `build_order` is: a fast build declares it, `aicad analyse`,
  `aicad build --level heavy` and `aicad build --only thermal` run it (and print its tables), solved once and kept in
  `.aicad/facets` (P4). Its line is the report: nodes, the hottest, what it assumed. A run that solves it rates each cable in `cables_ok`'s current
  rule at the higher of its solved band's top and `ambient=` (`aicad build --only thermal,cables_ok`).
- `enclosure(inside, walls=, flow=, along=, convection=)` (heat round two): a box's inside air as one more node of the
  network it is given to (`network(enclosure=)`): the parts `inside` shed to it at `convection` (a fan's draught), the
  `walls` half to it and half outside, the air to the room by the `flow` through it (m³/h: a fan's, or a vent's).
- `temps_ok(part, below=)`: every part of `part` under `below` °C at its band's top (pass); any at or over it at its
  band's bottom (fail, `too-hot`); else a pass that warns `temperature-band` (the assumptions decide it: `allow()`
  takes it). Reads the network of the same checks() (`network=` names one where there are several).

Temperatures are plain °C floats (spec §5 item 3); a rise is in K. The kit's kernel side is
`aicad.kits.thermal.kernel.thermal_reader` (the network's geometry, its lines), its page `aicad.kits.thermal.help`.
Pure Python."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.analysis.facets import Facet, Reader
from aicad.materials import Property
from aicad.analysis.kits import Code, KitView, Solver, Table
from aicad.kit import Kit, register
from aicad.analysis.records import Stated
from aicad.kits.thermal.thermal_paths import HEAT, DeclaredConductance, HeatMass, HeatPath, HeatPaths, Insulation
from aicad.kits.thermal.thermal_data import STILL_AIR_H, VALUES as THERMAL_VALUES, ThermalFigure
from aicad.kits.thermal.thermal_network import ThermalNetwork
from aicad.checks import part_in_checks, Declaration, Measured, moved
from aicad.core.declaration import check_part, short_name
from aicad.core.graph import ModelError, Ref
from aicad.core.directions import direction
from aicad.core.sources import Source
from aicad.core.surroundings import AIRY, HEAVY
from aicad.core.thing import Thing
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source


@dataclass(frozen=True)
class Convection:
    """A convection coefficient for `thermal.network(convection=)`: `h` W/(m²·K) with its band and source words."""

    figure: ThermalFigure
    still: bool = False  # `figure` is what still air's own, by each part's skin and rise, is times

    @property
    def text(self) -> str:
        if self.still:
            return self.figure.source.title
        return f"{self.figure.nominal:g} W/m²K ({self.figure.low:g} to {self.figure.high:g}; {self.figure.source.title})"


FREE_AIR = Convection(STILL_AIR_H, still=True)  # still room air (`thermal_still`)


def convection(h: float, low: float | None = None, high: float | None = None, *, why: str = "declared") -> Convection:
    """Your own convection coefficient (a fan's draught): `h` W/(m²·K), its band `low` to `high` (default: h alone)."""
    line = caller_source()
    lo, hi = (h if low is None else low), (h if high is None else high)
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < math.inf for x in (h, lo, hi)) \
            or not lo <= h <= hi:
        raise ModelError(f"thermal.convection(h, low, high) takes W/(m²·K) as finite numbers over 0, low <= h <= high "
                         f"(thermal.convection(25, 15, 40)), got {h!r}, {low!r}, {high!r}", code="bad-check-args",
                         source=line)
    return Convection(ThermalFigure(float(h), float(lo), float(hi), Source(why, "thermal.convection(...)", "typical",
                                                                          note=f"declared at {line}")))


@dataclass(frozen=True)
class HeatSource(Stated):
    """`thermal.source(part, watts)`: `part` gives off `watts` (W) in use, beside what its circuits give (a stated
    `heat`, `aicad.analysis.records.Stated`: the electrics kit reads it by its facet's name)."""

    facet: ClassVar[str] = "heat"
    field_name: ClassVar[str] = "watts"
    watts: float = 0.0


def source(part, watts) -> HeatSource:
    """The heat `part` (or a thing with no shape: a tank of water) gives off in use, in `checks()`: `yield thermal.source(self.drv_x, 4 * W)`. A record, never a
    check: `electrics.losses` adds it to the part's I²R and pass-through loss (its value in `aicad analyse --facet
    heat`). Use it where a part draws power and aicad has no loss figure for it (a motor, a driver set by share=)."""
    line = caller_source()
    if part_in_checks() is None:
        raise ModelError("thermal.source(...) goes in checks(): yield thermal.source(self.part, 2 * W)",
                         code="bad-check-args", source=line)
    target = part if isinstance(part, Thing) else check_part(part, "thermal.source", line)
    if not isinstance(watts, Quantity) or watts.dim != "power" or not watts.value >= 0:
        raise ModelError(f"thermal.source({short_name(target)}, watts) takes a power of 0 or more, like 2 * W, got "
                         f"{value_text(watts)}", code="bad-check-args", source=line)
    return HeatSource(source=line, part=target, watts=float(watts.value))


@dataclass(frozen=True)
class Enclosure:
    """`thermal.enclosure(...)`: the parts `inside` a box, its `walls`, the `flow` through it (m³/h) and the inside
    `convection`; `name` its air's name in the network's line; `along` the way the air runs, in the checking
    assembly's axes (a unit vector; None: not said)."""

    inside: tuple
    walls: tuple
    flow: float
    convection: Convection
    name: str = ""
    along: tuple | None = None


def _parts(value, what: str, line) -> tuple:
    items = value if isinstance(value, (tuple, list)) else (value,)
    return tuple(check_part(p, what, line) for p in items)


def enclosure(inside, *, walls=(), flow=0.0, along=None, convection: Convection = FREE_AIR,
              name: str = "") -> Enclosure:
    """A box's inside air, for `thermal.network(enclosure=)`: `inside` (a part or assembly, or several: each leaf under
    them) sheds to the air at `convection` (`thermal.convection(h, low, high)`, a fan's draught; still air by default),
    `walls` (its panels) half to the air and half outside (a thin panel's two faces, assumed), and the air to the room
    by `flow` m³/h through it (a fan's at its working point, or a vent's; 0: sealed, so the walls must carry it out).
    `along` the way the flow runs ("+z", or a vector, in this assembly's axes): each part then sheds to air as warm as
    what it has passed so far; without it every part is in air of one temperature, the outlet's.
    `yield thermal.network(ambient=30, enclosure=thermal.enclosure(self.bay, walls=self.panels, flow=20))`."""
    line = caller_source()
    if not isinstance(convection, Convection):
        raise ModelError(f"thermal.enclosure(convection=) takes thermal.FREE_AIR or thermal.convection(h, low, high), "
                         f"got {value_text(convection)}", code="bad-check-args", source=line)
    if isinstance(flow, bool) or not isinstance(flow, (int, float)) or not 0 <= flow <= 100000:
        raise ModelError(f"thermal.enclosure(flow=) is the air through it in m³/h, a plain number of 0 or more "
                         f"(flow=20: a 40mm fan's at its working point), got {value_text(flow)}",
                         code="bad-check-args", source=line)
    inside_parts = _parts(inside, "thermal.enclosure", line)
    wall_parts = _parts(walls, "thermal.enclosure(walls=)", line) if walls else ()
    if not flow and not wall_parts:
        raise ModelError("thermal.enclosure: a sealed box (flow=0) sheds its heat through its walls: name them "
                         "(walls=(self.lid, self.case)) or give the flow through it (flow=20, m³/h)",
                         code="bad-check-args", source=line)
    if along is not None and not flow:
        raise ModelError("thermal.enclosure(along=) is the way the flow through it runs: give the flow too (flow=20, "
                         "m³/h)", code="bad-check-args", source=line)
    if not isinstance(name, str):
        raise ModelError(f"thermal.enclosure(name=) is text, got {value_text(name)}", code="bad-check-args",
                         source=line)
    return Enclosure(inside_parts, wall_parts, float(flow), convection, name,
                     None if along is None else direction(along, "thermal.enclosure(along=)", line))


def _ambient(value, what: str, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -50 <= value <= 300:
        raise ModelError(f"{what} is a temperature in °C, a plain number from -50 to 300 (ambient=30), got "
                         f"{value_text(value)}", code="bad-check-args", source=line)
    return float(value)


@dataclass(frozen=True, eq=False)
class NetworkAnalysis(Declaration):
    """`thermal.network(...)`'s declaration: the analysis on the checking assembly's leaf parts, `ambient` °C,
    `convection` its coefficient. Heavy alone (run by `aicad analyse`, `--level heavy` or `--only thermal`). Its solve is kept by the
    facet store (P4, `aicad.analysis.store`); its line is never kept by the check cache (`keyed = False`), whose key sees the
    checking node's subtree and its own checks() alone, while the network reads `thermal.source` records of any
    checks() in the model and the circuits of the whole model (a supply's output, a load's draw): a key that saw them
    would read them, which the facet store's key does. So its line re-measures each run, cheaply: the solve replays."""

    measured_by = Measured("aicad.kits.thermal.kernel.thermal_reader:measure_network")

    ambient: float | Thing | None = None  # None: as warm as the surroundings say, 25 where they do not
    convection: Convection = field(default=FREE_AIR)
    enclosures: tuple = ()
    insulated: tuple = ()
    levels = ("heavy",)
    analysis = True
    keyed = False
    surrounded_by = (AIRY, HEAVY)

    def default_name(self) -> str:
        return "thermal.network"


def network(*, ambient=None, convection: Convection = FREE_AIR, enclosure=(), insulated=(), name: str | None = None,
            runs_at: str | None = None) -> NetworkAnalysis:
    """The steady-state thermal network of this assembly's leaf parts, in `checks()`: `yield
    thermal.network(ambient=30)`. Each part one node (or several, where it is not at one temperature), its heat from `heat[part]` (the circuits, and `thermal.source`);
    contacts conduct h_c·A by their materials; each part sheds convection (`convection`, `thermal.FREE_AIR` by
    default: still air's, by how each part's skin stands, its size and its rise) and radiation (its emissivity) from its exposed area to `ambient`, °C or a
    `Thing` (`ambient=self.room`), whose temperature is its own at rest and each sim's there (left out: 25). In a sim, a run or a project with `Surroundings` the gas,
    its pressure and gravity are theirs, and a temperature they say goes before `ambient`. Every
    temperature comes with a band: the assumed figures at their ends. `enclosure=` (a `thermal.enclosure`, or several)
    puts a box's inside air between its parts and the room. `insulated=`: what gives nothing off, under foam or against
    a wall: a part or assembly, a face (`self.sink.body.bottom`), or several. Long cables are split along their length. Heavy alone:
    `aicad analyse FILE` or `aicad build --level heavy` runs it."""
    line = caller_source()
    if not isinstance(convection, Convection):
        raise ModelError(f"thermal.network(convection=) takes thermal.FREE_AIR or thermal.convection(h, low, high), "
                         f"got {value_text(convection)}", code="bad-check-args", source=line)
    encs = enclosure if isinstance(enclosure, (tuple, list)) else (enclosure,)
    if not all(isinstance(e, Enclosure) for e in encs):
        raise ModelError(f"thermal.network(enclosure=) takes thermal.enclosure(...), or several in a tuple, got "
                         f"{value_text(enclosure)}", code="bad-check-args", source=line)
    names = [e.name for e in encs if e.name]
    twice = sorted({x for x in names if names.count(x) > 1})
    if twice:
        raise ModelError(f"thermal.network(enclosure=): two enclosures are named {twice[0]!r}: each air node needs "
                         f"its own name (or none: each is numbered)", code="bad-check-args", source=line)
    kept = insulated if isinstance(insulated, (tuple, list)) else (insulated,)
    kept = tuple(x if isinstance(x, Ref) else check_part(x, "thermal.network(insulated=)", line) for x in kept)
    if ambient is not None and not isinstance(ambient, Thing):
        ambient = _ambient(ambient, "thermal.network(ambient=)", line)
    return moved(NetworkAnalysis(ambient=ambient, convection=convection,
                                 enclosures=tuple(encs), insulated=kept, name=name, source=line, function="thermal.network"), runs_at)


@dataclass(frozen=True, eq=False)
class TempsOk(Declaration):
    """`thermal.temps_ok(part, below=, network=)`: every part of `part` under `below` °C over its band. An analysis
    (run by `aicad analyse` or `--only thermal`), unkept by the check cache as `NetworkAnalysis` is (its network's
    solve replays from the facet store)."""

    measured_by = Measured("aicad.kits.thermal.kernel.thermal_reader:measure_temps")

    part: object = None
    below: float = 0.0
    network: str | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"thermal.temps_ok({short_name(self.part)})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, NetworkAnalysis)
                and (self.network is None or d.label == self.network)]


def temps_ok(part, *, below, network: str | None = None, name: str | None = None,
             runs_at: str | None = None) -> TempsOk:
    """`part` (a leaf, or an assembly: each of its parts) stays under `below` °C, read from this checks()'
    `thermal.network` (`network=`: the one of that name, where it declares several): pass when every part's band is
    all under it, fail (`too-hot`) when any part's band is all at or over it, else pass warning `temperature-band`
    (the assumed figures decide it: narrow them, e.g. a measured convection, or `allow('temperature-band', ...)`)."""
    line = caller_source()
    target = check_part(part, "thermal.temps_ok", line)
    if network is not None and not (isinstance(network, str) and network):
        raise ModelError(f"thermal.temps_ok(network=) takes the name of a thermal.network of the same checks() "
                         f"(thermal.network(ambient=30, name=\"bay\")), got {value_text(network)}",
                         code="bad-check-args", source=line)
    return moved(TempsOk(part=target, below=_ambient(below, "thermal.temps_ok(below=)", line), network=network,
                         name=name, source=line, function="thermal.temps_ok"), runs_at)


_KERNEL = "aicad.kits.thermal.kernel.thermal_reader"
_PATHS = "aicad.kits.thermal.kernel.paths_reader"

KIT = register(Kit(
    name="thermal", module=__name__,
    summary="a steady-state lumped thermal network of an assembly's parts, with bands; parts held under a limit",
    plugins=(ThermalNetwork, HeatPaths),
    solvers=(Solver(NetworkAnalysis, f"{_KERNEL}:network_plugin", writes=("temperature", "mean_temperature", "air", "heat"), reads=("heat",),
                    plugins=("thermal.network",), tables=("temperature",), kind="part", json_key="networks",
                    absent="no thermal.network in any checks(): yield thermal.network(ambient=30) (aicad help "
                           "thermal)"),
             Solver(None, f"{_PATHS}:paths_plugin", writes=("temperature", "heat_flow"), reads=("heat", "conductance"),
                    plugins=("thermal.paths",))),
    flows=(HEAT,),
    facets=(Facet("conductance", ("thing",), "W/K", fallback="thermal.declared_conductance", tol=1e-4,
                  means="how much heat a HeatPath passes for each degree between its ends; by default what it says it passes="),
            Facet("heat_flow", ("flow_port",), "W", mapping="conservative", tol=0.001,
                  means="the heat that passes into a thing at a heat flow port; thermal.paths")),
    fallbacks=(DeclaredConductance,),
    views=(KitView("heat_conductances", f"{_PATHS}:heat_conductances"),
           KitView("heat_nodes", f"{_PATHS}:heat_nodes", keyed="identity"), KitView("heat_links", f"{_PATHS}:heat_links")),
    readers=(Reader("thermal.temps_ok", ("temperature[part]",),
                    "each leaf of the part under below= °C across the band thermal.network solved (P3)"),),
    codes=(Code("too-hot", "thermal.temps_ok: a part over its limit across its band"),
           Code("temperature-band", "thermal.temps_ok: a band that straddles the limit (the assumed figures decide "
                                    "it)"),
           Code("heat-stated-twice", "thermal.network: one part's heat stated by two thermal.source lines")),
    properties=(Property("emissivity", "1", "its surface's total hemispherical emissivity (a finish the model does not "
                         "say: its typical one): thermal.network's radiation", "thermal", sourced=True),),
    material_values=THERMAL_VALUES,
    tables=(Table("temperature", hide_zero=False),),
    asking="A thermal network is yielded from checks(): yield thermal.network(ambient=30), with thermal.source(part, "
           "W) for a heat the circuits do not give and thermal.temps_ok(part, below=) to hold a part under a limit "
           "(aicad help thermal).",
))

__all__ = ["KIT", "Convection", "Enclosure", "FREE_AIR", "HeatMass", "HeatPath", "HeatSource", "Insulation", "NetworkAnalysis", "TempsOk", "convection",
           "enclosure", "network", "source", "temps_ok"]
