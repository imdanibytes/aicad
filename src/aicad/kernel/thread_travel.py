"""The thread a pair keeps engaged over a motion's travel (#312): a passing sweep proves nothing is hit, and says nothing
of a nut that has run off its screw.

Each `thread` relation of the build whose two parts a sweep moves along the thread's axis relative to each other keeps
the least engagement its `thread-engagement` rule asks (`thread_engagement.least_of`; a `threads_mate`'s own least where
one is declared) at every pose the sweep reads, both ends of each stroke among them: between two poses along a line the
engaged length is least at one of them (`over_sweep`). One already short where it is built is its own check's.
`least_engaged` reads the same for `aicad.thread.engaged`, which a strength check rates."""
import dataclasses
import itertools
import math

import numpy as np
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from aicad.checks import FAIL, RigidSweep
from aicad.core.relations import below, end_part
from aicad.kernel.common import xyz_array
from aicad.kernel.connections import COAXIAL, PARALLEL
from aicad.kernel.measure.base import check_result
from aicad.kernel.measure.sweep import step_moves
from aicad.kernel.related import between, of_kind
from aicad.kernel.thread_engagement import TOL, least_of
from aicad.kernel.units import rel

def _poses(decl):
    """`(label, motions)` of every pose `decl` reads: its steps, or a box of slides' strokes, both ends of each."""
    if decl.grid is None:
        yield from decl.steps
        return
    for k in range(len(decl.grid.slides)):
        at, _, _ = decl.grid.line(k, tuple(s.at for i, s in enumerate(decl.grid.slides) if i != k))
        yield at(0.0)
        yield at(1.0)


def _moved(node, moves: dict, part) -> gp_Trsf | None:
    """How a pose moves `part`: its own move, or that of the nearest assembly above it with one."""
    while part is not None and part is not node.part:
        found = moves.get(rel(node, part))
        if found is not None:
            return found
        part = part.owner
    return None


def _along(e, male: gp_Trsf | None, female: gp_Trsf | None) -> float | None:
    """How far the threaded end has moved into the tapped one along the thread's axis (mm), None where the motion takes
    it off that axis."""
    move = gp_Trsf() if female is None else female.Inverted()
    if male is not None:
        move.Multiply(male)
    axis = np.array(e.axis)
    shift = xyz_array(gp_Pnt(*e.point).Transformed(move)) - np.array(e.point)
    along = float(shift @ axis)
    if abs(float(xyz_array(gp_Vec(*e.axis).Transformed(move)) @ axis)) < PARALLEL or \
            np.linalg.norm(shift - along * axis) > COAXIAL:
        return None
    return along


def over_sweep(node, decl, result):
    """`result` (a passing sweep's), failed where a thread runs out along the travel (the module docstring), else
    naming the least each thread it moves along keeps."""
    pairs = []
    for r in of_kind(node, "thread"):
        if r.thread is not None:
            male = end_part(r.thread.threaded)
            pairs.append((r, male, r.b if male is r.a else r.a))
    if not pairs:
        return result
    least: dict = {}  # a pair's index -> (engaged, label), over the poses that move it along its axis
    for label, motions in _poses(decl):
        moves = step_moves(node, decl, motions)
        for i, (r, male, female) in enumerate(pairs):
            along = _along(r.thread, _moved(node, moves, male), _moved(node, moves, female))
            if along is None or abs(along) <= TOL:
                continue
            engaged = r.thread.moved(along)
            if i not in least or engaged < least[i][0]:
                least[i] = (engaged, label)
    said = []
    for i, (engaged, label) in least.items():
        r, male, female = pairs[i]
        need, held = r.least or least_of(r.thread, male)
        if engaged < min(need, r.thread.length) - TOL:
            return check_result(node, decl, FAIL, f"{decl.label}: {rel(node, male)} runs out of {rel(node, female)}: at "
                           f"{label} {engaged:.2f}mm of {r.thread.spec.label} thread is engaged, under the "
                           f"{need:.2f}mm it needs ({held}): a longer thread, or a range that ends sooner")
        said.append(f"{rel(node, male)} keeps at least {min(engaged, r.thread.length):.4g}mm of thread in "
                    f"{rel(node, female)}")
    return dataclasses.replace(result, message=f"{result.message}; {'; '.join(said)}") if said else result


def least_engaged(reader, screw, nut, motion) -> float | None:
    """The thread (mm) `screw` engages in `nut` (parts, or their features) on `reader`'s evaluated tree, the least over
    `motion`'s range (None: as built): `aicad.thread.engaged`'s reading. None where they share no thread there."""
    found = [r.thread for r in between(reader.root, screw, nut) if r.kind == "thread" and r.thread is not None]
    if not found:
        return None
    if motion is None:
        return min(e.length for e in found)
    kind = motion.kinematics()
    lines = [np.linspace(c.lo, c.hi, c.default_steps + 1) for c in kind.coordinates()]
    if len(lines) > 1:  # several coordinates: the corners of their box
        lines = [(line[0], line[-1]) for line in lines]
    node = reader.root if motion.frame is None else reader.nodes(motion.frame)[0]
    stub, a, b = RigidSweep(), end_part(screw), end_part(nut)
    least = math.inf
    for q in itertools.product(*lines):
        moves = step_moves(node, stub, kind.moves(tuple(float(v) for v in q)).moves)
        for e in found:
            male, female = (a, b) if end_part(e.threaded) is a or below(a, end_part(e.threaded)) else (b, a)
            along = _along(e, _moved(node, moves, male), _moved(node, moves, female))
            least = min(least, 0.0 if along is None else e.moved(along))
    return least


__all__ = ["least_engaged", "over_sweep"]
