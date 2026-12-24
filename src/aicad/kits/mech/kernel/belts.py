"""Belts in the kernel (G2b spec §2): a `mech.Belt`'s wraps' and clamps' frames, read once its assembly has placed
its other children (`port_frame`), solved in the plane of its first wrap (`aicad.kits.mech.belt_path`), and its band:
a 1.38mm x width rectangle from the belt's tooth tips to its back, swept along the pitch-line path
(`BRepOffsetAPI_MakePipeShell`: 0.9ms for an open belt, G2b plan, Measured 2). `BeltBody` is what the kernel asks of it
(`aicad.flexible`): its body as placed, its band re-solved at a sweep's step from the moved frames
(`solve_belt(..., moves=)`), the length to buy; `pull` is the load it puts on the frame (`aicad.structure.loading`).

All lengths mm, in the assembly's own frame."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.GC import GC_MakeArcOfCircle
from aicad.kernel.occt_errors import OCCT_ERRORS
from OCP.gp import gp_Dir, gp_Pnt

from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.flexible_body import BandBroken, FlexibleBody
from aicad.kernel.tagged import TaggedShape
from aicad.core.part import Assembly
from aicad.core.units import mm
from aicad.core.units import newtons_record as _n
from aicad.kernel.units import frame_of, rel, unit_of
from aicad.kits.mech.belt import BeltError, span_tension
from aicad.kits.mech.belt_path import Arc2, Circle2, PathError, Point2, solve, teeth_in_mesh
from aicad.refs.tags import Tag, TagTable
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot
from aicad.core.vec import unit as _unit
from aicad.kernel.common import moved_point as _moved
from aicad.structure.loading import Acting, PointLoad

PLANE_TOL = 0.5  # mm: a wrap's belt frame or a clamp's point off the belt's plane
AXIS_TOL = 0.25  # deg: a wrap's axis off the plane's normal (Gates' 1/4, p. 64)
ENGAGED_PLAIN = 12.0  # mm: an end that is a plain frame port engages six teeth (Polytech's minimum)
PIECE_TOL = 1e-4  # mm: a span or an arc shorter than this is left out of the band's spine (OCCT-047)


@dataclass(frozen=True)
class Plane:
    """The belt's plane: `origin`, in-plane axes `e1`, `e2`, normal `n` (all in the assembly's frame)."""

    origin: tuple
    e1: tuple
    e2: tuple
    n: tuple

    def off(self, p) -> float:
        return _dot(tuple(a - b for a, b in zip(p, self.origin)), self.n)

    def to2(self, p) -> tuple:
        d = tuple(a - b for a, b in zip(p, self.origin))
        return _dot(d, self.e1), _dot(d, self.e2)

    def dir2(self, d) -> tuple:
        x, y = _dot(d, self.e1), _dot(d, self.e2)
        L = math.hypot(x, y)
        return (x / L, y / L) if L > 1e-12 else (1.0, 0.0)

    def to3(self, q, h: float = 0.0) -> tuple:
        return tuple(o + q[0] * a + q[1] * b + h * c for o, a, b, c in zip(self.origin, self.e1, self.e2, self.n))

    def dir3(self, d) -> tuple:
        return tuple(d[0] * a + d[1] * b for a, b in zip(self.e1, self.e2))


@dataclass(frozen=True)
class ClampEnd:
    """A clamp end: its `port`, the `point` (2D) where the belt leaves it at the pitch line, its exit `direction`
    (2D, toward its neighbouring wrap), `engagement` (mm of belt it holds), its `owner` part."""

    port: object
    point: tuple
    direction: tuple
    engagement: float
    owner: object


@dataclass(frozen=True)
class Solved:
    """A belt solved: its `plane`, `path` (`Path2`), `circles` (one per wrap), `ends` (open) or (), `tooth_side`
    (+1: the teeth on the belt's left, seen from the plane's normal: the side of the driving pulley's centre,
    `solve_belt`), the `thickness`, `pitch_height` and `width`."""

    belt: object
    plane: Plane
    path: object
    circles: tuple
    ends: tuple
    tooth_side: int
    thickness: float
    pitch_height: float
    width: float

    @property
    def length(self) -> float:
        """The pitch-line path's length (mm)."""
        return self.path.length

    @property
    def purchase(self) -> float:
        """An open belt's length to cut: the path and both clamps' engagement, rounded up to an even mm (whole
        teeth); a closed loop's path length."""
        if self.path.closed:
            return self.length
        total = self.length + sum(e.engagement for e in self.ends)
        return 2.0 * math.ceil(total / 2.0 - 1e-9)

    def arc_deg(self, i: int) -> float:
        return self.path.arcs[i].degrees

    def teeth(self, i: int) -> int | None:
        """Wrap `i`'s teeth in mesh (Gates), or None for a smooth one."""
        n = self.belt.wraps[i].spec.teeth
        return None if n is None else teeth_in_mesh(self.arc_deg(i), n)

    def side(self, i: int) -> str:
        """"teeth" or "back": the side of the belt wrap `i` runs on."""
        return "teeth" if self.belt.wraps[i].sense == self.tooth_side else "back"

def _key(node: Built, port) -> str:
    """The moves key of what holds `port` (W1 feasibility): its own part's or assembly's path below
    `node`, a forwarded port followed down to the port it re-exposes (its owner as given, the forwarding assembly,
    is no unit, so no step moved it)."""
    from aicad.core.part import port_origin

    return rel(node, port_origin(port).owner)


def wrap_frame(node: Built, wrap, moves: dict | None = None, source: str | None = None) -> tuple[tuple, tuple]:
    """`(origin, axis)` of a wrap's belt mid-plane: a pulley's or an idler's `belt` port; a bearing stack's
    bearings' `centre` ports, averaged (the stack's middle). A stack whose bearings are not on one axis (a centre more
    than `PLANE_TOL` off the first's axis, or an axis more than `AXIS_TOL` off it) is `bad-belt` at `source`."""
    found = []
    ports = [wrap.part.belt] if wrap.spec.kind != "bearing" else [p.centre for p in wrap.parts]
    for port in ports:
        frame = port_frame(node, port)
        trsf = None if moves is None else moves.get(_key(node, port))
        found.append(_moved(frame.origin, frame.n, trsf))
    (o0, a0), cos_tol = found[0], math.cos(math.radians(AXIS_TOL))
    a0 = _unit(a0)
    for (o, a), part in zip(found[1:], wrap.parts[1:]):
        d = tuple(x - y for x, y in zip(o, o0))
        along = _dot(d, a0)
        off = math.sqrt(max(0.0, _dot(d, d) - along * along))
        if off > PLANE_TOL or abs(_dot(_unit(a), a0)) < cos_tol:
            raise BeltError(f"the bearing stack {wrap.spec.label} is not on one axis: {part.path} is {off:.3g}mm off "
                            f"{wrap.part.path}'s axis, its own axis "
                            f"{math.degrees(math.acos(min(1.0, abs(_dot(_unit(a), a0))))):.3g}deg off it: place the "
                            f"stack's bearings on one shaft (at_each with the same x and y, only z apart), within "
                            f"{PLANE_TOL:g}mm and {AXIS_TOL:g}deg", source=source)
    origin = tuple(sum(p[k] for p, _ in found) / len(found) for k in range(3))
    return origin, found[0][1]


def end_exits(node: Built, port, moves: dict | None = None) -> list[tuple[tuple, tuple, float]]:
    """A clamp end's exits `(point, direction, engagement)` in the assembly's frame: a frame port's origin and u
    (12mm engaged: six teeth); a `mech.belt_clamp` port's two slot ends, each on the belt's pitch line
    (`clamp_pitch_offset` from the slot's centre line, away from its ridges) and mid-plane (half the belt's width
    + `CLAMP_DEPTH` below the face), its direction out of the slot, engaging the clamp's teeth x 2mm (a plain
    slot's length). `solve_belt` takes the exit nearer the end's wrap."""
    from aicad.core.features import Holes
    from aicad.hole.make import clamp_axes
    from aicad.kits.mech.belt_clamp import CLAMP_DEPTH, clamp_pitch_offset

    frame = port_frame(node, port)
    trsf = None if moves is None else moves.get(_key(node, port))
    ref = port.ref
    if isinstance(ref, Holes) and ref.spec is not None and ref.spec.purpose == "belt_clamp":
        spec = ref.spec
        a, c, side = clamp_axes(spec, frame.u, frame.v)
        off = -side * clamp_pitch_offset(spec)
        down = spec.item.width.value / 2 + CLAMP_DEPTH.value
        L = spec.clamp_length.value
        engaged = 2.0 * spec.teeth if spec.teeth else L
        out = []
        for s in (1, -1):
            p = tuple(o + s * L / 2 * x + off * y - down * z for o, x, y, z in zip(frame.origin, a, c, frame.n))
            point, direction = _moved(p, tuple(s * x for x in a), trsf)
            out.append((point, direction, engaged))
        return out
    point, u = _moved(frame.origin, frame.u, trsf)
    return [(point, u, ENGAGED_PLAIN)]


NORMAL_TIE = 1e-6  # components of the axis within this of its largest count as tied: the lowest index decides


def _normal(n, placement=None) -> tuple:
    """The plane's normal: the first wrap's axis, turned so its largest component *in the belt's declaring assembly's
    axes* is positive (a belt is seen from its assembly's +z, or +x or +y when it stands up), `placement` mapping
    those axes to the frames' (None: the same). The senses were written in that assembly's axes, so the rule is read
    there: an assembly placed upside down or on a -x face solves as it does flat. Components within
    `NORMAL_TIE` of the largest tie, and the first of them (x, then y, then z) decides, so a plane at 45deg does not
    flip its normal, and every sense, on float noise."""
    local = n
    if placement is not None:
        d = gp_Dir(*n).Transformed(placement.Inverted())
        local = (d.X(), d.Y(), d.Z())
    big = max(abs(c) for c in local)
    k = next(i for i in range(3) if abs(local[i]) >= big - NORMAL_TIE)
    return tuple(-c for c in n) if local[k] < 0 else tuple(n)


def _declaring(node: Built, belt):
    """The placement (local to the frames' axes) of the assembly that declared `belt`: `node`'s own, or the
    sub-assembly's below it that holds the belt (a flat view's units, A1)."""
    from aicad.kernel.units import node_below

    owner = getattr(belt, "owner", None)
    held = node if owner is None or owner is node.part else (node_below(node, owner) or node)
    return held.placement


def solve_belt(node: Built, belt, moves: dict | None = None) -> Solved:
    """`belt` (a direct child of `node`'s part) solved from its wraps' and ends' frames in `node`, each owner moved
    by `moves` (a sweep step's world transforms by unit name; None: as placed). The belt's teeth face the driving
    (loaded) `Pulley`: the side its sense puts its centre on; with no pulley among the wraps (a belt round toothed
    idlers alone), the first toothed wrap's. `bad-belt` at the belt's line for a wrap off the plane, a bearing stack
    off one axis, a toothed wrap on the belt's back, an end off the plane, or a path that cannot be solved."""
    spec, src = belt.spec, belt.source
    frames = [wrap_frame(node, w, moves, src) for w in belt.wraps]
    origin0, axis0 = frames[0]
    n = _normal(_unit(axis0), _declaring(node, belt))
    plane_x = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    e1 = _unit(tuple(a - _dot(plane_x, n) * b for a, b in zip(plane_x, n)))
    plane = Plane(origin0, e1, _cross(n, e1), n)
    cos_tol = math.cos(math.radians(AXIS_TOL))
    for (o, a), w in zip(frames, belt.wraps):
        if abs(_dot(_unit(a), n)) < cos_tol or abs(plane.off(o)) > PLANE_TOL:
            raise BeltError(f"{w.spec.label} is off the belt's plane ({abs(plane.off(o)):.3g}mm from "
                            f"{belt.wraps[0].spec.label}'s belt mid-plane, its axis "
                            f"{math.degrees(math.acos(min(1.0, abs(_dot(_unit(a), n))))):.3g}deg off): every wrap's "
                            f"belt port on one plane, its axis square to it, within {PLANE_TOL:g}mm and {AXIS_TOL:g}deg "
                            f"(a belt that changes height is not modelled)", source=src)
    driver = next((w for w in belt.wraps if w.spec.loaded), None) or next(w for w in belt.wraps if w.spec.teeth)
    tooth_side = driver.sense
    ph, t = spec.pitch_height.value, spec.thickness.value
    circles = []
    for (o, _), w in zip(frames, belt.wraps):
        teeth_side = w.sense == tooth_side
        if w.spec.teeth and not teeth_side:
            raise BeltError(f"{w.spec.label} is toothed but runs on the belt's back: wrap it the other way (its sense), "
                            f"or use a smooth idler on the back", source=src)
        r = w.spec.pd / 2 if w.spec.teeth else (w.spec.od / 2 + (ph if teeth_side else t - ph))
        circles.append(Circle2(plane.to2(o), r, w.sense))
    ends = ()
    if belt.ends is not None:
        made = []
        for i, port in enumerate(belt.ends):
            neighbour = circles[0] if i == 0 else circles[-1]
            exits = end_exits(node, port, moves)
            point, direction, engaged = min(exits, key=lambda e: math.dist(plane.to2(e[0]), neighbour.centre))
            if abs(plane.off(point)) > PLANE_TOL:
                raise BeltError(f"the clamp {port} is {abs(plane.off(point)):.3g}mm off the belt's plane: its frame at "
                                f"the pitch line on the belt's mid-plane, within {PLANE_TOL:g}mm", source=src)
            made.append(ClampEnd(port, plane.to2(point), plane.dir2(direction), engaged, port.owner))
        ends = tuple(made)
    try:
        path = solve(circles, None if belt.closed else tuple(Point2(e.point, e.direction) for e in ends))
    except PathError as err:
        named = "".join(f"; wrap {i} is {belt.wraps[i].spec.label}" for i in err.wraps)
        raise BeltError(f"{belt.path} cannot be solved: {err}{named}", source=src) from None
    for i, e in enumerate(ends):  # G2b Task 6 fix round 2: the belt leaves a clamp the way its frame faces
        span = path.spans[0] if i == 0 else path.spans[-1]
        d = span.direction if i == 0 else tuple(-c for c in span.direction)
        if span.length > PIECE_TOL and d[0] * e.direction[0] + d[1] * e.direction[1] < 0:
            wrap = belt.wraps[0 if i == 0 else -1].spec.label
            raise BeltError(f"{belt.path} cannot be solved: {wrap} lies behind the clamp {e.port.owner.name}."
                            f"{e.port.name} (its frame's u faces away from it, so the belt would leave the clamp "
                            f"backwards): put the wrap ahead of the clamp, or turn the clamp's frame so its u points "
                            f"toward {wrap}", source=src)
    return Solved(belt, plane, path, tuple(circles), ends, tooth_side, t, ph, spec.width.value)


def open_length(solved: Solved) -> float:
    """An open belt's length (mm): the pitch-line path from clamp to clamp and both clamps' engagements, which no
    stroke may change (G2b Task 6 fix round 1); a closed loop's path."""
    return solved.length + sum(e.engagement for e in solved.ends)


def _axis_text(v) -> str:
    """`"+x"` ... `"-z"` for a direction along an axis, else `"along (x, y, z)"`."""
    for k, name in enumerate("xyz"):
        if abs(abs(v[k]) - 1.0) < 1e-9:
            return ("+" if v[k] > 0 else "-") + name
    return "along (" + ", ".join(f"{c:.3g}" for c in v) + ")"


def belt_direction(node: Built, belt, pulley, moving, along) -> tuple[int, str]:
    """`(sign, note)` of a belt link (G2b Task 6 fix round 1): which way a + turn of `pulley` (counterclockwise about
    its own +z) moves the slide whose moving parts are `moving`, along its direction `along` (the assembly's axes):
    +1 toward `along`, -1 away. A + turn feeds the belt forward along its path (clamp_a to clamp_b) when the pulley's
    wrap sense about the plane's normal N and its +z agree (`s·sign(z·N)` = +1), drawing clamp_a toward its wrap and
    paying clamp_b out; so the sign is `s·sign(z·N)·sign(d·u)`, `d` the span at the clamp the slide holds (clamp_a's
    from the clamp toward its wrap, clamp_b's from its wrap toward the clamp), `u` the slide's direction. Exact for a
    span parallel to the slide (`belt_ok`'s rule); `bad-belt` for one square to it. `note` names it for the stroke's
    message."""
    solved = solve_belt(node, belt)
    wrap = next(w for w in belt.wraps if w.part is pulley)
    _, z = wrap_frame(node, wrap, None, belt.source)
    n = solved.plane.n
    held = {id(p) for p in moving}
    first = id(solved.ends[0].owner) in held
    end = solved.ends[0] if first else solved.ends[1]
    span = solved.path.spans[0] if first else solved.path.spans[-1]
    d2 = span.direction if span.length > 1e-9 else (end.direction if first else tuple(-c for c in end.direction))
    d = solved.plane.dir3(d2)
    frame = frame_of(node, along)  # A1: a slide's direction is in its own assembly's axes
    along = tuple(getattr(along, "vector", along))
    u = along
    if frame.placement is not None:  # the frames are placed: the slide's direction too
        moved = gp_Dir(*u).Transformed(frame.placement)
        u = (moved.X(), moved.Y(), moved.Z())
    across = _dot(d, u)
    clamp = f"{end.port.owner.name}.{end.port.name}"
    if abs(across) < 1e-6:
        raise BeltError(f"{belt.path}'s span at {clamp} runs square to the slide's direction, so a turn of "
                        f"{pulley.name} does not move it along the slide: run the span along the slide (its clamp's u "
                        f"along the slide's direction)", source=belt.source)
    feed = wrap.sense * (1 if _dot(z, n) > 0 else -1)
    sign = feed * (1 if across > 0 else -1)
    moves = tuple(sign * c for c in along)
    note = (f"; a + turn of {pulley.name} moves {end.port.owner.name} {_axis_text(moves)}, measured from the layout "
            f"({pulley.name} wrapped {'ccw' if wrap.sense > 0 else 'cw'} about the belt's normal"
            f"{', its +z against the belt' + chr(39) + 's normal (laid upside down)' if _dot(z, n) < 0 else ''}, "
            f"the span at {clamp} "
            f"along the slide's {'+' if across > 0 else '-'}): train.motion and input_for read a belt link along its "
            f"slide's +")
    return sign, note


def _spine(path) -> list:
    """The band's spine: the path's pieces in belt order as `[start, mid, end, tangent]` (2D; `mid` None for a span,
    `tangent` the direction at `start`), each piece under `PIECE_TOL` long left out and the next started where the last
    kept one ends (closed: the last ends where the first starts), so the wire stays joined (OCCT-047)."""
    kept = []
    for piece in path.pieces():
        if piece.length < PIECE_TOL:
            continue
        if isinstance(piece, Arc2):
            a = piece.start
            tangent = (-math.sin(a), math.cos(a)) if piece.sweep > 0 else (math.sin(a), -math.cos(a))
            kept.append([piece.point(0.0), piece.point(0.5), piece.point(1.0), tangent])
        else:
            kept.append([piece.start, None, piece.end, piece.direction])
    for before, here in zip(kept, kept[1:]):
        here[0] = before[2]
    if path.closed and kept:
        kept[-1][2] = kept[0][0]
    return kept


def band_shape(solved: Solved):
    """The band: a `thickness` x `width` rectangle from the tooth tips (`pitch_height` inside the pitch line, toward
    the teeth) to the back, swept along the path (its spans and arcs; one under `PIECE_TOL` left out, `_spine`).
    `bad-belt`, naming the belt, when OpenCascade cannot sweep it."""
    plane, belt = solved.plane, solved.belt
    failed = BeltError(f"OpenCascade could not sweep {belt.path}'s band along its path: move its wraps and clamps "
                       f"apart (a span much shorter than the band's {solved.thickness:g}mm thickness beside a wrap can "
                       f"fold it), and report the layout if it still fails", source=belt.source)
    spine = _spine(solved.path)
    if not spine:
        raise failed
    try:
        wire = BRepBuilderAPI_MakeWire()
        for start, mid, end, _ in spine:
            p0, p1 = gp_Pnt(*plane.to3(start)), gp_Pnt(*plane.to3(end))
            curve = BRepBuilderAPI_MakeEdge(p0, p1) if mid is None else BRepBuilderAPI_MakeEdge(
                GC_MakeArcOfCircle(p0, gp_Pnt(*plane.to3(mid)), p1).Value())
            wire.Add(curve.Edge())
        (x, y), _, _, (dx, dy) = spine[0]
        left = (-dy, dx)
        s, ph, t, w = solved.tooth_side, solved.pitch_height, solved.thickness, solved.width
        tips = (x + s * ph * left[0], y + s * ph * left[1])
        back = (x - s * (t - ph) * left[0], y - s * (t - ph) * left[1])
        corners = [plane.to3(tips, -w / 2), plane.to3(back, -w / 2), plane.to3(back, w / 2), plane.to3(tips, w / 2)]
        section = BRepBuilderAPI_MakeWire()
        for k in range(4):
            section.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*corners[k]), gp_Pnt(*corners[(k + 1) % 4])).Edge())
        pipe = BRepOffsetAPI_MakePipeShell(wire.Wire())
        pipe.Add(section.Wire())
        pipe.Build()
        if not pipe.IsDone() or not pipe.MakeSolid():
            raise failed
    except OCCT_ERRORS:
        raise failed from None
    return pipe.Shape()


def band_built(belt, shape, key=None) -> Built:
    """`belt`'s evaluated child: its band, every face tagged `band`, in its assembly's frame (no placement)."""
    tag = Tag(belt, "band")
    table = TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)})
    return Built(belt, TaggedShape(shape, table), key=key)


def pull(node: Built, belt, reader) -> Acting:
    """The load `belt` puts on the frame (`Belt.loading`): its span tension on each wrap (the two spans' pulls, at the
    wrap's centre) and each clamp (its span's pull, at its exit point), sustained. The pulls of one belt balance."""
    solved, tension = solve_belt(node, belt), span_tension(belt)
    plane, spans = solved.plane, solved.path.spans
    name = unit_of(node, belt) or belt.name  # its path below `node`: two placed copies are two

    def unit(a, b):
        d = np.asarray(plane.dir3(np.subtract(b, a) / max(np.linalg.norm(np.subtract(b, a)), 1e-12)))
        return d / np.linalg.norm(d)

    def at(part, point, force, what: str) -> PointLoad:
        return PointLoad(unit_of(node, part), np.asarray(point, float), force, np.zeros(3), "sustained", name,
                         f"{name}'s {_n(tension)} {what}")

    out = []
    for k, w in enumerate(belt.wraps):
        inc, outg = (spans[k], spans[k + 1]) if not belt.closed else (spans[k - 1], spans[k])
        both = tension * (unit(inc.end, inc.start) + unit(outg.start, outg.end))
        out.append(at(w.part, wrap_frame(node, w)[0], both, f"spans on {w.spec.label}"))
    for i, end in enumerate(solved.ends):
        span = spans[0] if i == 0 else spans[-1]
        a, b = (span.start, span.end) if i == 0 else (span.end, span.start)
        out.append(at(end.owner, plane.to3(end.point), tension * unit(a, b), f"span at {end.port}"))
    return Acting(f"{name}'s tension", "sustained", out, name, tension)


def _turned(was, now) -> float:
    """The angle (deg) between a span's direction as built and at a step (0 for a span under 1e-6mm either time)."""
    if was.length < 1e-6 or now.length < 1e-6:
        return 0.0
    dot = was.direction[0] * now.direction[0] + was.direction[1] * now.direction[1]
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


STROKE_BELT_FIX = "shorten the stroke (Slide range=, turns over=) or move the pulley"


class BeltBody(FlexibleBody):
    """A belt's re-solver (`aicad.flexible`, held): its band solved at a sweep's pose from its wraps' and clamps'
    moves (`solve_belt`), checked. A path that cannot be solved raises `BandBroken` at the pose's label, worded for
    what moved; while no wrap moves (fix round 2 R1: a carriage's stroke, its clamps moving past still pulleys), so
    does an open belt whose length ranges, over the poses solved so far and as built, more than
    `drive_data.stroke_limit` (`_hold_length`), and one whose clamp runs past its wrap's tangent point as built
    (`_held_ahead`). A stroke that moves a wrap (a tensioner, a moving idler) changes the belt's length by design."""

    shared = True  # a solve at its holders' moves alike up to a common translation is that solve moved

    def draw(self, built: Built, belt) -> None:
        """Its band, solved from the placed frames (G2b spec §2)."""
        if not isinstance(built.part, Assembly):
            raise BeltError(f"{belt.path} belongs in an Assembly's build(), beside the parts it wraps",
                            source=belt.source)
        solved = solve_belt(built, belt)
        old = built.children[belt.name]
        # The band keeps the empty belt part's cache key, and every Belt has the same (no) params, so all belts share
        # one key. Safe now: the cache stores a part's body in `_cached_body`, before this step, so only the empty body
        # is stored under it; assembly cuts read child keys inside the placement loop, before any band exists; the
        # verdict key is the root's, which covers the assembly's source. A cache that keys a band by this key alone
        # would mix up two belts' bands: Task 6's sweep memoises re-solved bands by (belt name, step key), never by it.
        built.children[belt.name] = band_built(belt, band_shape(solved), key=old.key)

    def length(self, node: Built, belt) -> float:
        """An open belt's cut (its path and both clamps' engagement, in whole teeth), a closed loop's pitch length."""
        return round(solve_belt(node, belt).purchase, 1)

    def drives(self, node: Built, belt, driver, moving, along) -> tuple[int, str]:
        return belt_direction(node, belt, driver, moving, along)

    def kept(self, bands, belt, moves: dict) -> bool:
        """Whether `moves` leave `belt` as built (W2 §2.4): no clamp's owner moved, and each wrap's belt frame where
        it was, its centre and axis (a pulley turned about its own axis by a crank or a cam's tie).

        "Kept" is judged pose by pose: at each sampled pose, each holder's move is a turn about its wrap's own axis
        (centre and axis unchanged), so the band as built stands. It says nothing between the samples, nor that the
        holders' motions are such turns in general: a holder that only happens to return its wrap's frame at a sampled
        pose keeps the belt there and nowhere else."""
        if any(moves.get(rel(bands.node, o)) is not None for o in belt.clamp_owners):
            return False
        for w in belt.wraps:
            if not any(moves.get(rel(bands.node, p)) is not None for p in w.parts):
                continue
            (o0, a0), (o1, a1) = (wrap_frame(bands.node, w, m, belt.source) for m in (None, moves))
            if math.dist(o0, o1) > 1e-6 or 1 - abs(sum(x * y for x, y in zip(_unit(a0), _unit(a1)))) > 1e-12:
                return False
        return True

    def solve(self, bands, name: str, moves: dict, key):
        belt = bands.belts[name]
        moved = self._moved_wraps(bands, belt, moves)
        sig = bands._signature(belt, moves)
        entry = None if sig is None else bands._shapes.get((name, sig[0]))
        try:
            solved = entry[1] if entry is not None else solve_belt(bands.node, belt, moves)
        except BeltError as err:
            where = "the stroke" if bands.hold else "the position"
            fix = STROKE_BELT_FIX if bands.hold else "choose a position (reach at=) where the belt can run"
            if moved:
                names = ", ".join(moved)
                raise BandBroken(bands._label(key), f"at {bands._label(key)}, the belt cannot be routed: {where} "
                                  f"moves {names}, a wrap of {belt.path}, where {err.message}; "
                                  f"{'shorten the stroke (Slide range=, turns over=)' if bands.hold else 'choose a position (reach at=)'} so "
                                  f"{names} stays where the belt can run round it", err.code) from None
            raise BandBroken(bands._label(key), f"at {bands._label(key)}, {err.message}: {where} takes the "
                              f"belt where it cannot run (a clamp runs into or past its pulley); "
                              f"{fix}", err.code) from None
        if sig is not None and entry is None:
            bands._shapes[(name, sig[0])] = [sig[1], solved, None]
        if bands.hold and not belt.closed and not moved:
            self._hold_length(bands, name, belt, solved, key)
        return solved

    def unit(self, bands, name: str, solved):
        from aicad.kernel.measure.distance import Unit

        return Unit(band_built(bands.belts[name], band_shape(solved)), divide=False)

    def _hold_length(self, bands, name: str, belt, solved, key) -> None:
        """Fail the stroke (`BandBroken` at `key`'s label) once `belt`'s open length has ranged, over what is solved
        so far and as built, more than `drive_data.stroke_limit`: its tension would change by more than Gates'
        minimum running tension (G2b Task 7 fix round 1 I2)."""
        from aicad.kits.mech.catalogue.drive_data import stroke_limit

        if name not in bands._built:
            bands._built[name] = solve_belt(bands.node, belt)
            bands._range[name] = [open_length(bands._built[name])] * 2
        built, now = bands._built[name], open_length(solved)
        self._held_ahead(bands, belt, built, solved, key)
        seen = bands._range[name]
        seen[0], seen[1] = min(seen[0], now), max(seen[1], now)
        was, spec = open_length(built), belt.spec
        limit = stroke_limit(spec, was * mm).value
        if seen[1] - seen[0] > limit + 1e-12:
            change = seen[1] - seen[0]
            turned = max(_turned(a, b) for a, b in ((built.path.spans[0], solved.path.spans[0]),
                                                     (built.path.spans[-1], solved.path.spans[-1])))
            raise BandBroken(bands._label(key), (
                f"at {bands._label(key)}, {belt.path}'s length has changed {round(change, 4):g}mm over the stroke "
                f"({now * mm} of belt where {was * mm} was built), so its tension changes "
                f"{spec.ea.value * change / was:.3g}N (EA·ΔL/L), more than Gates' minimum running tension "
                f"{spec.t_min.value:.3g}N (Table 7; {limit:.3g}mm on this belt): an open belt keeps its length, so a "
                f"clamp's span is not parallel to the stroke, or a clamp has passed its wrap's tangent point (a "
                f"clamp's span here turns {round(turned, 2):g}deg from as built): put the clamp on the line of its pulley's "
                f"tangent, parallel to the slide; or {STROKE_BELT_FIX}"))

    def _held_ahead(self, bands, belt, built, solved, key) -> None:
        """Fail the stroke (`BandBroken`) once a clamp has run past the point where its span met its wrap as built
       : the path solver refuses a clamp onto the tangent point ('too close'), but one a millimetre
        or two past it solves, bent round the clamp's mouth, within the length limit, so a longer stroke passed
        where a shorter one failed. The wraps do not move here, so the built tangent point stays where it was."""
        for i, end in enumerate(solved.ends):
            span = built.path.spans[0] if i == 0 else built.path.spans[-1]
            meet = span.end if i == 0 else span.start  # where the built span met its wrap
            ahead = (meet[0] - end.point[0]) * end.direction[0] + (meet[1] - end.point[1]) * end.direction[1]
            if ahead < -1e-6 and span.length > 1e-6:
                wrap = belt.wraps[0 if i == 0 else -1].spec.label
                clamp = f"{end.port.owner.name}.{end.port.name}"
                label = bands._label(key)
                raise BandBroken(label, (
                    f"at {label}, {belt.path}'s clamp {clamp} has run {round(-ahead, 3):g}mm past the tangent "
                    f"point of its wrap, {wrap} (where its span met the wrap as built), so the belt bends round the "
                    f"clamp's mouth: keep each clamp short of its wrap's tangent point over the stroke; "
                    f"{STROKE_BELT_FIX}"))

    def _moved_wraps(self, bands, belt, moves: dict) -> list[str]:
        """The paths (`rel`, A1) of `belt`'s wraps whose belt frame `moves` carries off its place (a turn about its
        own axis moves none)."""
        out = []
        for w in belt.wraps:
            if not any(moves.get(rel(bands.node, p)) is not None for p in w.parts):
                continue
            here, there = wrap_frame(bands.node, w, None, belt.source)[0], wrap_frame(bands.node, w, moves,
                                                                                       belt.source)[0]
            if math.dist(here, there) > 1e-6:
                out.append(rel(bands.node, w.part))
        return out
