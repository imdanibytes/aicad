"""The moulding lints, on each `mould` part's body: the faces it moulds are every face but those its `Holes` drill (a
core pin's: read by `mould-core-pin`), those `Part.machined()` marks (cut after moulding) and those an assembly's `Cut`
made by a part set into it (a tire's belts and plies, an insert moulded in), where it meets that part. The rules are
`[mould]`'s (`aicad.profile`), each typical, on its source in `aicad.kits.mould.mould_rules`; the mould is the part's own
(`aicad.kits.formed.mould.mould_of`: a `Mould.segmented(...)` or `Mould.two_plate(...)`, else a two-plate mould along `[mould]
pull_direction`).

Each face is read against the piece of its mould that forms it, and the four lints every formed process shares are read as
`aicad.kits.formed.kernel.formed` says:

- `mould-draft`, `mould-undercut`, `mould-thin-wall`, `mould-inside-corner` (warnings): rubber tears from a sharp corner. A core
  pin across the pull that no `mould_slide()` draws is a `mould-undercut` too.
- `mould-closed-pocket` (error), shared too: a pocket shut inside the part as moulded: no piece of the mould can be in it.
- `mould-core-pin` (warning, mould tooling 2026-10-28): a hole a core pin forms (a `Holes` hole not machined, or
  another bore of a two-plate moulding: a concave cylinder or cone a full turn round) deeper than
  `mould_rules.ENVALIOR_HOLES` allows (blind 3 x its diameter, 2 x under 5mm; through twice that), or a `Holes`
  hole's pin (straight: no draft) under `[mould] draft`.
- `mould-sink` (warning): a rib or boss standing on a wall, thicker than `[mould] sink` (0.6) times the wall
  (`mould_rules.FABCON_IM`): the face opposite sinks. Read at each inside corner where a face stands on a wall that
  runs on past it (`_junctions`: a T, not an L corner): t across the standing feature a little above the corner, T
  through the wall a little beside it. A boss whose pilot stops short of its root reads its whole width there.
- `mould-rib` (warning): a `Rib` taller than 3 times the wall it stands on, or thinner than 0.4 times it (Fabcon).
- `mould-boss-sink` (info, hardware spec §5): a thread-forming screw's boss (a `hole.pilot(..., wall=)` naming the
  nominal wall it stands on) whose wall round its pilot, read by rays as the `pilot wall` check reads it (its
  thinnest), is over `SINK_SHARE` (60%) of that wall: it sinks on the face behind it
  (`aicad.parts.plastic_screw_data.SINK`). EJOT's boss (2·d in ABS) is often thicker than that on a thin wall: core it
  round the screw, or stand it off the wall on ribs.

Each finding is grouped by its subject, the features (with their pattern instance) behind its faces, not by the line
that made them (`lint_common.subject_key`), one diagnostic per group, its worst reading and the count; it points at the
feature's line and flags every face of the group, so `allow(code, on=self.<feature>, reason=...)` scopes it."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.diagnostics import Diagnostic
from aicad.kits.formed.kernel.formed import Formed, Words
from aicad.kits.formed.kernel.pieces import dir_text
from aicad.kernel import cnc_brep as brep
from aicad.kernel.made import cored_test
from aicad.kernel.faces import FaceKey
from aicad.kits.mould.mould_rules import AICAD_PIECES, ENVALIOR_HOLES, FABCON_RULES as FABCON_IM, PIN_BLIND, PIN_SMALL, RIB_TALL, RIB_THIN, cited
from aicad.kits.mould.rib import Rib
from aicad.kernel.common import findings_lint
from aicad.traits import has
from aicad.kernel.cnc_brep import first_sample as _point

CODES = ("mould-draft", "mould-undercut", "mould-closed-pocket", "mould-thin-wall", "mould-inside-corner", "mould-core-pin", "mould-sink",
         "mould-rib", "mould-boss-sink")
ALONG = math.cos(math.radians(0.5))  # a pin's axis this near the pull runs along it
PROBE = 0.5  # mm: how far past a corner (and past its fillet) the sink rays cross the standing feature and the wall
SAME_WALL = 1.5  # x a wall's thickness: material deeper than this is not that wall running on
SQUARE = 0.5  # |nA . nB| under this: a face standing on a wall (within 60deg of square)


def findings(node, profile) -> list[Diagnostic]:
    """Every moulding finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_mould_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_mould_findings"] = (profile, found)
    return found


def _made(node, profile) -> list[Diagnostic]:
    from aicad.process import material_of

    cite = cited(material_of(node.part, profile, strict=False).value)
    inserted, is_cored = _inserted_test(node), cored_test(node)
    formed = Formed(node, profile, "mould", "two-plate mould", skip=lambda f: f.hole or inserted(f.face))
    body, acted = formed.body, formed.action_of
    bores = _bores(node, body, formed.mould, formed.made.later, is_cored, inserted)
    pins = _pin_ways(body, bores, brep)

    def way_of(face):  # a slide's or lifter's, else a core pin's (a moulded bore's faces)
        return acted(face) or pins.get(FaceKey(face))

    out = formed.drawn(
        Words(f"{cite['draft']}: 0.5deg the least, 2deg in most situations",
              "draft the face toward the piece's way out (a taper=, a drafted sketch), or name the core that forms it "
              "(self.cored(...))"),
        Words(AICAD_PIECES.title,
              "open it to the piece's way out, name the side action or lifter that forms it (self.mould_slide(..., "
              "toward=...), self.mould_lifter(..., toward=...)) or the core (self.cored(..., core=\"bladder\")), or "
              "allow('mould-undercut', on=..., reason=...) naming the elastomer's give"), way_of)
    out += formed.closed_pockets(Words(
        "no piece of the mould can form it and come out",
        "open it to the outside (a core's way out), or mould it in two halves and join them"))
    # mould-core-pin (and a pin across the pull: mould-undercut)
    out += _pins(body, bores, formed.mould, brep, profile, acted, formed.diag, formed.text, formed.subject,
                 formed.grouped)
    out += formed.thin_walls(Words(cite["wall"], "thicken it, or allow('mould-thin-wall', on=..., reason=...) with the "
                                                 "moulder's own figure"))
    out += formed.inside_corners(Words(f"{cite['fillet']}: {cite['tears']}",
                                       "round it (Fillet, or a fillet in the sketch), or allow('mould-inside-corner', "
                                       "on=..., reason=...)"))
    # mould-sink and mould-rib
    out += _sinks(node, body, brep, profile, formed.ids, formed.diag, formed.text, formed.subject, formed.grouped)
    # a thread-forming screw's boss (hardware spec §5)
    out += _boss_sink(node, profile)
    return out


def _boss_sink(node, profile) -> list[Diagnostic]:
    """`mould-boss-sink` (the module's docstring): each `Holes` of a forming pilot that names its nominal `wall`, its
    thinnest wall round the pilot (`kernel.hole_checks`' radial rays, as the `pilot wall` check) against
    `SINK_SHARE` of it."""
    from aicad.core.features import Holes
    from aicad.diagnostics import INFO
    from aicad.hole.kernel.hole_checks import Rays, outline_of, radial_wall, through_depth, hole_axes
    from aicad.parts import SINK_SHARE, sinks
    from aicad.parts.plastic_screw_data import SINK
    from aicad.process import print_direction_of, process_of
    from aicad.refs.tags import Tag

    part = node.part
    pilots = [h for h in part.features if isinstance(h, Holes) and h.spec is not None and h.spec.purpose == "pilot"
              and getattr(h.spec, "wall", None) is not None]
    if not pilots or node.local_body is None:
        return []
    out = []
    rays = Rays(node.local_body.shape)
    process = process_of(part, profile).value
    direction = print_direction_of(part, profile).value
    for holes in pilots:
        resolved = holes.spec.resolve(process, profile)
        readings = []
        for a in hole_axes(node, holes):
            outline = outline_of(a, holes, resolved, direction)
            depth = holes.depth if holes.depth is not None else through_depth(rays, a, outline)
            if depth > 0:
                r = radial_wall(rays, a, depth, outline)
                if r.why is None and r.value > 0:
                    readings.append(r)
        nominal = holes.spec.wall.value
        found = [r for r in readings if sinks(r.value, nominal)]
        if not found:
            continue
        worst = max(found, key=lambda r: r.value)
        many = f" ({len(found)} of its {len(readings)} bosses)" if len(readings) > 1 else ""
        role = next((r for r in ("wall", "side") if r in getattr(type(holes), "ROLES", ())), None)
        out.append(Diagnostic(INFO, "mould-boss-sink", part.path,
                              f"{holes}{many}: a boss wall of {worst.value:.3g}mm round its pilot, over "
                              f"{SINK_SHARE:.0%} of the {nominal:g}mm wall it stands on ({SINK.title}): it may sink on "
                              f"the face behind it; fix: core the boss round the screw, stand it off the wall on ribs, "
                              f"or allow('mould-boss-sink', on=..., reason=...) where the face is hidden",
                              source=getattr(holes, "_source", None) or part._source,
                              flags=frozenset({Tag(holes, role)}) if role else frozenset(),
                              measured=f"{worst.value:.3g}mm", expected=f"<= {SINK_SHARE * nominal:.3g}mm",
                              location=tuple(float(c) for c in worst.point)))
    return out


# --- core pins -------------------------------------------------------------------------------------------------------

def _bores(node, body, mould, is_machined, is_cored, inserted):
    """`[(faces, axis, point, lo, hi, r, holes)]`: the holes core pins form: a `Holes` hole's cylinders and cones
    (`holes` True), and on a two-plate mould every other moulded concave cylinder or cone a full turn round (a
    `Holes` hole's split faces read whole); each one's faces (the coaxial cylinder faces of one radius merged, a cone
    alone: two drafted pins meeting are two), its axis (unit) and the axis's point nearest the origin, its span along
    it (mm from that point) and its least radius."""
    found = []
    for f in body.faces:
        if is_machined(f.face) or is_cored(f.face) or inserted(f.face):
            continue
        if not f.hole and mould.kind != "two_plate":
            continue
        s = BRepAdaptor_Surface(f.face)
        kind = s.GetType()
        if kind == GeomAbs_Cylinder:
            ax = s.Cylinder().Axis()
        elif kind == GeomAbs_Cone:
            ax = s.Cone().Axis()
        else:
            continue
        u0, u1, _, _ = BRepTools.UVBounds_s(f.face)
        turn = u1 - u0
        middle = s.Value((u0 + u1) / 2, 0.0)
        if kind == GeomAbs_Cone and turn < 2 * math.pi - 1e-6:
            continue  # a cone stands alone: a full turn or none
        a = np.array((ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()))
        c = np.array((ax.Location().X(), ax.Location().Y(), ax.Location().Z()))
        if not _concave(f, a, c):
            continue
        c = c - float(c @ a) * a  # the axis's point nearest the origin
        if a[np.argmax(np.abs(a))] < 0:
            a = -a
        ts, rs = [], []
        for v in _vertices(f.face):
            w = v - c
            t = float(w @ a)
            ts.append(t)
            rs.append(float(np.linalg.norm(w - t * a)))
        if not ts:
            continue
        out = np.array((middle.X(), middle.Y(), middle.Z())) - c  # which way the face's middle looks from the axis
        found.append(([f], a, c, min(ts), max(ts), min(rs), f.hole, kind == GeomAbs_Cylinder,
                      [(min(ts), max(ts), out - float(out @ a) * a, turn)]))
    merged = []
    for faces, a, c, lo, hi, r, hole, straight, arcs in sorted(found, key=lambda g: g[3]):
        for m in merged:  # a cylinder split in faces (a seam, a cross hole) is one bore; each cone its own pin
            if straight and m[7] and abs(float(m[1] @ a)) > 1 - 1e-9 and np.linalg.norm(m[2] - c) < 1e-4 and \
                    abs(m[5] - r) < 1e-3 and lo <= m[4] + 1e-4:
                m[0].extend(faces)
                m[4] = max(m[4], hi)
                m[6] = m[6] or hole
                m[8] += arcs
                break
        else:
            merged.append([list(faces), a, c, lo, hi, r, hole, straight, arcs])
    # a full turn round, its faces together (a cylinder split down a seam reads as one bore; part of one, as none)
    return [m[:7] for m in merged if _whole_turn(m[8], m[1])]


def _whole_turn(arcs, axis) -> bool:
    """Whether the faces of one bore, each `(lo, hi, the way its middle looks, turn)`, close a full turn round `axis`
    at some depth."""
    levels = sorted({t for lo, hi, _, _ in arcs for t in (lo, hi)})
    x = arcs[0][2] / np.linalg.norm(arcs[0][2])
    y = np.cross(axis, x)
    for z in [(p + q) / 2 for p, q in zip(levels, levels[1:])]:
        here = sorted((math.atan2(float(way @ y), float(way @ x)) - turn / 2, turn)
                      for lo, hi, way, turn in arcs if lo <= z <= hi)
        if not here:
            continue
        start = reach = here[0][0]
        for a0, turn in [*here, *((a0 + 2 * math.pi, turn) for a0, turn in here)]:
            if a0 > reach + 1e-6:
                break
            reach = max(reach, a0 + turn)
        if reach - start >= 2 * math.pi - 1e-6:
            return True
    return False


def _concave(f, a, c) -> bool:
    """Whether a surface of revolution's face has its axis on the material's outside (a bore, not a boss)."""
    from aicad.kernel import cnc_brep as brep

    found = brep.samples(f.face, 2)
    if not found:
        return False
    p, n = found[0]
    w = p - c
    radial = w - float(w @ a) * a
    return float(n @ radial) < 0


def _vertices(face):
    out = []
    explorer = TopExp_Explorer(face, TopAbs_VERTEX)
    while explorer.More():
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
        out.append(np.array((p.X(), p.Y(), p.Z())))
        explorer.Next()
    return out


def _ends(body, a, c, lo, hi) -> tuple[list, int]:
    """A bore's ends (its axis `a` from the point `c`, its span `lo` to `hi`): the ways out of those its pin can be
    drawn from (just past it is outside the part, and a ray on along its axis leaves it), and how many of its ends
    open into the mould's space at all (2: a through hole, its pin held at both ends, or two pins meeting)."""
    ways, air = [], 0
    for w, point in ((-a, c + lo * a), (a, c + hi * a)):
        q = point + 0.05 * w
        if body.inside(q) == TopAbs_OUT:
            air += 1
            if body.first(q, w) is None:
                ways.append(w)
    return ways, air


def _pin_ways(body, bores, brep) -> dict:
    """`{FaceKey: (way, piece, True)}`: the faces of each moulded bore (not a `Holes` hole's: those are not moulded
    faces) with the way its core pin draws out, the open end whose way gives its faces the most draft."""
    out = {}
    for faces, a, c, lo, hi, r, holes in bores:
        ends, _ = _ends(body, a, c, lo, hi)
        if not ends or holes:
            continue

        def least(w):
            return min((float(n @ w) for f in faces for _, n in brep.samples(f.face)), default=0.0)

        w = max(ends, key=least)
        for f in faces:
            out[FaceKey(f.face)] = (tuple(float(x) for x in w), f"the core pin drawn out along {dir_text(w)}", True)
    return out


def _pins(body, bores, mould, brep, profile, way_of, diag, faces_text, flags_of,
          grouped) -> list:
    least = float(profile.settings("mould").draft.value)
    pins, across = [], []
    for faces, a, c, lo, hi, r, holes in bores:
        length, d = hi - lo, 2 * r
        if length <= 1e-6 or d <= 1e-6:
            continue
        ends, air = _ends(body, a, c, lo, hi)
        if not air:
            continue
        through = air == 2
        ratio = (PIN_SMALL.value if d < 5.0 else PIN_BLIND.value) * (2 if through else 1)
        undrafted = holes and least > 0
        if length > ratio * d + 1e-6 or undrafted:
            pins.append((flags_of([f.face for f in faces]), (length / d, length, d, ratio, through, undrafted,
                                                             faces)))
        slid = any(way_of(f.face) is not None for f in faces)
        if mould.kind == "two_plate" and not slid and abs(float(a @ np.array(mould.pull))) < ALONG:
            across.append((flags_of([f.face for f in faces]), (d, a, faces)))
    out = []
    for group in grouped(pins):
        ld, length, d, ratio, through, undrafted, faces = max(group, key=lambda g: g[0])
        fs = [f.face for g in group for f in g[6]]
        deep = length > ratio * d + 1e-6
        many = f" ({len(group)} holes)" if len(group) > 1 else ""
        what = []
        if deep:
            what.append(f"{length:.3g}mm deep, {ld:.3g} x its {d:.3g}mm diameter, over the {ratio:g} x a "
                        f"{'through' if through else 'blind'} cored hole{' under 5mm' if d < 5 else ''} may be "
                        f"({ENVALIOR_HOLES.title})")
        if undrafted:
            what.append(f"its pin straight (a Holes hole: 0deg of draft, under [mould] draft {least:g}deg; "
                        f"{ENVALIOR_HOLES.title}: core pins include draft)")
        out.append(diag("mould-core-pin",
                        f"{faces_text(fs)}{many}: a core pin's hole, {'; '.join(what)}; fix: "
                        f"{'shorten it or core it from both sides, ' if deep else ''}"
                        f"draft it (an Extrude cut with taper=), self.machined(...) on a hole drilled after moulding, "
                        f"or allow('mould-core-pin', on=..., reason=...) with the moulder's pin",
                        fs, measured=f"{ld:.3g} x d" if deep else "0deg",
                        expected=f"<= {ratio:g} x d" if deep else f">= {least:g}deg",
                        location=_point(brep, faces[0])))
    for group in grouped(across):
        d, a, faces = group[0]
        fs = [f.face for g in group for f in g[2]]
        many = f" ({len(group)} holes)" if len(group) > 1 else ""
        out.append(diag("mould-undercut",
                        f"{faces_text(fs)}{many}: a {d:.3g}mm cored hole along {dir_text(a)}, across the pull of "
                        f"{mould.describe()}: neither half draws its pin; fix: name the side action that does "
                        f"(self.mould_slide(..., toward=...)), turn the hole along the pull, or self.machined(...) if it "
                        f"is drilled after moulding",
                        fs, measured="across the pull", expected="a pin along the pull, or a slide",
                        location=_point(brep, faces[0])))
    return out


# --- sink and ribs ---------------------------------------------------------------------------------------------------

def _chord(body, start, d, near: float = 0.2) -> float | None:
    """The length of material the ray from `start` (just outside the part) along `d` crosses, entering it within
    `near` of the start: from there to where it next leaves; None if it enters none that near (the probe missed)."""
    body.rays.Perform(gp_Lin(gp_Pnt(*map(float, start)), gp_Dir(*map(float, d))), 1e-7, 1e9)
    if not body.rays.IsDone() or body.rays.NbPnt() < 2:
        return None
    ws = sorted(body.rays.WParameter(i) for i in range(1, body.rays.NbPnt() + 1))
    for w0, w1 in zip(ws, ws[1:]):
        if w0 > near:
            return None
        if w1 - w0 > 1e-6 and body.inside(start + (w0 + w1) / 2 * np.asarray(d)) == TopAbs_IN:
            return w1 - w0
    return None


def _least_chord(body, point, normal, n: int = 12) -> float:
    """The shortest chord of material through `point` (inside the part) in the plane square to `normal`, over `n`
    directions: a rib's thickness wherever along it the point lies, a solid boss's diameter, a hollow one's wall."""
    a = np.cross(normal, (1.0, 0.0, 0.0))
    if np.linalg.norm(a) < 0.1:
        a = np.cross(normal, (0.0, 1.0, 0.0))
    a = a / np.linalg.norm(a)
    b = np.cross(normal, a)
    best = math.inf
    for k in range(n):
        th = math.pi * k / n
        u = math.cos(th) * a + math.sin(th) * b
        w1, w2 = body.first(point, u), body.first(point, -u)
        if w1 is not None and w2 is not None:
            best = min(best, w1 + w2)
    return best


def _edge_length(edge) -> float:
    from OCP.GCPnts import GCPnts_AbscissaPoint

    return float(GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(TopoDS.Edge(edge))))


def _edge_mid(edge):
    curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    return np.array((p.X(), p.Y(), p.Z()))


def _nearest_on(edge, p):
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve

    edge = TopoDS.Edge(edge)
    curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
    a = BRepAdaptor_Curve(edge)
    t0, t1 = a.FirstParameter(), a.LastParameter()
    if curve is None:
        return None
    proj = GeomAPI_ProjectPointOnCurve(gp_Pnt(*map(float, p)), curve, t0, t1)
    if proj.NbPoints() == 0:
        return None
    q = proj.NearestPoint()
    return np.array((q.X(), q.Y(), q.Z()))


def _corner_pairs(body, moulded_ids, brep):
    """`[(fa, fb, m, m, 0, length)]`: each sharp concave edge between two moulded faces, at its mid point, and the
    edge's length (the shape `_blend_pairs` gives a filleted corner)."""
    out = []
    for edge in body.edges:
        recs = brep._adjacent(body.edge_faces, edge)
        if len(recs) != 2 or not all(r.index in moulded_ids for r in recs):
            continue
        mid = _edge_mid(edge)
        n1, n2 = brep.normal_at(recs[0].face, mid, recs[0]), brep.normal_at(recs[1].face, mid, recs[1])
        if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
            continue
        if body.inside(mid + 0.01 * n1 - 0.01 * n2) == TopAbs_IN and body.inside(mid + 0.01 * n2 - 0.01 * n1) == TopAbs_IN:
            out.append((recs[0], recs[1], mid, mid, 0.0, _edge_length(edge)))
    return out


def _blend_pairs(node, body, moulded_ids, brep):
    """The `_corner_pairs` of the blend faces a `Fillet` feature made between two moulded faces: for each, the mid of
    its edge with one side and the point of its edge with the other nearest it; its radius (a cylinder's or torus's
    minor radius, else 1mm); the length of its edge with the first side."""
    from aicad.core.features import Fillet

    table = node.local_body.table.faces
    out = []
    for f in body.faces:
        if f.index not in moulded_ids or not any(isinstance(t.feature, Fillet) for t in table.get(FaceKey(f.face), ())):
            continue
        sides = {}
        for e in brep._edges_of(f.face):
            for rec in brep._adjacent(body.edge_faces, e):
                if rec.index != f.index and rec.index in moulded_ids and not any(
                        isinstance(t.feature, Fillet) for t in table.get(FaceKey(rec.face), ())):
                    sides.setdefault(rec.index, (rec, e))
        if len(sides) != 2:
            continue
        (ra, ea), (rb, eb) = sides.values()
        ma = _edge_mid(ea)
        mb = _nearest_on(eb, ma)
        if mb is None or body.inside((ma + mb) / 2) == TopAbs_IN:
            continue  # a convex round (an outside edge's): no inside corner
        s = BRepAdaptor_Surface(f.face)
        from OCP.GeomAbs import GeomAbs_Torus

        r = s.Cylinder().Radius() if s.GetType() == GeomAbs_Cylinder else (
            s.Torus().MinorRadius() if s.GetType() == GeomAbs_Torus else float(np.linalg.norm(ma - mb)) / math.sqrt(2))
        out.append((ra, rb, ma, mb, r, _edge_length(ea)))
    return out


def _junctions(node, body, moulded_ids, brep) -> list:
    """`[(t, T, stand, wall, point, height)]`: each place a moulded face (`stand`, a rib's side, a boss's) stands on a
    moulded wall that runs on past it (a T junction, not an L corner): t the standing feature's thickness `PROBE`
    above the corner (past its fillet), across it along the stand's inward normal; T the wall's, `PROBE` beside the
    corner, through it; and the stand's height off the wall (its face's farthest vertex along the wall's normal).

    A corner shorter than the wall is thick, or a stand lower than half of it, is no rib's or boss's root but a bump's
    or a letter's (raised lettering's strokes meet in corners as short as the letters are proud): not read."""
    out = []
    for fa, fb, ma, mb, r, length in [*_corner_pairs(body, moulded_ids, brep), *_blend_pairs(node, body, moulded_ids, brep)]:
        na, nb = brep.normal_at(fa.face, ma, fa), brep.normal_at(fb.face, mb, fb)
        if na is None or nb is None or abs(float(na @ nb)) > SQUARE:
            continue
        for stand, wall, ms, mw, ns, nw in ((fa, fb, ma, mb, na, nb), (fb, fa, mb, ma, nb, na)):
            for probe in (PROBE, 0.3 * PROBE):  # nearer for a small bump
                ps = ms + probe * nw
                across = _chord(body, ps + 0.05 * ns, -ns)
                pw = mw + probe * ns
                big_t = _chord(body, pw + 0.05 * nw, -nw)
                if across is not None and big_t is not None and big_t > 1e-6:
                    break
            else:
                continue
            beyond = mw - (across + 2 * r + 2 * PROBE) * ns - 0.5 * big_t * nw  # mid-wall, past the standing feature
            if body.inside(beyond) != TopAbs_IN:
                continue  # the wall ends at it: an L corner
            under = [body.first(mw - back * ns - 0.05 * nw, -nw)
                     for back in (0.5 * across + r, across + 2 * r + 2 * PROBE)]
            if all(deep is not None and deep > SAME_WALL * big_t for deep in under):
                continue  # no wall runs on under it or past it: the thin one starts at its side (a blade on a hub)
            height = max((float((v - mw) @ nw) for v in _vertices(stand.face)), default=0.0)
            if length < big_t or height < 0.5 * big_t:
                continue
            t = _least_chord(body, ps - 0.5 * across * ns, nw)  # its thickness, not its length (a rib's end)
            out.append((t, big_t, stand, wall, mw, height))
    return out


def _rib_test(node):
    """`face -> the Rib feature that made it, or None`."""
    table = node.local_body.table.faces

    def of(face):
        return next((t.feature for t in table.get(FaceKey(face), ()) if isinstance(t.feature, Rib)), None)

    return of


def _sinks(node, body, brep, profile, moulded_ids, diag, faces_text, flags_of, grouped) -> list:
    ratio = float(profile.settings("mould").sink)
    rib_of = _rib_test(node)
    sinks, ribs = [], {}
    for t, big_t, stand, wall, point, height in _junctions(node, body, moulded_ids, brep):
        rib = rib_of(stand.face)
        if t > ratio * big_t + 1e-6:
            sinks.append((flags_of([stand.face]), (t / big_t, t, big_t, stand, wall, point, rib)))
        if rib is not None:
            ribs.setdefault(id(rib), []).append((t, big_t, height, stand, point))
    out = []
    for group in grouped(sinks):
        k, t, big_t, stand, wall, point, rib = max(group, key=lambda g: g[0])
        what = "rib" if rib is not None else "standing feature (a rib, a boss)"
        many = f" ({len(group)} places)" if len(group) > 1 else ""
        out.append(diag("mould-sink",
                        f"{faces_text([stand.face])}{many}: a {what} {t:.3g}mm thick standing on "
                        f"{faces_text([wall.face])}, a {big_t:.3g}mm wall: {k:.2g} x the wall, over [mould] sink "
                        f"{ratio:g} ({FABCON_IM.title}: ribs over 0.6 x the wall, bosses with walls over 60%, sink "
                        f"the face opposite); fix: thin it to {ratio * big_t:.3g}mm (core a boss out round its screw "
                        f"to its root), or allow('mould-sink', on=..., reason=...) where the face opposite is hidden",
                        [stand.face], measured=f"{k:.2g} x wall", expected=f"<= {ratio:g} x wall", location=point))
    for readings_ in ribs.values():
        t, big_t, _, stand, point = min(readings_, key=lambda g: g[0] / g[1])  # its thinnest against its wall
        tall = max(readings_, key=lambda g: g[2] / g[1])
        height = tall[2]
        problems = []
        if height > RIB_TALL.value * tall[1] + 1e-6:
            problems.append(f"{height:.3g}mm tall, {height / tall[1]:.2g} x the {tall[1]:.3g}mm wall it stands on, over "
                            f"{RIB_TALL.value:g} x: hard to fill and to eject")
        if t < RIB_THIN.value * big_t - 1e-6:
            problems.append(f"{t:.3g}mm thick, {t / big_t:.2g} x the {big_t:.3g}mm wall, under {RIB_THIN.value:g} x: its "
                            f"tip may not fill")
        if problems:
            out.append(diag("mould-rib",
                            f"{faces_text([stand.face])}: a rib {'; '.join(problems)} ({FABCON_IM.title}); fix: "
                            f"make it 0.5 to 0.6 x the wall thick and at most 3 x the wall tall (two lower ribs for "
                            f"one tall one), or allow('mould-rib', on=..., reason=...)",
                            [stand.face], measured=f"{height:.3g}mm tall, {t:.3g}mm thick",
                            expected=f"<= {RIB_TALL.value * tall[1]:.3g}mm tall, >= {RIB_THIN.value * big_t:.3g}mm thick",
                            location=point))
    return out


def _inserted_test(node):
    """`face -> bool`: whether the face is one an assembly's `Cut` made by a part it sets in (a tire's belts and plies,
    an insert moulded in): where that part meets the moulding, inside it, so no piece of the mould forms it. A Cut by
    a `Tool` (a clearance pocket), a meeting's region or a clip's mount makes faces the mould forms: read as any."""
    from aicad.core.boolean import Cut, Tool
    from aicad.core.part import Part
    from aicad.kernel.faces import FaceKey

    table = node.local_body.table.faces

    def insert(tag) -> bool:  # the Cut's tool behind the face is a part set in (not a Tool's envelope, a region or a
        # clip's mount, whose faces the mould forms)
        if not isinstance(tag.feature, Cut):
            return False
        tool = next((t for t in tag.feature.tools if getattr(t, "name", None) == tag.key), None)
        return isinstance(tool, Part) and not isinstance(tool, Tool) and not has(tool, "clip")

    def inserted(face) -> bool:
        return any(insert(tag) for tag in table.get(FaceKey(face), ()))

    return inserted


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)
