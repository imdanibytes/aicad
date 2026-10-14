"""A catalogue clip's body against what sits beside it (W2 fix E2; fix E's re-review Important 1): `cables_ok`'s `clear`
clip rule reads a placed clip's body against every part but its host, every other clip and every cable it doesn't
hold, and a span's proposal (`kernel.span_checks`) reads the clip it would offer the same way, and against the clips
and spans offered before it in the same build. One reading, so a pasted proposal passes the rule.

A part or a clip is met where the two overlap by more than `kernel.measure._EPS` mm³ (a clip touching a wall is
clear of it); a cable's free span where it comes within its radius less `cable_rules.CONTACT` of the body (as
`cables_ok`'s clear reads a span against a clip: `cable_common.span_meets`), as built, and only where the same motions
move the span and the clip (a span that moves apart from it is `turns`' to sweep). Each is pruned by its box first,
then measured exactly. All lengths mm, in the checking node's frame."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.cable_common import _obstacles, _stop_motions, _store
from aicad.kernel.units import rel


@dataclass(eq=False)
class Near:
    """Something a clip's body may meet: how a failure names it (`words`), its placed shape and box, and whether it is
    a cable's pipe (met within its contact) or a solid (met by an overlap); a pipe's `cable`, and a clip's `holds` (the
    cables through it: ids)."""

    words: str
    shape: object
    box: object
    pipe: bool = False
    cable: object = None
    holds: frozenset = frozenset()


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


def _volume(a, b) -> float:
    from aicad.kernel.measure import volume_props

    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        return 0.0
    return max(volume_props(op.Shape()).Mass(), 0.0)


def meets(shape, box, near: Near) -> float | None:
    """The overlap (mm³; 0 for a pipe within its contact but no deeper) of a body `shape` (its box `box`) with `near`,
    or None: clear of it."""
    from aicad.kernel.measure import _EPS

    if box.IsOut(near.box):
        return None
    if near.pipe:
        dist = BRepExtrema_DistShapeShape(shape, near.shape)
        if not dist.IsDone() or dist.Value() > _EPS:
            return None
        return _volume(shape, near.shape)
    v = _volume(shape, near.shape)
    return v if v > _EPS else None


def body_of(spec):
    """The body a `Clip` of `spec` draws (`parts.clips.Clip.build`, evaluated by the kernel), in the clip's own frame (x
    along the run, z out of the face, its seat at the origin); None for a row with no body (a printed tie slot). Made
    once per row."""
    from aicad.core.part import Part
    from aicad.kernel.evaluate import _own_body
    from aicad.parts.clips import Clip

    if spec.family == "tie_slot":
        return None
    key = id(spec)
    if key not in _BODIES or _BODIES[key][0] is not spec:

        class _Body(Clip):  # the row's own drawing, with no host to sit on: Clip.build reads its spec alone
            def __init__(self, row):
                Part.__init__(self, spec=row)

            def _after_assign(self, assembly, name):
                return None

        _BODIES[key] = (spec, _own_body(_Body(spec)).body.shape)
    return _BODIES[key][1]


_BODIES: dict = {}


def placed(local, origin, u, n):
    """`local` (a clip's body in its own frame) placed with its seat at `origin`, x along `u` and z along `n` (the
    node's frame)."""
    trsf = gp_Trsf()
    trsf.SetDisplacement(gp_Ax3(), gp_Ax3(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)))
    return local.Moved(TopLoc_Location(trsf))


def neighbours(node, motions, skip: set, held: set, facts_of, extra=()) -> list:
    """What a clip moved by `motions` may meet below `node` (`Near` each): every part a still span may meet
    (`cable_common._obstacles`: every other clip, a drag chain's envelope, a belt), but those in `skip` (ids: the clip
    and its host); each free span, as built, of every cable below `node` but those in `held` (ids: the cables through
    the clip), where the same motions move its stops and the clip (`facts_of(cable)`: the cable solved); and `extra`
    (a proposal's: what was offered before it)."""
    from aicad.parts.cable_checks import cables_below

    store = _store(node).setdefault("clip_clear", {})
    if "parts" not in store:
        store["parts"] = [(u.part, how, Near(rel(node, u.part), u.shape, _box(u.shape)))
                          for u, how in _obstacles(node)]
    out = [n for part, _, n in store["parts"] if id(part) not in skip]
    for cable in cables_below(node.part):
        if id(cable) in held:
            continue
        f = facts_of(cable)
        key = ("spans", id(f))
        if key not in store:
            store[key] = (f, _spans(node, cable, f))  # the facts kept: their id is never reused within the run
        out += [n for how, n in store[key][1] if how == motions]
    return out + [n for n in extra if not (n.pipe and n.cable is not None and id(n.cable) in held)]


def _spans(node, cable, f) -> list:
    """`[(the motions moving it, Near), ...]`: `cable`'s free spans as built (each one's pipe at its radius less
    CONTACT, as `cables_ok`'s clear reads it), those whose stops move together."""
    from aicad.parts import cable_rules as cr

    out = []
    for fr in f.solved.free:
        if fr.span is None:
            continue
        moved = [_stop_motions(node, s) for s in (fr.stop_a, fr.stop_b)]
        if moved[0] != moved[1]:
            continue
        r = fr.rho if fr.rho is not None else cable.spec.od.value / 2
        shape = pipes(fr.pieces, r - cr.CONTACT.value)
        if shape is not None:
            out.append((moved[0], Near(f"{cable.name}'s span {fr.index} ({fr.a} to {fr.b}), which it doesn't hold",
                                       shape, _box(shape), pipe=True, cable=cable)))
    return out


def pipes(pieces, r: float):
    """`pieces` (a span's) swept at radius `r`, one compound; None when every piece is under the drawing floor."""
    from aicad.kernel.cables import DRAW_TOL, _pipe
    from aicad.kernel.measure import _compound
    from aicad.parts.cable_path import PIECE_TOL

    kept = [p for p in pieces if p.length >= max(DRAW_TOL, PIECE_TOL)]
    return _compound([_pipe(p, r) for p in kept]) if kept else None


def hits(shape, near: list) -> list:
    """`[(Near, mm³), ...]`: what a body `shape` meets among `near`, in order."""
    box = _box(shape)
    out = []
    for n in near:
        v = meets(shape, box, n)
        if v is not None:
            out.append((n, v))
    return out


def _moved(shape, box, vector):
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*vector))
    return shape.Moved(TopLoc_Location(trsf)), box.Transformed(trsf)


def clear_move(shape, near: list, ways: list, fits=None) -> tuple | None:
    """`(mm, k)`: the least move along one of `ways` (directions in the node's frame, unit) that takes a body `shape`
    clear of everything in `near` (`clip_rules.MOVE_STEP` at a time up to `MOVE_REACH`, then halved to 0.1mm; `fits(k,
    mm)`: whether the clip still sits on its face there, its cables' spans still good), plus `clip_rules.MOVE_MARGIN`
    where that still clears and fits (W2 fix E3: the least move lands on the boundary), or None: no place within reach
    clears it."""
    from aicad.parts import clip_rules as clr

    box = _box(shape)
    reach = clr.MOVE_REACH.value
    around = [n for n in near if box.Distance(n.box) <= reach + 1e-9 or not box.IsOut(n.box)]

    def clear_at(k, s) -> bool:
        if fits is not None and not fits(k, s):
            return False
        moved, moved_box = _moved(shape, box, np.asarray(ways[k]) * s)
        return all(meets(moved, moved_box, n) is None for n in around)

    step = clr.MOVE_STEP.value
    steps = int(math.floor(reach / step + 1e-9))
    for i in range(1, steps + 1):
        s = i * step
        for k in range(len(ways)):
            if clear_at(k, s):
                lo, hi = s - step, s
                while hi - lo > 0.05:
                    mid = (lo + hi) / 2
                    if clear_at(k, mid):
                        hi = mid
                    else:
                        lo = mid
                at = round(hi, 1)
                at = at if at > 0 and clear_at(k, at) else math.ceil(hi * 10 - 1e-9) / 10
                margin = round(at + clr.MOVE_MARGIN.value, 1)
                return (margin, k) if clear_at(k, margin) else (at, k)
    return None
