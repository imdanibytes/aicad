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
  `insert wall` check's. Not on a turned part's bore coaxial with its turn axis (`_coaxial`: the valve's G3/4 socket):
  a plate's edge rule does not fit a turned fitting, whose wall `fluid.walls` checks.

Nut traps, belt clamps and panel cut-outs are pockets, not drilled holes, and are not read (`cnc_lints.SKIPPED`).
`allow("hole-edge", on=self.holes, reason=...)` accepts one. A cnc part's findings are made with its CNC ones and kept
beside its body in a build cache (`kernel.cnc_lints`' "Stored"); any other part's are made on each build (each hole's
rays test only the faces near it: 441 holes in a plate read in about 0.3s)."""
import math

import numpy as np
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.IntCurveSurface import IntCurveSurface_In, IntCurveSurface_Out

from aicad.diagnostics import Diagnostic

CODE = "hole-edge"
BREAKOUT = 0.1  # mm: a wall thinner than this at a hole's side is a break-out (a circle tangent to the edge reads 0)
EDGE_D = 1.2  # a made part's fastener hole's centre to the edge, at the least, x its diameter (EDGE_SOURCE)
EDGE_SOURCE = "EN 1993-1-8 Table 3.3 (minimum end and edge distance e1, e2 = 1.2·d0)"
FASTENER = ("clearance", "tapped")  # the hole purposes the edge distance is read on
ANGLES = 16  # radial rays round a stage, every 22.5deg (the four square to its face's axes among them)
ROUGH = 8  # rays round a stage read first; a stage near a line is read again on ANGLES
SLACK = 1 / math.cos(math.pi / ROUGH) - 1  # how much longer a rough ray can read an edge than its nearest square ray
DEPTHS = (0.25, 0.75)  # of a stage's depth from its mouth
SEAM = 1e-3  # mm: a ray's crossings closer than this are one (an edge between two faces)
OFF = 0.05  # mm: how far past a stage's side its wall's first face may lie and still be its side (a chamfer's flare)


def findings(node, profile) -> list[Diagnostic]:
    """`node`'s `hole-edge` findings: a cnc part's among its CNC findings (`cnc_lints.findings`, so stored beside its
    body in a build cache and replayed on a hit, as they are), any other part's made once per node and profile."""
    from aicad.kernel import cnc_lints as cnc
    from aicad.process import process_of

    if process_of(node.part, profile).value == "cnc":
        return [d for d in cnc.findings(node, profile) if d.code == CODE]
    memo = node.__dict__.get("_hole_edge")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_hole_edge"] = (profile, found)
    return found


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


def _wall(rays, a, outline, start: float, end: float, pad: float, count: int = ANGLES) -> \
        tuple[float | None, tuple | None, float | None]:
    """The thinnest wall round hole `a` between `start` and `end` along its axis: `(wall, point, reach)`, `reach` the
    least distance from the axis to where a ray leaves the body (the centre's edge distance); wall 0 where
    the hole breaks out (a ray from the axis meets no wall at the hole's side, in a slice that meets material); None
    where no slice meets material. A slice where most rays meet their first face past the side (a wider section: a
    chamfer, a counterbore above) is not read. `rays` holds only the faces within `pad` of the hole (`_Near`): a ray
    that meets its side and no face after it runs on past `pad`, a wall of `pad` at the least. `count` rays round."""
    angles = [2 * math.pi * k / count for k in range(count)]
    sides = [outline.extent(t) for t in angles]
    best, reach = (None, None), None
    for share in DEPTHS:
        depth = start + (end - start) * share
        centre = a.at(depth)
        found = [rays.runs(centre, a.radial(t), pad) for t in angles]
        if all(not f for f in found):
            continue  # past the material
        late = [bool(f) and f[0][0] > sides[k] + OFF for k, f in enumerate(found)]
        flare = 2 * sum(late) > count
        for k, f in enumerate(found):
            if late[k] and flare:
                continue
            if not f or late[k]:
                wall, out = 0.0, 0.0
            else:
                out = pad if f[0][1] is None else f[0][1]
                wall = out - f[0][0]
            if best[0] is None or wall < best[0]:
                best = (wall, a.at(depth, sides[k], angles[k]))
            reach = out if reach is None else min(reach, out)
    return (*best, reach)


class _Near:
    """The body's faces, each with its box and (made when first needed) its own intersector: each hole's rays test
    only the faces whose boxes meet its neighbourhood, over only the length they need (a ray through a body of many
    holes otherwise tests every face: 441 holes in a plate took 7s, a point classified per hole 30s)."""

    def __init__(self, shape):
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        self.faces, self.boxes, self.hits = [], [], {}
        found = TopExp_Explorer(shape, TopAbs_FACE)
        while found.More():
            box = Bnd_Box()
            BRepBndLib.Add_s(found.Current(), box)
            box.Enlarge(1e-3)
            self.faces.append(TopoDS.Face(found.Current()))
            self.boxes.append(box)
            found.Next()
        corners = [(b.CornerMin(), b.CornerMax()) for b in self.boxes]
        self.lo = np.array([(p.X(), p.Y(), p.Z()) for p, _ in corners]).reshape(-1, 3)
        self.hi = np.array([(q.X(), q.Y(), q.Z()) for _, q in corners]).reshape(-1, 3)

    def around(self, points, pad: float) -> "_Rays":
        """The rays over the faces whose boxes meet `points`' box grown by `pad`."""
        pts = np.array(points, dtype=float)
        lo, hi = pts.min(axis=0) - pad, pts.max(axis=0) + pad
        meets = np.all(self.hi >= lo, axis=1) & np.all(self.lo <= hi, axis=1)
        return _Rays(self, np.flatnonzero(meets).tolist())

    def hit(self, k):
        from OCP.IntCurvesFace import IntCurvesFace_Intersector

        if k not in self.hits:
            self.hits[k] = IntCurvesFace_Intersector(self.faces[k], 1e-6)
        return self.hits[k]


class _Rays:
    """Rays against some of a body's faces (`_Near.around`)."""

    def __init__(self, near: _Near, faces: list[int]):
        self.near, self.faces = near, faces

    def runs(self, start, direction, far: float) -> list[tuple[float, float | None]]:
        """The material the ray from `start` (outside it) along `direction` passes through up to `far`: `(in, out)`
        runs in order, `out` None for one still in the material at `far`. Crossings under `SEAM` apart are one: each
        way into the material (a thread's seam, an edge between two faces) is one entry; into and out of it at once
        (a hole's side touching the body's edge) is a run of no length."""
        line = gp_Lin(gp_Pnt(*start), gp_Dir(*direction))
        hits = []
        for k in self.faces:
            hit = self.near.hit(k)
            hit.Perform(line, 1e-9, far)
            if hit.IsDone():
                for i in range(1, hit.NbPnt() + 1):
                    way = hit.Transition(i)
                    if way in (IntCurveSurface_In, IntCurveSurface_Out):
                        hits.append((hit.WParameter(i), way == IntCurveSurface_In))
        hits.sort()
        groups: list[list] = []
        for t, way in hits:
            if groups and t - groups[-1][0] <= SEAM:
                groups[-1][1].add(way)
            else:
                groups.append([t, {way}])
        out, entered = [], None
        for t, ways in groups:
            if entered is None and True in ways:
                if False in ways:
                    out.append((t, t))  # touched
                else:
                    entered = t
            elif entered is not None and False in ways:
                out.append((entered, t))
                entered = None
        if entered is not None:
            out.append((entered, None))
        return out


def _beside(outline) -> float:
    """A radius just outside `outline` all round (a slot's half length added), for the depth's lines."""
    return max(outline.extent(k * math.pi / 8) for k in range(16)) + OFF


def _diagonal(shape) -> float:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return math.dist((lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z()))


def _depth(rays, a, r: float, far: float) -> float:
    """A through hole's depth in the material beside it: on 4 lines parallel to its axis `r` out, the material run
    from its mouth on (each line's crossings from `far` above the mouth paired in and out: no point classified, which
    on a body of many holes cost seconds); the least found, 0 where no line meets material there."""
    best = None
    for k in range(4):
        for t_in, t_out in rays.runs(a.at(-far, r, k * math.pi / 2), a.direction, 2 * far):
            t_out = 2 * far if t_out is None else t_out
            if t_out > far + SEAM and t_in < far + 1.0:  # the run that holds the mouth, or starts just under it
                run = t_out - max(t_in, far)
                best = run if best is None else min(best, run)
                break
    return best or 0.0


def _cylinders(table, holes):
    """The cylinders among `holes`' faces as arrays: each one's axis point and direction and its (v0, v1) extent
    along it; None without one."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder

    from aicad.kernel.cnc_lints import _feature_faces

    out = []
    for face in _feature_faces(table, holes):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        axis = surface.Cylinder().Axis()
        p, d = axis.Location(), axis.Direction()
        out.append(((p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z()), (surface.FirstVParameter(),
                                                                    surface.LastVParameter())))
    if not out:
        return None
    return tuple(np.array([row[i] for row in out], dtype=float) for i in range(3))


def _own_depth(walls, a) -> float | None:
    """How deep hole `a` runs, by its own cylinders on its axis (as cut: the deepest end of any), else None."""
    if walls is None:
        return None
    p, d, v = walls
    n = np.asarray(a.direction, dtype=float)
    cos = d @ n
    off = p - np.asarray(a.point, dtype=float)
    along = off @ n
    aside = np.linalg.norm(off - along[:, None] * n, axis=1)
    mine = (np.abs(np.abs(cos) - 1) <= 1e-9) & (aside <= 1e-4)
    if not mine.any():
        return None
    best = float(np.max(along[mine, None] + v[mine] * cos[mine, None]))
    return best if best > 1e-6 else None


def _resolved(spec, process: str, profile):
    """`spec` as `process` cuts it. Off FDM a hole is cut nominal, whatever the profile's FDM fields say: what the
    resolution reads of them (its `max_overhang`) is not recorded, so a cnc part's findings stay keyed by its own
    fields (`cnc_lints.LINT_FIELDS`)."""
    from aicad.profile import recording_reads

    if process == "fdm":
        return spec.resolve(process, profile)
    with recording_reads():
        return spec.resolve(process, profile)


def _made(node, profile) -> list[Diagnostic]:
    from aicad.core.features import Holes
    from aicad.kernel.cnc_lints import SKIPPED, _diag, _feature_faces
    from aicad.kernel.hole_checks import _outline, hole_axes
    from aicad.kernel.holes import Outline
    from aicad.kernel.lint import _face_sources
    from aicad.process import print_direction_of, process_of, turn_axis_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if not holes or node.local_body is None:
        return []
    process = process_of(part, profile).value
    made = process != "none"
    # a teardrop's point (the print direction) is FDM's alone: a cnc part's findings read no profile field for it
    direction = print_direction_of(part, profile).value if process == "fdm" else None
    turn = turn_axis_of(part, profile).value if process in ("turn", "gear") else None  # a gear's blank is turned
    table, source = node.local_body.table.faces, _face_sources(node)
    near = _Near(node.local_body.shape)
    far = _diagonal(node.local_body.shape) + 1.0
    out = []
    for h in holes:
        walls = _cylinders(table, h)
        resolved = _resolved(h.spec, process, profile) if h.spec is not None else None
        d = 2 * h.r if resolved is None else resolved.segments[-1].d
        fastener = made and h.spec is not None and h.spec.purpose in FASTENER
        nominal = d
        if fastener and h.spec.purpose == "tapped":
            nominal = h.spec.item.d.value if hasattr(h.spec.item, "d") else h.spec.item.major_d.value
        breaks, thin, n = [], [], 0
        for a in hole_axes(node, h):
            n += 1
            plate = fastener and not (turn is not None and _coaxial(a, turn))  # EN 1993-1-8's edge rule applies
            outline = Outline(h.r) if resolved is None else _outline(a, h, resolved, direction)
            if resolved is not None and resolved.thread is not None:  # a modelled thread: read from past its roots
                t = resolved.thread
                outline = Outline(max(t.crest_r, t.root_r) + abs(t.clearance) + OFF)
            beside = _beside(outline)
            depth = h.depth if h.depth is not None else _own_depth(walls, a)
            if depth is None:
                depth = _depth(near.around([a.at(-far), a.at(far)], beside + 1.0), a, beside, far)
            stages = _stages(h, resolved, outline, depth or 0.0)
            if not stages:
                continue
            # as far as a finding reads: a break-out's 0.1mm past the side, a fastener's 1.2·d from its centre
            pad = max(EDGE_D * nominal if plate else 0.0, max(_beside(st[1]) for st in stages) + BREAKOUT) + 0.5
            rays = near.around([a.at(0.0), a.at(depth or 0.0)], pad)
            for what, shape, start, end in stages:
                wall, point, reach = _wall(rays, a, shape, start, end, pad, ROUGH)
                near_line = wall is None or wall < BREAKOUT + SLACK * (_beside(shape) + wall) or (
                    plate and what == "bore" and reach < EDGE_D * nominal * (1 + SLACK))
                if near_line:
                    wall, point, reach = _wall(rays, a, shape, start, end, pad)
                if wall is None:
                    continue
                if wall < BREAKOUT:
                    breaks.append((wall, what, a, point, shape.r))
                elif plate and what == "bore" and reach < EDGE_D * nominal - 1e-6:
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


def _coaxial(a, axis: tuple) -> bool:
    """Whether hole axis `a` runs along a turned part's turn `axis` (a direction through the part's origin)."""
    n = math.sqrt(sum(x * x for x in axis))
    axis = tuple(x / n for x in axis)
    if abs(abs(sum(x * y for x, y in zip(a.direction, axis))) - 1) > 1e-6:
        return False
    along = sum(p * x for p, x in zip(a.point, axis))
    return math.dist(a.point, tuple(along * x for x in axis)) <= 1e-4


def _count(k: int, n: int) -> str:
    return "its hole" if n == 1 else f"{k} of its {n} holes" if k != n else f"its {n} holes"


def _verb(count: str, one: str, many: str) -> str:
    return one if count == "its hole" else many


def lint(shape, part, names, sources, profile) -> list[Diagnostic]:
    """`BODY_LINTS`' entry: the part's findings (`findings`)."""
    node = getattr(sources, "node", None)
    return [] if node is None else findings(node, profile)
