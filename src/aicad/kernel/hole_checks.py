"""The hole vocabulary's checks, measured (M6a spec §4): a spec-made `Holes`' own checks (`HoleCheck`) on its
part's body as modelled, and `screw_fits` (`ScrewFits`, Task 6) on the placed assembly. Walls are read along rays
(`IntCurvesFace_ShapeIntersector`, Decision 15), never by a boolean: `insert wall` and `pilot wall` from the hole's
axis outward, 36 rays at 10, 25, 50 and 75% of its depth, the thinnest run of material outside the hole; `under seat`
along the axis from the seat's floor, 8 rays just outside the bore; `panel` along the axis from the drilled face, 8
rays just outside the hole's widest radius. Each hole is judged on its own and the worst is reported: a hole whose
rays find no material where its wall or seat floor should be (it opens into a void, or lies off the part) reads 0mm
and fails on its own, whatever its siblings measured."""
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
RAY_DEPTHS = (0.1, 0.25, 0.5, 0.75)  # of its depth (0.1: the mouth, where an insert's knurl starts)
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
        """The hole as an agent finds it: the feature's path, its pattern instance `[i]` (an index a pattern
        takes), and, of several `at`, `hole n at (u, v)`: its place in `at` and its offset as given."""
        name = holes.path if self.index is None else f"{holes.path}[{self.index}]"
        if len(holes.at) == 1:
            return name
        u, v = holes.at[self.number]
        return f"{name} hole {self.number} at ({u:g}mm, {v:g}mm)"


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


@dataclass(frozen=True)
class Reading:
    """One hole's reading for a check (mm, local): its `value`, the `point` it was read at, its `axis`, and `why`
    there was nothing to read there (None: measured; else the value is 0). A wall reading also has its thin ray's
    `facing` (unit), its `extent` (the axis to the hole's side along it), the wall on the opposite side (`room`)
    and the widest extent round that slice (`widest`)."""

    value: float
    point: tuple
    axis: HoleAxis
    why: str | None = None
    facing: tuple | None = None
    extent: float = 0.0
    room: float = 0.0
    widest: float = 0.0


NO_MATERIAL = "no material round the hole: move it onto the part, or add material round it"


def _radial_wall(rays: Rays, a: HoleAxis, depth: float, r: float) -> Reading:
    """The thinnest material run outward from hole `a` (bore radius `r`) over `RAY_ANGLES` × `RAY_DEPTHS`. A ray
    that finds no side within the hole's widest radius looks through an opening: the hole breaks out there (0mm),
    unless every ray of its slice does (the slice is past the material: a hole drilled beyond the part)."""
    reach = WIDEST * r + OFF
    best = None
    for share in RAY_DEPTHS:
        centre = a.at(depth * share)
        walls = []
        for k in range(RAY_ANGLES):
            d = a.radial(2 * math.pi * k / RAY_ANGLES)
            found = rays.params(centre, d)
            walls.append((found[1] - found[0], found[0], d) if len(found) >= 2 and found[0] <= reach else None)
        if all(w is None for w in walls):
            continue
        k = next((k for k, w in enumerate(walls) if w is None), None)
        if k is not None:
            d = a.radial(2 * math.pi * k / RAY_ANGLES)
            return Reading(0.0, a.at(depth * share, r, 2 * math.pi * k / RAY_ANGLES), a,
                           "the hole breaks out of the material", facing=d)
        k = min(range(RAY_ANGLES), key=lambda k: walls[k][0])
        wall, extent, d = walls[k]
        if best is None or wall < best.value:
            mid = tuple(c + (extent + wall / 2) * x for c, x in zip(centre, d))
            best = Reading(wall, mid, a, facing=d, extent=extent, room=walls[(k + RAY_ANGLES // 2) % RAY_ANGLES][0],
                           widest=max(w[1] for w in walls))
    return best if best is not None else Reading(0.0, a.point, a, NO_MATERIAL)


def _axial_runs(rays: Rays, a: HoleAxis, depth: float, radius: float) -> list[tuple[float | None, tuple]]:
    """`(material run along the axis, start)` from `depth` (plus `STEP`) at `radius` off the axis, `ACROSS`
    rays round it; the run is None for a ray that starts outside the material."""
    out = []
    for k in range(ACROSS):
        start = a.at(depth + STEP, radius, 2 * math.pi * k / ACROSS)
        run = rays.run(start, a.direction)
        out.append((None if run is None else run + STEP, start))
    return out


def _through_depth(rays: Rays, a: HoleAxis, r: float) -> float:
    """A through hole's depth in the part: the thinnest material run beside it, along its axis, read just outside
    its widest radius, else (a boss thinner than that) just outside its bore; 0 when neither ring starts in the
    material."""
    for radius in (WIDEST * r + OFF, r + OFF):
        runs = [run for run, _ in _axial_runs(rays, a, 0.0, radius) if run is not None]
        if runs:
            return min(runs)
    return 0.0


def measure_hole_check(node: Built, decl, profile) -> Outcome:
    """`decl` (a `HoleCheck`) on its `Holes`' part (`node`), as modelled: each hole of all its instances read on
    its own against its spec's `CheckSpec` (`under seat`: the profile's `min_wall`), the worst reported."""
    holes = decl.holes
    spec = next(c for c in holes.spec.checks if c.kind == decl.kind)
    process = process_of(node.part, profile).value
    resolved = holes.spec.resolve(process, profile)
    r = resolved.segments[-1].d / 2
    seat = sum(s.length for s in resolved.segments if s.role == "seat")
    rays = Rays(node.local_body.shape)
    axes = hole_axes(node, holes)
    several = len(axes) > 1
    if decl.kind in ("insert wall", "pilot wall"):
        readings = []
        for a in axes:
            depth = holes.depth if holes.depth is not None else _through_depth(rays, a, r)
            # no material beside the hole: rays in the drilled face's plane would only graze it
            readings.append(_radial_wall(rays, a, depth, r) if depth > 0 else Reading(0.0, a.point, a, NO_MATERIAL))
        worst = min(readings, key=lambda x: x.value)
        return _wall_outcome(node, decl, spec, worst, holes, several, r, process, profile)
    if decl.kind == "under seat":
        what = f"the {holes.spec.seat or 'seat'} breaks through into empty space"
        readings = [_under_seat(rays, a, seat, r, what) for a in axes]
        return _under_seat_outcome(node, profile, seat, min(readings, key=lambda x: x.value), holes, several)
    reach = WIDEST * r + OFF
    return _panel_outcome(node, spec, [_axial_runs(rays, a, 0.0, reach) for a in axes], axes, holes, several, reach)


def _under_seat(rays: Rays, a: HoleAxis, seat: float, r: float, what: str) -> Reading:
    """Hole `a`'s thinnest material under its seat, along the axis just outside its bore; 0mm where a ray starts
    outside the material (the seat opens into a void, or the part is thinner than the seat)."""
    runs = _axial_runs(rays, a, seat, r + OFF)
    opening = next((start for run, start in runs if run is None), None)
    if opening is not None:
        return Reading(0.0, opening, a, what)
    run, start = min(runs, key=lambda x: x[0])
    return Reading(run, start, a)


def _where(a: HoleAxis, holes, several: bool) -> str:
    return f" (in {a.name(holes)})" if several else ""


def _heading(node: Built, a: HoleAxis, d: tuple) -> str:
    """Local direction `d` at hole `a` in world terms: `+x` along an axis, `about +x` within 25deg of one (a ray
    every 10deg can miss a teardrop's point), else the vector."""
    p, q = node.to_world(a.point), node.to_world(tuple(c + x for c, x in zip(a.point, d)))
    w = [b - c for b, c in zip(q, p)]
    i = max(range(3), key=lambda i: abs(w[i]))
    name = f"{'+' if w[i] > 0 else '-'}{'xyz'[i]}"
    if abs(w[i]) > 1 - 1e-3:
        return name
    if abs(w[i]) > math.cos(math.radians(25)):
        return f"about {name}"
    return "(" + ", ".join(f"{round(c, 2):g}" for c in w) + ")"


def _wall_outcome(node, decl, spec, worst: Reading, holes, several, r, process, profile) -> Outcome:
    minimum = spec.minimum
    expected = Bound(">=", minimum)
    a = worst.axis
    where = _where(a, holes, several)
    measured = round(worst.value, 6) * mm
    head = f"{decl.kind} {measured}"
    if worst.why is not None:
        fix = worst.why if worst.why == NO_MATERIAL else (f"{worst.why} (facing {_heading(node, a, worst.facing)}): "
                                                          f"move it away from that side, or fill the opening")
        return Outcome(FAIL, f"{head} < {minimum} ({spec.why}){where}: {fix}", measured, expected,
                       node.to_world(worst.point))
    if worst.value >= minimum.value - 1e-6:
        return Outcome(PASS, f"{head} ≥ {minimum} ({spec.why}){where}", measured, expected,
                       node.to_world(worst.point))
    short = minimum.value - worst.value
    if worst.room - short >= minimum.value - 1e-6:  # room on the far side: the hole can move
        fix = (f"move the hole ≥ {round(short, 2):g}mm away from its thin side (facing "
               f"{_heading(node, a, worst.facing)}), so its centre is ≥ {round(worst.extent + minimum.value, 2):g}mm "
               f"from that face, or add material there")
    else:
        fix = (f"add material round the hole: ≥ {minimum} all round (a round boss ≥ "
               f"{round(2 * (worst.widest + minimum.value), 2):g}mm across)")
    if decl.kind == "insert wall":
        smaller = _smaller_insert(holes.spec.item, worst, r, process, profile)
        if smaller is not None:
            fix += f", or use {smaller}"
    return Outcome(FAIL, f"{head} < {minimum} ({spec.why}){where}: {fix}", measured, expected,
                   node.to_world(worst.point))


def _smaller_insert(item, worst: Reading, r: float, process: str, profile) -> str | None:
    """The largest catalog insert of a smaller thread than `item`'s whose own hole (for `process`) would leave at
    least its own min wall where `worst` was read (the hole scaled about its axis), by import name; else None."""
    from aicad.catalog import Insert, import_name
    from aicad.catalog.data import ITEMS
    from aicad.hole import insert

    smaller = sorted((i for i in ITEMS if isinstance(i, Insert) and i.bolt.d.value < item.bolt.d.value),
                     key=lambda i: -i.bolt.d.value)
    for candidate in smaller:
        spec = insert(candidate)
        need = next((c.minimum for c in spec.checks if c.kind == "insert wall"), None)
        if need is None:
            continue
        r_small = spec.resolve(process, profile).segments[-1].d / 2
        if worst.value + worst.extent * (1 - r_small / r) >= need.value - 1e-6:
            return import_name(candidate) or candidate.name
    return None


def _under_seat_outcome(node, profile, seat, worst: Reading, holes, several) -> Outcome:
    minimum = profile.min_wall
    expected = Bound(">=", minimum)
    where = _where(worst.axis, holes, several)
    measured = round(worst.value, 6) * mm
    thicken = f"thicken the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole"
    if worst.why is not None:
        return Outcome(FAIL, f"under seat {measured} < {minimum} (the profile's min_wall){where}: {worst.why}: move "
                             f"the hole, or {thicken}", measured, expected, node.to_world(worst.point))
    if worst.value >= minimum.value - 1e-6:
        return Outcome(PASS, f"under seat {measured} ≥ {minimum} (the profile's min_wall){where}", measured,
                       expected, node.to_world(worst.point))
    return Outcome(FAIL, f"under seat {measured} < {minimum} (the profile's min_wall){where}: {thicken}, or use a "
                         f"shallower seat", measured, expected, node.to_world(worst.point))


def _panel_outcome(node, spec, per_hole, axes, holes, several, reach) -> Outcome:
    lo, hi = spec.minimum, spec.maximum
    expected = f"{lo} to {hi}"
    for runs, a in zip(per_hole, axes):  # a hole without a wall all round it fails first
        opening = next((start for run, start in runs if run is None), None)
        if opening is not None:
            fix = NO_MATERIAL if all(run is None for run, _ in runs) else (
                f"the hole is too near an edge or an opening (no wall {round(reach, 2):g}mm from its centre): move it "
                f"so material surrounds it")
            return Outcome(FAIL, f"panel 0mm < {lo} ({spec.why}, {expected}){_where(a, holes, several)}: {fix}",
                           0 * mm, expected, node.to_world(opening))
    runs = [(run, start, a) for hole_runs, a in zip(per_hole, axes) for run, start in hole_runs]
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
