"""The profile-cutting lints, on each `cut` part's body as modelled (`local_body`): a part cut as a 2D profile from
plate by a laser, a waterjet or a plasma torch, read against its plate and the typical rules of `aicad.cut_rules`.

**The plate** (`plate_of`): the body's largest planar face (of two the same, the one facing up, as the flat pattern
picks it: `aicad.kernel.unfold`) is its top; the plate's thickness is how far the nearest plane facing the other way
lies behind it. The profile is the part's flat (`kernel.sheet_lints.flat_of`, made once per part): its outline and
its holes in the top face's plane, which a part with no bends is.

- `cut-profile` (error): each face that is neither one of the two plate faces nor a wall square to them through the
  whole thickness (a pocket's floor, a step, a chamfer, a counterbore, a tilted wall), grouped by the feature that
  made it, so `allow('cut-profile', on=self.<feature>, reason=...)` scopes it (a part machined after cutting); a part
  that bends (its flat has bends) or does not lay flat at all.
- `cut-small-hole` (warning): a hole narrower across (`sheet_lints._width`: a circle's diameter, a slot's width) than
  the method's least (`cut_rules.least_hole`), flagged by its feature.
- `cut-thickness` (warning): the plate thicker than the method cuts in its material (`cut_rules.thickest`).
- `cut-stock` (info): the plate, the method, the blank, the cut length and the pierces, and the mass.

Pure geometry: the profile's cut length is every outline's and hole's length round (`cut_length`), its pierces one
per closed contour (the outline and each hole)."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion

from aicad import cut_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
from aicad.kernel.faces import edges_of, faces_of, plane_normal, volume
from aicad.refs.tags import Tag

CODES = ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock")
SQUARE = 1e-6  # |cos| between a wall's normal and the plate's: under this, the wall is square to the plate
LEVEL = 1e-4  # mm: a plate face this near the top's or the bottom's plane is on it
GRID = 5  # samples a side over a wall that is not a plane or a cylinder, its normals read at each


def findings(node, profile) -> list[Diagnostic]:
    """Every cutting finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_cut_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_cut_findings"] = (profile, found)
    return found


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run


def _mm(x: float) -> str:
    return f"{x:.3g}mm" if x < 100 else f"{x:.0f}mm"


def cut_length(edges) -> float:
    """The length round a profile's `edges` (`aicad.drawing.model` lines: a `Seg`, an `Arc`, a `Poly`), mm."""
    from aicad.drawing.model import Arc, Poly, Seg

    total = 0.0
    for e in edges:
        if isinstance(e, Seg):
            total += math.dist(e.a, e.b)
        elif isinstance(e, Arc):
            total += e.r * math.radians(abs(e.a1 - e.a0))
        elif isinstance(e, Poly):
            total += sum(math.dist(p, q) for p, q in zip(e.points, e.points[1:]))
    return total


def pierces(flat) -> int:
    """One pierce per closed contour the cutter starts on: the outlines (one per piece) and each hole."""
    geoms = list(flat.polygon.geoms) if hasattr(flat.polygon, "geoms") else [flat.polygon]
    return len(geoms) + sum(len(g.interiors) for g in geoms)


def _points(face) -> list:
    """Points on `face`'s boundary (each edge's ends and three between), world mm."""
    out = []
    for e in edges_of(face):
        c = BRepAdaptor_Curve(e)
        for s in np.linspace(c.FirstParameter(), c.LastParameter(), 5):
            p = c.Value(float(s))
            out.append((p.X(), p.Y(), p.Z()))
    return out


def _square(face, n) -> bool:
    """Whether `face`'s surface stands square to a plate of normal `n` (every normal on it at right angles to n): a
    plane whose normal is square to n, a cylinder or an extrusion along n, else every normal of a `GRID` x `GRID`
    sample of it."""
    s = BRepAdaptor_Surface(face)
    kind = s.GetType()
    if kind == GeomAbs_Plane:
        return abs(float(np.dot(plane_normal(face), n))) < SQUARE
    if kind == GeomAbs_Cylinder:
        d = s.Cylinder().Axis().Direction()
        return abs(abs(float(np.dot((d.X(), d.Y(), d.Z()), n))) - 1) < SQUARE
    if kind == GeomAbs_SurfaceOfExtrusion:
        d = s.Direction()
        return abs(abs(float(np.dot((d.X(), d.Y(), d.Z()), n))) - 1) < SQUARE
    from OCP.BRepLProp import BRepLProp_SLProps

    props = BRepLProp_SLProps(s, 1, 1e-7)
    for u in np.linspace(s.FirstUParameter(), s.LastUParameter(), GRID):
        for v in np.linspace(s.FirstVParameter(), s.LastVParameter(), GRID):
            props.SetParameters(float(u), float(v))
            if not props.IsNormalDefined():
                continue
            m = props.Normal()
            if abs(m.X() * n[0] + m.Y() * n[1] + m.Z() * n[2]) > 1e-4:
                return False
    return True


def faces_off_profile(shape, top, n, t: float) -> list:
    """`[(face, why)]`: each face of `shape` that is neither a plate face (a plane square to `n` on the top's plane,
    through `top`, or the bottom's, `t` behind it) nor a wall square to the plate spanning its whole thickness."""
    top = np.asarray(top, float)
    out = []
    for f in faces_of(shape):
        pts = np.asarray(_points(f), float)
        depth = (pts - top) @ n  # 0 on the top, -t on the bottom
        lo, hi = float(depth.min()), float(depth.max())
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Plane and abs(abs(float(np.dot(plane_normal(f), n))) - 1) < SQUARE:
            if abs(lo) < LEVEL or abs(lo + t) < LEVEL:
                continue
            out.append((f, f"a face {_mm(-lo)} into the {_mm(t)} plate (a pocket's floor or a step)"))
            continue
        if not _square(f, n):
            out.append((f, "a wall not square to the plate (a chamfer, a countersink, a tilted or curved side)"))
            continue
        if hi < -LEVEL or lo > -t + LEVEL:
            out.append((f, f"a wall from {_mm(max(0.0, -hi))} to {_mm(min(t, -lo))} into the {_mm(t)} plate, not "
                           f"through it (a counterbore's or a pocket's side)"))
    return out


def plate_of(node, profile):
    """`(flat, n, top point, t)` of `node`'s plate (the module's docstring), or `(NotASheet, None, None, None)`."""
    from aicad.kernel.sheet_lints import flat_of
    from aicad.kernel.unfold import NotASheet

    from aicad.kernel.faces import extent_along

    flat = flat_of(node, profile)
    if isinstance(flat, NotASheet):
        return flat, None, None, None
    frame = flat.frame
    n, top = np.asarray(frame.n, float), np.asarray(frame.origin, float)
    # the body's whole depth behind its top: a pocket's floor (the nearest plane behind, which the flat reads as the
    # sheet's thickness) is a face into the plate, not its far side
    lo, _ = extent_along(node.local_body.shape, tuple(top), tuple(n))
    return flat, n, top, -lo


def describe(node, profile) -> dict | None:
    """What a cut part is cut from: `t` (mm), `material`, `method`, `kerf`, `size` (the blank, W x H mm), `area`
    (mm²), `length` (the cut length, mm), `pierces`, `holes` and `mass` (g, None with no density); None when it does
    not lay flat."""
    from aicad.kernel.unfold import NotASheet
    from aicad.process import material_of

    flat, _, _, t = plate_of(node, profile)
    if isinstance(flat, NotASheet):
        return None
    resolved = material_of(node.part, profile)
    density = None if resolved.density is None else float(resolved.density.value)
    method = profile.cut_method
    return {"t": t, "material": resolved.value, "method": method, "kerf": rules.kerf(profile), "size": flat.size,
            "area": flat.area, "length": cut_length(flat.edges), "pierces": pierces(flat), "holes": len(flat.holes),
            "bends": len(flat.bends), "mass": volume(node.local_body.shape) * density / 1000 if density else None}


def stock_text(d: dict) -> str:
    """`5mm steel_4130 plate, laser cut (kerf 0.2mm)`."""
    return f"{d['t']:g}mm {d['material']} plate, {d['method']} cut (kerf {d['kerf']:g}mm)"


def _features(flags) -> frozenset:
    """The features a face's flags name (its tags', or both sets' of a `FlagSets`): one finding per feature, not per
    face role (a pocket's four sides together)."""
    out = set()
    for flag in flags:
        tags = (*flag.own, *flag.cuts) if hasattr(flag, "cuts") else (flag,)
        out.update(id(t.feature) for t in tags)
    return frozenset(out)


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel.lint import _face_names, _face_sources
    from aicad.kernel.sheet_lints import _role, _width
    from aicad.kernel.unfold import NotASheet

    part = node.part
    out: list[Diagnostic] = []
    flat, n, top, t = plate_of(node, profile)
    if isinstance(flat, NotASheet):
        out.append(Diagnostic(ERROR, "cut-profile", part.path,
                              f"{part.path} does not lay flat as one plate, so it can't be cut as a profile: "
                              f"{flat.message}; make it a profile (Extrude a sketch through the plate), or process "
                              f"= \"cnc\"", source=part._source, measured="not a plate", expected="a profile"))
        return out
    if flat.bends:
        out.append(Diagnostic(ERROR, "cut-profile", part.path,
                              f"{part.path} bends ({len(flat.bends)} bend{'s' if len(flat.bends) > 1 else ''}): a "
                              f"profile cutter cuts it flat but does not bend it; make it process = \"sheet\" (cut "
                              f"flat and bent on a press brake)", source=part._source, measured="bent",
                              expected="flat"))
    names, source = _face_names(node), _face_sources(node)
    groups: dict = {}
    for f, why in faces_off_profile(node.local_body.shape, top, n, t):
        groups.setdefault(_features(source.flags(f)), []).append((f, why))
    for found in groups.values():
        faces = [f for f, _ in found]
        text = " and ".join(dict.fromkeys(names(f) for f in faces))
        many = f" ({len(faces)} faces)" if len(faces) > 1 else ""
        whys = "; ".join(dict.fromkeys(why for _, why in found))
        out.append(Diagnostic(ERROR, "cut-profile", part.path,
                              f"{text}{many}: {whys}: a profile cutter cuts square through the plate only; make it "
                              f"a profile (Extrude through, holes through), or machine it after: allow('cut-profile', "
                              f"on=..., reason=...) naming the second operation", source=source(*faces),
                              flags=source.flags(*faces), measured="off the profile", expected="square through"))
    method = profile.cut_method
    kerf = rules.kerf(profile)
    least = rules.least_hole(method, t, kerf)
    for ring, features, where in flat.holes:
        width = _width(ring)
        if width >= least - 1e-6:
            continue
        feature = features[-1] if features else None
        role = _role(feature)
        flags = frozenset({Tag(feature, role)}) if feature is not None and role is not None else frozenset()
        what = ", ".join(map(str, features)) or "a hole"
        out.append(Diagnostic(WARNING, "cut-small-hole", part.path,
                              f"{what} is {_mm(width)} across in {_mm(t)} plate: under the least a {method} cuts "
                              f"round, {_mm(least)} ({rules.SMALLEST_HOLE.title}); open it up, or drill it after "
                              f"cutting: allow('cut-small-hole', on=..., reason=...)",
                              source=getattr(feature, "_source", None) or part._source, flags=flags,
                              location=where, measured=f"{width:.3g}mm", expected=f">= {least:.3g}mm"))
    d = describe(node, profile)
    most = rules.thickest(method, d["material"], profile)
    if most is not None and t > most + 1e-6:
        out.append(Diagnostic(WARNING, "cut-thickness", part.path,
                              f"{part.path}: {_mm(t)} {d['material']} plate is thicker than a {method} cuts it, "
                              f"{_mm(most)} ({rules.THICKEST.title}; [cut] thickest sets the shop's own); use "
                              f"thinner plate, [cut] method = \"waterjet\", or machine it (process = \"cnc\")",
                              source=part._source, measured=f"{t:.3g}mm", expected=f"<= {most:.3g}mm"))
    w, h = d["size"]
    weight = f"; {d['mass']:.0f}g" if d["mass"] is not None else ""
    limit = "" if most is not None else f"; no thickest plate known for {d['material']}"
    out.append(Diagnostic(INFO, "cut-stock", part.path,
                          f"{part.path}: {stock_text(d)}; profile {_mm(w)} x {_mm(h)}, cut {d['length']:.0f}mm "
                          f"round, {d['pierces']} pierce{'s' if d['pierces'] != 1 else ''}{weight}{limit} (cut.md)",
                          source=part._source, measured=f"{t:.3g}mm", expected=f"{w:.1f} x {h:.1f}mm"))
    return out


def blank(node, frame, text: str, material: str, profile) -> str:
    """A cut part's BOM blank (`aicad.process.Process.blank`): `W x H mm profile from T mm plate, laser cut (cut.md)`,
    else `text` (a part that does not lay flat)."""
    if profile is None:
        return text
    d = describe(node, profile)
    if d is None or d["bends"]:
        return text
    w, h = (round(v, 1) + 0.0 for v in d["size"])
    return f"{w:g} x {h:g} mm profile from {d['t']:g}mm plate, {d['method']} cut (cut.md)"
