"""`grown_ok`'s plane-stress read (grown bodies spec §5c Checks, §5b Checks): a grown body's section solved in plane
stress (`aicad.kits.grown.kernel.plane_fe`) and read for what the frame cannot see. Pure numerics (numpy, shapely): never imports
OCP.

- **The least margin from the solved stress**: the allowable over the largest stress on any free (traction-free)
  edge, over every case (`plane_fe`'s utilisation: tension's or compression's allowable by the stress's sign, along
  the edge's direction), the bending a truss reading leaves out included.
- **Each free edge's stress concentration**: a free edge is a run of the grown outline between fixed things (a keep,
  a load's or a support's patch, a stretch lying on the space's limit or an avoid: the brief's own outline, which the
  body may not move off; its stress counts in the margin); its samples within `END` x the mesh's edge size of its ends are left out (a corner
  where it meets a keep is the keep's, tied rigid in the solve, and a sample there has no full window on that side), the rest read for their concentration: each
  sample's stress (the worst case's) over the larger of the edge's two means beside it, before and after, each within
  `WINDOW` x the edge size of it, the largest. Local means, not the whole edge's: a kink or a nodule concentrates stress over its own size, while an edge's stress may
  rightly fall from a loaded root to an idle tip (a cantilever's top edge), which no outline evens out. An edge is judged where it is loaded (its peak at least `LOADED` of the target, the allowable over
  the margin: a concentration on an idle edge does no harm) and fails above the rules' `edge_kt` (1.3).
- **Each stated hole** (`Brief2D.holes`): its ring's least wall (the bore's loop to the rest of the section's
  outline) and its roundness (the bore's largest radius less its least), against the wall it states and `ROUND`;
  `grown_ok` reads them on the body as built at both its faces (`holes_of`), where a taper leaves a ring thinnest and
  a later bore is cut.
- **Symmetry**: the section's departure from the brief's own symmetry group (`layout.brief_symmetry`), the largest
  area its image under a map leaves out, over its area; above `SYMMETRY` it fails."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import Point, Polygon

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError
from aicad.kits.grown.kernel import flange, plane_fe
from aicad.kits.grown.kernel.layout import brief_symmetry

END = 4.0          # x h: an edge's samples this near its ends are not read for its concentration (`WINDOW`)
ON = 0.05          # mm: an edge's sample this near the space's limit or an avoid lies on it (the brief's, not grown)
WINDOW = 4.0       # x h: a sample's stress concentration is over the edge's mean within this of it
LOADED = 0.5       # an edge is judged when its peak is at least this x the target
MIN_SAMPLES = 5    # an edge with fewer samples left is not judged
ROUND = 0.02       # mm: a stated hole's bore may depart from round by this (its largest radius less its least)
WALL_TOL = 0.02    # mm: and its ring's wall fall short of the stated wall by this
SYMMETRY = 0.005   # the section's departure from the brief's symmetry, of its area


@dataclass(frozen=True)
class EdgeReading:
    """One free edge: its `loop` (0 the outline, then the holes), its `start` and `end` points, its `peak`
    utilisation, the point of its largest concentration (`at`), the local `mean` there and `kt` (the stress there over
    that mean), `judged` (it is loaded)."""

    loop: int
    start: tuple
    end: tuple
    at: tuple
    peak: float
    mean: float
    kt: float
    judged: bool


@dataclass(frozen=True)
class GrownHoleReading:
    """A stated hole: its `index` in `Brief2D.holes`, `centre`, the stated `wall`, the least `measured` wall (mm; 0
    where the bore is gone or broken into) and its `roundness` (mm)."""

    index: int
    centre: tuple
    wall: float
    measured: float
    roundness: float


@dataclass(frozen=True)
class PlaneReading:
    """The section read: its least `margin` from the solved stress and where (`at`), its free `edges`, its stated
    `holes`, its `symmetry` error (of its area; 0 where the brief has no symmetry) and the map it is worst under
    (`broken`, None where none), and `unread` (why it could not be solved; None where it was). A flanged section's
    `flange` (`flange.FlangeReading`: its web's margin, its web's and rims' buckling, its volume against the flat
    body's); None for a flat one. `margin` and the edges are then the rims'."""

    margin: float
    at: tuple | None
    edges: tuple
    holes: tuple
    symmetry: float
    broken: object
    unread: str | None
    flange: object = None
    flanged: object = None


def read(section, brief: Brief2D, rules: GrowRules, flanged=None, pocket=None) -> PlaneReading:
    """The plane-stress read of `section` (a shapely (Multi)Polygon in the plane's (u, v)) under `brief` and `rules`
    (see the module); `flanged` a flanged section's `Flanged` (its pockets made from `section`, grown bodies spec
    §5d, or `pocket` where given), whose web and rims are read too (`flange.read`)."""
    holes = tuple(_holes(section, brief))
    sym, broken = symmetry_error(section, brief, rules)
    try:
        region = plane_fe.as_region(section)
        sol = flange.solve(region, brief, rules, flanged, pocket=pocket)
    except GrowError as err:
        return PlaneReading(0.0, None, (), holes, sym, broken, str(err), None, flanged)
    peak, at, edges = _edges(sol, brief)
    margin = 1.0 / peak if peak > 0 else math.inf
    fl = flange.read(region, brief, rules, flanged, sol=sol, pocket=pocket) if flanged is not None else None
    return PlaneReading(margin, at, tuple(edges), holes, sym, broken, None, fl, flanged)


def worst_kt(sol, brief: Brief2D) -> float:
    """The largest stress concentration on any judged free edge of the solved section `sol` (1 where none is
    judged): what `read` holds to the rules' `edge_kt`."""
    _, _, edges = _edges(sol, brief)
    return max((e.kt for e in edges if e.judged), default=1.0)


def _edges(sol, brief: Brief2D) -> tuple:
    """`(peak, at, edges)`: the largest utilisation on a free edge and where, and each free edge's reading."""
    h = sol.mesh.h
    fixed = _fixed(brief)
    peak, at = 0.0, None
    edges = []
    target = 1.0 / brief.margin
    for loop, e in enumerate(sol.edges):
        util = e.utilisation.max(axis=0)
        if e.free.any():
            k = int(np.argmax(np.where(e.free, util, -1.0)))
            if util[k] > peak:
                peak, at = float(util[k]), tuple(map(float, e.points[k]))
        on = shapely.distance(fixed, shapely.points(e.points)) <= ON if fixed is not None else np.zeros(len(e.free), bool)
        for run in flange.cyclic_runs(e.free & ~on):
            pts = e.points[run]
            s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
            inner = (s >= END * h) & (s <= s[-1] - END * h)
            if inner.sum() < MIN_SAMPLES:
                continue
            u = util[run]
            local = _local_mean(u, s, WINDOW * h)[inner]
            ui = u[inner]
            ratio = np.where(local > 0, ui / np.maximum(local, 1e-300), 0.0)
            j = int(np.argmax(ratio))
            top = float(ui.max())
            edges.append(EdgeReading(loop, tuple(map(float, pts[0])), tuple(map(float, pts[-1])),
                                     tuple(map(float, pts[inner][j])), top, float(local[j]), float(ratio[j]),
                                     top >= LOADED * target))
    return peak, at, edges


def _fixed(brief: Brief2D):
    """The brief's own outlines a body's edge may lie on: the space's limit and each avoid's (its bores)."""
    lines = [Polygon(loop).exterior for loop in brief.space] + [Polygon(a).exterior for a in brief.avoid]
    return shapely.union_all(lines) if lines else None


def _local_mean(u: np.ndarray, s: np.ndarray, half: float) -> np.ndarray:
    """Each sample's reference stress along the edge (arc lengths `s`): the larger of the edge's two means within
    `half` of it, the one before it and the one after (each weighted by the length each sample stands for). A peak
    stands over both (a kink, a nodule); the top of a steady rise (from an idle corner to a loaded span) or the edge
    of a plateau (where a loaded span turns off round a shoulder) has one side as high as itself, so reads about 1."""
    w = np.gradient(s) if len(s) > 1 else np.ones(1)
    out = np.empty(len(u))
    for i, si in enumerate(s):
        sides = []
        for near in ((s >= si - half) & (s < si), (s > si) & (s <= si + half)):
            if near.any():
                sides.append(float((u[near] * w[near]).sum() / max(float(w[near].sum()), 1e-300)))
        out[i] = max(sides) if sides else float(u[i])
    return out


def _holes(section, brief: Brief2D):
    polys = [p for p in shapely.get_parts(section) if isinstance(p, Polygon)]
    for i, (c, rb, ro) in enumerate(brief.holes):
        centre = Point(c)
        bore = None
        for p in polys:
            for j, ring in enumerate(p.interiors):
                q = Polygon(ring)
                if q.contains(centre) and q.area < 4 * math.pi * rb * rb:
                    bore = (p, j)
        if bore is None:
            yield GrownHoleReading(i, tuple(c), ro - rb, 0.0, math.inf)
            continue
        p, j = bore
        ring = p.interiors[j]
        xy = np.asarray(ring.coords)[:-1]
        r = np.hypot(*(xy - np.asarray(c)).T)
        rest = Polygon(p.exterior, [x for k, x in enumerate(p.interiors) if k != j])
        wall = float(shapely.LineString(np.vstack([xy, xy[:1]])).distance(rest.boundary))
        yield GrownHoleReading(i, tuple(c), ro - rb, wall, float(r.max() - r.min()))


def holes_of(sections, brief: Brief2D, walls) -> tuple:
    """Each stated hole read over several `sections` (the body as built at its faces, `grown_ok`'s: a drafted ring is
    thinnest at one of them, and a cut after the `Grow` that bores it out is in them): its least wall and its worst
    roundness over them, held to `walls` (the wall each hole states, from its bore as finished)."""
    out = []
    readings = [tuple(_holes(section, brief)) for section in sections]
    for i, wall in enumerate(walls):
        got = [r[i] for r in readings]
        out.append(GrownHoleReading(i, got[0].centre, float(wall), min(h.measured for h in got),
                                    max(h.roundness for h in got)))
    return tuple(out)


def symmetry_error(section, brief: Brief2D, rules: GrowRules) -> tuple:
    """`(error, map)`: the largest area the section's image under a map of the brief's symmetry group leaves out
    of it, over its area, and that map (None where the group is the identity alone)."""
    sym = brief_symmetry(brief, rules)
    worst, broken = 0.0, None
    area = section.area
    if area <= 0:
        return 0.0, None
    for m in sym.maps:
        if not m.mirror and abs(m.angle) < 1e-12:
            continue
        err = m.geometry(section).symmetric_difference(section).area / 2 / area
        if err > worst:
            worst, broken = err, m
    return worst, broken


def failures(reading: PlaneReading, brief: Brief2D, rules: GrowRules) -> list:
    """What the reading fails, as sentences naming the edge, the hole or the map."""
    out = []
    if reading.unread is not None:
        return [f"the section could not be solved in plane stress: {reading.unread}"]
    if reading.margin < brief.margin:
        out.append(f"the solved stress is at a margin of {reading.margin:.2f} at {_pt(reading.at)}, under "
                   f"{brief.margin:g}")
    for k, e in enumerate(reading.edges):
        if e.judged and e.kt > rules.edge_kt:
            out.append(f"free edge {k} ({_pt(e.start)} to {_pt(e.end)}) concentrates its stress {e.kt:.2f}x its "
                       f"mean at {_pt(e.at)}, over {rules.edge_kt:g}")
    for hole in reading.holes:
        if hole.measured <= 0:
            out.append(f"hole {hole.index} at {_pt(hole.centre)} is gone or broken into")
            continue
        if hole.measured < hole.wall - WALL_TOL:
            out.append(f"hole {hole.index} at {_pt(hole.centre)} has a least wall of {hole.measured:.2f}mm, under its "
                       f"{hole.wall:g}mm")
        if hole.roundness > ROUND:
            out.append(f"hole {hole.index} at {_pt(hole.centre)} is {hole.roundness:.3f}mm out of round")
    if reading.symmetry > SYMMETRY:
        m = reading.broken
        what = f"the mirror at {math.degrees(m.angle):.1f}deg" if m.mirror else \
            f"the turn by {math.degrees(m.angle):.1f}deg"
        out.append(f"the body departs from {what} its brief has by {reading.symmetry:.1%} of its area")
    fl = reading.flange
    if fl is not None:
        f = reading.flanged
        if fl.web_margin < brief.margin:
            out.append(f"the web ({f.web:g}mm) is at a margin of {fl.web_margin:.2f} at {_pt(fl.web_at)}, under "
                       f"{brief.margin:g}")
        if fl.web_buckling < brief.margin:
            out.append(f"the web ({f.web:g}mm) buckles between its rims at a margin of {fl.web_buckling:.2f}, under "
                       f"{brief.margin:g}")
        if fl.rim_buckling < brief.margin:
            out.append(f"a rim ({f.rim:g}mm wide) buckles at a margin of {fl.rim_buckling:.2f}, under "
                       f"{brief.margin:g}")
    return out


def summary(reading: PlaneReading, brief: Brief2D) -> str:
    """The reading in a line: its least margin, its worst judged edge's concentration, its holes and its symmetry."""
    if reading.unread is not None:
        return "plane stress unread"
    parts = [f"plane stress: least margin {reading.margin:.2f}"]
    judged = [e for e in reading.edges if e.judged]
    if judged:
        e = max(judged, key=lambda x: x.kt)
        parts.append(f"edge Kt {e.kt:.2f} at {_pt(e.at)}")
    else:  # no free edge carries enough to be judged: said, not left out
        top = max((e.peak for e in reading.edges), default=0.0) * brief.margin
        parts.append(f"edge Kt unjudged: no free edge loaded to {LOADED:.0%} of the allowable / margin (the most "
                     f"{top:.0%})")
    for hole in reading.holes:
        parts.append(f"hole {hole.index} wall {hole.measured:.2f}mm, {hole.roundness:.3f}mm out of round")
    if reading.broken is not None or reading.symmetry > 0:
        parts.append(f"symmetry error {reading.symmetry:.2%}")
    fl = reading.flange
    if fl is not None:
        f = reading.flanged
        parts.append(f"flanged (web {f.web:g}mm, rims {f.rim:g}mm): web margin {_m(fl.web_margin)}, web buckling "
                     f"{_m(fl.web_buckling)}, rim buckling {_m(fl.rim_buckling)}, its far section "
                     f"{fl.volume / fl.flat_volume:.0%} of the flat body's")
    return ", ".join(parts)


def _m(x: float) -> str:
    return f"{x:.2f}" if math.isfinite(x) else "unloaded"


def _pt(p) -> str:
    return "(?)" if p is None else f"({p[0]:.1f}, {p[1]:.1f})"
