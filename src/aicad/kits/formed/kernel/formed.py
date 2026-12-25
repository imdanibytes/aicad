"""The lints every formed part shares (a casting, a moulding, a forging), read by one `Formed` a part: its faces but those
a later step takes to size (`aicad.steps`), each against the piece that forms it (`aicad.kits.formed.kernel.pieces`). The limits
are the process's own settings (`[cast] draft`), the citations and the fixes its kit's (`Words`).

- `<process>-draft`: a face with less draft than `draft` to the piece that draws it: its least reading over its
  samples of asin(n . d), the angle between the face and the piece's way out (0 for a wall standing along it, negative
  for one leaning back over it).
- `<process>-undercut`: a face no piece can draw: at some sample it leans back from its piece's way out, or a ray from it
  along that way meets the part.
- `<process>-thin-wall`: a wall under `min_wall`, read by rays from each formed face into the material to the formed face
  facing back that they leave by (`walls`: drafted walls are not parallel, so the CNC lints' double-normal chords
  cannot read them); a wall a machined face or a hole bounds is the machinist's.
- `<process>-outside-corner`: a sharp outside corner one piece forms, or a round under `corner` (`outside_corners`); the
  parting line's own edge stays sharp.
- `<process>-closed-pocket` (an error): a pocket inside the metal that no formed or machined face reaches from outside
  (`closed_pockets`): its core has nothing to stand on and can't be got out again. A hole drilled into it later doesn't help.
- `<process>-inside-corner`: a sharp inside corner between two formed faces, or a fillet between them under `fillet`
  (`corners`).

Faces `Part.cored()` names are a core's: no draft or way out is read for them. Each finding is grouped by its subject,
the features (with their pattern instance) behind its faces, not by the line that made them (`lint_common.subject_key`: two
lugs made in one loop are two findings, a pattern's instances one each): one diagnostic a group, its worst reading and
the count, flagging every face of the group, so `allow(code, on=self.<feature>, reason=...)` scopes it."""
import math
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.kernel.common import compound, xyz_array
from aicad.core.boolean import Cut
from aicad.diagnostics import ERROR, WARNING, Diagnostic
from aicad.kits.formed.kernel.pieces import actions_test, readings
from aicad.kits.formed.mould import mould_of
from aicad.kernel import cnc_brep as brep
from aicad.kernel.cnc_brep import first_sample, normal_uv
from aicad.kernel.faces import FaceKey, bounds, edges_of, faces_of, signed_volume
from aicad.kernel.lint_common import face_names, face_sources, subject_key, unique_faces
from aicad.kernel.made import Made, cored_test
from aicad.kernel.surfaces import acute_edges

# OCCT approximates a rolling-ball fillet on a freeform face by a B-spline whose radius reads within about 2% of the
# fillet's (the mouse's 1mm post roots: 0.984 to 1.016 over 9 x 9 samples); a freeform inside corner is read to that
FREEFORM_RADIUS = 0.02
# and a tapered freeform wall's by a surface whose angle ripples about the taper: read all over, the engine's grown mounts'
# pockets, drawn at 1deg, are under 0.99deg on 7% of their walls and under 0.95deg on 1%, its cam caps' sides 0.951 to
# 1.048deg; a draft is read to that
DRAFT_READS = 0.05  # deg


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
        self._names, self._source = face_names(node), face_sources(node)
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
        mould, least, out = self.mould.describe(self.what), float(self.settings.draft.value), []
        read = readings(self.body, self.shaped, self.mould, brep, least - DRAFT_READS, way_of or self.action_of)
        found = [(self.subject([by_index[i].face]), (d, at, by_index[i], piece)) for i, (d, at, _, piece) in read.items()
                 if d is not None]
        for group in self.grouped(found):
            angle, at, _, piece = min(group, key=lambda g: g[0])
            faces = [g[2].face for g in group]
            many = f" ({len(group)} faces)" if len(group) > 1 else ""
            out.append(self.diag(f"{self.process}-draft",
                                 f"{self.text(faces)}{many}: {angle:.3g}deg of draft to {piece} of {mould}, under "
                                 f"[{self.process}] draft {least:g}deg ({draft.source}); fix: {draft.fix_for(faces)}",
                                 faces, measured=f"{angle:.3g}deg", expected=f">= {least:g}deg", location=at))
        found = [(self.subject([by_index[i].face]), (by_index[i], piece)) for i, (_, _, blocked, piece) in read.items()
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
            shown = f"a wall of {t:.3g}mm" if t else f"a sharp edge, 0mm at its end (its faces meet under {SHARP}deg)"
            out.append(self.diag(f"{self.process}-thin-wall",
                                 f"{self.text(faces)}{many}: {shown}, under [{self.process}] min_wall "
                                 f"{limit:g}mm ({words.source}); fix: {words.fix_for(faces)}",
                                 unique_faces(f for g in group for f in (g[1].face, g[2].face)), measured=f"{t:.3g}mm",
                                 expected=f">= {limit:g}mm", location=mid))
        return out

    def closed_pockets(self, words: Words) -> list[Diagnostic]:
        """`<process>-closed-pocket`. One the assembly cuts round what is set into the part (a tire's plies) needs no core:
        those parts fill it, and `internal-void` names the cut."""
        out, tags = [], self.node.local_body.table.faces
        drilled = [f for f in faces_of(self.node.local_body.shape) if self.made.stock(f) is None]
        for pocket in closed_pockets(self.node.local_body.shape, drilled):
            if all(any(isinstance(t.feature, Cut) for t in tags.get(FaceKey(f), ())) for f in pocket):
                continue
            low, high = _box(pocket)
            said = " x ".join(f"{s:.3g}" for s in high - low)
            out.append(self.diag(f"{self.process}-closed-pocket",
                                 f"{self.text(pocket)}: a pocket {said}mm shut inside the part as it is formed: "
                                 f"{words.source}; fix: {words.fix_for(pocket)}", pocket, level=ERROR, measured="shut",
                                 expected="open to the outside", location=(low + high) / 2))
        return out

    def inside_corners(self, words: Words) -> list[Diagnostic]:
        """`<process>-inside-corner`."""
        fillet = float(self.settings.fillet.value)
        return self._corners("inside", "fillet", fillet, corners(self.body, self.ids, brep, fillet), words)

    def outside_corners(self, words: Words) -> list[Diagnostic]:
        """`<process>-outside-corner`."""
        least, ids = float(self.settings.corner.value), {f.index for f in self.shaped}
        return self._corners("outside", "corner", least,
                             outside_corners(self.body, self.shaped, ids, self.mould, brep, least), words)

    def _corners(self, side: str, setting: str, least: float, read: list, words: Words) -> list[Diagnostic]:
        out = []
        found = [(self.subject(list(faces)), (r, faces, point)) for r, faces, point in read if r < least - 1e-6]
        for group in self.grouped(found):
            r, faces, point = min(group, key=lambda g: g[0])
            many = f" ({len(group)} corners)" if len(group) > 1 else ""
            what = f"a sharp {side} corner" if r <= 1e-9 else f"an {side} corner of r {r:.3g}mm"
            out.append(self.diag(f"{self.process}-{side}-corner",
                                 f"{self.text(faces)}{many}: {what}, under [{self.process}] {setting} {least:g}mm "
                                 f"({words.source}); fix: {words.fix_for(faces)}",
                                 unique_faces(f for g in group for f in g[1]), measured=f"r {r:.3g}mm",
                                 expected=f"r >= {least:g}mm", location=point))
        return out


def closed_pockets(shape, drilled: list) -> list[list]:
    """The faces of each pocket shut inside the body `shape` before its holes, the faces `drilled`, were made: the skins the
    other faces make, joined edge to edge, that bound a negative volume (OpenCascade reads it from the skin's own middle, so a
    hole left out of it changes it little): their faces look inwards, out of the metal round them."""
    later = {FaceKey(f) for f in drilled}
    faces = [f for f in faces_of(shape) if FaceKey(f) not in later]
    by_edge: dict = {}
    for i, f in enumerate(faces):
        for e in edges_of(f):
            by_edge.setdefault(FaceKey(e), []).append(i)
    pairs = [(some[0], i) for some in by_edge.values() for i in some[1:]]
    a, b = np.array(pairs, int).reshape(-1, 2).T
    n, skin = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(faces), len(faces))))
    skins = [[f for f, k in zip(faces, skin) if k == i] for i in range(n)]
    return [s for s in skins if len(skins) > 1 and signed_volume(compound(s)) < 0]


def _box(faces) -> tuple[np.ndarray, np.ndarray]:
    """The low and high corners of the box round `faces`."""
    boxes = np.array([bounds(f) for f in faces])
    return boxes[:, :3].min(axis=0), boxes[:, 3:].max(axis=0)


FACING = math.sin(math.radians(0.5))  # a normal this near square to the pull faces neither way
SHARP = 30  # deg: a wall's far face turns this near to square against its near one; two that meet nearer, a knife edge
OPPOSED = math.cos(math.radians(SHARP))


def walls(body, faces, ids: set, limit: float, brep) -> list:
    """`[(thickness, fa, fb, mid)]`: each wall thinner than `limit` (mm), read by rays: from each sample of a
    formed face (3 x 3) into the material along its inward normal to where it leaves, when the face it leaves by is one
    and faces back within 30deg (the wall's other side, drafted or not; a ray that leaves by a face at an angle crossed
    a corner, not a wall); 0 where two of them meet at a knife edge. Each pair of faces once, at its thinnest; the CNC lints' double-normal chords
    (`cnc_brep.thin_walls`) need parallel faces and so cannot read two drafted ones."""
    best: dict = {}
    for _, a, b, mid in acute_edges(body.shape, SHARP):
        fa, fb = body.face_of(a), body.face_of(b)
        if fa.index in ids and fb.index in ids:
            best[min(fa.index, fb.index), max(fa.index, fb.index)] = (0.0, fa, fb, mid)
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
    out += [(0.0, faces, mid) for faces, mid, concave in _sharp_edges(body, ids, brep) if concave]
    return out


def outside_corners(body, faces, ids: set, mould, brep, radius: float) -> list:
    """`[(r, faces, point)]`: each outside corner between the formed faces `ids` that one piece of `mould` forms: a sharp
    edge (r 0), or a convex cylinder of under half a turn (a round) under `radius`. An edge between a face drawn along the
    pull and one drawn against it is the parting line, which stays sharp."""
    pull = np.array(mould.pull, float)

    def halves(recs, at) -> set:
        ns = [brep.normal_at(r.face, at, r) for r in recs]
        return {1 if float(n @ pull) > FACING else -1 if float(n @ pull) < -FACING else 0 for n in ns if n is not None}

    out = [(0.0, tuple(r.face for r in recs), mid) for recs, mid, concave in _sharp_edges(body, ids, brep, records=True)
           if not concave and not {1, -1} <= halves(recs, mid)]
    for f in faces:
        if f.kind != "cyl" or f.concave or f.r >= radius - 1e-6:
            continue
        u0, u1, _, _ = BRepTools.UVBounds_s(f.face)
        if abs(u1 - u0) < math.pi - 1e-6:
            out.append((f.r, (f.face,), first_sample(brep, f)))
    return out


def _sharp_edges(body, ids: set, brep, records: bool = False):
    """Each edge between two of the faces `ids` that meet at an angle, not smoothly: `(its faces, its middle, whether it is
    an inside corner)`, the faces as `body`'s records with `records`."""
    for edge in body.edges:
        recs = brep._adjacent(body.edge_faces, edge)
        if len(recs) != 2 or not all(r.index in ids for r in recs):
            continue
        curve = BRepAdaptor_Curve(edge)
        mid = xyz_array(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2))
        n1, n2 = brep.normal_at(recs[0].face, mid, recs[0]), brep.normal_at(recs[1].face, mid, recs[1])
        if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
            continue  # smooth: a fillet's tangent edge
        concave = all(body.inside(mid + 0.01 * a - 0.01 * b) == TopAbs_IN for a, b in ((n1, n2), (n2, n1)))
        yield tuple(recs) if records else tuple(r.face for r in recs), mid, concave


def _concave_cone(face, s) -> tuple | None:
    """`(least radius, point)` of a cone face that is concave (its axis on the material's outside: a drafted
    fillet) and spans under half a turn (a bore or a round pocket's wall spans more: not a corner); else None."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    if abs(u1 - u0) >= math.pi - 1e-6:
        return None
    cone = s.Cone()
    axis, apex = xyz_array(cone.Axis().Direction()), xyz_array(cone.Axis().Location())
    p, nn = normal_uv(face, (u0 + u1) / 2, (v0 + v1) / 2)
    if nn is None:
        return None
    radial = p - apex - float((p - apex) @ axis) * axis
    if float(nn @ radial) >= 0:
        return None
    ends = [(cone.RefRadius() + v * math.sin(cone.SemiAngle()), v) for v in (v0, v1)]
    r, v = min(ends)
    return r, xyz_array(s.Value((u0 + u1) / 2, v))
