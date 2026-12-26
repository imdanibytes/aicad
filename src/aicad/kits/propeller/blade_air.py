"""What a turning propeller does to the air: its thrust and torque, by blade element momentum theory.

The blade is cut into rings. In each, the lift and drag of its section must equal the momentum the air through that ring gains
and the swirl it leaves with, which one equation in the inflow angle says, for a propeller standing still as for one that
climbs (Ning, Wind Energy 17, 2014, in the form of Stahlhut and Leishman, AHS Forum 68, 2012). Prandtl's factor takes the
losses at the tip and the hub, Snel's rule the later stall of a turning blade's inner part, and `blade_width` what a blade
loses by being wide.

Nothing in it is fitted to a propeller. `THRUST_RATIO` and `POWER_RATIO` are how far it was out: measured over reckoned, the
least and the most on nine propellers by themselves, NASA's five and four of the University of Illinois'. `ON_A_DRONE` is the
least a propeller lifted on NASA's five drones, over its blades' thrust: what stands in its air takes some (`aero.wash`), and
they lost more than that explains (`tests/propeller/test_benchmarks.py`). SI units. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError
from aicad.kits.aero.air_state import AirState
from aicad.kits.aero.wing_sections import coefficients
from aicad.kits.aero.wing_surface import mean_lift
from aicad.kits.propeller.blade_width import works

RINGS = 30
INFLOW = np.radians(np.linspace(0.05, 89.0, 180))[:, None]  # the angles between which the equation's root is looked for
HALVINGS = 16
PASSES = 3  # over the speed the air is met at and the blade's whole lift, which each ring's answer hangs on
THRUST_RATIO = (0.89, 1.21)
POWER_RATIO = (0.92, 1.42)
ON_A_DRONE = 0.80
FASTEST_TIP = 0.7  # of the speed of sound: past it the sections' figures, for slow air, no longer hold


@dataclass(eq=False)
class Blown:
    """A propeller at one speed: `thrust` (N) and `torque` (N·m) of all its blades, and along one blade at `radii` (m), each
    ring `widths` wide: `lifts` (N/m, along the axis), `drags` (N/m, against the turn), `twists` (N·m/m about the section's
    centroid, nose up), `angles` of attack (rad) and `reynolds`."""

    thrust: float
    torque: float
    radii: np.ndarray
    widths: np.ndarray
    lifts: np.ndarray
    drags: np.ndarray
    twists: np.ndarray
    angles: np.ndarray
    reynolds: np.ndarray
    taken: float = 0.0  # N: the push of its air on what stands in it

    def gives(self, alone: bool) -> tuple:
        """`(least, likely, most)` that is left of its thrust (N), over how far these sums were out: `alone`, or with a drone in its air."""
        left = self.thrust - self.taken
        least = THRUST_RATIO[0] * left
        return least if alone else min(least, ON_A_DRONE * self.thrust), left, THRUST_RATIO[1] * left


def rings_of(blade) -> tuple:
    """`(radii, widths)` (m) of the rings, closer together towards the hub and the tip."""
    edges = blade.hub / 2 + (blade.diameter - blade.hub) / 2 * (1 - np.cos(np.linspace(0, np.pi, RINGS + 1))) / 2
    return (edges[1:] + edges[:-1]) / 2000, np.diff(edges) / 1000


def blow(blade, rpm: float, air: AirState, state: int, *, climb: float = 0.0, twist=None, wide=None, stands=None) -> Blown:
    """`blade` (`BladeShape`) turning at `rpm`, moving at `climb` (m/s) along its axis, in `air` whose turbulence is `state`'s.
    `twist` (rad, at the rings): how far the blade has turned under load, nose up. `wide`: `blade_width.works` at the rings, where
    it is known already. `stands`: what stands in its air (`aero.wash.Standing`), for a propeller that does not climb."""
    r, dr = rings_of(blade)
    chord, pitch, thick, _ = blade.at(r * 1000)
    chord, pitch = chord / 1000, pitch if twist is None else pitch + twist
    camber, none = blade.camber(r * 1000), blade.zero_lift(r * 1000)
    kept, raised = works(blade, r * 1000) if wide is None else wide
    whole = 0.0  # the blade's lift coefficient
    n, tip, hub = blade.blades, blade.diameter / 2000, blade.hub / 2000
    solid = n * chord / (2 * math.pi * r)
    turning = rpm * math.pi / 30 * r
    met = np.hypot(turning, climb)
    takes, eases = (0.0, 0.0) if stands is None else stands.at(r / tip)
    if climb and stands is not None:
        raise ModelError("propeller: what stands in the air of a propeller that climbs is not worked out", code="propeller-unsolved")

    def forces(inflow):
        angle = none + (pitch - inflow - none) * kept + raised * whole
        lift, drag, moment = coefficients(angle, np.maximum(air.density * met * chord / air.viscosity, 1.0), thick, camber, state)
        attached = 2 * math.pi * (angle - none)
        share = np.minimum(3 * (chord / r) ** 2, 1) * np.clip((np.radians(50) - angle) / np.radians(20), 0, 1)
        lift = np.where(attached > lift, lift + share * (attached - lift), lift)
        s, c = np.sin(inflow), np.cos(inflow)
        loss = np.ones_like(s * r)
        for gap in ((tip - r) / r, (r - hub) / r):
            loss = loss * 2 / np.pi * np.arccos(np.exp(-np.clip(n / 2 * gap / s, 0, 50)))
        loss = np.maximum(loss, 1e-4)
        along, against = lift * c - drag * s, lift * s + drag * c
        return s, c, solid * along / (4 * loss * s) / (1 + eases), solid * against / (4 * loss * s), along, against, angle, (lift, drag, moment)

    def unmet(inflow):
        s, c, axial, swirl, *_ = forces(inflow)
        return (turning * (s - axial) - climb * (c + swirl)) * s

    for _ in range(PASSES):
        wrong = unmet(INFLOW)
        crossed = (wrong[:-1] < 0) & (wrong[1:] >= 0)
        if not crossed.any(axis=0).all():
            raise ModelError("propeller: no steady flow through the blades at this speed: it is blown through faster than it "
                             "drives the air", code="propeller-unsolved")
        first = crossed.argmax(axis=0)
        low, high = INFLOW[first, 0], INFLOW[first + 1, 0]
        for _ in range(HALVINGS):
            middle = (low + high) / 2
            under = unmet(middle) < 0
            low, high = np.where(under, middle, low), np.where(under, high, middle)
        _, c, _, swirl, along, against, angle, (lift, drag, moment) = forces((low + high) / 2)
        met = turning / (c + swirl)
        whole = mean_lift(lift, met, chord * dr)
    push = air.density * met**2 / 2 * chord
    aft = blade.centres(r * 1000) - 0.25  # of the chord, from where the lift acts to the centroid
    normal = lift * np.cos(angle) + drag * np.sin(angle)
    return Blown(float((push * along * dr).sum() * n), float((push * against * r * dr).sum() * n), r, dr, push * along,
                 push * against, push * chord * (moment + normal * aft), angle, air.density * met * chord / air.viscosity,
                 float((push * along * dr * takes / (1 + eases)).sum() * n))


__all__ = ["FASTEST_TIP", "ON_A_DRONE", "POWER_RATIO", "THRUST_RATIO", "Blown", "blow",
           "rings_of"]
