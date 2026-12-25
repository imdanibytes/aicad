"""Flanged sections (grown bodies spec §5d): a grown body drawn as a thin web with thick rims along its edges, an I or
channel in section, for parts that bend. Pure numerics (numpy, shapely): never imports OCP.

Units: mm, N, MPa, as the brief's.

**The section** (`pockets`). A flanged body is its grown outline at the full `thickness` less a pocket in each face
down to a web `web` thick, centred: the pockets are the region shrunk by the rim's width `rim` and `FIT` (so a rim `rim` wide
runs along every edge of the outline, its bores and openings included: a load's or a support's patch lies on a rim),
less every keep grown by twice the process's outside radius (a keep and a stated hole's ring stay solid at the full
thickness), its inside corners rounded to the outside radius (a closing: it fills the slight kinks where the outline's
pieces meet, eating into the rim by under a tenth of a millimetre there), opened by `CORNER` x the
process's inside radius (each pocket's corners rounded to it, a neck narrower than twice it filled), and each piece under
`LEAST_POCKET` x that radius's circle dropped (not worth a pocket; a piece and its images under the brief's
symmetry kept or dropped together). The same outline and figures give the same pockets,
moved, turned or mirrored with it.

**The analysis** (`solve`). Plane stress of the section with each element at its own thickness
(`plane_fe.solve(web=)`): the pockets' elements the web's, the rims' and keeps' the full thickness, the pockets'
outlines lines of the mesh, the mesh at least `RIM_ELEMENTS` elements across a rim. In the beam limit this is exactly
an I section's bending (plane sections stay plane, each fibre stressed by its own strain): the rims carry the bending
stress at their edges, the web the shear. A rim is so read as a curved beam bonded along the web's edge (spec §5d),
its stress at the free edge (`plane_fe`'s edge read, now the rim's outer fibre).

**The reading** (`read`):

- **the web's margin**: the allowable over the stress at each web element's centroid (`plane_fe`'s criterion for the
  stress off a free edge: von Mises, or each principal stress over its own allowable for a brittle material);
- **web buckling**: each pocket a plate simply supported round its rims, its span `a` the diameter of the largest
  circle inside it, compression `K_COMPRESSION` and shear `K_SHEAR` (Timoshenko and Gere, Theory of Elastic
  Stability, 1961, §9.2 and §9.7: a long simply supported plate, 4.0 and 5.35), sigma_cr = k pi^2 E / (12 (1 - nu^2))
  (t_w / a)^2; the pocket's mean compressive principal stress and mean largest shear, area weighted, combined by the
  plate interaction R_c + R_s^2 = 1 (Bleich 1952, the same §), its load factor the margin;
- **rim buckling**: each run of a rim in compression along a free edge, the lesser of its lateral (Euler) buckling as
  a pin-ended column the run's length long, bending out of the plane (the strut it edges buckling whole: its section
  across at the run's peak, web and rims, `strut_gyration2`: pi^2 E (I / A) / L^2, the web's area carried with its
  smaller second moment) and its outstands' local buckling (each half of the rim
  outside the web an outstand (thickness - web) / 2 long and `rim` thick, k = `K_OUTSTAND` 0.425, one edge free),
  over the run's largest compression.

**The sizer** (`size`). The web's thickness from `WEB_STEPS` and the rim's width from `RIM_STEPS` (each x the
process's least member, the web never under it, its pockets at least the inside radius deep), every pair tried in
order of the body's volume, least first: the first whose rims' and web's margins and both bucklings meet the brief's
margin, and whose rims' free edges concentrate stress no more than the process allows, is the section. None meeting
it: the section stays flat (`None`)."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, Flanged, GrowError
from aicad.kits.grown.kernel import plane_fe
from aicad.kits.grown.kernel.layout import brief_symmetry

WEB_STEPS = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0)              # x min_member: the web thicknesses the sizer tries
RIM_STEPS = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)    # x min_member: the rim widths it tries
LEAST_POCKET = 4.0      # a pocket's area at least this x the inside radius's circle (pi r^2), else it is filled
RIM_ELEMENTS = 2.0      # the mesh at least this many elements across a rim
K_COMPRESSION = 4.0     # a simply supported plate's buckling coefficient in compression (long: Timoshenko §9.2)
K_SHEAR = 5.35          # and in shear (long: §9.7)
K_OUTSTAND = 0.425      # a rim's outstand, one edge free (Timoshenko §9.4)
NU = plane_fe.NU
QUAD = 64               # polygon segments per quarter circle in the pockets' offsets (`form.QUAD`: arcs fit exact)
NEAR_LEAST = 0.01       # a piece this near `LEAST_POCKET`'s area (relative) is kept with its symmetric images
LEAD = 1.0              # mm: a pocket's tool starts this far outside its face (`grow.apply`), drafted from there
CORNER = 1.25           # x the inside radius: each pocket's corners in plan, so its floor's fillet (the inside radius)
#                         fits inside them under the draft
FIT = 0.01              # mm: each pocket drawn this much further in than its rim, so a rim stays at least its width
                        # once both are fitted to lines and arcs (`form._exact` left 4mm rims at 3.997mm, a
                        # cast-thin-wall at the [cast] min_wall they were sized to)


@dataclass(frozen=True)
class FlangeReading:
    """A flanged section read: its rims' least `margin` (the free edges' solved stress) and where (`at`), the web's
    `web_margin` and where (`web_at`), `web_buckling` (the least load factor of any pocket's plate buckling) and
    `rim_buckling` (of any rim's lateral or local buckling), `volume` (mm^3: the outline at full thickness less the
    pockets' depth) and `flat_volume` (the outline at full thickness); `unread` why it could not be solved (None where
    it was). Margins are inf where nothing loads them."""

    margin: float
    at: tuple | None
    web_margin: float
    web_at: tuple | None
    web_buckling: float
    rim_buckling: float
    volume: float
    flat_volume: float
    unread: str | None = None

    def least(self) -> float:
        """The least of its margins."""
        return min(self.margin, self.web_margin, self.web_buckling, self.rim_buckling)


def radius(rules: GrowRules, brief: Brief2D | None = None, flanged: Flanged | None = None) -> float:
    """The pockets' corner radius in plan at their faces: `CORNER` x the process's inside radius, and what the draft
    takes off it by the floor (each pocket narrows by its depth, and the tool's `LEAD` above the face, times the
    taper's tangent: given the `brief` and `flanged`), so the floor's corners stay wider than its fillet (the inside
    radius); at least half the process's least gap (a pocket narrower than the narrowest opening it makes is
    filled)."""
    drafted = 0.0
    if brief is not None and flanged is not None:
        drafted = (depth(brief, flanged) + LEAD) * math.tan(math.radians(rules.taper_deg))
    return max(CORNER * rules.inside_r + drafted, 0.5 * rules.min_gap, 0.5)


def inside_round(rules: GrowRules) -> float:
    """The least radius of a pocket's inside corners in plan (a rim's outside corner round it): the process's outside
    radius, at least 0.5mm (a crease there failed the floor's fillet)."""
    return max(rules.outside_r, 0.5)


def _clean(geom):
    """`geom` with collinear vertices and sub-nanometre crumbs dropped (`simplify(1e-7)`), or `geom` if invalid."""
    if geom.is_empty:
        return geom
    q = geom.simplify(1e-7, preserve_topology=True)
    return q if not q.is_empty and q.is_valid else geom


def pockets(region, brief: Brief2D, rules: GrowRules, flanged: Flanged):
    """The web's area of `region` (a shapely Polygon) as a flanged section `flanged` (see the module): a shapely
    geometry, empty where no pocket is worth making."""
    r = radius(rules, brief, flanged)
    c = inside_round(rules)
    # opened by r (convex corners at least r), then closed by c (inside corners at least c: a kink where the
    # outline's pieces meet filled, which a floor's fillet could not roll round, OCCT-783)
    inner = region.buffer(-(flanged.rim + FIT), quad_segs=QUAD)
    if brief.keep:
        kept = unary_union([Polygon(k).buffer(0) for k in brief.keep])
        inner = inner.difference(kept.buffer(2 * c, quad_segs=QUAD))
    if inner.is_empty:
        return inner
    eroded = _clean(_clean(inner).buffer(-r, quad_segs=QUAD))
    opened = eroded.buffer(r, quad_segs=QUAD)
    # each piece closed on its own: closed together, two pieces the opening parted at a neck would be joined again
    pieces = [q for p in plane_fe._sorted_polys(opened)
              for q in plane_fe._sorted_polys(_clean(_clean(p).buffer(c, quad_segs=QUAD)).buffer(-c, quad_segs=QUAD))]
    pieces = [_clean(p) for p in pieces]
    least = LEAST_POCKET * math.pi * r * r
    keep = [p.area >= least for p in pieces]
    if any(abs(p.area / least - 1) < NEAR_LEAST for p in pieces):
        keep = _kept_with_images(pieces, keep, brief, rules)
    parts = [p for p, k in zip(pieces, keep) if k]
    return unary_union(parts) if parts else Polygon()


def _kept_with_images(pieces: list, keep: list, brief: Brief2D, rules: GrowRules) -> list:
    """`keep` with each piece kept whose image under the brief's symmetry (`layout.brief_symmetry`) is a kept piece:
    a pocket and its mirror image are kept or dropped together, though their polygons' areas differ by the arcs'
    chords (the cap's 26mm end caps: two pockets 0.06% apart either side of `LEAST_POCKET`)."""
    if not brief.space:
        return keep   # no space, no symmetry to read
    maps = [m for m in brief_symmetry(brief, rules).maps if m.mirror or abs(m.angle) >= 1e-12]
    keep = list(keep)
    for i, p in enumerate(pieces):
        if keep[i]:
            continue
        for m in maps:
            image = m.geometry(p)
            if any(keep[j] and q.intersection(image).area > 0.5 * p.area for j, q in enumerate(pieces)):
                keep[i] = True
                break
    return keep


def far_face(region, brief: Brief2D, rules: GrowRules):
    """The section at the body's far face, the thinnest under a taper: `region` (the near face, a shapely Polygon)
    eroded by `thickness · tan(taper)` (mitred, as `draft` offsets it), its keeps put back (their faces machined
    square)."""
    d = brief.thickness * math.tan(math.radians(rules.taper_deg))
    if d <= 0:
        return region
    far = region.buffer(-d, join_style="mitre", mitre_limit=1e3)
    keeps = [Polygon(k).buffer(0).intersection(region) for k in brief.keep]
    return unary_union([far, *keeps]).buffer(0)


def depth(brief: Brief2D, flanged: Flanged) -> float:
    """Each pocket's depth from its face: half of the thickness less the web."""
    return (brief.thickness - flanged.web) / 2


def volume(region, pocket, brief: Brief2D, flanged: Flanged) -> float:
    """The flanged body's volume: the outline at full thickness less the pockets down to the web."""
    return region.area * brief.thickness - pocket.area * (brief.thickness - flanged.web)


def mesh_h(region, flanged: Flanged | None) -> float:
    """The edge mesh size for the section: `plane_fe`'s default, and at most a rim's width over `RIM_ELEMENTS`."""
    h = plane_fe.default_h(region)
    return min(h, flanged.rim / RIM_ELEMENTS) if flanged is not None else h


def solve(region, brief: Brief2D, rules: GrowRules, flanged: Flanged | None, *, h: float | None = None,
          h_max: float | None = None, pocket=None) -> plane_fe.PlaneSolution:
    """`region` solved in plane stress as the flanged section `flanged` (its `pockets` unless `pocket` is given), or
    flat where `flanged` is None or leaves no pocket."""
    region = plane_fe.as_region(region)
    if flanged is None:
        return plane_fe.solve(region, brief, rules, h=h, h_max=h_max)
    pocket = pockets(region, brief, rules, flanged) if pocket is None else pocket
    h = mesh_h(region, flanged) if h is None else h
    web = (pocket, flanged.web) if not pocket.is_empty else None
    return plane_fe.solve(region, brief, rules, h=h, h_max=h_max, web=web)


def read(region, brief: Brief2D, rules: GrowRules, flanged: Flanged, sol=None, pocket=None) -> FlangeReading:
    """The flanged section `region` read (see the module): its rims', its web's and their buckling margins and its
    volume; `sol` its solve where already made, `pocket` its pockets where given (else `pockets`)."""
    region = plane_fe.as_region(region)
    pocket = pockets(region, brief, rules, flanged) if pocket is None else pocket
    vol, flat = volume(region, pocket, brief, flanged), region.area * brief.thickness
    try:
        sol = solve(region, brief, rules, flanged, pocket=pocket) if sol is None else sol
    except GrowError as err:
        return FlangeReading(0.0, None, 0.0, None, 0.0, 0.0, vol, flat, str(err))
    peak, at = 0.0, None
    for e in sol.edges:
        if e.free.any():
            util = e.utilisation.max(axis=0)
            k = int(np.argmax(np.where(e.free, util, -1.0)))
            if util[k] > peak:
                peak, at = float(util[k]), tuple(map(float, e.points[k]))
    margin = 1.0 / peak if peak > 0 else math.inf
    web_margin, web_at = _web_margin(sol, rules)
    return FlangeReading(margin, at, web_margin, web_at, _web_buckling(sol, pocket, rules, flanged),
                         _rim_buckling(sol, region, pocket, brief, rules, flanged), vol, flat)


def _centroid_stress(sol, case) -> np.ndarray:
    """Each element's stress at its centroid (the mean of its corners': the strain is linear)."""
    return case.element_stress[:, :3].mean(axis=1)


def _utilisation(s: np.ndarray, rules: GrowRules) -> np.ndarray:
    """`plane_fe`'s criterion for a stress off a free edge: von Mises over the tension allowable where the two are
    equal, else each principal stress over its own allowable."""
    if math.isclose(rules.tension, rules.compression) and rules.across is None:
        return plane_fe.von_mises(s) / rules.tension
    pr = plane_fe.principal(s)
    return np.maximum(np.maximum(pr[:, 0], 0) / rules.tension, np.maximum(-pr[:, 1], 0) / rules.compression)


def _web_margin(sol, rules: GrowRules) -> tuple:
    if sol.web is None or not sol.web.any():
        return math.inf, None
    cen = sol.mesh.nodes[sol.mesh.elements[:, :3]].mean(axis=1)
    peak, at = 0.0, None
    for case in sol.cases:
        u = np.where(sol.web, _utilisation(_centroid_stress(sol, case), rules), 0.0)
        k = int(np.argmax(u))
        if u[k] > peak:
            peak, at = float(u[k]), tuple(map(float, cen[k]))
    return (1.0 / peak if peak > 0 else math.inf), at


def _modulus(rules: GrowRules) -> float:
    """The least modulus in the plane (an orthotropic material's across its strong direction)."""
    return min(float(rules.at(a)[2]) for a in (0.0, 90.0)) if rules.along is not None else float(rules.modulus)


def _areas(sol) -> np.ndarray:
    X = sol.mesh.nodes[sol.mesh.elements[:, :3]]
    return 0.5 * np.abs((X[:, 1, 0] - X[:, 0, 0]) * (X[:, 2, 1] - X[:, 0, 1])
                        - (X[:, 1, 1] - X[:, 0, 1]) * (X[:, 2, 0] - X[:, 0, 0]))


def plate_factor(sigma_c: float, tau: float, sigma_cr: float, tau_cr: float) -> float:
    """The load factor at which a plate under compression `sigma_c` and shear `tau` buckles by the interaction
    lambda sigma_c / sigma_cr + (lambda tau / tau_cr)^2 = 1 (inf where neither loads it)."""
    a = max(sigma_c, 0.0) / sigma_cr
    b = (tau / tau_cr) ** 2
    if b <= 1e-300:
        return 1.0 / a if a > 0 else math.inf
    return (-a + math.sqrt(a * a + 4 * b)) / (2 * b)


def _web_buckling(sol, pocket, rules: GrowRules, flanged: Flanged) -> float:
    if sol.web is None or not sol.web.any() or pocket.is_empty:
        return math.inf
    E = _modulus(rules)
    cen = sol.mesh.nodes[sol.mesh.elements[:, :3]].mean(axis=1)
    area = _areas(sol)
    worst = math.inf
    for piece in shapely.get_parts(pocket):
        inside = sol.web & shapely.contains_xy(piece, cen[:, 0], cen[:, 1])
        if not inside.any():
            continue
        a = 2 * shapely.maximum_inscribed_circle(piece, 0.01).length
        if a <= 0:
            continue
        plate = math.pi ** 2 * E / (12 * (1 - NU * NU)) * (flanged.web / a) ** 2
        w = area[inside] / area[inside].sum()
        for case in sol.cases:
            pr = plane_fe.principal(_centroid_stress(sol, case)[inside])
            sigma_c = float((np.maximum(-pr[:, 1], 0) * w).sum())
            tau = float((((pr[:, 0] - pr[:, 1]) / 2) * w).sum())
            worst = min(worst, plate_factor(sigma_c, tau, K_COMPRESSION * plate, K_SHEAR * plate))
    return worst


def rim_critical(length: float, gyration2: float, brief: Brief2D, rules: GrowRules, flanged: Flanged) -> float:
    """The compression (MPa) at which a rim run `length` long buckles: the lesser of its lateral buckling (Euler, out
    of the plane, pin-ended: the strut the rim edges buckling whole, web and rims, `gyration2` its section's I / A out
    of the plane, `strut_gyration2`) and its outstands' local buckling (see the module)."""
    E = _modulus(rules)
    t = brief.thickness
    lateral = math.pi ** 2 * E * gyration2 / max(length, 1e-9) ** 2
    out = (t - flanged.web) / 2
    local = K_OUTSTAND * math.pi ** 2 * E / (12 * (1 - NU * NU)) * (flanged.rim / out) ** 2 if out > 0 else math.inf
    return min(lateral, local)


def strut_gyration2(region, pocket, at, inward, brief: Brief2D, flanged: Flanged) -> float:
    """The squared radius of gyration (mm^2: I / A, out of the plane) of the strut a rim edges, across it at the
    edge's point `at`: the section's chord from `at` along `inward` (the connected piece starting at the edge), each
    stretch of it in a pocket the web's thickness, the rest (the rims, at both edges where it has two) the full
    thickness, all centred through the thickness: (sum of b t^3 / 12) / (sum of b t). A rim alone (no web in the
    chord) is t^2 / 12; a flanged strut's web brings its area with less second moment, so less."""
    t, tw = brief.thickness, flanged.web
    p = np.asarray(at, float)
    d = np.asarray(inward, float) / max(float(np.hypot(*inward)), 1e-300)
    x0, y0, x1, y1 = region.bounds
    far = p + 2 * math.hypot(x1 - x0, y1 - y0) * d
    cut = shapely.LineString([tuple(p - 1e-6 * d), tuple(far)]).intersection(region)
    start = shapely.Point(p)
    pieces = [q for q in shapely.get_parts(cut) if isinstance(q, shapely.LineString) and q.length > 0]
    if not pieces:
        return t * t / 12
    piece = min(pieces, key=lambda q: q.distance(start))
    across = piece.length
    web = piece.intersection(pocket).length if pocket is not None and not pocket.is_empty else 0.0
    area = (across - web) * t + web * tw
    inertia = ((across - web) * t ** 3 + web * tw ** 3) / 12
    return inertia / area if area > 0 else t * t / 12


def _rim_buckling(sol, region, pocket, brief: Brief2D, rules: GrowRules, flanged: Flanged) -> float:
    worst = math.inf
    for e in sol.edges:
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.vstack([e.points, e.points[:1]]), axis=0).T))])
        total = s[-1]
        for sig in e.sigma:
            comp = e.free & (sig < 0)
            for run in cyclic_runs(comp):
                if len(run) < 2:
                    continue
                length = float((s[run[-1]] - s[run[0]]) % total) if total > 0 else 0.0
                length = max(length, float(s[1] - s[0]))
                k = run[int(np.argmin(sig[run]))]
                peak = float(-sig[k])
                if peak > 0:
                    r2 = strut_gyration2(region, pocket, e.points[k], _inward(region, e.points, k), brief, flanged)
                    worst = min(worst, rim_critical(length, r2, brief, rules, flanged) / peak)
    return worst


def _inward(region, points: np.ndarray, k: int) -> tuple:
    """The normal into `region` at a loop's `k`th point (from its neighbours' chord)."""
    n = len(points)
    tangent = points[(k + 1) % n] - points[(k - 1) % n]
    normal = np.array([-tangent[1], tangent[0]]) / max(float(np.hypot(*tangent)), 1e-300)
    step = 1e-3 * max(math.sqrt(region.area), 1.0)
    inside = shapely.contains_xy(region, *(points[k] + step * normal))
    return tuple(normal if inside else -normal)


def cyclic_runs(mask: np.ndarray) -> list:
    """The cyclic runs of True in `mask`, each a list of indices in order (all True: one run)."""
    n = len(mask)
    if not mask.any():
        return []
    if mask.all():
        return [list(range(n))]
    start = int(np.flatnonzero(~mask)[0])
    out, run = [], []
    for j in range(1, n + 1):
        i = (start + j) % n
        if mask[i]:
            run.append(i)
        elif run:
            out.append(run)
            run = []
    if run:
        out.append(run)
    return out


FLOOR_FILLET = 0.8  # a pocket floor's fillet at most this x the pocket's depth
FILLET_MAX = 1.1    # the floor fillet's largest try, x the inside radius (`kits.grown.kernel.apply.FILLET_STEPS`)


def candidates(brief: Brief2D, rules: GrowRules) -> list:
    """The (web, rim) pairs the sizer tries (see the module): the web at least the least member and its pockets deep
    enough for a floor fillet of the process's inside radius (`FLOOR_FILLET`: the fillet at most that x the depth),
    so every inside corner the pockets make meets the casting fillet."""
    t = brief.thickness
    out = []
    for w in WEB_STEPS:
        web = w * rules.min_member
        if (t - web) / 2 < max(FILLET_MAX * rules.inside_r / FLOOR_FILLET, 0.5):
            continue
        for b in RIM_STEPS:
            out.append(Flanged(web=round(web, 6), rim=round(b * rules.min_member, 6)))
    return out


def size(region, brief: Brief2D, rules: GrowRules, *, kt=None) -> tuple:
    """`(flanged, reading)`: the least-volume flanged section of `region` meeting the brief's margin (see the module),
    or `(None, None)` where none does or none leaves a pocket. `kt(sol) -> float`, given, is the worst concentration on
    the rims' free edges, held to the rules' `edge_kt` too."""
    region = plane_fe.as_region(region)
    tried = []
    for f in candidates(brief, rules):
        pocket = pockets(region, brief, rules, f)
        if pocket.is_empty:
            continue
        tried.append((volume(region, pocket, brief, f), f.web, f.rim, f, pocket))
    tried.sort(key=lambda x: x[:3])
    for _, _, _, f, pocket in tried:
        try:
            sol = solve(region, brief, rules, f, pocket=pocket)
        except GrowError:
            continue
        got = read(region, brief, rules, f, sol=sol)
        if got.least() >= brief.margin and (kt is None or kt(sol) <= rules.edge_kt):
            return f, got
    return None, None
