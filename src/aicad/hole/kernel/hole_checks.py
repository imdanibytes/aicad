"""The hole vocabulary's checks, measured (M6a spec §4): a spec-made `Holes`' own checks (`HoleCheck`) on its
part's body as modelled, and `screw_fits` (`ScrewFits`) on the placed assembly. Walls are read along rays
(`IntCurvesFace_ShapeIntersector`, Decision 15), never by a boolean: `insert wall` and `pilot wall` from the hole's
axis outward, the thinnest run of material outside the hole over its depth's 10 to 90%: 36 rays at four depths, and
the rays aimed at what lies near the hole (`_aims`: each face's nearest point to its axis, and either side of each
edge on its wall), so a slot or a groove between two of the 36 is read too; `under seat`
along the axis from the seat's floor, 8 rays just outside the bore; `panel` along the axis from the drilled face, 8
rays just outside the hole's widest radius. The hole's outline is the one cut (`kernel.holes.HoleOutline`: a circle, a
D, or on FDM across a horizontal axis the teardrop of the profile's `max_overhang`, a D's clipped at its flat). Each hole is judged on its own and the worst is
reported: a hole whose rays find no material where its wall or seat floor should be (it opens into a void, or lies
off the part) reads 0mm and fails on its own, whatever its siblings measured."""
import math
from dataclasses import dataclass, replace
from typing import NamedTuple

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_EDGE
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Vec

from aicad.analysis.kernel.backbone_reader import material_at
from aicad.checks import FAIL, PASS
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.relations import below
from aicad.core.units import Bound, mm
from aicad.core.xyz import PartPoint
from aicad.errors import ADDRESSING
from aicad.hole.checks import (LENGTH_TOL, bearing_depth, fitting_length, length_tolerance, min_engagement,
                               nearest_lengths,
                               nut_geometry, size_name, stock_lengths)
from aicad.kernel.common import bnd_box
from aicad.kernel.evaluate import Built, drilled_frames
from aicad.kernel.faces import InSolid, edges_of, faces_of, solids_of
from aicad.kernel.frames import Frame
from aicad.hole.kernel.holes import HoleOutline, hole_outline
from aicad.kernel.points import hole_offsets
from aicad.kernel.units import resolve
from aicad.process import print_direction_of, print_limit, printer_settings, process_of, processes
from aicad.core.wording import count_text as _count
from aicad.core.part_fields import optional

RAY_ANGLES = 36  # radial rays round a hole, every 10deg
RAY_DEPTHS = (0.1, 0.25, 0.5, 0.75)  # of its depth (0.1: the mouth, where an insert's knurl starts)
AIM_DEPTHS = (0.1, 0.9)  # of its depth: where aimed rays read (an end's own chamfer or fillet is no thin wall)
AIM_SIDE = 0.06  # mm: how far to each side of an edge on the hole's wall a ray is aimed: an opening narrower is not
# read; over `OFF`, so beside a 45deg lead-in's edge it lands past the outline, in the flare
ACROSS = 8  # axial rays round a hole
OFF = 0.05  # mm: how far outside the bore an axial ray starts
RING = 1.25  # an axial ray's ring at least this share of the bore's radius out (clear of a small mouth chamfer)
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
        item = holes.at[self.number]
        where = str(item) if isinstance(item, PartPoint) else f"({item[0]:g}mm, {item[1]:g}mm)"
        return f"{name} hole {self.number} at {where}"


@dataclass(frozen=True)
class IntoAxis(HoleAxis):
    """An into hole of a `screw_fits` (its into= may be several parts' holes): the `HoleAxis`, with the
    `holes` it is one of and the placed part that holds them (`built`). It names itself by its own Holes, whatever
    Holes a message passes."""

    holes: object = None
    built: object = None

    def name(self, holes=None) -> str:
        return HoleAxis.name(self, self.holes)


def _group(into) -> tuple:
    """A `ScrewFits.into` as a tuple of Holes: one Holes, or several of one kind."""
    return into if isinstance(into, tuple) else (into,)


def group_path(into) -> str:
    """A `ScrewFits.into` as a message names it: its Holes' path, or the group's first and last and how many."""
    holes = _group(into)
    if len(holes) == 1:
        return holes[0].path
    return f"{holes[0].path} to {holes[-1].path}, {len(holes)} Holes"


def hole_axes(owner: Built, holes) -> list[HoleAxis]:
    """Each hole of `holes` where the cut drilled it on `owner`'s body as modelled (`drilled_frames`: the face's
    frame recorded at the cut, never re-read from the finished body), instance by instance, each in `at` order."""
    out = []
    for i, frame in enumerate(drilled_frames(owner, holes)):
        for number, (u, v) in enumerate(hole_offsets(holes, frame)):
            out.append(HoleAxis(i if holes.pattern else None, number, frame.point(u, v),
                                tuple(-c for c in frame.n), frame.u, frame.v))
    return out


class Rays:
    """Rays through one body (`IntCurvesFace_ShapeIntersector`, loaded once)."""

    def __init__(self, shape):
        self.shape = shape
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(shape, 1e-6)
        self._boxed = self._solids = None

    def near(self, segment, reach: float) -> list:
        """The body's faces and edges whose boxes come within `reach` of `segment` (an edge)."""
        if self._boxed is None:
            self._boxed = [(s, bnd_box(s)) for s in (*faces_of(self.shape), *edges_of(self.shape))]
        box = bnd_box(segment)
        box.Enlarge(reach)
        return [s for s, b in self._boxed if not b.IsVoid() and not b.IsOut(box)]

    def params(self, start, direction) -> list[float]:
        """Where the ray from `start` along `direction` crosses the body's faces, in order, each once."""
        return [t for t, _ in self.crossings(start, direction)]

    def crossings(self, start, direction) -> list[tuple]:
        """`(distance, face)` at each of `params`."""
        self.hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-9, 1e7)
        out: list[tuple] = []
        for t, k in sorted((self.hits.WParameter(k), k) for k in range(1, self.hits.NbPnt() + 1)):
            if not out or t - out[-1][0] > 1e-7:
                out.append((t, self.hits.Face(k)))
        return out

    def inside(self, point) -> bool:
        if self._solids is None:
            self._solids = [InSolid(s) for s in solids_of(self.shape)]
        return any(s.inside(point) for s in self._solids)

    def run(self, start, direction) -> float | None:
        """The material from `start` (inside the body) to where the ray leaves it; None from outside."""
        if not self.inside(start):
            return None
        found = self.params(start, direction)
        return found[0] if found else None


@dataclass(frozen=True)
class HoleOutcome:
    """What a hole check (or `threads_mate`, `kernel.thread_checks`) measured, for `kernel.measure.check_result`; `code`
    a failure's code, when it has one; `turn` a passing `threads_mate`'s turn to build the screw's thread at (deg,
    the `Thread(...).on(face, turn=)` value: its clear window's middle), which a failing `no_interference` of the
    pair names."""

    status: str
    message: str
    measured: object
    expected: object
    location: tuple | None
    code: str | None = None
    turn: float | None = None
    warns: str | None = None  # E1: a passing screw_fits(load=)'s warning (capacity-unknown)
    inputs: tuple = ()  # E1: its ratings' lines


@dataclass(frozen=True)
class HoleReading:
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


def _rings(outline: HoleOutline) -> tuple[float, float]:
    """The radii axial rays are read at beside a hole: just outside its widest side and at least `RING`·r (clear
    of a small lead-in chamfer), then twice its widest (clear of a larger one)."""
    return max(RING * outline.r, outline.widest) + OFF, 2 * outline.widest + OFF


def outline_of(a: HoleAxis, holes, resolved, direction) -> HoleOutline:
    """Hole `a`'s outline as `kernel.holes` cut it (`hole_outline`, on the frame it was drilled on, for the part's
    print `direction`)."""
    return hole_outline(Frame(a.point, a.u, a.v, tuple(-c for c in a.direction)), resolved, holes.teardrop,
                        direction, getattr(holes, "_source", None))


NO_MATERIAL = "no material round the hole: move it onto the part, or add material round it"


def _walled(rays: Rays, a: HoleAxis, depth: float, outline: HoleOutline) -> float:
    """How far down hole `a` its wall goes: `depth`, or less where it comes out into a void on every side (another
    bore across it, the part's far face), its open end."""
    ends = []
    for k in range(ACROSS):
        angle = 2 * math.pi * k / ACROSS
        start = a.at(depth - STEP, outline.extent(angle) + OFF, angle)
        if rays.inside(start):
            return depth
        back = rays.params(start, tuple(-c for c in a.direction))
        ends.append(depth - back[0] if back else 0.0)
    return max(ends)


def _aims(rays: Rays, a: HoleAxis, depth: float, outline: HoleOutline, reach: float) -> dict[float, list[float]]:
    """`{depth: angles}` of the rays aimed at what the even ones could pass by, within `reach` of hole `a`'s axis over
    `AIM_DEPTHS`: each face's and edge's nearest point to the axis (a slot's end, a groove's floor); and, where that
    point is on the hole's own wall (an edge there: something opens into the hole), `AIM_SIDE` past it to each side, up and down."""
    lo, hi = (depth * share for share in AIM_DEPTHS)
    segment = BRepBuilderAPI_MakeEdge(gp_Pnt(*a.at(lo)), gp_Pnt(*a.at(hi))).Edge()
    out: dict[float, list[float]] = {}
    for shape in rays.near(segment, reach):
        found = BRepExtrema_DistShapeShape(segment, shape)
        if not found.IsDone() or found.Value() >= reach:
            continue
        for k in range(1, found.NbSolution() + 1):
            p = found.PointOnShape2(k)
            v = tuple(x - o for x, o in zip((p.X(), p.Y(), p.Z()), a.point))
            along, x, y = (sum(c * d for c, d in zip(v, axis)) for axis in (a.direction, a.u, a.v))
            r, angle = math.hypot(x, y), math.atan2(y, x)
            z = min(max(along, lo), hi)
            if r > outline.extent(angle) + OFF:
                out.setdefault(z, []).append(angle)
            elif shape.ShapeType() == TopAbs_EDGE and abs(along - z) < 1e-6:
                for beside in (z - AIM_SIDE, z + AIM_SIDE):  # off the edge both ways: along it a ray would graze
                    out.setdefault(beside, []).extend((angle - AIM_SIDE / r, angle + AIM_SIDE / r))
    return out


def radial_wall(rays: Rays, a: HoleAxis, depth: float, outline: HoleOutline, round_r: float | None = None, *,
                 least: float = 0.0) -> HoleReading:
    """The thinnest material run outward from hole `a` over `RAY_ANGLES` × `RAY_DEPTHS` and, within `least` (the wall
    asked for) of the hole, over the rays `_aims` adds. A slice whose every ray
    leaves the body without a crossing is past the material and is skipped, as is one past the hole's open end
    (`_walled`). In a
    slice that meets material, a ray that leaves the body with no crossing is an opening (the hole breaks out
    there, 0mm). A ray whose first side lies past the hole's outline is judged by its slice: where most rays do,
    the whole section is wider there (a lead-in chamfer, a flare at the mouth) and those rays are not read; where
    only some do, they face a void beside the hole, an opening. With `round_r`, each wall is read from that radius
    instead of the hole's side: the hole as it would be round (D1: a teardrop's point is material in a round
    hole), the rays judged by the outline as cut."""
    even = [2 * math.pi * k / RAY_ANGLES for k in range(RAY_ANGLES)]
    walled = _walled(rays, a, depth, outline)
    aimed = _aims(rays, a, walled, outline, outline.widest + least)
    deepest = depth if walled >= depth else AIM_DEPTHS[1] * walled
    best = None
    for z in dict.fromkeys((*(z for z in (depth * share for share in RAY_DEPTHS) if z <= deepest), *sorted(aimed))):
        angles = even + aimed.get(z, [])
        extents = [outline.extent(t) + OFF for t in angles]
        centre = a.at(z)
        found = [rays.params(centre, a.radial(t)) for t in angles]
        if all(len(f) < 2 for f in found):
            continue
        past = [len(f) >= 2 and f[0] > extents[k] for k, f in enumerate(found)]
        flare = 2 * sum(past[:RAY_ANGLES]) > RAY_ANGLES  # judged on the even rays: the aimed ones crowd
        k = next((k for k, f in enumerate(found) if len(f) < 2 or (past[k] and not flare)), None)
        if k is not None:
            return HoleReading(0.0, a.at(z, outline.extent(angles[k]), angles[k]), a,
                           "the hole breaks out of the material", facing=a.radial(angles[k]))
        walls = [None if past[k] else (f[1] - f[0], f[0]) if round_r is None else (f[1] - round_r, round_r)
                 for k, f in enumerate(found)]
        read = [k for k in range(len(angles)) if walls[k] is not None]
        if not read:
            continue
        k = min(read, key=lambda k: walls[k][0])
        wall, extent = walls[k]
        if best is None or wall < best.value:
            d = a.radial(angles[k])
            mid = tuple(c + (extent + wall / 2) * x for c, x in zip(centre, d))
            opposite = walls[round(angles[k] / (2 * math.pi) * RAY_ANGLES + RAY_ANGLES / 2) % RAY_ANGLES]
            best = HoleReading(wall, mid, a, facing=d, extent=extent, room=0.0 if opposite is None else opposite[0],
                           widest=max(walls[j][1] for j in read))
    return best if best is not None else HoleReading(0.0, a.point, a, NO_MATERIAL)


def _axial_runs(rays: Rays, a: HoleAxis, depth: float, radius: float, outline: HoleOutline | None = None) -> \
        list[tuple[float | None, tuple]]:
    """`(material run along the axis, start)` from `depth` (plus `STEP`) at `radius` off the axis, `ACROSS`
    rays round it; the run is None for a ray that starts outside the material. A slotted hole's `outline`: each ray `radius - outline.r` outside its stadium's side instead, so none starts in the slot."""
    out = []
    for k in range(ACROSS):
        angle = 2 * math.pi * k / ACROSS
        r = radius if outline is None or outline.slot is None else outline.extent(angle) + radius - outline.r
        start = a.at(depth + STEP, r, angle)
        run = rays.run(start, a.direction)
        out.append((None if run is None else run + STEP, start))
    return out


def through_depth(rays: Rays, a: HoleAxis, outline: HoleOutline) -> float:
    """A through hole's depth in the part: the thinnest material run beside it, along its axis, read on its first
    ring (`_rings`), else (a boss thinner than that) just outside its bore, else (a lead-in chamfer wider
    than both) on its outer ring; 0 when no ring starts in the material."""
    near, far = _rings(outline)
    if outline.slot is not None:  # beside a slot's side, all round it
        near, far = max(RING * outline.r, outline.r) + OFF, 2 * outline.r + OFF
    for radius in (near, outline.r + OFF, far):
        runs = [run for run, _ in _axial_runs(rays, a, 0.0, radius, outline) if run is not None]
        if runs:
            return min(runs)
    return 0.0


def through_depth_of(node: Built, holes, profile) -> float | None:
    """How thick `node`'s part is along `holes`' first hole, as modelled (mm, `through_depth`): where a nut under
    it sits, past the far face (R1: an ambiguous T-nut joint names it); None for a hole with no spec or with
    no material round it."""
    axes = hole_axes(node, holes) if holes.spec is not None else []
    if not axes:
        return None
    resolved = holes.spec.resolve(process_of(node.part, profile).value, profile)
    outline = outline_of(axes[0], holes, resolved, print_direction_of(node.part, profile).value)
    depth = through_depth(Rays(node.local_body.shape), axes[0], outline)
    return depth if depth > 0 else None


def through_depth_at(node: Built, holes, a: HoleAxis, profile) -> float | None:
    """How thick `node`'s part is along its hole `a` of `holes`, as modelled (mm, `through_depth`): where the far end
    of a through hole lies (hardware spec §3: a screw driven up through a hole drilled from the other face bears its
    head there); None where no material is read round it."""
    if holes.spec is None:
        return None
    resolved = holes.spec.resolve(process_of(node.part, profile).value, profile)
    outline = outline_of(a, holes, resolved, print_direction_of(node.part, profile).value)
    depth = through_depth(Rays(node.local_body.shape), a, outline)
    return depth if depth > 0 else None


def measure_hole_check(node: Built, decl, profile) -> HoleOutcome:
    """`decl` (a `HoleCheck`) on its `Holes`' part (`node`), as modelled: each hole of all its instances read on
    its own against its spec's `CheckSpec` (`under seat`: the profile's `min_wall`), the worst reported."""
    holes = decl.holes
    spec = next(c for c in holes.spec.checks if c.kind == decl.kind)
    process = process_of(node.part, profile).value
    direction = print_direction_of(node.part, profile).value
    resolved = holes.spec.resolve(process, profile)
    r = resolved.segments[-1].d / 2
    seat = sum(s.length for s in resolved.segments if s.role == "seat")
    rays = Rays(node.local_body.shape)
    axes = hole_axes(node, holes)
    several = len(axes) > 1
    if decl.kind in ("insert wall", "pilot wall"):
        read = []  # (hole, its depth, its outline, its reading)
        for a in axes:
            outline = outline_of(a, holes, resolved, direction)
            depth = holes.depth if holes.depth is not None else through_depth(rays, a, outline)
            # no material beside the hole: rays in the drilled face's plane would only graze it
            reading = radial_wall(rays, a, depth, outline, least=spec.minimum.value) if depth > 0 else \
                HoleReading(0.0, a.point, a, NO_MATERIAL)
            read.append((a, depth, outline, reading))
        worst = min((x[3] for x in read), key=lambda x: x.value)
        round_worst = None
        teardrops = [x for x in read if x[2].overhang is not None and x[1] > 0]
        if teardrops and worst.why is None and worst.value < spec.minimum.value - 1e-6:
            # D1: a failing check reads each teardrop again as its round hole (the others as they are)
            round_worst = min((radial_wall(rays, a, depth, outline, round_r=outline.r, least=spec.minimum.value)
                               if outline.overhang is not None and depth > 0 else reading
                               for a, depth, outline, reading in read), key=lambda x: x.value)
        return _wall_outcome(node, decl, spec, worst, holes, several, r, process, profile, round_worst)
    if decl.kind == "under seat":
        what = f"the {holes.spec.seat or 'seat'} breaks through into empty space"
        readings = [_under_seat(rays, a, seat, r, what, outline_of(a, holes, resolved, direction)) for a in axes]
        return _under_seat_outcome(node, profile, seat, min(readings, key=lambda x: x.value), holes, several,
                                   process)
    rings = [_rings(outline_of(a, holes, resolved, direction)) for a in axes]
    return _panel_outcome(node, spec, [_panel_runs(rays, a, *ring) for a, ring in zip(axes, rings)], axes, holes,
                          several, [near for near, _ in rings])


def _panel_runs(rays: Rays, a: HoleAxis, near: float, far: float) -> list[tuple[float | None, tuple]]:
    """A panel hole's wall along its axis on its `near` ring; a ray that starts in a void there (a lead-in
    chamfer) is read again on the `far` ring, and is None only when both miss (an edge or an opening)."""
    out = []
    for k in range(ACROSS):
        angle = 2 * math.pi * k / ACROSS
        start = a.at(STEP, near, angle)
        run = rays.run(start, a.direction)
        if run is None:
            again = a.at(STEP, far, angle)
            run = rays.run(again, a.direction)
            start = start if run is None else again
        out.append((None if run is None else run + STEP, start))
    return out


def _under_seat(rays: Rays, a: HoleAxis, seat: float, r: float, what: str, outline: HoleOutline | None = None) -> \
        HoleReading:
    """Hole `a`'s thinnest material under its seat, along the axis just outside its bore (a slot's, its `outline`);
    0mm where a ray starts outside the material (the seat opens into a void, or the part is thinner than the
    seat)."""
    runs = _axial_runs(rays, a, seat, r + OFF, outline)
    opening = next((start for run, start in runs if run is None), None)
    if opening is not None:
        return HoleReading(0.0, opening, a, what)
    run, start = min(runs, key=lambda x: x[0])
    return HoleReading(run, start, a)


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


def _wall_outcome(node, decl, spec, worst: HoleReading, holes, several, r, process, profile,
                  round_worst: HoleReading | None = None) -> HoleOutcome:
    """The wall check's outcome from its `worst` reading; `round_worst`, the worst with each teardrop read as its
    round hole (None: no teardrops), names `teardrop=False` first when the round holes would pass (D1)."""
    minimum = spec.minimum
    expected = Bound(">=", minimum)
    a = worst.axis
    where = _where(a, holes, several)
    measured = round(worst.value, 6) * mm
    head = f"{decl.kind} {measured}"
    if worst.why is not None:
        fix = worst.why if worst.why == NO_MATERIAL else (f"{worst.why} (facing {_heading(node, a, worst.facing)}): "
                                                          f"move it away from that side, or fill the opening")
        return HoleOutcome(FAIL, f"{head} < {minimum} ({spec.why}){where}: {fix}", measured, expected,
                       node.to_world(worst.point))
    if worst.value >= minimum.value - 1e-6:
        return HoleOutcome(PASS, f"{head} ≥ {minimum} ({spec.why}){where}", measured, expected,
                       node.to_world(worst.point))
    short = minimum.value - worst.value
    fix = ""
    if round_worst is not None and round_worst.why is None and round_worst.value >= minimum.value - 1e-6:
        fix = (f"the teardrop's point thins it (round, it leaves {round(round_worst.value, 2):g}mm): "
               f"Holes(..., teardrop=False) keeps it round; or ")
    if worst.room - short >= minimum.value - 1e-6:  # room on the far side: the hole can move
        fix += (f"move the hole ≥ {round(short, 2):g}mm away from its thin side (facing "
               f"{_heading(node, a, worst.facing)}), so its centre is ≥ {round(worst.extent + minimum.value, 2):g}mm "
               f"from that face, or add material there")
    else:
        fix += (f"add material round the hole: ≥ {minimum} all round (a round boss ≥ "
               f"{round(2 * (worst.widest + minimum.value), 2):g}mm across)")
    if decl.kind == "insert wall":
        smaller = _smaller_insert(holes.spec.item, worst, r, process, profile)
        if smaller is not None:
            fix += f", or use {smaller}"
    return HoleOutcome(FAIL, f"{head} < {minimum} ({spec.why}){where}: {fix}", measured, expected,
                   node.to_world(worst.point))


def _smaller_insert(item, worst: HoleReading, r: float, process: str, profile) -> str | None:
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


def _under_seat_outcome(node, profile, seat, worst: HoleReading, holes, several, process: str) -> HoleOutcome:
    """`under seat` against the part's printer's `min_wall` (`aicad.process.print_limit`): `[fdm]`'s for a part that no
    process prints (Minor 2: a machined part is held to it too, and the message says so)."""
    minimum, given = print_limit(node.part, profile, "min_wall")
    expected = Bound(">=", minimum)
    where = _where(worst.axis, holes, several)
    measured = round(worst.value, 6) * mm
    own = processes()[process].extruded or not given.startswith("[fdm]")  # its own printer's wall setting
    whose = f"the profile's {given}" + ("" if own else f", which a {process} part is held to too")
    thicken = f"thicken the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole"
    if worst.why is not None:
        return HoleOutcome(FAIL, f"under seat {measured} < {minimum} ({whose}){where}: {worst.why}: move the hole, or "
                             f"{thicken}", measured, expected, node.to_world(worst.point))
    if worst.value >= minimum.value - 1e-6:
        return HoleOutcome(PASS, f"under seat {measured} ≥ {minimum} ({whose}){where}", measured, expected,
                       node.to_world(worst.point))
    return HoleOutcome(FAIL, f"under seat {measured} < {minimum} ({whose}){where}: {thicken}, or use a shallower seat",
                   measured, expected, node.to_world(worst.point))


def _panel_outcome(node, spec, per_hole, axes, holes, several, reach) -> HoleOutcome:
    lo, hi = spec.minimum, spec.maximum
    expected = f"{lo} to {hi}"
    for runs, a, x in zip(per_hole, axes, reach):  # a hole without a wall all round it fails first
        opening = next((start for run, start in runs if run is None), None)
        if opening is not None:
            fix = NO_MATERIAL if all(run is None for run, _ in runs) else (
                f"the hole is too near an edge or an opening (no wall {round(x, 2):g}mm from its centre): move it "
                f"so material surrounds it")
            return HoleOutcome(FAIL, f"panel 0mm < {lo} ({spec.why}, {expected}){_where(a, holes, several)}: {fix}",
                           0 * mm, expected, node.to_world(opening))
    runs = [(run, start, a) for hole_runs, a in zip(per_hole, axes) for run, start in hole_runs]
    thin, thick = min(runs, key=lambda x: x[0]), max(runs, key=lambda x: x[0])
    if thick[0] > hi.value + 1e-6:
        measured = round(thick[0], 6) * mm
        return HoleOutcome(FAIL, f"panel {measured} > {hi} ({spec.why}, {expected}){_where(thick[2], holes, several)}: "
                             f"thin the wall at the hole to {hi} or less (a counterbore from inside)", measured,
                       expected, node.to_world(thick[1]))
    if thin[0] < lo.value - 1e-6:
        measured = round(thin[0], 6) * mm
        return HoleOutcome(FAIL, f"panel {measured} < {lo} ({spec.why}, {expected}){_where(thin[2], holes, several)}: "
                             f"thicken the wall at the hole to {lo} or more", measured, expected,
                       node.to_world(thin[1]))
    measured = round(thick[0], 6) * mm
    return HoleOutcome(PASS, f"panel {measured}, within {expected} ({spec.why})", measured, expected,
                   node.to_world(thick[1]))


COAXIAL = 0.2  # mm: the most a screw's two holes may lie off one axis (M6a spec §4)
# The tolerance policy (E1 Fix C1): a screw's fit at its limit (its least engagement, a pitch past its nut, a blind
# hole's depth) to within FIT_TOL passes, and its message says it has no margin. FIT_TOL is float noise (a numeric
# tolerance), not a print allowance: the minimums carry their own.
FIT_TOL = 1e-6  # mm


def _no_margin(margin: float) -> str:
    """": exactly that, no margin" for a fit at its limit to within `FIT_TOL`, else ""."""
    return ": exactly that, no margin" if abs(margin) <= FIT_TOL else ""
PARALLEL = math.cos(math.radians(1.0))


def _holder(node: Built, holes, what: str, decl, check: str = "screw_fits") -> Built:
    """The direct child of `node` whose own feature `holes` is: a child part's, or a part pattern's instance's;
    else refused, naming `check` (the check asking: `screw_fits`, `reach`)."""
    from aicad.core.part import PartPattern

    part = holes.owner
    child = node.children.get(part.name) if part is not None and part.owner is node.part else None
    if child is not None:
        return child
    if part is not None and part is not node.part and below(node.part, part):
        return resolve(node, part, decl)  # A1: a part exported up to a direct child, else refused naming the port
    pattern = next((p for p in vars(node.part).values() if isinstance(p, PartPattern) and p.prototype is part), None)
    holding = "both parts" if check == "screw_fits" else "it"
    if pattern is not None:
        message = (f"the {what} hole {holes.path} is {pattern.path}'s prototype's, which is never placed: pass a "
                   f"placed instance's holes, as self.{pattern.name}[0].{holes.name} (one {check} per instance)"
                   + ADDRESSING)
    else:
        message = (f"the {what} hole {holes.path} is not a hole of a direct child of {node.part.path}: {check} "
                   f"takes a direct child's holes (self.lid.screws) or a part pattern instance's "
                   f"(self.lids[0].screws), declared in the checks() of the assembly holding {holding}"
                   + ADDRESSING)
    raise EncapsulationError(message, path=node.part.path, source=decl.source)


def hole_as_placed(b: Built, a: HoleAxis) -> tuple[tuple, tuple, HoleAxis]:
    """A hole's mouth and its unit direction into the material, as placed, and the hole (to name it)."""
    d = a.direction
    if b.placement is not None:
        v = gp_Vec(*d).Transformed(b.placement)
        d = (v.X(), v.Y(), v.Z())
    return b.to_world(a.point), d, a


def _off_axis(tp: tuple, td: tuple, ip: tuple) -> float:
    """How far the point `ip` lies off the line through `tp` along `td`."""
    v = tuple(i - t for i, t in zip(ip, tp))
    along = sum(x * y for x, y in zip(v, td))
    return math.sqrt(max(sum(x * x for x in v) - along * along, 0.0))


def slot_world(b: Built, a: HoleAxis, spec) -> tuple | None:
    """A slotted clearance hole's `(unit direction, half length)` as placed (world), None for a
    hole that is not slotted (`kernel.holes.slot_vector`)."""
    from aicad.hole.kernel.holes import slot_vector

    got = slot_vector(a, spec)
    if got is None:
        return None
    v, half = got
    if b.placement is not None:
        w = gp_Vec(*v).Transformed(b.placement)
        v = (w.X(), w.Y(), w.Z())
    return v, half


def in_slot(tp: tuple, td: tuple, ip: tuple, slot) -> tuple[float, float]:
    """`(how far ip lies off the hole's axis across its slot, how far along the slot from its centre)` for the hole
    at `tp` along `td` and its `slot` (`slot_world`); `(off axis, 0)` for None: a round hole."""
    if slot is None:
        return _off_axis(tp, td, ip), 0.0
    v = tuple(i - t for i, t in zip(ip, tp))
    t = sum(x * y for x, y in zip(v, td))
    w = tuple(x - t * d for x, d in zip(v, td))
    along = sum(x * y for x, y in zip(w, slot[0]))
    across = tuple(x - along * s for x, s in zip(w, slot[0]))
    return math.sqrt(sum(x * x for x in across)), along


def screw_mouth(unit: Built, a: HoleAxis, holes, point: tuple, tol: float = 0.2) -> tuple | None:
    """Where a screw whose axis passes `point` (world, parallel to the hole) meets hole `a`'s mouth (world): the
    mouth, or along a slotted hole's slot to the screw; None when the screw passes more than `tol`
    off it (past a slot's free length by more)."""
    mouth, into, _ = hole_as_placed(unit, a)
    slot = slot_world(unit, a, holes.spec) if getattr(holes.spec, "slot_length", None) else None
    across, along = in_slot(mouth, into, point, slot)
    if across > tol or (slot is not None and abs(along) > slot[1] + tol):
        return None
    return mouth if slot is None else tuple(m + along * v for m, v in zip(mouth, slot[0]))


def _off(t_hole: tuple, i_point: tuple, slot) -> float:
    """How far the into point lies off the through hole's axis, along its slot's free length taken as on it."""
    across, along = in_slot(t_hole[0], t_hole[1], i_point, slot)
    if slot is None:
        return across
    return math.hypot(across, max(0.0, abs(along) - slot[1]))


def _paired(through: list, into: list, slots: list | None = None) -> list:
    """Each through hole with its nearest into hole, one to one (Decision 17), the nearest pairs taken first; a slotted
    through hole's `slots` (W3 `slot_world`, one per through hole) take any into hole along their free length as on the
    axis. Into holes left over have no screw (a plate over one of a pattern's taps, #64.5); a through hole left over
    pairs with None."""
    slots = slots or [None] * len(through)
    found = sorted((_off((tp, td), ip, slots[i]), i, j) for i, (tp, td, _) in enumerate(through)
                   for j, (ip, _, _) in enumerate(into))
    taken_t, taken_i, pairs = set(), set(), {}
    for _, i, j in found:
        if i not in taken_t and j not in taken_i:
            taken_t.add(i), taken_i.add(j)
            pairs[i] = j
    return [(through[i], into[pairs[i]] if i in pairs else None) for i in range(len(through))]


def _unpaired(through: list, into: list, slots: list | None) -> tuple | None:
    """The first through hole `_paired` leaves with no coaxial into hole (none left, or its pair off its axis by more
    than `COAXIAL`), as `(the through hole, (how far off, the nearest into hole's axis) or None)`; None when each
    has one."""
    slots = slots or [None] * len(through)
    for i, (t_hole, i_hole) in enumerate(_paired(through, into, slots)):
        if i_hole is not None and _off(t_hole[:2], i_hole[0], slots[i]) <= COAXIAL + 1e-9:
            continue
        near = min(((_off(t_hole[:2], ip, slots[i]), ia) for ip, _, ia in into), key=lambda x: x[0], default=None)
        return t_hole, near
    return None


def _slots(t_built: Built, through, t_holes: list) -> list | None:
    """Each through hole's `slot_world`, None when its spec is not slotted."""
    if getattr(through.spec, "slot_length", None) is None:
        return None
    return [slot_world(t_built, ta, through.spec) for _, _, ta in t_holes]


def _slot_note(t_built: Built, through, t_holes: list, i_holes: list) -> str:
    """A passing fit's words for a slotted through hole: where along the slots the screws sit, of
    their free length."""
    slots = _slots(t_built, through, t_holes)
    if slots is None:
        return ""
    at = [in_slot(tp, td, ip, slot)[1] for ((tp, td, _), (ip, _, _)), slot in
          zip(_paired(t_holes, i_holes, slots), slots)]
    lo, hi = min(at), max(at)
    where = f"{lo:+.2f}mm" if hi - lo < 0.005 else f"{lo:+.2f}mm to {hi:+.2f}mm"
    half = slots[0][1]
    return (f"; through {through.path}'s slots ({2 * half:g}mm free, +/-{half:g}mm), the screws {where} along them "
            f"from their centres")


def _aligned(node: Built, decl, t_built: Built, t_hole: tuple, i_hole: tuple, *, either_way: bool):
    """One screw_fits pair's alignment, as every `screw_fits` judges it (M6a; D1): the holes parallel (the same way
    round; `either_way`, a nut trap's, either) and coaxial within `COAXIAL`, as placed. Returns `(cos, along, off)`:
    the cosine between their directions, how far the into hole's mouth lies along the screw from the through hole's,
    and the offset; else the failing `HoleOutcome`, naming both holes."""
    (tp, td, ta), (ip, idir, ia) = t_hole, i_hole
    through, into = decl.through, decl.into
    pair = f"{ta.name(through)} and {ia.name(into)}"
    cos = sum(x * y for x, y in zip(td, idir))
    if cos < -PARALLEL and not either_way:
        return HoleOutcome(FAIL, f"{pair} face opposite ways: a screw enters the through hole's mouth and runs on "
                             "into the into hole's; drill one of them from its part's other face", None, None, ip)
    if (abs(cos) if either_way else cos) < PARALLEL:
        apart = math.degrees(math.acos(max(-1.0, min(1.0, abs(cos) if either_way else cos))))
        return HoleOutcome(FAIL, f"{pair} are not parallel ({apart:.1f}° apart): the screw cannot pass straight from one "
                             "into the other", None, None, ip)
    slot = slot_world(t_built, ta, through.spec) if getattr(through.spec, "slot_length", None) else None
    off, along_slot = in_slot(tp, td, ip, slot)
    if slot is not None and abs(along_slot) > slot[1] + COAXIAL + 1e-9:  # past the slot's end
        past = abs(along_slot) - slot[1]
        return HoleOutcome(FAIL, f"{ia.name(into)} lies {abs(along_slot):.2f}mm along {ta.name(through)}'s slot from its "
                             f"centre, {past:.2f}mm past its free +/-{slot[1]:g}mm: move {t_built.part.path} "
                             f"{past:.2f}mm along the slot, or lengthen the slot (hole.clearance(..., "
                             f"slot={2 * abs(along_slot):.3g}*mm))", round(past, 6) * mm, Bound("<=", COAXIAL * mm),
                       ip)
    if off > COAXIAL + 1e-9:
        move, mover = _move(node, tp, td, ip), t_built.part.path
        if isinstance(into, tuple):  # one of several into parts is off: move it, not the through part
            move, mover = tuple(-c for c in move), ia.built.part.path
        return HoleOutcome(FAIL, f"{ta.name(through)} is {off:.2f}mm off-axis from {ia.name(into)} (at most "
                             f"{COAXIAL:g}mm); move {mover} by {_shown(move)} to line them up", round(off, 6) * mm,
                       Bound("<=", COAXIAL * mm), ip)
    return cos, sum((i - t) * d for i, t, d in zip(ip, tp, td)), off


def _thread(built: Built) -> float | None:
    """A part's own thread when it is shorter than its tapped hole (a T-nut's height), else None."""
    thread_of = getattr(type(built.part), "thread_length", None)
    return thread_of(built.part) if callable(thread_of) else None


def _wall(built: Built, a: HoleAxis, profile, cache: dict) -> float | None:
    """How thick `built`'s part is along its hole `a` from the hole's mouth, as modelled (`through_depth`:
    the thinnest material run beside the bore), the most thread a tap there holds; None where no material is read.
    `cache` keeps each part's rays and each hole's reading for one check, and lists the axes read (`axes`)."""
    key = (id(built), id(a.holes), a.index, a.number)
    if key not in cache:
        rays = cache.setdefault(("rays", id(built)), Rays(built.local_body.shape))
        resolved = a.holes.spec.resolve(process_of(built.part, profile).value, profile)
        outline = outline_of(a, a.holes, resolved, print_direction_of(built.part, profile).value)
        depth = through_depth(rays, a, outline)
        cache[key] = depth if depth > 0 else None
        if cache[key] is not None:
            cache.setdefault("axes", []).append(a)
    return cache[key]


def _grip(to: float, bear: float) -> float:
    """The screw length a stack takes (Decision 16): from the head's bearing face, `bear` below the through hole's
    mouth (`bearing_depth`: a counterbore's floor below it, a flat head's top on or below it, a flat head on a plain
    hole above it), to the point `to` along the screw from that mouth (the into hole's mouth, a nut's far face)."""
    return to - bear


def measure_screw_fits(node: Built, decl, profile) -> HoleOutcome:
    """`decl` (a `ScrewFits`) on `node`'s placed children: coaxial pairs, the engagement past the grip read from the
    build (Decision 16), the blind depth; the worst pair reported (and the largest offset). A pair that faces
    opposite ways, or whose into hole starts before its through hole, fails naming both holes. A through part drawn
    as an envelope its screws run the height of (a KP pillow block, its foot not drawn: `grip_note()`) says so beside
    any length it names."""
    o = _screw_fits(node, decl, profile)
    t_built = _holder(node, decl.through, "through", decl)
    note_of = getattr(type(t_built.part), "grip_note", None)
    note = note_of(t_built.part) if callable(note_of) else None
    if note and (o.status == PASS or f"{size_name(decl.screw)}x" in o.message):
        o = replace(o, message=f"{o.message} ({note})")
    torque = getattr(decl, "torque", None)
    if torque is not None:  # R2 (spec §2): its preload, F = T/(K·d), K 0.2 to 0.3
        from aicad.checks import Input
        from aicad.structure.data import PRELOAD, cite, preload

        d = decl.screw.d.value
        lo, hi = preload(torque.value, d, 0.3), preload(torque.value, d, 0.2)
        o = replace(o, inputs=(*o.inputs, Input("preload", f"{lo:.4g}N to {hi:.4g}N a screw at {torque}: T/(K·d), "
                                                           f"K 0.3 to 0.2", "derived", cite(PRELOAD))))
    return o


def _screw_fits(node: Built, decl, profile) -> HoleOutcome:
    """`measure_screw_fits`'s measure, before a through part's `grip_note`."""
    through, group = decl.through, _group(decl.into)
    into = group[0]  # the group's kind: one spec and depth (`aicad.hole.screw_fits._one_kind`)
    t_built = _holder(node, through, "through", decl)
    i_holes = []
    for holes in group:  # several parts' holes, each pair by position
        i_built = _holder(node, holes, "into", decl)
        if t_built is i_built:
            raise ModelError(f"the through and into holes are both {t_built.part.path}'s: a screw joins two parts",
                             path=node.part.path, code="bad-check-args", source=decl.source)
        for a in hole_axes(i_built, holes):
            point, direction, _ = hole_as_placed(i_built, a)
            i_holes.append((point, direction, IntoAxis(a.index, a.number, a.point, a.direction, a.u, a.v, holes,
                                                       i_built)))
    t_holes = [hole_as_placed(t_built, a) for a in hole_axes(t_built, through)]
    if len(t_holes) != len(i_holes):  # (#64.5) each through hole pairs with its coaxial into hole, the rest are left
        alone = _unpaired(t_holes, i_holes, _slots(t_built, through, t_holes))
        if alone is not None:
            (tp, _, ta), near = alone
            nearest = "" if near is None else (f"; the nearest, {near[1].name()}, lies {near[0]:.2f}mm off its axis "
                                               f"(at most {COAXIAL:g}mm)")
            return HoleOutcome(FAIL, f"{ta.name(through)} has no into hole on its axis among the "
                                     f"{_count(len(i_holes), 'into hole')} of {group_path(decl.into)}: a screw there "
                                     f"has nothing to go into{nearest}; move {t_built.part.path} or the hole over one, "
                                     f"or leave the hole out", None, None, tp)
    if into.spec.purpose == "nut_trap":
        return _nut_fits(node, decl, t_holes, i_holes, t_built, profile)
    bear = bearing_depth(through.spec, decl.screw)
    lo_q, why = min_engagement(into.spec)
    lo, hi, length = lo_q.value, into.depth, decl.length.value
    size, kind = size_name(decl.screw), into.spec.purpose
    tl = getattr(into.spec, "thread_length", None)  # R2: a tapped hole's thread shorter than its drill
    if tl is not None:
        hi = tl.value
    # a through clinch standoff (SO, TSO) has no depth, but a screw runs at most its thread (`engage_most`): past its
    # far end the tip stands out of the sheet's far face (a nut's engage_most is None: a screw may run on through it)
    most = getattr(into.spec, "engage_most", None)
    run_out = kind == "clinch_thread" and hi is None and most is not None
    if run_out:
        hi = most.value
    # a bought part's own thread shorter than the least engagement (Mean Well's M4, L = 3,
    # in a supply's sheet-steel base): where the part's maker states that depth (`thread_source`), it is the most a
    # screw may run in, so the screw's tip stays its length tolerance under it (the longest of its lot) and the least
    # asked is a pitch under that (ISO 4753's chamfered point, its incomplete thread, engages nothing past it); the
    # pass warns short-engagement naming the rule it falls under. A depth no maker states (a supply of your own,
    # drawn 3mm, assumed) keeps the rule's failure, saying the depth is assumed
    maker = assumed = None
    drawn = hi
    # the length tolerance's room is asked before the maker's depth: a thread as deep as the least engagement (an M3's
    # 3mm) leaves a lot's longest screw no room, so it takes the maker's rule too
    short = hi is not None and hi - length_tolerance(length) < lo - FIT_TOL
    if short:
        word, stated = _maker_depth(node, decl, group, profile)
        if word == "assumed" and hi >= lo - FIT_TOL:
            word = None
        if word == "maker":
            tol = length_tolerance(length)
            pitch = decl.screw.pitch.value if getattr(decl.screw, "pitch", None) is not None else 0.0
            under = "is under" if hi < lo - FIT_TOL else "is no deeper than"
            maker = (f"; short-engagement: the maker's {hi:g}mm thread ({stated}) {under} {lo:g}mm ({why}): its tip "
                     f"stays its length tolerance {tol:g}mm under that depth ({LENGTH_TOL}) and engages at least a "
                     f"pitch ({pitch:g}mm) less (its chamfered point, ISO 4753)")
            hi = hi - tol
            lo, why = hi - pitch, f"the maker's {hi + tol:g}mm thread, less {tol:g}mm length tolerance and a pitch"
            lo_q = lo * mm
        elif word == "assumed":
            assumed = stated
    expected = f"{lo:g}mm to {hi:g}mm" if hi is not None else Bound(">=", lo_q)
    hole_text = (f"the {drawn:g}mm thread of the {into.depth:g}mm {kind} hole" if tl is not None and into.depth else
                 f"the {drawn:g}mm {kind} hole" if drawn is not None else f"the {kind} hole")
    # (carry-over 14): a part whose thread is shorter than its tapped hole (a T-nut: its height, the hole
    # on to the slot's floor) says so; a screw engages only its thread, its tip in the rest
    # a tap run through its part holds at most the part's own thickness along it (`_wall`): a longer
    # screw engages that much and its tip stands out of the far face; read as a thread, the plate's
    worst, widest, grips, walls = None, 0.0, [], {}
    for t_hole, i_hole in _paired(t_holes, i_holes, _slots(t_built, through, t_holes)):
        (_, _, ta), (ip, _, ia) = t_hole, i_hole
        i_built = ia.built  # each pair's own into part
        thread = _thread(i_built)
        if thread is None and kind == "tapped" and tl is None and into.depth is None:
            thread = _wall(i_built, ia, profile, walls)
        aligned = _aligned(node, decl, t_built, t_hole, i_hole, either_way=False)
        if isinstance(aligned, HoleOutcome):
            return aligned
        _, along, off = aligned
        if along < -FIT_TOL:
            return HoleOutcome(FAIL, f"the into hole {ia.name(into)} starts {-along:.2f}mm before the through hole "
                                 f"{ta.name(through)}, along the screw: a screw passes through= first, then into= "
                                 f"(place {i_built.part.path} beyond {t_built.part.path})", None, None, ip)
        grip, widest = _grip(along, bear), max(widest, off)
        grips.append((grip, ia.name(into)))
        engaged = length - grip
        margin = min(min(engaged, thread if thread is not None else engaged) - lo,
                     (hi - engaged) if hi is not None else math.inf)
        if worst is None or margin < worst[0]:
            worst = (margin, engaged, ip, f"{ta.name(through)} into {ia.name(into)}", i_built, thread, ia)
    margin, engaged, where, pair, i_built, thread, ia = worst
    plate = id(ia) in {id(a) for a in walls.get("axes", ())}  # the thread is the part's thickness
    measured = round(min(engaged, thread) if plate else engaged, 6) * mm
    if margin >= -FIT_TOL:
        threaded = min(engaged, thread) if thread is not None else engaged
        if plate and engaged > thread + FIT_TOL:
            said = (f"{size}x{length:g} engages {threaded:.1f}mm, all of {hole_text} ({i_built.part.path} is "
                    f"{thread:.3g}mm thick along it), its tip {engaged - thread:.1f}mm out of its far face")
        elif thread is not None and engaged > thread + FIT_TOL:
            said = (f"{size}x{length:g} engages {threaded:.1f}mm of its {thread:g}mm thread, its tip "
                    f"{engaged - thread:.1f}mm past it in {hole_text}")
        else:
            said = f"{size}x{length:g} engages {engaged:.1f}mm in {hole_text}"
        floor = ("; its tip at the thread's far end, no room past it" if run_out and hi - engaged <= FIT_TOL else
                 "; its tip at the hole's floor, no room past it"
                 if hi is not None and hi - engaged <= FIT_TOL and maker is None else "")
        short = _short_in_aluminium(decl, profile, i_built, kind, threaded, min(g for g, _ in grips),
                                    max(g for g, _ in grips), hi, lambda: thread if plate else
                                    _wall(i_built, ia, profile, walls))
        return _rated(decl, profile, HoleOutcome(PASS, f"{said} (needs {lo:g}mm{_no_margin(threaded - lo)}{floor}), "
                                                  f"coaxial within {widest:.2f}mm"
                                                  f"{_slot_note(t_built, through, t_holes, i_holes)}"
                                                  f"{_named_note(decl)}{short or ''}"
                                                  f"{maker or ''}",
                                             measured, expected, where,
                                             warns="short-engagement" if short or maker else None),
                      t_built, i_built, len(grips), min(g for g, _ in grips), threaded)
    uneven = max(grips)[0] - min(grips)[0] > FIT_TOL
    worst_pair = f" (worst: {pair})" if uneven else ""
    if plate and thread < lo - FIT_TOL:  # a plate thinner than the least engagement
        return HoleOutcome(FAIL, f"{size}x{length:g} engages at most {min(engaged, thread):.1f}mm: {i_built.part.path} is "
                             f"{thread:.3g}mm thick along {hole_text}, under the {lo:g}mm of thread {size} needs "
                             f"({why}){worst_pair}; no screw length fixes that: a thicker part or a boss round the hole, "
                             "or a nut behind it", measured, expected, where)
    if thread is not None and thread < lo - FIT_TOL:  # no length fixes a thread under the least engagement
        bottoms = (f", and it bottoms out, running {engaged:.1f}mm into {hole_text}"
                   if hi is not None and engaged > hi + FIT_TOL else "")
        return HoleOutcome(FAIL, f"{size}x{length:g} engages at most {min(engaged, thread):.1f}mm: {i_built.part.path}'s "
                             f"thread is {thread:g}mm, shorter than the {lo:g}mm of thread {size} needs ({why})"
                             f"{bottoms}{worst_pair}; no screw length fixes that: a taller nut (at least {lo:g}mm of "
                             "thread), or a smaller screw in a nut tapped for it", measured, expected, where)
    if assumed:  # no length engages the rule's least in a bought part's assumed depth
        fits = f": no length engages {lo:g}mm in {hole_text}; {assumed}"
    else:
        fits = _fitting(decl.screw, size, min(grips), max(grips), lo, hi, hole_text, kind, thread, plate)
    if engaged < lo - FIT_TOL:
        message = f"{size}x{length:g} engages only {engaged:.1f}mm < {lo:g}mm ({why}){fits}{worst_pair}"
    elif run_out:
        message = (f"{size}x{length:g} runs {engaged:.1f}mm into {hole_text}, through: its tip stands "
                   f"{engaged - hi:.1f}mm out of the {into.spec.item.name}'s far end, past the sheet's far face{fits}"
                   f"{worst_pair}")
    else:
        message = (f"{size}x{length:g} engages {engaged:.1f}mm, deeper than {hole_text}: it bottoms out{fits}"
                   f"{worst_pair}")
    return HoleOutcome(FAIL, message, measured, expected, where)


def _maker_depth(node: Built, decl, group: tuple, profile) -> tuple:
    """The maker's word for a bought part's own thread depth (`process` "none" by `process_of`),
    every into part's, read from its `thread_source(holes)` (a `PowerSupply`'s row's base_thread source):
    `("maker", the source)` when each states it; else, for bought parts, `("assumed", why the depth is not the
    maker's)`; `(None, None)` for a part that is made, which keeps the rule as it is."""
    found = []
    for holes in group:
        part = _holder(node, holes, "into", decl).part
        if process_of(part, profile, strict=False).value != "none":
            return None, None
        of = optional(type(part), "thread_source")
        found.append((part, of(part, holes) if callable(of) else None))
    missing = [p.path for p, src in found if not src]
    if not missing:
        return "maker", found[0][1]
    return "assumed", (f"{', '.join(missing)}'s drawn {group[0].depth:g}mm hole is assumed, not its maker's depth, "
            f"so the maker's rule (a screw up to that depth, short-engagement) is not taken: state the maker's thread "
            f"depth with its source (a SupplySpec's base_thread from its row's drawing)" if group[0].depth else
            f"{', '.join(missing)}'s thread depth is not its maker's (assumed)")


def _named_note(decl) -> str:
    """The words of a passing fit through a maker's hole that its drawing names for this screw and that is
    no wider than it (`hole.clearance(M2, d=2*mm, named=True)`): the screw goes in at no clearance, said, never
    hidden."""
    spec = decl.through.spec
    if not getattr(spec, "named", False) or decl.screw.d.value < spec.bore_d.value - 1e-9:
        return ""
    return (f"; through {decl.through.path}, the maker's {spec.bore_d.value:g}mm hole named for "
            f"{size_name(decl.screw)}: no clearance over its {decl.screw.d.value:g}mm nominal (the maker's call: an "
            f"external thread's major diameter is at most its nominal)")


def _short_in_aluminium(decl, profile, i_built: Built, kind: str, threaded: float, low: float, high: float,
                        hi: float | None, wall_of=lambda: None) -> str | None:
    """R2 spec §6: the words of a passing fit into a tapped hole of an aluminium part that engages less than 2·d
    (Nord-Lock's figure for full strength in aluminium, W2's `ENGAGE_ALU`), with the fix (`_engaging_fix`, over the
    pairs' grips `low` to `high`, within the part's thickness along the hole, `wall_of()`, read only here); None
    otherwise. A warning only: IFI's 1.3·d failure line for 8.8 into light alloys is a search summary, unfetched (the
    spec)."""
    from aicad.hole.checks import ENGAGE_ALU
    from aicad.process import material_of

    if kind != "tapped" or not str(material_of(i_built.part, profile).value).startswith("aluminium"):
        return None
    d = decl.screw.d.value
    need = ENGAGE_ALU.value * d
    if threaded >= need - FIT_TOL:
        return None
    fix = _engaging_fix(decl.screw, low, high, need, hi, wall_of()) or f"{need:g}mm of thread and a screw that " \
                                                                        f"engages it"
    return (f"; short-engagement: {threaded:.1f}mm engaged is under 2·d ({need:g}mm) in aluminium "
            f"({ENGAGE_ALU.source}): {fix}, or allow('short-engagement', reason=...)")


def _engaging_fix(screw, low: float, high: float, need: float, hi: float | None, wall: float | None = None) -> \
        str | None:
    """The shortest stock screw that engages `need` past the deepest grip `high` and stays within the hole's `hi` past
    the shallowest `low` (T10 m5: every pair, as `_fitting` reads them), else one in a tap deepened to what it
    engages; None when no stock length does. `wall` the part's thickness along the hole: a through tap
    (`hi` None) engages at most that, a longer screw's tip standing out of the far face; a deeper tap is offered only
    where the part holds its thread, else the tap run through it; under `need`, no length does."""
    size = size_name(screw)
    if wall is not None and wall < need - 1e-6:
        return (f"no screw engages {need:g}mm in a part {wall:.3g}mm thick along the hole: a thicker part or a boss "
                f"round it, or a nut behind it")
    room = None if hi is None else hi - (high - low)
    longer = fitting_length(screw, high, need, room)

    def reach(length, cap=None):
        least, most = length - high, length - low
        if cap is not None:
            least, most = min(least, cap), min(most, cap)
        return f"{least:.1f}mm" if most - least <= 1e-6 else f"{least:.1f}mm to {most:.1f}mm"

    def out(length):
        stands = length - low - wall
        return f", its tip {stands:.1f}mm out of the far face" if stands > FIT_TOL else ""

    if longer is not None:
        if hi is None and wall is not None:
            return f"an {size}x{longer:g} engages {reach(longer, wall)}{out(longer)}"
        return f"an {size}x{longer:g} engages {reach(longer)}"
    deeper = fitting_length(screw, high, need, None)
    if deeper is not None:
        thread = math.ceil(deeper - low - 1e-9)
        if wall is None or thread <= wall + 1e-6:
            return (f"an {size}x{deeper:g} in a deeper tap engages {reach(deeper)} (hole.tapped({size}, "
                    f"thread_length={thread:g}*mm))")
        return (f"an {size}x{deeper:g} in a tap run through the part ({wall:.3g}mm) engages {reach(deeper, wall)}"
                f"{out(deeper)} (hole.tapped({size}) through)")
    return None


GOVERNS_FIX = {  # what a screw_fits(load=) failure suggests, by what governs it
    "pull-out": "more screws, a larger size, or a nut trap (1.63kN in PETG, loaded into solid plastic)",
    "head bearing": "a washer or a larger head (its area under the head), or more screws",
    "shank bearing": "thicker plies, more screws, or a tighter clamp (a larger size's preload)",
    "pull and shear": "more screws or a larger size: each carries pull and shear together",
}


def _fix(governs: str, kind: str, slot: bool) -> str:
    """What a failure suggests: `GOVERNS_FIX`'s, a nut trap's own when the hole is one already."""
    if governs == "pull-out" and kind == "nut_trap":
        return ("more screws or a larger size, or the trap's pocket loaded into solid plastic (1.63kN in PETG), not a "
                "side slot's 0.84kN" if slot else "more screws or a larger size")
    return GOVERNS_FIX.get(governs, "more screws or a larger size")


def _rated(decl, profile, o: HoleOutcome, t_built: Built, i_built: Built, n: int, t_through: float,
           t_into: float, wall: float | None = None) -> HoleOutcome:
    """E1 (spec §4): a passing fit under `decl.load` (along the screws) and `decl.shear` (across them), each shared
    evenly by its `n` screws, rated per screw (`aicad.structure.joints.rate`, its boss's share of pull-out from the
    profile's walls and infill): a failure on a rating over 1 naming what governs and its fix; `capacity-unknown`
    when a capacity has no data; the ratings' lines in the record. `t_through` and `t_into` the plies the shank bears
    on (the grip; the engagement or the nut's height); `wall` a nut trap's wall over its nut. A warning the fit
    already carries (`screw-protrudes`) is kept, a rating's unknown capacity then said beside it."""
    from aicad.checks import Input
    from aicad.core.units import Quantity, force_text
    from aicad.structure import joints as jt

    if decl.load is None and decl.shear is None:
        return o
    pull = decl.load.value / n if decl.load is not None else 0.0
    across = decl.shear.value / n if decl.shear is not None else 0.0
    _, through = material_at(t_built.part, profile)
    _, into = material_at(i_built.part, profile)
    spec = _group(decl.into)[0].spec
    slot = spec.purpose == "nut_trap" and getattr(spec, "slot", None) is not None
    fdm = printer_settings(profile)
    boss = jt.boss_share(fdm.walls * fdm.nozzle.value, fdm.infill, decl.screw.d.value)
    rating = jt.rate(jt.Share(pull, across), kind=spec.purpose, screw=decl.screw, into=into, through=through,
                     case_kind=decl.kind, profile=profile, t_through=max(t_through, 0.0), t_into=max(t_into, 0.0),
                     slot=slot, boss=boss, wall=wall)
    inputs = tuple(Input(f"each screw ({decl.kind})", line, "derived", "aicad.structure.joints: each line names its "
                         "sources") for line in rating.lines)
    each = (f"each of {n} screws carries {force_text(Quantity(pull, 'force'))} along it and "
            f"{force_text(Quantity(across, 'force'))} across ({decl.kind})")
    if rating.use > 1:
        return HoleOutcome(FAIL, f"{o.message}, but {each}: its {rating.governs} is x{rating.use:.3g} of its capacity: "
                             f"{_fix(rating.governs, spec.purpose, slot)}", o.measured, o.expected, o.location,
                       inputs=inputs)
    if rating.unknown:
        return HoleOutcome(PASS, f"{o.message}; {each}: {rating.unknown}", o.measured, o.expected, o.location,
                       warns=o.warns or "capacity-unknown", inputs=inputs)
    governs = f", {rating.governs} governs" if rating.governs else ""
    return HoleOutcome(PASS, f"{o.message}; {each}: x{rating.use:.3g} of its capacity{governs}", o.measured, o.expected,
                   o.location, warns=o.warns, inputs=inputs)


def _trap_radius(spec) -> float:
    """A radius round a nut trap's axis in the plastic beside its bore and inside its pocket's flats (mm): halfway
    between them."""
    bore = max(sg.d.value for sg in spec.segments if sg.shape == "circle") / 2
    flats = next(sg.d.value for sg in spec.segments if sg.shape == "hex") / 2
    return (bore + flats) / 2


def _trap_reads(rays: Rays, ia: HoleAxis, spec, cos: float, inset: float, depth: float) -> tuple:
    """A through nut trap's `(wall, beyond)` (mm, None where no material is read), from the plastic past its pocket's
    end along the hole (rays round the bore in the pocket's footprint): drilled the screw's way, `wall` (between the
    nut and the part's face toward the head) is its inset and `beyond` that plastic, on to the part's far face;
    drilled from the far side, `wall` is that plastic, back to the face toward the head, and `beyond` None (its mouth
    is the far face)."""
    r = _trap_radius(spec)
    runs = [rays.run(ia.at(inset + depth + STEP, r, 2 * math.pi * k / ACROSS), ia.direction) for k in range(ACROSS)]
    runs = [x + STEP for x in runs if x is not None]
    if not runs:
        return (inset, None) if cos > 0 else (None, None)
    return (inset, max(runs)) if cos > 0 else (min(runs), None)  # the far face's farthest; the wall's thinnest


def _nut_fits(node: Built, decl, t_holes: list, i_holes: list, t_built: Built, profile) -> HoleOutcome:
    """`screw_fits` into a nut trap (D1 Decision 16): each pair aligned as every screw_fits is (`_aligned`, either
    way round); the nut pulled toward the head, at the pocket's near end (a trap drilled the screw's way) or its floor
    (one drilled from the far side, whose bore must reach the screw's side); the grip from the head's bearing face to
    the nut's far face (`_grip`); the tip one pitch past it and, into a blind trap, not past the bore's end. A through
    trap whose screw's tip stands out of the part's far face passes, warning `screw-protrudes` (E1 Fix C1), naming
    the length that ends inside (`_ends_inside`), unless the tip runs into a part (`_tip_hits`): that fails. The
    worst pair is reported, named when the pairs' grips differ; the wall over its nut goes to the rating
    (`load=`). Each pair's into hole is read on its own part (into= may be several parts' traps)."""
    through, into, screw = decl.through, _group(decl.into)[0], decl.screw
    path = group_path(decl.into)
    inset, depth, nut_h, pitch = nut_geometry(into.spec)
    bear, length, size = bearing_depth(through.spec, screw), decl.length.value, size_name(screw)
    worst, pairs, walls, outs, rays_of = None, [], [], [], {}

    def rays_on(built: Built) -> Rays:
        if id(built) not in rays_of:
            rays_of[id(built)] = Rays(built.local_body.shape)
        return rays_of[id(built)]

    for t_hole, i_hole in _paired(t_holes, i_holes, _slots(t_built, decl.through, t_holes)):
        (tp, td, ta), (ip, _, ia) = t_hole, i_hole
        i_built = ia.built
        aligned = _aligned(node, decl, t_built, t_hole, i_hole, either_way=True)
        if isinstance(aligned, HoleOutcome):
            return aligned
        cos, along, _ = aligned
        if cos < 0 and into.depth is not None:  # blind, from the far side: does its bore come through to the screw?
            short = rays_on(i_built).run(ia.at(into.depth + 1e-3), ia.direction)
            if short is not None and short > 1e-6:
                return HoleOutcome(FAIL, f"{ia.name(into)} is a blind trap drilled from the far side: its bore stops "
                                     f"{short:.1f}mm short of {i_built.part.path}'s face toward the screw, so a screw "
                                     f"through {ta.name(through)} cannot reach its nut; leave depth= out so the bore "
                                     "runs through", None, None, ip)
        n0 = along + inset if cos > 0 else along - inset - depth
        if n0 < -FIT_TOL:
            return HoleOutcome(FAIL, f"the nut's pocket in {ia.name(into)} starts {-n0:.2f}mm before the through hole "
                                 f"{ta.name(through)}: a screw passes through= first, then the nut", None, None, ip)
        grip = _grip(n0 + nut_h, bear)  # to the nut's far face, as a screw's length counts
        past = length - grip
        room = (along + into.depth - n0 - nut_h) if cos > 0 and into.depth is not None else None
        pairs.append((grip, room))
        margin = min(past - pitch, (room - past) if room is not None else math.inf)
        if worst is None or margin < worst[0]:
            worst = (margin, past, grip, room, ip, f"{ta.name(through)} into {ia.name(into)}", i_built)
        if into.depth is None:  # a through trap: the wall over its nut, and where its far face is along the screw
            wall, beyond = _trap_reads(rays_on(i_built), ia, into.spec, cos, inset, depth)
            walls.append(wall)
            far = along if cos < 0 else (along + inset + depth + beyond if beyond is not None else None)
            if far is not None:  # the tip stands `length + bear - far` out; the room past the nut's far face
                outs.append(_Out(length + bear - far, far - (n0 + nut_h), grip, f"{ta.name(through)} into "
                                 f"{ia.name(into)}", cos, tuple(p + far * d for p, d in zip(tp, td)), td,
                                 i_built.part.path))
        elif cos > 0:
            walls.append(inset)
    margin, past, grip, room, where, pair, i_built = worst
    expected = Bound(">=", pitch * mm)
    uneven = max(g for g, _ in pairs) - min(g for g, _ in pairs) > FIT_TOL
    worst_pair = f" (worst: {pair})" if uneven else ""
    if margin >= -FIT_TOL:
        message = (f"{size}x{length:g} reaches {past:.1f}mm past the nut in {path} (needs one pitch, "
                   f"{pitch:g}mm{_no_margin(past - pitch)}){worst_pair}")
        warns = None
        out = max(outs, default=None, key=lambda o: o.stands)
        if out is not None and out.stands > FIT_TOL:
            several = out.stands - min(o.stands for o in outs) > FIT_TOL
            fix = _ends_inside(screw, size, into.spec, outs, pitch, depth, [w for w in walls if w is not None])
            stands = f", but its tip stands {out.stands:.1f}mm out of {out.part}'s far face"
            hit = _tip_hits(node, outs, screw)
            if hit is not None:
                runs, part, at = hit
                return HoleOutcome(FAIL, f"{message}{stands}, {runs:.1f}mm into {part}{f' ({at})' if several else ''}: "
                                     f"{fix}", round(past, 6) * mm, expected, where)
            message += (f"{stands}{f' ({out.at})' if several else ''}: {fix}; or allow('screw-protrudes', "
                        f"reason=...) where nothing meets that face")
            warns = "screw-protrudes"
        known = [w for w in walls if w is not None]
        return _rated(decl, profile, HoleOutcome(PASS, message, round(past, 6) * mm, expected, where, warns=warns),
                      t_built, i_built, len(pairs), min(g for g, _ in pairs) - nut_h, nut_h,
                      min(known) if known else None)
    # the shortest stock length one pitch past every pair's nut, within every blind pair's room
    deepest = max(g for g, _ in pairs)
    limits = [g + r for g, r in pairs if r is not None]
    best = fitting_length(screw, deepest, pitch, min(limits) - deepest if limits else None)
    fix = f"; {size}x{best:g} reaches {best - grip:.1f}mm past it" if best is not None else ""
    if past < pitch - FIT_TOL:
        return HoleOutcome(FAIL, f"{size}x{length:g} reaches only {past:.1f}mm past the nut in {path} (its far face "
                             f"{grip:.1f}mm from the head; needs one pitch, {pitch:g}mm){fix}{worst_pair}",
                       round(past, 6) * mm, expected, where)
    return HoleOutcome(FAIL, f"{size}x{length:g} runs {past - room:.1f}mm into the blind trap's floor in {path}"
                         f"{fix}{worst_pair}", round(past, 6) * mm, expected, where)


class _Out(NamedTuple):
    """A through nut trap's pair whose tip may stand out of its part (mm, as placed): how far it `stands` out of the
    far face, the `room` from the nut's far face to it, the pair's `grip`, its name (`at`), the `cos` between the
    holes (below 0: the trap drilled from the far side, opening on that face), and where the screw crosses that face
    (`start`) and runs on (`direction`)."""

    stands: float
    room: float
    grip: float
    at: str
    cos: float
    start: tuple
    direction: tuple
    part: str = ""  # the part it stands out of (each pair's own)


def _ends_inside(screw, size: str, spec, outs: list, pitch: float, depth: float, walls: list) -> str:
    """What a tip standing out of a through trap's part suggests: the shortest stock length one pitch past every
    pair's nut that ends inside; else, for a trap drilled from the far side (unslotted), whose nut sits on its
    pocket's floor, a deeper pocket (`depth=`), which brings the nut toward the head and leaves the tip where it was,
    taking the longest stock length that ends inside, with a wall left over the nut; else bury the nut or thicken."""
    deepest = max(o.grip for o in outs)
    best = fitting_length(screw, deepest, pitch, min(o.room + o.grip - deepest for o in outs))
    if best is not None:
        return f"{size}x{best:g} reaches {best - deepest:.1f}mm past the nut and ends inside"
    if all(o.cos < 0 for o in outs) and getattr(spec, "slot", None) is None and size.startswith("M"):
        flush = min(o.grip + o.room for o in outs)  # the length whose tip ends at the face
        fits = [float(n) for n in stock_lengths(screw) if n <= flush + FIT_TOL]
        if fits:
            length = fits[-1]
            new = math.ceil((depth + deepest - length + pitch) * 10 - 1e-6) / 10  # one pitch past, to 0.1mm
            extra, wall = new - depth, min(walls, default=None)
            if wall is None or extra < wall - FIT_TOL:
                left = f" and leaving a {wall - extra:.1f}mm wall over the nut" if wall is not None else ""
                return (f"a deeper pocket, hole.nut_trap({size}, depth={new:g}mm), takes an {size}x{length:g} "
                        f"{length - deepest + extra:.1f}mm past the nut, ending {flush - length:.1f}mm inside{left}")
    return ("no stock length reaches a pitch past the nut and ends inside: bury the nut deeper (a slotted trap's "
            "inset=) or thicken the part")


def _tip_hits(node: Built, outs: list, screw) -> tuple | None:
    """Whether a tip standing out of a through trap's part runs into a part of `node` (any of its placed bodies):
    `(how far, the part's path, the pair)` for the deepest, read along rays from where the screw crosses the far
    face (its axis and `ACROSS` round it, inside the thread) to the tip; else None."""
    from aicad.kernel.measure import placed_bodies

    standing = [o for o in outs if o.stands > FIT_TOL]
    r = 0.45 * screw.d.value
    worst = None
    for built, body in placed_bodies(node):
        rays = Rays(body.shape)
        for o in standing:
            u, v = _across(o.direction)
            for k in range(ACROSS + 1):
                a = 2 * math.pi * k / ACROSS
                off = (0.0, 0.0, 0.0) if k == ACROSS else tuple(r * (math.cos(a) * x + math.sin(a) * y)
                                                                 for x, y in zip(u, v))
                start = tuple(s + STEP * d + w for s, d, w in zip(o.start, o.direction, off))
                if rays.inside(start):
                    t = 0.0
                else:
                    t = next(iter(rays.params(start, o.direction)), None)
                    if t is None:
                        continue
                runs = o.stands - STEP - t
                if runs > FIT_TOL and (worst is None or runs > worst[0]):
                    worst = (runs, built.part.path, o.at)
    return worst


def _across(d: tuple) -> tuple[tuple, tuple]:
    """Two unit vectors square to the unit `d` and to each other."""
    ref = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = (d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0])
    n = math.sqrt(sum(x * x for x in u))
    u = tuple(x / n for x in u)
    return u, (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])


def _fitting(screw, size: str, shallowest: tuple, deepest: tuple, lo: float, hi: float | None, hole_text: str,
             kind: str, thread: float | None = None, plate: bool = False) -> str:
    """What a failure suggests: the shortest stock length that engages `lo` to `hi` past every pair's grip (the
    pairs' grips span `shallowest` to `deepest`, each `(grip, into hole's name)`), else, for a metric screw, the
    nearest stock lengths either side and what each lacks or exceeds, else the range of lengths that would, else
    why no one length does. `thread` a part's own thread shorter than its hole (a T-nut's): the engagement
    said is at most it, the tip past it, as the passing message says it; with `plate` it is the part's
    thickness along a through tap, the tip out of its far face."""
    (low, low_hole), (high, _) = shallowest, deepest
    room = None if hi is None else hi - (high - low)
    if room is not None and room < lo - 1e-9:
        return (f"; no one length fits every pair, since their grips differ by {high - low:.1f}mm, more than the "
                f"{hi - lo:g}mm the hole allows; make the stacks even")
    best = fitting_length(screw, high, lo, room)
    if best is not None:
        least, most = best - high, best - low
        if thread is not None and most > thread + 1e-6:
            past = most - thread
            reach = (f"{min(least, thread):.1f}mm" if high - low <= 1e-6 else
                     f"{min(least, thread):.1f}mm to {thread:.1f}mm")
            up = '' if high - low <= 1e-6 else 'up to '
            if plate:
                return f"; {size}x{best:g} engages {reach} in {hole_text}, its tip {up}{past:.1f}mm out of its far face"
            reach += f" of its {thread:g}mm thread, its tip {up}{past:.1f}mm past it"
        else:
            reach = f"{least:.1f}mm" if high - low <= 1e-6 else f"{least:.1f}mm to {most:.1f}mm"
        return f"; {size}x{best:g} engages {reach} in {hole_text}"
    fits = f"a length from {high + lo:.1f}mm" + (f" to {low + hi:.1f}mm" if hi is not None else "") + " fits"
    short, long = nearest_lengths(low, high, lo, hi, stock_lengths(screw)) if size.startswith("M") else (None, None)
    if short is None and long is None:
        return f"; {fits}"
    said = []
    if short is not None:
        said.append(f"{size}x{short:g} engages {short - high:.1f}mm < {lo:g}mm")
    if long is not None:
        over = round(long - low - hi, 2) + 0.0
        hole_name = "the pilot" if kind == "pilot" else f"the {kind} hole"
        if thread is not None:  # a T-nut's hole runs to the slot's floor: no deeper
            said.append(f"{size}x{long:g} bottoms out {over:g}mm in {low_hole}, whose hole goes no deeper (a "
                        f"T-nut's ends at the slot's floor) — lift its head {over:g}mm or more (a washer or spacer "
                        f"under it, or a thicker plate)")
        else:
            said.append(f"{size}x{long:g} bottoms out {over:g}mm in {low_hole} — deepen {hole_name} {over:g}mm or "
                        "raise the post")
    else:
        said.append(f"the stock lengths stop at {size}x{stock_lengths(screw)[-1]:g}: {fits}")
    return "; no stock length fits: " + "; ".join(said)


def _move(node: Built, tp: tuple, td: tuple, ip: tuple) -> tuple:
    """How far to move the through hole's part, in `node`'s own frame (as its `.at()` takes it), to put the through
    hole's axis (`tp` along `td`, world) through the into hole's mouth `ip`."""
    v = tuple(i - t for i, t in zip(ip, tp))
    along = sum(x * y for x, y in zip(v, td))
    move = tuple(x - along * d for x, d in zip(v, td))
    if node.placement is not None:
        w = gp_Vec(*move).Transformed(node.placement.Inverted())
        move = (w.X(), w.Y(), w.Z())
    return move


def _shown(p: tuple) -> str:
    return "(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in p) + ")mm"  # + 0.0: never -0


def run_hole_check(node, decl, call):
    """`HoleCheck`'s measurer (`aicad.checks.Measured`)."""
    from aicad.kernel.measure import check_result

    o = measure_hole_check(node, decl, call.profile)
    return check_result(node, decl, o.status, o.message, o.measured, o.expected, location=o.location)


def run_screw_fits(node, decl, call):
    """`ScrewFits`' measurer (`aicad.checks.Measured`)."""
    from aicad.kernel.measure import check_result

    o = measure_screw_fits(node, decl, call.profile)
    return check_result(node, decl, o.status, o.message, o.measured, o.expected, location=o.location, warns=o.warns,
                   inputs=o.inputs)


def child_depth(child: Built, a, into, radius: float) -> float:
    """How deep a through bore runs: the body's extent along its axis, read by a ray beside the bore (`radius` out
    from its axis: one down the axis passes through the hole and meets nothing)."""
    start = child.to_world(a.at(-1e-3, radius))
    params = Rays(child.shape).params(start, into)
    return max(params) - 1e-3 if params else 0.0
