"""The lints every formed part shares (a casting, a moulding, a forging), read by one `Formed` a part: its faces but those
a later step takes to size (`aicad.steps`), each against the piece that forms it (`aicad.formed.kernel.pieces`). The limits
are the process's own settings (`[cast] draft`), the citations and the fixes its kit's (`Words`).

- `<process>-draft`: a face with less draft than `draft` to the piece that draws it: its least reading over its
  samples of asin(n . d), the angle between the face and the piece's way out (0 for a wall standing along it, negative
  for one leaning back over it).
- `<process>-undercut`: a face no piece can draw: at some sample it leans back from its piece's way out, or a ray from it
  along that way meets the part.
- `<process>-thin-wall`: a wall under `min_wall`, read by rays from each formed face into the material to the formed face
  facing back that they leave by (`walls`: drafted walls are not parallel, so the CNC lints' double-normal chords
  cannot read them); a wall a machined face or a hole bounds is the machinist's.
- `<process>-inside-corner`: a sharp inside corner between two formed faces, or a fillet between them under `fillet`
  (`corners`).

Faces `Part.cored()` names are a core's: no draft or way out is read for them. Each finding is grouped by its subject,
the features (with their pattern instance) behind its faces, not by the line that made them (`lint_common.subject_key`: two
lugs made in one loop are two findings, a pattern's instances one each): one diagnostic a group, its worst reading and
the count, flagging every face of the group, so `allow(code, on=self.<feature>, reason=...)` scopes it."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.diagnostics import WARNING, Diagnostic
from aicad.formed.kernel.pieces import actions_test, readings
from aicad.formed.mould import mould_of
from aicad.kernel import cnc_brep as brep
from aicad.kernel.cnc_brep import _normal_uv, _v, first_sample
from aicad.kernel.lint_common import _face_names, _face_sources, subject_key, unique_faces
from aicad.kernel.made import Made, cored_test

# OCCT approximates a rolling-ball fillet on a freeform face by a B-spline whose radius reads within about 2% of the
# fillet's (the mouse's 1mm post roots: 0.984 to 1.016 over 9 x 9 samples); a freeform inside corner is read to that
FREEFORM_RADIUS = 0.02


@dataclass(frozen=True)
class Words:
    """What a process's findings say of a rule: its `source` and the `fix`, each words, or for a fix that depends on the
    faces, a function of them."""

    source: str
    fix: object

    def fix_for(self, faces) -> str:
        return self.fix(faces) if callable(self.fix) else self.fix


class Formed:
    """`node`'s part as `process` (its settings' section) forms it, in `what` ("two-plate mould"). `skip(rec)`: the face
    records its kit reads otherwise (a core pin's hole, an insert's)."""

    def __init__(self, node, profile, process: str, what: str, skip=lambda rec: False):
        self.node, self.part, self.process, self.what = node, node.part, process, what
        self.settings = profile.settings(process)
        self.body, self.made = brep.read(node), Made(node, profile)
        self.mould = mould_of(node.part, profile).value
        self._names, self._source = _face_names(node), _face_sources(node)
        self.faces = [f for f in self.body.faces if not self.made.later(f.face) and not skip(f)]
        self.ids = {f.index for f in self.faces}
        cored = cored_test(node)
        self.shaped = [f for f in self.faces if not cored(f.face)]  # what the mould's own pieces form
        self.action_of = actions_test(node, self.mould)

    # --- findings ---------------------------------------------------------------------------------------------------

    def text(self, faces) -> str:
        return " and ".join(dict.fromkeys(self._names(f) for f in faces))

    def subject(self, faces) -> frozenset:
        """What groups readings: the features (and instances) behind the faces."""
        return subject_key(self._source.flags(*faces))

    def grouped(self, found) -> list:
        """The readings of `[(key, reading)]`, one list a key, in order."""
        groups: dict = {}
        for key, reading in found:
            groups.setdefault(key, []).append(reading)
        return list(groups.values())

    def diag(self, code, message, faces, level=WARNING, **kw) -> Diagnostic:
        if kw.get("location") is not None:
            kw["location"] = tuple(float(c) for c in kw["location"])
        return Diagnostic(level, code, self.part.path, message,
                          source=self._source(*faces) if faces else self.part._source,
                          flags=self._source.flags(*faces) if faces else frozenset(), **kw)

    # --- the shared lints -------------------------------------------------------------------------------------------

    def drawn(self, draft: Words, undercut: Words, way_of=None) -> list[Diagnostic]:
        """`<process>-draft` and `<process>-undercut`. `way_of(face)`: a face's own `(way, piece, clears)`, the part's
        slides' and lifters' by default."""
        by_index = {f.index: f for f in self.shaped}
        read = readings(self.body, self.shaped, self.mould, brep, way_of or self.action_of)
        mould, least, out = self.mould.describe(self.what), float(self.settings.draft.value), []
        found = [(self.subject([by_index[i].face]), (d, by_index[i], piece)) for i, (d, _, piece) in read.items()
                 if d is not None and d < least - 1e-6]
        for group in self.grouped(found):
            angle, f, piece = min(group, key=lambda g: g[0])
            faces = [g[1].face for g in group]
            many = f" ({len(group)} faces)" if len(group) > 1 else ""
            out.append(self.diag(f"{self.process}-draft",
                                 f"{self.text(faces)}{many}: {angle:.3g}deg of draft to {piece} of {mould}, under "
                                 f"[{self.process}] draft {least:g}deg ({draft.source}); fix: {draft.fix_for(faces)}",
                                 faces, measured=f"{angle:.3g}deg", expected=f">= {least:g}deg",
                                 location=first_sample(brep, f)))
        found = [(self.subject([by_index[i].face]), (by_index[i], piece)) for i, (_, blocked, piece) in read.items()
                 if blocked]
        for group in self.grouped(found):
            faces = [g[0].face for g in group]
            many = f"these {len(group)} faces" if len(group) > 1 else "it"
            out.append(self.diag(f"{self.process}-undercut",
                                 f"{self.text(faces)}: {mould} cannot draw {many}: it leans back from {group[0][1]}'s "
                                 f"way out, or a ray along it meets the part ({undercut.source}); fix: "
                                 f"{undercut.fix_for(faces)}", faces, measured="blocked",
                                 expected=f"drawn by a piece of the {self.what}",
                                 location=first_sample(brep, group[0][0])))
        return out

    def thin_walls(self, words: Words) -> list[Diagnostic]:
        """`<process>-thin-wall`."""
        limit, out = float(self.settings.min_wall.value), []
        found = [(self.subject([fa.face, fb.face]), (t, fa, fb, mid))
                 for t, fa, fb, mid in walls(self.body, self.faces, self.ids, limit, brep)]
        for group in self.grouped(found):
            t, fa, fb, mid = min(group, key=lambda g: g[0])
            faces = [fa.face, fb.face]
            many = f" ({len(group)} walls)" if len(group) > 1 else ""
            out.append(self.diag(f"{self.process}-thin-wall",
                                 f"{self.text(faces)}{many}: a wall of {t:.3g}mm, under [{self.process}] min_wall "
                                 f"{limit:g}mm ({words.source}); fix: {words.fix_for(faces)}",
                                 unique_faces(f for g in group for f in (g[1].face, g[2].face)), measured=f"{t:.3g}mm",
                                 expected=f">= {limit:g}mm", location=mid))
        return out

    def inside_corners(self, words: Words) -> list[Diagnostic]:
        """`<process>-inside-corner`."""
        fillet, out = float(self.settings.fillet.value), []
        found = [(self.subject(list(faces)), (r, faces, point))
                 for r, faces, point in corners(self.body, self.ids, brep, fillet) if r < fillet - 1e-6]
        for group in self.grouped(found):
            r, faces, point = min(group, key=lambda g: g[0])
            many = f" ({len(group)} corners)" if len(group) > 1 else ""
            what = "a sharp inside corner" if r <= 1e-9 else f"an inside corner of r {r:.3g}mm"
            out.append(self.diag(f"{self.process}-inside-corner",
                                 f"{self.text(faces)}{many}: {what}, under [{self.process}] fillet {fillet:g}mm "
                                 f"({words.source}); fix: {words.fix_for(faces)}",
                                 unique_faces(f for g in group for f in g[1]), measured=f"r {r:.3g}mm",
                                 expected=f"r >= {fillet:g}mm", location=point))
        return out


OPPOSED = math.cos(math.radians(30))  # a wall's far face turns this near to square against its near one


def walls(body, faces, ids: set, limit: float, brep) -> list:
    """`[(thickness, fa, fb, mid)]`: each wall thinner than `limit` (mm), read by rays: from each sample of a
    formed face (3 x 3) into the material along its inward normal to where it leaves, when the face it leaves by is one
    and faces back within 30deg (the wall's other side, drafted or not; a ray that leaves by a face at an angle crossed
    a corner, not a wall). Each pair of faces once, at its thinnest; the CNC lints' double-normal chords
    (`cnc_brep.thin_walls`) need parallel faces and so cannot read two drafted ones."""
    best: dict = {}
    for fa in faces:
        for p, n in brep.samples(fa.face):
            start = p - brep.NUDGE * n
            body.rays.Perform(gp_Lin(gp_Pnt(*map(float, start)), gp_Dir(*map(float, -n))), 1e-7,
                              limit + 1.0)
            if not body.rays.IsDone() or body.rays.NbPnt() == 0:
                continue
            i = min(range(1, body.rays.NbPnt() + 1), key=body.rays.WParameter)
            t = body.rays.WParameter(i) + brep.NUDGE
            fb = body.face_of(body.rays.Face(i))
            if t >= limit - 1e-9 or fb is None or fb.index not in ids or fb.index == fa.index:
                continue
            q = start - (t - brep.NUDGE) * n
            m = brep._normal(body, fb.face, q)
            if m is None or float(m @ n) > -OPPOSED:
                continue
            key = (min(fa.index, fb.index), max(fa.index, fb.index))
            if key not in best or t < best[key][0]:
                best[key] = (t, fa, fb, (p + q) / 2)
    return list(best.values())


def corners(body, ids: set, brep, fillet: float = 0.0) -> list:
    """`[(r, faces, point)]`: each inside corner between the formed faces `ids`: a concave edge whose faces meet at an angle (r 0),
    a concave cylinder under half a turn (a fillet) with formed faces on both its sides (its radius), and a freeform
    face (not a plane, cylinder or cone) that dishes in tighter than `fillet` somewhere (its least concave radius,
    `surfaces.curvature`: a rolling-ball fillet on a curved face, which OCCT makes a B-spline)."""
    from aicad.kernel import surfaces

    out = []
    for f in body.faces:
        if f.kind != "other" or f.index not in ids:
            continue
        if BRepAdaptor_Surface(f.face).GetType() in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone):
            continue
        concave = surfaces.curvature(f.face).concave
        if concave is not None and concave[0] < fillet * (1 - FREEFORM_RADIUS):
            out.append((concave[0], (f.face,), np.array(concave[1])))
    for f in body.faces:  # a drafted fillet: a concave cone under half a turn, read at its least radius
        if f.kind != "other" or f.index not in ids:
            continue
        s = BRepAdaptor_Surface(f.face)
        if s.GetType() != GeomAbs_Cone:
            continue
        got = _concave_cone(f.face, s)
        if got is None:
            continue
        neighbours = {r.index for e in brep._edges_of(f.face) for r in brep._adjacent(body.edge_faces, e)}
        if (neighbours - {f.index}) <= ids:
            out.append((got[0], (f.face,), got[1]))
    for f in body.faces:
        if f.kind != "cyl" or not f.concave or f.index not in ids:
            continue
        u0, u1, _, _ = BRepTools.UVBounds_s(f.face)
        if abs(u1 - u0) >= math.pi - 1e-6:
            continue  # a round pocket's wall or a bore: not a corner
        neighbours = {r.index for e in brep._edges_of(f.face) for r in brep._adjacent(body.edge_faces, e)}
        if (neighbours - {f.index}) <= ids:
            out.append((f.r, (f.face,), f.centre))
    for edge in body.edges:
        recs = brep._adjacent(body.edge_faces, edge)
        if len(recs) != 2 or not all(r.index in ids for r in recs):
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
