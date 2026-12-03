"""The `hole-edge` lint (every process): how much material each hole leaves between its side and the body's edge.

A hole drilled too near its part's edge breaks out of it (its circle crosses the outline: the screw or the well round
it shows through the side) or leaves a sliver that tears out under load. No other lint reads it on every process:
`cnc-thin-wall` reads a cnc part's chords and `thin-wall` an FDM part's flat walls, while a bought-in part (process
"none") or an SLS one got nothing, so a board whose holes were placed off its outline drew no finding.

Per hole (a pattern's instance; of several `at` in one feature, those alike are counted together), each stage of each
hole as cut: its bore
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

A finding flags only the holes that fail (`Tag.index`: `allow("hole-edge", on=self.holes[3], reason=...)` covers one,
`on=self.holes` them all). A break-out also flags where it breaks out (`_Places`, a `Place` flag): the face sharing an
edge with the hole's own faces whose edge passes nearest the break-out's point on the hole's side (a gallery's wall, a
pocket's floor, the outline face the side cuts through; a wall thinner than `BREAKOUT` left there, which shares no
edge with the hole, the face its ray leaves the material by), one finding per hole and place, so
`allow("hole-edge", on=self.transfer, with_=self.gallery, reason=...)` covers the transfer holes' break-outs into the
gallery and leaves the far ends through the outline (#57.5, #60.1); `on=` alone covers the hole wherever it breaks out.
A drilling started in air, on a boss's curved face or on a leaning face is read from where it has wholly entered the
part (`_entry`, #55.3): before that it is entering it, not breaking out of it. A pocket, step or notch open at the mouth
that the hole's side cuts into (its floor lower down, square to the axis) is not the entry: the hole breaks out into it.

Nut traps, belt clamps and panel cut-outs are pockets, not drilled holes, and are not read (`kernel.lint_common.SKIPPED`).
A cnc part's findings are made with its CNC ones and kept beside its body in a build cache (its lints module's `HOLE_EDGE`: `cnc_lints`' "Stored"); any other part's are made on each build (each hole's
rays test only the faces near it: 441 holes in a plate read in about 0.3s)."""
import math
from dataclasses import dataclass
from importlib import import_module

import numpy as np
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.IntCurveSurface import IntCurveSurface_In, IntCurveSurface_Out

from aicad.diagnostics import Diagnostic, subject_of
from aicad.kernel.common import edge_faces
from aicad.kernel.faces import FaceKey
from aicad.kernel.lint_common import SKIPPED, _face_names, _face_sources, face_diag as diag, feature_faces as _feature_faces
from aicad.kernel.lint_common import subject_key, unique_faces as _unique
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


def _wall(rays, a, outline, start: float, end: float, pad: float, count: int = ANGLES, opens: list | None = None) -> \
        tuple[float | None, tuple | None, float | None]:
    """The thinnest wall round hole `a` between `start` and `end` along its axis: `(wall, point, reach)`, `reach` the
    least distance from the axis to where a ray leaves the body (the centre's edge distance); wall 0 where
    the hole breaks out (a ray from the axis meets no wall at the hole's side, in a slice that meets material, unless
    the hole runs on past the material all round, `_beyond`, and the slice lies past it that way, `_past`); None
    where no slice meets material. A slice where most rays meet their first face past the side (a wider section: a
    chamfer, a counterbore above) is not read. `rays` holds only the faces within `pad` of the hole (`_Near`): a ray
    that meets its side and no face after it runs on past `pad`, a wall of `pad` at the least. `count` rays round.
    `opens`, when given, gets `(point, face)` of each reading under `BREAKOUT` (where it breaks out): the point on the
    hole's side, and for a wall left there (not none), the face its ray leaves the material by, else None."""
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
            if opens is not None and wall < BREAKOUT:
                # a thin wall's place is the face its ray leaves the material by (it shares no edge with the hole)
                through = rays.face(centre, a.radial(angles[k]), pad, out, False) if wall > 0 else None
                opens.append((a.at(depth, sides[k], angles[k]), through))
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

    def _hits(self, start, direction, far: float) -> list[tuple[float, bool, int]]:
        """`(along, into the material, face index)` of each crossing of the ray from `start` along `direction` up to
        `far`, unsorted."""
        line = gp_Lin(gp_Pnt(*start), gp_Dir(*direction))
        hits = []
        for k in self.faces:
            hit = self.near.hit(k)
            hit.Perform(line, 1e-9, far)
            if hit.IsDone():
                for i in range(1, hit.NbPnt() + 1):
                    way = hit.Transition(i)
                    if way in (IntCurveSurface_In, IntCurveSurface_Out):
                        hits.append((hit.WParameter(i), way == IntCurveSurface_In, k))
        return hits

    def face(self, start, direction, far: float, t: float, into: bool):
        """The face the ray from `start` along `direction` crosses at `t` (into the material, or out of it), or None."""
        faces = [(abs(u - t), k) for u, way, k in self._hits(start, direction, far) if way == into and abs(u - t) <= SEAM]
        return self.near.faces[min(faces)[1]] if faces else None

    def first_in(self, start, direction, far: float):
        """`(along, face)` where the ray from `start` along `direction` first crosses into the material up to `far`
        (a touch too: `runs`' first run), or None where it meets none."""
        runs = self.runs(start, direction, far)
        if not runs:
            return None
        return runs[0][0], self.face(start, direction, far, runs[0][0], True)

    def runs(self, start, direction, far: float) -> list[tuple[float, float | None]]:
        """The material the ray from `start` (outside it) along `direction` passes through up to `far`: `(in, out)`
        runs in order, `out` None for one still in the material at `far`. Crossings under `SEAM` apart are one: each
        way into the material (a thread's seam, an edge between two faces) is one entry; into and out of it at once
        (a hole's side touching the body's edge) is a run of no length."""
        hits = sorted((t, way) for t, way, _ in self._hits(start, direction, far))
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
        breaks, thin = [], []
        axes = hole_axes(node, h)
        n = len(axes)
        for a in axes:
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
            widest = max(_beside(st[1]) for st in stages)
            pad = max(EDGE_D * nominal if plate else 0.0, widest + BREAKOUT) + 0.5
            rays = near.around([a.at(-1.0), a.at(depth or 0.0)], pad)
            entry = None  # #55.3: a drilling started in air or on a curved face; read only near the line (its rays
            # along the axis cross the faces round every other hole: 441 holes in a plate took 3s)
            for what, shape, start, end in stages:
                opens: list = []
                wall, point, reach = _wall(rays, a, shape, start, end, pad, ROUGH)
                near_line = wall is None or wall < BREAKOUT + SLACK * (_beside(shape) + wall) or (
                    plate and what == "bore" and reach < EDGE_D * nominal * (1 + SLACK))
                if not near_line:
                    continue
                if entry is None:
                    entry = _entry(rays, a, widest, depth or 0.0)
                start = max(start, entry)
                if end <= start + SEAM:
                    continue
                wall, point, reach = _wall(rays, a, shape, start, end, pad, opens=opens)
                if wall is None:
                    continue
                if wall < BREAKOUT:
                    breaks.append((wall, what, a, point, shape.r, opens or [(point, None)]))
                elif plate and what == "bore" and reach < EDGE_D * nominal - 1e-6:
                    thin.append((reach, wall, a, point))
        if not breaks and not thin:
            continue
        size = f"Ø{d:g}mm" if h.spec is None else f"{h.spec} (Ø{d:g}mm)"
        mine = _Instances(table, h, source, axes)
        places = _Places(node, source)
        groups: dict = {}  # (the hole's subject, where it breaks out) -> [(reading, place faces)]
        for wall, what, a, _, r, opens in breaks:
            own = mine.faces(a)
            found: dict = {}  # place subject -> (its faces, the readings there)
            for p, through in opens:
                face = through if through is not None else places.at(p, own)
                key = places.key(face)
                found.setdefault(key, ([], []))
                if face is not None and not any(face.IsSame(f) for f in found[key][0]):
                    found[key][0].append(face)
                found[key][1].append(p)
            for key, (where, points) in found.items():  # located at its first point there
                groups.setdefault((mine.key(own), key), []).append(((wall, what, a, points[0], r), own, where))
        for (_, key), group in groups.items():
            (wall, what, a, point, r), _, _ = min(group, key=lambda g: g[0][0])
            own = _unique(f for g in group for f in g[1])
            where = _unique(f for g in group for f in g[2])
            count = _count(len({id(g[0][2]) for g in group}), n)
            name = mine.target(a)
            into = f"through {places.name(where)}" if where else "of the body's edge"
            allow = f"allow('{CODE}', on={name}{places.with_text(where)}, reason=...)"
            out.append(diag("warning", CODE, part,
                             f"{a.name(h)}: {count} ({size}) {_verb(count, 'breaks', 'break')} out {into} (its "
                             f"{what}, Ø{2 * r:g}mm, leaves {wall:.2f}mm of material at its side, under {BREAKOUT:g}mm): "
                             f"the hole shows through the side; fix: move it in from that edge, by at least its radius "
                             f"plus a wall, or check the hole's position against the part's outline (a pattern placed "
                             f"for another outline); or {allow}", source, own, where,
                             measured=f"{wall:.2f}mm", expected=f">= {BREAKOUT:g}mm", location=point))
        thins: dict = {}
        for reach, wall, a, point in thin:
            own = mine.faces(a)
            thins.setdefault(mine.key(own), []).append(((reach, wall, a, point), own))
        for group in thins.values():
            (reach, wall, a, point), _ = min(group, key=lambda g: g[0][0])
            own = _unique(f for g in group for f in g[1])
            count = _count(len({id(g[0][2]) for g in group}), n)
            need = EDGE_D * nominal
            out.append(diag("info", CODE, part,
                             f"{a.name(h)}: {count} ({size}) {_verb(count, 'has its', 'have their')} centre "
                             f"{reach:.2f}mm from the body's edge ({wall:.2f}mm of wall), under {EDGE_D:g}·d = "
                             f"{need:g}mm ({EDGE_SOURCE}, for steel plate: a pointer here, not a rule); fix: move it "
                             f"{need - reach:.2f}mm further in, or widen the part there, where it carries load; or "
                             f"allow('{CODE}', on={mine.target(a)}, reason=...)", source, own,
                             measured=f"{reach:.2f}mm", expected=f">= {need:g}mm", location=point))
    return out + _plates(node, process, holes, near)


def _entry(rays, a, r: float, end: float) -> float:
    """How deep along hole `a`'s axis the drill has wholly entered the part (#55.3): on 8 lines `r` out from its
    axis, parallel to it, from 1mm before its mouth, each line's first entry into material up to `end`; the deepest
    of those that enter where the drill does (`_entering`: on the surface the shallowest of them enters, the face
    the drill first meets, or on a face oblique to the axis there: a boss's curved side, a leaning side face beside
    a spot face); 0 when none lies past the mouth. A drilling started in air, or on a boss's curved face, reads its
    slices from there on: before it the hole is entering the part, not breaking out of it. A line that first meets
    material lower down on a face square to the axis (a pocket's floor, a step's tread, a notch's: the hole's side
    cuts their wall, open at the mouth) does not count: the hole's slices there are read, and it breaks out."""
    found = []
    for k in range(8):
        t = k * math.pi / 4
        hit = rays.first_in(a.at(-1.0, r, t), a.direction, end + 2.0)
        if hit is not None:
            found.append((hit[0] - 1.0, hit[1], a.at(hit[0] - 1.0, r, t)))
    if not found:
        return 0.0
    first = min(found, key=lambda f: f[0])
    deepest = max(depth for depth, face, point in found if _entering(first[1], face, point, a.direction))
    return deepest if deepest > SEAM else 0.0


SQUARE = math.cos(math.radians(1.0))  # a face whose normal lies within 1deg of a hole's axis is square to it


def _entering(face, other, point, direction, tol: float = 1e-3) -> bool:
    """Whether a line beside a hole entering the material at `point` on face `other` enters where the drill does:
    on `face`'s surface (the face the drill first meets; untrimmed: a boss's side split at a seam, a plane's faces
    either side of a hole are one), or on a face oblique to the hole's `direction` there (not square to it: a curved
    or leaning entry). A face square to the axis lower down is a pocket's floor or a step's tread: not the entry."""
    if face is None or other is None:
        return face is other
    if face.IsSame(other):
        return True
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Vec
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface

    pnt = gp_Pnt(*point)
    project = GeomAPI_ProjectPointOnSurf(pnt, BRep_Tool.Surface_s(face))
    if project.NbPoints() > 0 and project.LowerDistance() <= tol:
        return True
    uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(other)).ValueOfUV(pnt, tol)
    normal, at = gp_Vec(), gp_Pnt()
    BRepGProp_Face(other).Normal(uv.X(), uv.Y(), at, normal)
    if normal.Magnitude() <= 1e-12:
        return False
    return abs(normal.Normalized().Dot(gp_Vec(*direction))) < SQUARE


class _Instances:
    """The faces each hole of a `Holes` feature `h` cut (its instance's, `Tag.index`, on a pattern; of several `at`,
    those whose nearest axis is the hole's), and how a finding names it."""

    def __init__(self, table, h, source, axes):
        from OCP.BRepAdaptor import BRepAdaptor_Surface

        self.h, self.source, self.axes = h, source, axes
        self.by_index: dict = {}
        for key, tags in table.items():
            mine = [t for t in tags if t.feature is h]
            if not mine:
                continue
            surface = BRepAdaptor_Surface(key.face)
            u, v = (surface.FirstUParameter() + surface.LastUParameter()) / 2, \
                (surface.FirstVParameter() + surface.LastVParameter()) / 2
            q = surface.Value(u, v)
            for index in {t.index for t in mine}:
                self.by_index.setdefault(index, []).append((key.face, np.array((q.X(), q.Y(), q.Z()))))

    def faces(self, a) -> list:
        """The faces hole `a` cut (every face of the feature when none reads as its own)."""
        faces = self.by_index.get(a.index, [])
        mates = [b for b in self.axes if b.index == a.index]
        if len(mates) >= 2:
            faces = [(f, q) for f, q in faces if min(mates, key=lambda b: _aside(b, q)) is a]
        return [f for f, _ in faces] or [f for group in self.by_index.values() for f, _ in group]

    def key(self, faces) -> frozenset:
        return subject_key(self.source.flags(*faces)) if faces else frozenset({self.h})

    def target(self, a) -> str:
        """How `allow(on=)` names hole `a`: its instance on a pattern, else the feature."""
        return f"self.{self.h.name}" if a.index is None else f"self.{self.h.name}[{a.index}]"


def _aside(a, q) -> float:
    """How far point `q` lies from hole `a`'s axis."""
    n = np.asarray(a.direction, dtype=float)
    off = np.asarray(q, dtype=float) - np.asarray(a.point, dtype=float)
    return float(np.linalg.norm(off - (off @ n) * n))


EDGE_SAMPLES = 24  # points along each edge a hole's faces share with another face, read for the nearest, at the least
EDGE_STEP = 0.5  # mm: and at most this far apart along it (to `EDGE_MOST` points)
EDGE_MOST = 400


class _Places:
    """Where a hole breaks out (W3 §2): of the faces sharing an edge with the hole's own faces (not its own), the one
    whose shared edge passes nearest the break-out's point on the hole's side (the gallery's wall the hole's side
    cuts into, the outline face it cuts through), and how a finding names it. A wall left under `BREAKOUT` (not cut
    through) shares no edge with the hole: its place is the face its ray leaves the material by (`_wall`'s opens)."""

    def __init__(self, node, source):
        self.source, self.path = source, node.part.path
        self.edges = edge_faces(node.local_body.shape)
        self.names = _face_names(node)
        self.memo: dict = {}

    def _candidates(self, own) -> list:
        """`[(face, points along the edge it shares with `own`)]`."""
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.GCPnts import GCPnts_AbscissaPoint
        from OCP.TopAbs import TopAbs_EDGE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        key = frozenset(FaceKey(f) for f in own)
        if key in self.memo:
            return self.memo[key]
        out = []
        for face in own:
            edges = TopExp_Explorer(face, TopAbs_EDGE)
            while edges.More():
                edge = TopoDS.Edge(edges.Current())
                edges.Next()
                if not self.edges.Contains(edge):
                    continue
                others = [TopoDS.Face(f) for f in self.edges.FindFromKey(edge)]
                others = [f for f in others if not any(f.IsSame(g) for g in own)]
                if not others:
                    continue
                curve = BRepAdaptor_Curve(edge)
                t0, t1 = curve.FirstParameter(), curve.LastParameter()
                count = min(EDGE_MOST, max(EDGE_SAMPLES, math.ceil(GCPnts_AbscissaPoint.Length_s(curve) / EDGE_STEP)))
                points = np.array([(lambda q: (q.X(), q.Y(), q.Z()))(curve.Value(t0 + (t1 - t0) * k / count))
                                   for k in range(count + 1)])
                out += [(f, points) for f in others]
        self.memo[key] = out
        return out

    def at(self, point, own):
        """The face hole faces `own` break out through at `point` (on the hole's side), or None."""
        found = self._candidates(own)
        if not found:
            return None
        p = np.asarray(point, dtype=float)
        return min(found, key=lambda c: float(np.min(np.linalg.norm(c[1] - p, axis=1))))[0]

    def key(self, face) -> frozenset:
        return subject_key(self.source.flags(face)) if face is not None else frozenset()

    def name(self, faces) -> str:
        return " and ".join(dict.fromkeys(self.names(f) for f in faces))

    def with_text(self, faces) -> str:
        """`, with_=self.<feature>` naming the place's features as `allow(with_=)` takes them; empty for none."""
        named = [f"self.{n}" for n in subject_of(self.source.flags(*faces), self.path)] if faces else []
        if not named:
            return ""
        return f", with_={named[0]}" if len(named) == 1 else f", with_=[{', '.join(named)}]"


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
        out.append(diag("info", CODE, part,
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
