"""Through cuts stop at the wall they start in (2026-10-27: the PC case's finding 1, the drill's finding 4).

A cut with no depth (`Holes(d)`, a cut `Extrude` with `depth=None`, or `until="next"` said outright) goes through the
material it starts in and stops where it first comes out: a hole in a box's rear panel leaves the front panel whole,
and a vent through a housing's shell leaves the boss behind it whole. `until="all"` goes through everything on its
axis, as every through cut did before.

How (`wall_reach`): rays along the cut's direction from points of its section (`section_starts` for a sketch: a grid
inside it; `ring_starts` for a hole: the centre and two rings), each read by `AxialRays` into its runs of material.
The rays that start in material are the wall (all of them, when none does: a sketch off the body, the wall the
first material each meets); each ray's first run ends where it comes out, a re-entry within `bridge` across air the
material encloses (a cross bore, a channel) counted as the same material. The deepest of those is where the wall ends, and the cut runs `EXIT_MARGIN`
past it, at most half the gap to the material it meets next. A wall whose far side runs deeper between the rays
(a window through a tube) is found after the cut, by the floor it leaves, and measured again by a boolean
(`piece_reach`).

`second_wall` reads the same rays for a blind cut: a depth that runs out of its wall and into more material is
the lint `cut-second-wall`. `next_faces` finds the faces an add extrude's `until="next"` grows to."""
import math
from dataclasses import dataclass, field

from aicad.core.graph import FeatureInstance
from aicad.kernel.frames import Frame
from aicad.core.vec import cross as _cross

Vec = tuple[float, float, float]

EXIT_MARGIN = 0.5  # mm: how far a through cut's tool runs past where it comes out (less in a narrower gap)
RAY_RING = 0.5  # share of the bore's radius: the ring of axial rays round the centre ray (inside a D's flat)
RAY_COUNT = 8  # rays on that ring
RAY_STEP = 1e-3  # mm: how far inside the drilled face a ray starts, so it starts in the material
NAMED_BEYOND = 3  # how many faces of the material beyond a note names
GRID = 5  # a section's rays: a GRID x GRID grid over its box, the points inside it (finer when too few fall inside)
SECOND_WALL_CODE = "cut-second-wall"  # warning: a blind cut runs out of its wall and into more material
# what a `cut-second-wall` says to do: a hole's (`Holes(depth, until="all")` goes to its depth through every wall),
# a cut Extrude's (a depth or until=, not both: through everything)
HOLE_SECOND_WALL_FIX = ('drop depth= to stop at the wall it starts in, give until="all" with the depth if it is meant '
                        'to go through both (to that depth, through every wall on the way), or drill each wall from '
                        'its own face')
CUT_SECOND_WALL_FIX = ('drop depth= to stop at the wall it starts in, give until="all" (no depth) if it is meant to go '
                       'through both, or cut each wall from its own face')
STOPS_CODE = "cut-stops-at-wall"  # info: a through extrude cut stopped short of more material on its axis
THROUGH_MODES = ("next", "all")  # `until=` of a through cut: its wall (the default), or everything


class AxialRays:
    """Rays through one body (`IntCurvesFace_ShapeIntersector`, loaded once per feature): where each leaves the
    material it starts in and where it next meets material, with that face."""

    def __init__(self, shape):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

        self.shape = shape
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(shape, 1e-6)
        self.classifier = BRepClass3d_SolidClassifier(shape)

    def _inside(self, point) -> bool:
        from OCP.TopAbs import TopAbs_IN
        from OCP.gp import gp_Pnt

        self.classifier.Perform(gp_Pnt(*point), 1e-6)
        return self.classifier.State() == TopAbs_IN

    def runs(self, start: Vec, direction: Vec, outside: bool = False) -> list | None:
        """The runs of material along the ray from `start` (mm along it), in order: `[(lo, hi, face), ...]`, the
        first from 0 when it starts in material, each later one entered on `face`. None when `start` is outside the
        body, unless `outside`: then every run it meets (none: an empty list). A ray grazing a face is not taken for a
        way out."""
        from OCP.IntCurveSurface import IntCurveSurface_TransitionOnCurve as Way
        from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

        self.hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-9, 1e7)
        found = sorted(((self.hits.WParameter(k), k) for k in range(1, self.hits.NbPnt() + 1)), key=lambda h: h[0])
        crossings, ways = [], []  # each crossing, and the ways the ray goes there: into the body, out of it
        for t, k in found:
            if not crossings or t - crossings[-1][0] > 1e-7:
                crossings.append((t, self.hits.Face(k)))
                ways.append(set())
            ways[-1].add(self.hits.Transition(k))
        # In and out by turns, the crossings say what lies between them; where they do not (a graze, an edge), it is
        # classified, which on a freeform body costs a thousand times more.
        turns = [next(iter(w)) if len(w) == 1 else None for w in ways]
        told = bool(turns) and turns[-1] == Way.IntCurveSurface_Out and all(
            {p, q} == {Way.IntCurveSurface_In, Way.IntCurveSurface_Out} for p, q in zip(turns, turns[1:]))
        inside = turns[0] == Way.IntCurveSurface_Out if told else self._inside(start)
        if not inside and not outside:
            return None
        out, lo, face = [], (0.0 if inside else None), None  # the run being read: from lo, entered on face
        for j, (t, hit) in enumerate(crossings):
            if j + 1 == len(crossings):
                now = False
            elif told:
                now = turns[j] == Way.IntCurveSurface_In
            else:
                mid = (t + crossings[j + 1][0]) / 2
                now = self._inside(tuple(s + mid * d for s, d in zip(start, direction)))
            if lo is not None and not now:
                out.append((lo, t, face))
                lo = None
            elif lo is None and now:
                lo, face = t, hit
        if lo is not None:  # never left (no crossing found): the material runs to the start alone
            out.append((lo, lo, face))
        return out


def ring_starts(f: Frame, centre: Vec, axis: Vec, r: float, rings: tuple = (RAY_RING,)) -> list[Vec]:
    """Where a hole's axial rays start: the centre and `RAY_COUNT` points on each ring (a share of `r`) round it,
    each `RAY_STEP` along `axis` from the drilled plane."""
    out = [tuple(c + RAY_STEP * a for c, a in zip(centre, axis))]
    for share in rings:
        for k in range(1, RAY_COUNT + 1):
            a, b = share * r * math.cos(2 * math.pi * k / RAY_COUNT), share * r * math.sin(2 * math.pi * k / RAY_COUNT)
            out.append(tuple(c + a * u + b * v + RAY_STEP * n for c, u, v, n in zip(centre, f.u, f.v, axis)))
    return out


def section_starts(sf, axis: Vec) -> list[Vec]:
    """Where a sketch section's rays start: the points of a `GRID` x `GRID` grid over its box (cell centres) that lie
    inside the section, a quarter cell clear of its edges where any are (finer grids when none is), each `RAY_STEP`
    along `axis` from the sketch plane."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt

    from aicad.kernel.faces import extent_along

    f = sf.frame
    u0, u1 = extent_along(sf.face, f.origin, f.u)
    v0, v1 = extent_along(sf.face, f.origin, f.v)

    def inside(u, v) -> bool:
        return BRepClass_FaceClassifier(sf.face, gp_Pnt(*f.point(u, v)), 1e-7).State() == TopAbs_IN

    for n in (GRID, 4 * GRID, 16 * GRID):
        du, dv = (u1 - u0) / n, (v1 - v0) / n
        grid = [(u0 + (i + 0.5) * du, v0 + (j + 0.5) * dv) for i in range(n) for j in range(n)]
        held = [(u, v) for u, v in grid if inside(u, v)]
        clear = [(u, v) for u, v in held
                 if all(inside(u + a, v + b) for a, b in ((du / 4, 0), (-du / 4, 0), (0, dv / 4), (0, -dv / 4)))]
        chosen = clear or held
        if chosen:
            return [tuple(c + RAY_STEP * a for c, a in zip(f.point(u, v), axis)) for u, v in chosen]
    return [tuple(c + RAY_STEP * a for c, a in zip(f.origin, axis))]


@dataclass
class Wall:
    """The wall a through cut starts in, along its axis from its plane (mm): `depth` where it comes out (the deepest
    ray), `length` the cut's (past it by the exit margin), `beyond` where the rays meet material again, nearest
    first, with the faces they meet it on."""

    depth: float
    length: float
    beyond: list = field(default_factory=list)  # [(depth, face)], nearest first


def _first_runs(rays: AxialRays, starts: list[Vec], axis: Vec) -> list[tuple[Vec, list]]:
    """`(start, runs)` of each ray that starts in material; when none does, of each ray from where it first meets
    material (rays that meet none left out)."""
    found = [(s, r) for s, r in ((s, rays.runs(s, axis)) for s in starts) if r]
    if found:
        return found
    return [(s, r) for s, r in ((s, rays.runs(s, axis, outside=True)) for s in starts) if r]


def _across(axis: Vec) -> list[Vec]:
    """Four directions across `axis`, 45deg apart."""
    a = max(range(3), key=lambda i: -abs(axis[i]))
    seed = tuple(1.0 if i == a else 0.0 for i in range(3))
    e1 = _unit(_cross(axis, seed))
    e2 = _cross(axis, e1)
    h = math.sqrt(0.5)
    return [e1, e2, tuple(h * (x + y) for x, y in zip(e1, e2)), tuple(h * (x - y) for x, y in zip(e1, e2))]


def _unit(a: Vec) -> Vec:
    n = math.sqrt(sum(c * c for c in a))
    return tuple(c / n for c in a)


def _enclosed(rays: AxialRays, point: Vec, axis: Vec, reach: float) -> bool:
    """Whether the air at `point` lies inside one wall (a cross bore, a channel, a groove across it), not between two
    walls: along some line across `axis` it meets material within `reach` (the gap's own length along the axis). The
    gap between two plates is open across, as far as their edges or what joins them."""
    for d in _across(axis):
        for sign in (1, -1):
            runs = rays.runs(point, tuple(sign * c for c in d), outside=True)
            if runs and runs[0][0] <= reach:
                return True
    return False


def wall_end(rays: AxialRays, start: Vec, axis: Vec, found: list, bridge: float) -> tuple[float, int]:
    """Where a ray's first run of material ends, a re-entry within `bridge` across air the wall closes round (a cross
    bore, a channel: `_enclosed`) counted as the same material, and the index of the run after it."""
    end, k = found[0][1], 1
    while k < len(found) and found[k][0] - end < bridge:
        gap, mid = found[k][0] - end, (end + found[k][0]) / 2
        if not _enclosed(rays, tuple(s + mid * a for s, a in zip(start, axis)), axis, gap):
            break  # a gap open to the side: the next wall
        end, k = max(end, found[k][1]), k + 1
    return end, k


def wall_reach(rays: AxialRays, starts: list[Vec], axis: Vec, bridge: float) -> Wall | None:
    """The wall the rays from `starts` along `axis` start in (the module's docstring); None when no ray meets
    material."""
    found = _first_runs(rays, starts, axis)
    if not found:
        return None
    exits, met = [], []
    for start, runs in found:
        end, k = wall_end(rays, start, axis, runs, bridge)
        exits.append(RAY_STEP + end)
        if k < len(runs):
            met.append((RAY_STEP + runs[k][0], runs[k][2]))
    depth = max(exits)
    beyond = sorted((m for m in met if m[0] > depth + 1e-6), key=lambda m: m[0])
    margin = EXIT_MARGIN if not beyond else min(EXIT_MARGIN, (beyond[0][0] - depth) / 2)
    return Wall(depth, depth + margin, beyond)


def second_wall(rays: AxialRays, starts: list[Vec], axis: Vec, bridge: float, depth: float) -> list | None:
    """For a blind cut `depth` deep: `[(depth, face)]` where its rays run out of the wall they start in and into more
    material within that depth, nearest first; None when none does (a depth within its wall, or one that comes out
    into air)."""
    met = []
    for start, runs in _first_runs(rays, starts, axis):
        _, k = wall_end(rays, start, axis, runs, bridge)
        if k < len(runs) and RAY_STEP + runs[k][0] < depth - 1e-3:
            met.append((RAY_STEP + runs[k][0], runs[k][2]))
    return sorted(met, key=lambda m: m[0]) or None


def piece_reach(shape, prism, origin: Vec, axis: Vec, within: float) -> float | None:
    """Where the material a through cut starts in ends, read by a boolean: the pieces `prism` (the section swept
    through everything) has in common with `shape` that start within `within` of the plane (where the rays came out
    of the wall: a piece further on is more material), their deepest point (mm along `axis` from `origin`); None
    when OCCT cannot do the boolean, or no piece starts there."""
    from aicad.kernel.faces import extent_along, solids_of
    from aicad.kernel.nondestructive import BooleanFailed, nd_common

    try:
        pieces = [extent_along(s, origin, axis) for s in solids_of(nd_common(shape, prism).Shape())]
    except BooleanFailed:  # unmeasured: the caller keeps the rays' reading
        return None
    held = [hi for lo, hi in pieces if lo < within]
    return max(held) if held else None


def second_wall_notes(feature, met: dict, count: int, what: str, fix: str) -> list[tuple]:
    """The `cut-second-wall` notes of a blind cut or hole `feature`, one per pattern instance that runs out of its
    wall and into more material: `met` maps each such instance's index (None: the feature is no pattern) to its
    readings `[(at, depth in, faces named), ...]`, one per hole or pocket of it that does, `at` its (u, v) offset or
    None; `count` is how many holes or pockets an instance has, `what` names one (`the hole (Ø6mm, depth=40mm)`) and
    `fix` is the advice after the reading. Each note is `(feature, code, message, flags)`, its flags the instance
    (`FeatureInstance(feature, i)`) or the feature, so `allow("cut-second-wall", on=)` names the hole that does."""
    out = []
    for index, readings in met.items():
        nearest = min(readings, key=lambda r: r[1])
        named = next((r[2] for r in readings if r[2]), "")
        offsets = [r[0] for r in readings if r[0] is not None]
        where = (f" at {' and '.join(f'({u:g}, {v:g})mm' for u, v in offsets[:NAMED_BEYOND])}"
                 + (f" and {len(offsets) - NAMED_BEYOND} more" if len(offsets) > NAMED_BEYOND else "")
                 if offsets and count > 1 else "")
        whose = (f"{what}{where}" if len(readings) == 1
                 else f"{len(readings)} of its {count}: {what}{where},")
        runs = "runs" if len(readings) == 1 else "run"
        head = f"{str(feature).rpartition('.')[2]}[{index}]: " if index is not None else ""  # as after `self.`
        message = (f"{head}{whose} {runs} out of the material it starts in and into more material "
                   f"{round(nearest[1], 2):g}mm in{named}: {fix}")
        flags = (FeatureInstance(feature, index) if index is not None else feature,)
        out.append((feature, SECOND_WALL_CODE, message, flags))
    return out


def faces_named(table, faces, name_of) -> str:
    """` (face, face)`: up to `NAMED_BEYOND` of `faces` by their names in `table` (`name_of`), or ''."""
    names = []
    for face in faces:
        name = name_of(table, face)
        if name is not None and name not in names:
            names.append(name)
    return f" ({', '.join(names[:NAMED_BEYOND])})" if names else ""


def next_faces(shape, sf, direction: int) -> list:
    """The faces an add extrude's `until="next"` grows to: those its section's rays (from the sketch plane along
    `direction`·n) first meet, and the faces round them that lie wholly in front of the plane (a ray grid can miss
    a face the section's edge meets first); [] when no ray meets the body."""
    from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.TopoDS import TopoDS

    from aicad.kernel.faces import FaceKey, extent_along
    from aicad.kernel.history import shapes_of

    axis = tuple(direction * c for c in sf.frame.n)
    rays = AxialRays(shape)
    hit: dict = {}
    for start in section_starts(sf, axis):
        runs = rays.runs(start, axis, outside=True)
        if runs and runs[0][2] is not None and runs[0][0] > 0:
            hit.setdefault(FaceKey(runs[0][2]), runs[0][2])
    if not hit:
        return []
    edge_faces = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, edge_faces)
    out = dict(hit)
    for face in list(hit.values()):
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            for other in shapes_of(edge_faces.FindFromKey(explorer.Current())):
                g = TopoDS.Face(other)
                key = FaceKey(g)
                if key not in out and extent_along(g, sf.frame.origin, axis)[0] > 1e-6:
                    out[key] = g
            explorer.Next()
    return list(out.values())
