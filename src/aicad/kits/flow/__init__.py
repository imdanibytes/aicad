"""The flow kit, `from aicad.kits import flow`: air or another fluid through and past parts, solved in detail by a
separate program (OpenFOAM), and what it does to them, in `checks()`:

    class Heater(Assembly):
        def checks(self):
            inlet, outlet = fluid.opening(self.duct.inlet, 40 * mm), fluid.opening(self.duct.outlet, 40 * mm)
            yield flow.past(inlet, outlet, speed=12000 * mm / s, temperature=75 * degC, walls=30 * degC,
                            around=[self.vane])
            yield flow.warms(self.vane, held=30 * degC)
            yield flow.bends_ok(self.vane, at_most=1 * mm, modulus=((23, 1900 * MPa), (70, 1500 * MPa)))

- `past(inlet, outlet, speed=, around=)`: the space the parts leave between two openings, meshed and solved. Nobody draws
  the air. Each part of `around` gets the force and the heat of the air on it.
- `warms(part, held=)`: the temperature through a part, the places the air does not reach held at `held`.
- `bends_ok(part, at_most=, modulus=)`: how far the air (and its own growth) bends it, as stiff at each place as its
  temperature there leaves it.

`past` works alone; the other two read the one that goes around their part. Together they settle both ways: a part that
bends turns the air, a part that warms takes less heat and gives way more. All are heavy: `aicad build --level heavy` runs them, and a
settled answer is kept until something it depends on changes.

Pure Python: the kernel side is `aicad.kits.flow.kernel`."""
from dataclasses import dataclass

from aicad.analysis.elements import Sizing
from aicad.analysis.facets import Facet
from aicad.analysis.kits import Code, Solver
from aicad.analysis.field_mesh import FIELD
from aicad.checks import Declaration, Measured, moved
from aicad.core.declaration import check_part
from aicad.core.graph import ModelError
from aicad.core.units import MPa, Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.flow.air import air
from aicad.kits.flow.case import Fluid
from aicad.kits.flow.coupled import AIR, Bends, FlowPast, Grid, HeatInside, Rigid, Unwarmed

_KERNEL = "aicad.kits.flow.kernel.flow_reader"
LAYER = 0.005  # of the inlet's width: the first cell on a wall, unless the grid says


def _celsius(value, what: str, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -200 <= value <= 2000:
        raise ModelError(f"{what} is a temperature (75 * degC), got {value_text(value)}", code="bad-check-args",
                         source=line)
    return float(value)


@dataclass(frozen=True, eq=False)
class FlowAnalysis(Declaration):
    """`flow.past(...)`."""

    measured_by = Measured(f"{_KERNEL}:measure_past")

    inlet: object = None
    outlet: object = None
    speed: Quantity | None = None
    fluid: Fluid | None = None
    temperature: float = 20.0
    walls: float | None = None
    around: tuple = ()
    grid: Grid | None = None
    solid_size: Quantity | None = None
    turbulent: bool = True
    levels = ("heavy",)
    analysis = True
    keyed = False

    def meshes(self) -> tuple:
        return tuple((p, Sizing(size=self.solid_size.value, per_edge=2)) for p in self.around)

    def default_name(self) -> str:
        return f"flow.past({', '.join(p.path.rsplit('.', 1)[-1] for p in self.around)})"


def past(inlet, outlet, *, speed, around, temperature=20.0, walls=None, fluid: Fluid | None = None,
         grid: Grid | None = None, solid_size=None, turbulent: bool = True, name: str | None = None,
         runs_at: str | None = None) -> FlowAnalysis:
    """The fluid (air at `temperature`, unless `fluid` says) that comes in at `speed` over the opening `inlet` and leaves
    at `outlet` (`fluid.opening(port, d)`), past the parts `around`; the other walls at `walls` °C (None: no heat goes
    through them)."""
    line = caller_source()
    speed = require(speed, "speed", "flow.past speed", line)
    if not speed.value > 0:
        raise ModelError(f"flow.past speed is over 0, got {speed}", code="bad-check-args", source=line)
    around = tuple(check_part(p, "flow.past around", line) for p in around)
    if not around:
        raise ModelError("flow.past(around=[self.vane]) names the parts whose load and heat you want",
                         code="bad-check-args", source=line)
    warm = _celsius(temperature, "flow.past temperature", line)
    d = inlet.d.value
    grid = grid or Grid(d / 8, d / 25, d * LAYER / 2)
    size = require(solid_size, "length", "flow.past solid_size", line) if solid_size is not None else d / 25 * mm
    return moved(FlowAnalysis(inlet=inlet, outlet=outlet, speed=speed, fluid=fluid or air(warm), temperature=warm,
                              walls=None if walls is None else _celsius(walls, "flow.past walls", line), around=around,
                              grid=grid, solid_size=size, turbulent=turbulent, name=name, source=line,
                              function="flow.past"), runs_at)


@dataclass(frozen=True, eq=False)
class WarmsAnalysis(Declaration):
    """`flow.warms(part, held=)`."""

    measured_by = Measured(f"{_KERNEL}:measure_warms")

    part: object = None
    held: float = 20.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"flow.warms({self.part.path.rsplit('.', 1)[-1]})"


def warms(part, *, held, name: str | None = None, runs_at: str | None = None) -> WarmsAnalysis:
    """The temperature through `part`, which a `flow.past` of the same checks() goes around, `held` °C where the fluid
    does not reach it."""
    line = caller_source()
    return moved(WarmsAnalysis(part=check_part(part, "flow.warms", line), held=_celsius(held, "flow.warms held", line),
                               name=name, source=line, function="flow.warms"), runs_at)


@dataclass(frozen=True, eq=False)
class BendsOk(Declaration):
    """`flow.bends_ok(part, at_most=, modulus=)`."""

    measured_by = Measured(f"{_KERNEL}:measure_bends")

    part: object = None
    at_most: Quantity | None = None
    modulus: tuple = ()
    poisson: float = 0.35
    drawn: float = 20.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"flow.bends_ok({self.part.path.rsplit('.', 1)[-1]})"


def bends_ok(part, *, at_most, modulus, poisson: float = 0.35, drawn=20.0, name: str | None = None,
             runs_at: str | None = None) -> BendsOk:
    """`part` bends by no more than `at_most` anywhere in the fluid of this checks()' `flow.past`. `modulus` is its
    stiffness, one stress or how it falls with temperature: ((23, 1900 * MPa), (70, 1500 * MPa)), on straight lines
    between. `drawn` °C is what it is drawn at."""
    line = caller_source()
    points = ((_celsius(drawn, "flow.bends_ok drawn", line), modulus),) if isinstance(modulus, Quantity) else modulus
    curve = tuple((_celsius(t, "flow.bends_ok modulus", line), require(e, "stress", "flow.bends_ok modulus", line).value)
                  for t, e in points)
    if not curve or any(e <= 0 for _, e in curve) or any(a >= b for (a, _), (b, _) in zip(curve, curve[1:])):
        raise ModelError(f"flow.bends_ok modulus is stresses over 0 at rising temperatures, like ((23, {1900 * MPa}), "
                         f"(70, {1500 * MPa}))", code="bad-check-args", source=line)
    return moved(BendsOk(part=check_part(part, "flow.bends_ok", line),
                         at_most=require(at_most, "length", "flow.bends_ok at_most", line), modulus=curve,
                         poisson=poisson, drawn=_celsius(drawn, "flow.bends_ok drawn", line), name=name, source=line,
                         function="flow.bends_ok"), runs_at)


def _facet(name: str, per: str, unit: str, means: str, **how) -> Facet:
    return Facet(name, (per,), unit, shape=FIELD, means=means, **how)


KIT = register(Kit(
    name="flow", module=__name__, requires=("fluid", "solid"),
    summary="air or another fluid past parts, solved in detail; what it does to them: push, heat, bending",
    facets=(_facet("load", "part", "N", "the force at each point of a part's mesh; flow.past", mapping="conservative"),
            _facet("heat_in", "part", "W", "the heat into each point of a part's mesh; flow.past", mapping="conservative"),
            _facet("heat_at", "part", "°C", "the temperatures heat_in was solved at; flow.past"),
            Facet("film", ("part",), "W/m²K", means="how fast heat_in falls as a part warms: a guide for a loop, not a "
                                                    "film coefficient to design with; flow.past"),
            _facet("temperature_inside", "part", "°C", "the temperature through a part; flow.warms",
                   fallback=Unwarmed.name, tol=0.5),
            _facet("movement", "part", "mm", "how far each point of a part moves; flow.bends_ok", fallback=Rigid.name,
                   tol=0.01),
            _facet(AIR[0], "part", "m/s", "the fluid's velocity in each cell, on the assembly; flow.past"),
            _facet(AIR[1], "part", "Pa", "the fluid's pressure in each cell; flow.past"),
            _facet(AIR[2], "part", "°C", "the fluid's temperature in each cell; flow.past"),
            _facet(AIR[3], "part", "SI", "the fluid's turbulence in each cell (k, ω, ν_t); flow.past")),
    fallbacks=(Rigid, Unwarmed),
    plugins=(FlowPast, HeatInside, Bends),
    solvers=(Solver(FlowAnalysis, f"{_KERNEL}:past_plugin", writes=FlowPast.writes, plugins=(FlowPast.name,)),
             Solver(WarmsAnalysis, f"{_KERNEL}:warms_plugin", writes=HeatInside.writes, plugins=(HeatInside.name,),
                    declared=True),
             Solver(BendsOk, f"{_KERNEL}:bends_plugin", writes=Bends.writes, plugins=(Bends.name,), declared=True)),
    codes=(Code("bends-too-far", "flow.bends_ok: a part the fluid bends by more than its limit"),
           Code("flow-failed", "flow.past: the flow solver stopped on this case"),
           Code("flow-unsettled", "flow.past: the flow or its forces had not settled in the steps given"),
           Code("no-flow-solver", "flow.past: OpenFOAM is not installed here")),
))


__all__ = ["KIT", "BendsOk", "Fluid", "FlowAnalysis", "Grid", "WarmsAnalysis", "air", "bends_ok", "past", "warms"]
