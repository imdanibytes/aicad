"""`reach` measured (D1 spec §3): each screw's tool envelope (`aicad.access.envelope`), cylinders along its axis
outward from the head's top, cut (`BRepAlgoAPI_Common`) against every other direct child of the checking assembly
but `Tool`s, boxes first. A part `at=` moves is tested where it went (the envelope moved back into its frame, so
its faces keep their names). A blocked screw's fix is searched: a ball-end key's tilts, the key's short arm, a
longer key, else an access hole through the part in the way."""
import math
from dataclasses import dataclass

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.part import Port
from aicad.core.units import Quantity
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import extent_along, volume_props
from aicad.kernel.hole_checks import _holder, _world, hole_axes
from aicad.kernel.measure import _bounding, _faces_text, _local_text, _result, _step_moves
from aicad.access import TILT_STEPS, KeyTool, Piece, envelope, head_top, tool_for, tool_text

BLOCK = 1e-3  # mm³: an overlap above this blocks a tool (a boolean's noise is far below)
LONGEST = 150.0  # mm: a longer key is offered up to this room
SHORT_ARM_FIX = "the key's short arm in the socket, reach(..., room={l2:g}*mm), clears it"


@dataclass(frozen=True)
class _Head:
    label: str  # the screw's name: plate.screws[0], coupler.set_a
    point: tuple  # its head's top, world
    out: tuple  # its axis outward, a world unit vector
    screw: object
    owner: object  # the Built that holds the hole or port


@dataclass(frozen=True)
class _Hit:
    piece: Piece
    unit: object  # the Built in the way
    volume: float
    centre: tuple
    names: list
    marks: tuple


def _cylinder(point, axis, piece: Piece):
    start = tuple(p + piece.start * a for p, a in zip(point, axis))
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), piece.d / 2, piece.length).Shape()


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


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


def _heads(node, decl, moves) -> list[_Head]:
    out = []
    for target in decl.targets:
        if isinstance(target, Port):
            owner = node.children.get(target.owner.name)
            frame = port_frame(node, target)
            t = moves.get(target.owner.name)
            out.append(_Head(f"{target.owner.name}.{target.name}", _move(frame.point(), t), _turn(frame.n, t),
                             target.hardware, owner))
            continue
        owner = _holder(node, target, "reach", decl)
        t = moves.get(owner.part.name)
        screw = target.spec.item
        top = head_top(target.spec, screw)
        for a in hole_axes(owner, target):
            mouth, into, _ = _world(owner, a)
            out_axis = tuple(-c for c in into)
            point = tuple(m + top * o for m, o in zip(mouth, out_axis))
            out.append(_Head(a.name(target), _move(point, t), _turn(out_axis, t), screw, owner))
    return out


def _first_hit(point, axis, pieces, bodies) -> _Hit | None:
    """The first piece, nearest the head first, that a body overlaps by more than `BLOCK`, with where."""
    for piece in pieces:
        tool = _cylinder(point, axis, piece)
        box = _box(tool)
        for unit, shape, ubox, trsf in bodies:
            moved = tool if trsf is None else tool.Moved(TopLoc_Location(trsf.Inverted()))
            if (box if trsf is None else _box(moved)).IsOut(ubox):
                continue
            op = BRepAlgoAPI_Common(moved, shape)
            if not op.IsDone():
                continue
            props = volume_props(op.Shape())
            if props.Mass() > BLOCK:
                c = props.CentreOfMass()
                names, marks = _bounding(op, unit, op.Shape())
                return _Hit(piece, unit, props.Mass(), _move((c.X(), c.Y(), c.Z()), trsf), names, tuple(marks))
    return None


def _tilted(head: _Head, pieces, bodies, angle: float):
    """`(tilt, azimuth vector)` of the first tilt (angle/2, then angle, at `TILT_STEPS` azimuths) that clears every
    piece, else None."""
    a = head.out
    ref = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit(_cross(a, ref))
    v = _cross(a, u)
    for tilt in (angle / 2, angle):
        s, c = math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
        for k in range(TILT_STEPS):
            phi = 2 * math.pi * k / TILT_STEPS
            side = tuple(math.cos(phi) * x + math.sin(phi) * y for x, y in zip(u, v))
            axis = tuple(c * x + s * y for x, y in zip(a, side))
            if _first_hit(head.point, axis, pieces, bodies) is None:
                return tilt, side
    return None


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _direction_text(v) -> str:
    i = max(range(3), key=lambda k: abs(v[k]))
    return f"{'+' if v[i] > 0 else '-'}{'xyz'[i]}" if abs(v[i]) > 0.9 else "(" + ", ".join(
        f"{round(c, 2) + 0.0:g}" for c in v) + ")"


def _fix(head: _Head, tool, hit: _Hit, bodies, room) -> str:
    name = hit.unit.part.path.rsplit(".", 1)[-1]
    access = f"an access hole ≥ Ø{math.ceil(hit.piece.d * 2) / 2:g}mm through {name} along the screw's axis"
    pieces = envelope(tool, head.screw, room)
    fixes = []
    if hit.piece.what in ("hand", "handle") and isinstance(tool, KeyTool):
        from aicad.parts.data import key_for

        key = tool.key if tool.key is not None else key_for(head.screw)
        short = envelope(tool, head.screw, key.l2.value)
        if _first_hit(head.point, head.out, short, bodies) is None:
            fixes.append(SHORT_ARM_FIX.format(l2=key.l2.value))
        else:
            _, hi = extent_along(hit.unit.shape, head.point, head.out)
            need = math.ceil(hi + 0.5)
            longer = envelope(tool, head.screw, float(need))
            if need <= LONGEST and _first_hit(head.point, head.out, longer, bodies) is None:
                fixes.append(f"a longer key: room ≥ {need:g}mm takes the hand past {name} (reach(..., "
                             f"room={need:g}*mm))")
    if isinstance(tool, KeyTool) and not tool.tilt:
        tilt = _tilted(head, pieces, bodies, 25.0)
        if tilt is not None:
            fixes.append(f"a ball-end key tilted {tilt[0]:g}deg toward {_direction_text(tilt[1])} clears it "
                         "(tool=ball_key())")
    fixes.append(access)
    return "; or ".join(fixes)


def _bodies(node, moves) -> list:
    """`(unit, shape, box, move)` of every direct child with a body but a `Tool`: its shape as built, its box where
    `at=` moved it (`move`, or None)."""
    out = []
    for unit in node.children.values():
        if unit.part.kind == "tool" or not unit.solids():
            continue
        t = moves.get(unit.part.name)
        out.append((unit, unit.shape, _box(unit.shape if t is None else unit.shape.Moved(TopLoc_Location(t))), t))
    return out


def measure_reach(node, decl, profile):
    """`decl` (a `Reach`) on `node`'s placed children (D1 spec §3)."""
    moves = _step_moves(node, decl, decl.at.moves) if decl.at is not None else {}
    bodies = _bodies(node, moves)
    heads = _heads(node, decl, moves)
    tilted, blocked = [], []
    for head in heads:
        tool = decl.tool if decl.tool is not None else tool_for(head.screw)
        pieces = envelope(tool, head.screw, decl.room)
        hit = _first_hit(head.point, head.out, pieces, bodies)
        if hit is None:
            continue
        if isinstance(tool, KeyTool) and tool.tilt:
            found = _tilted(head, pieces, bodies, tool.tilt)
            if found is not None:
                tilted.append((head, found))
                continue
        blocked.append((head, tool, hit))
    where = "" if decl.at is None else f" at {decl.at.label}"
    if not blocked:
        what = tool_text(decl.tool or tool_for(heads[0].screw), heads[0].screw, decl.room)
        tilts = "".join(f"; {h.label} tilted {t:g}deg toward {_direction_text(s)}" for h, (t, s) in tilted)
        noun = "screw" if len(heads) == 1 else "screws"
        return _result(node, decl, PASS, f"{len(heads)} {noun} reachable{where}: {what}, clear of every part{tilts}",
                       Quantity(0.0, "volume"), Quantity(0.0, "volume"))
    head, tool, hit = blocked[0]
    name = hit.unit.part.path.rsplit(".", 1)[-1]
    p = hit.piece
    more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
    message = (f"{head.label}'s {head.screw} is blocked{where} by {name}: {tool_text(tool, head.screw, decl.room)}; "
               f"the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from the head) overlaps "
               f"{name} by {round(hit.volume, 3):g}mm³ at {_local_text(node, hit.centre)}, bounded by "
               f"{_faces_text(hit.names)}{more}; fix: {_fix(head, tool, hit, bodies, decl.room)}")
    return _result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                   code="tool-blocked", location=hit.centre, marks=hit.marks)
