"""The wire-EDM lints, on the faces a straight wire cuts: every face of a `wire` part, or those a later step of another's
names (`Part.machined(by="wire")`), read off the finished body in its own axes. The rules are `[wire]`'s
(`aicad.kits.cut.wire_rules`).

**The wire's line** at a sample of a face is a straight line that lies in the face there (`_lines`): any in a plane's own
plane, a cylinder's axis, a cone's side, an extrusion's direction, else the directions its curvature is nought in. The wire
cuts the sample where one of them runs clear of the part both ways, to the air at each end.

- `wire-path` (error): a face with a sample no such line passes, or a cone whose side leans over `[wire] taper` from its axis.
- `wire-corner` (warning): a concave edge between two of the faces, or a concave round between them, under half the kerf.
- `wire-narrow` (warning): the air in front of a face (a ray along its normal) under the kerf; or a closed inside
  profile (faces joined along the wire, whose every ray out meets one of them) under `[wire] start_hole` across.
- `wire-stock` (info): the wire and the closed inside profiles."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.ShapeAnalysis import ShapeAnalysis_Surface

from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
from aicad.kits.formed.kernel.formed import corners
from aicad.kernel import cnc_brep as brep
from aicad.kernel.common import findings_lint, xyz_array
from aicad.kernel.faces import FaceKey, edges_of
from aicad.kernel.lint_common import face_names, face_sources, unique_faces
from aicad.kits.cut.kernel.cut_lints import features_of
from aicad.kits.cut.wire_rules import CORNER, MERCATECH, START, corner

CODES = ("wire-path", "wire-corner", "wire-narrow", "wire-stock")
TURNS = 12  # directions tried round a plane, beside its own straight edges'
FLAT = 1e-6  # 1/mm: a curvature under this is nought


@dataclass
class WireFace:
    """One face the wire cuts: its record, whether every sample is cut, and by sample the air in front and the face over
    that air (None: open)."""

    rec: object
    clear: bool
    ahead: list


def findings(node, profile) -> list[Diagnostic]:
    """Every wire finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_wire_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _found(node, profile)
    node.__dict__["_wire_findings"] = (profile, found)
    return found


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def step_findings(node, profile, made, step) -> list[Diagnostic]:
    """The findings on the faces a wire step of a part takes to size (`aicad.process.Process.later`)."""
    return _found(node, profile, made.faces(step))


def _lines(f, p, n) -> list:
    """The straight lines (unit directions) that lie in face `f` at its point `p` (normal `n`)."""
    s = BRepAdaptor_Surface(f.face)
    kind = s.GetType()
    if kind == GeomAbs_Plane:
        out = []
        for e in edges_of(f.face):
            c = BRepAdaptor_Curve(e)
            if c.GetType() == GeomAbs_Line:
                d = c.Line().Direction()
                out.append(np.array((d.X(), d.Y(), d.Z())))
        u = brep._unit(np.cross(n, (1.0, 0, 0) if abs(n[0]) < 0.9 else (0, 1.0, 0)))
        v = np.cross(n, u)
        return out + [math.cos(a) * u + math.sin(a) * v for a in np.arange(TURNS) * math.pi / TURNS]
    if kind == GeomAbs_Cylinder:
        d = s.Cylinder().Axis().Direction()
    elif kind == GeomAbs_SurfaceOfExtrusion:
        d = s.Direction()
    elif kind == GeomAbs_Cone:
        return [brep._unit(p - xyz_array(s.Cone().Apex()))]
    else:
        return _straight(f, p)
    return [np.array((d.X(), d.Y(), d.Z()))]


def _straight(f, p) -> list:
    """The directions face `f`'s surface does not curve in at `p`: none where it curves one way all round (a sphere)."""
    at = ShapeAnalysis_Surface(BRep_Tool.Surface_s(f.face)).ValueOfUV(gp_Pnt(*map(float, p)), 1e-6)
    props = BRepLProp_SLProps(BRepAdaptor_Surface(f.face), at.X(), at.Y(), 2, 1e-7)
    if not props.IsCurvatureDefined():
        return []
    high, low = gp_Dir(), gp_Dir()
    props.CurvatureDirections(high, low)
    a, b = props.MaxCurvature(), props.MinCurvature()
    e1, e2 = (np.array((d.X(), d.Y(), d.Z())) for d in (high, low))
    if abs(a) < FLAT:
        return [e1]
    if abs(b) < FLAT:
        return [e2]
    if a * b > 0:
        return []
    t = math.atan(math.sqrt(-a / b))
    return [math.cos(t) * e1 + math.sin(t) * e2, math.cos(t) * e1 - math.sin(t) * e2]


def _cut(body, f) -> WireFace:
    clear, ahead = True, []
    for p, n in brep.samples(f.face):
        if any(_passes(body, p, n, d) for d in _lines(f, p, n)):
            ahead.append(_ahead(body, p, n))
        else:
            clear = False
    return WireFace(f, clear, ahead)


def _ahead(body, p, n) -> tuple:
    """`(the air in front of the face at p, mm, the face over it)`, or `(inf, None)`: open."""
    body.rays.Perform(gp_Lin(gp_Pnt(*map(float, p + 1e-3 * n)), gp_Dir(*map(float, n))), 1e-7, 1e9)
    hits = [(body.rays.WParameter(i), FaceKey(body.rays.Face(i))) for i in range(1, body.rays.NbPnt() + 1)]
    return min(hits, key=lambda h: h[0]) if hits else (math.inf, None)


def _inside_profiles(body, cuts: list) -> list:
    """The closed inside profiles among `cuts` (the module's docstring), each `[WireFace, ...]`: faces joined by edges along the wire."""
    by = {c.rec.index: c for c in cuts}
    links: dict = {i: set() for i in by}
    for edge in body.edges:
        recs = [r.index for r in brep._adjacent(body.edge_faces, edge) if r.index in by]
        for a in recs:
            links[a] |= {b for b in recs if b != a and _joins(body, by[a].rec, by[b].rec, edge)}
    out, seen = [], set()
    for i in by:
        if i in seen:
            continue
        group, todo = set(), [i]
        while todo:
            j = todo.pop()
            if j not in group:
                group.add(j)
                todo += links[j]
        seen |= group
        keys = {FaceKey(by[j].rec.face) for j in group}
        if all(key in keys for j in group for _, key in by[j].ahead):
            out.append([by[j] for j in group])
    return out


def _joins(body, a, b, edge) -> bool:
    """Whether one wire, straight along `edge`, cuts both faces `a` and `b` it joins."""
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Line:
        return False
    along = curve.Line().Direction()
    d = np.array((along.X(), along.Y(), along.Z()))
    return all(_passes(body, p, n, d) for f in (a, b) for p, n in brep.samples(f.face))


def _passes(body, p, n, d) -> bool:
    """Whether a wire along `d` against a face at `p` (normal `n`) is clear of the part both ways."""
    return all(body.leaves(p, way, n, grazing=False) for way in (d, -d))


def read(node, profile, only=None) -> tuple:
    """`(cuts, the closed inside profiles)`: every face the wire cuts of `node`'s body, or `only` those."""
    body = brep.read(node)
    cuts = [_cut(body, f) for f in body.faces if only is None or FaceKey(f.face) in only]
    return cuts, _inside_profiles(body, [c for c in cuts if c.clear])


def _found(node, profile, only=None) -> list[Diagnostic]:
    s, part = profile.settings("wire"), node.part
    names, source = face_names(node), face_sources(node)
    body = brep.read(node)
    cuts, inside = read(node, profile, only)
    least = corner(s)
    kerf, start, taper = 2 * least, float(s.start_hole.value), float(s.taper.value)
    out: list = []

    def say(level, code, items, message, **more):
        """One finding per feature: `items` `[(faces, how bad, value, point)]`, `message(value)` for the worst."""
        groups: dict = {}
        for faces, *rest in items:
            groups.setdefault(features_of(source.flags(*faces)), []).append((faces, *rest))
        for group in groups.values():
            _, _, value, point = min(group, key=lambda g: g[1])
            faces = unique_faces(f for g in group for f in g[0])
            text = " and ".join(dict.fromkeys(names(f) for f in faces))
            many = f" ({len(group)} places)" if len(group) > 1 else ""
            out.append(Diagnostic(level, code, part.path, f"{text}{many}: {message(value)}", source=source(*faces),
                                  flags=source.flags(*faces), location=None if point is None else tuple(map(float, point)),
                                  measured=value, **more))

    def lean(f) -> float:
        surface = BRepAdaptor_Surface(f.face)
        return math.degrees(abs(surface.Cone().SemiAngle())) if surface.GetType() == GeomAbs_Cone else 0.0

    say(ERROR, "wire-path", [((c.rec.face,), 0, "no clear line", brep.first_sample(brep, c.rec)) for c in cuts if not c.clear],
        lambda _: "no straight wire passes it, lying in the face and clear of the part at both ends; open it right through "
                  "the part, or make it in another step (self.machined(..., by=...)); a blind cavity is die-sunk: "
                  "allow('wire-path', on=..., reason=...) naming the operation", expected="a line right through")
    say(ERROR, "wire-path", [((c.rec.face,), -lean(c.rec), f"{lean(c.rec):.3g}deg", brep.first_sample(brep, c.rec))
                             for c in cuts if c.clear and lean(c.rec) > taper + 1e-6],
        lambda v: f"the wire leans {v}, over [wire] taper {taper:g}deg ({MERCATECH.title}); make it steeper, or turn it",
        expected=f"<= {taper:g}deg")
    say(WARNING, "wire-corner", [(faces, r, "sharp" if r <= 1e-9 else f"r {r:.3g}mm", point)
                                 for r, faces, point in corners(body, {c.rec.index for c in cuts if c.clear}, brep, least)
                                 if r < least - 1e-6],
        lambda v: f"an inside corner drawn {v}: a {float(s.wire.value):g}mm wire leaves r {least:.3g}mm there "
                  f"({CORNER.title}); fix: Fillet({least:.3g}*mm, edges_between=(a, b)), relieve it, or a thinner [wire] wire",
        expected=f"r >= {least:.3g}mm")
    closed = {c.rec.index for group in inside for c in group}
    narrow = []
    for c in cuts:
        air = min((w for w, _ in c.ahead), default=math.inf)
        limit = max(kerf, start) if c.rec.index in closed else kerf
        if c.clear and air < limit - 2e-3:
            narrow.append(((c.rec.face,), air, f"{air:.3g}mm", brep.first_sample(brep, c.rec)))
    say(WARNING, "wire-narrow", narrow,
        lambda v: f"{v} of air in front of it: the wire needs its kerf, {kerf:.3g}mm ({MERCATECH.title}), and a closed inside "
                  f"profile a start hole, {start:g}mm ({START.title}); widen it, open it to the part's edge, or set the "
                  f"shop's own [wire] wire or start_hole", expected=f">= {kerf:.3g}mm, {start:g}mm where closed")
    if cuts:
        out.append(Diagnostic(INFO, "wire-stock", part.path, f"{part.path}: {said(inside, s)} (wire.md)",
                              source=part._source, measured=f"{len(inside)} start holes", expected="wire cut"))
    return out


def said(inside: list, s) -> str:
    """`cut by a 0.25mm wire; 6 closed inside profiles, each threaded through a start hole`."""
    many = f"{len(inside)} closed inside profile{'s' if len(inside) != 1 else ''}, each threaded through a start hole"
    return f"cut by a {float(s.wire.value):g}mm wire; " + (many if inside else "no closed inside profile")
