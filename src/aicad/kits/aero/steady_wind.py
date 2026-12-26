"""Things standing in a steady wind, all worked out together: thin wings (`Vane`) as lattices of vortices, each in the others' air, and round
bodies (`RoundBody`) by slender-body theory.

A part says what of it is in the air as these two, in its own axes. The wind goes round a body as round a cylinder of its radius
there, so it meets what stands on the body up to twice as steeply, and every vortex has its image inside the body, which carries the
wings' lift across it (Nielsen, Missile Aerodynamics, chapters 4 and 5). A wing's wake is marched back through that same air. Each
section then lifts what the table says of the angle a thin one would need for the lift the lattice found (`wing_sections`), and no more than
that lift: in smooth air at small angles XFOIL gives thin sections up to 1.17 times it, where NACA measured 0.98 (Report 824, the 0006). A body's own push
comes where its radius changes, and from the wind across it (Allen and Perkins, NACA Report 1048).

Left out: a sharp edge's own vortex, which adds lift past about 10 degrees on a short wing; the drag of a blunt body; air fast enough to be
squeezed. SI units. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError
from aicad.kits.aero.air_state import AirState
from aicad.kits.aero.wing_sections import AIR_ROUGH, AIR_SMOOTH, ZERO_LIFT, coefficients, mean_line
from aicad.kits.aero.wing_surface import Lattice, VortexSheet

ALONG, ACROSS = 12, 4  # panels along a vane, and over its chord
CUTS = 200  # along a body
FINE = 401  # places along a vane where it is looked for inside a body
STEPS, REACH = 60, 40.0  # of a wake, and how far back it goes, over the largest vane's span
DRAG_ACROSS = (0.3, 1.2)  # of a round body, by its own width: past the speed where its flow turns turbulent, and under it


def _bad(message: str) -> ModelError:
    return ModelError(message, code="bad-feature-args")


def _rows(values, wide: int, what: str) -> np.ndarray:
    try:
        rows = np.array(values, float)
    except (TypeError, ValueError):
        rows = np.empty(0)
    if rows.ndim != 2 or rows.shape[1] != wide or len(rows) < 2 or not np.isfinite(rows).all():
        raise _bad(what)
    return rows


@dataclass(frozen=True)
class Vane:
    """A thin wing. `leads` and `trails`: `((x, y, z), ...)` mm in the part's own axes, its leading and trailing edge at two places or more
    from one end to the other, straight between them; an end that stands on a `RoundBody` starts at its surface. `thicks` and `cambers`: at the same
    places, shares of the chord, the camber towards `(trail - lead) x (the next place - this one)`."""

    leads: tuple
    trails: tuple
    thicks: tuple
    cambers: tuple = ()

    def __post_init__(self):
        what = "an aero.Vane takes leads= and trails=, ((x, y, z), ...) in mm at the same two places along it or more"
        leads, trails = _rows(self.leads, 3, what), _rows(self.trails, 3, what)
        n = len(leads)
        if len(trails) != n or len(self.thicks) != n or len(self.cambers) not in (0, n):
            raise _bad(what + ", and thicks= (and cambers=) a share of the chord at each")
        if np.linalg.norm(trails - leads, axis=1).min() <= 0 or np.linalg.norm(np.diff(leads + trails, axis=0), axis=1).min() <= 0:
            raise _bad("an aero.Vane's chords are over 0mm, and its places apart")

    def sheet(self, place, bodies=()) -> VortexSheet:
        """Its mean surface in metres, where `place` puts points of the part; `s` counts from 0 at its first place to 1 at its last. What
        lies inside one of `bodies` is not in the air: it starts at the surface."""
        leads, trails = (np.asarray(place(np.array(v, float))) / 1000 for v in (self.leads, self.trails))
        at = self.places

        def line(points, s):
            return np.stack([np.interp(s, at, points[:, k]) for k in range(3)], axis=-1)
        out = np.gradient(leads + trails, at, axis=0)
        normals = np.cross(trails - leads, out)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)

        def surface(s, share):
            lead, back = line(leads, s), line(trails - leads, s)
            rise = self.camber(s) * mean_line(share)[0] * np.linalg.norm(back, axis=1)
            points = lead + share * back + rise[:, None] * line(normals, s)
            for body in bodies:
                points = body.outside(points)
            return points
        s = np.linspace(0, 1, FINE)
        middle = (line(leads, s) + line(trails, s)) / 2
        out = np.flatnonzero(np.all([body.clear(middle) for body in bodies], axis=0)) if bodies else np.arange(FINE)
        if len(out) < 2:
            raise _bad("an aero.Vane lies wholly inside an aero.RoundBody: it has no part in the air")
        ends = s[max(out[0] - 1, 0)], s[min(out[-1] + 1, FINE - 1)]  # just inside, whence `outside` brings it to the surface: no gap
        edges = ends[0] + (ends[1] - ends[0]) * (1 - np.cos(np.linspace(0, math.pi, 2 * ALONG + 1))) / 2
        return VortexSheet(surface, edges[::2], edges[1::2])

    def box(self) -> tuple:
        """`(low corner, high corner)` of its edges, mm in the part's own axes."""
        edges = np.array(self.leads + self.trails, float)
        return edges.min(0), edges.max(0)

    @property
    def places(self) -> np.ndarray:
        steps = np.linalg.norm(np.diff((np.array(self.leads, float) + np.array(self.trails, float)) / 2, axis=0), axis=1)
        return np.r_[0, np.cumsum(steps)] / steps.sum()

    def thick(self, s) -> np.ndarray:
        return np.interp(s, self.places, self.thicks)

    def camber(self, s) -> np.ndarray:
        return np.interp(s, self.places, self.cambers) if self.cambers else np.zeros(np.shape(s))


@dataclass(frozen=True)
class RoundBody:
    """A round body. `start`: the point of its axis its stations are counted from, and `along`, the way they are, both in the part's own axes.
    `stations`: `((how far along, radius), ...)` mm, from one end to the other, straight between them."""

    stations: tuple
    start: tuple = (0.0, 0.0, 0.0)
    along: tuple = (0.0, 0.0, 1.0)

    def __post_init__(self):
        rows = _rows(self.stations, 2, "an aero.RoundBody takes stations=((how far along its axis, radius), ...) in mm, two or more")
        if np.diff(rows[:, 0]).min() < 0 or rows[:, 1].min() < 0 or rows[:, 1].max() <= 0 or np.ptp(rows[:, 0]) <= 0:
            raise _bad("an aero.RoundBody's stations go one way along its axis, and its radii are 0mm or more")

    def box(self) -> tuple:
        """`(low corner, high corner)`, mm in the part's own axes."""
        rows, along = np.array(self.stations, float), np.array(self.along, float) / np.linalg.norm(self.along)
        middles, reach = self.start + rows[:, :1] * along, rows[:, 1:] * np.sqrt(np.maximum(1 - along ** 2, 0))
        return (middles - reach).min(0), (middles + reach).max(0)


@dataclass(frozen=True)
class _Body:
    """A `RoundBody` in metres and in place, its stations running down the wind. `at`, `radii`, `slopes`: along its axis."""

    start: np.ndarray
    along: np.ndarray
    at: np.ndarray
    radii: np.ndarray

    @classmethod
    def of(cls, body: RoundBody, place, wind) -> "_Body":
        rows = np.array(body.stations, float) / 1000
        ends = np.asarray(place(np.array([body.start, np.add(body.start, body.along)], float))) / 1000
        along = (ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])
        if along @ wind < 0:
            along, rows = -along, rows[::-1] * (-1, 1)
        return cls(ends[0], along, rows[:, 0], rows[:, 1])

    def _split(self, points) -> tuple:
        """`(how far along, how far from the axis, the way out from it)`: nothing nearer the axis than the surface."""
        off = points - self.start
        x = off @ self.along
        out = off - x[..., None] * self.along
        far = np.linalg.norm(out, axis=-1)
        return x, np.maximum(far, np.maximum(self.radius(x), 1e-9)), out / np.maximum(far, 1e-12)[..., None]

    def radius(self, x) -> np.ndarray:
        """0 ahead of it. Behind it the last one goes on: the air does not close in behind a blunt end."""
        return np.interp(x, self.at, self.radii, left=0.0)

    def clear(self, points) -> np.ndarray:
        """Whether each of `points` is outside it, or on its surface."""
        x, far, _ = self._split(points)
        off = points - self.start
        return np.linalg.norm(off - x[..., None] * self.along, axis=-1) >= far * (1 - 1e-6)

    def outside(self, points) -> np.ndarray:
        """`points`, those inside it moved straight out to its surface."""
        x, far, out = self._split(points)
        return np.where(self.clear(points)[..., None], points, self.start + x[..., None] * self.along + far[..., None] * out)

    def pushes(self, points, wind) -> np.ndarray:
        """What the body adds to the `wind` at `points`."""
        x, far, out = self._split(points)
        ends = self.at[0], self.at[-1]
        step = 1e-3 * (ends[1] - ends[0])
        inside = (x > ends[0]) & (x < ends[1])
        slope = np.where(inside, (self.radius(np.minimum(x + step, ends[1])) - self.radius(np.maximum(x - step, ends[0]))) / (2 * step), 0)
        radius, through = self.radius(x), wind @ self.along
        across = wind - through * self.along
        round_it = across - 2 * (out @ across)[..., None] * out
        return ((radius / far) ** 2)[..., None] * round_it + (through * radius * slope / far)[..., None] * out

    def image(self, points) -> np.ndarray:
        """Where the image of each of `points` lies inside the body."""
        x, far, out = self._split(points)
        return self.start + x[..., None] * self.along + (self.radius(x) ** 2 / far)[..., None] * out

    def push(self, wind, density: float, drag_across: float) -> tuple:
        """`(forces, points)` along it: where it widens or narrows, and from the wind across it."""
        x = np.linspace(self.at[0], self.at[-1], CUTS + 1)
        middle, r = (x[1:] + x[:-1]) / 2, self.radius(x)
        across = wind - (wind @ self.along) * self.along
        widens = density * (wind @ self.along) * math.pi * np.diff(r**2, prepend=0.0)
        drags = density / 2 * np.linalg.norm(across) * drag_across * (r[1:] + r[:-1]) * np.diff(x)
        strengths, at = np.r_[widens, drags], np.r_[x, middle]
        return strengths[:, None] * across, self.start + at[:, None] * self.along


@dataclass(eq=False)
class WindPush:
    """The wind's push: its `force` (N) and its `moment` (N·m) about the origin."""

    force: np.ndarray
    moment: np.ndarray

    @classmethod
    def of(cls, forces, points) -> "WindPush":
        return cls(forces.sum(axis=0), np.cross(points, forces).sum(axis=0))

    def __add__(self, other: "WindPush") -> "WindPush":
        return WindPush(self.force + other.force, self.moment + other.moment)


def _wake(tail, blows, wind, reach: float) -> np.ndarray:
    """The lines that leave `tail`, marched through the air `blows` gives, in steps that grow."""
    speed = np.linalg.norm(wind)
    ends = reach * np.linspace(0, 1, STEPS + 1) ** 2
    out = [tail]
    for step in np.diff(ends) / speed:
        half = out[-1] + blows(out[-1]) * step / 2
        out.append(out[-1] + blows(half) * step)
    return np.stack(out, axis=1)


def pushed(things, wind, air: AirState, *, across: int = ACROSS) -> list:
    """The push of `wind` (m/s, a vector) on each of `things`, `(Vane or RoundBody, place)` where `place` puts its points (mm), all of them in each
    other's air. Two lists of `(own, lent)` for each thing, both `WindPush`: with rough air and the least drag across a round body, and with smooth air
    and the most. `lent` is what a vane's lift pushes the bodies it stands on by, over their `own`."""
    wind = np.asarray(wind, float)
    bodies = {i: _Body.of(t, place, wind) for i, (t, place) in enumerate(things) if isinstance(t, RoundBody)}
    vanes = {i: (t, t.sheet(place, tuple(bodies.values()))) for i, (t, place) in enumerate(things) if isinstance(t, Vane)}

    def blows(points) -> np.ndarray:
        return wind + sum((b.pushes(points, wind) for b in bodies.values()), np.zeros(np.shape(points)))
    none = WindPush(np.zeros(3), np.zeros(3))
    own = [{i: (WindPush.of(*b.push(wind, air.density, drag)), none) for i, b in bodies.items()} for drag in DRAG_ACROSS]
    if not vanes:
        return [[case[i] for i in range(len(things))] for case in own]
    sheets = [s for _, s in vanes.values()]
    reach = REACH * max(np.linalg.norm(np.diff(s.rows([0.5])[0], axis=0), axis=1).sum() for s in sheets)
    lattice = Lattice(tuple(sheets), blows, lambda tail: _wake(tail, blows, wind, reach),
                      ((lambda points: points, 1.0), *((b.image, -1.0) for b in bodies.values())))
    strengths, rings = lattice.strengths(across), lattice.rings(across)
    starts, ends = (np.concatenate([lines[:-1, cut].reshape(-1, 3) for lines in rings]) for cut in (slice(None, -1), slice(1, None)))
    middles, vortex = (starts + ends) / 2, np.concatenate([g.ravel() for g in strengths])
    met = blows(middles) + sum(np.einsum("ijk,j->ik", lattice.influence(middles, lines), g.ravel()) for lines, g in zip(rings, strengths))
    lifts = air.density * vortex[:, None] * np.cross(met, ends - starts)
    out = []
    for state, case in zip((AIR_ROUGH, AIR_SMOOTH), own):
        got, at = dict(case), 0
        for i, (vane, sheet) in vanes.items():
            wide = across * len(sheet.middles)
            here = slice(at, at + wide)
            at += wide
            s, back = sheet.middles, sheet.across(0.5, 0.5)
            chord, strip = np.linalg.norm(back, axis=1), np.linalg.norm(np.cross(back, np.diff(sheet.rows([0.25])[0], axis=0)), axis=1)
            speeds = met[here].reshape(across, -1, 3).mean(axis=0)
            speed = np.linalg.norm(speeds, axis=1)
            lift = 2 * vortex[here].reshape(across, -1).sum(axis=0) / (speed * chord)
            angle = np.arcsin(np.clip(lift / (2 * math.pi), -1, 1))
            lifted, drag, _ = coefficients(angle + ZERO_LIFT * vane.camber(s), air.density * speed * chord / air.viscosity, vane.thick(s),
                                           vane.camber(s), state)
            share = np.where(np.abs(lift) > 0.02, np.minimum(lifted / np.where(np.abs(lift) > 0.02, lift, 1), 1), 1.0)
            kept = lifts[here] * np.tile(share, across)[:, None], middles[here]
            drags = (air.density / 2 * drag * speed * strip)[:, None] * speeds, sheet.surface(s, 0.25)
            lent = none
            for body in bodies.values():
                a, b = body.image(starts[here]), body.image(ends[here])
                lent = lent + WindPush.of(-air.density * (vortex[here] * np.tile(share, across))[:, None] * np.cross(wind, b - a), (a + b) / 2)
            got[i] = WindPush.of(*kept) + WindPush.of(*drags), lent
        out.append([got[i] for i in range(len(things))])
    return out


__all__ = ["WindPush", "RoundBody", "Vane", "pushed"]
