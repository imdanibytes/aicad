"""Belts in the kernel (G2b spec §2): a `mech.Belt`'s wraps' and clamps' frames, read once its assembly has placed
its other children (`port_frame`), solved in the plane of its first wrap (`aicad.kits.mech.belt_path`), and its band:
a 1.38mm x width rectangle from the belt's tooth tips to its back, swept along the pitch-line path
(`BRepOffsetAPI_MakePipeShell`: 0.9ms for an open belt, G2b plan, Measured 2). `band_step` gives a belt child its body
during `evaluate`; a sweep re-solves the band at each step from the moved frames (`solve_belt(..., moves=)`).

All lengths mm, in the assembly's own frame."""
import math
from dataclasses import dataclass

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.GC import GC_MakeArcOfCircle
from aicad.kernel.occt_errors import OCCT_ERRORS
from OCP.gp import gp_Dir, gp_Pnt

from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.units import frame_of, rel
from aicad.kits.mech.belt import BeltError
from aicad.kits.mech.belt_path import Arc2, Circle2, PathError, Point2, solve, teeth_in_mesh
from aicad.refs.tags import Tag, TagTable

PLANE_TOL = 0.5  # mm: a wrap's belt frame or a clamp's point off the belt's plane
AXIS_TOL = 0.25  # deg: a wrap's axis off the plane's normal (Gates' 1/4, p. 64)
ENGAGED_PLAIN = 12.0  # mm: an end that is a plain frame port engages six teeth (Polytech's minimum)
PIECE_TOL = 1e-4  # mm: a span or an arc shorter than this is left out of the band's spine (OCCT-047)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unit(v) -> tuple:
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _moved(point, direction, trsf):
    """A frame's point and direction moved by a sweep step's `trsf` (None: as placed)."""
    if trsf is None:
        return tuple(point), tuple(direction)
    p = gp_Pnt(*point).Transformed(trsf)
    d = gp_Dir(*direction).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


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
class End:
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

    def spans3(self) -> list[tuple[tuple, tuple]]:
        """Each span's ends in the assembly's frame, in belt order."""
        return [(self.plane.to3(s.start), self.plane.to3(s.end)) for s in self.path.spans]


def _key(node: Built, port) -> str:
    """The moves key of what holds `port` (R1 batch 9, W1 feasibility): its own part's or assembly's path below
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
    (12mm engaged: six teeth); a `hole.belt_clamp` port's two slot ends (G2b Task 7), each on the belt's pitch line
    (`clamp_pitch_offset` from the slot's centre line, away from its ridges) and mid-plane (half the belt's width
    + `CLAMP_DEPTH` below the face), its direction out of the slot, engaging the clamp's teeth x 2mm (a plain
    slot's length). `solve_belt` takes the exit nearer the end's wrap."""
    from aicad.core.features import Holes
    from aicad.hole.make import CLAMP_DEPTH, clamp_axes, clamp_pitch_offset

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
    there: an assembly placed upside down or on a -x face solves as it does flat (R1 batch 10, B1). Components within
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
    from aicad.kernel.units import _below

    owner = getattr(belt, "owner", None)
    held = node if owner is None or owner is node.part else (_below(node, owner) or node)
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
            made.append(End(port, plane.to2(point), plane.dir2(direction), engaged, port.owner))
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


def band_step(built: Built, belt) -> None:
    """Give `belt` (a child of `built`'s part) its band, solved from the placed frames (G2b spec §2)."""
    solved = solve_belt(built, belt)
    old = built.children[belt.name]
    # The band keeps the empty belt part's cache key, and every Belt has the same (no) params, so all belts share one
    # key. Safe now: the cache stores a part's body in `_cached_body`, before this step, so only the empty body is
    # stored under it; assembly cuts read child keys inside the placement loop, before any band exists; the verdict
    # key is the root's, which covers the assembly's source. A cache that keys a band by this key alone would mix up
    # two belts' bands: Task 6's sweep memoises re-solved bands by (belt name, step key), never by this key.
    built.children[belt.name] = band_built(belt, band_shape(solved), key=old.key)
