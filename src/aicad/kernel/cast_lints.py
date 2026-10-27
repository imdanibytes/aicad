"""The mould lints: the casting lints on each `cast` part and, with their own codes and rules, the moulding lints on
each `moulded` part (the mouse, 2026-10-26: `mould-draft`, `mould-undercut`, `mould-thin-wall`, `mould-inside-corner`,
read from `[moulded]`, a moulding's `Holes` left out as core pins; `machined()` is a casting's only). A freeform face
(not a plane, cylinder or cone) reads its draft from 7 x 7 samples: the least over them, and one whose normal turns
through square to the pull direction (some samples face up it, some down) is a parting line across the face. A
concave freeform face reads its least concave radius (`surfaces.curvature`) as a corner's. The rest is as cast:

The casting lints, on each `cast` part's body as modelled (`local_body`, the part as machined): the faces it casts
are every face but those `Part.machined()` marks and those its `Holes` drill, and those are what the lints read.
The rules are `[cast]`'s (`aicad.profile`), each typical, on its source in `aicad.cast_rules`; the pull direction is
the part's own (`aicad.process.pull_direction_of`, `[cast] pull_direction` by default, +z).

- `cast-draft` (warning): a cast plane standing within `[cast] draft` of the pull direction (a wall the pattern drags
  along the sand as it is drawn), or a cast cylinder or cone on an axis along it with less draft (a boss, a round
  pocket's wall); its draft is read as the angle between the face and the pull direction.
- `cast-undercut` (warning): a cast face that a two-part mould cannot draw (`cast_rules.AICAD_UNDERCUT`): rays from its
  samples (3 x 3, nudged off it) along the pull direction, for a face facing up it, against it for one facing down,
  either way for an upright one, meet the part. It needs a core or a loose piece; allow it on the feature with the
  core named.
- `cast-thin-wall` (warning): a cast wall under `[cast] min_wall`, read by rays from each cast face's samples into
  the material to the face they leave by, when that face is cast and faces back (`_walls`: drafted walls are not
  parallel, so the CNC lints' double-normal chords cannot read them); a wall a machined face or a hole bounds is the
  machinist's.
- `cast-inside-corner` (warning): a concave edge between two cast faces that meet at an angle (a sharp inside corner,
  r = 0: a hot spot that shrinks and cracks), or a concave cylinder between them spanning under half a turn (a fillet)
  whose radius is under `[cast] fillet`.

Each finding is grouped by the features behind its faces (one diagnostic per group, its worst reading and the count),
points at the feature's line and flags its faces, so `allow(code, on=self.<feature>, reason=...)` scopes it."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.cast_rules import AICAD_FILLET, AICAD_UNDERCUT, BOWMANVILLE, ENGINEERS_EDGE, FABCON_IM, PROTOLABS_IM
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey

from dataclasses import dataclass


@dataclass(frozen=True)
class Family:
    """A mould process's lints: its codes' prefix, its `project.toml` section, the words its messages use and where
    its rules come from (each a `Profile` field's prefix)."""

    process: str
    prefix: str  # "cast" -> cast-draft, ...
    section: str  # the profile fields' prefix and the project.toml section
    made: str  # "cast", "moulded": what the faces it reads are
    mould: str  # how the mould is described in an undercut
    corner_why: str  # why a sharp inside corner matters
    draft_source: str
    wall_source: str
    corner_source: str
    machined: bool  # whether machined() marks faces it leaves out

    def code(self, what: str) -> str:
        return f"{self.prefix}-{what}"

    def rule(self, profile, what: str):
        return getattr(profile, f"{self.section}_{what}")


CAST = Family("cast", "cast", "cast", "cast", "a two-part mould", "the metal shrinks and cracks there",
              f"{ENGINEERS_EDGE.title}: 2deg standard, about 1deg the least", f"{BOWMANVILLE.title}: grey iron 3 to 6mm",
              f"{AICAD_FILLET.title}; {BOWMANVILLE.title}: fillets proportional to the wall", True)
MOULDED = Family("moulded", "mould", "moulded", "moulded", "a two-plate mould (cavity and core)",
                 "the plastic sinks and stresses there, and the corner cracks under load",
                 f"{FABCON_IM.title}: 1 to 2deg on a smooth face; {PROTOLABS_IM.title}: 0.5deg the least",
                 f"{PROTOLABS_IM.title}: ABS 1.14 to 3.56mm", f"{FABCON_IM.title}: at least half the nominal wall",
                 False)
FAMILIES = {f.process: f for f in (CAST, MOULDED)}
CODES = tuple(f.code(w) for f in (CAST, MOULDED) for w in ("draft", "undercut", "thin-wall", "inside-corner"))
FREEFORM_GRID = 7  # samples a side when reading a freeform face's draft
# OCCT approximates a rolling-ball fillet on a freeform face by a B-spline whose radius reads within about 2% of the
# fillet's (the mouse's 1mm post roots: 0.984 to 1.016 over 9 x 9 samples); a freeform inside corner is read to that
FREEFORM_RADIUS = 0.02
LEVELS = {"warning": WARNING, "info": INFO}
ALONG = math.cos(math.radians(0.5))  # an axis this close to the pull direction runs along it


def machined_test(node):
    """`face -> bool`: whether `node`'s part marks the face machined (`Part.machined()`)."""
    from aicad.core.part import allow_covers

    targets = [t for t, _ in node.part.machined_faces]
    table = node.local_body.table.faces

    def machined(face) -> bool:
        return bool(targets) and any(allow_covers(t, tag) for tag in table.get(FaceKey(face), ()) for t in targets)

    return machined


def findings(node, profile) -> list[Diagnostic]:
    """Every casting finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_cast_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_cast_findings"] = (profile, found)
    return found


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel import cnc_brep as brep
    from aicad.kernel.lint import _face_names, _face_sources
    from aicad.process import process_of, pull_direction_of

    part = node.part
    family = FAMILIES.get(process_of(part, profile).value, CAST)
    names, source = _face_names(node), _face_sources(node)
    body = brep.read(node)
    pull = np.array(pull_direction_of(part, profile).value, float)
    pull = pull / float(np.linalg.norm(pull))
    is_machined = machined_test(node) if family.machined else (lambda face: False)
    cast = [f for f in body.faces if not f.hole and not is_machined(f.face)]
    cast_ids = {f.index for f in cast}
    out = []

    def faces_text(faces) -> str:
        return " and ".join(dict.fromkeys(names(f) for f in faces))

    def flags_of(faces):
        return frozenset(source(f) for f in faces)

    def diag(level, code, message, faces, **kw):
        if kw.get("location") is not None:
            kw["location"] = tuple(float(c) for c in kw["location"])
        return Diagnostic(LEVELS[level], code, part.path, message, source=source(*faces) if faces else part._source,
                          flags=source.flags(*faces) if faces else frozenset(), **kw)

    def grouped(found):  # (key, reading): one list per key, in order
        groups: dict = {}
        for key, reading in found:
            groups.setdefault(key, []).append(reading)
        return list(groups.values())

    least = float(family.rule(profile, "draft").value)
    made = family.made
    fix = (f"Draft(faces, {max(least, 1.0):g}*deg, neutral=...) on the faces the mould forms" +
           (", or self.machined(...) on those machined after casting" if family.machined else
            "; a freeform face: lean its sections or its spline's tangents that much off the pull direction"))
    # draft
    found, parting = [], []
    for f in cast:
        draft = _draft(f, pull)
        if draft == "parting":
            parting.append((flags_of([f.face]), f))
        elif draft is not None and draft < least - 1e-6:
            found.append((flags_of([f.face]), (draft, f)))
    for group in grouped(found):
        draft, f = min(group, key=lambda g: g[0])
        faces = [g[1].face for g in group]
        many = f" ({len(group)} faces)" if len(group) > 1 else ""
        out.append(diag("warning", family.code("draft"),
                        f"{faces_text(faces)}{many}: {draft:.3g}deg of draft to the pull direction "
                        f"{_direction(pull)}, under [{family.section}] draft {least:g}deg ({family.draft_source}); "
                        f"fix: {fix}",
                        faces, measured=f"{draft:.3g}deg", expected=f">= {least:g}deg",
                        location=_point(brep, f)))
    for group in grouped(parting):
        faces = [f.face for f in group]
        out.append(diag("warning", family.code("draft"),
                        f"{faces_text(faces)}: the face turns through square to the pull direction {_direction(pull)} "
                        f"(some of it faces up the pull, some down): the mould parts across it, at 0deg of draft; "
                        f"fix: split it where it turns (Split) and draft each side, or turn the pull direction",
                        faces, measured="0deg (parts across the face)", expected=f">= {least:g}deg",
                        location=_point(brep, group[0])))
    # undercut
    found = []
    for f in cast:
        if _undercut(body, f, pull, brep):
            found.append((flags_of([f.face]), f))
    for group in grouped(found):
        faces = [f.face for f in group]
        many = f"these {len(group)} faces" if len(group) > 1 else "it"
        machine = "machine it (self.machined(...)), " if family.machined else ""
        piece = "the core or loose piece" if family.machined else "the side action or lifter"
        out.append(diag("warning", family.code("undercut"),
                        f"{faces_text(faces)}: {family.mould} drawn along {_direction(pull)} cannot form {many}: "
                        f"rays from it along its way out of the mould meet the part ({AICAD_UNDERCUT.title}); fix: "
                        f"open it to the pull direction, {machine}or allow('{family.code('undercut')}', "
                        f"on=..., reason=...) naming {piece} that forms it",
                        faces, measured="blocked", expected="drawn with the cope or the drag",
                        location=_point(brep, group[0])))
    # thin wall
    limit = float(family.rule(profile, "min_wall").value)
    found = []
    for t, fa, fb, mid in _walls(body, cast, cast_ids, limit, brep):
        found.append((flags_of([fa.face, fb.face]), (t, fa, fb, mid)))
    for group in grouped(found):
        t, fa, fb, mid = min(group, key=lambda g: g[0])
        faces = [fa.face, fb.face]
        out.append(diag("warning", family.code("thin-wall"),
                        f"{faces_text(faces)}: a {t:.3g}mm {made} wall, under [{family.section}] min_wall {limit:g}mm "
                        f"({family.wall_source}); fix: thicken it, or allow('{family.code('thin-wall')}', "
                        f"on=..., reason=...) with the {'foundry' if family.machined else 'moulder'}'s own figure",
                        faces, measured=f"{t:.3g}mm", expected=f">= {limit:g}mm", location=mid))
    # inside corner
    fillet = float(family.rule(profile, "fillet").value)
    found = []
    for r, faces, point in _corners(body, cast_ids, brep, fillet):
        if r < fillet - 1e-6:
            found.append((flags_of(list(faces)), (r, faces, point)))
    for group in grouped(found):
        r, faces, point = min(group, key=lambda g: g[0])
        many = f" ({len(group)} corners)" if len(group) > 1 else ""
        what = "a sharp inside corner" if r <= 1e-9 else f"an inside corner of r {r:.3g}mm"
        out.append(diag("warning", family.code("inside-corner"),
                        f"{faces_text(faces)}{many}: {what}, under [{family.section}] fillet {fillet:g}mm "
                        f"({family.corner_source}): {family.corner_why}; fix: Fillet({fillet:g}*mm, "
                        f"edges_between=(a, b)), or allow('{family.code('inside-corner')}', on=..., reason=...)",
                        list(faces), measured=f"r {r:.3g}mm", expected=f"r >= {fillet:g}mm", location=point))
    return out


def _direction(pull) -> str:
    for name, d in (("+x", (1, 0, 0)), ("-x", (-1, 0, 0)), ("+y", (0, 1, 0)), ("-y", (0, -1, 0)),
                    ("+z", (0, 0, 1)), ("-z", (0, 0, -1))):
        if float(pull @ np.array(d, float)) > 1 - 1e-9:
            return name
    return "(" + ", ".join(f"{c:g}" for c in pull) + ")"


def _draft(f, pull) -> "float | str | None":
    """The draft (deg) of cast face record `f` to `pull`, where it has one to read: a plane's angle to the pull
    direction (0 for an upright wall; a plane facing along it, 90deg, reads none), a cylinder's or a cone's on an axis
    along it (0, and a cone's half angle); None for a cylinder or cone across the pull (it parts at its equator). A
    freeform face (anything else, the mouse) reads the least angle over 7 x 7 samples, "parting" when its normal turns
    through square to the pull (samples facing up it and down it: the mould parts across the face), None when every
    sample faces along it."""
    if f.kind == "plane":
        s = abs(float(f.n @ pull))
        return None if s > 1 - 1e-9 else math.degrees(math.asin(min(1.0, s)))
    if f.kind == "cyl":
        return 0.0 if abs(float(f.axis @ pull)) > ALONG else None
    s = BRepAdaptor_Surface(f.face)
    if s.GetType() == GeomAbs_Cone:
        cone = s.Cone()
        d = cone.Axis().Direction()
        if abs(float(np.array((d.X(), d.Y(), d.Z())) @ pull)) > ALONG:
            return abs(math.degrees(cone.SemiAngle()))
        return None
    if s.GetType() in (GeomAbs_Plane, GeomAbs_Cylinder):
        return None
    from aicad.kernel import surfaces

    dots = []
    for u, v in surfaces.samples_uv(f.face, FREEFORM_GRID):
        _, n = surfaces.normal(f.face, u, v)
        if n is not None:
            dots.append(float(n @ pull))
    if not dots:
        return None
    eps = math.sin(math.radians(0.01))
    if max(dots) > eps and min(dots) < -eps:
        return "parting"
    least = min(abs(d) for d in dots)
    return None if least > 1 - 1e-9 else math.degrees(math.asin(min(1.0, least)))


def _undercut(body, f, pull, brep) -> bool:
    """Whether a two-part mould cannot draw face record `f`: some sample's ray along its way out meets the part (inside
    a face, not grazing its boundary: a drafted slit's ray runs a hundredth of a mm from the wall's own edges)."""
    eps = math.sin(math.radians(0.5))
    for p, n in brep.samples(f.face):
        s = float(n @ pull)
        if s > eps:
            ok = body.leaves(p, pull, n, grazing=False)
        elif s < -eps:
            ok = body.leaves(p, -pull, n, grazing=False)
        else:
            ok = body.leaves(p, pull, n, grazing=False) or body.leaves(p, -pull, n, grazing=False)
        if not ok:
            return True
    return False


OPPOSED = math.cos(math.radians(30))  # a wall's far face turns this near to square against its near one


def _walls(body, cast, cast_ids: set, limit: float, brep) -> list:
    """`[(thickness, fa, fb, mid)]`: each cast wall thinner than `limit` (mm), read by rays: from each sample of a
    cast face (3 x 3) into the material along its inward normal to where it leaves, when the face it leaves by is cast
    and faces back within 30deg (the wall's other side, drafted or not; a ray that leaves by a face at an angle crossed
    a corner, not a wall). Each pair of faces once, at its thinnest; the CNC lints' double-normal chords
    (`cnc_brep.thin_walls`) need parallel faces and so cannot read two drafted ones."""
    best: dict = {}
    for fa in cast:
        for p, n in brep.samples(fa.face):
            start = p - brep.NUDGE * n
            body.rays.Perform(gp_Lin(gp_Pnt(*map(float, start)), gp_Dir(*map(float, -n))), 1e-7,
                              limit + 1.0)
            if not body.rays.IsDone() or body.rays.NbPnt() == 0:
                continue
            i = min(range(1, body.rays.NbPnt() + 1), key=body.rays.WParameter)
            t = body.rays.WParameter(i) + brep.NUDGE
            fb = body.face_of(body.rays.Face(i))
            if t >= limit - 1e-9 or fb is None or fb.index not in cast_ids or fb.index == fa.index:
                continue
            q = start - (t - brep.NUDGE) * n
            m = brep._normal(body, fb.face, q)
            if m is None or float(m @ n) > -OPPOSED:
                continue
            key = (min(fa.index, fb.index), max(fa.index, fb.index))
            if key not in best or t < best[key][0]:
                best[key] = (t, fa, fb, (p + q) / 2)
    return list(best.values())


def _point(brep, f):
    found = brep.samples(f.face)
    return tuple(found[0][0]) if found else None


def _corners(body, cast_ids: set, brep, fillet: float = 0.0) -> list:
    """`[(r, faces, point)]`: each inside corner between cast faces: a concave edge whose faces meet at an angle (r 0),
    a concave cylinder under half a turn (a fillet) with cast faces on both its sides (its radius), and a cast freeform
    face (not a plane, cylinder or cone) that dishes in tighter than `fillet` somewhere (its least concave radius,
    `surfaces.curvature`: a rolling-ball fillet on a curved face, which OCCT makes a B-spline)."""
    from aicad.kernel import surfaces

    out = []
    for f in body.faces:
        if f.kind != "other" or f.index not in cast_ids:
            continue
        if BRepAdaptor_Surface(f.face).GetType() in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone):
            continue
        concave = surfaces.curvature(f.face).concave
        if concave is not None and concave[0] < fillet * (1 - FREEFORM_RADIUS):
            out.append((concave[0], (f.face,), np.array(concave[1])))
    for f in body.faces:
        if f.kind != "cyl" or not f.concave or f.index not in cast_ids:
            continue
        u0, u1, _, _ = BRepTools.UVBounds_s(f.face)
        if abs(u1 - u0) >= math.pi - 1e-6:
            continue  # a round pocket's wall or a bore: not a corner
        neighbours = {r.index for e in brep._edges_of(f.face) for r in brep._adjacent(body.edge_faces, e)}
        if (neighbours - {f.index}) <= cast_ids:
            out.append((f.r, (f.face,), f.centre))
    for edge in body.edges:
        recs = brep._adjacent(body.edge_faces, edge)
        if len(recs) != 2 or not all(r.index in cast_ids for r in recs):
            continue
        curve = BRepAdaptor_Curve(edge)
        mid = brep._v(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2))
        n1, n2 = brep.normal_at(recs[0].face, mid, recs[0]), brep.normal_at(recs[1].face, mid, recs[1])
        if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
            continue  # smooth: a fillet's tangent edge
        if body.inside(mid + 0.01 * n1 - 0.01 * n2) == TopAbs_IN and body.inside(mid + 0.01 * n2 - 0.01 * n1) == TopAbs_IN:
            out.append((0.0, (recs[0].face, recs[1].face), mid))
    return out


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run
