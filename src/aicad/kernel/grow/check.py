"""`grown_ok` (grown bodies spec §6, plan T5): a `Grow`'s built body read back as a frame and held to its brief.

Each laid-out member's section is read from the part's body as evaluated (every feature after the `Grow` included: a
hole through a member, a pocket, a fillet), not from the layout or the drawn region: the body sectioned by planes
parallel to the `Grow`'s at `LEVELS` depths through its thickness (`body_sections`), each section in the plane's
(u, v), the plane's frame the one the build read (`apply.recorded`). A member's width at a point of its line is the
mean over the depths of the section's chord square to the line there (so a drafted side's taper is counted), the chord
clipped to `BAND` times its sized width (and half the taper's allowance) each side of its line (so a neighbouring
member, a keep or the body beyond is not counted as its section; a hole through it leaves its two sides); its width is
the least over `SAMPLES` points along its middle (`MIDDLE`, clear of the joins, where fillets widen it); its area that
times the thickness. A member whose middle lies in a keep is a tie inside that rigid body: in the frame, never judged.

The frame (`aicad.structure.frame`): a Timoshenko beam per member at the modulus along its line (`GrowRules.at`: an
orthotropic material's, wood's across its grain or a print's across its layers, read at the member's angle), rigid
joints where members meet, each keep a rigid body (its nodes held to one by arms), the supports held as the brief
holds them in the plane (out of it every node is held, a planar body's frame): a signed contact ("u+" and the like)
by a one-way tie to the ground that only pushes the body its way, let go where it would pull; a case its contacts
cannot hold fails, as does one whose solve ends with a contact pulling. Each case's loads at their nodes. Each
member's margin is the lesser of its strength's (the allowable along its line, tension's or compression's by its
sign, over its axial stress) and, in compression, its buckling's (Euler's critical load of the pin-ended strip at the
modulus along its line, about the weaker of its two bending axes, over its force, as the layout sizes it); the check
passes when every case's least margin is at least the brief's. A form or an edit that thins a member below what its
force needs fails, naming it. Bending is not read: the layout is a truss, and its joints' moments are the form's
fillets' concern. `read` is plain geometry and the frame (shapely, numpy); `body_sections` sections the body with
OCCT, and the measurer solves the `Grow` through the kernel.

The bending the frame leaves out is read in plane stress (`check_plane`, spec §5c): the grown body's far section
(`far_section`) solved under the brief, the least margin from its solved stress (the check's measured margin is the lesser of the
frame's and this), each loaded free edge's stress concentration against the rules' `edge_kt`, each stated hole's
ring wall and roundness, and the section's departure from the brief's symmetry, each failure naming its edge, hole
or map."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import Brief2D, GrowRules, Layout, Region
from aicad.kernel.faces import bounds, faces_of
from aicad.kernel.frames import Frame
from aicad.kernel.grow import check_plane, flange
from aicad.kernel.grow.apply import (
    Grow,
    Grown,
    grown,
    grown_how,
    pockets_volume,
    recorded,
    volumes,
)
from aicad.kernel.grow.form import region_polygon, taper_allowance
from aicad.kernel.grow.layout import _parse_fixes
from aicad.kernel.measure import _result
from aicad.kernel.nondestructive import nd_common
from aicad.process import material_of
from aicad.profile import active_profile
from aicad.structure.frame import Beam, BeamFrame, Tie, Unsolved, solve

SAMPLES = 9          # chords read along each member's middle
LEVELS = 4           # depths the body is sectioned at: the middles of this many equal slices of its thickness
DEFLECTION = 0.005   # mm: a section's edges sampled this close
MIDDLE = (0.25, 0.75)  # the stretch of a member read, as fractions of its length (clear of the joins)
AT_NODE = 1e-6       # mm: two members' ends this near are one node
IN_KEEP = 0.05       # mm: a node this near a keep's region is held by it
BAND = 1.5           # a member's chords are read within this times its sized width of its line, each side: a
#                      neighbouring member, a keep or the body beyond is not its section
PULL = 1e-6         # of a case's largest load: a contact's force under minus this pulls
NU = 0.3             # the shear modulus as E / (2 (1 + NU)): a metal's (the shear terms barely matter here)


@dataclass(frozen=True)
class MemberReading:
    """One member read back: its `index` in the layout, ends `a`, `b`, measured `width` (mm), each case's axial
    `forces` (N, tension +) and `margins` (allowable over stress; inf when it carries nothing). A member the body has
    cut through (width 0) that the layout loads reads the layout's forces at a margin of 0. `kept`: its middle lies
    in a keep (a tie inside a rigid body: its margins inf). Each case's margin is the lesser of its strength's and, in
    compression, its buckling's (critical load over force); `buckles` per case whether buckling is the lesser."""

    index: int
    a: tuple
    b: tuple
    width: float
    forces: tuple
    margins: tuple
    kept: bool = False
    buckles: tuple = ()


@dataclass(frozen=True)
class GrownReading:
    """The body read back: each member's reading, each case's least margin and the member it falls on (None: no
    member carries anything), and why a case could not be read (None: it was)."""

    members: tuple
    least: tuple
    worst: tuple
    unread: tuple


def chord(poly, a, b, s: float, band: float) -> float:
    """The section's chord square to the line a→b at fraction `s` along it, within `band` of the line: the length of
    the square line from `band` on one side to `band` on the other lying inside `poly` (every piece of it: a hole in a
    member leaves its two sides)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    p = a + s * (b - a)
    n = np.array([-d[1], d[0]])
    return float(LineString([tuple(p - band * n), tuple(p + band * n)]).intersection(poly).length)


def width_of(sections, a, b, band: float, weights=None) -> float:
    """A member's measured width: over `SAMPLES` points along `MIDDLE`, the least of the mean chord (within `band` of
    its line) over the `sections` (the body's at its depths; `weights` the share of the thickness each stands for,
    None equal)."""
    return min(float(np.average([chord(poly, a, b, s, band) for poly in sections], weights=weights))
               for s in np.linspace(*MIDDLE, SAMPLES))


def section_depths(brief: Brief2D, flanged=None) -> tuple:
    """`(depths, weights)`: where the body is sectioned, as fractions of its thickness from the plane, and the share
    of the thickness each section stands for. Flat: the middles of `LEVELS` equal slices. Flanged (grown bodies spec
    §5d): each pocket's depth in two slices and the web in one, so a member through a pocket counts its rims at the
    pockets' depths and its web at the web's (no equal slicing of a thick body need land in a thin web)."""
    if flanged is None:
        return tuple((k + 0.5) / LEVELS for k in range(LEVELS)), None
    t = brief.thickness
    d = (t - flanged.web) / 2 / t
    depths = (d / 4, 3 * d / 4, 0.5, 1 - 3 * d / 4, 1 - d / 4)
    return depths, (d / 2, d / 2, flanged.web / t, d / 2, d / 2)


def body_sections(shape, plane: Frame, thickness: float, levels: int = LEVELS, depths=None) -> list:
    """`shape` (a solid in the part's own axes) cut by planes parallel to `plane` at the middles of `levels` equal
    slices of `thickness` along its normal (or at `depths`, fractions of it), each section a shapely (Multi)Polygon in
    the plane's (u, v) (empty where the plane misses the body)."""
    box = bounds(shape)
    big = 2 * math.dist(box[:3], box[3:]) + 1
    out = []
    for f in (depths if depths is not None else [(k + 0.5) / levels for k in range(levels)]):
        at = plane.point(0.0, 0.0, f * thickness)
        face = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*at), gp_Dir(*plane.n)), -big, big, -big, big).Face()
        polys = [_face_polygon(f, plane) for f in faces_of(nd_common(shape, face).Shape())]
        out.append(unary_union([q for q in polys if not q.is_empty]) if polys else Polygon())
    return out


def _face_polygon(face, plane: Frame):
    """A planar face (parallel to `plane`) as a shapely polygon in the plane's (u, v): its outer wire less its
    inner ones, each edge sampled to `DEFLECTION`."""
    outer = BRepTools.OuterWire_s(face)
    loops = []
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = TopoDS.Wire(explorer.Current())
        loops.append((wire.IsSame(outer), Polygon(_wire_points(wire, face, plane)).buffer(0)))
        explorer.Next()
    shell = unary_union([q for is_outer, q in loops if is_outer])
    holes = [q for is_outer, q in loops if not is_outer]
    return shell.difference(unary_union(holes)) if holes else shell


def _wire_points(wire, face, plane: Frame) -> list:
    o, u, v = (np.asarray(x, float) for x in (plane.origin, plane.u, plane.v))
    out = []
    explorer = BRepTools_WireExplorer(wire, face)
    while explorer.More():
        edge = explorer.Current()
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        sampler = GCPnts_QuasiUniformDeflection(curve, DEFLECTION, first, last)
        params = [sampler.Parameter(i) for i in range(1, sampler.NbPoints() + 1)] if sampler.IsDone() else [first,
                                                                                                           last]
        if edge.Orientation() == TopAbs_REVERSED:
            params.reverse()
        for t in params[:-1]:
            q = curve.Value(t)
            d = np.array([q.X(), q.Y(), q.Z()]) - o
            out.append((float(d @ u), float(d @ v)))
        explorer.Next()
    return out


def read(layout: Layout, region: Region, brief: Brief2D, rules: GrowRules, *,
         sections: list | None = None, weights=None) -> GrownReading:
    """The body read back as a frame and each case solved (see the module): its `sections` at its depths
    (`body_sections`); None reads the drawn `region` itself, as a square sweep of it is at every depth."""
    sections = [region_polygon(region, 0.05)] if sections is None else sections
    t = brief.thickness
    frame = BeamFrame()
    nodes: list = []

    def node(p) -> int:
        for i, q in enumerate(nodes):
            if q is not None and math.dist(p, q) <= AT_NODE:
                return i
        nodes.append(tuple(map(float, p)))
        return frame.node((p[0], p[1], 0.0))

    keeps = [Polygon(k).buffer(0).buffer(IN_KEEP) for k in brief.keep]
    extra = taper_allowance(brief, rules)  # a tapered member is drawn this much wider at the near face
    widths, kept, allows = [], [], []
    for m in layout.members:
        allow = rules.at(math.degrees(math.atan2(m.b[1] - m.a[1], m.b[0] - m.a[0])))  # along its own line
        allows.append(allow)
        e = allow[2]
        g = e / (2 * (1 + NU))
        middle = Point((m.a[0] + m.b[0]) / 2, (m.a[1] + m.b[1]) / 2)
        kept.append(any(keep.contains(middle) for keep in keeps))  # a tie inside a keep: rigid, not judged
        w = width_of(sections, m.a, m.b, BAND * m.width + extra / 2, weights)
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
    for keep in keeps:
        held = [i for i, q in enumerate(nodes) if keep.contains(Point(q))]
        if len(held) > 1:
            c = keep.centroid
            master = frame.node((c.x, c.y, 0.0))
            nodes.append((c.x, c.y))
            for i in held:
                frame.ties.append(Tie(master, i, arm=True))
    fixed = {i: [2, 3, 4] for i in range(len(nodes))}
    contacts = []  # (tie index, the support's point, its fixes)
    for p, fixes in brief.supports:
        i = node(p)
        for axis, sign in _parse_fixes(fixes, p):
            if sign == 0:
                fixed[i].append(axis)
                continue
            # a contact: a grounded node at the point, a one-way tie whose row 0 is the way it pushes the body
            ground = frame.node((p[0], p[1], 0.0))
            nodes.append(None)  # never a load's or a support's node
            fixed[ground] = [0, 1, 2, 3, 4, 5]
            push = [0.0, 0.0, 0.0]
            push[axis] = float(sign)
            across = [-push[1], push[0], 0.0]
            contacts.append((len(frame.ties), p, fixes))
            frame.ties.append(Tie(ground, i, frame=(tuple(push), tuple(across), (0.0, 0.0, 1.0)), held=(0,),
                                  one_way=True))
    fixed = {i: tuple(sorted(set(d))) for i, d in fixed.items()}
    forces = [[] for _ in layout.members]
    least, worst, unread = [], [], []
    for case in brief.cases:
        loads = {}
        for p, f in case:
            i = node(p)
            loads[i] = loads.get(i, np.zeros(6)) + np.array([f[0], f[1], 0.0, 0.0, 0.0, 0.0])
        why = None
        try:
            sol = solve(frame, fixed, loads)
        except Unsolved:
            why = "the frame read from the body moves freely under this case's loads (a mechanism)"
            if contacts:
                why += (", its contacts that would pull let go (a contact only pushes: "
                        + ", ".join(f"{_pt(p)} {fixes}" for _, p, fixes in contacts) + ")")
        else:
            pulls = [(p, fixes, float(sol.tie_forces[k][0])) for k, p, fixes in contacts
                     if k not in sol.released and sol.tie_forces[k][0] < -PULL * _largest(case)]
            if pulls:
                why = "; ".join(f"the contact at {_pt(p)} ({fixes}) pulls the body {-f:.0f}N: a contact only pushes"
                                for p, fixes, f in pulls)
        if why is not None:
            unread.append(why)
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
        if kept[k]:
            got, margins = tuple(forces[k]), tuple(math.inf for _ in forces[k])
        elif widths[k] <= 0:  # cut through: it carries nothing in the frame, but the layout needs it
            got = tuple(float(f) if abs(f) > 0 else g for f, g in zip(m.forces, forces[k]))
            margins = tuple(0.0 if abs(f) > 0 else math.inf for f in m.forces)
        else:
            got = tuple(forces[k])
            length = math.dist(m.a, m.b)
            margins = tuple(min(_margin(f, widths[k], t, allows[k]), _buckling(f, widths[k], t, length, allows[k]))
                            for f in forces[k])
            buckles = tuple(_buckling(f, widths[k], t, length, allows[k]) < _margin(f, widths[k], t, allows[k])
                            for f in forces[k])
        readings.append(MemberReading(k, tuple(m.a), tuple(m.b), widths[k], got, margins, kept[k],
                                      buckles if not kept[k] and widths[k] > 0 else tuple(False for _ in got)))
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


def _largest(case) -> float:
    """The largest load of a case (N)."""
    return max((math.hypot(*f) for _, f in case), default=0.0)


def _buckling(force: float, width: float, t: float, length: float, allow: tuple) -> float:
    """A compression member's critical load over its `force` (N, tension +): Euler's for a pin-ended strip `width` x
    `t` and `length` long at the modulus along it (`allow[2]`), about the weaker of its two bending axes (in the plane
    and out of it), as the layout sizes it; inf in tension or unloaded, nan unread, 0 for no section."""
    if math.isnan(force):
        return math.nan
    if force > -1e-9:
        return math.inf
    if width <= 0:
        return 0.0
    least = min(t * width ** 3, width * t ** 3) / 12
    return math.pi ** 2 * allow[2] * least / length ** 2 / abs(force)


def _needs(width: float, t: float, low: float, need: float, buckles: bool) -> float:
    """The width (mm) that lifts a member at margin `low` to `need`: its area in proportion for strength; for
    buckling the least second moment in proportion (in-plane, w^3, while the width is under `t`; then w)."""
    if not buckles:
        return width * need / low
    inertia = min(t * width ** 3, width * t ** 3) * need / low
    w = (inertia / t) ** (1 / 3)
    return w if w <= t else inertia / t ** 3


def _margin(force: float, width: float, t: float, allow: tuple) -> float:
    """Allowable over stress for an axial `force` (N, tension +) on a `width` x `t` section, `allow` the
    `(tension, compression, modulus)` along the member (`GrowRules.at`); nan unread, inf unloaded, 0 for no
    section."""
    if math.isnan(force):
        return math.nan
    if abs(force) < 1e-9:
        return math.inf
    if width <= 0:
        return 0.0
    stress = abs(force) / (width * t)
    return (allow[0] if force > 0 else allow[1]) / stress


def run_grown_ok(node, decl, call):
    """`GrownOk`'s measurer (`aicad.checks.Measured`): the `Grow` solved as built (`kernel.grow.apply.grown`, from
    its cache), read back (`read`), and judged against its margin."""
    feature = decl.grow
    g = built_grown(node, feature, call.profile)
    if node.local_body is None:
        return _result(node, decl, "fail", f"{node.part.path} has no body to read", measured=None,
                       expected=f">= {g.brief.margin:g}")
    depths, weights = section_depths(g.brief, g.flanged)
    sections = body_sections(node.local_body.shape, g.plane, g.brief.thickness, depths=depths)
    reading = read(g.layout, g.region, g.brief, g.rules, sections=sections, weights=weights)
    body, envelope = volumes(g)
    density = density_of(node, call.profile)
    mass = (f"mass {body * density / 1000:.4g}g against the envelope's {envelope * density / 1000:.4g}g"
            if density else f"volume {body:.0f}mm3 against the envelope's {envelope:.0f}mm3")
    if g.flanged is not None:
        flat = body + pockets_volume(g)
        mass += (f" (flanged: the flat body {flat * density / 1000:.4g}g)" if density else
                 f" (flanged: the flat body {flat:.0f}mm3)")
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
            if r.width <= 0:
                failed.append(f"{name}: {what} is cut through (the layout gives it "
                              f"{g.layout.members[worst].width:.2f}mm)")
            else:
                how = " in buckling" if r.buckles[c] else ""
                failed.append(f"{name}: {what} is at a margin of {low:.2f}{how}, under {need:g}: it needs "
                              f"{_needs(r.width, g.brief.thickness, low, need, r.buckles[c]):.2f}mm")
    # the plane-stress read (spec §5c): the grown body's far section, its free edges, holes and symmetry
    plane = check_plane.read(far_section(g), g.brief, g.rules, flanged=g.flanged)
    failed += check_plane.failures(plane, g.brief, g.rules)
    cases.append(check_plane.summary(plane, g.brief))
    if g.section == "flanged" and g.flanged is None:
        cases[-1] += f"; flat, not flanged: {g.flat_why}"
    least = min([x for x in reading.least] + [plane.margin], default=math.inf)
    shown = round(least, 3) if math.isfinite(least) else "unloaded"
    if failed:
        message = "; ".join(failed) + f" ({cases[-1]}; {mass})"
        return _result(node, decl, "fail", message, measured=shown, expected=f">= {need:g}")
    return _result(node, decl, "pass", "; ".join(cases) + f"; {mass}", measured=shown, expected=f">= {need:g}")


def far_section(g: Grown):
    """The grown body's section at its far face, the thinnest under a taper (`flange.far_face`: the drawn region
    eroded by `thickness · tan(taper)`, its keeps put back). The features after the `Grow` (a bolt hole along the
    plane through a keep, the bore cut to size) are left out: the plane-stress read is of the grown body itself, whose
    loads and supports the brief places on it; a flanged body's pockets are read by the solve (`check_plane.read`)."""
    return flange.far_face(region_polygon(g.region, 0.05), g.brief, g.rules)


def _pt(p) -> str:
    return f"({p[0]:.1f}, {p[1]:.1f})"


def built_grown(node, feature: Grow, profile) -> Grown:
    """The feature solved as its built part `node` (an evaluated part) placed it: its plane and ports in the frames
    the build read them in (`apply.recorded`)."""
    return grown(feature, recorded(feature, node.drilled), profile)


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
