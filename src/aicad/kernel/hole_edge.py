"""The `hole-edge` lint (every process): how much material each hole leaves between its side and the body's edge.

A hole drilled too near its part's edge breaks out of it (its circle crosses the outline: the screw or the well round
it shows through the side) or leaves a sliver that tears out under load. No other lint reads it on every process:
`cnc-thin-wall` reads a cnc part's chords and `thin-wall` an FDM part's flat walls, while a bought-in part (process
"none") or an SLS one got nothing, so a board whose holes were placed off its outline drew no finding.

Per `Holes` feature (its worst hole named, and how many of its holes fail), each stage of each hole as cut: its bore
(the outline `kernel.holes` cut: a teardrop, a D, a slot) and, a seated hole, its seat (a counterbore's or a
countersink's widest circle), read on `ANGLES` radial rays at `DEPTHS` of the stage's depth from the hole's axis
outward (`_wall`: the material from the hole's side to where the ray leaves the body; a ray that meets no wall at
the hole's side, in a slice that meets material, is where the hole breaks out):

- a stage whose wall is under `BREAKOUT` somewhere breaks out of the body: a warning on every process (a bought-in
  part's model too: a maker's hole lies inside its part);
- a made part's (any process but "none") fastener hole (a clearance or tapped hole) whose centre lies nearer the
  edge than `EDGE_D` x its diameter (a tapped hole's nominal: the screw's) is an info: EN 1993-1-8's least edge
  distance for a bolt's hole (`EDGE_SOURCE`), written for steel plate and applied to every material as a pointer,
  not a rule (a boss round a hole, a standoff, reads near its edge by design). An insert's own wall is its
  `insert wall` check's.

Nut traps, belt clamps and panel cut-outs are pockets, not drilled holes, and are not read (`cnc_lints.SKIPPED`).
`allow("hole-edge", on=self.holes, reason=...)` accepts one. The findings are kept beside the body in a build cache
and replayed on a hit, as the CNC ones are (`kernel.cnc_lints`' "Stored"), under their own key."""
import hashlib
import json
import math

from aicad.diagnostics import Diagnostic

CODE = "hole-edge"
FORMAT = 1
BREAKOUT = 0.1  # mm: a wall thinner than this at a hole's side is a break-out (a circle tangent to the edge reads 0)
EDGE_D = 1.2  # a made part's fastener hole's centre to the edge, at the least, x its diameter (EDGE_SOURCE)
EDGE_SOURCE = "EN 1993-1-8 Table 3.3 (minimum end and edge distance e1, e2 = 1.2·d0)"
FASTENER = ("clearance", "tapped")  # the hole purposes the edge distance is read on
ANGLES = 16  # radial rays round a stage, every 22.5deg (the four square to its face's axes among them)
DEPTHS = (0.25, 0.75)  # of a stage's depth from its mouth
SEAM = 1e-3  # mm: a ray's crossings closer than this are one (an edge between two faces)
OFF = 0.05  # mm: how far past a stage's side its wall's first face may lie and still be its side (a chamfer's flare)


def findings(node, profile) -> list[Diagnostic]:
    """`node`'s `hole-edge` findings, made once per node and profile; with a build cache (`cnc_lints.STORE`), stored
    under `_key` and replayed from it."""
    from aicad.kernel import cnc_lints as cnc

    memo = node.__dict__.get("_hole_edge")
    if memo is not None and memo[0] is profile:
        return memo[1]
    store = cnc.STORE.get()
    key = _key(node, profile) if store is not None else None
    found = None
    if key is not None:
        data = store.get(key)
        found = cnc._replay(node, data) if data is not None else None
        if data is not None and found is None:
            store.discard(key)
    if found is None:
        made: list = []
        token = cnc._FACES.set(made)
        try:
            found = _made(node, profile)
        finally:
            cnc._FACES.reset(token)
        faces = {id(d): f for d, f in made}
        if key is not None and all(id(d) in faces for d in found):
            data = cnc._dump(node, found, [faces[id(d)] for d in found])
            if data is not None:
                store.put(key, data)
    node.__dict__["_hole_edge"] = (profile, found)
    return found


def _key(node, profile) -> str | None:
    """A sha256 over the node's effective key, path, process and print direction (what the holes' outlines were cut
    for); None for a node with no key or one its owner solves (as `cnc_lints.findings_key`)."""
    from aicad.process import print_direction_of, process_of

    if node.key is None or node.local_body is None or getattr(type(node.part), "solved_by_owner", False):
        return None
    try:
        stuff = [CODE, FORMAT, node.key, node.part.path, process_of(node.part, profile).value,
                 list(print_direction_of(node.part, profile).value)]
    except Exception:  # builtin-ok: no key; the lint runs and raises as it would
        return None
    return hashlib.sha256(json.dumps(stuff, separators=(",", ":")).encode()).hexdigest()


def _stages(holes, resolved, outline, depth: float) -> list[tuple[str, object, float, float]]:
    """`(what, outline, from, to)` of each stage of one hole down its axis (mm from its mouth): a seat's widest circle
    over the seat, then the bore below it to `depth` (the hole's own, or a through hole's run beside it)."""
    from aicad.kernel.holes import Outline

    if resolved is None:
        return [("bore", outline, 0.0, depth)]
    seat = [s for s in resolved.segments if s.role == "seat"]
    top = sum(s.length or 0.0 for s in seat)
    out = []
    if seat and top > 1e-6:
        widest = max(max(s.d, s.d_end or 0.0) for s in seat) / 2
        out.append(("seat", Outline(widest), 0.0, top))
    if depth > top + 1e-6:
        out.append(("bore", outline, top, depth))
    return out


def _wall(rays, a, outline, start: float, end: float) -> tuple[float | None, tuple | None, float | None]:
    """The thinnest wall round hole `a` between `start` and `end` along its axis: `(wall, point, reach)`, `reach` the
    least distance from the axis to where a ray leaves the body (the centre's edge distance); wall 0 where
    the hole breaks out (a ray from the axis meets no wall at the hole's side, in a slice that meets material); None
    where no slice meets material. A slice where most rays meet their first face past the side (a wider section: a
    chamfer, a counterbore above) is not read."""
    angles = [2 * math.pi * k / ANGLES for k in range(ANGLES)]
    sides = [outline.extent(t) for t in angles]
    best, reach = (None, None), None
    for share in DEPTHS:
        depth = start + (end - start) * share
        centre = a.at(depth)
        found = [_merged(rays.params(centre, a.radial(t))) for t in angles]
        if all(len(f) < 2 for f in found):
            continue  # past the material
        late = [len(f) >= 2 and f[0] > sides[k] + OFF for k, f in enumerate(found)]
        flare = 2 * sum(late) > ANGLES
        for k, f in enumerate(found):
            if late[k] and flare:
                continue
            wall = 0.0 if len(f) < 2 or late[k] else f[1] - f[0]
            if best[0] is None or wall < best[0]:
                best = (wall, a.at(depth, sides[k], angles[k]))
            out = 0.0 if wall == 0.0 else f[1]
            reach = out if reach is None else min(reach, out)
    return (*best, reach)


def _merged(params: list[float]) -> list[float]:
    """A ray's crossings with those under `SEAM` apart read as one: a ray through an edge between two faces (a
    modelled thread's seam) crosses both there, once."""
    out: list[float] = []
    for t in params:
        if not out or t - out[-1] > SEAM:
            out.append(t)
    return out


def _made(node, profile) -> list[Diagnostic]:
    from aicad.core.features import Holes
    from aicad.kernel.cnc_lints import SKIPPED, _diag, _feature_faces
    from aicad.kernel.hole_checks import Rays, _outline, _through_depth, hole_axes
    from aicad.kernel.holes import Outline
    from aicad.kernel.lint import _face_sources
    from aicad.process import print_direction_of, process_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if not holes or node.local_body is None:
        return []
    process = process_of(part, profile).value
    made = process != "none"
    direction = print_direction_of(part, profile).value
    table, source = node.local_body.table.faces, _face_sources(node)
    rays = Rays(node.local_body.shape)
    out = []
    for h in holes:
        resolved = h.spec.resolve(process, profile) if h.spec is not None else None
        d = 2 * h.r if resolved is None else resolved.segments[-1].d
        fastener = made and h.spec is not None and h.spec.purpose in FASTENER
        nominal = d
        if fastener and h.spec.purpose == "tapped":
            nominal = h.spec.item.d.value if hasattr(h.spec.item, "d") else h.spec.item.major_d.value
        breaks, thin, n = [], [], 0
        for a in hole_axes(node, h):
            n += 1
            outline = Outline(h.r) if resolved is None else _outline(a, h, resolved, direction)
            if resolved is not None and resolved.thread is not None:  # a modelled thread: read from past its roots
                t = resolved.thread
                outline = Outline(max(t.crest_r, t.root_r) + abs(t.clearance) + OFF)
            depth = h.depth if h.depth is not None else _through_depth(rays, a, outline)
            for what, shape, start, end in _stages(h, resolved, outline, depth or 0.0):
                wall, point, reach = _wall(rays, a, shape, start, end)
                if wall is None:
                    continue
                if wall < BREAKOUT:
                    breaks.append((wall, what, a, point, shape.r))
                elif fastener and what == "bore" and reach < EDGE_D * nominal - 1e-6:
                    thin.append((reach, wall, a, point))
        if not breaks and not thin:
            continue
        faces = _feature_faces(table, h)
        name = f"self.{h.name}"
        size = f"Ø{d:g}mm" if h.spec is None else f"{h.spec} (Ø{d:g}mm)"
        allow = f"allow('{CODE}', on={name}, reason=...)"
        if breaks:
            wall, what, a, point, r = min(breaks, key=lambda b: b[0])
            count = _count(len({id(b[2]) for b in breaks}), n)
            out.append(_diag("warning", CODE, part,
                             f"{a.name(h)}: {count} ({size}) {_verb(count, 'breaks', 'break')} out of the body's edge (its {what}, Ø{2 * r:g}mm, "
                             f"leaves {wall:.2f}mm of material at its side, under {BREAKOUT:g}mm): the hole shows "
                             f"through the side; fix: move it in from that edge, by at least its radius plus a wall, "
                             f"or check the hole's position against the part's outline (a pattern placed for "
                             f"another outline); or {allow}", source, faces,
                             measured=f"{wall:.2f}mm", expected=f">= {BREAKOUT:g}mm", location=point))
        if thin:
            reach, wall, a, point = min(thin, key=lambda b: b[0])
            count = _count(len({id(b[2]) for b in thin}), n)
            need = EDGE_D * nominal
            out.append(_diag("info", CODE, part,
                             f"{a.name(h)}: {count} ({size}) {_verb(count, 'has its', 'have their')} centre "
                             f"{reach:.2f}mm from the body's edge ({wall:.2f}mm of wall), under {EDGE_D:g}·d = "
                             f"{need:g}mm ({EDGE_SOURCE}, for steel plate: a pointer here, not a rule); fix: move it "
                             f"{need - reach:.2f}mm further in, or widen the part there, where it carries load; or "
                             f"{allow}", source, faces,
                             measured=f"{reach:.2f}mm", expected=f">= {need:g}mm", location=point))
    return out


def _count(k: int, n: int) -> str:
    return "its hole" if n == 1 else f"{k} of its {n} holes" if k != n else f"its {n} holes"


def _verb(count: str, one: str, many: str) -> str:
    return one if count == "its hole" else many


def lint(shape, part, names, sources, profile) -> list[Diagnostic]:
    """`BODY_LINTS`' entry: the part's findings (`findings`)."""
    node = getattr(sources, "node", None)
    return [] if node is None else findings(node, profile)
