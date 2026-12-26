"""A planetary stage's loads, its ring held and its sun driven: `PlanetStage`, the torques and speeds of
its parts, which `PlanetaryLoss` (`gear_loss`) and `PlanetaryRating` (`rating`) both read. Pure Python, never imports OCP."""
import math

from aicad.core.units import N, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.spec import GearError

__all__ = ["PlanetStage"]


class PlanetStage:
    """`planets` planets between a sun driven with `torque` at `speed` and a held ring, sharing the load evenly:
    `sun_planet` and `planet_ring`, a `mech.Planetary`'s or two Meshes of your own. The teeth and the planets' bearings
    work at their speeds about the carrier, not about the housing: a sun turning n meshes at n (1 - 1/ratio).

    `carrier_torque`, `carrier_speed`, `ring_torque`: before losses. `sun_speed`, `planet_speed`: about the carrier.
    `each_sun_torque`, `each_planet_torque`: at one mesh. `pull`: one planet's bearing load, the carrier's pull and what
    the two meshes' pushes toward the planet's axis leave."""

    def __init__(self, sun_planet: Mesh, planet_ring: Mesh, *, planets: int, torque, speed, what: str):
        source = caller_source()
        if not (isinstance(sun_planet, Mesh) and isinstance(planet_ring, Mesh) and planet_ring.internal
                and not (sun_planet.internal or sun_planet.rack)
                and sun_planet.b.teeth == planet_ring.a.teeth):
            raise GearError(f"{what} takes the sun's Mesh with a planet, then that planet's with the ring, got "
                            f"{value_text(sun_planet)} and {value_text(planet_ring)}", source=source)
        if isinstance(planets, bool) or not isinstance(planets, int) or planets < 1:
            raise GearError(f"{what} planets is a whole number over 0, got {value_text(planets)}", source=source)
        self.torque = require(torque, "torque", f"{what} torque", source)
        self.speed = require(speed, "angular speed", f"{what} speed", source)
        for q, name in ((self.torque, "torque"), (self.speed, "speed")):
            if q.value <= 0:
                raise GearError(f"{what} {name} is over 0, got {q}", source=source)
        self.sun_planet, self.planet_ring, self.planets = sun_planet, planet_ring, planets
        self.ratio = 1 + planet_ring.b.teeth / sun_planet.a.teeth
        self.carrier_torque, self.carrier_speed = self.torque * self.ratio, self.speed / self.ratio
        self.ring_torque = self.torque * (self.ratio - 1)
        self.sun_speed = self.speed - self.carrier_speed
        self.planet_speed = self.sun_speed / sun_planet.ratio
        self.each_sun_torque = self.torque / planets
        self.each_planet_torque = self.each_sun_torque * sun_planet.ratio
        push = self.each_sun_torque.value / (sun_planet.a.radii()[1] / 1000)  # along the line of action
        lean = [math.sin(math.radians(g.working_pressure_angle.value)) for g in (sun_planet, planet_ring)]
        arm = sun_planet.centre_distance.value / 1000
        self.pull = math.hypot(self.carrier_torque.value / planets / arm, push * (lean[0] - lean[1])) * N
