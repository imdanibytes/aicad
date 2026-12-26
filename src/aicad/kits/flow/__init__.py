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
- `wind(around, speed=, along=, ground=)`: the same in open air: a car on its road, a fin, a mast. It carries no heat.
- `drag_ok(*parts, at_most=)`: how hard the air holds parts back, with its range, and which of their faces it does it on.
- `warms(part, held=)`: the temperature through a part, the places the air does not reach held at `held`.
- `bends_ok(part, at_most=, modulus=)`: how far the air (and its own growth) bends it, as stiff at each place as its
  temperature there leaves it.

`past` and `wind` work alone; the others read the one that goes around their part. Together they settle both ways: a part that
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
from aicad.core.directions import DIRECTIONS
from aicad.core.graph import ModelError
from aicad.core.surroundings import AIRY
from aicad.core.units import MPa, Quantity, is_number, mm, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.flow.air import air
from aicad.kits.flow.case import Fluid
from aicad.kits.flow.foam_run import OPENFOAM
from aicad.kits.flow.coupled import AIR, Bends, FlowPast, Grid, HeatInside, Rigid, Unwarmed, Wind

_KERNEL = "aicad.kits.flow.kernel.flow_reader"


def _celsius(value, what: str, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -200 <= value <= 2000:
        raise ModelError(f"{what} is a temperature (75 * degC), got {value_text(value)}", code="bad-check-args",
                         source=line)
    return float(value)


def _over_nothing(value, dim: str, what: str, line) -> Quantity:
    value = require(value, dim, what, line)
    if not value.value > 0:
        raise ModelError(f"{what} is over 0, got {value}", code="bad-check-args", source=line)
    return value


@dataclass(frozen=True, eq=False)
class AirAnalysis:
    """What the declarations of a fluid past the parts `around` share: `flow.past(...)` between openings, `flow.wind(...)` in
    the open."""

    around: tuple = ()
    speed: Quantity | None = None
    fluid: Fluid | None = None  # None: what the design stands in
    temperature: float | None = None  # °C; None: as warm as that
    turbulent: bool = True
    turbulence: float = 0.05
    eddies: Quantity | None = None
    grid: Grid | None = None
    solid_size: Quantity | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False
    surrounded_by = (AIRY,)

    def meshes(self) -> tuple:
        size = {} if self.solid_size is None else {"size": self.solid_size.value}
        return tuple((p, Sizing(**size, per_edge=2)) for p in self.around)

    def default_name(self) -> str:
        return f"{self.function}({', '.join(p.path.rsplit('.', 1)[-1] for p in self.around)})"


def _stream(what: str, line, *, around, speed, fluid, temperature, turbulent, turbulence, eddies, grid, solid_size) -> dict:
    """What `past` and `wind` are both told, checked."""
    around = tuple(check_part(p, f"{what} around", line) for p in around)
    if not around:
        raise ModelError(f"{what}(around=[self.vane]) names the parts whose load you want", code="bad-check-args",
                         source=line)
    if not is_number(turbulence) or not 0 < turbulence < 1:
        raise ModelError(f"{what} turbulence is the share of its speed the fluid comes in shaking by (0.05), got "
                         f"{value_text(turbulence)}", code="bad-check-args", source=line)
    return dict(around=around, speed=_over_nothing(speed, "speed", f"{what} speed", line), fluid=fluid,
                temperature=None if temperature is None else _celsius(temperature, f"{what} temperature", line),
                turbulent=turbulent, turbulence=float(turbulence), grid=grid,
                eddies=None if eddies is None else _over_nothing(eddies, "length", f"{what} eddies", line),
                solid_size=None if solid_size is None else _over_nothing(solid_size, "length", f"{what} solid_size", line),
                source=line, function=what)


@dataclass(frozen=True, eq=False)
class FlowAnalysis(AirAnalysis, Declaration):
    """`flow.past(...)`."""

    measured_by = Measured(f"{_KERNEL}:measure_past")

    inlet: object = None
    outlet: object = None
    walls: float | None = None


def past(inlet, outlet, *, speed, around, temperature=None, walls=None, fluid: Fluid | None = None,
         grid: Grid | None = None, solid_size=None, turbulent: bool = True, turbulence: float = 0.05, eddies=1 * mm,
         name: str | None = None, runs_at: str | None = None) -> FlowAnalysis:
    """The fluid (the air the design stands in, at `temperature` °C, unless `fluid` says; 20 where nothing says) that comes in at `speed` over the opening `inlet` and leaves
    at `outlet` (`fluid.opening(port, d)`), past the parts `around`; the other walls at `walls` °C (None: no heat goes
    through them). It comes in shaking by `turbulence`, a share of its speed, in eddies of `eddies`."""
    line = caller_source()
    d = inlet.d.value
    told = _stream("flow.past", line, around=around, speed=speed, fluid=fluid, temperature=temperature, turbulent=turbulent,
                   turbulence=turbulence, eddies=eddies, grid=grid,
                   solid_size=d / 25 * mm if solid_size is None else solid_size)
    return moved(FlowAnalysis(**told, inlet=inlet, outlet=outlet, walls=None if walls is None else _celsius(walls, "flow.past walls", line),
                              name=name), runs_at)


@dataclass(frozen=True, eq=False)
class WindAnalysis(AirAnalysis, Declaration):
    """`flow.wind(...)`."""

    measured_by = Measured(f"{_KERNEL}:measure_wind")

    along: str = "+x"
    ground: str | None = None
    ground_moves: bool = True


def wind(around, *, speed, along: str = "+x", ground: str | None = None, ground_moves: bool = True, temperature=None,
         fluid: Fluid | None = None, grid: Grid | None = None, solid_size=None, turbulent: bool = True,
         turbulence: float = 0.005, eddies=None, name: str | None = None, runs_at: str | None = None) -> WindAnalysis:
    """Open air (what the design stands in, at `temperature` °C where a sim does not say, unless `fluid` does; 20 where nothing says) that blows at `speed` along the assembly's `along` past the parts
    `around`, and past every other part of it. `ground` ("-z") is the side a flat ground is on, touching the lowest part: it
    goes by with the air, as under a car that drives, or with `ground_moves=False` stands still with the parts, as in a wind
    tunnel. The air comes in shaking by `turbulence`, a share of its speed, in eddies of `eddies` (a thirtieth of the
    parts' width). All of it is as warm as the parts: it carries no heat."""
    line = caller_source()
    for what, side in (("along", along), *(() if ground is None else (("ground", ground),))):
        if side not in DIRECTIONS:
            raise ModelError(f"flow.wind {what} is one of {', '.join(DIRECTIONS)}, got {value_text(side)}",
                             code="bad-check-args", source=line)
    if ground is not None and ground[1] == along[1]:
        raise ModelError(f"flow.wind: the wind blows along the ground, not {along} at a ground on the side {ground}",
                         code="bad-check-args", source=line)
    told = _stream("flow.wind", line, around=around, speed=speed,
                   fluid=fluid, temperature=temperature, turbulent=turbulent,
                   turbulence=turbulence, eddies=eddies, grid=grid, solid_size=solid_size)
    return moved(WindAnalysis(**told, along=along, ground=ground, ground_moves=ground_moves, name=name), runs_at)


@dataclass(frozen=True, eq=False)
class DragOk(Declaration):
    """`flow.drag_ok(*parts, at_most=)`."""

    measured_by = Measured(f"{_KERNEL}:measure_drag")

    parts: tuple = ()
    at_most: Quantity | float | None = None
    area: Quantity | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def depends_on(self, declared) -> tuple:
        """The fluid that goes around all of its parts."""
        return tuple(d for d in declared if isinstance(d, AirAnalysis)
                     and all(any(p is q for q in d.around) for p in self.parts))

    def default_name(self) -> str:
        return f"flow.drag_ok({', '.join(p.path.rsplit('.', 1)[-1] for p in self.parts)})"


def drag_ok(*parts, at_most, area=None, name: str | None = None, runs_at: str | None = None) -> DragOk:
    """The fluid of this checks()' `flow.wind` or `flow.past` holds `parts` back, all together, by no more than `at_most`:
    a force (250 * N), or a drag coefficient (0.3) on `area`, what they show the wind. The whole range of the answer must be
    within it."""
    line = caller_source()
    if not parts:
        raise ModelError("flow.drag_ok(self.body, at_most=250 * N) names the parts", code="bad-check-args", source=line)
    if is_number(at_most) and not (at_most > 0 and area is not None):
        raise ModelError("flow.drag_ok at_most is a force (250 * N), or a coefficient over 0 with the area= it is on",
                         code="bad-check-args", source=line)
    return moved(DragOk(parts=tuple(check_part(p, "flow.drag_ok", line) for p in parts),
                        at_most=float(at_most) if is_number(at_most) else
                        _over_nothing(at_most, "force", "flow.drag_ok at_most", line),
                        area=None if area is None else _over_nothing(area, "area", "flow.drag_ok area", line),
                        name=name, source=line, function="flow.drag_ok"), runs_at)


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
    facets=(_facet("load", "part", "N", "the force at each point of a part's mesh; flow.past, flow.wind", mapping="conservative"),
            Facet("push", ("part",), "N", shape="vec3", means="the fluid's whole force on a part; flow.past, flow.wind"),
            Facet("rub", ("part",), "N", shape="vec3", means="what of push is the fluid's rub along the part; flow.past, "
                                                             "flow.wind"),
            _facet("pressure_on", "part", "N/mm²", "the fluid's pressure on each face of a part's mesh; flow.past, flow.wind"),
            _facet("rub_on", "part", "N/mm²", "the fluid's rub on each face of a part's mesh; flow.past, flow.wind"),
            _facet("heat_in", "part", "W", "the heat into each point of a part's mesh; flow.past", mapping="conservative"),
            _facet("heat_at", "part", "°C", "the temperatures heat_in was solved at; flow.past"),
            Facet("film", ("part",), "W/m²K", means="how fast heat_in falls as a part warms: a guide for a loop, not a "
                                                    "film coefficient to design with; flow.past"),
            _facet("temperature_inside", "part", "°C", "the temperature through a part; flow.warms",
                   fallback=Unwarmed.name, tol=0.5),
            _facet("movement", "part", "mm", "how far each point of a part moves; flow.bends_ok", fallback=Rigid.name,
                   tol=0.01),
            _facet(AIR[0], "part", "m/s", "the fluid's velocity in each cell, on the assembly; flow.past, flow.wind"),
            _facet(AIR[1], "part", "Pa", "the fluid's pressure in each cell; flow.past, flow.wind"),
            _facet(AIR[2], "part", "°C", "the fluid's temperature in each cell; flow.past"),
            _facet(AIR[3], "part", "SI", "the fluid's turbulence in each cell (k, ω, ν_t); flow.past, flow.wind")),
    fallbacks=(Rigid, Unwarmed),
    plugins=(FlowPast, Wind, HeatInside, Bends),
    solvers=(Solver(FlowAnalysis, f"{_KERNEL}:past_plugin", writes=FlowPast.writes, plugins=(FlowPast.name,)),
             Solver(WindAnalysis, f"{_KERNEL}:wind_plugin", writes=Wind.writes, plugins=(Wind.name,)),
             Solver(WarmsAnalysis, f"{_KERNEL}:warms_plugin", writes=HeatInside.writes, plugins=(HeatInside.name,),
                    declared=True),
             Solver(BendsOk, f"{_KERNEL}:bends_plugin", writes=Bends.writes, plugins=(Bends.name,), declared=True)),
    codes=(Code("bends-too-far", "flow.bends_ok: a part the fluid bends by more than its limit"),
           Code("too-fast-to-solve", "flow.past, flow.wind: air past 0.3 of the speed of sound, where it is squeezed"),
           Code("too-much-drag", "flow.drag_ok: parts the fluid holds back by more than their limit")),
    programs=(OPENFOAM,),
))


__all__ = ["KIT", "BendsOk", "DragOk", "Fluid", "FlowAnalysis", "Grid", "WarmsAnalysis", "WindAnalysis", "air", "bends_ok",
           "drag_ok", "past", "warms", "wind"]
