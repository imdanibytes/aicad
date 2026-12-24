"""What a failing sweep's message suggests of a pair one of whose parts stood still: it rides on the other (`carried=`),
it touches it by design (`rides=`), or it has a motion of its own that this sweep leaves out."""
from aicad.checks import Planar, RigidSweep, Rotate, Shift, Spin, short_name
from aicad.core.part import export_target
from aicad.kernel.evaluate import Built
from aicad.kernel.mass import nodes as _walk
from aicad.kernel.measure.distance import _loose_box
from aicad.kernel.units import rel
from aicad.mechanism.moving import declared_motions

RIDES_GAP = 1.0  # mm: a still part whose box is this close to a moving part's, both as built, may ride on it


def rides_hint(node: Built, still: Built, movers, label: str) -> str:
    """After-probe P2: `still`, a part that did not move at `label`, whose box as built lies within
    `RIDES_GAP` of one of `movers`' (the parts that did; the nearest): it may sit on that part, left out of a
    Slide's `carried=` (only those move), so `"; tube does not move at carriage at 0mm; if it rides on carriage,
    list it in carried="`; else `""` (a part apart where both are built is an obstacle, not a passenger). One a motion
    `node`'s part can name moves is no passenger either: the two are swept together, or tied."""
    box = _loose_box(still.shape)
    near = [(box.Distance(_loose_box(m.shape)), m) for m in movers if m is not still and m.solids()]
    near = [(d, m) for d, m in near if d <= RIDES_GAP]
    if not near or not still.solids():
        return ""
    mover = min(near, key=lambda x: x[0])[1]
    name = short_name(still.part)
    if moves_itself(node, still):
        return (f"; {name} does not move at {label}, and has a motion of its own: sweep the two motions together, or "
                "tie one to the other (mech.tie)")
    return f"; {name} does not move at {label}; if it rides on {short_name(mover.part)}, list it in carried="


def moves_itself(node: Built, still: Built) -> bool:
    """Whether a motion `node`'s part can name (its own, or one a child exports) moves `still`: one the sweep leaves
    where it is built."""
    named = [*declared_motions(node.part), *(export_target(p) for child in node.children.values()
                                             for p in child.part.ports.values() if p.kind == "motion")]
    line = [still.part]
    while line[-1].owner is not None and line[-1].owner is not node.part:
        line.append(line[-1].owner)
    return any(x is y for m in named for y in m.moving for x in line)


def still_and_mover(node: Built, decl: RigidSweep, bad):
    """`(still, mover)` of a stroke's failing pair when one moves in the stroke and the other does not, else None. A
    belt or cable the stroke re-solves (`decl.belts`) is no still part (W1: "cable does not move ...; if it
    rides on carriage, list it in carried=", of a cable the carriage drags)."""
    if decl.between is None and not decl.ts:  # a gear's samples (a stroke read at its steps alone keeps its ts)
        return None
    moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}
    units = {b.part.path: b for b in _walk(node)}
    a, b = units.get(bad.a), units.get(bad.b)
    if a is None or b is None or (rel(node, a.part) in moving) == (rel(node, b.part) in moving):
        return None
    if any(u.part is p for u in (a, b) for p in decl.belts):
        return None
    return (b, a) if rel(node, a.part) in moving else (a, b)


def sweep_rides_hint(node: Built, decl: RigidSweep, bad) -> str:
    """A stroke's failure between a moving part and a still one: `rides_hint` for the still one."""
    pair = still_and_mover(node, decl, bad)
    return "" if pair is None else rides_hint(node, pair[0], [pair[1]], bad.label)


def _still_motion(motion) -> bool:
    """Whether a step's motion leaves its unit where it is built (G2b)."""
    if isinstance(motion, Shift):
        return all(abs(c) < 1e-9 for c in motion.vector)
    if isinstance(motion, Rotate):
        return abs(motion.degrees) < 1e-9
    if isinstance(motion, Planar):
        return abs(motion.turn) < 1e-9 and all(abs(c) < 1e-9 for c in motion.shift)
    if isinstance(motion, Spin):
        return abs(motion.turn) < 1e-9 and all(abs(c) < 1e-9 for c in motion.shift)
    return False


def as_built_hint(node: Built, decl: RigidSweep, bad) -> str:
    """G2b (the plotter probe's stuck point 7): a stroke that fails where its parts are built, between a moving part
    and a still one, says that parts touching by design go in `rides=`. A step that moves anything (a part that
    touches only there is an obstacle) says nothing, nor does a still part with a motion of its own."""
    pair = still_and_mover(node, decl, bad)
    step = next((motions for label, motions in decl.steps if label == bad.label), None)
    if pair is None or step is None or moves_itself(node, pair[0]) or not all(
            _still_motion(m) for _, m in step):
        return ""
    return f"; they touch as built: if they touch by design, list {short_name(pair[0].part)} in rides="
