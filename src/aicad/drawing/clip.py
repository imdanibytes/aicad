"""Details (M9 spec §3): a view's primitives clipped to a circle, for a detail view drawn at its own scale. Lines are
clipped exactly (the chord of the circle), arcs by angle (where the two circles cross), polylines segment by segment
(the pieces that join stay one polyline), hatches loop by loop against the circle as a 720-gon inscribed in it
(Sutherland-Hodgman: the circle is convex, and clipping each loop keeps the even-odd fill, since the intersection
with the circle distributes over it); a text or symbol is kept when its point is inside. Pure."""
import math

from aicad.drawing.model import Arc, Hatch, Poly, Seg, View2D, moved

EPS = 1e-9
SIDES = 720  # the hatch clip's polygon


def _seg_span(a, b, c, r) -> tuple | None:
    """The parameters `(t0, t1)` in [0, 1] of `a`→`b` inside the circle, None when no piece of length is."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    fx, fy = a[0] - c[0], a[1] - c[1]
    qa = dx * dx + dy * dy
    if qa < EPS * EPS:
        return None
    qb = 2 * (fx * dx + fy * dy)
    qc = fx * fx + fy * fy - r * r
    disc = qb * qb - 4 * qa * qc
    if disc <= 0:
        return None
    s = math.sqrt(disc)
    t0, t1 = max(0.0, (-qb - s) / (2 * qa)), min(1.0, (-qb + s) / (2 * qa))
    return (t0, t1) if (t1 - t0) * math.sqrt(qa) > EPS else None


def _at(a, b, t) -> tuple:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _clip_seg(p: Seg, c, r) -> list:
    got = _seg_span(p.a, p.b, c, r)
    return [] if got is None else [Seg(_at(p.a, p.b, got[0]), _at(p.a, p.b, got[1]), p.kind)]


def _clip_poly(p: Poly, c, r) -> list:
    runs, run = [], []
    for a, b in zip(p.points, p.points[1:]):
        got = _seg_span(a, b, c, r)
        if got is None:
            if len(run) > 1:
                runs.append(run)
            run = []
            continue
        q0, q1 = _at(a, b, got[0]), _at(a, b, got[1])
        if run and math.dist(run[-1], q0) < EPS:
            run.append(q1)
        else:
            if len(run) > 1:
                runs.append(run)
            run = [q0, q1]
    if len(run) > 1:
        runs.append(run)
    return [Poly(tuple(run), p.kind) for run in runs]


def _clip_arc(p: Arc, c, r) -> list:
    dx, dy = c[0] - p.c[0], c[1] - p.c[1]
    d = math.hypot(dx, dy)
    if d + p.r <= r + EPS:  # the whole circle of the arc is inside
        return [p]
    if d >= p.r + r or d <= p.r - r or d < EPS:  # apart, or the clip circle inside the arc's
        return []
    phi = math.degrees(math.atan2(dy, dx))
    half = math.degrees(math.acos(max(-1.0, min(1.0, (p.r * p.r + d * d - r * r) / (2 * p.r * d)))))
    w0, w1 = phi - half, phi + half  # the arc's circle is inside the clip circle over this window
    if p.full:
        return [Arc(p.c, p.r, w0, w1, p.kind)]
    out = []
    for shift in (-720.0, -360.0, 0.0, 360.0, 720.0):
        lo, hi = max(p.a0, w0 + shift), min(p.a1, w1 + shift)
        if (hi - lo) * math.pi / 180 * p.r > EPS:
            out.append(Arc(p.c, p.r, lo, hi, p.kind))
    return out


def _clip_loop(loop, ring) -> tuple:
    """Sutherland-Hodgman of `loop` against the convex counter-clockwise polygon `ring`."""
    pts = list(loop)
    if pts and pts[0] == pts[-1]:
        pts = pts[:-1]
    for e0, e1 in zip(ring, ring[1:] + ring[:1]):
        if not pts:
            break
        ex, ey = e1[0] - e0[0], e1[1] - e0[1]
        sides = [ex * (q[1] - e0[1]) - ey * (q[0] - e0[0]) for q in pts]
        out = []
        for i, q in enumerate(pts):
            prev = pts[i - 1]
            sq, sp = sides[i], sides[i - 1]
            if sq >= 0:
                if sp < 0:
                    out.append(_at(prev, q, sp / (sp - sq)))
                out.append(q)
            elif sp >= 0:
                out.append(_at(prev, q, sp / (sp - sq)))
        pts = out
    return tuple(pts + pts[:1]) if len(pts) >= 3 else ()


def _clip_hatch(p: Hatch, c, r) -> list:
    ring = [(c[0] + r * math.cos(2 * math.pi * k / SIDES), c[1] + r * math.sin(2 * math.pi * k / SIDES))
            for k in range(SIDES)]
    loops = tuple(got for got in (_clip_loop(loop, ring) for loop in p.loops) if got)
    return [Hatch(loops, p.angle, p.pitch)] if loops else []


def clip(prims, centre, radius: float) -> list:
    """`prims` clipped to the circle about `centre` of `radius` (the module docstring's rules)."""
    out = []
    for p in prims:
        if isinstance(p, Seg):
            out += _clip_seg(p, centre, radius)
        elif isinstance(p, Poly):
            out += _clip_poly(p, centre, radius)
        elif isinstance(p, Arc):
            out += _clip_arc(p, centre, radius)
        elif isinstance(p, Hatch):
            out += _clip_hatch(p, centre, radius)
        elif math.dist(p.at, centre) <= radius:
            out.append(p)
    return out


def detail(view: View2D, centre, radius: float, label: str, scale_text: str) -> View2D:
    """The detail of `view` about `centre` (its 2D coordinates) of `radius`: its primitives clipped, moved so the
    centre is the detail's (0, 0), in model mm (the sheet draws it at the detail's own scale), named `label` and
    labelled `<label> (<scale_text>)`."""
    prims = [moved(p, -centre[0], -centre[1]) for p in clip(view.prims, centre, radius)]
    return View2D.of(label, prims, f"{label} ({scale_text})", view.approximate)
