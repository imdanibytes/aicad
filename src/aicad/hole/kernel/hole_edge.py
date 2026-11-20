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
  part's model too: a maker's hole lies inside its part), except a slice past the material that way where the hole
  ends in a cavity (`_beyond`, `_past`: a bottle boss's hole drilled through a tube's wall into its bore, the bike's);
- a made part's (any process but "none") fastener hole (a clearance or tapped hole) whose centre lies nearer the
  edge than `EDGE_D` x its diameter (a tapped hole's nominal: the screw's) is an info: EN 1993-1-8's least edge
  distance for a bolt's hole (`EDGE_SOURCE`), written for steel plate and applied to every material as a pointer,
  not a rule (a boss round a hole, a standoff, reads near its edge by design). An insert's own wall is its
  `insert wall` check's. Not on a turned part's bore coaxial with its turn axis (`_coaxial`: the valve's G3/4 socket):
  a plate's edge rule does not fit a turned fitting, whose wall `fluid.walls_ok` checks.
- a round hole through a plate that no `Holes` feature lists (`plate_holes`: one cut by a `Tool`, as a welded pivot
  tab's pin hole is, or by `Extrude(cut=True)`), on a part of a plate process (`Process.plate`), whose centre lies nearer the
  plate's outline than `EDGE_D` x its own diameter d0 is an info (`_plates`): the least distance round it at the
  plate's mid-depth, as no load direction is known here. `mech.stands_ok` reads a pin's tab along the pin's force
  (`pin_plates`, `PinPlate.reach`): Table 3.3's e1 and e2, and Table 3.4's bearing. The chair's seat tab (2026-10-28
  findings, 6) drew nothing before: its 8.4mm hole was cut by its pin's room, a Tool. On the router the plates' read
  costs about 0.03s of the lint's 1s (182 parts; every round hole there is a Holes feature's, so none is read twice).

Nut traps, belt clamps and panel cut-outs are pockets, not drilled holes, and are not read (`kernel.lint_common.SKIPPED`).
`allow("hole-edge", on=self.holes, reason=...)` accepts one. A cnc part's findings are made with its CNC ones and kept
beside its body in a build cache (its lints module's `HOLE_EDGE`: `cnc_lints`' "Stored"); any other part's are made on each build (each hole's
rays test only the faces near it: 441 holes in a plate read in about 0.3s)."""
import math
from dataclasses import dataclass
from importlib import import_module

import numpy as np
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.IntCurveSurface import IntCurveSurface_In, IntCurveSurface_Out

from aicad.diagnostics import Diagnostic
from aicad.kernel.lint_common import SKIPPED, _face_sources, face_diag as _diag, feature_faces as _feature_faces
from aicad.process import HoleRules, ThreadRules, process_of, processes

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


PLATE_D = 2.0  # a round through-hole is read as a plate's when the material it passes is at most this x its diameter
PLATE_TOL = 0.01  # mm: a plate's faces lie square to its hole's axis at the hole's mouths within this
PLATE_SIDE = 0.25  # mm: the lines beside a plate's hole, parallel to its axis, run this far out from its side
FULL = 2 * math.pi - 1e-3  # a hole's faces go all the way round its axis


@dataclass(frozen=True)
class PlateHole:
    """A round hole through a plate, found on a body's faces (`plate_holes`), in the body's coordinates (mm): the
    `point` on its axis at one mouth, the unit `direction` through the plate, `u` and `v` square to it (the plate's
    plane), its radius `r`, the plate's thickness `t` there, and the hole's `faces`. Reads as a `HoleAxis` does
    (`at`, `radial`), so `_wall` measures round it."""

    point: tuple
    direction: tuple
    u: tuple
    v: tuple
    r: float
    t: float
    faces: tuple = ()

    @property
    def d0(self) -> float:
        return 2 * self.r

    def at(self, depth: float, radius: float = 0.0, angle: float = 0.0) -> tuple:
        c, s = math.cos(angle), math.sin(angle)
        return tuple(p + depth * d + radius * (c * a + s * b)
                     for p, d, a, b in zip(self.point, self.direction, self.u, self.v))

    def radial(self, angle: float) -> tuple:
        c, s = math.cos(angle), math.sin(angle)
        return tuple(c * a + s * b for a, b in zip(self.u, self.v))


def plate_holes(shape, skip=(), near: "_Near | None" = None) -> list[PlateHole]:
    """The round holes through plates in `shape`, whatever cut them (a `Holes` feature, an `Extrude(cut=True)`, a
    `Cut` by a `Tool`): its concave cylindrical faces, grouped by axis and radius, that go all the way round (`FULL`)
    and run through material at most `PLATE_D` x their diameter thick whose faces lie flat and square to the axis at
    both mouths: each of 4 lines `PLATE_SIDE` outside the hole's side, parallel to its axis, that meets material
    meets one run of it from mouth to mouth within `PLATE_TOL` (a hole through a tube's curved wall, a blind hole, a
    boss's bore over a deeper base do not read), and one line at least does. `skip`: faces left out (a `Holes`
    feature's, which its own reading covers)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Vec
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    from aicad.kernel.faces import FaceKey

    skipped = {FaceKey(f) for f in skip}
    groups: list[list] = []  # [point, direction, r, [(face, v0, v1)], u span, xdir]
    found = TopExp_Explorer(shape, TopAbs_FACE)
    while found.More():
        face = TopoDS.Face(found.Current())
        found.Next()
        if skipped and FaceKey(face) in skipped:
            continue
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cyl = surface.Cylinder()
        r = cyl.Radius()
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        pnt, normal = surface.Value((u0 + u1) / 2, (v0 + v1) / 2), gp_Vec()
        BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, pnt, normal)
        axis = cyl.Axis()
        loc, n = axis.Location(), axis.Direction()
        p = np.array((loc.X(), loc.Y(), loc.Z()))
        d = np.array((n.X(), n.Y(), n.Z()))
        q = np.array((pnt.X(), pnt.Y(), pnt.Z())) - p
        radial = q - (q @ d) * d
        if np.array([normal.X(), normal.Y(), normal.Z()]) @ radial >= 0:
            continue  # convex: a boss, a pin, a round end, not a hole
        # its v range as points on the axis
        ends = (p + v0 * d, p + v1 * d)
        x = cyl.XAxis().Direction()
        for g in groups:
            off = p - g[0]
            if abs(abs(d @ g[1]) - 1) <= 1e-9 and np.linalg.norm(off - (off @ g[1]) * g[1]) <= 1e-4 \
                    and abs(r - g[2]) <= 1e-6:
                g[3].append((face, *ends))
                g[4] += u1 - u0
                break
        else:
            groups.append([p, d, r, [(face, *ends)], u1 - u0, np.array((x.X(), x.Y(), x.Z()))])
    out = []
    for p, d, r, faces, span, xdir in groups:
        if span < FULL:
            continue
        along = [float((e - p) @ d) for _, a, b in faces for e in (a, b)]
        lo, hi = min(along), max(along)
        t = hi - lo
        if t <= 1e-6 or t > PLATE_D * 2 * r + 1e-9:
            continue
        ydir = np.cross(d, xdir)
        hole = PlateHole(tuple(p + lo * d), tuple(d), tuple(xdir), tuple(ydir), r, t, tuple(f for f, _, _ in faces))
        near = near or _Near(shape)
        rays = near.around([hole.at(-1.0), hole.at(t + 1.0)], r + PLATE_SIDE + 1.0)
        met = 0
        for k in range(4):
            runs = rays.runs(hole.at(-1.0, r + PLATE_SIDE, k * math.pi / 2), hole.direction, t + 2.0)
            if not runs:
                continue
            first = runs[0]
            if first[1] is None or abs(first[0] - 1.0) > PLATE_TOL or abs(first[1] - 1.0 - t) > PLATE_TOL:
                met = -1
                break
            met += 1
        if met > 0:
            out.append(hole)
    return out


def reach(near: "_Near", hole: PlateHole, direction, far: float) -> float:
    """How far from `hole`'s axis the plate's outline lies along `direction` (a unit vector in its plane), at the
    plate's mid-depth: where the ray from the axis leaves the material it enters at the hole's side (`far` where it
    runs on past that); 0 where it meets no material there (the hole open that way)."""
    n = np.asarray(hole.direction, dtype=float)
    e = np.asarray(direction, dtype=float)
    e = e - (e @ n) * n
    e = e / np.linalg.norm(e)
    centre = hole.at(hole.t / 2)
    rays = near.around([centre, tuple(np.asarray(centre) + far * e)], 1.0)
    runs = rays.runs(centre, tuple(e), far)
    if not runs or runs[0][0] > hole.r + OFF:
        return 0.0
    return far if runs[0][1] is None else runs[0][1]


class PinPlate:
    """A plate a pin passes through (`pin_plates`): its `part`, the `hole` (world coordinates), and `across`, the
    hole's mid-depth along the linkage's normal in its assembly's axes (mm from its origin). `reach(direction)`: the
    plate's outline from the hole's axis along a direction in the assembly's axes (`reach`)."""

    def __init__(self, part, hole: PlateHole, near: "_Near", place, across: float, far: float):
        self.part, self.hole, self.near, self.place, self.across, self.far = part, hole, near, place, across, far

    def reach(self, direction) -> float:
        from OCP.gp import gp_Vec

        v = gp_Vec(*direction)
        if self.place is not None:
            v = v.Transformed(self.place)
        return reach(self.near, self.hole, (v.X(), v.Y(), v.Z()), self.far)


def pin_plates(reader, parts, frame, origin, point, normal, d: float, skip=()) -> list[PinPlate]:
    """The plates among `parts` (and the parts under them, a `MassReader`'s nodes of this build, bought parts and
    tools and `skip` left out) holding a round hole (`plate_holes`) a pin of diameter `d` fits, on the pin's axis:
    through `point` along `normal` (both in `frame`'s axes, the linkage's assembly; `origin` its plane's origin
    there), the hole's axis along it within 1e-6 and through the point within 0.5mm. Each part's plate holes are
    found once per node (kept on it)."""
    from OCP.gp import gp_Pnt, gp_Vec

    from aicad.kernel.mass import nodes as walk

    place = None if frame is None else reader.nodes(frame)[0].placement
    p, n = gp_Pnt(*point), gp_Vec(*normal)
    if place is not None:
        p, n = p.Transformed(place), n.Transformed(place)
    pw, nw = np.array((p.X(), p.Y(), p.Z())), np.array((n.X(), n.Y(), n.Z()))
    nw = nw / np.linalg.norm(nw)
    inverse = None if place is None else place.Inverted()
    skipped = {id(x) for x in skip}
    out, seen = [], set()
    for top in parts:
        for top_node in reader.nodes(top):
            for node in walk(top_node, tools=False):
                if id(node) in seen or node.body is None or node.part.kind == "tool" or id(node.part) in skipped:
                    continue
                seen.add(id(node))
                if process_of(node.part, reader.profile).value == "none":
                    continue
                memo = node.__dict__.get("_plate_holes")
                if memo is None:
                    near = _Near(node.body.shape)
                    memo = (plate_holes(node.body.shape, (), near), near, _diagonal(node.body.shape) + 1.0)
                    node.__dict__["_plate_holes"] = memo
                holes, near, far = memo
                for h in holes:
                    hd = np.asarray(h.direction)
                    off = pw - np.asarray(h.point)
                    if abs(abs(hd @ nw) - 1) > 1e-6 or np.linalg.norm(off - (off @ hd) * hd) > 0.5 or \
                            2 * h.r < d - 1e-6:
                        continue
                    mid = gp_Pnt(*h.at(h.t / 2))
                    if inverse is not None:
                        mid = mid.Transformed(inverse)
                    across = sum((c - o) * k for c, o, k in zip((mid.X(), mid.Y(), mid.Z()), origin, normal))
                    out.append(PinPlate(node.part, h, near, place, across, far))
    return out


def findings(node, profile) -> list[Diagnostic]:
    """`node`'s `hole-edge` findings: where its process's lints module holds them among its own (`HOLE_EDGE`: the CNC
    lints, stored beside the body in a build cache and replayed on a hit, as they are), from its `findings`; any other
    part's made once per node and profile."""
    module = processes()[process_of(node.part, profile).value].lints_module
    lints = import_module(module) if module is not None else None
    if lints is not None and vars(lints).get("HOLE_EDGE"):
        return [d for d in lints.findings(node, profile) if d.code == CODE]
    memo = node.__dict__.get("_hole_edge")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_hole_edge"] = (profile, found)
    return found


def _stages(holes, resolved, outline, depth: float) -> list[tuple[str, object, float, float]]:
    """`(what, outline, from, to)` of each stage of one hole down its axis (mm from its mouth): a seat's widest circle
    over the seat, then the bore below it to `depth` (the hole's own, or a through hole's run beside it)."""
    from aicad.hole.kernel.holes import HoleOutline

    if resolved is None:
        return [("bore", outline, 0.0, depth)]
    seat = [s for s in resolved.segments if s.role == "seat"]
    top = sum(s.length or 0.0 for s in seat)
    out = []
    if seat and top > 1e-6:
        widest = max(max(s.d, s.d_end or 0.0) for s in seat) / 2
        out.append(("seat", HoleOutline(widest), 0.0, top))
    if depth > top + 1e-6:
        out.append(("bore", outline, top, depth))
    return out


def _wall(rays, a, outline, start: float, end: float, pad: float, count: int = ANGLES) -> \
        tuple[float | None, tuple | None, float | None]:
    """The thinnest wall round hole `a` between `start` and `end` along its axis: `(wall, point, reach)`, `reach` the
    least distance from the axis to where a ray leaves the body (the centre's edge distance); wall 0 where
    the hole breaks out (a ray from the axis meets no wall at the hole's side, in a slice that meets material, unless
    the hole runs on past the material all round, `_beyond`, and the slice lies past it that way, `_past`); None
    where no slice meets material. A slice where most rays meet their first face past the side (a wider section: a
    chamfer, a counterbore above) is not read. `rays` holds only the faces within `pad` of the hole (`_Near`): a ray
    that meets its side and no face after it runs on past `pad`, a wall of `pad` at the least. `count` rays round."""
    angles = [2 * math.pi * k / count for k in range(count)]
    sides = [outline.extent(t) for t in angles]
    best, reach = (None, None), None
    memo: dict = {}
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
            if (not f or late[k]) and _beyond(rays, a, outline, end, memo) and \
                    _past(rays, a, sides[k] + OFF, angles[k], depth, end):
                continue  # the slice lies past the material that way (a radial hole into a tube's bore)
            if not f or late[k]:
                wall, out = 0.0, 0.0
            else:
                out = pad if f[0][1] is None else f[0][1]
                wall = out - f[0][0]
            if best[0] is None or wall < best[0]:
                best = (wall, a.at(depth, sides[k], angles[k]))
            reach = out if reach is None else min(reach, out)
    return (*best, reach)


def _beyond(rays, a, outline, end: float, memo: dict) -> bool:
    """Whether hole `a` runs on past the material beside it all round: none of 8 lines `OFF` outside its side,
    parallel to its axis, is still in material at the stage's `end` (a radial hole drilled 2mm into a tube whose
    wall is 1.2mm: it ends in the bore). Kept in `memo` for the stage."""
    if "beyond" not in memo:
        stop = end + 1.0
        reached = False
        for k in range(8):
            t = k * math.pi / 4
            for t_in, out in rays.runs(a.at(-1.0, outline.extent(t) + OFF, t), a.direction, end + 2.0):
                if t_in < stop - 0.01 and (out is None or out > stop - 0.01):
                    reached = True
                    break
            if reached:
                break
        memo["beyond"] = not reached
    return memo["beyond"]


def _past(rays, a, r: float, angle: float, depth: float, end: float) -> bool:
    """Whether hole `a`'s slice at `depth` lies past the material at `angle`: the line `r` out from its axis that way,
    parallel to it, met material above the slice and meets none from the slice down to the stage's `end` (a hole
    drilled radially through a tube's wall into its bore: its deeper slice lies in the bore, where a ray along the
    tube meets nothing, which is not a break-out). A line that meets no material above the slice (a hole open at its
    side there), or meets material again below it (a channel crossing the hole's side: the router's motor plates'
    key channel into the pilot), leaves it a break-out."""
    runs = rays.runs(a.at(-1.0, r, angle), a.direction, end + 2.0)
    at, stop = depth + 1.0, end + 1.0  # along the line, from its start 1mm above the mouth
    above = any(out is not None and out < at - SEAM for _, out in runs)
    below = any(t_in < stop and (out is None or out > at + SEAM) for t_in, out in runs)
    return above and not below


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
    """`spec` as `process` cuts it. Where its `HoleRules` and `ThreadRules` add nothing (off FDM) a hole is cut
    nominal, whatever the profile's FDM fields say: what the resolution reads of them (its `max_overhang`) is not
    recorded, so a cnc part's findings stay keyed by its own fields (`cnc_lints.LINT_FIELDS`)."""
    from aicad.profile import recording_reads

    made = processes()[process]
    if made.holes != HoleRules() or made.threads != ThreadRules():
        return spec.resolve(process, profile)
    with recording_reads():
        return spec.resolve(process, profile)


def _made(node, profile) -> list[Diagnostic]:
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import _outline, hole_axes
    from aicad.hole.kernel.holes import HoleOutline
    from aicad.process import print_direction_of, turn_axis_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if node.local_body is None:
        return []
    process = process_of(part, profile).value
    if not holes:
        return _plates(node, process, [])
    made = process != "none"
    # a teardrop's point (the print direction) is a process's that cuts teardrops (FDM's): a cnc part's findings read
    # no profile field for it
    direction = print_direction_of(part, profile).value if processes()[process].holes.teardrop else None
    turn = turn_axis_of(part, profile).value if processes()[process].turned else None  # a lathe's (a gear's blank)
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
            outline = HoleOutline(h.r) if resolved is None else _outline(a, h, resolved, direction)
            if resolved is not None and resolved.thread is not None:  # a modelled thread: read from past its roots
                t = resolved.thread
                outline = HoleOutline(max(t.crest_r, t.root_r) + abs(t.clearance) + OFF)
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
    return out + _plates(node, process, holes, near)


def _plates(node, process: str, holes, near=None) -> list[Diagnostic]:
    """The info on each round hole through a plate (`plate_holes`) that no `Holes` feature of the part lists (one
    cut by a `Tool`, an `Extrude(cut=True)`), on a part of a plate process (`Process.plate`): its centre nearer the plate's outline
    than `EDGE_D` x its own diameter d0 (EN 1993-1-8 Table 3.3's e1, e2 >= 1.2 d0), the least distance round it at
    the plate's mid-depth (no load direction is known here: `mech.stands_ok` reads a pin's along its force)."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.holes import HoleOutline

    if not processes()[process].plate:
        return []
    shape = node.local_body.shape
    table = node.local_body.table.faces
    listed = [f for h in node.part.features if isinstance(h, Holes) for f in _feature_faces(table, h)]  # nut traps too
    near = near or _Near(shape)
    found = plate_holes(shape, listed, near)
    if not found:
        return []
    source, part, out = _face_sources(node), node.part, []
    for a in found:
        need = EDGE_D * a.d0
        pad = need + 0.5
        rays = near.around([a.at(0.0), a.at(a.t)], pad)
        outline = HoleOutline(a.r)
        wall, point, at = _wall(rays, a, outline, 0.0, a.t, pad, ROUGH)
        if wall is not None and at < need * (1 + SLACK):
            wall, point, at = _wall(rays, a, outline, 0.0, a.t, pad)
        if wall is None or at >= need - 1e-6:
            continue
        where = "(" + ", ".join(f"{c:.1f}" for c in a.at(a.t / 2)) + ")"
        out.append(_diag("info", CODE, part,
                         f"a Ø{a.d0:g}mm hole through its {a.t:g}mm plate at {where} (cut by a Tool or a cut, not a "
                         f"Holes feature) has its centre {at:.2f}mm from the plate's edge ({wall:.2f}mm of material "
                         f"round it), under {EDGE_D:g}·d0 = {need:g}mm ({EDGE_SOURCE}; the least distance round it, "
                         f"no load direction known: a pointer, not a rule; mech.stands_ok reads a pin's tab along its "
                         f"force); fix: widen the plate round the hole by {need - at:.2f}mm where it carries load, "
                         f"or allow('{CODE}', on=<the cut>, reason=...)", source, list(a.faces),
                         measured=f"{at:.2f}mm", expected=f">= {need:g}mm", location=point))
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
    """`kernel.lint.body_lints()`' entry: the part's findings (`findings`)."""
    node = getattr(sources, "node", None)
    return [] if node is None else findings(node, profile)
