"""`grown_ok` (grown bodies spec §6, plan T5): a `Grow`'s drawn body read back as a frame and held to its brief.

Each laid-out member's section is read from the drawn region, not from the layout: its width is the least chord of
the region square to the member's line, over `SAMPLES` points along its middle (`MIDDLE`, clear of the joins, where
fillets widen it), times the thickness. The frame (`aicad.structure.frame`): a Timoshenko beam per member at the
material's modulus, rigid joints where members meet, each keep a rigid body (its nodes held to one by arms), the
supports held as the brief holds them (in the plane; out of it every node is held, a planar body's frame), each case's
loads at their nodes. Each member's axial stress against the allowable over the margin (tension's or compression's
by its sign) gives its margin, allowable over stress; the check passes when every case's least margin is at least the
brief's. A form or an edit that thins a member below what its force needs fails, naming it. Bending is not read: the
layout is a truss, and its joints' moments are the form's fillets' concern. `read` is plain geometry and the
frame (shapely, numpy); the measurer solves the `Grow` through the kernel."""
import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import LineString, Point, Polygon

from aicad.core.grow_types import Brief2D, GrowRules, Layout, Region
from aicad.kernel.feature_apply import local_frame
from aicad.kernel.grow.apply import Grow, Grown, grown, grown_how, volumes
from aicad.kernel.grow.form import region_polygon
from aicad.kernel.measure import _result
from aicad.process import material_of
from aicad.profile import active_profile
from aicad.structure.frame import Beam, BeamFrame, Tie, Unsolved, solve

SAMPLES = 9          # chords read along each member's middle
MIDDLE = (0.25, 0.75)  # the stretch of a member read, as fractions of its length (clear of the joins)
AT_NODE = 1e-6       # mm: two members' ends this near are one node
IN_KEEP = 0.05       # mm: a node this near a keep's region is held by it
NU = 0.3             # the shear modulus as E / (2 (1 + NU)): a metal's (the shear terms barely matter here)


@dataclass(frozen=True)
class MemberReading:
    """One member read back: its `index` in the layout, ends `a`, `b`, measured `width` (mm), each case's axial
    `forces` (N, tension +) and `margins` (allowable over stress; inf when it carries nothing)."""

    index: int
    a: tuple
    b: tuple
    width: float
    forces: tuple
    margins: tuple


@dataclass(frozen=True)
class GrownReading:
    """The body read back: each member's reading, each case's least margin and the member it falls on (None: no
    member carries anything), and why a case could not be read (None: it was)."""

    members: tuple
    least: tuple
    worst: tuple
    unread: tuple


def chord(poly, a, b, s: float) -> float:
    """The region's chord square to the line a→b at fraction `s` along it: the length of the piece of that square line
    inside `poly` holding the point (0 when the point lies outside it)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    p = a + s * (b - a)
    n = np.array([-d[1], d[0]])
    reach = 2 * max(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1]) + 1
    cut = LineString([tuple(p - reach * n), tuple(p + reach * n)]).intersection(poly)
    here = Point(tuple(p))
    pieces = getattr(cut, "geoms", [cut])
    return max((g.length for g in pieces if g.length > 0 and g.distance(here) < 1e-6), default=0.0)


def width_of(poly, a, b) -> float:
    """A member's measured width: its least chord over `SAMPLES` points along `MIDDLE`."""
    return min(chord(poly, a, b, s) for s in np.linspace(*MIDDLE, SAMPLES))


def read(layout: Layout, region: Region, brief: Brief2D, rules: GrowRules) -> GrownReading:
    """The drawn region read back as a frame and each case solved (see the module)."""
    poly = region_polygon(region, 0.05)
    t = brief.thickness
    e = rules.modulus
    g = e / (2 * (1 + NU))
    frame = BeamFrame()
    nodes: list = []

    def node(p) -> int:
        for i, q in enumerate(nodes):
            if math.dist(p, q) <= AT_NODE:
                return i
        nodes.append(tuple(map(float, p)))
        return frame.node((p[0], p[1], 0.0))

    widths = []
    for m in layout.members:
        w = width_of(poly, m.a, m.b)
        widths.append(w)
        i, j = node(m.a), node(m.b)
        area, wz = w * t, max(w, 1e-9)
        frame.beams.append(Beam(i, j, e, g, area, wz * t ** 3 / 12, t * wz ** 3 / 12, _torsion(wz, t), area * 5 / 6,
                                area * 5 / 6, (0.0, 0.0, 1.0), tag=len(widths) - 1))
    load_points = [p for case in brief.cases for p, _ in case]
    for p, _ in brief.supports:
        node(p)
    for p in load_points:
        node(p)
    keeps = [Polygon(k).buffer(0).buffer(IN_KEEP) for k in brief.keep]
    for keep in keeps:
        held = [i for i, q in enumerate(nodes) if keep.contains(Point(q))]
        if len(held) > 1:
            c = keep.centroid
            master = frame.node((c.x, c.y, 0.0))
            nodes.append((c.x, c.y))
            for i in held:
                frame.ties.append(Tie(master, i, arm=True))
    fixed = {i: [2, 3, 4] for i in range(len(nodes))}
    for p, fixes in brief.supports:
        i = node(p)
        fixed[i] = sorted(set(fixed[i]) | {0 if "u" in fixes else 2, 1 if "v" in fixes else 2})
    fixed = {i: tuple(sorted(set(d))) for i, d in fixed.items()}
    forces = [[] for _ in layout.members]
    least, worst, unread = [], [], []
    for case in brief.cases:
        loads = {}
        for p, f in case:
            i = node(p)
            loads[i] = loads.get(i, np.zeros(6)) + np.array([f[0], f[1], 0.0, 0.0, 0.0, 0.0])
        try:
            sol = solve(frame, fixed, loads)
        except Unsolved:
            unread.append("the frame read from the region moves freely under this case's loads (a mechanism)")
            for k in range(len(layout.members)):
                forces[k].append(math.nan)
            least.append(0.0)
            worst.append(None)
            continue
        unread.append(None)
        for k, ends in enumerate(sol.beam_ends):
            forces[k].append(float(-ends[0]))
    readings = []
    for k, m in enumerate(layout.members):
        margins = tuple(_margin(f, widths[k], t, rules, brief.margin) for f in forces[k])
        readings.append(MemberReading(k, tuple(m.a), tuple(m.b), widths[k], tuple(forces[k]), margins))
    for c in range(len(brief.cases)):
        if unread[c] is not None:
            continue
        found = [(r.margins[c], r.index) for r in readings if math.isfinite(r.margins[c])]
        if found:
            low = min(found)
            least.append(low[0])
            worst.append(low[1])
        else:
            least.append(math.inf)
            worst.append(None)
    return GrownReading(tuple(readings), tuple(least), tuple(worst), tuple(unread))


def _torsion(w: float, t: float) -> float:
    """A w x t rectangle's torsion constant (Roark's, the thin-side series' first terms)."""
    a, b = max(w, t), min(w, t)
    return a * b ** 3 * (1 / 3 - 0.21 * b / a * (1 - b ** 4 / (12 * a ** 4)))


def _margin(force: float, width: float, t: float, rules: GrowRules, margin: float) -> float:
    """Allowable over stress for an axial `force` (N, tension +) on a `width` x `t` section; nan unread, inf
    unloaded, 0 for no section."""
    if math.isnan(force):
        return math.nan
    if abs(force) < 1e-9:
        return math.inf
    if width <= 0:
        return 0.0
    stress = abs(force) / (width * t)
    return (rules.tension if force > 0 else rules.compression) / stress


def run_grown_ok(node, decl, call):
    """`GrownOk`'s measurer (`aicad.checks.Measured`): the `Grow` solved as built (`kernel.grow.apply.grown`, from
    its cache), read back (`read`), and judged against its margin."""
    feature = decl.grow
    g = built_grown(node, feature, call.profile)
    reading = read(g.layout, g.region, g.brief, g.rules)
    body, envelope = volumes(g)
    density = density_of(node, call.profile)
    mass = (f"mass {body * density / 1000:.4g}g against the envelope's {envelope * density / 1000:.4g}g"
            if density else f"volume {body:.0f}mm3 against the envelope's {envelope:.0f}mm3")
    need = g.brief.margin
    cases = []
    failed = []
    for c, (low, worst, why) in enumerate(zip(reading.least, reading.worst, reading.unread)):
        name = f"case {c + 1}" if len(reading.least) > 1 else "its load"
        if why is not None:
            failed.append(f"{name}: {why}")
            continue
        if worst is None:
            cases.append(f"{name}: no member loaded")
            continue
        r = reading.members[worst]
        what = (f"member {worst} ({_pt(r.a)} to {_pt(r.b)}, {r.width:.2f}mm wide, "
                f"{'tension' if r.forces[c] > 0 else 'compression'} {abs(r.forces[c]):.0f}N)")
        cases.append(f"{name}: least margin {low:.2f} at {what}")
        if low < need:
            failed.append(f"{name}: {what} is at a margin of {low:.2f}, under {need:g}: it needs "
                          f"{r.width * need / low:.2f}mm")
    least = min((x for x in reading.least), default=math.inf)
    shown = round(least, 3) if math.isfinite(least) else "unloaded"
    if failed:
        message = "; ".join(failed) + f" ({mass})"
        return _result(node, decl, "fail", message, measured=shown, expected=f">= {need:g}")
    return _result(node, decl, "pass", "; ".join(cases) + f"; {mass}", measured=shown, expected=f">= {need:g}")


def _pt(p) -> str:
    return f"({p[0]:.1f}, {p[1]:.1f})"


def built_grown(node, feature: Grow, profile) -> Grown:
    """The feature solved as its built part `node` (an evaluated part) placed it."""
    return grown(feature, lambda ref: local_frame(node.local_body, node.datums, ref, feature, node.roles), profile)


def density_of(node, profile) -> float | None:
    """The part's density (g/cm3), None when its material gives none."""
    found = material_of(node.part, profile, strict=False).density
    return found.value if found is not None else None


def how_of(node, feature) -> dict | None:
    """Inspect's `grown` for a feature of the built part `node`: `grown_how` of a `Grow`, else None."""
    if not isinstance(feature, Grow):
        return None
    profile = active_profile()
    return grown_how(built_grown(node, feature, profile), density_of(node, profile))
