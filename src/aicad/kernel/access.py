"""`reach` measured (D1 spec §3): each screw's tool envelope (`aicad.access.envelope`), cylinders along its axis
outward from the head's top, cut (`BRepAlgoAPI_Common`) against every other unit below the checking assembly (A1:
a sub-assembly's parts one by one, keyed by path) but `Tool`s, boxes first. A part `at=` moves is tested where it went
(the envelope moved back into its frame, so its faces keep their names); a sub-assembly `at=` moves or `without=`
names stands for its parts (`kernel.measure._leaf_keys`). A port is a direct child's or exported up to one (review
I1, A1). A blocked screw's fixes are searched, each that clears listed: a grip (`room`: the short arm, a shorter or
longer key) held straight, a ball-end key's tilts at a grip, then an access hole through the part in the way; at a
position, a part in the way that stayed put beside one that moved is named for `carried=` (after-probe P2). A machine
on feet stands on a desk: the plane under its lowest foot is solid (A1), unless `desk=False`."""
import math
from dataclasses import dataclass

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel.nondestructive import nd_common
from aicad.checks import FAIL, PASS
from aicad.core.graph import EncapsulationError
from aicad.core.part import Port
from aicad.core.units import Quantity
from aicad.errors import ADDRESSING
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import extent_along, volume_props
from aicad.hole.kernel.hole_checks import _holder, _world, hole_axes, slot_world
from aicad.kernel.measure import _bounding, _faces_text, _local_text, _measured, _result, _step_moves, rides_hint
from aicad.kits.mech.kernel.sizing_measured import child_depth
from aicad.kernel.settle import settled
from aicad.kernel.measure.grid import _trsf_key
from aicad.kernel.units import fresh, rel, resolve, units as _units_of
from aicad.access import BALL_TILT, TILT_STEPS, KeyTool, ReachPiece, _key, envelope, head_top, screw_of, tool_for, tool_text
from aicad.traits import has
from aicad.kernel.common import bnd_box as _box
from aicad.core.vec import cross as _cross
from aicad.core.vec import unit as _unit

BLOCK = 1e-3  # mm³: an overlap above this blocks a tool (a boolean's noise is far below)
LONGEST = 150.0  # mm: a longer key is offered up to this room
SHORT_ARM_FIX = "the key's short arm in the socket, reach(..., room={l2:g}*mm), clears it"


@dataclass(frozen=True)
class _Head:
    label: str  # the screw's name, by path as no_interference names parts: rig.plate.screws[0], rig.coupler.set_a
    group: str  # its target's: the Holes' path, or the port's
    point: tuple  # its head's top, world
    out: tuple  # its axis outward, a world unit vector
    screw: object
    owner: object  # the Built that holds the hole or port
    seat: str = ""  # the part a pilot, insert or tapped screw's head sits on (G2b), else ""
    tool: object = None  # the tool the model's own reach() gives its holes (build_order), None: by screw
    room: float | None = None  # and that reach's room=


@dataclass(frozen=True)
class _Hit:
    piece: ReachPiece
    unit: object  # the Built in the way
    volume: float
    centre: tuple
    names: list
    marks: tuple
    move: object  # the `at=` move of the unit in the way (gp_Trsf), or None: as placed


def _cylinder(point, axis, piece: ReachPiece):
    start = tuple(p + piece.start * a for p, a in zip(point, axis))
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), piece.d / 2, piece.length).Shape()


def _move(point, trsf):
    if trsf is None:
        return point
    p = gp_Pnt(*point).Transformed(trsf)
    return (p.X(), p.Y(), p.Z())


def _turn(v, trsf):
    if trsf is None:
        return v
    from OCP.gp import gp_Vec

    w = gp_Vec(*v).Transformed(trsf)
    return (w.X(), w.Y(), w.Z())


def _port_owner(node, decl, target: Port):
    """The placed part holding port `target`: a direct child, or the part a forwarded port's origin is on, or a
    part exported up to a direct child (A1); else refused, as `_holder` refuses holes (a grandchild's
    port was checked where it was built, whatever `at=` moved)."""
    from aicad.core.part import port_origin

    part = port_origin(target).owner  # A1: a forwarded port moves with the part that holds it
    owner = node.children.get(part.name) if part is not None and part.owner is node.part else None
    if owner is None and part is not None and part.owner is not None and target.owner is not node.part:
        owner = resolve(node, part, decl, named=target.owner.owner is not node.part)
    if owner is None:
        raise EncapsulationError(
            f"the reach port {target.owner.path}.{target.name} is not a port of a part below {node.part.path}: "
            f"reach takes the port of a direct child (self.coupler.set_a) or of a part exported up to one "
            f"(self.head.coupler.set_a), declared in the checks() of the assembly holding it" + ADDRESSING,
            path=node.part.path, source=decl.source)
    return owner


def _against(node, target, owner, a, profile, cache: dict):
    """`(its head's top, its axis outward)` of the graph's screw through clearance hole `a` of `target` driven against
    it (hardware spec §3: up through a hole drilled from the part's far face), as the fab pack and the build order's
    steps place it (`fab_screws.head_at`): its head on that far face, not at the mouth. None for a screw driven the
    hole's way (its head at the mouth, as reach has it), for none, or for one that cannot pass a blind hole."""
    from aicad.kernel.connections import graph
    from aicad.kernel.fab_screws import head_at
    from aicad.hole.kernel.hole_checks import screw_mouth
    from aicad.kernel.units import view

    if "screws" not in cache:
        flat = view(node)
        cache["flat"] = flat
        cache["screws"] = [s for s in graph(flat).all_screws if s.through is target]
    _, into, _ = _world(owner, a)
    for s in cache["screws"]:
        if sum(x * y for x, y in zip(into, s.axis)) < -0.999 and screw_mouth(owner, a, target, s.point) is not None:
            return head_at(cache["flat"].children[s.a], s, profile)
    return None


def _heads(node, decl, moves, without=frozenset(), profile=None) -> list[_Head]:
    out = []
    for target in decl.targets:
        if isinstance(target, Port):
            owner = _port_owner(node, decl, target)
            frame = port_frame(node, target)
            t = moves.get(rel(node, owner.part))
            label = f"{target.owner.path}.{target.name}"
            out.append(_Head(label, label, _move(frame.point(), t), _turn(frame.n, t), target.hardware, owner))
            continue
        owner = _holder(node, target, "reach", decl, check="reach")
        t = moves.get(rel(node, owner.part))
        spec = target.spec
        screw = screw_of(spec)
        # G2b: a screw driven into a pilot, an insert or a tapped hole has its head on the outer face of the part it
        # clamps (`_seat`), at the mouth when nothing is; into a nut trap, from the bore's far end, out of the part
        top = head_top(spec, screw) if spec.purpose == "clearance" else 0.0
        cache: dict = {}  # the graph's screws through it, read once (`_against`)
        for a in hole_axes(owner, target):
            mouth, into, _ = _world(owner, a)
            if spec.purpose == "nut_trap":
                if target.depth is not None:
                    raise EncapsulationError(f"reach {target.path}: a blind nut trap's screw has no far end to be "
                                             f"driven from: reach the clearance hole it passes through",
                                             path=node.part.path, source=decl.source)
                exit_ = child_depth(owner, a, into, spec.bore_d.value / 2 + 0.5)
                point, out_axis = tuple(m + exit_ * c for m, c in zip(mouth, into)), tuple(into)
                seat = ""
            else:
                out_axis = tuple(-c for c in into)
                point = tuple(m + top * o for m, o in zip(mouth, out_axis))
                seat = ""
                # a screw driven up through a hole drilled from the far face: its head there (fab_screws.head_at)
                against = _against(node, target, owner, a, profile, cache) if spec.purpose == "clearance" else None
                if against is not None:
                    point, out_axis = against
                if spec.purpose != "clearance":  # the head sits on what the screw clamps (review Important 1)
                    lift, seat = _seat(node, owner, screw, _move(mouth, t), _turn(out_axis, t), moves, without)
                    point = tuple(m + lift * o for m, o in zip(mouth, out_axis))
            slot = slot_world(owner, a, spec) if getattr(spec, "slot_length", None) else None
            if slot is None:
                out.append(_Head(a.name(target), target.path, _move(point, t), _turn(out_axis, t), screw, owner,
                                 seat))
                continue
            # a slotted hole's screw may sit anywhere along it: its head reached at the middle and
            # at each end of the free length
            for k, where in ((0.0, ""), (-1.0, " (its slot's - end)"), (1.0, " (its slot's + end)")):
                at = tuple(p + k * slot[1] * v for p, v in zip(point, slot[0]))
                out.append(_Head(a.name(target) + where, target.path, _move(at, t), _turn(out_axis, t), screw, owner,
                                 seat))
    return out


SEAT_STACK = 4  # parts a screw is taken to clamp, at most


def _seat(node, owner, screw, mouth, out, moves, without=frozenset()) -> tuple[float, str]:
    """`(how far along out from the mouth the head sits, the part it sits on)` for a screw driven into `owner`'s
    pilot, insert or tapped hole: out from the mouth, any other unit below `node` (A1, by path) whose
    material the axis passes with a gap (a clearance hole: the axis point is outside it, a point `d/2 + 0.5`mm to
    its side inside it) and that touches the last exit is the part clamped, and the head sits on its outer face;
    stacked parts to `SEAT_STACK`. `mouth` and `out` are at the position (`moves`), each unit's ray in its own
    as-built frame; the units in `without` (`reach(without=)`, E1) are off. Nothing clamped: (0.0, "") the head
    at the mouth. Only units whose box, where `moves` puts it, comes within the rays' reach of the axis are cast."""
    from OCP.gp import gp_Lin

    from aicad.hole.kernel.hole_checks import Rays

    radii = sorted({screw.d.value / 2 + 0.5, screw.head_d.value / 2 + 0.5})
    line = gp_Lin(gp_Pnt(*mouth), gp_Dir(*out))

    def near(key, unit) -> bool:  # a deep machine's many units, most far off the screw's axis
        box, t = _box(unit.shape), moves.get(key)
        box = box if t is None else box.Transformed(t)
        box.Enlarge(radii[-1] + 1e-3)
        return not box.IsOut(line)

    others = [_measured(u) for k, u in _units_of(node).items()
              if u is not owner and u.part.kind != "tool" and k not in without and u.solids() and near(k, u)]
    rays: dict = {}
    ref = (1.0, 0.0, 0.0) if abs(out[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit(_cross(out, ref))
    v = _cross(out, u)
    lift, seat, used = 0.0, "", set()
    for _ in range(SEAT_STACK):
        found = None
        for unit in others:
            if id(unit) in used:
                continue
            t = moves.get(rel(node, unit.part))
            back = None if t is None else t.Inverted()
            if id(unit) not in rays:
                rays[id(unit)] = Rays(unit.shape)
            ray = rays[id(unit)]
            at = tuple(m + (lift + 1e-3) * o for m, o in zip(mouth, out))
            direction = _turn(out, back)
            if ray.inside(_move(at, back)):  # the axis runs through its material: no gap, not clamped
                continue
            for r in radii:
                for side in (u, v):
                    run = ray.run(_move(tuple(p + r * c for p, c in zip(at, side)), back), direction)
                    if run is not None and run > 1e-3 and (found is None or run > found[1]):
                        found = (unit, run)
        if found is None:
            break
        used.add(id(found[0]))
        lift += 1e-3 + found[1]
        seat = _name(found[0])
    return lift, seat


DESK = "the desk under the feet"  # A1: the unit a desk block names
DESK_FIX = "drive it from above, or at the bench before the machine stands (reach(..., desk=False))"
BENCH = " at the bench (desk=False: the desk under the feet left out)"
BENCH_NO_FEET = " at the bench (desk=False; nothing stands on aicad.parts.Foot, so there is no desk)"
# assumed: the desk's margin round the machine and its depth under the feet, past any key's or screwdriver's length
DESK_DEPTH = 500.0  # mm


def _feet(node) -> list:
    """The `aicad.parts.Foot` units with a body below `node` (A1: at any depth). Only feet below the checking node
    count: a sub-assembly's own checks get no desk from feet in the machine above it."""
    return [u for u in _units_of(node).values() if has(u.part, "foot") and u.solids()]


def _bench(node, decl, feet=None) -> str:
    """A pass's words for `desk=False` (A1): at the bench, with the desk left out, or with no feet to stand on."""
    if decl.desk:
        return ""
    return BENCH if (_feet(node) if feet is None else feet) else BENCH_NO_FEET


def _desk(node, feet=None) -> list:
    """A1 (spec §6): when `node` stands on `aicad.parts.Foot`s (`feet`, else `_feet`), the plane under the lowest of
    them as a solid slab `DESK_DEPTH` round the machine and as deep: `[(DESK, shape, box, None)]`, else []. The feet
    are taken to point down: the plane is the world's horizontal, under the built root's gravity (-z), whatever
    way the feet face (a machine laid on its side gets a desk at its lowest foot's z all the same)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    feet = _feet(node) if feet is None else feet
    if not feet:
        return []
    z0 = min(_box(f.shape).CornerMin().Z() for f in feet)
    whole = _box(node.shape)
    lo, hi = whole.CornerMin(), whole.CornerMax()
    m = DESK_DEPTH
    slab = BRepPrimAPI_MakeBox(gp_Pnt(lo.X() - m, lo.Y() - m, z0 - m), gp_Pnt(hi.X() + m, hi.Y() + m, z0)).Shape()
    return [(DESK, slab, _box(slab), None)]


def _cut(tool, box, body):
    """The volume properties of `tool` (a piece's cylinder, `box` its box) cut against `body` (`_bodies`' `(unit,
    shape, box, move)`), with the boolean, or None when their boxes are apart. A body `at=`
    moved is cut as built, the piece moved back by the inverse of its move: both boxes and the boolean in the body's
    own place, so its faces keep their names (review Critical 1: a box where it went against the piece moved back
    missed a part moved into the way)."""
    _, shape, ubox, trsf = body
    moved = tool if trsf is None else tool.Moved(TopLoc_Location(trsf.Inverted()))
    if (box if trsf is None else _box(moved)).IsOut(ubox):
        return None
    op = nd_common(moved, shape)
    return volume_props(op.Shape()), op


def _first_hit(point, axis, pieces, bodies, named: bool = True) -> _Hit | None:
    """The first piece, nearest the head first, that a body overlaps by more than `BLOCK`, with where (`_cut`).
    `named=False`: the hit's faces are not named (`names` and `marks` empty), for a caller that reads only by what a
    screw is blocked."""
    for piece in pieces:
        tool = _cylinder(point, axis, piece)
        box = _box(tool)
        for body in bodies:
            cut = _cut(tool, box, body)
            if cut is None or not cut[0].Mass() > BLOCK:
                continue
            (props, op), (unit, _, _, trsf) = cut, body
            c = props.CentreOfMass()
            names, marks = ([], []) if unit is DESK or not named else _bounding([op], unit, op.Shape())[:2]
            return _Hit(piece, unit, props.Mass(), _move((c.X(), c.Y(), c.Z()), trsf), names, tuple(marks), trsf)
    return None


def _clear(point, axis, pieces, bodies, last: list) -> bool:
    """No piece overlaps a body by more than `BLOCK`: `_first_hit(...) is None`, the pairs cut in another order. The
    pair that blocked last (`last`, `[piece, body]` indices, or empty; set here to the pair that blocks) is cut
    first: a tilt's neighbour, or a longer grip, is mostly blocked by the same part, and whether any pair blocks
    does not hang on the order they are cut in (a blocked screw's fixes and a ball-end key's tilts read only that)."""
    tools = {}

    def blocks(i, j) -> bool:
        if i not in tools:
            tool = _cylinder(point, axis, pieces[i])
            tools[i] = (tool, _box(tool))
        cut = _cut(*tools[i], bodies[j])
        return cut is not None and cut[0].Mass() > BLOCK

    pairs = [(i, j) for i in range(len(pieces)) for j in range(len(bodies))]
    first = [tuple(last)] if last and last[0] < len(pieces) and last[1] < len(bodies) else []
    for i, j in first + [pair for pair in pairs if pair not in first]:
        if blocks(i, j):
            last[:] = [i, j]
            return False
    return True


def _tilted(node, head: _Head, pieces, bodies, angle: float):
    """`(tilt, azimuth vector)` of the first tilt (angle/2, then angle, at `TILT_STEPS` azimuths) that clears every
    piece, else None. The azimuths and the vector are in `node`'s own axes, as a message's points are."""
    place = node.placement
    a = _turn(head.out, None if place is None else place.Inverted())
    ref = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit(_cross(a, ref))
    v = _cross(a, u)
    last = []  # the pair that blocked the tilt before (`_clear`)
    for tilt in (angle / 2, angle):
        s, c = math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
        for k in range(TILT_STEPS):
            phi = 2 * math.pi * k / TILT_STEPS
            side = tuple(math.cos(phi) * x + math.sin(phi) * y for x, y in zip(u, v))
            axis = tuple(c * x + s * y for x, y in zip(head.out, _turn(side, place)))
            if _clear(head.point, axis, pieces, bodies, last):
                return tilt, side
    return None


def _direction_text(v) -> str:
    i = max(range(3), key=lambda k: abs(v[k]))
    return f"{'+' if v[i] > 0 else '-'}{'xyz'[i]}" if abs(v[i]) > 0.9 else "(" + ", ".join(
        f"{round(c, 2) + 0.0:g}" for c in v) + ")"


def _name(unit) -> str:
    """A part in the tool's way as a message names it: by its path from the checking part (A1: `y.bed`), the desk as
    the desk."""
    from aicad.checks import short_name

    return DESK if unit is DESK else short_name(unit.part)


def _rooms(head: _Head, key, bodies) -> list[tuple[float, str]]:
    """The grips a blocked key's fix tries (after-probe P1), `(room, part)` ascending: the key's short arm and its
    long arm (`part` ""), and for each part near the screw's axis (its box meets a Ø(hand) cylinder out to
    `LONGEST` + the hand) the room that takes the hand past it: its far extent along the axis + 0.5mm, in whole mm,
    past the short arm and up to `LONGEST`. A moved part's extent is read where it went (the head moved back into
    its as-built place)."""
    from aicad.parts.data import HAND_D, HAND_L

    region = _cylinder(head.point, head.out, ReachPiece(0.0, LONGEST + HAND_L.value, HAND_D.value, "region"))
    rooms = {key.l2.value: "", key.l1.value: ""}
    for unit, shape, ubox, trsf in bodies:
        moved = region if trsf is None else region.Moved(TopLoc_Location(trsf.Inverted()))
        if _box(moved).IsOut(ubox):
            continue
        back = None if trsf is None else trsf.Inverted()  # the head in the part's as-built place
        _, hi = extent_along(shape, _move(head.point, back), _turn(head.out, back))
        need = float(math.ceil(hi + 0.5))
        if key.l2.value < need <= LONGEST:  # no key is held shorter than its short arm in the socket
            rooms.setdefault(need, _name(unit))
    return sorted(rooms.items())


def _straight_fix(key, r: float, current: float, past: str, name: str) -> str:
    if r == key.l2.value:
        return SHORT_ARM_FIX.format(l2=r)
    if not past:
        return f"the key's long arm in the socket, reach(..., room={r:g}*mm), clears it"
    if r > current:
        return f"a longer key: room ≥ {r:g}mm takes the hand past {past} (reach(..., room={r:g}*mm))"
    return f"the key gripped {r:g}mm out takes the hand past {past}, short of {name} (reach(..., room={r:g}*mm))"


def _fix(node, head: _Head, tool, hit: _Hit, bodies, room, name: str) -> str:
    """A blocked screw's fixes, each tried (after-probe P1: every alternative found that clears, not one): for a
    hex key the shortest other grip (`room`, from `_rooms`) that clears it held straight, and a ball-end key's tilt
    (a straight key's own room first, then the shortest that clears; a ball key's other rooms), then an access hole
    through the part in the way."""
    access = f"an access hole ≥ Ø{math.ceil(hit.piece.d * 2) / 2:g}mm through {name} along the screw's axis"
    fixes = []
    if isinstance(tool, KeyTool):
        key = _key(tool, head.screw)
        current = envelope(tool, head.screw, room)[0].length
        others = [(r, past) for r, past in _rooms(head, key, bodies) if abs(r - current) > 1e-9]
        last = []  # the pair that blocked the grip before (`_clear`)
        for r, past in others:
            if _clear(head.point, head.out, envelope(tool, head.screw, r), bodies, last):
                fixes.append(_straight_fix(key, r, current, past, name))
                break
        tries = ([current] if not tool.tilt else []) + [r for r, _ in others]
        for r in tries:
            tilt = _tilted(node, head, envelope(tool, head.screw, r), bodies, tool.tilt or BALL_TILT)
            if tilt is None:
                continue
            toward = f"tilted {tilt[0]:g}deg toward {_direction_text(tilt[1])}"
            if r == current and not tool.tilt:
                fixes.append(f"a ball-end key {toward} clears it (tool=ball_key())")
            else:
                call = "ball_key(" + (f"angle={tool.tilt:g}*deg, " if tool.tilt and tool.tilt != BALL_TILT else "")
                fixes.append(f"a ball-end key gripped {r:g}mm out, {toward}, clears it "
                             f"(tool={call}room={r:g}*mm))")
            break

    if has(hit.unit.part, "belt"):  # a belt is not drilled: the screw or the run moves
        access = f"the screw moved off {name}'s run, or the run off the screw's axis (a pulley or clamp elsewhere)"
    elif has(hit.unit.part, "cable"):  # nor a cable (reach(cables=True)): it is routed elsewhere
        access = f"{name} routed off the screw's axis (a clip elsewhere), or fitted after it (reach(..., cables=False))"
    fixes.append(access)
    return "; or ".join(fixes)


def _bodies(node, moves, bands=None, without=frozenset()) -> list:
    """`(unit, shape, box, move)` of every unit below `node` with a body but a `Tool` (A1: a sub-assembly's parts
    one by one, by path, `kernel.units.units`): its shape and box as built, and where `at=` moved it (`move`, or
    None); `_first_hit` moves the tool back by the inverse. A belt's band that `moves` carries a wrap or a clamp of
    is the band re-solved there (G2b, `bands`: `kernel.measure._Bands`, its memo by the owners' translations), in
    the world or moved from one solved before. `without` the units' paths left out (E1: `reach(without=)`, a cover
    off; `_left_out`)."""
    out = []
    for key, unit in _units_of(node).items():
        if unit.part.kind == "tool" or not unit.solids() or key in without:
            continue
        if bands is not None and key in bands:
            fresh, t = bands.placed(key, moves, ("step", 0))
            out.append((fresh.built, fresh.shape, _box(fresh.shape), t))
            continue
        t, unit = moves.get(key), _measured(unit)  # a drag chain its closed envelope, as a sweep reads it
        shape, box = _as_built(unit)
        out.append((unit, shape, box, t))
    return out


def _as_built(unit) -> tuple:
    """`(shape, box)` of `unit` as built, made once and kept on it: `Built.shape` is a compound made anew each time,
    and a build order reads every unit's body at each step it tries (the Lego example: a thousand units, a thousand
    steps). The box handed out is a copy, so a caller that enlarges it changes nothing kept."""
    kept = unit.__dict__.get("_access_body")
    if kept is None:
        shape = unit.shape
        kept = unit.__dict__["_access_body"] = (shape, _box(shape))
    box = Bnd_Box()
    box.Add(kept[1])
    return kept[0], box


def _moved_belts(node, moves, cables: bool = True) -> list:
    """The belts and cables among the units below `node` (A1, by path) whose holders `moves` moves (G2b: a belt's
    wraps and clamps' parts; W1: a cable's ends' and clips' parts and its chains): their bodies change. `cables`
    False: the belts only (reach leaves the cables out, `_cables`)."""
    from aicad.kits.mech.checks import _deformable, _held_by

    return [u.part for u in _units_of(node).values() if _deformable(u.part) and (cables or not has(u.part, "cable"))
            and any(rel(node, p) in moves for p in _held_by(u.part))]


def _cables(node, decl) -> frozenset:
    """The cables' paths below `node` reach leaves out of the tool's way and off the seats: every one, unless
    `reach(cables=True)` (they go in after the screws are driven, and a key pushes one aside)."""

    if decl.cables:
        return frozenset()
    return frozenset(k for k, u in _units_of(node).items() if has(u.part, "cable"))


def positions_named(node, decl) -> None:
    """Refuse a position (`decl.at`: a `Moved`, or each of `any_of`'s) that reaches past an export (A1 final fixes,
    each `mech` motion it comes from (`Moved.motions`: `Slide.to`, `Swing.to`) must be exported up to a
    direct child, as `turns` refuses one (`mech.checks._children`: an unexported motion names its export; a Slide of
    this assembly's on a grandchild is refused), a swing of this assembly's own turning about a part's port that part
    named (`own_axis`); and each part a hand-made `Moved` moves is named, a direct child or exported up to one
    (`_child`). Only then are the moved units read without the export rule (`_step_moves`)."""
    from aicad.access import AnyOf
    from aicad.kernel.measure import _child
    from aicad.kits.mech.checks import _children, own_axis

    at = decl.at
    for moved in () if at is None else at.moveds if isinstance(at, AnyOf) else (at,):
        vouched = set()
        for m in moved.motions:
            named = (*m.moving, *getattr(m, "chains", ()))  # an exported slide carries its drag chains
            _children(node.part, named, type(m).__name__.lower(), decl.source, motion=m, call="")
            for p in own_axis(node.part, m):
                _child(node, p, decl)
            vouched.update(id(p) for p in named)
        for unit, _ in moved.moves:
            if id(unit) not in vouched:
                _child(node, unit, decl)


def measure_reach(node, decl, profile):
    """`decl` (a `Reach`) on the placed units below `node` (D1 spec §3, A1); at `any_of` positions (E1), each screw
    in one. R2: a `without=` state is verified first (`kernel.states.verify`: each part's own screws, its straight way
    out), its words added to a pass; a blocked screw's fixes end with the state that clears it, when one passes
    (`kernel.states.propose`)."""
    from dataclasses import replace

    from aicad.access import AnyOf
    from aicad.kernel import states

    said, left, off = "", None, None
    if decl.without:  # R2: the state verified first, in order (`kernel.states`)
        verdict = states.verify(node, decl, profile)
        if not verdict.ok:
            return verdict.result
        said, left, off = states.words(node, verdict.offs), verdict.left | _cables(node, decl), verdict.left

    def offer():  # R2: the parts in the way taken off, verified (only a failure's words ask for it), from the state
        return states.propose(node, decl, profile, off)  # as verified: its companions off too

    result = (_any_of(node, decl, profile, left, offer) if isinstance(decl.at, AnyOf) else
              _reach(node, decl, profile, left=left, offer=offer).result)
    if result.passed:
        return replace(result, message=result.message + said) if said else result
    return result


def _left_out(node, decl, leaves: bool = True) -> frozenset:
    """The units' paths `reach(without=)` leaves out (A1): a part's own, a part pattern's instances', a
    sub-assembly's parts' one by one (`_leaf_keys`); each part a direct child, a part pattern or exported up to one,
    else refused as any check's part is (`_child`). `leaves=False`: the paths as the message names them (a
    sub-assembly by its own)."""
    from aicad.kernel.measure import _child, _leaf_keys

    names = set()
    for p in decl.without:
        _child(node, p, decl)  # refused unless the node can name it
        names.update(_leaf_keys(node, p, decl) if leaves else [rel(node, i) for i in getattr(p, "instances", (p,))])
    return frozenset(names)


@dataclass(frozen=True)
class _Reached:
    """`_reach`'s outcome at one position: its `result` (None from a `brief` one that measured); `blocked` each
    blocked screw's label -> the part in its way (None: a belt could not run there, `result` says why); the `heads`
    checked; the screws a ball-end key cleared tilted, `(head, (tilt, azimuth))`; `keys` the units in the way, by key
    (R2: what a proposal takes off)."""

    result: object
    blocked: dict | None
    heads: list
    tilted: list
    keys: dict | None = None  # R2: each blocked screw's label -> the key (`rel`) of the unit in its way (None: desk)


def _cleared_text(node, decl, heads, tilted) -> str:
    """A pass's words after its count: the tool for each target, clear of every part, the parts the heads sit on
    and the tilts a ball-end key took."""
    texts = {}  # each distinct tool's words: the targets that take it
    for h in heads:
        text = tool_text(decl.tool if decl.tool is not None else tool_for(h.screw), h.screw, decl.room)
        texts.setdefault(text, {})[h.group] = None
    what = (f"{next(iter(texts))}, clear of every part" if len(texts) == 1 else
            "; ".join(f"{', '.join(groups)}: {text}" for text, groups in texts.items()) + "; each clear of every part")
    seats = dict.fromkeys(h.seat for h in heads if h.seat)
    on = f"; head on {', '.join(seats)}" if seats else ""
    return what + on + "".join(f"; {h.label} tilted {t:g}deg toward {_direction_text(v)}" for h, (t, v) in tilted)


def _without_text(node, decl) -> str:
    """` without cover, box.lid`: the parts `reach(without=)` names, by path (a pattern by its instances)."""
    return f" without {', '.join(sorted(_left_out(node, decl, leaves=False)))}" if decl.without else ""


def _any_of(node, decl, profile, left=None, offer=None):
    """Each screw reachable in one of `decl.at`'s positions at least (E1 spec §6). A pass names the screws each
    position clears. A screw blocked in every position fails with its block at the first in full and its blocker at
    each other (review T10-I2). A position where a belt cannot run clears nothing: it is named, and its failure is
    the check's only when every position's is."""
    from dataclasses import replace

    reached, broken = {}, {}
    for at in decl.at.moveds:
        one = _reach(node, replace(decl, at=at), profile, brief=True, left=left)
        if one.blocked is None:
            broken[at.label] = one.result
        else:
            reached[at.label] = (at, one)
    if not reached:
        return replace(next(iter(broken.values())), name=decl.label)
    common = set.intersection(*(set(one.blocked) for _, one in reached.values()))
    skipped = "".join(f"; at {label}: {result.message} (clears nothing)" for label, result in broken.items())
    if common:
        (at, _), *others = reached.values()
        first = _reach(node, replace(decl, at=at), profile, only=common, left=left, offer=offer).result
        elsewhere = "".join(f"; at {other.label}: {screw} blocked by {one.blocked[screw]}"
                            for other, one in others for screw in sorted(common))
        noun = "screw" if len(common) == 1 else "screws"
        return replace(first, name=decl.label, message=f"{len(common)} {noun} blocked in every position "
                       f"({', '.join(m.label for m in decl.at.moveds)}): {first.message}{elsewhere}{skipped}")
    heads = {h.label: h for _, one in reached.values() for h in one.heads}
    tilted = {h.label: (h, t) for _, one in reached.values() for h, t in one.tilted}
    noun = "screw" if len(heads) == 1 else "screws"
    parts = []
    for label, (_, one) in reached.items():
        cleared = [h for h in one.heads if h.label not in one.blocked]
        if cleared:
            parts.append(f"at {label}: " + ", ".join(f"{g} ({sum(h.group == g for h in cleared)})"
                                                     for g in dict.fromkeys(h.group for h in cleared)))
    what = _cleared_text(node, decl, list(heads.values()), list(tilted.values()))
    return _result(node, decl, PASS, f"{len(heads)} {noun} reachable, each in one position at least"
                   f"{_without_text(node, decl)}{_bench(node, decl)}: {what}; " + "; ".join(parts) + skipped,
                   Quantity(0.0, "volume"), Quantity(0.0, "volume"))


def scene(node, decl, at, left=frozenset()):
    """`(moves, bands)` at position `at` (a `Moved`, or None as placed): the units `at` moves (`_step_moves`), with
    what its motions let settle once the units in `left` are off (GitHub #73: `kernel.settle`), and the belts' bands
    and the members re-solved there (G2b; R1: a chain; a valve's spring as long as its retainer now lets it), or None
    when none moves. R2: `kernel.states` sets its sweeps up the same way."""
    moves = settled(node, decl, _step_moves(node, decl, at.moves) if at is not None else {}, left)
    from types import SimpleNamespace

    from aicad.kernel.measure import _Bands

    belts = _moved_belts(node, moves, decl.cables)
    bands = None
    if belts or getattr(moves, "rolls", None):  # G2b: the band as its clamps and wraps stand; R1: a chain re-solved
        # `_Bands` reads a RigidSweep's `belts`, `steps` (for a step's label) and `between`: a pose is one step with
        # no motions of its own, so a stand-in with those three (and `source`, for a chain refused at it) serves;
        # `hold=False` says it is a pose, not a stroke
        pose = SimpleNamespace(belts=belts, steps=[("as placed" if at is None else at.label, ())], between=None, source=decl.source)
        # one for every scene with these units moved so (a build order reads a few, thousands of times): the bodies
        # it solves are then the same ones, and what is measured of them is kept
        made = vars(node).setdefault("_scene_bands", {})
        key = (pose.steps[0][0], decl.source, decl.cables, tuple(sorted((k, _trsf_key(t)) for k, t in moves.items())))
        if key not in made or fresh() or getattr(moves, "rolls", None):
            made[key] = _Bands(node, pose, hold=False)
        bands = made[key]
    return moves, bands


def unit_key(node, unit) -> str | None:
    """The key (`rel`) of a unit in a tool's way, None for the desk (R2: a proposal takes the unit off)."""
    return None if unit is DESK else rel(node, unit.part)


def _reach(node, decl, profile, only=None, brief: bool = False, left=None, heads=None, offer=None) -> _Reached:
    """`decl` at its one position (`decl.at` a `Moved` or None); `only` the screws' labels to check (`_any_of`'s
    screws blocked everywhere). `brief`: the outcome without its words (`result` None but where a belt cannot run):
    `_any_of` reads a position's blocked screws and heads, and words only the screws blocked everywhere, measured
    again (a blocked screw's fixes, searched for its message, are most of a failing position's time). R2
    (`kernel.states`): `left` the units' keys left out (None: `without=`'s and the cables), `heads` a function
    `(moves, left) -> [_Head]` giving the screws to reach (None: `decl.targets`'), `offer` a function giving the state
    that clears a blocked screw (`kernel.states.propose`), or None: the last fix a failure names."""
    from aicad.kernel.measure import _BandBroken

    moves, bands = scene(node, decl, decl.at)
    left = _left_out(node, decl) | _cables(node, decl) if left is None else left
    try:
        bodies = _bodies(node, moves, bands, left)
    except _BandBroken as broke:
        return _Reached(_result(node, decl, FAIL, f"reach: {broke.message}", code=broke.code), None, [], [])
    feet = _feet(node)
    if decl.desk:
        bodies += _desk(node, feet)
    found = _heads(node, decl, moves, left, profile) if heads is None else heads(moves, left)
    heads = [h for h in found if only is None or h.label in only]
    tilted, blocked = [], []
    for head in heads:
        tool = decl.tool if decl.tool is not None else head.tool if head.tool is not None else tool_for(head.screw)
        pieces = envelope(tool, head.screw, decl.room if decl.room is not None else head.room)
        # only the first blocked screw's hit is worded (`blocked[0]`, below): its faces named, the others' not
        hit = _first_hit(head.point, head.out, pieces, bodies, named=not brief and not blocked)
        if hit is None:
            continue
        if isinstance(tool, KeyTool) and tool.tilt:
            found = _tilted(node, head, pieces, bodies, tool.tilt)
            if found is not None:
                tilted.append((head, found))
                continue
        blocked.append((head, tool, hit))
    keys = {h.label: unit_key(node, x.unit) for h, _, x in blocked}
    if brief:
        return _Reached(None, {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)
    where = "" if decl.at is None else f" at {decl.at.label}"
    if not blocked:
        noun = "screw" if len(heads) == 1 else "screws"
        return _Reached(_result(node, decl, PASS, f"{len(heads)} {noun} reachable{where}{_without_text(node, decl)}"
                                f"{_bench(node, decl, feet)}: {_cleared_text(node, decl, heads, tilted)}", Quantity(0.0, "volume"),
                                Quantity(0.0, "volume")), {}, heads, tilted)
    head, tool, hit = blocked[0]
    name = _name(hit.unit)
    if hit.unit is DESK:
        more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
        # probe FINDINGS quick fix 4: what is blocked, the fix, then the detail (agents cut at 200 characters)
        message = (f"{head.label}'s {head.screw} is blocked{where} by {DESK}{more}; fix: {DESK_FIX}; "
                   f"{tool_text(tool, head.screw, decl.room)} reaches below the plane the machine stands on")
        return _Reached(_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                                code="tool-blocked", location=hit.centre),
                        {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)
    p = hit.piece
    more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
    hint = ""
    if decl.at is not None and hit.move is None and (bands is None or rel(node, hit.unit.part) not in bands):
        # in the way where it stayed: a part left out of carried= (P2)
        hint = rides_hint(hit.unit, [u for k, u in _units_of(node).items() if k in moves], decl.at.label)
    sat = f" (its head on {head.seat})" if head.seat else ""
    # probe FINDINGS quick fix 4: what is blocked, the fix, then the detail (agents cut at 200 characters)
    offered = offer() if offer is not None else None
    state = f"; or {offered}" if offered else ""
    message = (f"{head.label}'s {head.screw}{sat} is blocked{where} by {name}{more}; fix: "
               f"{_fix(node, head, tool, hit, bodies, decl.room, name)}{state}{hint}; "
               f"{tool_text(tool, head.screw, decl.room)}; the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from the head) overlaps "
               f"{name} by {round(hit.volume, 3):g}mm³ at {_local_text(node, hit.centre)}, bounded by "
               f"{_faces_text(hit.names)}")
    return _Reached(_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                            code="tool-blocked", location=hit.centre, marks=hit.marks),
                    {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)


def name_reach(node, decl, call) -> None:
    """The motions a `reach`'s position comes from, exported as turns' are (`positions_named`)."""
    positions_named(node, decl)


def run_reach(node, decl, call):
    """`Reach`'s measurer (`aicad.checks.Measured`): at its form (check levels, `Reach.levels`)."""
    if call.level == "fast":
        return fast_reach(node, decl, call.profile)
    return measure_reach(node, decl, call.profile)


def fast_reach(node, decl, profile):
    """`decl` at fast (check levels spec §3): each screw's tool, its first piece alone (a key's arm in the socket, a
    driver's shaft, the fingers), straight in along the screw's axis; no hand, no tilt, no fix searched, the
    `without=` state not verified (its parts and their companions left out as heavy leaves them once it verifies,
    `states.left_of`). It may miss a block, never invent one: heavy reads the same first piece straight in among its
    pieces, so a screw blocked here is blocked there, unless a tool tilts (a ball-end key), whose tilts only heavy
    tries: such a screw is not read here, and the pass says so. With `at=any_of(...)` a screw fails only when it is
    blocked in every position, as heavy's does; a position where a belt cannot run fails as heavy's does."""
    from aicad.access import AnyOf
    from aicad.kernel import states
    from aicad.kernel.measure import _BandBroken

    cables = _cables(node, decl)
    left = (states.left_of(node, decl) if decl.without else _left_out(node, decl)) | cables
    positions = list(decl.at.moveds) if isinstance(decl.at, AnyOf) else [decl.at]
    feet = _feet(node)
    blocked, heads, tilting, broken = None, {}, {}, None
    for at in positions:
        moves, bands = scene(node, decl, at)
        try:
            bodies = _bodies(node, moves, bands, left)
        except _BandBroken as broke:
            broken = broken or broke
            continue
        if decl.desk:
            bodies += _desk(node, feet)
        here = {}
        for head in _heads(node, decl, moves, left, profile):
            heads.setdefault(head.label, head)
            tool = decl.tool if decl.tool is not None else head.tool if head.tool is not None else tool_for(head.screw)
            if isinstance(tool, KeyTool) and tool.tilt:  # a ball-end key's tilts are heavy's: not read here
                tilting[head.label] = head
                continue
            piece = envelope(tool, head.screw, decl.room if decl.room is not None else head.room)[0]
            hit = _first_hit(head.point, head.out, (piece,), bodies, named=False)
            if hit is not None:
                here[head.label] = (head, tool, hit, at)
        blocked = here if blocked is None else {k: v for k, v in blocked.items() if k in here}
    if blocked is None:  # no position measured: a belt cannot run in any (heavy's failure too)
        return _result(node, decl, FAIL, f"reach: {broken.message}", code=broken.code)
    noun = "screw" if len(heads) == 1 else "screws"
    if blocked:
        head, tool, hit, at = next(iter(blocked.values()))
        more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
        where = "" if at is None else f" at {at.label}"
        every = " in every position" if len(positions) > 1 else ""
        p = hit.piece
        return _result(node, decl, FAIL, f"{head.label}'s {head.screw} is blocked{where}{every} by {_name(hit.unit)}"
                       f"{more}: the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from "
                       f"the head) straight in overlaps it by {round(hit.volume, 3):g}mm³ at "
                       f"{_local_text(node, hit.centre)} (fast: the fixes, the hand and the tilts are heavy's)",
                       Quantity(hit.volume, "volume"), Quantity(0.0, "volume"), code="tool-blocked",
                       location=hit.centre)
    read = len(heads) - len(tilting)
    skipped = (f"; {len(tilting)} driven with a ball-end key, its tilts left to heavy" if tilting else "")
    state = "; the without= state not verified" if decl.without else ""
    each = ", each in one position at least," if len(positions) > 1 else ""
    return _result(node, decl, PASS, f"{read} of {len(heads)} {noun} clear straight in{each} by the tool's first piece "
                   f"(fast: the hand, tilts and fixes are heavy's){_without_text(node, decl)}{skipped}{state}",
                   Quantity(0.0, "volume"), Quantity(0.0, "volume"))
