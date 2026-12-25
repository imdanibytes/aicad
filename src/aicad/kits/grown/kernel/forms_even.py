"""The core's forms drawn from the evened outline (grown bodies spec §5c item 3), and the brief's holes drawn exact
(§5b item 4). Pure numerics (numpy, scipy, shapely): never imports OCP.

Each form first draws its region as `aicad.kits.grown.kernel.form` does (the members' union, closed, opened, clipped to the
space, its openings ruled), then `even`s it (`aicad.kits.grown.kernel.even`: the free edges moved until the stress along them is
even, the keeps, the holes, the avoids and the space's limit fixed, the brief's symmetry kept), then fits its outline
in its own way. Under a taper the far face is evened (the thinnest section, the one `grown_ok` reads) and the near
face drawn `thickness · tan(taper)` outside it (mitred, the erosion's inverse); soft's and smooth's evened outline is
then opened and closed to the form's own radii (`_tidy`), so the mesh's ripples where a free edge meets a fixed one
go:

- **soft**: each free run of the evened outline fitted with tangent-continuous lines and arcs (`aicad.kits.grown.kernel.biarc`),
  each run on the space's, an avoid's or a keep's outline fitted exact as before (`form._fit_open`); a free run joins
  a forced one tangent where the evened outline already meets it within `JOIN_DEG`, else at the corner it makes. So
  the outline is straight or smoothly curving, a corner only where the free edge meets a fixed face at an angle;
- **smooth**: the evened outline's free runs as smooth's splines (`form._smooth_fit`, G2, outward only);
- **boxy**: the members' rectangles kept, straight on their directions, with sharp (or chamfered) outside corners;
  only the inside corners change: each is rounded to the largest radius of `BOXY_RADII` x the inside radius whose
  fillet the evening filled at least `BOXY_FILL` of (the evened radius, snapped to a ladder so the cutter list stays
  short), so a loaded inside corner gets the radius the stress asks for and an idle one keeps the least. Where its
  own sharp corners hold the evening off, soft's evened outline says how far each corner fills.

Where evening cannot run (the section has no free edge, or no solve: a load off the body) or its fit breaks a promise
(`form._promises`), the form's own drawing stands.

**Holes** (`exact_holes`): after the form, every segment lying on a declared hole's bore or its ring's outer circle
(to `SNAP`) is replaced by the exact arc of that circle (a whole loop on it by two half circles), its neighbours'
ends moved onto it: a hole stays round, never fitted or smoothed. **Slender openings** (`fill_slender`): an opening
between members more than `SLENDER` times as long as it is wide, whose long axis lies along none of the members
round it (within `ALONG_DEG`), is filled: a slot no load path made."""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError, GrownLoop, Layout, Region
from aicad.kits.grown.kernel import biarc, draft_outline
from aicad.kits.grown.kernel import even as grow_even
from aicad.kits.grown.kernel import form as F

ROUNDS = 80          # evening's rounds for a form
JOIN_DEG = 30.0      # a free run meeting a forced one within this is joined to it tangent
BOXY_RADII = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)  # boxy's inside radii, x the process's inside radius
BOXY_FILL = 0.5      # a boxy inside corner takes a radius whose fillet the evening filled at least this much of
SNAP = 0.02          # mm: a segment this near a hole's circle all along lies on it
SLENDER = 4.0        # an opening longer than this many times its width (off its members' lines) is filled
ALONG_DEG = 15.0     # an opening's long axis this near a member's line lies along it


def evened(x: Polygon, brief: Brief2D, rules: GrowRules, layout: Layout | None = None, members=None,
           flanged=None) -> Polygon:
    """`x` with its free edges evened (`even.evening`), or `x` itself where evening cannot run or leaves it. Under a
    taper the far face is evened (the thinnest section, the one `grown_ok` reads: `x` eroded by `thickness ·
    tan(taper)`, its keeps put back) and the near face drawn that far outside it, except off a keep's face (machined
    square, not drafted). `members` (the form's own member shapes) are put back: the evening may thin an idle stretch,
    never a member under its sized width. Given the `layout`, the evened outline is tidied as the form's own region
    is (`_tidy`: no ripple tighter than the form's radii). `flanged`: a flanged section's `Flanged` (spec §5d), the
    section evened (its rims' stress), None flat."""
    if not any(len(case) for case in brief.cases):
        return x   # nothing loads it: no stress to even
    allowed = F._allowed(brief)
    keeps = F._keeps(brief, allowed)
    d = brief.thickness * math.tan(math.radians(rules.taper_deg))
    src, fixed = x, ()
    if d > 0:
        # the far face's share of each avoid's outline (eroded with it) stays put: moved, a room's or a bore's curve
        # came back from the near face's offset in slivers a taper closes (the engine mount's head room)
        fixed = tuple(Polygon(a).buffer(d, join_style="mitre", mitre_limit=1e3).boundary for a in brief.avoid)
        src = unary_union([x.buffer(-d, join_style="mitre", mitre_limit=1e3),
                           *[k.intersection(x) for k in keeps]]).buffer(0)
        if not isinstance(src, Polygon) or len(src.interiors) != len(x.interiors):
            return x
    try:
        got = grow_even.evening(src, brief, rules, fixed=fixed, max_iter=ROUNDS, grow=True, flanged=flanged)
    except GrowError:
        return x
    p = got.polygon
    if got.kept == 0 or not isinstance(p, Polygon) or not p.is_valid or p.is_empty:
        return x
    p = _uncrumbed(p)
    if d > 0:
        # mitred, the inverse of the far face's erosion (a round join leaves arcs of radius d the taper closes), and
        # not past a keep's face the body did not run on past (machined square, not drafted)
        p = _out(p, d, allowed, keeps, x)
    if members is not None:   # with the bands of members the space's edge or an avoid clips (`form._bands`)
        p = _uncrumbed(unary_union([p, members.intersection(allowed),
                                    *(F._bands(layout, allowed) if layout is not None else [])]))
    if layout is not None:
        p = _tidy(p, layout, brief, rules, allowed, keeps)
    p = _uncrumbed(F._symmetric(p, brief, rules, allowed, layout))
    # the evening may narrow an opening or a slot under `min_gap` (or a hollow under its cost): filled as the forms do
    p = F._fill_holes(p, rules, allowed)
    if not isinstance(p, Polygon) or not p.is_valid or len(p.interiors) != len(x.interiors):
        return x
    return _uncrumbed(p)


def _uncrumbed(p):
    """`p` (a Polygon) without its booleans' crumbs (`form._ring`: vertices under `form._CRUMB` apart, in line or a
    spike), or `p` where dropping them would leave it invalid (or it is not one Polygon). Each union, opening and
    closing of the evened outline leaves pairs of vertices 1e-9 to 1e-5mm apart, and the edge between such a pair has
    no direction of its own: the evening's last bits (another machine's BLAS, about 1e-12mm) turn it, and the next
    mitred offset (`form._open`'s, `_out`'s) swings its corner by up to a millimetre, a round one's input
    simplification (GEOS's, to a hundredth of its distance) keeps or drops the vertex beside it, and the fit takes
    other points: the engine's main cap read 8e-5 apart on GitHub's runners (#64). Taken out after each step, the
    outline drawn moves by the evening's noise only."""
    if not isinstance(p, Polygon) or p.is_empty:
        return p
    q = Polygon(F._ring(p.exterior.coords), [F._ring(r.coords) for r in p.interiors])
    return q if q.is_valid and len(q.interiors) == len(p.interiors) else p


def _out(p, by: float, allowed, keeps, ref=None):
    """`p` grown `by` (mitred), cut to the space, the keeps put back, and not grown past a keep's face where `ref`
    (else `p`) does not run on past it (round a keep's corners it may: a step there would leave a sliver; where the
    corner is on the space's edge, the body then runs on `by` past the keep's face, a carry-over)."""
    ref = p if ref is None else ref
    q = p.buffer(by, join_style="mitre", mitre_limit=5.0).intersection(allowed)
    if keeps:
        kept = unary_union(keeps)
        off = kept.buffer(by, join_style="mitre", mitre_limit=5.0).difference(kept).difference(ref)
        if not off.is_empty:
            off = off.difference(unary_union([shapely.Point(c).buffer(3 * by) for c in _corners(keeps)]))
            q = q.difference(off)
    q = unary_union([q, *keeps])
    return q if isinstance(q, Polygon) and q.is_valid and len(q.interiors) == len(p.interiors) else p


def _corners(keeps, deg: float = 30.0) -> list:
    """The keeps' corners: their outlines' vertices turning more than `deg`."""
    out = []
    for k in keeps:
        for ring in (k.exterior, *k.interiors):
            q = np.asarray(ring.coords)[:-1]
            a, b = q - np.roll(q, 1, axis=0), np.roll(q, -1, axis=0) - q
            turn = np.degrees(np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(axis=1))))
            out += [tuple(v) for v in q[turn > deg]]
    return out


def _tidy(p, layout: Layout, brief: Brief2D, rules: GrowRules, allowed, keeps):
    """The evened outline opened to soft's outside radius and closed to its inside radius, as `form._region` draws
    soft's region (the keeps put back): the mesh's ripples where a free edge meets a fixed one (a few tenths of a
    millimetre, arcs a taper would close) go, the evened curves, far wider, stay."""
    close_r = max(2 * rules.inside_r, 0.5 * rules.min_member)
    open_r = min(rules.outside_r, 0.45 * rules.min_member)
    if open_r > 0:
        p = _uncrumbed(unary_union([F._open(p, open_r, lines=F._centrelines(layout, allowed)), *keeps]))
    p = _uncrumbed(F._close(p, 1.1 * close_r).intersection(allowed))
    return _uncrumbed(unary_union([p, *keeps]))


# --- soft --------------------------------------------------------------------------------------------------------


def soft(layout: Layout, brief: Brief2D, rules: GrowRules, flanged=None, strict: bool = True) -> Region:
    """Soft from the evened outline (see the module), else soft's own drawing; `flanged` the section evened.
    `strict` (the default) prefers a fit with no inside corner under the process's radius (`tight`), opening one
    where a fillet fits (`opened`); False takes the first fit, for an outline only sized on
    (`apply.flanged_region`'s flat outline)."""
    x, allowed, keeps = F._soft_shape(layout, brief, rules)
    xe = evened(x, brief, rules, layout, F._strips(layout), flanged)
    kept = None
    if xe is not x:
        for tol in (biarc.TOL, biarc.TOL / 4):
            # fitted to the outline a tolerance out (cut to the space): the arcs stray either side of what they fit,
            # and a member must not come out under its width
            region = _soft_fit(_out(xe, tol, allowed, keeps), allowed, keeps, tol)
            if not (region is not None and F._promises(region, xe, allowed, keeps, rules) and _wide(region, layout, x)
                    and not _stub(region, keeps) and not _closes(region, brief, rules)):
                continue
            if not (strict and tight(region, brief, rules)):
                return region
            # the fit's S-bends can leave a short arc under the inside radius: each opened to it where a fillet fits
            opened_ = opened(region, brief, rules)
            if (F._promises(opened_, xe, allowed, keeps, rules) and _wide(opened_, layout, x)
                    and not _stub(opened_, keeps) and not _closes(opened_, brief, rules)):
                if not tight(opened_, brief, rules):
                    return opened_
                region = opened_   # those a fillet fits opened, the rest left
            kept = region if kept is None else kept
    # a fit whose tight arc no fillet opens (a jog between two lines a degree apart) still evens the stress, where
    # soft's own drawing does not: it stands, and the process's inside-corner lint names the arc
    return kept if kept is not None else F._exact(x)


def _concave(region: Region):
    """Each loop of `region` with whether an arc turning its way (`seg[4]`) is concave (the body on its outside)."""
    for i, loop in enumerate((*region.outer, *region.holes)):
        pts = F.loop_points(loop, 0.2)
        area = 0.5 * float(np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1]))
        left = (area > 0) == (i < len(region.outer))   # the body on the loop's left
        yield loop, not left


def _under(seg, concave_way: bool, brief: Brief2D, rules: GrowRules) -> bool:
    """Whether `seg` is a concave arc under the inside radius, not a stated hole's bore (`tight`'s test)."""
    if seg[0] != "arc" or bool(seg[4]) != concave_way:
        return False
    r = math.dist(seg[1], seg[3])
    if r >= rules.inside_r * (1 - INSIDE_TOL):
        return False
    return not any(math.dist(seg[3], c) <= 1e-6 * (1 + b) and abs(r - b) <= 1e-6 * (1 + b) for c, b, _ in brief.holes)


def tight(region: Region, brief: Brief2D, rules: GrowRules) -> bool:
    """Whether `region` has an inside corner under the process's inside radius: a concave arc (the body on its outside)
    tighter than `rules.inside_r`, a stated hole's bore (`brief.holes`) not counted. The fit of the evened outline can
    leave one a fraction of a millimetre round where an S-bend's two arcs meet, under a casting's fillet (the
    cast-inside-corner lint): `opened` opens it where a fillet fits."""
    if rules.inside_r <= 0:
        return False
    return any(_under(seg, way, brief, rules) for loop, way in _concave(region) for seg in loop.segments)


OPEN_SPAN = 3   # segments either side of a tight arc its opened fillet may run over (the S-bend's short arcs)


def opened(region: Region, brief: Brief2D, rules: GrowRules) -> Region:
    """`region` with each concave arc under the inside radius (`tight`) re-drawn at the inside radius, tangent to
    the nearest lines or arcs either side it can touch within their lengths (up to `OPEN_SPAN` segments out, the
    segments between dropped): material added in the corner only, a fillet of the process's radius. An arc no fillet
    fits stays (the caller then refuses the fit)."""
    if rules.inside_r <= 0:
        return region
    loops = []
    for loop, way in _concave(region):
        segs = list(loop.segments)
        for _ in range(len(segs)):
            k = next((k for k, seg in enumerate(segs) if _under(seg, way, brief, rules)
                      and _fillet_over(segs, k, rules.inside_r) is not None), None)
            if k is None:
                break
            segs = _fillet_over(segs, k, rules.inside_r)
        loops.append(GrownLoop(tuple(segs)))
    n = len(region.outer)
    return Region(tuple(loops[:n]), tuple(loops[n:]))


def _fillet_over(segs: list, k: int, radius: float):
    """`segs` with the arc k, and the segments either side of it out to segments k-m0 and k+m1 (the fewest, each up
    to `OPEN_SPAN`), replaced by one arc tangent to those two, their ends moved to the touching points: of `radius`
    where the two turn the arc's way (an inside corner), else, between two lines turning the other way (the arc a
    jog's inside half: an S-bend a few degrees between two lines), the arc of the outside turn through the jog's
    ends. None where none fits within the two's lengths."""
    n = len(segs)
    spans = sorted(((m0, m1) for m0 in range(1, OPEN_SPAN + 1) for m1 in range(1, OPEN_SPAN + 1)),
                   key=lambda m: (m[0] + m[1], max(m)))
    for m0, m1 in spans:
        if m0 + m1 + 2 >= n:
            continue
        i0, i1 = (k - m0) % n, (k + m1) % n
        a, b = segs[i0], segs[i1]
        made = _corner_fillet(a, b, segs[k], radius) or _jog_fillet(a, b, segs[k], radius)
        if made is None:
            continue
        a2, b2 = F._moved(a, end=made[1]), F._moved(b, start=made[2])
        if (F._turn(F._heading(a2, True), F._heading(made, False)) > 0.5
                or F._turn(F._heading(made, True), F._heading(b2, False)) > 0.5
                or abs(F._arc_sweep(made[1], made[2], made[3], made[4])[1]) > math.pi):
            continue
        drop = {(k + j) % n for j in range(-m0 + 1, m1)}
        out = []
        for j in range(n):
            if j == i0:
                out.append(a2)
            elif j == k:
                out.append(made)
            elif j == i1:
                out.append(b2)
            elif j not in drop:
                out.append(segs[j])
        return out
    return None


def _corner_fillet(a, b, seg, radius: float):
    """The arc of `radius`, turning `seg`'s way, tangent to `a`'s and `b`'s lines or circles on `seg`'s centre's side,
    its ends within them; None where none is."""
    pa, pb = F._primitive(a), F._primitive(b)
    if pa is None or pb is None:
        return None
    c_old = np.asarray(seg[3], float)
    la, lb = F._locus(pa, F._touch(pa, c_old, radius)), F._locus(pb, F._touch(pb, c_old, radius))
    found = [c for c in F._candidates(la, lb, c_old)[1:]
             if F._dist_to(la, c) < 1e-9 * (1 + radius) + 1e-12 and F._dist_to(lb, c) < 1e-9 * (1 + radius) + 1e-12]
    if not found:
        return None
    centre = min(found, key=lambda c: float(np.linalg.norm(c - c_old)))
    p0, p1 = _foot(pa, centre), _foot(pb, centre)
    if p0 is None or p1 is None or not (_on(a, p0, end=True) and _on(b, p1, end=False)):
        return None
    return ("arc", F._pt(p0), F._pt(p1), F._pt(centre), seg[4])


def _jog_fillet(a, b, seg, radius: float):
    """Between two lines `a` and `b` turning under 30deg, the arc tangent to both whose ends are as far from where
    the lines meet as the nearer of `a`'s end and `b`'s start, its ends within them: turning against `seg` (an
    outside turn) or of `radius` or more; None otherwise."""
    if a[0] != "line" or b[0] != "line":
        return None
    ta, tb = F._heading(a, True), F._heading(b, False)
    theta = math.atan2(float(ta[0] * tb[1] - ta[1] * tb[0]), float(ta @ tb))
    if not 1e-4 < abs(theta) < math.radians(30):
        return None
    pa, pb = np.asarray(a[2], float), np.asarray(b[1], float)
    s, u = np.linalg.solve(np.column_stack([ta, -tb]), pb - pa)
    t = min(abs(s), abs(u))
    if s < 0 or u < 0 or t < 1e-6:   # the lines meet outside the jog
        return None
    x = pa + s * ta   # where the lines meet
    p0, p1 = x - t * ta, x + t * tb
    r = t / math.tan(abs(theta) / 2)
    centre = p0 + (r if theta > 0 else -r) * np.array([-ta[1], ta[0]])
    if not (_on(a, p0, end=True) and _on(b, p1, end=False)) or ((theta > 0) == bool(seg[4]) and r < radius):
        return None
    return ("arc", F._pt(p0), F._pt(p1), F._pt(centre), theta > 0)


def _foot(prim, centre):
    """Where a circle about `centre` touches `prim` (a line's foot, or the neighbour circle's point toward it)."""
    if prim[0] == "L":
        return prim[1] + ((centre - prim[1]) @ prim[2]) * prim[2]
    u = centre - prim[1]
    d = float(np.linalg.norm(u))
    return prim[1] + prim[2] * u / d if d > 1e-12 else None


def _on(seg, p, end: bool) -> bool:
    """Whether `p` lies on `seg` (a line or arc) short of the end that stays, or run on past the end that moves by
    under `FILLET_CRUMB` (over the jog the fillet drops): past its start where `end` (the end moves to p), before
    its end otherwise."""
    p = np.asarray(p, float)
    if seg[0] == "line":
        a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
        length = float(np.linalg.norm(b - a))
        t = float((p - a) @ (b - a)) / length
        return F.SHORT < t < length + F.FILLET_CRUMB if end else -F.FILLET_CRUMB < t < length - F.SHORT
    a0, sweep = F._arc_sweep(seg[1], seg[2], seg[3], seg[4])
    r = math.dist(seg[1], seg[3])
    a = math.atan2(p[1] - seg[3][1], p[0] - seg[3][0])
    t = ((a - a0) % (2 * math.pi) if sweep > 0 else (a0 - a) % (2 * math.pi)) * r
    if t > abs(sweep) * r + F.FILLET_CRUMB and t > math.pi * r:   # wrapped round before the start
        t -= 2 * math.pi * r
    length = abs(sweep) * r
    return F.SHORT < t < length + F.FILLET_CRUMB if end else -F.FILLET_CRUMB < t < length - F.SHORT


STUB = 0.5   # mm: a line running on past a keep's corner by less than this (more than `ON_KEEP`) is a stub


def _stub(region: Region, keeps) -> bool:
    """Whether a line of `region` runs on past a keep's corner (in line with the keep's face) by under `STUB`: the
    fit's growth round a corner on the space's edge. Split there (`draft_outline.split_at_keeps`) it is a face a
    fraction of a millimetre wide, drawn square beside drafted ones, which the taper may close and the cast lints
    read as a face of no draft."""
    corners = [np.asarray(c, float) for c in _corners(keeps)]
    for loop in (*region.outer, *region.holes):
        for seg in loop.segments:
            if seg[0] != "line":
                continue
            a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
            length = float(np.linalg.norm(b - a))
            if length < 1e-9:
                continue
            t = (b - a) / length
            for c in corners:
                along = float((c - a) @ t)
                on = abs(float(t[0] * (c - a)[1] - t[1] * (c - a)[0])) <= draft_outline.ON_KEEP
                inside = draft_outline.ON_KEEP < along < length - draft_outline.ON_KEEP
                if on and inside and min(along, length - along) < STUB:
                    return True
    return False


def _across(poly, cut, mid) -> float:
    """The length of the piece of `cut` in `poly` nearest `mid`."""
    pieces = [g for g in shapely.get_parts(cut.intersection(poly)) if g.geom_type == "LineString"]
    return min(pieces, key=lambda g: g.distance(shapely.Point(mid))).length if pieces else 0.0


def _wide(region: Region, layout: Layout, x) -> bool:
    """Every member of `region` at least as wide across its mid-span as soft's own drawing `x` drew it (or its width,
    the lesser), to `form.TOL`: the fit must not thin a member the outline's growth `_out` could not reach."""
    drawn = F.region_polygon(region, 0.02)
    for m in layout.members:
        a, b = np.asarray(m.a, float), np.asarray(m.b, float)
        length = float(np.linalg.norm(b - a))
        if length < 1e-9:
            continue
        n = np.array([a[1] - b[1], b[0] - a[0]]) / length
        mid = (a + b) / 2
        cut = LineString([mid - 2 * m.width * n, mid + 2 * m.width * n])

        if _across(drawn, cut, mid) < min(m.width, _across(x, cut, mid)) - F.TOL:
            return False
    return True


INSIDE_TOL = 0.01   # an arc within this share of the inside radius meets it (the fit's rounding)


def _closes(region: Region, brief: Brief2D, rules: GrowRules) -> bool:
    """The form's taper would close a side of `region` (`draft_outline.closes`: a fitted arc tighter than the taper's
    offset); its own drawing stands then."""
    d = brief.thickness * math.tan(math.radians(rules.taper_deg))
    if d <= 0:
        return False
    if draft_outline.closes(region, d):
        return True
    # and with every keep machined square (and the lines running on in line with them), as `apply` drafts it then
    split = draft_outline.split_at_keeps(region, brief)
    on = draft_outline.keeps_of_segments(split, brief)
    return draft_outline.closes(split, d, draft_outline._run_on(split, set(on)))


def _forced_edges(p: np.ndarray, forced) -> np.ndarray:
    """Edge k (p[k] to p[k+1]) lies on `forced` (the space's, an avoid's or a keep's outline)."""
    on = shapely.distance(shapely.points(p), forced) <= F._ON
    mids = (p + np.roll(p, -1, axis=0)) / 2
    edge = on & np.roll(on, -1) & (shapely.distance(shapely.points(mids), forced) <= F._ON)
    return F._noise_forced(edge, np.hypot(*(np.roll(p, -1, axis=0) - p).T))


def _soft_fit(xe: Polygon, allowed, keeps, tol: float) -> Region | None:
    forced = unary_union([allowed.boundary, *[k.boundary for k in keeps]])
    p = orient(xe, 1.0)
    try:
        outer = _soft_loop(p.exterior, forced, tol)
        holes = tuple(_soft_loop(r, forced, tol) for r in p.interiors)
    except (ValueError, np.linalg.LinAlgError):
        return None
    return Region((outer,), holes)


def _soft_loop(ring, forced, tol: float) -> GrownLoop:
    p = F._ring(ring.coords)
    edge = _forced_edges(p, forced)
    if not edge.any():
        return GrownLoop(tuple(biarc.fit_closed(p, tol)))
    if edge.all():
        return GrownLoop(tuple(F._fit_closed(p)))
    first = int(np.argmax(edge & ~np.roll(edge, 1)))
    order = np.roll(np.arange(len(p)), -first)
    e, pts = edge[order], p[order]
    runs, k, n = [], 0, len(p)
    while k < n:
        j = k
        while j < n and e[j] == e[k]:
            j += 1
        runs.append((bool(e[k]), np.vstack([pts, pts[:1]])[k:j + 1]))
        k = j
    fitted = [F._fit_open(w) if on else None for on, w in runs]
    out = []
    for i, (on, w) in enumerate(runs):
        if on:
            out += fitted[i]
            continue
        before, after = fitted[i - 1], fitted[(i + 1) % len(runs)]
        curve = biarc.Curve(w, False)
        t0 = _joined(F._heading(before[-1], True) if before else None, curve.tangent(0.0))
        t1 = _joined(F._heading(after[0], False) if after else None, curve.tangent(curve.length))
        out += biarc.fit_open(w, t0, t1, tol) if len(w) > 2 else F._fit_open(w)
    return GrownLoop(tuple(out))


def _joined(neighbour, own):
    """The neighbour's tangent where the run's own is within `JOIN_DEG` of it (a tangent join), else None (the
    run's own: a corner)."""
    if neighbour is None:
        return None
    return neighbour if F._turn(np.asarray(neighbour), np.asarray(own)) <= JOIN_DEG else None


# --- smooth ------------------------------------------------------------------------------------------------------


def smooth(layout: Layout, brief: Brief2D, rules: GrowRules, flanged=None, strict: bool = True) -> Region:
    """Smooth's splines fitted to the evened outline, else to smooth's own region; `flanged` the section evened
    (`strict` is soft's, unused: a spline has no arc to be tight)."""
    x, allowed, keeps = F._smooth_shape(layout, brief, rules)
    xe = evened(x, brief, rules, layout, F._tapered(layout), flanged)
    if xe is not x:
        region = F._smooth_fit(xe, x, allowed, keeps, rules)
        if F._promises(region, xe, allowed, keeps, rules):   # valid, in the space, the keeps held
            return region
    return F._smooth_fit(x, x, allowed, keeps, rules)


# --- boxy --------------------------------------------------------------------------------------------------------


def boxy(layout: Layout, brief: Brief2D, rules: GrowRules, flanged=None, strict: bool = True) -> Region:
    """Boxy's rectangles with each inside corner rounded to the radius the evening asks for (see the module);
    `flanged` the section evened (`strict` is soft's, unused: boxy rounds to at least the process's radius)."""
    open_r = min(rules.outside_r, 0.45 * rules.min_member)
    x, allowed, keeps = F._region(F._rectangles(layout), layout, brief, rules, close_r=rules.inside_r + F.TOL,
                                  open_r=open_r, bevel=True)
    if rules.inside_r <= 0:
        return F._exact(x)
    xe = evened(x, brief, rules, flanged=flanged)
    if xe is x:
        # its sharp corners can hold the evening off (no round lowers both the peak and the unevenness): soft's
        # outline, evened, asks for the same fillets at the same inside corners
        soft_x = F._soft_shape(layout, brief, rules)[0]
        xe = evened(soft_x, brief, rules, flanged=flanged)
        if xe is soft_x:
            return F._exact(x)
    rounded = _boxy_corners(x, xe, rules, allowed, keeps)
    if rounded is not x:
        region = F._exact(rounded)
        if F._promises(region, rounded, allowed, keeps, rules):
            return region
    return F._exact(x)


def _boxy_corners(x, xe, rules: GrowRules, allowed, keeps):
    """`x` with its inside corners rounded to the evened radii (see the module); `x` itself where none changes."""
    gain = xe.difference(x)
    holes = len(x.interiors)
    taken = []
    for f in sorted(BOXY_RADII[1:], reverse=True):
        r = f * rules.inside_r + F.TOL
        closed = F._close(x, r).intersection(allowed)
        for piece in F._polys(closed.difference(x)):
            if piece.area < 1e-6 or any(t.buffer(F.TOL).contains(piece) for t in taken):
                continue
            if gain.intersection(piece).area < BOXY_FILL * piece.area:
                continue
            y = unary_union([x, piece.buffer(F._HAIR, join_style="mitre").intersection(allowed)])
            if not isinstance(y, Polygon) or len(y.interiors) != holes:
                continue   # it bridges an opening: not a corner
            taken.append(piece)
    if not taken:
        return x
    y = unary_union([x, *[t.buffer(F._HAIR, join_style="mitre") for t in taken], *keeps]).intersection(allowed)
    y = unary_union([y, *keeps])
    return y if isinstance(y, Polygon) and y.is_valid and len(y.interiors) == holes else x


EVENED = {"soft": soft, "boxy": boxy, "smooth": smooth}


# --- holes ---------------------------------------------------------------------------------------------------------


def _on_circle(seg, c, r) -> bool:
    q = F.segment_points(seg, 0.1)
    return bool(np.abs(np.hypot(*(q - c).T) - r).max() <= SNAP)


def _onto(p, c, r) -> tuple:
    d = np.asarray(p, float) - c
    return biarc._pt(c + r * d / max(float(np.hypot(*d)), 1e-300))


def _end_of(seg, end: bool) -> tuple:
    """`seg`'s end (or start), whatever its kind."""
    if seg[0] == "spline":
        return seg[1][-1 if end and not seg[2] else 0]  # a closed one ends where it starts
    return seg[2 if end else 1]


def _moved_end(seg, at, end: bool):
    """`seg` with its end (or start) moved to `at`."""
    if seg[0] == "spline":
        pts = list(seg[1])
        pts[-1 if end else 0] = at
        return ("spline", tuple(pts), seg[2])
    return F._moved(seg, end=at) if end else F._moved(seg, start=at)


def _whole(c, r, ccw: bool, at=(1.0, 0.0)) -> tuple:
    """The whole circle, from its point toward `at` (from its centre) round to it."""
    d = r * np.asarray(at, float) / math.hypot(*at)
    a, b, cc = biarc._pt(c + d), biarc._pt(c - d), biarc._pt(c)
    return (("arc", a, b, cc, ccw), ("arc", b, a, cc, ccw))


def _sweep(run, c) -> float:
    """The angle (radians, counter-clockwise positive) a run of segments on a circle about `c` goes round it: its
    samples', summed step by step (a run's middle point alone misreads a run over half a turn)."""
    q = np.vstack([F.segment_points(s, 0.1) for s in run]) - np.asarray(c, float)
    a = np.unwrap(np.arctan2(q[:, 1], q[:, 0]))
    return float(a[-1] - a[0])


def _snap_loop(loop: GrownLoop, circles) -> GrownLoop:
    """`loop` with each run of segments on one of `circles` (`(centre, radius)`) drawn as its arc, the neighbours' ends
    moved onto it. A run that goes no way round (a stub across the circle's line) is no arc: its neighbours meet
    where it stood."""
    segs = list(loop.segments)
    n = len(segs)
    for c, r in circles:
        on = [_on_circle(s, c, r) for s in segs]
        if not any(on):
            continue
        if all(on):
            sweep = 0.0
            for s in segs:   # which way round: the signed area's sign
                q = F.segment_points(s, 0.5)
                sweep += float(np.sum((q[:-1, 0] - c[0]) * (q[1:, 1] - c[1]) - (q[1:, 0] - c[0]) * (q[:-1, 1] - c[1])))
            return GrownLoop(_whole(c, r, sweep > 0))
        start = next(k for k in range(n) if on[k] and not on[k - 1])
        order = [(start + k) % n for k in range(n)]
        out, k = [], 0
        while k < n:
            i = order[k]
            if not on[i]:
                out.append(segs[i])
                k += 1
                continue
            j = k
            while j < n and on[order[j]]:
                j += 1
            run = [segs[order[m]] for m in range(k, j)]
            p0, p1 = _onto(_end_of(run[0], False), c, r), _onto(_end_of(run[-1], True), c, r)
            sweep = _sweep(run, c)
            if abs(sweep) > math.pi and math.dist(p0, p1) < F.TOL:
                out += _whole(c, r, sweep > 0, np.subtract(p0, c))
            else:
                out.append(("arc", p0, p1 if abs(sweep) * r >= F.TOL else p0, biarc._pt(c), sweep > 0))
            k = j
        # the neighbours' ends onto the arcs
        m = len(out)
        for idx in range(m):
            s = out[idx]
            if s[0] == "arc" and math.dist(s[3], biarc._pt(c)) < 1e-12 and abs(math.dist(s[1], s[3]) - r) < 1e-9:
                prev, nxt = out[idx - 1], out[(idx + 1) % m]
                out[idx - 1] = _moved_end(prev, s[1], True)
                out[(idx + 1) % m] = _moved_end(nxt, s[2], False)
        segs = [s for s in out if s[0] != "arc" or s[1] != s[2]]
        n = len(segs)
    return GrownLoop(tuple(segs))


def exact_holes(region: Region, brief: Brief2D) -> Region:
    """`region` with every declared hole's bore and ring drawn as exact circles (see the module)."""
    if not brief.holes:
        return region
    circles = []
    for c, rb, ro in brief.holes:
        cc = np.asarray(c, float)
        circles += [(cc, float(rb)), (cc, float(ro))]
    return Region(tuple(_snap_loop(x, circles) for x in region.outer),
                  tuple(_snap_loop(x, circles) for x in region.holes))


# --- slender openings ----------------------------------------------------------------------------------------------


def fill_slender(x, layout: Layout, brief: Brief2D, allowed):
    """`x` with each slender opening off its members' lines filled (see the module)."""
    fills = []
    avoid = unary_union([F._poly(a) for a in brief.avoid]) if brief.avoid else None
    for p in F._polys(x):
        for ring in p.interiors:
            hole = Polygon(ring)
            if avoid is not None and hole.intersection(avoid).area > 1e-6:
                continue   # an avoid's (a bore's, a stated hole's): not generated
            if hole.area < 1e-9:
                continue
            width = 2 * F._inradius(hole)
            if width <= 0 or hole.area / width <= SLENDER * width:
                continue
            axis = _long_axis(hole)
            near = [m for m in layout.members if math.dist(m.a, m.b) > 1e-9
                    and LineString([m.a, m.b]).distance(hole) <= m.width + width]
            along = any(F._turn(axis, np.subtract(m.b, m.a) / math.dist(m.a, m.b)) <= ALONG_DEG
                        or F._turn(axis, np.subtract(m.a, m.b) / math.dist(m.a, m.b)) <= ALONG_DEG for m in near)
            if not along:
                fills.append(hole.buffer(F._HAIR, join_style="mitre").intersection(allowed))
    return unary_union([x, *fills]) if fills else x


def _long_axis(poly) -> np.ndarray:
    q = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    a, b = q[1] - q[0], q[2] - q[1]
    d = a if np.hypot(*a) >= np.hypot(*b) else b
    return d / max(float(np.hypot(*d)), 1e-300)
