"""A propeller on its motor: how fast it turns to give a thrust, and how fast the motor can turn it on a battery's volts, the blade
twisting as it is loaded.

Every answer is a `Reckoned`: `least`, `likely` and `most`, over the two states of the air the sections are read in and how far
the sums were out on propellers that were measured (`blade_air.THRUST_RATIO`, `POWER_RATIO`), `alone` or on a drone (`ON_A_DRONE`). SI units but for rpm. Pure Python:
never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError
from aicad.core.units import require
from aicad.errors import caller_source
from aicad.kits.aero.air_state import AirState
from aicad.kits.aero.wing_sections import AIR_ROUGH, AIR_SMOOTH
from aicad.kits.propeller.blade_air import ON_A_DRONE, POWER_RATIO, THRUST_RATIO, blow
from aicad.kits.propeller.blade_bend import BladeBeam, Matter, twisted

SETTLED = 1e-4
TRIES = 40


class Motor:
    """`propeller.Motor(kv, idle=, full=, most=, name=, source=)`: a brushless motor with its speed controller, by its maker's
    figures. `kv`: rpm per volt; `idle`: the current it takes with nothing on it; `most`: the most current it bears for as
    long as the check asks. `full`: `(volts, amps, rpm)`, the full-throttle row of the maker's thrust table with a propeller near
    this one. That row, not the winding's resistance, says how much speed the motor loses under load: the resistance alone
    leaves out the controller and the winding's inductance, and promised 19% more speed on the motor it was tried on."""

    def __init__(self, kv, *, idle, full, most, name: str = "motor", source: str = ""):
        line = caller_source()
        if isinstance(kv, bool) or not isinstance(kv, (int, float)) or not kv > 0:
            raise ModelError("propeller.Motor(kv) is its rpm per volt, a number: 920", code="bad-feature-args", source=line)
        try:
            volts, amps, rpm = full
        except (TypeError, ValueError):
            raise ModelError("propeller.Motor(full=) is its maker's full-throttle row, (volts, amps, rpm): "
                             "(16 * V, 16.4 * A, 9857 * rpm)", code="bad-feature-args", source=line) from None
        self.kv = float(kv)
        self.idle = require(idle, "current", "propeller.Motor idle", line).value
        self.most = require(most, "current", "propeller.Motor most", line).value
        volts = require(volts, "voltage", "propeller.Motor full volts", line).value
        amps = require(amps, "current", "propeller.Motor full amps", line).value
        turns = require(rpm, "angular speed", "propeller.Motor full rpm", line).value
        if not amps > self.idle >= 0 or not self.most > 0 or not 0 < turns < volts * self.kv:
            raise ModelError(f"propeller.Motor: at full throttle it takes more than its idle current and turns slower than "
                             f"kv x volts, {volts * self.kv:.0f}rpm", code="bad-feature-args", source=line)
        self.loses = (volts - turns / self.kv) / amps  # ohms
        self.per_amp = 30 / math.pi / self.kv  # N·m
        self.name, self.source = name, source

    def __repr__(self) -> str:
        return f"Motor({self.name}, {self.kv:g}rpm/V, {self.idle:g}A idle, {self.most:g}A most, {self.loses:.3g} ohm)"

    def amps(self, torque: float) -> float:
        return torque / self.per_amp + self.idle

    def volts(self, torque: float, rpm: float) -> float:
        return rpm / self.kv + self.loses * self.amps(torque)


@dataclass(frozen=True)
class Reckoned:
    least: float
    likely: float
    most: float

    def __str__(self) -> str:
        return f"{self.likely:.3g} ({self.least:.3g} to {self.most:.3g})"


def _range(values) -> Reckoned:
    """Of `(least, likely, most)` in any order, one for each state of the air."""
    values = np.array(values)
    return Reckoned(float(values.min()), float(values[:, 1].mean()), float(values.max()))


@dataclass(eq=False)
class TurningBlade:
    """A blade that turns, `matter` its material: loads at any speed with the twist they give it."""

    blade: object
    matter: Matter
    air: AirState
    climb: float = 0.0

    def __post_init__(self):
        self.beam = BladeBeam.of(self.blade)

    def loaded(self, rpm: float, state: int, twist=None) -> tuple:
        """`(blown, twist)` settled together at `rpm`, from the `twist` (rad at the rings) of a speed near it."""
        twist = np.zeros(len(self.beam.radii)) if twist is None else twist
        for tries in range(TRIES):
            blown = blow(self.blade, rpm, self.air, state, climb=self.climb, twist=twist)
            now, _ = twisted(self.beam, blown, rpm, self.matter)
            if np.abs(now - twist).max() < 10 * SETTLED:
                return blown, now
            twist = (twist + now) / 2 if tries > 5 else now
        raise ModelError(f"propeller: at {rpm:.0f}rpm the blade's twist and the air's push on it do not settle: it flutters or "
                         f"twists off; a stiffer material or a thicker blade", code="propeller-unsolved")

    def at_speed(self, find, start: float, state: int) -> tuple:
        """`(rpm, blown, twist)` where `find(blown, rpm)` gives the speed it is at already."""
        rpm, twist = start, None
        for tries in range(TRIES):
            blown, twist = self.loaded(rpm, state, twist)
            now = find(blown, rpm)
            if abs(now - rpm) < SETTLED * rpm:
                return now, blown, twist
            rpm = (rpm + now) / 2 if tries > 8 else now
        raise ModelError("propeller: no steady speed was found", code="propeller-unsolved")


@dataclass(eq=False)
class Hover:
    """Giving a set thrust: `rpm`, the `watts` and `amps` drawn from the battery, `throttle` (a share of its volts), and `per_watt`
    (N/W)."""

    rpm: Reckoned
    watts: Reckoned
    amps: Reckoned
    throttle: Reckoned


@dataclass(eq=False)
class FlatOut:
    """At full throttle, nothing in the propeller's air: `rpm`, `thrust` (N), the motor's `amps`, and `tip`, the tip's speed as a share of sound's; `turning`, the
    `Blown` and speed of the fastest case, which loads the blade most, and `twist`, its tip's then (deg, nose up)."""

    rpm: Reckoned
    thrust: Reckoned
    amps: Reckoned
    tip: float
    turning: tuple
    twist: float


def _ratios(alone: bool) -> tuple:
    """`(thrust, power)` measured over reckoned: the worst for the motor, as reckoned, and the best."""
    return (THRUST_RATIO[0] if alone else ON_A_DRONE, POWER_RATIO[1]), (1.0, 1.0), (THRUST_RATIO[1], POWER_RATIO[0])


def hovering(prop: TurningBlade, motor: Motor, volts: float, thrust: float, *, alone: bool) -> Hover:
    found = []
    for state in (AIR_ROUGH, AIR_SMOOTH):
        rows, start = [], 5000.0
        for lifts, takes in _ratios(alone):
            rpm, blown, _ = prop.at_speed(lambda b, n: n * math.sqrt(thrust / max(b.thrust * lifts, thrust / 25)), start, state)
            start, torque = rpm, blown.torque * takes
            at = motor.volts(torque, rpm)
            rows.append((rpm, at * motor.amps(torque), at * motor.amps(torque) / volts, at / volts))
        found.append(np.array(rows))
    return Hover(*(_range([rows[:, k] for rows in found]) for k in range(4)))


def flat_out(prop: TurningBlade, motor: Motor, volts: float) -> FlatOut:
    found, fastest = [], None
    for state in (AIR_ROUGH, AIR_SMOOTH):
        rows, start = [], 0.7 * motor.kv * volts
        for lifts, takes in _ratios(alone=True):
            def reached(blown, n, takes=takes):
                # volts = n / kv + loses (k n² / per_amp + idle), k the torque it takes now over n²
                a, b = motor.loses * blown.torque * takes / n**2 / motor.per_amp, 1 / motor.kv
                left = volts - motor.loses * motor.idle
                return 2 * left / (b + math.sqrt(b * b + 4 * a * left))
            rpm, blown, twist = prop.at_speed(reached, start, state)
            start = rpm
            rows.append((rpm, blown.thrust * lifts, motor.amps(blown.torque * takes)))
            if fastest is None or rpm > fastest[1]:
                fastest = blown, rpm, float(np.degrees(twist[-1]))
        found.append(np.array(rows))
    rpm, thrust, amps = (_range([rows[:, k] for rows in found]) for k in range(3))
    tip = math.hypot(rpm.most * math.pi / 30 * prop.blade.diameter / 2000, prop.climb) / prop.air.sound
    return FlatOut(rpm, thrust, amps, tip, fastest[:2], fastest[2])


__all__ = ["FlatOut", "Hover", "Motor", "Reckoned", "TurningBlade", "flat_out", "hovering"]
