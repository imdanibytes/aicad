"""The propeller kit, `from aicad.kits import propeller`: a propeller worked out from the thrust it must give, and checked on
its motor.

    BLADES = propeller.shape(thrust=3.4 * N, diameter=254 * mm, speed=5000 * rpm)
    MOTOR = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.4 * A, 9857 * rpm), most=17 * A)

    class Rotor(Assembly):
        def build(self):
            self.prop = propeller.Propeller(shape=BLADES, hole=6 * mm)
        def checks(self):
            on = dict(motor=MOTOR, volts=(14 * V, 16.8 * V))
            yield propeller.flies_ok(self.prop, **on, thrust=3.4 * N, reserve=1.5)
            yield propeller.blades_ok(self.prop, **on, margin=3)

`shape` gives the blade that wastes least for a thrust, a diameter and a speed; `Propeller` is its body; `flies_ok` says how
fast it turns and what it draws to hover, and what the motor can get out of it flat out; `blades_ok` holds the blade's stress.
Its answers are ranges, as wide as the sums were out on propellers and drones measured in a wind tunnel.

Pure Python: the kernel side is `aicad.kits.propeller.kernel`."""
from dataclasses import dataclass

from aicad.analysis.facets import Reader
from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.surroundings import AIRY, Surroundings
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.propeller.blade_shape import BladeShape, shaped
from aicad.kits.propeller.flying import Motor
from aicad.kits.propeller.propeller_part import Propeller


def _bad(message: str, line) -> ModelError:
    return ModelError(message, code="bad-check-args", source=line)


def _number(value, what: str, least: float, most: float, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not least <= value <= most:
        raise _bad(f"{what} is a number from {least:g} to {most:g}, got {value_text(value)}", line)
    return float(value)


def shape(*, thrust, diameter, speed, blades: int = 2, hub=None, lift: float = 0.7, thick=(0.16, 0.09), edge=0.6 * mm,
          climb=None, air=Surroundings(), clockwise: bool = False) -> BladeShape:
    """The blades that give `thrust` at `speed`, wasting least, in still air or climbing at `climb`. `lift`: the lift
    coefficient every section works at; less makes wider blades with more in hand before they stall. `thick`: how thick the
    sections are at the hub and at the tip, shares of their width. `edge`: how thick the trailing edge is left, for the
    process that makes it. `hub`: its diameter (a tenth of the propeller's, 14mm at least). `air`: what it is drawn for, Earth's
    at sea level unless said (`Surroundings(planet="mars")`); the checks work it in the air it is run in."""
    line, where = caller_source(), "propeller.shape"
    push, across, turns, tail = (require(v, dim, f"{where} {name}", line).value for v, dim, name in (
        (thrust, "force", "thrust"), (diameter, "length", "diameter"), (speed, "angular speed", "speed"), (edge, "length", "edge")))
    middle = max(across / 10, 14.0) if hub is None else require(hub, "length", f"{where} hub", line).value
    up = 0.0 if climb is None else require(climb, "speed", f"{where} climb", line).value / 1000
    if not isinstance(air, Surroundings):
        raise _bad(f"{where}(air=) is Surroundings(altitude=3000 * m), got {value_text(air)}", line)
    if isinstance(blades, bool) or not isinstance(blades, int) or not 2 <= blades <= 8:
        raise _bad(f"{where}(blades=) is a whole number from 2 to 8, got {value_text(blades)}", line)
    if min(push, across, turns, tail) <= 0 or up < 0 or not 0 < middle < across / 2:
        raise _bad(f"{where} takes a thrust, a diameter, a speed and an edge over 0, climb= of 0 or more and a hub under half "
                   f"the diameter", line)
    try:
        root, tip = (float(t) for t in thick)
    except (TypeError, ValueError):
        root = tip = 0.0
    if not all(0.06 <= t <= 0.2 for t in (root, tip)):
        raise _bad(f"{where}(thick=) is two shares of the chord from 0.06 to 0.2, at the hub and the tip: (0.16, 0.09)", line)
    return shaped(thrust=push, diameter=across, hub=middle, blades=blades, rpm=turns, climb=up,
                  air=air.air_past(across / 10000), lift=_number(lift, f"{where} lift", 0.2, 1.0, line),
                  thicks=(root, tip), edge=tail, clockwise=bool(clockwise))


@dataclass(frozen=True, eq=False)
class OnMotor:
    """What both checks ask of: a `prop` on its `motor`, at the battery's `volts` (least, most)."""

    prop: object = None
    motor: object = None
    volts: tuple = ()
    keyed = False
    surrounded_by = (AIRY,)

    def facet_reads(self) -> tuple:
        return tuple((f, self.prop) for f in ("strength", "modulus"))


@dataclass(frozen=True, eq=False)
class FliesOk(OnMotor, Declaration):
    """`propeller.flies_ok(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.propeller.kernel.propeller_measured:measure_flies")
    scope = "assembly"  # it reads what stands in the propeller's air

    thrust: float = 0.0
    reserve: float = 2.0
    alone: bool = False

    def default_name(self) -> str:
        return f"propeller.flies_ok({self.prop.name})"


@dataclass(frozen=True, eq=False)
class BladesOk(OnMotor, Declaration):
    """`propeller.blades_ok(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.propeller.kernel.propeller_measured:measure_blades")
    scope = "part"

    margin: float = 3.0

    def default_name(self) -> str:
        return f"propeller.blades_ok({self.prop.name})"


def _on_motor(where: str, prop, motor, volts, line) -> dict:
    if not isinstance(prop, Propeller):
        raise _bad(f"{where} takes a propeller.Propeller (self.prop), got {value_text(prop)}", line)
    if not isinstance(motor, Motor):
        raise _bad(f"{where}(motor=) takes a propeller.Motor(...), got {value_text(motor)}", line)
    pair = volts if isinstance(volts, tuple) and len(volts) == 2 else (volts, volts)
    given = tuple(require(v, "voltage", f"{where} volts", line).value for v in pair)
    if not motor.loses * motor.idle < given[0] <= given[1]:
        raise _bad(f"{where}(volts=) is the battery's voltage, nearly flat and fully charged: (14 * V, 16.8 * V)", line)
    return {"prop": prop, "motor": motor, "volts": given}


def flies_ok(prop, *, motor, volts, thrust, reserve: float = 2.0, alone: bool = False,
             name: str | None = None, runs_at: str | None = None) -> FliesOk:
    """`prop` on its `motor` and a battery of `volts`, nearly flat and fully charged, `(14 * V, 16.8 * V)`. Flat out it gives
    `reserve` times `thrust` on the nearly flat one, at the low end of its range; on the full one the motor takes no more than
    its `most` amps, at the high end, and the tips stay under 0.7 of the speed of sound. `thrust` is one propeller's share of
    the drone's weight. What stands in the propeller's air, in the assembly whose `checks()` this is in, takes some of its lift, so declare
    it on the one that holds the arms and the body; `alone`: nothing does, as on a thrust stand. It says the speed, the power and the throttle it hovers at."""
    line, where = caller_source(), "propeller.flies_ok"
    push: Quantity = require(thrust, "force", f"{where} thrust", line)
    if not push.value > 0:
        raise _bad(f"{where}(thrust=) is a force over 0, one propeller's share of the weight", line)
    return moved(FliesOk(**_on_motor(where, prop, motor, volts, line), thrust=push.value,
                         reserve=_number(reserve, f"{where} reserve", 1.0, 20.0, line), alone=bool(alone), name=name,
                         source=line, function=where), runs_at)


def blades_ok(prop, *, motor, volts, margin: float = 3.0, name: str | None = None, runs_at: str | None = None) -> BladesOk:
    """`prop`'s blades, as fast as its `motor` can turn them on a fully charged battery (`volts`, as `flies_ok`'s), keep
    their highest stress under their material's strength by `margin`: the spin's pull and the air's bending together. It says
    how far the tips move and twist, and how the blades ring. The corner where a blade meets the hub is not read."""
    line, where = caller_source(), "propeller.blades_ok"
    return moved(BladesOk(**_on_motor(where, prop, motor, volts, line),
                          margin=_number(margin, f"{where} margin", 1.0, 50.0, line), name=name, source=line,
                          function=where), runs_at)


KIT = register(Kit(
    name="propeller", module=__name__, requires=("aero",),
    summary="propellers: blades from the thrust, the diameter and the speed, and checks of thrust, motor current and strength",
    codes=(Code("propeller-thrust", "propeller.flies_ok: too little thrust flat out", analysis_only=False),
           Code("propeller-current", "propeller.flies_ok: more current than the motor bears", analysis_only=False),
           Code("propeller-tip-speed", "propeller.flies_ok: tips too fast for the sums, and loud", analysis_only=False),
           Code("propeller-thin-air", "propeller.flies_ok: air too thin, or blades too small and slow, for its sums", analysis_only=False),
           Code("propeller-stress", "propeller.blades_ok: the blades are stressed past their margin", analysis_only=False),
           Code("propeller-unsolved", "a propeller check found no steady state: the blades flutter, or are blown through",
                analysis_only=False)),
    readers=(Reader("propeller.flies_ok, propeller.blades_ok", ("strength[part]", "modulus[part]"),
                    "its blades' strength over margin=, and how far they twist under load",
                    ("aicad.kits.propeller.kernel.propeller_measured",)),),
))

__all__ = ["KIT", "BladeShape", "BladesOk", "FliesOk", "Motor", "Propeller", "blades_ok", "flies_ok", "shape"]
