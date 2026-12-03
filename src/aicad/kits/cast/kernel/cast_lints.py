"""The casting lints, on each `cast` part's body as modelled (`local_body`, the part as machined): the faces it casts
are every face but those `Part.machined()` marks and those its `Holes` drill, and those are what the lints read.
The rules are `[cast]`'s (`aicad.profile`), each typical, on its source in `aicad.kits.cast.cast_rules`; the pull direction is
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
  whose radius is under `[cast] fillet`, or a cast freeform face dishing in tighter than it (a fillet on a curved face).
- `cast-hole-tilt` (warning): a `Holes` feature whose holes run a little off the part's axes, more than 0.01deg and
  under 10deg: drilled through a drafted face, a hole takes the face's normal (the vise's nut, first drilled 1.5deg off
  its screw). A larger tilt is taken as meant; drill square through a `Datum.frame`.

Each finding is grouped by its subject, the features (with their pattern instance) behind its faces, not by the line
that made them (`lint_common.subject_key`: two lugs made in one loop are two findings, a pattern's instances one each),
one diagnostic per group, its worst reading and the count; it points at the feature's line and flags every face of the
group, so `allow(code, on=self.<feature>, reason=...)` scopes it, and a corner between two features
`allow(code, on=self.<feature>, with_=self.<other>, reason=...)`."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.kits.cast.cast_rules import AICAD_UNDERCUT, ENGINEERS_EDGE, fillet_citation, wall_citation
from aicad.core.features import _EdgeFeature
from aicad.core.grow import Grow
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey
from aicad.kernel.common import findings_lint
from aicad.kits.machining.kernel.turn_lints import _direction
from aicad.kernel.cnc_brep import _normal_uv, _v
from aicad.kernel.cnc_brep import first_sample as _point

CODES = ("cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt")
TILT = (0.01, 10.0)  # deg: a hole this far off the part's nearest axis was drilled along a drafted face's normal
LEVELS = {"warning": WARNING, "info": INFO}
GROWN_WALL = " (a grown body's: raise its Grow's min_member=, or a Grow.hole's wall=)"
ALONG = math.cos(math.radians(0.5))  # an axis this close to the pull direction runs along it
# OCCT approximates a rolling-ball fillet on a freeform face by a B-spline whose radius reads within about 2% of the
# fillet's (the mouse's 1mm post roots: 0.984 to 1.016 over 9 x 9 samples); a freeform inside corner is read to that
FREEFORM_RADIUS = 0.02


def machined_test(node):
    """`face -> bool`: whether `node`'s part marks the face machined (`Part.machined()`)."""
    from aicad.core.part_joints import allow_covers

    targets = [t for t, _ in node.part.machined_faces]
    table = node.local_body.table.faces

    def machined(face) -> bool:
        return bool(targets) and any(_covers(targets, tag, allow_covers) for tag in table.get(FaceKey(face), ()))

    return machined


def cored_test(node):
    """`face -> bool`: whether `node`'s part names the face a core's (`Part.cored()`): no draft or way out is read for
    it (the tire example)."""
    from aicad.core.part_joints import allow_covers

    targets = [t for t, _, _ in node.part.cored_faces]
    table = node.local_body.table.faces

    def cored(face) -> bool:
        return bool(targets) and any(_covers(targets, tag, allow_covers) for tag in table.get(FaceKey(face), ()))

    return cored


def _covers(targets: list, tag, allow_covers) -> bool:
    """Whether a `cored()` or `machined()` target covers face `tag`: it names the face, or the face is a blend (a
    `Fillet` or `Chamfer`'s `face[a, b]`) between two faces each one names, so a fillet round a core's edges is the
    core's and one between two machined faces is machined, a blend of blends likewise (W4, #47.2)."""
    if any(allow_covers(t, tag) for t in targets):
        return True
    pair = tag.source
    return (isinstance(tag.feature, _EdgeFeature) and isinstance(pair, tuple) and len(pair) == 2
            and all(_covers(targets, side, allow_covers) for side in pair))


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
    from aicad.kernel.lint_common import _face_names, _face_sources, subject_key, unique_faces
    from aicad.process import mechanical_of, project_materials, pull_direction_of

    part = node.part
    names, source = _face_names(node), _face_sources(node)
    body = brep.read(node)
    pull = np.array(pull_direction_of(part, profile).value, float)
    pull = pull / float(np.linalg.norm(pull))
    is_machined = machined_test(node)
    cast = [f for f in body.faces if not f.hole and not is_machined(f.face)]
    cast_ids = {f.index for f in cast}
    is_cored = cored_test(node)
    shaped = [f for f in cast if not is_cored(f.face)]  # the faces the mould's own pieces form: draft and way out
    out = []
    material, project = mechanical_of(part, profile)[0], project_materials(profile)
    table = node.local_body.table.faces

    def _grown(faces) -> bool:  # every face a Grow's: its corners are the Grow's to draw, not a Fillet's
        return bool(faces) and all(any(isinstance(t.feature, Grow) for t in table.get(FaceKey(f), ()))
                                   for f in faces)

    def faces_text(faces) -> str:
        return " and ".join(dict.fromkeys(names(f) for f in faces))

    def flags_of(faces):  # what groups readings: their subject, the features (and instances) behind the faces
        return subject_key(source.flags(*faces))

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

    least = float(profile.settings("cast").draft.value)
    # cast-draft
    found = []
    for f in shaped:
        draft = _draft(f, pull)
        if draft is not None and draft < least - 1e-6:
            found.append((flags_of([f.face]), (draft, f)))
    for group in grouped(found):
        draft, f = min(group, key=lambda g: g[0])
        faces = [g[1].face for g in group]
        many = f" ({len(group)} faces)" if len(group) > 1 else ""
        out.append(diag("warning", "cast-draft",
                        f"{faces_text(faces)}{many}: {draft:.3g}deg of draft to the pull direction "
                        f"{_direction(pull)}, under [cast] draft {least:g}deg ({ENGINEERS_EDGE.title}: 2deg standard, "
                        f"about 1deg the least); fix: Draft(faces, {max(least, 1.0):g}*deg, neutral=...) on the "
                        f"faces the mould forms, or self.machined(...) on those machined after casting",
                        faces, measured=f"{draft:.3g}deg", expected=f">= {least:g}deg",
                        location=_point(brep, f)))
    # cast-undercut
    found = []
    for f in shaped:
        if _undercut(body, f, pull, brep):
            found.append((flags_of([f.face]), f))
    for group in grouped(found):
        faces = [f.face for f in group]
        many = f"these {len(group)} faces" if len(group) > 1 else "it"
        out.append(diag("warning", "cast-undercut",
                        f"{faces_text(faces)}: a two-part mould drawn along {_direction(pull)} cannot form {many}: "
                        f"rays from it along its way out of the mould meet the part ({AICAD_UNDERCUT.title}); fix: "
                        f"open it to the pull direction, machine it (self.machined(...)), name the core that forms it "
                        f"(self.cored(..., core=\"sand core\")), or allow('cast-undercut', on=..., reason=...) naming "
                        f"the loose piece",
                        faces, measured="blocked", expected="drawn with the cope or the drag",
                        location=_point(brep, group[0])))
    # cast-thin-wall
    limit = float(profile.settings("cast").min_wall.value)
    found = []
    for t, fa, fb, mid in _walls(body, cast, cast_ids, limit, brep):
        found.append((flags_of([fa.face, fb.face]), (t, fa, fb, mid)))
    for group in grouped(found):
        t, fa, fb, mid = min(group, key=lambda g: g[0])
        faces = [fa.face, fb.face]
        many = f" ({len(group)} walls)" if len(group) > 1 else ""
        out.append(diag("warning", "cast-thin-wall",
                        f"{faces_text(faces)}{many}: a {t:.3g}mm cast wall, under [cast] min_wall {limit:g}mm "
                        f"({wall_citation(material, project)}); fix: thicken it{GROWN_WALL if _grown(faces) else ''}, or allow('cast-thin-wall', "
                        f"on=..., reason=...) with the foundry's own figure",
                        unique_faces(f for g in group for f in (g[1].face, g[2].face)), measured=f"{t:.3g}mm",
                        expected=f">= {limit:g}mm", location=mid))
    # cast-hole-tilt
    for feature, tilt in _tilted_holes(node):
        faces = [f.face for f in body.faces if f.hole and any(t.feature is feature for t in
                                                              node.local_body.table.faces.get(FaceKey(f.face), ()))]
        name = getattr(feature, "name", None) or "a Holes feature"
        out.append(diag("warning", "cast-hole-tilt",
                        f"{faces_text(faces) if faces else name}: drilled {tilt:.3g}deg off the part's nearest axis: "
                        f"through a drafted face, a hole takes the face's normal; fix: drill it through a "
                        f"Datum.frame(at=..., normal=...) square to the axis, or allow('cast-hole-tilt', on=..., "
                        f"reason=...) where the tilt is meant",
                        faces, measured=f"{tilt:.3g}deg", expected=f"0deg or >= {TILT[1]:g}deg"))
    # cast-inside-corner
    fillet = float(profile.settings("cast").fillet.value)
    found = []
    for r, faces, point in _corners(body, cast_ids, brep, fillet):
        if r < fillet - 1e-6:
            found.append((flags_of(list(faces)), (r, faces, point)))
    for group in grouped(found):
        r, faces, point = min(group, key=lambda g: g[0])
        many = f" ({len(group)} corners)" if len(group) > 1 else ""
        what = "a sharp inside corner" if r <= 1e-9 else f"an inside corner of r {r:.3g}mm"
        out.append(diag("warning", "cast-inside-corner",
                        f"{faces_text(faces)}{many}: {what}, under [cast] fillet {fillet:g}mm "
                        f"({fillet_citation(material, project)}): the metal shrinks and cracks there; fix: "
                        + (f"a grown body draws its inside corners at its rules' inside radius: give the Grow "
                           f"round={fillet:g}*mm (or more), or allow('cast-inside-corner', on=..., with_=..., reason=...) naming the "
                           f"features that meet there"
                           if _grown(faces) else
                           f"Fillet({fillet:g}*mm, edges_between=(a, b)), or allow('cast-inside-corner', on=a, with_=b, "
                           f"reason=...)"),
                        unique_faces(f for g in group for f in g[1]), measured=f"r {r:.3g}mm",
                        expected=f"r >= {fillet:g}mm", location=point))
    return out


def _tilted_holes(node) -> list:
    """`[(feature, tilt_deg)]`: each `Holes` feature of `node`'s part whose most tilted hole runs `TILT` off the
    part's nearest axis."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import hole_axes

    out = []
    for feature in (f for f in node.part.features if isinstance(f, Holes)):
        worst = 0.0
        for a in hole_axes(node, feature):
            d = np.array(a.direction, float)
            d = d / float(np.linalg.norm(d))
            worst = max(worst, math.degrees(math.acos(min(1.0, float(np.max(np.abs(d)))))))
        if TILT[0] < worst < TILT[1]:
            out.append((feature, worst))
    return out


def _draft(f, pull) -> float | None:
    """The draft (deg) of cast face record `f` to `pull`, where it has one to read: a plane's angle to the pull
    direction (0 for an upright wall; a plane facing along it, 90deg, reads none), a cylinder's or a cone's on an axis
    along it (0, and a cone's half angle); None for anything else (a cylinder across the pull parts at its equator)."""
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
    for f in body.faces:  # a drafted fillet: a concave cone under half a turn, read at its least radius
        if f.kind != "other" or f.index not in cast_ids:
            continue
        s = BRepAdaptor_Surface(f.face)
        if s.GetType() != GeomAbs_Cone:
            continue
        got = _concave_cone(f.face, s)
        if got is None:
            continue
        neighbours = {r.index for e in brep._edges_of(f.face) for r in brep._adjacent(body.edge_faces, e)}
        if (neighbours - {f.index}) <= cast_ids:
            out.append((got[0], (f.face,), got[1]))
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


def _concave_cone(face, s) -> tuple | None:
    """`(least radius, point)` of a cone face that is concave (its axis on the material's outside: a drafted
    fillet) and spans under half a turn (a bore or a round pocket's wall spans more: not a corner); else None."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    if abs(u1 - u0) >= math.pi - 1e-6:
        return None
    cone = s.Cone()
    axis, apex = _v(cone.Axis().Direction()), _v(cone.Axis().Location())
    p, nn = _normal_uv(face, (u0 + u1) / 2, (v0 + v1) / 2)
    if nn is None:
        return None
    radial = p - apex - float((p - apex) @ axis) * axis
    if float(nn @ radial) >= 0:
        return None
    ends = [(cone.RefRadius() + v * math.sin(cone.SemiAngle()), v) for v in (v0, v1)]
    r, v = min(ends)
    return r, _v(s.Value((u0 + u1) / 2, v))


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A cast part's BOM blank (`aicad.process.Process.blank`): its size in its shop frame, sand cast."""
    return text if frame is None else text + ", sand cast (castings.md)"
