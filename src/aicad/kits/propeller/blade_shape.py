"""A propeller blade as numbers: `BladeShape`, its chord, angle and thickness along its length, and `shaped`, which works one
out from the thrust, the diameter and the speed.

The shape is the one that wastes least (Betz's condition: the wake moves off as one stiff screw), which `w`, the speed the
wake is pushed back at, fixes whole: the angle the air meets each ring at, and how much lift it takes there. Each section
then stands at the angle that gives its lift coefficient at its own Reynolds number.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace
from typing import ClassVar

import numpy as np
from scipy.optimize import brentq

from aicad.core.graph import ModelError
from aicad.kits.aero.air_state import AirState
from aicad.kits.aero.wing_sections import AIR_ROUGH, AIR_SMOOTH, CAMBER, ZERO_LIFT, angle_for, mean_line, outline, polygon
from aicad.kits.propeller.blade_air import blow, rings_of
from aicad.kits.propeller.blade_width import works

STATIONS = 14
FULL_AT = 0.35  # of the radius: inside it the chord narrows to the hub
ROOT_CHORD = 0.75  # of the hub's diameter: a blade's chord where it leaves the hub
TIP_CHORD = 0.35  # of its chord at three quarters of the radius
WIDEST = 0.24  # of the radius: the most chord


@dataclass(frozen=True)
class BladeShape:
    """`diameter` and `hub` (mm) of a propeller of `blades`, and at each of `radii` (mm, from the hub to the tip) the blade's
    `chords` (mm), `pitches` (deg, from the plane it turns in) and `thicks` (shares of the chord). `edge` (mm): how thick its
    trailing edge is. `clockwise`: which way it turns, seen from in front, where its thrust points. `cambers`: how far each
    section's middle rises over its chord, shares of it, 0.04 throughout where none are given."""

    kind: ClassVar[str] = "propeller_blades"  # a part takes one as a parameter

    diameter: float
    hub: float
    blades: int
    radii: tuple
    chords: tuple
    pitches: tuple
    thicks: tuple
    edge: float = 0.6
    clockwise: bool = False
    cambers: tuple = ()

    def __post_init__(self):
        n = len(self.radii)
        if n < 3 or any(len(v) != n for v in (self.chords, self.pitches, self.thicks)):
            raise ModelError("a BladeShape has a chord, a pitch and a thickness at each of 3 radii or more", code="bad-feature-args")
        if any(b <= a for a, b in zip(self.radii, self.radii[1:])) or min(self.chords) <= 0 or self.blades < 1:
            raise ModelError("a BladeShape's radii rise from the hub to the tip, its chords are over 0mm and it has a blade or "
                             "more", code="bad-feature-args")
        if self.cambers and (len(self.cambers) != n or min(self.cambers) < 0 or max(self.cambers) > 0.08):
            raise ModelError("a BladeShape's cambers are a number from 0 to 0.08 at each of its radii: how far a section's middle "
                             "rises over its chord, a share of it", code="bad-feature-args")
        if not 0 < self.hub < self.diameter or min(self.thicks) < 0.04 or max(self.thicks) > 0.25:
            raise ModelError("a BladeShape's hub is smaller than its diameter, and its sections 4 to 25% as thick as wide",
                             code="bad-feature-args")

    def __str__(self) -> str:
        return (f"{self.blades} blades, {self.diameter:g}mm across, {self.pitch_length:.0f}mm pitch, "
                f"{'clockwise' if self.clockwise else 'counter-clockwise'}")

    def at(self, r) -> tuple:
        """`(chords mm, pitches rad, thicks, trailing edges as shares of the chord)` at the radii `r` (mm)."""
        chord, pitch, thick = (np.interp(r, self.radii, v) for v in (self.chords, self.pitches, self.thicks))
        return chord, np.radians(pitch), thick, self.edge / chord

    def camber(self, r) -> np.ndarray:
        return np.interp(r, self.radii, self.cambers) if self.cambers else np.full(np.shape(r), CAMBER)

    def zero_lift(self, r) -> np.ndarray:
        """The angle (rad) each section lifts nothing at."""
        return ZERO_LIFT * self.camber(r)

    def mean_line(self, r, share: float) -> np.ndarray:
        """How far the middle of each section rises over its chord, a `share` of it behind the leading edge."""
        return self.camber(r) * mean_line(share)[0]

    def centres(self, r) -> np.ndarray:
        """How far behind the leading edge each section's centroid is, a share of its chord."""
        _, _, thick, edge = self.at(r)
        return np.array([polygon(outline(t, e, c))[1][0] for t, e, c in
                         zip(*map(np.atleast_1d, (thick, edge, self.camber(r))))])

    def section(self, r: float) -> np.ndarray:
        """The section at `r`, `(points, 2)` mm: along the turn (the leading edge ahead) and along the thrust, about its
        centroid, which every section has on one straight line from the axis."""
        chord, pitch, thick, edge = (float(v) for v in self.at(r))
        points = outline(thick, edge, float(self.camber(r)))
        x, y = ((points - polygon(points)[1]) * chord).T
        return np.stack([-x * math.cos(pitch) - y * math.sin(pitch), -x * math.sin(pitch) + y * math.cos(pitch)], axis=1)

    def other_hand(self) -> "BladeShape":
        """Its mirror image, which turns the other way: a drone needs both."""
        return replace(self, clockwise=not self.clockwise)

    @property
    def pitch_length(self) -> float:
        """mm: how far it would screw forward in a turn, by its angle at three quarters of its radius, as shops sell them."""
        r = 0.375 * self.diameter
        return 2 * math.pi * r * math.tan(float(self.at(r)[1]))


def _drawn(w: float, wide, *, thrust, diameter, hub, blades, rpm, climb, air: AirState, lift, thicks, edge, clockwise) -> BladeShape:
    r = np.linspace(hub / 2, diameter / 2, STATIONS)
    share = r / (diameter / 2)
    turning = rpm * math.pi / 30 * r / 1000
    inflow = np.arctan2(climb + w, turning)
    met = turning / np.cos(inflow) - w * np.sin(inflow)
    loss = 2 / np.pi * np.arccos(np.exp(-np.clip(blades / 2 * (1 - share) / (share * np.sin(inflow)), 0, 50)))
    chord = 8 * math.pi * r * loss * np.sin(inflow) * w * np.cos(inflow) / (met * blades * lift)  # mm
    chord = np.minimum(chord, WIDEST * diameter / 2)
    chord = np.maximum(chord, TIP_CHORD * np.interp(0.75, share, chord))
    ease = np.clip((share - share[0]) / max(FULL_AT - share[0], 1e-9), 0, 1)
    ease = ease * ease * (3 - 2 * ease)
    root = min(ROOT_CHORD * hub, float(np.interp(FULL_AT, share, chord)))
    chord = root + ease * (chord - root)
    thick = thicks[0] + (thicks[1] - thicks[0]) * np.sqrt((share - share[0]) / (1 - share[0]))
    reynolds = air.density * met * chord / 1000 / air.viscosity
    none = ZERO_LIFT * CAMBER
    angle = np.array([angle_for(lift, float(re), float(t)) for re, t in zip(reynolds, thick)])
    at, kept, raised = wide
    pitch = np.degrees(inflow + none + (angle - none) / np.interp(r, at, kept) - lift * np.interp(r, at, raised))
    return BladeShape(float(diameter), float(hub), blades, *(tuple(round(float(x), 4) for x in v)
                                                            for v in (r, chord, pitch, thick)), edge, clockwise)


def shaped(**asked) -> BladeShape:
    """The blade that gives `thrust` (N) at `rpm`, `diameter` across (mm), climbing at `climb` (m/s): the other arguments are
    `propeller.shape`'s."""
    wide = (0.0, asked["diameter"] / 2), (1.0, 1.0), (0.0, 0.0)  # `works` of a narrow blade: the shape it depends on isn't known yet
    w = _pushing(wide, **asked)
    for _ in range(4):
        blade = _drawn(w, wide, **asked)
        r = rings_of(blade)[0] * 1000
        wide = r, *works(blade, r)
    return _drawn(_pushing(wide, **asked), wide, **asked)


def _pushing(wide, **asked) -> float:
    """The speed `w` the wake is pushed back at by the blade that gives the thrust."""
    air, rpm, climb, thrust = (asked[k] for k in ("air", "rpm", "climb", "thrust"))

    def given(w: float) -> float:
        blade = _drawn(w, wide, **asked)
        r = rings_of(blade)[0] * 1000
        here = tuple(np.interp(r, wide[0], v) for v in wide[1:])
        return sum(blow(blade, rpm, air, s, climb=climb, wide=here).thrust for s in (AIR_ROUGH, AIR_SMOOTH)) / 2

    ideal = math.sqrt(thrust / (2 * air.density * math.pi * (asked["diameter"] / 2000) ** 2) + climb**2 / 4) - climb / 2
    low, high, most = 0.0, 0.3 * ideal, 0.0
    while (got := given(high)) < thrust:
        if got <= most:  # pushing the wake harder only stalls it
            raise ModelError(f"propeller.shape: {asked['blades']} blades {asked['diameter']:g}mm across give at most about "
                             f"{most:.3g}N at {rpm:g}rpm, not {thrust:.3g}N: turn faster, or make it larger or with more blades",
                             code="bad-feature-args")
        low, high, most = high, 1.2 * high, got
    return brentq(lambda w: given(w) - thrust, low, high, xtol=1e-5 * high)


__all__ = ["BladeShape", "shaped"]
