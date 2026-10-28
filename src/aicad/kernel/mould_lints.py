"""The moulding lints, on each `mould` part's body: the faces it moulds are every face but those its `Holes` drill and
those an assembly's `Cut` made by a part set into it (a tire's belts and plies, an insert moulded in), where it meets
that part. The rules are `[mould]`'s (`aicad.profile`), each typical, on its source in `aicad.mould_rules`; the mould is the part's own (`aicad.process.
mould_of`: a `Mould.segmented(...)` or `Mould.two_plate(...)`, else a two-plate mould along `[mould] pull_direction`).
Each face sample (3 x 3) is read against the piece that draws it there (`Mould.piece`): a two-plate mould's half it
faces, a segmented mould's tread segment beyond the split radius (out along the segment's centre line) or its side
plate inside it. Faces `Part.cored()` names (a tire's inside, formed by its curing bladder) are the core's: no draft or
way out is read for them.

- `mould-draft` (warning): a moulded face with less draft than `[mould] draft` to the piece that draws it: its least
  reading over its samples of asin(n · d), the angle between the face and the piece's way out (0 for a wall standing
  along it; a negative reading leans back over it, a back draft).
- `mould-undercut` (warning): a moulded face no piece can draw: at some sample it leans back from its piece's way out,
  or a ray from it along that way meets the part (`mould_rules.AICAD_PIECES`). It needs a core, a slide or the
  elastomer's give: name the core with `Part.cored()`, or allow it on the feature with the reason.
- `mould-thin-wall` (warning): a moulded wall under `[mould] min_wall`, read by rays as the casting lints read one
  (`cast_lints._walls`).
- `mould-inside-corner` (warning): a sharp inside corner between two moulded faces, or a fillet between them under
  `[mould] fillet` (`cast_lints._corners`): rubber tears from it.

- `mould-boss-sink` (info, hardware spec §5): a thread-forming screw's boss (a `hole.pilot(..., wall=)` naming the
  nominal wall it stands on) whose wall round its pilot, read by rays as the `pilot wall` check reads it (its
  thinnest), is over `SINK_SHARE` (60%) of that wall: it sinks on the face behind it
  (`aicad.parts.plastic_screw_data.SINK`). EJOT's boss (2·d in ABS) is often thicker than that on a thin wall: core it
  round the screw, or stand it off the wall on ribs.

Each finding is grouped by the features behind its faces (one diagnostic per group, its worst reading and the count),
points at the feature's line and flags its faces, so `allow(code, on=self.<feature>, reason=...)` scopes it."""
import math

import numpy as np

from aicad.diagnostics import WARNING, Diagnostic
from aicad.kernel.cast_lints import _corners, _walls, cored_test
from aicad.mould_rules import AICAD_PIECES, cited

CODES = ("mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner", "mould-boss-sink")
BACK = -math.sin(math.radians(0.5))  # a sample leaning back past this from its piece's way out is not drawn by it


def findings(node, profile) -> list[Diagnostic]:
    """Every moulding finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_mould_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_mould_findings"] = (profile, found)
    return found


def readings(body, faces, mould, brep) -> dict:
    """`{face index: (draft, blocked, piece)}`: each face's least draft (deg) over its samples to the piece that draws
    it there, whether some sample cannot be drawn (leans back from every piece it may be, or its rays meet the part),
    and the piece named at its worst sample. A curved face drawn by both halves (or both side plates), a cylinder
    lying across the pull, parts at its silhouette: its draft is None there, as `cast-draft` reads none, so the
    reading does not hang on where its samples fall."""
    out = {}
    for f in faces:
        least, blocked, name, sides = None, False, None, set()
        for p, n in brep.samples(f.face):
            ways, piece = mould.piece(tuple(float(c) for c in p), tuple(float(c) for c in n))
            if len(ways) == 1 and ("along" in piece or "against" in piece):
                sides.add("along" if "along" in piece else "against")
            best, drawn = None, False
            for d in ways:
                d = np.array(d, float)
                s = float(n @ d)
                draft = math.degrees(math.asin(max(-1.0, min(1.0, s))))
                if best is None or draft > best:
                    best = draft
                if s >= BACK and body.leaves(p, d, n, grazing=False):
                    drawn = True
            if not drawn:
                blocked = True
            if least is None or best < least:
                least, name = best, piece
        if least is not None:
            if f.kind != "plane" and sides == {"along", "against"}:
                least = None
            out[f.index] = (least, blocked, name)
    return out


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel import cnc_brep as brep
    from aicad.kernel.lint import _face_names, _face_sources
    from aicad.process import material_of, mould_of

    part = node.part
    names, source = _face_names(node), _face_sources(node)
    body = brep.read(node)
    mould = mould_of(part, profile).value
    cite = cited(material_of(part, profile, strict=False).value)
    inserted = _inserted_test(node)
    moulded = [f for f in body.faces if not f.hole and not inserted(f.face)]
    moulded_ids = {f.index for f in moulded}
    is_cored = cored_test(node)
    shaped = [f for f in moulded if not is_cored(f.face)]
    out = []

    def faces_text(faces) -> str:
        return " and ".join(dict.fromkeys(names(f) for f in faces))

    def flags_of(faces):
        return frozenset(source(f) for f in faces)

    def diag(code, message, faces, **kw):
        if kw.get("location") is not None:
            kw["location"] = tuple(float(c) for c in kw["location"])
        return Diagnostic(WARNING, code, part.path, message, source=source(*faces) if faces else part._source,
                          flags=source.flags(*faces) if faces else frozenset(), **kw)

    def grouped(found):
        groups: dict = {}
        for key, reading in found:
            groups.setdefault(key, []).append(reading)
        return list(groups.values())

    read = readings(body, shaped, mould, brep)
    by_index = {f.index: f for f in shaped}
    least = float(profile.mould_draft.value)
    # mould-draft
    found = [(flags_of([by_index[i].face]), (d, by_index[i], piece)) for i, (d, _, piece) in read.items()
             if d is not None and d < least - 1e-6]
    for group in grouped(found):
        draft, f, piece = min(group, key=lambda g: g[0])
        faces = [g[1].face for g in group]
        many = f" ({len(group)} faces)" if len(group) > 1 else ""
        out.append(diag("mould-draft",
                        f"{faces_text(faces)}{many}: {draft:.3g}deg of draft to {piece} of {mould.describe()}, under "
                        f"[mould] draft {least:g}deg ({cite['draft']}: 0.5deg the least, 2deg in most "
                        f"situations); fix: draft the face toward the piece's way out (a taper=, a drafted sketch), "
                        f"or name the core that forms it (self.cored(...))",
                        faces, measured=f"{draft:.3g}deg", expected=f">= {least:g}deg", location=_point(brep, f)))
    # mould-undercut
    found = [(flags_of([by_index[i].face]), (by_index[i], piece)) for i, (_, blocked, piece) in read.items()
             if blocked]
    for group in grouped(found):
        faces = [g[0].face for g in group]
        many = f"these {len(group)} faces" if len(group) > 1 else "it"
        out.append(diag("mould-undercut",
                        f"{faces_text(faces)}: {mould.describe()} cannot draw {many}: it leans back from {group[0][1]}'s "
                        f"way out, or a ray along it meets the part ({AICAD_PIECES.title}); fix: open it to the "
                        f"piece's way out, name the core that forms it (self.cored(..., core=\"bladder\")), or "
                        f"allow('mould-undercut', on=..., reason=...) naming the slide or the elastomer's give",
                        faces, measured="blocked", expected="drawn by a piece of the mould",
                        location=_point(brep, group[0][0])))
    # mould-thin-wall
    limit = float(profile.mould_min_wall.value)
    found = [(flags_of([fa.face, fb.face]), (t, fa, fb, mid))
             for t, fa, fb, mid in _walls(body, moulded, moulded_ids, limit, brep)]
    for group in grouped(found):
        t, fa, fb, mid = min(group, key=lambda g: g[0])
        faces = [fa.face, fb.face]
        out.append(diag("mould-thin-wall",
                        f"{faces_text(faces)}: a {t:.3g}mm moulded wall, under [mould] min_wall {limit:g}mm "
                        f"({cite['wall']}); fix: thicken it, or allow('mould-thin-wall', on=..., reason=...) with "
                        f"the moulder's own figure",
                        faces, measured=f"{t:.3g}mm", expected=f">= {limit:g}mm", location=mid))
    # mould-inside-corner
    fillet = float(profile.mould_fillet.value)
    found = [(flags_of(list(faces)), (r, faces, point)) for r, faces, point in _corners(body, moulded_ids, brep, fillet)
             if r < fillet - 1e-6]
    for group in grouped(found):
        r, faces, point = min(group, key=lambda g: g[0])
        many = f" ({len(group)} corners)" if len(group) > 1 else ""
        what = "a sharp inside corner" if r <= 1e-9 else f"an inside corner of r {r:.3g}mm"
        out.append(diag("mould-inside-corner",
                        f"{faces_text(faces)}{many}: {what}, under [mould] fillet {fillet:g}mm ({cite['fillet']}): "
                        f"{cite['tears']}; fix: "
                        f"round it (Fillet, or a fillet in the sketch), or allow('mould-inside-corner', on=..., "
                        f"reason=...)",
                        list(faces), measured=f"r {r:.3g}mm", expected=f"r >= {fillet:g}mm", location=point))
    out += _boss_sink(node, profile)
    return out


def _boss_sink(node, profile) -> list[Diagnostic]:
    """`mould-boss-sink` (the module's docstring): each `Holes` of a forming pilot that names its nominal `wall`, its
    thinnest wall round the pilot (`kernel.hole_checks`' radial rays, as the `pilot wall` check) against
    `SINK_SHARE` of it."""
    from aicad.core.features import Holes
    from aicad.diagnostics import INFO
    from aicad.kernel.hole_checks import Rays, _outline, _radial_wall, _through_depth, hole_axes
    from aicad.parts.plastic_screw_data import SINK, SINK_SHARE, sinks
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
            outline = _outline(a, holes, resolved, direction)
            depth = holes.depth if holes.depth is not None else _through_depth(rays, a, outline)
            if depth > 0:
                r = _radial_wall(rays, a, depth, outline)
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


def _inserted_test(node):
    """`face -> bool`: whether the face is one an assembly's `Cut` made by a part it sets in (a tire's belts and plies,
    an insert moulded in): where that part meets the moulding, inside it, so no piece of the mould forms it. A Cut by
    a `Tool` (a clearance pocket), a meeting's region or a clip's mount makes faces the mould forms: read as any."""
    from aicad.core.boolean import Cut, Tool
    from aicad.core.part import Part
    from aicad.kernel.faces import FaceKey
    from aicad.parts.clips import is_clip

    table = node.local_body.table.faces

    def insert(tag) -> bool:  # the Cut's tool behind the face is a part set in (not a Tool's envelope, a region or a
        # clip's mount, whose faces the mould forms)
        if not isinstance(tag.feature, Cut):
            return False
        tool = next((t for t in tag.feature.tools if getattr(t, "name", None) == tag.key), None)
        return isinstance(tool, Part) and not isinstance(tool, Tool) and not is_clip(tool)

    def inserted(face) -> bool:
        return any(insert(tag) for tag in table.get(FaceKey(face), ()))

    return inserted


def _point(brep, f):
    found = brep.samples(f.face)
    return tuple(found[0][0]) if found else None


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run
