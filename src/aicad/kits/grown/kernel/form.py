"""A grown body's form (grown bodies spec §5): the outline drawn round a sized layout's members, its keeps and its
space, in one of the form languages. Pure Python (numpy, scipy, shapely): never imports OCP or `aicad.kernel`.

The booleans run on shapely polygons (arcs as fine polygons); each loop is then rebuilt as exact segments: runs of
the outline's vertices fitted as lines or circular arcs, joined where the fits meet (at their intersection, or at
the tangent point where they touch), so a fillet is one arc of its radius, not a polyline. The rebuilt loop stays
within `FIT` of the shapely outline, or the loop falls back to the outline's own lines.

Segments, in plane coordinates (u, v), mm:

- `("line", p0, p1)`;
- `("arc", p0, p1, centre, ccw)`: from p0 to p1 about centre, counter-clockwise when `ccw`;
- `("spline", points, periodic)`: the cubic through `points`, parameterised by chord length; periodic (the loop's
  only segment, closed back to `points[0]`, curvature continuous all round) or open (from `points[0]` to
  `points[-1]`, not-a-knot ends).

An outer loop runs counter-clockwise, a hole clockwise (the region always on the left), and each segment ends where
the next starts.

What every form keeps:

- **Members at their width.** A member whose centred strip the space's edge or an avoid would clip at mid-span (one
  laid along the edge, a chord of a bore) gets a band of its full width shifted to the inside (`_bands`), so its
  drawn width at mid-span is at least its sized width (to `TOL`).
- **Openings.** Every opening, closed or a slot open to the outside, is at least `min_gap` across: what of the
  body's complement a disk of `min_gap` cannot reach is filled. A closed opening is then filled when the process
  refuses hollows, or under `hollows="cost"` when its area is under `hollow_cost` (mm^2; an interim rule: the
  objective-level cost of a core, priced from the material, is a carry-over).
- **Smooth keeps soft's topology.** Smooth closes the region as soft does and blends each joint locally (a wider
  closing within a disk round the node, its radius capped below the inradius of the openings near it), so it has
  soft's openings; its splines only deviate outward from the exact outline (to `TOL` / 4 inward), so no member is
  thinned, and a region that then breaks a promise falls back to the exact outline."""
import dataclasses
import itertools
import math

import numpy as np
import shapely
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowFormError, GrownLoop, Layout, Region
from aicad.kits.grown.kernel.layout import brief_symmetry

TOL = 0.01      # mm: what `draw` promises (inside space and out of avoid, keeps contained)
FIT = 0.004     # mm: a rebuilt loop's largest distance from the boolean outline
STRAIGHT = 2e-4  # mm: the vertices of a straight run lie this near its line (the booleans' noise, under an arc's sag)
QUAD = 64       # polygon segments per quarter circle in the booleans
BLEND_QUAD = 12  # and in smooth's joint blends (the splines smooth them after)
_HAIR = 1e-5    # mm: pieces made to touch are grown this much, so the booleans fuse them
_CRUMB = 2e-3   # mm: an outline's vertices nearer than this are one
_BEND_TIE = 2e-3  # rad (~0.11deg): bends within this of the sharpest in a crumb cluster are blended smoothly
_ON = 1e-4      # mm: a vertex this near the space, avoid or a keep's outline lies on it (a forced edge)
SHORT = 0.1     # mm: a fitted segment shorter than this between two lines or arcs is a crumb, dropped (`_tidy`)
FILLET_CRUMB = 1.0  # mm: a fitted arc shorter than this between two lines or arcs is re-fitted tangent to both
KINK = 5.0      # deg: (`_tangent`), where its joins turn under this: the fit's slack on a short arc tilts its ends
_SPLIT = 1e-7   # mm: a vertex this near the straight line through its neighbours is partway along one edge


# --- sampling (for checks, renders and later measuring) ---------------------------------------------------------


def _arc_sweep(p0, p1, c, ccw) -> tuple:
    a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
    a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
    sweep = (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
    if abs(sweep) < 1e-12:
        sweep = 2 * math.pi if ccw else -2 * math.pi
    return a0, sweep


def _spline(points, periodic):
    p = np.asarray(points, float)
    if periodic:
        p = np.vstack([p, p[:1]])
    t = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    if periodic:
        return CubicSpline(t, p, bc_type="periodic"), t[-1]
    return CubicSpline(t, p, bc_type="not-a-knot" if len(p) >= 4 else "natural"), t[-1]


SAMPLES_MAX = 100_000   # points along one segment at most: a degenerate arc (a radius of 1e9 from a near-parallel
                        # solve) asked at 0.01mm would allocate hundreds of GiB; past this the step widens


def _count(length: float, step: float, least: int) -> int:
    """How many steps of about `step` along `length`: at least `least`, at most `SAMPLES_MAX`."""
    return min(SAMPLES_MAX, max(least, math.ceil(length / step))) if math.isfinite(length) else SAMPLES_MAX


def segment_points(seg, step: float = 0.05) -> np.ndarray:
    """Points along one segment from its start to its end (both included), about `step` apart (at most
    `SAMPLES_MAX` + 1 of them)."""
    kind = seg[0]
    if kind == "line":
        n = _count(math.dist(seg[1], seg[2]), step, 1)
        return np.linspace(seg[1], seg[2], n + 1)
    if kind == "arc":
        p0, p1, c, ccw = seg[1:]
        a0, sweep = _arc_sweep(p0, p1, c, ccw)
        r = math.dist(p0, c)
        n = _count(abs(sweep) * r, step, 2)
        a = a0 + sweep * np.linspace(0, 1, n + 1)
        out = np.column_stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)])
        out[0], out[-1] = p0, p1
        return out
    cs, length = _spline(seg[1], seg[2])
    n = _count(length, step, 3)
    return cs(np.linspace(0, length, n + 1))


def loop_points(loop: GrownLoop, step: float = 0.05) -> np.ndarray:
    """The loop's outline as points about `step` apart, not repeating the first at the end."""
    parts = [segment_points(s, step)[:-1] for s in loop.segments]
    return np.vstack(parts)


def region_polygon(region: Region, step: float = 0.05):
    """The region as a shapely (Multi)Polygon of its loops sampled `step` apart."""
    holes = [Polygon(loop_points(h, step)) for h in region.holes]
    pieces = []
    for o in region.outer:
        outer = Polygon(loop_points(o, step))
        inside = [h.exterior.coords for h in holes if outer.contains(h.representative_point())]
        pieces.append(Polygon(outer.exterior.coords, inside))
    return pieces[0] if len(pieces) == 1 else MultiPolygon(pieces)


# --- the brief as shapes ----------------------------------------------------------------------------------------


def _poly(loop) -> Polygon:
    return Polygon(loop).buffer(0)


def _allowed(brief: Brief2D):
    space = Polygon(brief.space[0], list(brief.space[1:])).buffer(0)
    avoid = unary_union([_poly(a) for a in brief.avoid]) if brief.avoid else None
    return space if avoid is None or avoid.is_empty else space.difference(avoid)


def _keeps(brief: Brief2D, allowed) -> list:
    keeps = [_poly(k) for k in brief.keep]
    loose = allowed.buffer(TOL / 2)
    for i, k in enumerate(keeps):
        if not loose.contains(k):
            raise GrowFormError(f"grow form: keep[{i}] reaches outside the space or into an avoid region; "
                                "a keep must lie inside the space and clear of every avoid", code="grow-keep")
    return [k.intersection(allowed) for k in keeps]


def _polys(geom) -> list:
    if geom.is_empty:
        return []
    return [g for g in shapely.get_parts(geom) if isinstance(g, Polygon) and not g.is_empty]


def _close(x, r, quad=QUAD):
    """Morphological closing: inside corners rounded to `r`, gaps under 2r filled, outside corners kept. A closing
    holds `x`, so `x` is put back, and the vertices left in line along its edges dropped: the round trip leaves each
    outside corner a 0.015mm bevel (or, put back, two crumbs in line with its sides), and GEOS's next buffer,
    simplifying its input to a hundredth of its distance, takes them for a bevel and tilts the edge beside it (a
    member's side 0.013mm in at one end, under its width)."""
    if r <= 0:
        return x
    return unary_union([x, x.buffer(r, quad_segs=quad).buffer(-r, quad_segs=quad)]).simplify(0)


def _open(x, r, *, lines, bevel=False):
    """Morphological opening (outside corners rounded to `r`, or chamfered when `bevel`), putting back any part it
    erased across a member's centreline (a member the space's edge or an avoid clipped to under 2r wide), so only
    corners go. The edges are cut into pieces r/2 long first: GEOS's buffer drops an input vertex a hundredth of the
    distance off the line through its neighbours (a fillet's last vertex at a long side's end), and the long side,
    run on to the vertex before, tilts along its whole length (a member's side 0.008mm in at mid-span); pieces keep
    the tilt to the one beside the dropped vertex."""
    if r <= 0:
        return x
    grow = {"join_style": "bevel"} if bevel else {"join_style": "round", "quad_segs": QUAD}
    opened = shapely.segmentize(x, r / 2).buffer(-r, join_style="mitre", mitre_limit=10.0).buffer(r, **grow)
    back = [p.buffer(_HAIR, join_style="mitre") for p in _polys(x.difference(opened))
            if lines.intersection(p).length > 0.25 * r]
    return unary_union([opened, *back]) if back else opened


def _complement(x, allowed, g):
    """Everything round `x` that is not `x` (its holes and the outside, to 2g + 1 beyond both it and the
    allowed region, so the box's own corners never reach the allowed region): the space's edge and an avoid are not
    walls, so a gap between the body and them is open, not a slot."""
    minx, miny, maxx, maxy = allowed.union(x).bounds
    pad = 2 * g + 1.0   # wide enough for a disk of radius g all round
    return shapely.box(minx - pad, miny - pad, maxx + pad, maxy + pad).difference(x)


def _narrow(c, g):
    """What of the region `c` a disk of radius `g` cannot reach (c minus its opening by g). The erosion is its box's,
    less the rest of the box (the body) grown by g: GEOS's inward buffer of a box with the body as its hole leaves
    specks where a notch's offsets cusp (a swallowtail), and the outward buffer back over them covers the notch, so
    a slot under min_gap read as open and stayed (the fuzz's two stacked keeps)."""
    box = shapely.box(*c.bounds)
    eroded = box.buffer(-g, join_style="mitre").difference(box.difference(c).buffer(g, quad_segs=QUAD))
    return c.difference(eroded.buffer(g, quad_segs=QUAD))


def _fill_holes(x, rules: GrowRules, allowed):
    """Every opening, closed or open to the outside, made at least `min_gap` across (what of the complement a disk of
    `min_gap` cannot reach is filled); then each closed opening filled when the process refuses hollows, or under
    "cost" when its area (in the allowed region) is under `hollow_cost` mm^2."""
    if rules.min_gap > 0 and not x.is_empty:
        g = rules.min_gap / 2
        fill = _narrow(_complement(x, allowed, g), g).intersection(allowed)
        if not fill.is_empty:  # grown a hair, so it fuses with the region round it rather than abut it
            x = unary_union([x, fill.buffer(_HAIR, join_style="mitre").intersection(allowed)])
    if rules.hollows not in ("refused", "cost"):
        return x
    fills = []
    for p in _polys(x):
        for ring in p.interiors:
            h = Polygon(ring)
            if rules.hollows == "refused" or h.intersection(allowed).difference(x).area < rules.hollow_cost:
                fills.append(h.buffer(_HAIR, join_style="mitre").intersection(allowed))
    return unary_union([x, *fills]) if fills else x


def _one_piece(x, layout: Layout, keeps: list) -> Polygon:
    """The region's one piece, slivers that hold no member and no keep dropped; several pieces raise, named."""
    pieces = []
    for p in _polys(x):
        members = [i for i, m in enumerate(layout.members) if LineString([m.a, m.b]).intersection(p).length > 1e-6]
        held = [i for i, k in enumerate(keeps) if k.intersection(p).area > 1e-9]
        if members or held:
            pieces.append((p, members, held))
    if not pieces:
        raise GrowFormError("grow form: nothing drawn: no member or keep lies inside the space", code="grow-empty")
    if len(pieces) > 1:
        pieces.sort(key=lambda q: (q[1] or [math.inf], q[2] or [math.inf]))   # by what they hold, not GEOS's order
        named = "; ".join(f"piece {n + 1} near ({p.centroid.x:.1f}, {p.centroid.y:.1f}) holding members {m} and "
                          f"keeps {k}" for n, (p, m, k) in enumerate(pieces))
        raise GrowFormError(f"grow form: the region falls into {len(pieces)} pieces: {named}; join them with a "
                            "member, a keep or more space", code="grow-pieces")
    return pieces[0][0]


def _centrelines(layout: Layout, allowed):
    lines = unary_union([LineString([m.a, m.b]) for m in layout.members]) if layout.members else LineString()
    return lines.intersection(allowed)


# --- the members as shapes, per form -----------------------------------------------------------------------------


def _node(p) -> tuple:
    """A node's key: its point to a nanometre."""
    return tuple(round(float(c), 6) for c in p[:2])


def _ends(layout: Layout) -> dict:
    """node -> [(member index, unit direction away from the node, half width)]."""
    nodes = {}
    for i, m in enumerate(layout.members):
        d = np.subtract(m.b, m.a, dtype=float)
        n = float(np.hypot(*d))
        if n < 1e-9:
            continue
        d = d / n
        nodes.setdefault(_node(m.a), []).append((i, d, m.width / 2))
        nodes.setdefault(_node(m.b), []).append((i, -d, m.width / 2))
    return nodes


def _strips(layout: Layout):
    return unary_union([LineString([m.a, m.b]).buffer(m.width / 2, quad_segs=QUAD) for m in layout.members
                        if math.dist(m.a, m.b) > 1e-9] or [Polygon()])


def _left(d) -> np.ndarray:
    return np.array([-d[1], d[0]])


def _corner(o, a, b, lengths):
    """Where member a's left side meets member b's right side at node o (b next counter-clockwise from a): one
    point (their sides' intersection: the inside corner, or the outside mitre), or two (a's and b's side at the node:
    parallel sides, a mitre reaching past the members' width, an inside corner past a member's end)."""
    (ia, da, ha), (ib, db, hb) = a, b
    ca, cb = o + ha * _left(da), o - hb * _left(db)
    gap = (math.atan2(db[1], db[0]) - math.atan2(da[1], da[0])) % (2 * math.pi)
    m = np.column_stack([da, -db])
    if abs(np.linalg.det(m)) < 1e-9:
        return [ca, cb]
    s, t = np.linalg.solve(m, cb - ca)
    p = ca + s * da
    if gap < math.pi:
        return [p] if 0 <= s <= lengths[ia] and 0 <= t <= lengths[ib] else [ca, cb]
    return [p] if np.linalg.norm(p - o) <= 2 * max(ha, hb) else [ca, cb]


def _cuts(layout: Layout, lengths: dict, flat: set):
    """The members' cut ends at each joint not in `flat`: (member, node) -> {+1: the point on the side left of the
    way out, -1: right}, and the joints' middles (hubs) to fill."""
    sides, fills = {}, []
    for node, ends in _ends(layout).items():
        if len(ends) < 2:
            continue
        ends = sorted(ends, key=lambda e: math.atan2(e[1][1], e[1][0]))
        o = np.array(node)
        corners = [_corner(o, a, ends[(k + 1) % len(ends)], lengths) for k, a in enumerate(ends)]
        if node in flat or (len(ends) == 2 and any(len(c) == 2 for c in corners)):
            # square ends, overlapping on the inside, a notch outside (closed to inside_r); and a square block the
            # narrowest member's width, square to it, round the node, so the joint holds more than the ends' overlap
            _, d, h = min(ends, key=lambda e: e[2])
            u, v = d * h, _left(d) * h
            fills.append(Polygon([o + u + v, o - u + v, o - u - v, o + u - v]))
            continue
        hub = []
        for k, a in enumerate(ends):
            pts = corners[k]
            sides.setdefault((a[0], node), {})[1] = pts[0]
            sides.setdefault((ends[(k + 1) % len(ends)][0], node), {})[-1] = pts[-1]
            hub += [pts[0], o, pts[1]] if len(pts) == 2 else pts
        if len(ends) >= 3:  # the joint's middle, between the members' cut ends
            fills.append(Polygon(hub).buffer(0))
    return sides, fills


def _rectangles(layout: Layout):
    """Each member a rectangle, its ends at a joint cut where its sides meet its neighbours' (a picture frame's
    mitres: inside corners where two sides cross, outside a mitre), flat at a free end and where a mitre would
    reach past the members' width (a sharp fold: a notch, closed to inside_r); so a joint's outline is the members'
    own straight sides and square ends, in the members' directions."""
    lengths = {i: math.dist(m.a, m.b) for i, m in enumerate(layout.members)}
    flat = set()  # nodes where the members' cut ends would cross: their ends stay square
    while True:
        sides, fills = _cuts(layout, lengths, flat)
        shapes, crossed = [], set()
        for i, m in enumerate(layout.members):
            if lengths[i] < 1e-9:
                continue
            a, b = np.array(m.a, float), np.array(m.b, float)
            d = (b - a) / lengths[i]
            n = _left(d) * m.width / 2
            at_a, at_b = sides.get((i, _node(m.a)), {}), sides.get((i, _node(m.b)), {})
            corners = [at_a.get(-1, a - n), at_b.get(1, b - n), at_b.get(-1, b + n), at_a.get(1, a + n)]
            along = [(c - a) @ d for c in corners]
            quad = Polygon(corners)
            if quad.is_valid and max(along[0], along[3]) < min(along[1], along[2]):
                shapes.append(quad)
            else:
                crossed |= {_node(m.a), _node(m.b)} - flat
        if not crossed:
            break
        flat |= crossed
    joined = unary_union(shapes + fills or [Polygon()])
    # rectangles abutting along a cut end can leave a hairline between them: close it (mitred, so corners stay)
    return joined.buffer(_HAIR, join_style="mitre").buffer(-_HAIR, join_style="mitre")


def _tapered(layout: Layout):
    """Each member a strip whose width runs from its sized width at mid-length out to the widest member it meets at
    each end (at most 1.5x its own), smoothly: its section grows where the forces gather."""
    widest = {node: max(2 * h for _, _, h in ends) for node, ends in _ends(layout).items()}
    shapes = []
    t = np.linspace(0, 1, 25)
    for m in layout.members:
        a, b = np.array(m.a, float), np.array(m.b, float)
        length = np.linalg.norm(b - a)
        if length < 1e-9:
            continue
        w = m.width
        wa = min(max(w, widest.get(_node(m.a), w)), 1.5 * w)
        wb = min(max(w, widest.get(_node(m.b), w)), 1.5 * w)
        width = w + (wa - w) * np.clip(1 - 2 * t, 0, 1) ** 2 + (wb - w) * np.clip(2 * t - 1, 0, 1) ** 2
        d = (b - a) / length
        n = np.array([-d[1], d[0]])
        mid = a + np.outer(t, b - a)
        left, right = mid + np.outer(width / 2, n), mid - np.outer(width / 2, n)
        shapes.append(Polygon(np.vstack([left, right[::-1]])).buffer(0))
        shapes.append(Point(a).buffer(wa / 2, quad_segs=QUAD))
        shapes.append(Point(b).buffer(wb / 2, quad_segs=QUAD))
    return unary_union(shapes or [Polygon()])


def _room(p, n, w, allowed):
    """Along the line through p in direction n, the allowed interval (s_lo, s_hi) holding p, or the nearest one,
    looked for within 2w either side (an end at the search's reach is open: +-inf); None when there is none."""
    reach = 2 * w
    cut = LineString([p - reach * n, p + reach * n]).intersection(allowed)
    best = None
    for piece in shapely.get_parts(cut):
        if piece.geom_type != "LineString" or piece.length <= 0:
            continue
        s = (np.asarray(piece.coords) - p) @ n
        lo, hi = float(s.min()), float(s.max())
        far = 0.0 if lo <= 1e-9 <= hi + 2e-9 else min(abs(lo), abs(hi))
        if best is None or far < best[0]:
            best = (far, -math.inf if lo <= -reach + 1e-9 else lo, math.inf if hi >= reach - 1e-9 else hi)
    return best[1:] if best else None


def _bands(layout: Layout, allowed) -> list:
    """For each member the space's edge or an avoid would clip in its middle half (a member laid along the edge, a
    chord of a bore straying across it), a band of its full width, flat-ended at its nodes, shifted square to it
    into the allowed side (a one-sided strip): the centred strip clipped there would leave it about half wide."""
    out = []
    for m in layout.members:
        a, b = np.array(m.a, float), np.array(m.b, float)
        length = float(np.linalg.norm(b - a))
        if length < 1e-9:
            continue
        d = (b - a) / length
        n, w = _left(d), m.width
        lo, hi = -math.inf, math.inf
        for t in (0.25, 0.375, 0.5, 0.625, 0.75):
            room = _room(a + t * (b - a), n, w, allowed)
            if room is None:
                break
            lo, hi = max(lo, room[0]), min(hi, room[1])
        else:
            if lo <= -w / 2 + 1e-9 and hi >= w / 2 - 1e-9:
                continue   # the centred strip fits
            s0 = min(max(-w / 2, lo), hi - w) if hi - lo >= w else lo
            out.append(Polygon([a + s0 * n, b + s0 * n, b + (s0 + w) * n, a + (s0 + w) * n]))
    return out


# --- the region per form ----------------------------------------------------------------------------------------


def _region(members, layout, brief, rules, *, close_r, open_r, bevel=False):
    """members ∪ keeps, inside corners closed to `close_r`, cut to the space, outside corners opened to `open_r`,
    the keeps put back and closed again (the opening's cusps and the keeps' joins), openings ruled, one piece."""
    allowed = _allowed(brief)
    keeps = _keeps(brief, allowed)
    lines = _centrelines(layout, allowed)
    x = unary_union([members, *_bands(layout, allowed), *keeps])
    x = _close(x, close_r).intersection(allowed)
    if open_r > 0:
        x = unary_union([_open(x, open_r, lines=lines, bevel=bevel), *keeps])  # the keeps' corners put back
        # a touch wider than the first: a ball the first closing's arcs fit exactly could not fill the kink where
        # one of them meets a chamfer or a keep
        x = _close(x, 1.1 * close_r).intersection(allowed)
    x = _symmetric(unary_union([x, *keeps]), brief, rules, allowed, layout)
    x = _fill_holes(x, rules, allowed)
    x = forms_even.fill_slender(x, layout, brief, allowed)
    return _one_piece(x, layout, keeps), allowed, keeps


def _symmetric(x, brief, rules, allowed, layout=None):
    """`x` with its images under the brief's symmetry group (`layout.brief_symmetry`) added, cut to the space: the
    layout is symmetric, but GEOS's buffers simplify their input along its own order, so a closing may fill a
    shallow notch on one side and round its mirror image on the other (0.7% of the cap-like arch's area). Only the
    maps the `layout` keeps (each member's image a member of its width): a hand-set layout need not be symmetric."""
    maps = [m for m in brief_symmetry(brief, rules).maps if m.mirror or abs(m.angle) >= 1e-12]
    if layout is not None:
        maps = [m for m in maps if _keeps_layout(m, layout)]
    if not maps or x.is_empty:
        return x
    if len(maps) == 1 and maps[0].mirror:
        # one side and its image: a union of the two would interleave each arc's polyline with its mirror's, which
        # the arc fit then reads as short lines
        m = maps[0]
        c = np.asarray(m.centre, float)
        t = np.array([math.cos(m.angle), math.sin(m.angle)])
        n = np.array([-t[1], t[0]])
        big = 4 * (max(x.bounds[2] - x.bounds[0], x.bounds[3] - x.bounds[1]) + float(np.linalg.norm(c))) + 1
        half = Polygon([c - big * t, c + big * t, c + big * t + big * n, c - big * t + big * n])
        one = x.intersection(half)
        return unary_union([one, m.geometry(one).intersection(allowed)]).buffer(0).simplify(0)
    return unary_union([x, *[m.geometry(x).intersection(allowed) for m in maps]]).simplify(0)


def _keeps_layout(m, layout, tol=1e-3):
    """Whether the map `m` takes each of the layout's members onto one of the same width."""
    ends = [(np.asarray(k.a, float), np.asarray(k.b, float), k.width) for k in layout.members]
    for a, b, w in ends:
        ia, ib = m.points([a, b])
        if not any(abs(w - w2) <= tol * max(1.0, w) and (
                (np.allclose(ia, a2, atol=tol) and np.allclose(ib, b2, atol=tol))
                or (np.allclose(ia, b2, atol=tol) and np.allclose(ib, a2, atol=tol))) for a2, b2, w2 in ends):
            return False
    return True


def _soft_shape(layout, brief, rules):
    close_r = max(2 * rules.inside_r, 0.5 * rules.min_member)
    open_r = min(rules.outside_r, 0.45 * rules.min_member)
    return _region(_strips(layout), layout, brief, rules, close_r=close_r, open_r=open_r)


def soft(layout: Layout, brief: Brief2D, rules: GrowRules) -> Region:
    """A modern casting: members as round-ended strips, inside corners closed to twice the inside radius, outside
    rounded to the outside radius, drawn as lines and arcs."""
    x, _, _ = _soft_shape(layout, brief, rules)
    return _exact(x)


def boxy(layout: Layout, brief: Brief2D, rules: GrowRules) -> Region:
    """A machined or fabricated bracket: members as rectangles mitred at their joints, inside corners rounded to the
    inside radius only, outside sharp (chamfered by the outside radius when it is above 0), drawn as lines and the
    inside radii's arcs. Its straight edges keep the members' directions."""
    open_r = min(rules.outside_r, 0.45 * rules.min_member)
    # closed a hair over the inside radius: the closing's polygon has its corners on that circle, so the arc fitted
    # through them comes out under it (r7.99984 for 8, which the cutter's lint reads as too tight)
    x, _, _ = _region(_rectangles(layout), layout, brief, rules, close_r=rules.inside_r + TOL, open_r=open_r,
                      bevel=True)
    return _exact(x)


def smooth(layout: Layout, brief: Brief2D, rules: GrowRules) -> Region:
    """Compound curves: members tapered with the forces they gather (plain strips where the tapers would close an
    opening), the region closed as soft's (so it has soft's openings) and each joint blended wide within a disk round it (`_blend`), each free run of the outline one cubic
    spline (one periodic spline per loop when nothing on it is forced), deviating from the exact outline outward
    only; the runs lying on the space's, an avoid's or a keep's outline stay exact lines and arcs, so the machined
    faces stay crisp."""
    x, allowed, keeps = _smooth_shape(layout, brief, rules)
    return _smooth_fit(x, x, allowed, keeps, rules)


def _smooth_shape(layout, brief, rules):
    """Smooth's region before its splines: (region, allowed, keeps)."""
    close_r = max(2 * rules.inside_r, 0.5 * rules.min_member)   # soft's
    open_r = min(max(rules.outside_r, 0.25 * rules.min_member), 0.45 * rules.min_member)
    x, allowed, keeps = _region(_tapered(layout), layout, brief, rules, close_r=close_r, open_r=open_r)
    target = len(_soft_shape(layout, brief, rules)[0].interiors)
    if len(x.interiors) != target:
        # the tapers (up to 1.5x a member's width at its joints) closed a small opening soft keeps: plain strips
        x = _region(_strips(layout), layout, brief, rules, close_r=close_r, open_r=open_r)[0]
        if len(x.interiors) != target:
            x = _soft_shape(layout, brief, rules)[0]
    return _blend(x, layout, rules, allowed, keeps), allowed, keeps


def _smooth_fit(x, fallback, allowed, keeps, rules) -> Region:
    """The region `x` drawn as smooth's splines (see `smooth`), else `fallback` drawn exact."""
    forced = unary_union([allowed.boundary, *[k.boundary for k in keeps]])
    keep = unary_union(keeps) if keeps else Polygon()
    step = min(max(rules.min_member / 2, 0.5), 3.0)
    deviation = max(0.25 * rules.min_member, 4 * FIT)
    body = x.buffer(-TOL / 4)   # a spline may not reach in past this: it deviates outward only
    p = orient(x, 1.0)
    outer = _tidied(_smooth_loop(p.exterior, forced, allowed, keep, body, step, deviation))
    holes = tuple(_tidied(_smooth_loop(r, forced, allowed, keep, body, step, deviation)) for r in p.interiors)
    region = Region((outer,), holes)
    # each spline was checked against its own run; the whole region once more (a spline may round a keep's corner
    # or narrow an opening a run's check cannot see), else the smooth shape's exact outline
    return region if _promises(region, x, allowed, keeps, rules) else _exact(fallback)


def _node_blends(layout: Layout, rules: GrowRules) -> list:
    """Per joint of two or more members not in line: (node, closing radius, disk radius). The radius is the old
    global one, local: at least the min member and half the widest member there; the disk reaches past where a
    fillet of that radius between the joint's narrowest pair of members ends (or half the shortest member)."""
    out = []
    lengths = [math.dist(m.a, m.b) for m in layout.members]
    for node, ends in sorted(_ends(layout).items()):
        if len(ends) < 2:
            continue
        angles = sorted(math.atan2(d[1], d[0]) for _, d, _ in ends)
        gaps = [(b - a) % (2 * math.pi) for a, b in zip(angles, angles[1:] + angles[:1])]
        tight = min(gaps)
        if tight > math.pi - 1e-6:
            continue   # two members in line: nothing to blend
        h = max(hw for _, _, hw in ends)
        r = max(2 * rules.inside_r, rules.min_member, h)
        reach = (r + h) / math.tan(max(tight, math.radians(10)) / 2)
        shortest = min(lengths[i] for i, _, _ in ends)
        out.append((np.array(node), r, r + h + min(reach, 0.5 * shortest)))
    return out


def _blend(x, layout, rules, allowed, keeps):
    """Soft's region `x` with each joint blended: a closing of `x` by the joint's radius kept within its disk. The
    radius is capped at 0.9 of the inradius of each opening (in the allowed region) near the disk, so no opening is
    filled; where blending still changed the openings' count (a neck pinched), the radii are halved, then dropped."""
    blends = _node_blends(layout, rules)
    if not blends:
        return x
    openings = [(o, _inradius(o)) for o in _polys(allowed.difference(x)) if o.area > 1e-6]
    holes = sum(len(p.interiors) for p in _polys(x))
    for scale in (1.0, 0.5, 0.25):
        adds = []
        for o, r, reach in blends:
            disk = Point(o).buffer(reach, quad_segs=BLEND_QUAD)
            cap = min([0.9 * rho for poly, rho in openings if poly.distance(disk) <= 2 * r] or [math.inf])
            rr = min(r * scale, cap)
            if rr <= 1e-6:
                continue
            near = x.intersection(Point(o).buffer(reach + 2 * rr, quad_segs=BLEND_QUAD)).simplify(0.01)
            adds.append(_close(near, rr, BLEND_QUAD).intersection(disk))
        y = unary_union([x, *adds]).intersection(allowed)
        y = _fill_holes(unary_union([y, *keeps]), rules, allowed)
        try:
            y = _one_piece(y, layout, keeps)
        except GrowFormError:
            continue
        if len(y.interiors) == holes:
            return y
    return x


def _inradius(poly) -> float:
    """The radius of the largest disk inside `poly`."""
    line = shapely.maximum_inscribed_circle(poly, tolerance=max(1e-3, 1e-4 * math.sqrt(poly.area)))
    return float(line.length)


def _tidied(loop: GrownLoop) -> GrownLoop:
    return loop if len(loop.segments) < 2 else GrownLoop(tuple(_tidy(loop.segments)))


def _promises(region: Region, x, allowed, keeps, rules: GrowRules) -> bool:
    """The drawn region inside the space and out of avoid, every keep in it (to TOL), and its openings no narrower
    under min_gap than the exact outline `x` left them."""
    try:
        drawn = region_polygon(region, 0.05)
    except ValueError:
        return False
    if not drawn.is_valid or not allowed.buffer(TOL / 2).contains(drawn):
        return False
    loose = drawn.buffer(TOL / 2)
    if not all(loose.contains(k) for k in keeps):
        return False
    if rules.min_gap > 2 * TOL:
        # slivers a spline's sag leaves at the ends of its run (where it meets a crisp face) are let through: the
        # narrow area may grow by a 5um-wide strip along the outline at most
        g = rules.min_gap / 2 - TOL
        before = _narrow(_complement(x, allowed, g), g).intersection(allowed).area
        if _narrow(_complement(drawn, allowed, g), g).intersection(allowed).area > before + 0.005 * drawn.length:
            return False
    return True


FORMS = {"soft": soft, "boxy": boxy, "smooth": smooth}


def taper_allowance(brief: Brief2D, rules: GrowRules) -> float:
    """What the taper takes off a member's width by the far face (mm): the drafted side moves in `thickness ·
    tan(taper)` on each side of it (`kits.grown.kernel.draft`)."""
    return 2 * brief.thickness * math.tan(math.radians(rules.taper_deg))


def draw(layout: Layout, brief: Brief2D, rules: GrowRules, form: str, *, even: bool = True,
         flanged=None, strict: bool = True) -> Region:
    """The region a `form` (a name in `FORMS`) draws round `layout`'s members for `brief` under `rules`: it contains
    every keep, lies inside the space and out of every avoid (to `TOL`), and is one piece. Under a taper the region is
    the near face, and the far face is it eroded by `thickness · tan(taper)`: each member and `min_member` are drawn
    wider by `taper_allowance`, so the far face holds the sized widths and the process's least member (an opening
    only widens away from the plane, so `min_gap` holds at the near face, as drawn).

    `even` (the default): the core's forms draw from the evened outline (`aicad.kits.grown.kernel.forms_even`, spec §5c item 3);
    False draws the members' union as it is. Either way each declared hole (`Brief2D.holes`) is drawn last as exact
    circles, its ring and its bore (`forms_even.exact_holes`). `flanged`: a flanged section's `Flanged` (spec §5d),
    passed to the evened forms, which solve it, so the stress they even is the rims'; None a flat section's. `strict`
    False lets the evened forms keep a fit with an inside corner under the process's radius (`forms_even.tight`): an
    outline only sized on, never the body's."""
    if form not in FORMS:
        raise GrowFormError(f"grow form: no form '{form}'; the forms are {', '.join(sorted(FORMS))}")
    extra = taper_allowance(brief, rules)
    if extra > 0:
        layout = dataclasses.replace(layout, members=tuple(dataclasses.replace(m, width=m.width + extra)
                                                           for m in layout.members))
        rules = dataclasses.replace(rules, min_member=rules.min_member + extra)
    if even and form in forms_even.EVENED:
        region = forms_even.EVENED[form](layout, brief, rules, flanged=flanged, strict=strict)
    else:
        region = FORMS[form](layout, brief, rules)
    return forms_even.exact_holes(region, brief)


# --- exact segments from an outline ------------------------------------------------------------------------------


def _bend(p, k) -> float:
    a, b = p[k] - p[k - 1], p[(k + 1) % len(p)] - p[k]
    return abs(math.atan2(a[0] * b[1] - a[1] * b[0], a @ b))


def _ring(coords) -> np.ndarray:
    """A ring's vertices, without the closing repeat, the booleans' crumbs (consecutive vertices under `_CRUMB` apart,
    merged continuously by bend weight so equal-bend clusters such as mirror seams from `_symmetric` or `_HAIR` steps
    from `_open` do not break ties on float noise) or spikes (a vertex the ring turns straight back at: a zero-width
    sliver)."""
    p = list(np.asarray(coords, float)[:-1])
    n = len(p)
    start = next((i for i in range(n) if math.dist(p[i - 1], p[i]) >= _CRUMB), 0)
    if start:
        p = p[start:] + p[:start]
    k = 0
    while len(p) > 3 and k < len(p):
        n = len(p)
        if math.dist(p[k], p[(k + 1) % n]) < _CRUMB:
            end = k + 2
            while (end - k < n and n - (end - k) >= 3
                   and math.dist(p[(end - 1) % n], p[end % n]) < _CRUMB
                   and math.dist(p[k], p[end % n]) < _CRUMB):
                end += 1
            idxs = [i % n for i in range(k, end)]
            bends = [_bend(p, i) for i in idxs]
            bmax = max(bends)
            w = [max(0.0, b - (bmax - _BEND_TIE)) for b in bends]
            p[idxs[0]] = sum(wi * p[i] for wi, i in zip(w, idxs)) / sum(w)
            for i in sorted(idxs[1:], reverse=True):
                del p[i]
            k = max(k - 1, 0)
        elif _bend(p, k) > math.pi - 0.05 or _between(p, k):
            del p[k]
            k = max(k - 1, 0)
        else:
            k += 1
    return np.array(p)


def _between(p, k) -> bool:
    """Whether vertex k lies on the straight run from its neighbours (within `_SPLIT`): a vertex the booleans left
    partway along an edge (a closing's on a keep's chord), which would hide the arc the chords follow."""
    a, b, c = p[k - 1], p[k], p[(k + 1) % len(p)]
    d = c - a
    n = float(np.linalg.norm(d))
    if n < 1e-12 or not 0 < (b - a) @ d < n * n:
        return False
    return abs(float(d[0] * (b - a)[1] - d[1] * (b - a)[0])) / n < _SPLIT


def _line_fit(p):
    c = p.mean(axis=0)
    if len(p) == 2:
        d = p[1] - p[0]
    else:
        d = np.linalg.svd(p - c, full_matrices=False)[2][0]
    d = d / np.linalg.norm(d)
    dev = float(np.abs((p - c) @ np.array([-d[1], d[0]])).max())
    return dev, ("L", c, d)


def _circle_fit(p):
    o = p.mean(axis=0)
    q = p - o
    a = np.column_stack([2 * q, np.ones(len(q))])
    sol = np.linalg.lstsq(a, (q ** 2).sum(axis=1), rcond=None)[0]
    c = sol[:2]
    r = math.sqrt(max(sol[2] + c @ c, 0.0))
    for _ in range(4):  # geometric refinement (Gauss-Newton on |p - c| - r)
        d = q - c
        dist = np.hypot(*d.T)
        if np.any(dist < 1e-12):
            break
        jac = np.column_stack([-d / dist[:, None], -np.ones(len(q))])
        step = np.linalg.lstsq(jac, -(dist - r), rcond=None)[0]
        c, r = c + step[:2], r + step[2]
    dev = float(np.abs(np.hypot(*(q - c).T) - r).max())
    return dev, ("C", c + o, abs(r))


def _arc_ok(p, tol):
    if len(p) < 3:
        return False, None
    dev, prim = _circle_fit(p)
    c, r = prim[1], prim[2]
    if dev > min(tol, STRAIGHT + 1.5e-4 * r) or not 1e-3 < r < 1e4:  # a booleans' arc: its vertices near its circle
        return False, None
    e = np.diff(p, axis=0)
    turn = e[:-1, 0] * e[1:, 1] - e[:-1, 1] * e[1:, 0]
    big = np.abs(turn) > 1e-9 * (e[:-1] ** 2).sum(axis=1)
    if np.any(turn[big] > 0) and np.any(turn[big] < 0):
        return False, None  # the run bends both ways: a fillet and the curve it joins, not one arc
    half = np.hypot(*e.T).max() / 2  # the arc between two vertices must not leave the chord
    if half >= r or r - math.sqrt(r * r - half * half) > tol:
        return False, None
    ang = np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])
    steps = (np.diff(ang) + math.pi) % (2 * math.pi) - math.pi
    if not (np.all(steps > 0) or np.all(steps < 0)) or abs(steps.sum()) > math.pi + 1e-9:
        return False, None
    return True, prim


def _longest(ok, i, last, least):
    """The furthest j in [least, last] with ok(j), by galloping then halving (ok is about monotone)."""
    if least > last or not ok(least):
        return None
    j, step = least, 1
    while j + step <= last and ok(j + step):
        j += step
        step *= 2
    while step > 1:
        step //= 2
        if j + step <= last and ok(j + step):
            j += step
    return j


def _runs(w, tol):
    """Split the polyline w (open, endpoints included) into fitted runs [(i, j, primitive)]."""
    runs, i, last = [], 0, len(w) - 1
    while i < last:
        jl = _longest(lambda j, i=i: _line_fit(w[i:j + 1])[0] <= STRAIGHT, i, last, i + 1)
        def arc(j, i=i):
            return _arc_ok(w[i:j + 1], tol)[0]

        # three points' circle is exact, so a booleans' stub at the run's start (a 2um step off it at a keep's
        # corner) bends it to a tiny radius and fails it, where four points find the arc the rest lies on
        ja = _longest(arc, i, last, i + 2)
        ja = _longest(arc, i, last, i + 3) if ja is None else ja
        if ja is not None and ja > (jl or i):
            # the circle from the run's inner vertices when it has enough: its ends may be another run's
            whole = _arc_ok(w[i:ja + 1], tol)[1]
            inner = _circle_fit(w[i + 1:ja])[1] if ja - i >= 4 else whole
            runs.append((i, ja, inner if abs(inner[2] - whole[2]) < 0.1 * whole[2] else whole))
            i = ja
        else:
            jl = jl or i + 1
            if jl > i + 1:
                # a short line over a booleans' stub where two arcs meet (the first's last vertex, a step, the
                # second's): it stops at the stub when the arc from there reaches past it, so the stub is a crumb
                after = _longest(lambda j, i=i: _arc_ok(w[i + 1:j + 1], tol)[0], i + 1, last, i + 3)
                jl = i + 1 if after is not None and after > jl else jl
            runs.append((i, jl, _line_fit(w[i:jl + 1])[1]))
            i = jl
    return runs


def _dist_to(prim, x) -> float:
    if prim[0] == "L":
        c, d = prim[1], prim[2]
        e = x - c
        return abs(float(d[0] * e[1] - d[1] * e[0]))
    return abs(float(np.linalg.norm(x - prim[1])) - prim[2])


def _candidates(pa, pb, v):
    out = [v]
    lines = [p for p in (pa, pb) if p[0] == "L"]
    circles = [p for p in (pa, pb) if p[0] == "C"]
    for ln in lines:
        out.append(ln[1] + ((v - ln[1]) @ ln[2]) * ln[2])  # v onto the line
    if len(lines) == 2:
        (_, c1, d1), (_, c2, d2) = lines
        m = np.column_stack([d1, -d2])
        if abs(np.linalg.det(m)) > 1e-12:
            s, _ = np.linalg.solve(m, c2 - c1)
            out.append(c1 + s * d1)
    elif len(lines) == 1:
        (_, c, d), (_, o, r) = lines[0], circles[0]
        foot = c + ((o - c) @ d) * d
        out.append(foot)
        h2 = r * r - float((foot - o) @ (foot - o))
        if h2 > 0:
            out += [foot + math.sqrt(h2) * d, foot - math.sqrt(h2) * d]
    else:
        (_, o1, r1), (_, o2, r2) = circles
        span = float(np.linalg.norm(o2 - o1))
        if span > 1e-12:
            u = (o2 - o1) / span
            out += [o1 + r1 * u, o1 - r1 * u]
            a = (span ** 2 + r1 ** 2 - r2 ** 2) / (2 * span)
            h2 = r1 * r1 - a * a
            if h2 > 0:
                base, n = o1 + a * u, np.array([-u[1], u[0]])
                out += [base + math.sqrt(h2) * n, base - math.sqrt(h2) * n]
    return out


def _join(pa, pb, v):
    """Where two fitted runs meet near the vertex v: their intersection, or their tangent point when they touch,
    whichever lies on both within the fit (a point on a line keeps that line's direction exact)."""
    best, score = v, math.inf
    for x in _candidates(pa, pb, v):
        far = float(np.linalg.norm(x - v))
        if far > 2.0:
            continue
        s = max(_dist_to(pa, x), _dist_to(pb, x)) + 0.01 * far
        if s < score:
            best, score = x, s
    return best


def _segments(w, runs, joins, closed=False):
    """Segments from runs and their join points (joins[k] starts run k; joins[-1] ends the last). A run its join
    points would turn back on itself (two joins of a run shorter than the fit's slack crossing over) keeps its own
    end vertices instead."""
    joins = list(joins)
    for k, (i, j, _) in enumerate(runs):
        if (joins[k + 1] - joins[k]) @ (w[j] - w[i]) <= 0:
            joins[k], joins[k + 1] = w[i], w[j]
            if closed and k == 0:
                joins[-1] = joins[0]
            if closed and k == len(runs) - 1:
                joins[0] = joins[-1]
    segs = []
    for k, (i, j, prim) in enumerate(runs):
        p0, p1 = joins[k], joins[k + 1]
        if np.linalg.norm(p1 - p0) < 1e-9:
            continue
        if prim[0] == "L":
            segs.append(("line", _pt(p0), _pt(p1)))
            continue
        m, chord = (p0 + p1) / 2, p1 - p0
        n = np.array([-chord[1], chord[0]]) / np.linalg.norm(chord)
        c = m + ((prim[1] - m) @ n) * n
        a, b = p0 - c, w[(i + j) // 2] - c  # the way round: towards the run's middle vertex
        segs.append(("arc", _pt(p0), _pt(p1), _pt(c), bool(a[0] * b[1] - a[1] * b[0] > 0)))
    return segs


def _pt(p) -> tuple:
    return (float(p[0]), float(p[1]))


def _fits(segs, w, tol) -> bool:
    if not segs:
        return False
    rebuilt = np.vstack([segment_points(s, 0.05) for s in segs])
    back = LineString(rebuilt)
    there = LineString(w)
    near = shapely.distance(shapely.points(w), back).max()
    sag = 0.002  # the polygonised arcs' chords sit inside the true arcs by under this
    return bool(near <= tol and shapely.distance(shapely.points(rebuilt), there).max() <= tol + sag)


def _start(p) -> int:
    """The ring's sharpest vertex (a run boundary for certain), else 0."""
    a = p - np.roll(p, 1, axis=0)
    b = np.roll(p, -1, axis=0) - p
    turn = np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(axis=1)))
    return int(np.argmax(turn)) if turn.max() > math.radians(2) else 0


def _fit_open(w, tol=FIT) -> list:
    """Exact segments along the open polyline w, from w[0] to w[-1] exactly."""
    runs = _runs(w, tol)
    joins = [w[0]] + [_join(runs[k][2], runs[k + 1][2], w[runs[k][1]]) for k in range(len(runs) - 1)] + [w[-1]]
    segs = _segments(w, runs, joins)
    return segs if _fits(segs, w, tol + 0.002) else _lines(w)


def _fit_closed(p, tol=FIT) -> list:
    p = np.roll(p, -_start(p), axis=0)
    w = np.vstack([p, p[:1]])
    runs = _runs(w, tol)
    if len(runs) == 1:
        return _lines(w)
    joins = [_join(runs[-1][2], runs[0][2], w[0])]
    joins += [_join(runs[k][2], runs[k + 1][2], w[runs[k][1]]) for k in range(len(runs) - 1)]
    joins.append(joins[0])
    segs = _segments(w, runs, joins, closed=True)
    return segs if _fits(segs, w, tol + 0.002) else _lines(w)


def _lines(w) -> list:
    return [("line", _pt(a), _pt(b)) for a, b in itertools.pairwise(w) if np.linalg.norm(b - a) > 1e-9]


def _exact(x: Polygon) -> Region:
    p = orient(x, 1.0)
    outer = GrownLoop(tuple(_tangent(_tidy(_fit_closed(_ring(p.exterior.coords))))))
    holes = tuple(GrownLoop(tuple(_tangent(_tidy(_fit_closed(_ring(r.coords)))))) for r in p.interiors)
    return Region((outer,), holes)


def _primitive(seg):
    """A line or arc segment's line or circle (`_join`'s), None for a spline."""
    if seg[0] == "line":
        a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
        n = float(np.linalg.norm(b - a))
        return ("L", a, (b - a) / n) if n > 1e-12 else None
    if seg[0] == "arc":
        return ("C", np.asarray(seg[3], float), math.dist(seg[1], seg[3]))
    return None


def _moved(seg, start=None, end=None):
    """The segment with its start or end moved (an arc keeps its centre)."""
    if seg[0] == "line":
        return ("line", start or seg[1], end or seg[2])
    return ("arc", start or seg[1], end or seg[2], seg[3], seg[4])


def _tidy(segs: list) -> list:
    """The loop with each segment under `SHORT` long between two lines or arcs dropped, its neighbours run on to
    where they meet near it (`_join`), and each line or arc under `TOL` beside a spline dropped, the spline run on to
    its far end: a fit's crumb (a 0.04mm arc at a keep's corner) is no face the body needs, and a draft or a fillet
    trips on it. A run of short segments as long as `SHORT` is no crumb (`_cluster`). An open spline under `SHORT` is
    a crumb too: a spline beside it run on to its far end, else made its chord (and then tidied as a line). A line of
    no length has no direction to join by, and is left out first."""
    segs = [s for s in segs if s[0] != "line" or _primitive(s) is not None]
    k = 0
    while len(segs) > 3 and k < len(segs):
        seg = segs[k]
        before, after = segs[k - 1], segs[(k + 1) % len(segs)]
        if seg[0] == "spline" and not seg[2] and _length(seg) < SHORT:
            if before[0] == "spline" and not before[2]:
                segs[k - 1] = ("spline", (*before[1][:-1], seg[1][-1]), False)
                del segs[k]
                k = max(k - 1, 0)
            elif after[0] == "spline" and not after[2]:
                segs[(k + 1) % len(segs)] = ("spline", (seg[1][0], *after[1][1:]), False)
                del segs[k]
                k = max(k - 1, 0)
            else:
                segs[k] = ("line", seg[1][0], seg[1][-1])
            continue
        pa, pb = _primitive(before), _primitive(after)
        if seg[0] != "spline" and "spline" in (before[0], after[0]) and _length(seg) < TOL:
            # beside a spline, a crumb under TOL: the spline's end moved onto its far end (the outline moves under TOL)
            if before[0] == "spline":
                segs[k - 1] = ("spline", (*before[1][:-1], seg[2]), before[2])
            else:
                segs[(k + 1) % len(segs)] = ("spline", (seg[1], *after[1][1:]), after[2])
            del segs[k]
            k = max(k - 1, 0)
            continue
        if seg[0] == "spline" or pa is None or pb is None or _length(seg) >= SHORT or _cluster(segs, k) >= SHORT:
            k += 1
            continue
        v = (np.asarray(seg[1], float) + np.asarray(seg[2], float)) / 2
        x = _pt(_join(pa, pb, v))
        if max(_dist_to(pa, np.asarray(x)), _dist_to(pb, np.asarray(x))) > FIT or math.dist(x, v) > SHORT:
            k += 1
            continue
        segs[k - 1] = _moved(before, end=x)
        segs[(k + 1) % len(segs)] = _moved(after, start=x)
        del segs[k]
        k = max(k - 1, 0)
    return segs


def _heading(seg, end: bool) -> np.ndarray:
    """A line's or an arc's unit direction at its start or `end`."""
    if seg[0] == "line":
        d = np.asarray(seg[2], float) - np.asarray(seg[1], float)
    else:
        r = np.asarray(seg[2] if end else seg[1], float) - np.asarray(seg[3], float)
        d = np.array([-r[1], r[0]]) if seg[4] else np.array([r[1], -r[0]])
    return d / float(np.linalg.norm(d))


def _turn(a, b) -> float:
    """The angle (deg) from heading a to heading b."""
    return abs(math.degrees(math.atan2(a[0] * b[1] - a[1] * b[0], float(a @ b))))


def _touch(prim, c, r):
    """The circle about `c` radius `r`'s contact with `prim` (a line or circle it nearly touches): `(kind, value)`
    for `_refillet`: ("L", signed offset of c from the line) or ("C", the distance between centres, r1 + r or
    |r1 - r|, whichever c is nearer)."""
    if prim[0] == "L":
        d = prim[2]
        e = c - prim[1]
        side = 1.0 if float(d[0] * e[1] - d[1] * e[0]) >= 0 else -1.0
        return "L", side * r
    o, r1 = prim[1], prim[2]
    dist = float(np.linalg.norm(c - o))
    return "C", min((r1 + r, abs(r1 - r)), key=lambda x: abs(x - dist))


def _locus(prim, touch):
    """The centres touching `prim` as `touch` says: ("L", point, direction) a line, ("C", centre, radius) a circle."""
    if touch[0] == "L":
        d = prim[2]
        return "L", prim[1] + touch[1] * np.array([-d[1], d[0]]), d
    return "C", prim[1], touch[1]


def _moved_ok(orig, moved, span: float, old: LineString) -> bool:
    """True when moving a neighbour's end kept a valid, unwrapped curve on `old`."""
    if math.dist(moved[1], moved[2]) < 1e-6:
        return False
    orig_len, moved_len = _length(orig), _length(moved)
    if moved_len < orig_len / 2 or moved_len > orig_len + span + TOL:
        return False
    return shapely.distance(old, shapely.points(segment_points(moved, 0.01))).max() <= TOL / 2


def _refillet(before, seg, after):
    """`(before, seg, after)` with the arc `seg` moved (its radius kept) to touch both neighbours' lines or circles,
    the joins at the touching points; None where it cannot (no centre, or one too far)."""
    pa, pb = _primitive(before), _primitive(after)
    c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
    la, lb = _locus(pa, _touch(pa, c, r)), _locus(pb, _touch(pb, c, r))
    # the loci as lines and circles meet where a join would: `_candidates` gives their crossings
    found = [x for x in _candidates(la, lb, c)[1:] if _dist_to(la, x) < 1e-9 * (1 + r) + 1e-12
             and _dist_to(lb, x) < 1e-9 * (1 + r) + 1e-12]
    if not found:
        return None
    centre = min(found, key=lambda x: float(np.linalg.norm(x - c)))

    def foot(prim):
        if prim[0] == "L":
            return prim[1] + ((centre - prim[1]) @ prim[2]) * prim[2]
        u = centre - prim[1]
        return prim[1] + prim[2] * u / float(np.linalg.norm(u))

    p0, p1 = _pt(foot(pa)), _pt(foot(pb))
    if math.dist(p0, p1) < 1e-6:
        return None
    made = ("arc", p0, p1, _pt(centre), seg[4])
    span = sum(_length(x) for x in (before, seg, after))
    if _length(made) > span + TOL:
        return None
    # the arc turns about its middle (its centre moves r times the kink) and its ends slide along the neighbours:
    # what may not move is the outline
    old = LineString(np.vstack([segment_points(x, 0.01) for x in (before, seg, after)]))
    if shapely.distance(old, shapely.points(segment_points(made, 0.01))).max() > TOL / 2:
        return None
    mb, ma = _moved(before, end=p0), _moved(after, start=p1)
    if not (_moved_ok(before, mb, span, old) and _moved_ok(after, ma, span, old)):
        return None
    return mb, made, ma


def _reversed(seg):
    """A line or arc run the other way."""
    if seg[0] == "line":
        return ("line", seg[2], seg[1])
    return ("arc", seg[2], seg[1], seg[3], not seg[4])


def _swung(before, seg, after):
    """`(before, seg, after)` with the arc `seg` re-drawn from its start, tangent to `before` there, to touch
    `after`'s line or circle (its radius free, its end sliding along `after`); None where it cannot or the outline
    would move more than TOL / 2. Where `_refillet` keeps the radius, the centre of a long flat arc (a member's side
    eased into its fillet by a 0.8mm arc of r 19) moves r times the kink, too far; its radius changes little."""
    p0 = np.asarray(seg[1], float)
    t = _heading(before, True)
    nl = np.array([-t[1], t[0]])
    s = 1.0 if seg[4] else -1.0
    pb = _primitive(after)
    c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
    if pb is None:
        return None
    touch = _touch(pb, c, r)
    if pb[0] == "L":
        a, d = pb[1], pb[2]
        cross = lambda u, v: float(u[0] * v[1] - u[1] * v[0])
        side = 1.0 if touch[1] >= 0 else -1.0
        den = side - s * cross(d, nl)
        R = cross(d, p0 - a) / den if abs(den) > 1e-12 else -1.0
    else:
        o, rc = pb[1], pb[2]
        e = rc if abs(touch[1] - (r + rc)) < 1e-9 * (1 + r) or touch[1] > max(r, rc) else -rc
        w = p0 - o
        den = 2 * s * float(w @ nl) - 2 * e
        R = (e * e - float(w @ w)) / den if abs(den) > 1e-12 else -1.0
    if not (R > 0 and math.isfinite(R)):
        return None
    centre = p0 + s * R * nl
    if pb[0] == "L":
        p1 = pb[1] + ((centre - pb[1]) @ pb[2]) * pb[2]
    else:
        u = centre - pb[1]
        p1 = pb[1] + pb[2] * u / float(np.linalg.norm(u))
    made = ("arc", seg[1], _pt(p1), _pt(centre), seg[4])
    if math.dist(made[1], made[2]) < 1e-6:
        return None
    span = sum(_length(x) for x in (before, seg, after))
    if _length(made) > span + TOL:   # longer than the run it eases: it strays (a near-parallel solve's huge radius)
        return None
    old = LineString(np.vstack([segment_points(x, 0.01) for x in (before, seg, after)]))
    if shapely.distance(old, shapely.points(segment_points(made, 0.01))).max() > TOL / 2:
        return None
    moved = _moved(after, start=made[2])
    if not _moved_ok(after, moved, span, old):
        return None
    return before, made, moved


def _eased(before, seg, after):
    """`(before, seg, after)` with `seg` made tangent to both: `_refillet` (its radius kept), else `_swung` from
    either end, that end held; None where none moves the outline under TOL / 2."""
    moved = _refillet(before, seg, after)
    if moved is not None:
        return moved
    moved = _swung(before, seg, after)
    if moved is not None and _turn(_heading(moved[1], True), _heading(moved[2], False)) < 1e-6:
        return moved
    moved = _swung(_reversed(after), _reversed(seg), _reversed(before))
    if moved is not None and _turn(_heading(moved[1], True), _heading(moved[2], False)) < 1e-6:
        return tuple(_reversed(x) for x in moved[::-1])
    return None


def _tangent(segs: list) -> list:
    """The loop with each arc under `FILLET_CRUMB` long between two lines or arcs, whose joins turn under `KINK`,
    re-fitted tangent to both (`_eased`, moving no point of the outline more than TOL / 2): a fit of a short arc (a 0.3mm
    rounding between two fillets) holds its points to `FIT` but its ends' directions only to about FIT over its
    length, a 1-2deg kink a cast part's inside-corner lint reads as a sharp corner."""
    segs = list(segs)
    n = len(segs)
    if n < 3:
        return segs
    for k in range(n):
        before, seg, after = segs[k - 1], segs[k], segs[(k + 1) % n]
        if seg[0] != "arc" or before[0] == "spline" or after[0] == "spline" or _length(seg) >= FILLET_CRUMB:
            continue
        kinks = (_turn(_heading(before, True), _heading(seg, False)), _turn(_heading(seg, True), _heading(after, False)))
        if max(kinks) >= KINK or max(kinks) < 1e-3:
            continue
        moved = _eased(before, seg, after)
        if moved is not None:
            segs[k - 1], segs[k], segs[(k + 1) % n] = moved
    return segs


def _cluster(segs: list, k: int) -> float:
    """The length of the run of segments under `SHORT` round segment k: a crumb's cluster at a corner is short, while
    a run as long as `SHORT` is a curve the fit drew as short lines (a polyline arc), not crumbs: joined one by one,
    each neighbour turned a little off the outline, and together they cut a keep's corner by 0.013mm."""
    n, total, seen = len(segs), _length(segs[k]), {k}
    for step in (-1, 1):
        j = (k + step) % n
        while j not in seen and total < SHORT:
            length = _length(segs[j])
            if length >= SHORT:
                break
            total += length
            seen.add(j)
            j = (j + step) % n
    return total


def _length(seg) -> float:
    pts = segment_points(seg, 0.01)
    return float(np.hypot(*np.diff(pts, axis=0).T).sum())


# --- splines for the smooth form ---------------------------------------------------------------------------------


def _resample(w, step, closed):
    """Points evenly `step` apart along the polyline w (closed: back to w[0], which is not repeated)."""
    if closed:
        w = np.vstack([w, w[:1]])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(w, axis=0).T))])
    n = max(4 if not closed else 8, math.ceil(s[-1] / step))
    t = np.linspace(0, s[-1], n + 1)
    out = np.column_stack([np.interp(t, s, w[:, 0]), np.interp(t, s, w[:, 1])])
    return out[:-1] if closed else out


def _taubin(p, closed, rounds=4):
    """Shrink-free smoothing (Taubin's lambda|mu), ends held when open."""
    q = p.copy()
    for _ in range(rounds):
        for f in (0.5, -0.53):
            avg = (np.roll(q, 1, axis=0) + np.roll(q, -1, axis=0)) / 2
            move = f * (avg - q)
            if not closed:
                move[0] = move[-1] = 0
            q = q + move
    return q


def _spline_run(w, closed, allowed, keep, body, outline, step, deviation):
    """One spline through a free run of the outline, smoothed, staying in the space, out of every avoid and keep,
    out of `body` (the exact region shrunk by TOL / 4: it deviates outward only, so it thins no member) and within
    `deviation` of the outline; None when no spacing tried keeps to that."""
    inside = allowed.buffer(-TOL / 4)
    loose = allowed.buffer(TOL / 2)
    hard = keep.buffer(-TOL / 2) if not keep.is_empty else keep
    for spacing, rounds in ((step, 4), (step / 2, 2), (step / 2, 0), (step / 4, 0)):
        p = _resample(w, spacing, closed)
        # the points pushed out a hair (the region is on the loop's left), so the spline's sag between them stays
        # outside the body; an open run's ends stay where the forced runs meet them
        e = (np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)) if closed else np.gradient(p, axis=0)
        out = np.column_stack([e[:, 1], -e[:, 0]]) / np.maximum(np.hypot(*e.T), 1e-12)[:, None]
        if not closed:
            out[0] = out[-1] = 0
        p = p + (TOL / 4) * out
        q = _taubin(p, closed, rounds) if rounds else p.copy()
        bad = (~shapely.contains_xy(inside, q[:, 0], q[:, 1]) | shapely.contains_xy(keep, q[:, 0], q[:, 1])
               | shapely.contains_xy(body, q[:, 0], q[:, 1]))
        q[bad] = p[bad]
        q = _outward(q, out, closed, body, min(0.05, spacing / 8))
        seg = ("spline", tuple(_pt(v) for v in q), closed)
        s = segment_points(seg, min(0.05, spacing / 8))
        if (shapely.contains_xy(loose, s[:, 0], s[:, 1]).all()
                and not (not hard.is_empty and shapely.contains_xy(hard, s[:, 0], s[:, 1]).any())
                and not shapely.contains_xy(body, s[:, 0], s[:, 1]).any()
                and shapely.distance(shapely.points(s), outline).max() <= deviation):
            return seg
    return None


def _outward(q, out, closed, body, step, rounds=8):
    """The spline's points `q` pushed out along `out` (their outward normals) where the spline between them dips
    into `body`, each by its deepest dip near it, until it dips nowhere (or `rounds` pass)."""
    edge = body.boundary
    shapely.prepare(edge)
    for _ in range(rounds):
        cs, length = _spline(q, closed)
        knots = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.vstack([q, q[:1]]) if closed else q,
                                                                  axis=0).T))])
        t = np.linspace(0, length, _count(length, step, 3) + 1)
        s = cs(t)
        bad = shapely.contains_xy(body, s[:, 0], s[:, 1])
        if not bad.any():
            break
        depth = shapely.distance(shapely.points(s[bad]), edge) + TOL / 8
        k = np.searchsorted(knots, t[bad])
        nearer = np.where(np.abs(knots[np.clip(k - 1, 0, len(knots) - 1)] - t[bad])
                          <= np.abs(knots[np.clip(k, 0, len(knots) - 1)] - t[bad]), k - 1, k)
        nearer = np.clip(nearer, 0, len(knots) - 1) % len(q) if closed else np.clip(nearer, 0, len(q) - 1)
        push = np.zeros(len(q))
        np.maximum.at(push, nearer, depth)
        q = q + 1.5 * push[:, None] * out
    return q


def _noise_forced(edge: np.ndarray, lengths: np.ndarray) -> np.ndarray:
    """The loop's forced edges with each free run under `SHORT` long between forced ones made forced too: where the
    outline meets the space, an avoid or a keep, a joint blend's booleans leave a few vertices a hair off it (a fraction
    of a micrometre, past `_ON`); splined, such a run is a 0.04mm crumb meeting its neighbours at kinks, which a
    draft's offset turns back on itself (`draft._turned_back`). It is the forced run's own outline, fitted with it."""
    if edge.all() or not edge.any():
        return edge
    out = edge.copy()
    n = len(edge)
    start = int(np.argmax(edge & ~np.roll(edge, 1)))  # a forced run's first edge: free runs start after it
    k = 0
    while k < n:
        i = (start + k) % n
        if edge[i]:
            k += 1
            continue
        j = k
        while j < n and not edge[(start + j) % n]:
            j += 1
        idx = [(start + m) % n for m in range(k, j)]
        if lengths[idx].sum() < SHORT:
            out[idx] = True
        k = j
    return out


def _smooth_loop(ring, forced, allowed, keep, body, step, deviation) -> GrownLoop:
    p = _ring(ring.coords)
    outline = LineString(np.vstack([p, p[:1]]))
    on = shapely.distance(shapely.points(p), forced) <= _ON
    mids = (p + np.roll(p, -1, axis=0)) / 2
    edge = on & np.roll(on, -1) & (shapely.distance(shapely.points(mids), forced) <= _ON)  # edge k: p[k] -> p[k+1]
    edge = _noise_forced(edge, np.hypot(*(np.roll(p, -1, axis=0) - p).T))
    if not edge.any():
        seg = _spline_run(p, True, allowed, keep, body, outline, step, deviation)
        return GrownLoop((seg,) if seg else tuple(_fit_closed(p)))
    if edge.all():
        return GrownLoop(tuple(_fit_closed(p)))
    first = int(np.argmax(edge & ~np.roll(edge, 1)))  # a forced run's first edge
    order = np.roll(np.arange(len(p)), -first)
    e, pts = edge[order], p[order]
    segs, k, n = [], 0, len(p)
    while k < n:
        j = k
        while j < n and e[j] == e[k]:
            j += 1
        w = np.vstack([pts, pts[:1]])[k:j + 1]
        if e[k]:
            segs += _fit_open(w)
        else:
            seg = _spline_run(w, False, allowed, keep, body, outline, step, deviation) if len(w) > 2 else None
            segs += [seg] if seg else _fit_open(w)
        k = j
    return GrownLoop(tuple(segs))


# last: forms_even reads this module's names (the evened forms and holes `draw` and `_region` call)
from aicad.kits.grown.kernel import forms_even
