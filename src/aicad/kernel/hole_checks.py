"""The hole vocabulary's checks, measured (M6a spec §4): a spec-made `Holes`' own checks (`HoleCheck`) on its
part's body as modelled, and `screw_fits` (`ScrewFits`, Task 6) on the placed assembly. Walls are read along rays
(`IntCurvesFace_ShapeIntersector`, Decision 15), never by a boolean: `insert wall` and `pilot wall` from the hole's
axis outward, 36 rays at 25, 50 and 75% of its depth, the thinnest run of material outside the hole; `under seat`
and `panel` along the axis, 8 rays just outside the hole's widest radius."""
import math
from dataclasses import dataclass

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.units import Bound, mm
from aicad.kernel.evaluate import Built, drilled_frames
from aicad.process import process_of

RAY_ANGLES = 36  # radial rays round a hole, every 10deg
RAY_DEPTHS = (0.25, 0.5, 0.75)  # of its depth
ACROSS = 8  # axial rays round a hole
OFF = 0.05  # mm: how far outside the bore an axial ray starts
WIDEST = 1.25  # a hole's widest radius, as a share of its bore's (a clipped teardrop reaches 1.22·r)
STEP = 1e-3  # mm: how far past a face an axial ray starts, so it starts in the material


@dataclass(frozen=True)
class HoleAxis:
    """One hole of a `Holes` on its part's body as modelled (mm, local): its pattern `index` (None: not a
    pattern), its `number` in `at`, the `point` on the drilled face, the unit `direction` into the material, and
    the face's `u` and `v` (the radial basis)."""

    index: int | None
    number: int
    point: tuple
    direction: tuple
    u: tuple
    v: tuple

    def at(self, depth: float, radius: float = 0.0, angle: float = 0.0) -> tuple:
        """The point `depth` along the axis and `radius` out from it at `angle` (rad) from u."""
        c, s = math.cos(angle), math.sin(angle)
        return tuple(p + depth * d + radius * (c * a + s * b)
                     for p, d, a, b in zip(self.point, self.direction, self.u, self.v))

    def radial(self, angle: float) -> tuple:
        c, s = math.cos(angle), math.sin(angle)
        return tuple(c * a + s * b for a, b in zip(self.u, self.v))

    def name(self, holes) -> str:
        if self.index is None:
            return holes.path if len(holes.at) == 1 else f"{holes.path}[{self.number}]"
        return f"{holes.path}[{self.index}]" if len(holes.at) == 1 else f"{holes.path}[{self.index}] hole {self.number}"


def hole_axes(owner: Built, holes) -> list[HoleAxis]:
    """Each hole of `holes` on `owner`'s body as modelled, instance by instance, each in `at` order."""
    out = []
    for i, frame in enumerate(drilled_frames(owner, holes)):
        for number, (u, v) in enumerate(holes.at):
            out.append(HoleAxis(i if holes.pattern else None, number, frame.point(u, v),
                                tuple(-c for c in frame.n), frame.u, frame.v))
    return out


class Rays:
    """Rays through one body (`IntCurvesFace_ShapeIntersector`, loaded once)."""

    def __init__(self, shape):
        self.shape = shape
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(shape, 1e-6)

    def params(self, start, direction) -> list[float]:
        """Where the ray from `start` along `direction` crosses the body's faces, in order, each once."""
        self.hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-9, 1e7)
        out: list[float] = []
        for t in sorted(self.hits.WParameter(k) for k in range(1, self.hits.NbPnt() + 1)):
            if not out or t - out[-1] > 1e-7:
                out.append(t)
        return out

    def inside(self, point) -> bool:
        return BRepClass3d_SolidClassifier(self.shape, gp_Pnt(*point), 1e-6).State() == TopAbs_IN

    def run(self, start, direction) -> float | None:
        """The material from `start` (inside the body) to where the ray leaves it; None from outside."""
        if not self.inside(start):
            return None
        found = self.params(start, direction)
        return found[0] if found else None


@dataclass(frozen=True)
class Outcome:
    """What a hole check measured, for `kernel.measure._result`."""

    status: str
    message: str
    measured: object
    expected: object
    location: tuple | None


def _radial_wall(rays: Rays, a: HoleAxis, depth: float):
    """`(thinnest material run outward from the hole, its midpoint)` over `RAY_ANGLES` × `RAY_DEPTHS`, or None."""
    best = None
    for share in RAY_DEPTHS:
        centre = a.at(depth * share)
        for k in range(RAY_ANGLES):
            d = a.radial(2 * math.pi * k / RAY_ANGLES)
            found = rays.params(centre, d)
            if len(found) < 2:
                continue
            wall = found[1] - found[0]
            if best is None or wall < best[0]:
                mid = tuple(c + (found[0] + found[1]) / 2 * x for c, x in zip(centre, d))
                best = (wall, mid)
    return best


def _axial_runs(rays: Rays, a: HoleAxis, depth: float, radius: float) -> list[tuple[float, tuple]]:
    """`(material run along the axis, start)` from `depth` (plus `STEP`) at `radius` off the axis, `ACROSS`
    rays round it, those that start in the material."""
    out = []
    for k in range(ACROSS):
        start = a.at(depth + STEP, radius, 2 * math.pi * k / ACROSS)
        run = rays.run(start, a.direction)
        if run is not None:
            out.append((run + STEP, start))
    return out


def _through_depth(rays: Rays, a: HoleAxis, r: float) -> float:
    """A through hole's depth in the part: the thinnest material run beside it, along its axis, read just outside
    its widest radius, else (a boss thinner than that) just outside its bore; 0 when neither ring starts in the
    material."""
    for radius in (WIDEST * r + OFF, r + OFF):
        runs = _axial_runs(rays, a, 0.0, radius)
        if runs:
            return min(run for run, _ in runs)
    return 0.0


def measure_hole_check(node: Built, decl, profile) -> Outcome:
    """`decl` (a `HoleCheck`) on its `Holes`' part (`node`), as modelled: the worst hole of all its instances
    against its spec's `CheckSpec` (`under seat`: the profile's `min_wall`)."""
    holes = decl.holes
    spec = next(c for c in holes.spec.checks if c.kind == decl.kind)
    resolved = holes.spec.resolve(process_of(node.part, profile).value, profile)
    r = resolved.segments[-1].d / 2
    seat = sum(s.length for s in resolved.segments if s.role == "seat")
    rays = Rays(node.local_body.shape)
    axes = hole_axes(node, holes)
    several = len(axes) > 1
    if decl.kind in ("insert wall", "pilot wall"):
        worst = None
        for a in axes:
            depth = holes.depth if holes.depth is not None else _through_depth(rays, a, r)
            if depth <= 0:  # no material beside the hole: rays in the drilled face's plane would only graze it
                continue
            found = _radial_wall(rays, a, depth)
            if found is not None and (worst is None or found[0] < worst[0]):
                worst = (found[0], found[1], a)
        return _wall_outcome(node, decl, spec, resolved, worst, holes, several)
    if decl.kind == "under seat":
        runs = [(run, start, a) for a in axes for run, start in _axial_runs(rays, a, seat, r + OFF)]
        worst = min(runs, key=lambda x: x[0], default=None)
        return _under_seat_outcome(node, decl, profile, seat, worst, holes, several)
    runs = [(run, start, a) for a in axes for run, start in _axial_runs(rays, a, 0.0, WIDEST * r + OFF)]
    return _panel_outcome(node, decl, spec, runs, holes, several)


def _where(a: HoleAxis, holes, several: bool) -> str:
    return f" (in {a.name(holes)})" if several else ""


def _wall_outcome(node, decl, spec, resolved, worst, holes, several) -> Outcome:
    minimum = spec.minimum
    expected = Bound(">=", minimum)
    if worst is None:
        return Outcome(FAIL, f"{decl.kind}: nothing was measured round {holes.path}: no material round the hole",
                       None, expected, None)
    wall, mid, a = worst
    measured = round(wall, 6) * mm
    head = f"{decl.kind} {measured}"
    if wall >= minimum.value - 1e-6:
        return Outcome(PASS, f"{head} ≥ {minimum} ({spec.why}){_where(a, holes, several)}", measured, expected,
                       node.to_world(mid))
    boss = round(resolved.segments[-1].d + 2 * minimum.value, 2)
    fix = f"widen the boss to ≥ {boss:g}mm"
    if decl.kind == "insert wall":
        smaller = _smaller_insert(holes.spec.item)
        if smaller is not None:
            fix += f", or use {smaller}"
    return Outcome(FAIL, f"{head} < {minimum} ({spec.why}){_where(a, holes, several)}: {fix}", measured, expected,
                   node.to_world(mid))


def _smaller_insert(item) -> str | None:
    """The catalog insert for the next smaller thread than `item`'s, by import name, or None."""
    from aicad.catalog import Insert, import_name
    from aicad.catalog.data import ITEMS

    smaller = [i for i in ITEMS if isinstance(i, Insert) and i.bolt.d.value < item.bolt.d.value]
    best = max(smaller, key=lambda i: i.bolt.d.value, default=None)
    return None if best is None else (import_name(best) or best.name)


def _under_seat_outcome(node, decl, profile, seat, worst, holes, several) -> Outcome:
    minimum = profile.min_wall
    expected = Bound(">=", minimum)
    if worst is None:  # the seat breaks through: nothing under it
        return Outcome(FAIL, f"under seat 0mm < {minimum} (the profile's min_wall): the seat breaks through; thicken "
                             f"the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole", 0 * mm, expected, None)
    left, start, a = worst
    measured = round(left, 6) * mm
    if left >= minimum.value - 1e-6:
        return Outcome(PASS, f"under seat {measured} ≥ {minimum} (the profile's min_wall){_where(a, holes, several)}",
                       measured, expected, node.to_world(start))
    return Outcome(FAIL, f"under seat {measured} < {minimum} (the profile's min_wall){_where(a, holes, several)}: "
                         f"thicken the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole, or use a shallower "
                         f"seat", measured, expected, node.to_world(start))


def _panel_outcome(node, decl, spec, runs, holes, several) -> Outcome:
    lo, hi = spec.minimum, spec.maximum
    expected = f"{lo} to {hi}"
    if not runs:
        return Outcome(FAIL, f"panel: nothing was measured round {holes.path}", None, expected, None)
    thin, thick = min(runs, key=lambda x: x[0]), max(runs, key=lambda x: x[0])
    if thick[0] > hi.value + 1e-6:
        measured = round(thick[0], 6) * mm
        return Outcome(FAIL, f"panel {measured} > {hi} ({spec.why}, {expected}){_where(thick[2], holes, several)}: "
                             f"thin the wall at the hole to {hi} or less (a counterbore from inside)", measured,
                       expected, node.to_world(thick[1]))
    if thin[0] < lo.value - 1e-6:
        measured = round(thin[0], 6) * mm
        return Outcome(FAIL, f"panel {measured} < {lo} ({spec.why}, {expected}){_where(thin[2], holes, several)}: "
                             f"thicken the wall at the hole to {lo} or more", measured, expected,
                       node.to_world(thin[1]))
    measured = round(thick[0], 6) * mm
    return Outcome(PASS, f"panel {measured}, within {expected} ({spec.why})", measured, expected,
                   node.to_world(thick[1]))
