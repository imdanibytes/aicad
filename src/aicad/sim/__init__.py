"""Simulation mode: probes read over a sweep (`aicad sim`).

A probe is a named reading of the model as built: an outlet pressure, a leaf's peak strain, a jaw gap, a spring's
force. A part declares its probes in `probes()`, as it declares its checks in `checks()`, and they are never a pass
or a fail:

    from aicad import Assembly, Pressure, sim

    class Regulator(Assembly):
        inlet: Pressure = 3 * bar  # the tap's pressure: a param, so a sweep can vary it

        def probes(self):
            yield sim.probe("outlet pressure", self.set_point(self.inlet))
            yield sim.probe("spring force", SPRING.force(CLOSED * mm))

`aicad sim TARGET --sweep inlet=3bar..8bar --steps 11` then builds the model at each value of the swept param (through
the build cache, so a step that changes one part rebuilds that part alone), reads every probe and each
`--measure` expression (any `aicad measure` expression: `distance(a, b)`, `volume(x)`) at each step, and writes the
table as `<out>/sim/<part>-<param>.csv` and `.json` and a chart, `.svg` and `.png`: one panel for each unit, the
probes sharing a unit drawn together. `--checks` runs the model's checks at every step too: a step whose checks
fail is marked on the chart and counted in the table, so a curve shows where the design stops holding.

What a sweep varies is a param: a pose (a flexure's `travel`, a chair's `fold`), a load (`Force`, `Pressure`,
`Torque` params: `inlet: Pressure = 3*bar`, overridden `-o inlet=45psi`), or a size (`wall: Length`). Each step is a
solved state of the model, quasi-static: there is no time-stepping, inertia or flow simulation, and only what a kit
or a part's own arithmetic computes is read (the flex kit's leaves are solved as co-rotational beams, the valve's
set point is a force balance). Kits give ready probes: `flex.probes(self)`, each leaf's peak stress and strain, the
drive's force and the jaws' gap at the pose built.

Pure Python: never imports OCP or `aicad.kernel` at import time."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, _symbol, value_text
from aicad.errors import caller_source

__all__ = ["Probe", "probe", "read_probes", "sim_text"]


@dataclass(frozen=True)
class Probe:
    """One reading: its `name`, its `value` (a float in its `unit`; a quantity's own unit, `MPa` for a stress), the
    quantity's `dim` (None for a plain number) and the `source` line that declared it. `path` is the part whose
    `probes()` yielded it (set as it is read)."""

    name: str
    value: float
    unit: str = ""
    dim: str | None = None
    source: str | None = None
    path: str = ""


def probe(name: str, value, *, unit: str | None = None) -> Probe:
    """A probe of a part's `probes()`: a reading named `name`, `value` a Quantity (its unit kept: `3.2*N` reads in N,
    a pressure in MPa; `unit=` one of its override units reads it in that: `unit="bar"`) or a plain number, whose
    `unit=` names it (`unit="%"` for a strain, `""` for a ratio)."""
    source = caller_source()
    if not isinstance(name, str) or not name.strip():
        raise ModelError(f"sim.probe needs a non-empty name, got {value_text(name)}", code="bad-probe", source=source)
    if isinstance(value, Quantity):
        if unit is None:
            number, unit_text, dim = float(value.value), _symbol(value.dim, ascii_=False), value.dim
        else:
            from aicad.profile import _UNIT

            to = _UNIT.get(unit)
            if to is None or to.dim != value.dim:
                known = ", ".join(u for u, q in _UNIT.items() if q.dim == value.dim) or "none"
                raise ModelError(f"sim.probe {name!r}: {value} reads in {_symbol(value.dim)} or, with unit=, one of "
                                 f"its units ({known}); got unit={unit!r}", code="bad-probe", source=source)
            number, unit_text, dim = float(value.value / to.value), unit, value.dim
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        number, unit_text, dim = float(value), unit or "", None
    else:
        raise ModelError(f"sim.probe {name!r} reads a quantity (3.2*N) or a number (with unit=), got "
                         f"{value_text(value)}", code="bad-probe", source=source)
    if not math.isfinite(number):
        raise ModelError(f"sim.probe {name!r} is not a finite number ({number})", code="bad-probe", source=source)
    return Probe(name.strip(), number, unit_text, dim, source)


def _walk(node):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def read_probes(built, profile=None) -> tuple[list[Probe], list[dict]]:
    """`(probes, errors)`: every part's `probes()` in the evaluated tree `built`, parent before children, each probe
    with its part's `path`; a `probes()` that raises, or yields what is not a probe, is an error `{"path", "code",
    "message", "source"}` and its part's probes before it are kept. Read as `checks()` is (`mass()` and `part.mass`
    work, under the build's profile)."""
    from aicad.check_run import CheckRun, running
    from aicad.checks import _CHECKING
    from aicad.errors import AicadError
    from aicad.kernel.mass import MassReader
    from aicad.profile import Profile, using

    profile = profile if profile is not None else Profile()
    probes, errors = [], []
    with using(profile), running(CheckRun(mass=MassReader(built, profile))):
        for node in _walk(built):
            part = node.part
            token = _CHECKING.set(part)
            try:
                made = part.probes()
                for p in () if made is None else [made] if isinstance(made, Probe) else made:
                    if not isinstance(p, Probe):
                        errors.append({"path": part.path, "code": "bad-probe", "source": None,
                                       "message": f"probes() yields sim.probe(...)s, got {value_text(p)}"})
                        continue
                    probes.append(Probe(p.name, p.value, p.unit, p.dim, p.source, part.path))
            except AicadError as err:
                errors.append({"path": part.path, "code": err.code, "message": err.message,
                               "source": getattr(err, "source", None)})
            except Exception as err:  # builtin-ok: the user's probes() failing is a row of the sweep, not a crash
                errors.append({"path": part.path, "code": "probe-failed", "source": None,
                               "message": f"probes() raised {type(err).__name__}: {err}"})
            finally:
                _CHECKING.reset(token)
    return probes, errors


def sim_text() -> str:
    """`aicad help sim` (MCP aicad://reference/sim): simulation mode."""
    return "\n".join([
        "Simulation mode: probes read over a sweep of one param, a table and a chart.",
        "",
        "Probes: a part's probes() yields readings, never a pass or a fail (as checks() yields checks):",
        "  from aicad import Pressure, sim",
        "  inlet: Pressure = 3*bar                        a load is a param: Force, Pressure, Torque (and Length, Angle)",
        "  def probes(self):",
        "      yield sim.probe(\"outlet pressure\", p2)      a quantity reads in its own unit (a pressure in MPa)",
        "      yield sim.probe(\"outlet\", p2, unit=\"bar\")   or in one of its units: bar, psi, kPa, kN, Nm, ...",
        "      yield sim.probe(\"strain\", 0.4, unit=\"%\")    a plain number names its unit",
        "      yield from flex.probes(self)                 a kit's: each leaf's stress and strain, the drive, the jaws",
        "  They run after the build, as checks() do (mass() works), and only when aicad sim asks.",
        "",
        "The sweep: aicad sim TARGET --sweep KEY=START..STOP [--steps N]  (or KEY=V1,V2,..., catalog items too)",
        "  aicad sim parts/valve.py --sweep inlet=1bar..8bar --steps 15",
        "  aicad sim parts/gripper.py --sweep travel=-2.4mm..2.4mm --steps 13",
        "  KEY is an override's (-o): a pose (travel, fold), a load (inlet) or a size (wall); other -o's hold still.",
        "  Each step is a build through the cache (a part the value does not reach is a hit), then every probe;",
        "  --probe PREFIX,... keeps some, --measure EXPR adds an aicad measure expression read at each step",
        "  (distance(a, b), volume(x), x.mass: one number with a unit), --checks runs the checks at each step",
        "  (a step whose checks fail is shaded on the chart and counted in the table; slower).",
        "  Writes <out>/sim/<file>-<key>.csv (a row a step, a column a reading, its unit in the header), .json",
        "  (schema 1: series, steps, each step's errors and check verdicts), .svg and .png (a panel per unit, the",
        "  readings sharing a unit drawn together; never two y axes). Exit 1 when a step's build or a probe failed.",
        "",
        "What it is not: each step is a solved, quasi-static state of the model. There is no time-stepping,",
        "inertia, flow or heat: a reading is what the model's own arithmetic or a kit's solver computes (the flex",
        "kit's co-rotational beams, the valve's force balance). Temperature is not a param kind yet.",
    ])
