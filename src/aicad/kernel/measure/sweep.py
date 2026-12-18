"""The rigid sweep's engine (`aicad.kernel.measure`): `RigidSweep` (`mech.turns_ok`) moves the evaluated solids rigidly
through its steps, never rebuilding, and fails at the first step where a pair touches or overlaps. This module holds
the samples and their motions, the belts and cables re-solved at each pose (`_Bands`), the swept-distance bounds, the
refinement between samples, the followers and the hints a failure gives."""

import dataclasses
import functools
import heapq
import math
from collections.abc import Callable

import numpy as np
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.common import moved_xyz
from aicad.kernel.nondestructive import nd_common
from aicad.checks import (FAIL, PASS, CheckResult, Composed, Declaration, Planar, RigidSweep, Roll, Rotate, Shift,
                          Spin, short_name)
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import Part, port_origin
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import frame_of, fresh, memoised, rel
from aicad.kernel.mass import nodes as _walk
from aicad.kernel.faces import volume
from aicad.kernel.measure.base import _EPS, _is_cable, _mm3, _result, _unit_of, _units
from aicad.kernel.measure.distance import (_box_gap, _loose_box, _midpoint, _node_axis, _pairs,
                                           _parted_by_slack, _Pieces, _shift, _Unit, _unit)
from aicad.traits import has
from .sweep_bounds import SWEPT_MARGIN, _face_boxes, boxed_gap, cable_gap, least_box_gap, planar_gap, refine_scale
from .sweep_bounds import axis_frame as _axis_frame, band_spine_gap as _spine_gap, planar_frame as _planar_frame
from aicad import flexible
from .sweep_bands import _BandBroken, band_scale, _Bands, _allowed, _pair_units, _within
from . import triangles
from .sweep_steps import Sample, bearing, fails
from .swept import Kept, Relative, apart_over


def _motion_trsf(node: Built, motion, unit: Built | None = None, memo: dict | None = None) -> gp_Trsf:
    """A motion as a world transform: a planar `(turn_deg, du, dv)` in `node`'s own frame, P·(shift∘turn)·P⁻¹ with
    P the node's placement; a `Spin` in the unit's own frame, U·(shift∘turn)·U⁻¹ with U the unit's (G2a): for a
    carried part, `unit` is its carrier's (`Spin.carrier`); a `Shift` (D1) a translation in its frame's axes,
    F·T·F⁻¹ with F the placement of `Shift.frame` (A1: a `mech` motion's own assembly, `frame_of`; else `node`'s);
    a `Rotate` (G2b) about its port's placed axis; a `Composed` each of its motions in turn. `memo` (W3 speed pass,
    one step's): a `Shift`'s transform by the Shift itself, which no unit changes (a slide's one shift of its parts)."""
    if isinstance(motion, Composed):  # G2b: reach(at=[...]): each motion in turn
        out = gp_Trsf()
        for m in motion.motions:
            out = _motion_trsf(node, m, unit, memo).Multiplied(out)
        return out
    if isinstance(motion, Rotate):  # G2b: a swing, about its port's axis (placed: world)
        frame = port_frame(node, motion.about)
        rot = gp_Trsf()
        rot.SetRotation(gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n)), math.radians(motion.degrees))
        return rot
    if isinstance(motion, Planar):  # the folding chair: a link's turn about its plane's axis, then its shift
        move = gp_Trsf()
        move.SetRotation(gp_Ax1(gp_Pnt(*motion.origin), gp_Dir(*motion.normal)), math.radians(motion.turn))
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*motion.shift))
        move = shift.Multiplied(move)
        place = frame_of(node, motion).placement
        if place is not None:
            move = place.Multiplied(move).Multiplied(memoised("inverted", frame_of(node, motion), place,
                                                              place.Inverted))
        return move
    if isinstance(motion, Shift):  # D1: a straight line in the checking assembly's own axes (A1: or its frame's)
        hit = None if memo is None else memo.get(id(motion))
        if hit is not None and hit[0] is motion:
            return hit[1]
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*motion.vector))
        frame = frame_of(node, motion)
        place = frame.placement
        if place is not None:
            move = place.Multiplied(move).Multiplied(memoised("inverted", frame, place, place.Inverted))
        if memo is not None:
            memo[id(motion)] = (motion, move)
        return move
    rot, shift = gp_Trsf(), gp_Trsf()
    if isinstance(motion, Spin):
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(motion.turn))
        shift.SetTranslation(gp_Vec(*motion.shift))
        place = None if unit is None else unit.placement
    else:
        turn, du, dv = motion
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
        shift.SetTranslation(gp_Vec(du, dv, 0))
        place = node.placement
    local = shift.Multiplied(rot)  # turn first, then shift
    if place is None:
        return local
    return place.Multiplied(local).Multiplied(place.Inverted())


def _reading(memo: dict | None, ux: _Unit, uy: _Unit, tx, ty, axis, held: list | None = None) -> tuple:
    """`ux.distance(uy, tx, ty, axis, held)`, read once per pose of the one seen from the other (`memo`, one
    sweep's; None: read afresh): a rigid move of both changes no distance, and the closest points move with them. A
    pair carried alike (a belt and the bearing beside it on one turning body) is read once for the whole sweep, a
    crank's second turn not at all. Keyed by the two units themselves, so a band solved again is read again."""
    if memo is None or fresh():
        return ux.distance(uy, tx, ty, axis, held)
    back, seen = _seen(tx, ty)
    key = (id(ux), id(uy), seen)
    hit = memo.get(key)
    if hit is None:
        mark: list = []
        value, pairs = ux.distance(uy, tx, ty, axis, mark)
        if back is not None:
            pairs = [tuple(moved_xyz(c, back) for c in pair) for pair in pairs]
        hit = memo[key] = (value, pairs, bool(mark), ux, uy)  # the units kept: an id is never used again
    value, pairs, was_held = hit[:3]
    if was_held and held is not None:
        held.append(True)
    if ty is not None:
        pairs = [tuple(moved_xyz(c, ty) for c in pair) for pair in pairs]
    return value, pairs


def _far(memo: dict, ux: _Unit, uy: _Unit, tx, ty, band: bool, clear: float, whole: bool = False) -> float | None:
    """A lower bound on a pair's distance at a step, when its meshes prove it past `SWEEP_MARGIN` (and `clear`):
    their triangles' distance less the meshes' slack (`triangles.apart`: a little past the margin at most, or with `whole`
    however far it is). The pair cannot touch there, and is measured only if it may be the sweep's closest
    (`_settle`). Read once per pose of the one seen from the other, as `_reading` is. Asked of a pair OCCT is slow on
    only: a band's (a belt 85mm from a bearing: 12s) or one of many faces (`triangles.worth`). None: measure it."""
    if fresh() or isinstance(ux, _Pieces) or isinstance(uy, _Pieces) or not (band or triangles.worth(ux, uy)):
        return None
    return _apart(memo, ux, uy, tx, ty, max(SWEEP_MARGIN, clear), whole)


def _apart(memo: dict | None, ux: _Unit, uy: _Unit, tx, ty, clear: float, whole: bool = False) -> float | None:
    """`triangles.apart(ux, uy, tx, ty, clear, whole)`, read once per pose of the one seen from the other (`memo`,
    as `_reading`'s). A pair whose meshes ran out of their walk once (two plates a millimetre apart over their whole
    faces) is not asked again in this sweep: OCCT reads it."""
    if memo is None:
        return triangles.apart(ux, uy, tx, ty, clear, whole)
    dull = ("dull", id(ux), id(uy))
    if dull in memo:
        return None
    key = ("apart", clear, whole, id(ux), id(uy), _seen(tx, ty)[1])
    if key not in memo:
        spent: list = []
        memo[key] = (triangles.apart(ux, uy, tx, ty, clear, whole, spent), ux, uy)
        if spent:
            memo[dull] = (ux, uy)
    return memo[key][0]


@dataclasses.dataclass
class _Later:
    """A pair at a step its meshes prove apart (`_far`): its place among the step's samples, its lower `bound`,
    `whole()`, the bound its meshes give read to the end (None: none), and `read()`, which measures it (its
    `Sample`)."""

    bound: float
    a: str
    b: str
    whole: Callable
    read: Callable


def _settle(node: Built, per_step: list, clear: float, meshed: list | None) -> None:
    """Each step's `_Later`s measured or dropped, in place: the sweep's closest reading is the least of its
    samples, so one proved farther than the least read so far is never it and is left unmeasured (its pair in
    `meshed`, when given), the nearest bounds read first. A sample at or under its tray's lift (`_resting`), or
    within `clear` (a touch: one read again and found apart, OCCT-045, is passed over), is no closest reading the
    check gives, so none stands in for one here."""
    trays: dict = {}

    def counts(s: Sample) -> bool:
        if (s.a, s.b) not in trays:
            trays[(s.a, s.b)] = _resting(node, s.a, s.b)
        tray = trays[(s.a, s.b)]
        return s.distance > clear and (tray is None or s.distance > tray.lift + 1e-6)

    least = min((s.distance for step in per_step for s in step if isinstance(s, Sample) and counts(s)),
                default=math.inf)
    later = [(s.bound, k, i, False) for k, step in enumerate(per_step) for i, s in enumerate(step)
             if isinstance(s, _Later)]
    heapq.heapify(later)
    while later and later[0][0] <= least:
        _, k, i, whole = heapq.heappop(later)
        if not whole and (bound := per_step[k][i].whole()) is not None:
            heapq.heappush(later, (bound, k, i, True))  # its meshes' own distance first: most are far past `least`
            continue
        sample = per_step[k][i] = per_step[k][i].read()
        least = min(least, sample.distance)
    for step in per_step:
        if meshed is not None:
            meshed.extend((s.a, s.b) for s in step if isinstance(s, _Later))
        step[:] = [s for s in step if isinstance(s, Sample)]


def _seen(tx, ty) -> tuple:
    """`(back, key)`: `ty` inverted (None: as placed) and the pose of x seen from y, rounded, as a memo's key."""
    back = None if ty is None else ty.Inverted()
    seen = tx if back is None else (back if tx is None else back.Multiplied(tx))
    return back, None if seen is None else tuple(
        round(seen.Value(i, j), 9) + 0.0 for i in (1, 2, 3) for j in (1, 2, 3, 4))


SWEEP_MARGIN = 1.0  # mm: a pair whose moved boxes stay farther apart than this at every step is not measured
REFINE = 0.1  # mm of stroke: a continuous sweep bisects down to this (D1 Decision 27)


def _turns(motion) -> bool:
    """Whether a step's motion turns its unit (a gear's spin), not only translates it (a Shift, a Spin with no
    turn: a rack's travel, a nut's lift): the continuous refinement's bound holds for translations only."""
    if isinstance(motion, (Shift, Rotate, Planar)):
        return False  # a swing's bound is its reach times its turn (`_swing_stroke`), a linkage's `_planar_stroke`, a
        # tied family's `_turning_stroke`
    if isinstance(motion, Composed):
        return any(_turns(m) for m in motion.motions)
    if isinstance(motion, Spin):
        return abs(motion.turn) > 1e-12
    return abs(motion[0]) > 1e-12


def _probe(node: Built, decl: RigidSweep, ux: _Unit | None, uy: _Unit | None, x: Built, y: Built, axis,
           bands: _Bands | None = None, units: dict | None = None, scale: float | None = None,
           read: dict | None = None):
    """A continuous sweep's pair at any t in [0, 1] (D1): `t -> (distance, Sample or None)`, the sample when they
    touch (a touch the sweep's `slack` parts is none: the solids' own error). Both units are moved by their own
    world transforms at t (`_step_moves`), as a step's are, so a unit's motion is never compared in another's
    frame (D1 Task 6's frame bug). A re-solved belt's band (G2b, `bands`; its `ux` or `uy` None) is solved at t's
    moves instead. A pair with a follower (G2b) solves the followers at t's moves too, so a touch found at a step is
    bisected back to where they first meet."""
    clear = decl.clear.value
    kx, ky = rel(node, x.part), rel(node, y.part)
    follows = {rel(node, p) for f in decl.followers for p in f.moving}  # E4: and a member hooked on a follower
    lifted = units is not None and bool({kx, ky} & (follows | (bands.lifted(follows) if bands is not None else set())))

    def rigid(moves) -> tuple:
        # each unit's world transform at a t's moves, both rigid units (no band)
        tx, ty = moves.get(kx), moves.get(ky)
        if bands is not None:
            tx, ty = _allowed(bands, x, y, tx, ty)  # R1: a cutter entering its sacrificial part
        return tx, ty

    def at(t: float):
        label, moves = _between(node, decl, bands, t)
        if lifted:
            moves = _followed(node, decl, moves, units, None, 0)
        if bands is not None and (kx in bands or ky in bands):
            if (far := bands.far(units, x, y, moves, ("t", t))) > clear:  # E4: a member's capsule, no solid made
                return far, None
            spine = decl.planar is not None and not fresh()  # a linkage's turning cable (a slide's: as before)
            if spine and (far := cable_gap(bands, units, x, y, moves, ("t", t))) is not None and far > clear:
                return far, None  # its pieces' centre lines past clear, no pipe drawn (`sweep_bounds.cable_gap`)
            vx, vy, tx, ty = _pair_units(units, bands, x, y, moves, ("t", t))
            if spine and (far := _spine_gap(vx, vy, tx, ty)) is not None and far > clear:
                return far, None  # its pieces' centre lines past clear: apart, no pipe measured (`spine_gap`)
            if (not fresh() and all((k not in bands or bands.whole(u)) and not isinstance(u, _Pieces)
                                    for u, k in ((vx, kx), (vy, ky)))
                    and triangles.worth(vx, vy) and (far := _apart(read, vx, vy, tx, ty, clear)) is not None):
                return far, None  # a band carried whole (`_Bands.carried`) reads as a rigid unit does
        else:
            vx, vy, (tx, ty) = ux, uy, rigid(moves)
            if (far := at.boxed(tx, ty) if hasattr(at, "boxed") else None) is not None and far > clear:
                return far, None  # its faces' boxes past clear, neither inside the other (`sweep_bounds.boxed_gap`)
            if meshed and (far := _apart(read, vx, vy, tx, ty, clear)) is not None:
                return far, None  # its triangles past clear and the meshes' slack: apart, OCCT never asked
        held: list = []
        value, pairs = _reading(read, vx, vy, tx, ty, axis, held)
        value = 0.0 if value <= _EPS else value
        if value > clear or _parted_by_slack(vx, vy, tx, ty, decl.slack.value, clear, axis, None):
            return value, None
        recheck = functools.partial(_second_reading, vx, vy, tx, ty, clear) if held else None
        return value, Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), recheck=recheck)

    stiff = (not lifted and not fresh() and ux is not None and uy is not None
             and not isinstance(ux, _Pieces) and not isinstance(uy, _Pieces))  # two rigid units, moved as the steps say
    meshed = stiff and triangles.worth(ux, uy)
    older = None  # a bound an older speed pass gives the pair, asked before its meshes'
    # B1 (sweep speed): a straight sweep's rigid pair, neither unit a band nor a follower, may be proved apart over
    # an interval by its faces' boxes swept between the interval's ends (`_swept_gap`), where `_refine` would bisect
    if (decl.straight and not lifted and not fresh() and ux is not None and uy is not None
            and not isinstance(ux, _Pieces) and not isinstance(uy, _Pieces)):
        older = at.swept = lambda t0, t1, d0, d1: _swept_gap(ux, uy, *rigid(_between(node, decl, bands, t0)[1]),
                                                             *rigid(_between(node, decl, bands, t1)[1]), d0, d1)
    elif (decl.planar is not None and decl.planar[4:] != (False,) and scale is not None and not lifted and not fresh()
          and ux is not None and uy is not None and not isinstance(ux, _Pieces) and not isinstance(uy, _Pieces)):
        # a layered linkage's rigid pair: its faces' boxes keep their place along the normal (`sweep_bounds.planar_gap`)
        older = at.swept = planar_gap(ux, uy, lambda t: rigid(_between(node, decl, bands, t)[1]),
                                      _planar_frame(node, decl)[1], scale)
        at.boxed = functools.partial(boxed_gap, ux, uy)
    if stiff and decl.ts:
        at.swept = _moved_apart(decl, ux, uy, lambda t: rigid(_between(node, decl, bands, t)[1]), older)
    elif bands is not None and (kx in bands or ky in bands) and not lifted and not fresh() and decl.ts:
        # a band carried whole by what holds it (`_Bands.carried`) is one unit at every pose: swept as a rigid one
        vx, vy, _, _ = _pair_units(units, bands, x, y, _between(node, decl, bands, decl.ts[0])[1], ("t", decl.ts[0]))
        if all((k not in bands or bands.whole(u)) and not isinstance(u, _Pieces) for u, k in ((vx, kx), (vy, ky))):
            def pose(t: float) -> tuple:
                wx, wy, tx, ty = _pair_units(units, bands, x, y, _between(node, decl, bands, t)[1], ("t", t))
                if wx is not vx or wy is not vy:
                    raise _Resolved
                return tx, ty

            at.swept = _moved_apart(decl, vx, vy, pose, None)
    return at


class _Resolved(Exception):
    """A band read as carried whole was solved again at a pose (`_probe`): its pair is no rigid pair after all."""


def _moved_apart(decl: RigidSweep, ux: _Unit, uy: _Unit, pose, older):
    """`swept(t0, t1, d0, d1)` for `_refine` of a rigid pair, by its own relative motion on its meshes
    (`measure.swept`): `older`'s bound first (a straight sweep's, a layered linkage's), then the pair's envelopes
    (apart for the whole sweep, a journal in its bearing) and its triangles' own paths over the interval. A pair that
    moves as one keeps its distance. Infinite when proved; the walk's ends are apart, so no face crossing another in
    between leaves neither inside the other (`_swept_gap`'s argument). Made on first use: a pair the walk's own
    bound proves never asks."""
    clear = decl.clear.value
    made: list = []
    proved: dict = {}  # an interval's answer by the relative poses at its ends and three between: a crank's second
    # turn is its first

    def seen(found, t: float) -> bytes:
        rotation, shift = found.relative.at(t)
        return np.round(np.concatenate([rotation.ravel(), shift]), 9).tobytes()

    def envelope():
        if not made:
            mx, my = triangles.mesh_of(ux), triangles.mesh_of(uy)
            try:
                relative = Relative(pose, decl.ts)
            except _Resolved:
                made.append(None)
                return None
            if relative.kind == "fixed":
                made.append(True)
            elif mx is None or my is None:
                made.append(None)
            else:
                made.append(Kept(mx, my, relative, clear + 2 * triangles.SLACK))
        return made[0]

    def swept(t0: float, t1: float, d0: float, d1: float):
        least = None if older is None else older(t0, t1, d0, d1)
        if least is not None and least > clear:
            return least
        found = envelope()
        try:
            if found is True:
                return math.inf
            if found is not None:
                key = tuple(seen(found, t0 + (t1 - t0) * k / 4) for k in range(5))
                if key not in proved:
                    proved[key] = apart_over(found, t0, t1)
                if proved[key]:
                    return math.inf
        except _Resolved:
            made[0] = None
        return least

    return swept


def _swept_gap(ux: _Unit, uy: _Unit, tx0, ty0, tx1, ty1, d0: float, d1: float) -> float | None:
    """A lower bound on two units' distance over a straight sweep's interval (B1, sweep speed), `d0` and `d1` its
    readings (or lower bounds) at the ends: each unit moved by a translation at either end (`tx0`, `ty0` at the start,
    `tx1`, `ty1` at the end; None: as placed) and, the motion being affine in t (`RigidSweep.straight`), by the
    translation between them in between. The larger of two bounds:

    - by the pair's own motion: their distance is 1-Lipschitz in the one's shift relative to the other, which moves
      no farther than the difference of their shifts between the ends;
    - by the faces' boxes: each face lies inside its box swept between the two ends' (their union, a box too)
      throughout, so the least distance between two such boxes, one of each unit's, bounds every face reading in the
      interval from below; and neither unit's points (on its faces) then cross the other's faces, so whether one lies
      inside the other (`_Unit.holds`) stays as at the interval's ends, where the pair is apart.

    Each less `SWEPT_MARGIN` (OCCT's own error, and the motion's rounding off affine): `_refine` takes it as proof that
    no reading in the interval touches when it is past `clear`, so its walk finds the touch it found without it. Unless
    OCCT misread a probe the bound skips as touching (OCCT-045's classifier, or a distance short by over the margin):
    the walk then went on past that false touch to a real one, if any, where it used to stop there. None when either unit turns at an end (a transform not
    a translation); the first bound alone when a unit has a face no box holds."""
    moves = [_shift(t) for t in (tx0, ty0, tx1, ty1)]
    if any(m is None for m in moves):
        return None
    a0, b0, a1, b1 = (np.array(m) for m in moves)
    # the pair's own motion: one moved relative to the other no farther than this over the interval, so their
    # distance, at least d0 and d1 at its ends, is at least their mean less half of it anywhere in it (two parts
    # carried alike: never closer than at the ends)
    least = (d0 + d1 - float(np.linalg.norm((a1 - a0) - (b1 - b0)))) / 2 - SWEPT_MARGIN
    fx, fy = _face_boxes(ux), _face_boxes(uy)
    if fx is None or fy is None:
        return least
    (lx, hx), (ly, hy) = fx, fy
    lx, hx = lx + np.minimum(a0, a1), hx + np.maximum(a0, a1)
    ly, hy = ly + np.minimum(b0, b1), hy + np.maximum(b0, b1)
    best = least_box_gap(lx, hx, ly, hy)  # the faces of each near the other's whole swept box first
    return max(least, best - SWEPT_MARGIN)  # past `clear` (and `_EPS`, which a reading under rounds to 0) by the margin


def _between(node: Built, decl: RigidSweep, bands: "_Bands | None", t: float) -> tuple:
    """`(label, moves)` of a continuous sweep at `t` (`decl.between`, `_step_moves`), kept on `bands` (W3 speed pass:
    every pair's probe and a cable's motion read the same t; a function of t alone). The moves are never changed by
    a reader (`_followed` copies them)."""
    memo = None if bands is None or fresh() else bands.__dict__.setdefault("_between", {})
    key = (decl.between, t)
    hit = None if memo is None else memo.get(key)
    if hit is None:
        label, motions = decl.between(t)
        hit = (label, _step_moves(node, decl, motions))
        if memo is not None:
            memo[key] = hit
    return hit


MOTION_SAFETY = 1.5  # a cable's measured motion (`_cable_moved`) is taken this many times over: its points between
# the poses read, and inside a cell, may move a little past what the poses read show
POINT_SPACING = 2.0  # mm: a span's centre line is read at points this far apart at most (`_cable_points`)
SPAN_POINTS = 33  # a span's points read for its motion between two poses (`_cable_points(..., "motion")`)


def _piece_at(piece, f):
    """The points of a cable piece's centre line at the fractions `f` of it, (len(f), 3)."""
    from aicad.cables.path import PathLine

    f = np.asarray(f, dtype=float)[:, None]
    if isinstance(piece, PathLine):
        return np.asarray(piece.start) + f * (np.asarray(piece.end) - np.asarray(piece.start))
    centre, start, t = (np.asarray(v, dtype=float) for v in (piece.centre, piece.start, piece.tangent))
    side = (centre - start) / piece.radius
    a = f * piece.angle
    return centre - piece.radius * np.cos(a) * side + piece.radius * np.sin(a) * t


def _piece_points(piece, n: int):
    """`n` points along a cable piece's centre line at even fractions of it, (n, 3)."""
    return _piece_at(piece, np.linspace(0.0, 1.0, n))


def _span_points(free, n: int):
    """`n` points along a free span's centre line (its pieces as solved; its chord when it can't turn) at even
    fractions of its whole length, (n, 3): the same fractions at any pose, so a point is matched across a change of
    its pieces (an arc straightening away under the drawing floor)."""
    pieces = [p for p in free.pieces if p.length > 0]
    if not pieces:
        return np.repeat(np.asarray(free.way_a.point, dtype=float)[None], n, axis=0)
    lengths = np.array([p.length for p in pieces])
    ends = np.cumsum(lengths)
    at = np.linspace(0.0, ends[-1], n)
    which = np.minimum(np.searchsorted(ends, at, side="left"), len(pieces) - 1)
    out = np.empty((n, 3))
    for i, p in enumerate(pieces):
        sel = which == i
        if sel.any():
            out[sel] = _piece_at(p, np.clip((at[sel] - (ends[i] - lengths[i])) / lengths[i], 0.0, 1.0))
    return out


def _cable_points(solved, counts=None, shift=(0.0, 0.0, 0.0)):
    """`(spans, counts, points)` of a solved cable's free spans: their indices, how many points each is read at
    (`counts`; None: at most `POINT_SPACING` apart; "motion": `SPAN_POINTS`, the same at any pose), and those points
    (`_span_points`), moved by `shift`."""
    frees = solved.free
    if counts == "motion":
        counts = tuple(SPAN_POINTS for _ in frees)
    elif counts is None:
        counts = tuple(max(3, min(256, math.ceil(f.length / POINT_SPACING) + 1)) for f in frees)
    move = np.asarray(shift, dtype=float)
    return tuple(f.index for f in frees), counts, [_span_points(f, n) + move for f, n in zip(frees, counts)]


def _placed_points(bands: "_Bands", name: str, moves: dict, key, counts=None):
    """`_cable_points` of the cable `name` re-solved at `moves` (`key` names the pose), where they put it. Kept on
    `bands` by name, key, counts and the moves themselves (W3 speed pass: each pair of the cable reads them at the
    same moves; a key is one pose's, as `_Bands.solved` keeps its solve, and the shift from a solve kept is fixed once
    that solve is)."""
    if fresh():
        return _cable_points(bands.solved(name, moves, key), counts, bands.shift(name, moves))
    memo = bands.__dict__.setdefault("_points", {})
    k = (name, key, counts, id(moves))
    hit = memo.get(k)
    if hit is None or hit[0] is not moves:
        hit = memo[k] = (moves, _cable_points(bands.solved(name, moves, key), counts, bands.shift(name, moves)))
    return hit[1]


def _cable_moved(a, b) -> list:
    """Each point's displacement between two readings of one cable (`_cable_points`, read at the same counts), per
    span. Its spans are the same at every pose (a span that can't turn is its chord, its points matched by their
    fractions of it), so a change of a span's shape reads as its points' jump: large, never no bound."""
    if a[0] != b[0] or a[1] != b[1]:
        raise ValueError(  # builtin-ok: never in a model: the kernel's own readings, matched
            f"two readings of a cable at different spans or counts: {a[:2]} and {b[:2]}")
    return [np.linalg.norm(q - p, axis=1) for p, q in zip(a[2], b[2])]


def _span_moved(a, b, left=frozenset()) -> list:
    """`_cable_moved` of the spans not in `left` (their indices: the spans a pair leaves out)."""
    return [m for s, m in zip(a[0], _cable_moved(a, b)) if s not in left]


def _cable_motion(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """`motion(t0, t1)` for `_refine` when `x` or `y` is a re-solved cable (soundness 2, Task 3 review
    I1): the farthest any point of its centre line moves between t0 and t1 (`_cable_points`, "motion"), solved as the
    probe solves it, times `MOTION_SAFETY`; None for a pair with no cable. Measured, as a 3D span's half turn swings
    its arc's plane faster than any bound by its ends (a 178deg arc read 2.9 times its swing's (r + 2R)·Δφ), and a
    span that can't turn at one of them jumps to its chord (its points' jump, read: large, so the bisection goes on
    while the pair is near). Only the spans the pair reads (`_pair_units`: not those clear reads
    against the other), whose motion alone moves the distance measured."""
    names = [(k, o.part) for k, o in ((rel(node, x.part), y), (rel(node, y.part), x))
             if k in bands.belts and _is_cable(bands.belts[k])]
    if not names:
        return None
    follows = {rel(node, p) for f in decl.followers for p in f.moving}
    lifted = rel(node, x.part) in follows or rel(node, y.part) in follows
    read: dict = {}

    def points(t: float) -> list:
        if t not in read:
            moves = _between(node, decl, bands, t)[1]
            if lifted:
                moves = _followed(node, decl, moves, units, None, 0)
            read[t] = [(_placed_points(bands, n, moves, ("t", t), "motion"), bands.cleared(n, o, moves, ("t", t)))
                       for n, o in names]
        return read[t]

    def motion(t0: float, t1: float) -> float:
        most = 0.0
        for (a, left), (b, _) in zip(points(t0), points(t1)):
            most = max([most, *(float(m.max()) for m in _span_moved(a, b, left) if len(m))])
        return MOTION_SAFETY * most

    return motion


def _first_touch(decl: RigidSweep, probe, t0: float, t1: float, sample: Sample | None) -> Sample | None:
    """Bisect from `t0` (apart) to `t1` (touching, `sample` or None for a step's own) down to `REFINE` of stroke:
    the touch nearest `t0`, so a failure names where the parts first meet (D1 fix round 1), else `sample`."""
    while (t1 - t0) * decl.stroke > REFINE:
        tm = (t0 + t1) / 2
        hit = probe(tm)[1]
        if hit is None:
            t0 = tm
        else:
            t1, sample = tm, hit
    return sample


def _refine(decl: RigidSweep, probe, values: list, touching: list, translates: bool,
            both: bool = False, motion=None, apart=None, swept=None,
            scale: float | None = None) -> tuple[int, Sample] | None:
    """A continuous sweep's pair between its steps (D1): its first touch along the stroke, found after step k,
    as `(k, sample)`, else None. Between two steps it is apart at, where their distances (or their boxes' gaps,
    lower bounds) sum to no more than the stroke moved between them, it may meet there: bisect (`translates`
    only: the 1-Lipschitz bound of a translation; `both`, each unit moving, doubles it) until proved apart or
    touching, down to `REFINE` of stroke. Before a step it touches at, bisect from the step before
    (`_first_touch`). A touch found is moved back to where the parts first meet. `motion(t0, t1)` (W1 review
    a re-solved cable, `_cable_motion`): how far its points move, measured, which the bound takes in place of
    its share when larger (a span changing shape, an arc to its chord, reads as its points' jump: large, so bisected
    while the pair is near). `apart(t0, t1)` (a rolled body's pair: `_rolled_bound`): the least the
    pair's distance can be over [t0, t1], or None: past `clear`, that interval is proved apart without bisecting it."""
    clear = decl.clear.value
    scale = decl.stroke * (2.0 if both else 1.0) if scale is None else scale  # `scale`: the pair's (`_pair_scale`)

    def walk(t0: float, d0: float, t1: float, d1: float):
        if (t1 - t0) * decl.stroke <= REFINE:
            return None
        bound = (t1 - t0) * scale
        if motion is not None:
            bound = max(bound, (t1 - t0) * decl.stroke + motion(t0, t1))
        if d0 + d1 > bound + 2 * clear:
            return None
        if apart is not None:
            least = apart(t0, t1)
            if least is not None and least > clear:
                return None
        if swept is not None:  # B1: a straight sweep's rigid pair, by its own motion and its faces' swept boxes
            least = swept(t0, t1, d0, d1)
            if least is not None and least > clear:
                return None
        tm = (t0 + t1) / 2
        dm, hit = probe(tm)
        if hit is not None:
            return t0, tm, hit
        if dm <= clear:
            return None  # a touch the slack parts: not a clash, and no bound through it
        return walk(t0, d0, tm, dm) or walk(tm, dm, t1, d1)

    for k in range(len(decl.ts) - 1):
        if touching[k]:
            return None  # the step reports itself (a touch before it was looked for at the interval before)
        if values[k] <= clear:
            continue  # touching within the slack: not a clash
        if touching[k + 1]:
            first = _first_touch(decl, probe, decl.ts[k], decl.ts[k + 1], None)
            return None if first is None else (k, first)
        if translates and values[k + 1] > clear:
            found = walk(decl.ts[k], values[k], decl.ts[k + 1], values[k + 1])
            if found is not None:
                return k, _first_touch(decl, probe, *found)
    return None


def _bodies(*parts) -> list:
    """The rolled bodies' re-solvers among `parts` (`aicad.flexible`), each once, in order."""
    out = []
    for part in parts:
        body = flexible.body(part) if flexible.rolled(part) else None
        if body is not None and not any(body is b for b in out):
            out.append(body)
    return out


def _rolled_bound(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """`apart(t0, t1)` for `_refine` of a rolled body's pair, its re-solver's (`FlexibleBody.apart`: a drag
    chain's brackets' boxes), else None."""
    for body in _bodies(x.part, y.part):
        found = body.apart(node, decl, bands, x, y, units)
        if found is not None:
            return found
    return None


def _corners(box) -> list:
    lo, hi = box.CornerMin(), box.CornerMax()
    return [(x, y, z) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y()) for z in (lo.Z(), hi.Z())]


def _planar_stroke(node: Built, decl: RigidSweep, units: dict) -> tuple[float, dict]:
    """A linkage sweep's bisection bound (the folding chair): for each link, its fastest turn w (rad per unit t)
    times the farthest corner of its units' boxes from the plane's axis, plus s, the fastest its frame moves
    (`mech.Linkage.rates`, which counts the turn's sweep of the frame's own origin); the largest of them, and each
    unit's own (`_unit_rates`: w times its own box's reach, plus s; a held unit's entry, w = s = 0, is 0)."""
    o, n = _planar_frame(node, decl)

    def out(c) -> float:
        rel_ = tuple(a - b for a, b in zip(c, o))
        along = sum(a * b for a, b in zip(rel_, n))
        return math.sqrt(max(sum(a * a for a in rel_) - along * along, 0.0))

    stroke, rates = 0.0, {}
    for parts, w, s, *before in decl.planar[3]:
        for part, moved in zip(parts, before[0] if before else (None,) * len(parts)):
            if w == 0.0 and s == 0.0:
                _unit_rates(node, decl, part, 0.0, rates)
                continue
            box = _unit(units, _unit_of(node, part, decl)).box_at(_before(node, moved))
            rate = w * max(out(c) for c in _corners(box)) + s
            stroke = max(stroke, rate)
            _unit_rates(node, decl, part, rate, rates)
    entries = [(parts, w, s) for parts, w, s, *_ in decl.planar[3] if w or s]
    for owner, point, reach in _cable_stops(node, decl):  # a re-solved cable's arcs, as a swing's
        stroke = max(stroke, max((w * (out(point) + reach) + s for _, w, s in _carrying(node, entries, owner)),
                                 default=0.0))
    return stroke, rates


def _turning_stroke(node: Built, decl: RigidSweep, units: dict) -> tuple[float, dict]:
    """A tied family's line's bisection bound (one motion state, W2 spec §2.3, `RigidSweep.turning`): each body's
    units turn at most w about their body's own axis and the axis point moves at most s, so a unit's points move at
    most w times its box's farthest corner from that axis plus s (its box where `before` puts it: a nested unit's
    fixed motion inside the line, as `_planar_stroke` reads it); the largest of them, and each unit's own
    (`_unit_rates`; a held unit's entry, w = s = 0, is 0)."""
    stroke, rates, entries = 0.0, {}, []
    for parts, axis, w, s, before in decl.turning:
        if w == 0.0 and s == 0.0:
            for part in parts:
                _unit_rates(node, decl, part, 0.0, rates)
            continue
        o = n = None
        if w:
            if isinstance(axis, tuple):  # (origin, normal, frame): a plane's axis
                o, n = _axis_frame(node, *axis)
            else:  # a port: a swing's axis
                frame = port_frame(node, axis)
                o, n = frame.origin, frame.n
        entries.append((parts, (abs(w), o, n), s))
        for part, moved in zip(parts, before if before else (None,) * len(parts)):
            rate = s
            if w:
                box = _unit(units, _unit_of(node, part, decl)).box_at(_before(node, moved))
                rate += abs(w) * max(_off_axis(c, o, n) for c in _corners(box))
            stroke = max(stroke, rate)
            _unit_rates(node, decl, part, rate, rates)
    for owner, point, reach in _cable_stops(node, decl):  # a re-solved cable's arcs, as a swing's
        stroke = max(stroke, max(((w * (_off_axis(point, o, n) + reach) if w else 0.0) + s
                                  for _, (w, o, n), s in _carrying(node, entries, owner)), default=0.0))
    return stroke, rates


def _cable_stops(node: Built, decl: RigidSweep) -> list:
    """`[(owner, point, 2R)]`: each stop of each re-solved cable of `decl` that its steps move (its way at a step
    differs from its way at the first), the part holding it, its point at the first step and twice the cable's largest
    span radius: the arc at a moved end turns with it, its centre at most R further out and its points 2R
    (a swing's, `_swing_stroke`; a tied line's and a linkage's, `_turning_stroke` and `_planar_stroke`)."""
    from aicad.cables.kernel.solve import cable_plan, stop_way

    cables = [b for b in decl.belts if _is_cable(b)]
    if not cables:
        return []
    poses = [_step_moves(node, decl, motions) for _, motions in decl.steps]
    out = []
    for cable in cables:
        reach = 2 * max((r for r, _ in cable_plan(node, cable).radii), default=0.0)
        for port in cable.stops:
            first, *rest = (stop_way(node, port, moves) for moves in poses)
            if any(math.dist(first.point, w.point) > 1e-9 or math.dist(first.direction, w.direction) > 1e-12
                   for w in rest):
                out.append((port_origin(port).owner, first.point, reach))
    return out


def _carrying(node: Built, entries: list, owner) -> list:
    """The entries (`(units, ...)`) of a planar or turning bound whose units hold `owner` (a moved cable stop's part:
    the unit itself or a part inside it); every entry when none does (a stop some other motion carries: the most any
    of them moves bounds it)."""
    key = rel(node, owner)
    mine = [e for e in entries if any(key == k or key.startswith(k + ".") for k in (rel(node, u) for u in e[0]))]
    return mine or entries


def _off_axis(c, o, n) -> float:
    """Point `c`'s distance from the axis through `o` along unit `n`."""
    rel_ = tuple(a - b for a, b in zip(c, o))
    along = sum(a * b for a, b in zip(rel_, n))
    return math.sqrt(max(sum(a * a for a in rel_) - along * along, 0.0))


def _unit_rates(node: Built, decl: RigidSweep, part, rate: float, rates: dict) -> None:
    """Record `rate` (mm per unit t, the most any point of `part` moves) for each unit `_pairs` makes of it, by path
    as `moving` keys them; a unit given twice keeps its larger."""
    for key in (rel(node, u.part) for u in _units(_unit_of(node, part, decl))):
        rates[key] = max(rates.get(key, 0.0), rate)


def _pair_scale(decl: RigidSweep, rates: dict | None, kx, ky, moving: set, bands) -> float:
    """The bisection's bound for a pair, per unit t (E1 speed (a)): each unit's own rate summed (`_unit_rates`: a
    unit held still along this line, as a mixed sweep's line holds the other coordinates' bodies, rates 0), a unit
    that moves at some step but has no rate taking the sweep's largest, one that moves at none 0 (as `_both_move`
    reads it); neither known, the sweep's largest. With no rates, or a re-solved band in the pair: the sweep's
    largest, doubled when both move (`_both_move`), as before."""
    if rates is None or kx in bands or ky in bands:  # E4: a member's own share (`_Bands.scale`)
        return band_scale(bands, decl, kx, ky, moving, rates)

    rx, ry = (rates[k] if k in rates else (decl.stroke if k in moving else None) for k in (kx, ky))
    return decl.stroke if rx is None and ry is None else (rx or 0.0) + (ry or 0.0)


def _before(node: Built, motion) -> gp_Trsf | None:
    """A nested sweep's unit's fixed motion inside the one swept (`RigidSweep.planar`'s and `swing`'s `before`: a
    lamp's upper arm at its pose while the lower one moves), as a transform, or None: its points' speed is the swept
    motion's rate at where that puts them."""
    return None if motion is None else _motion_trsf(node, motion)


def _apart_across(node: Built, decl: RigidSweep, units: dict, x: Built, y: Built) -> bool:
    """Whether a linkage sweep's pair lie side by side along its plane's normal, their boxes' extents along it more
    than the sweep's clearance apart: a planar motion never changes a point's place along the normal, so they never
    meet (the folding chair's links in their layers; never a held body, re-solved at each pose: a member stretched
    across layers tilts (E4), a belt or a cable leaves the layer its holders move it out of)."""
    _, n = _planar_frame(node, decl)

    def span(b: Built) -> tuple:
        values = [sum(a * c for a, c in zip(corner, n)) for corner in _corners(_unit(units, b).box_at(None))]
        return min(values), max(values)

    (a0, a1), (b0, b1) = span(x), span(y)
    return max(b0 - a1, a0 - b1) > decl.clear.value and not (flexible.held(x.part) or flexible.held(y.part))


def _swing_stroke(node: Built, decl: RigidSweep, units: dict) -> tuple[float, dict]:
    """A swing's bisection bound (G2b): the farthest corner of its moving parts' boxes from its axis, times its turn
    in radians. A cable re-solved at its steps (soundness review 2): the arc at an end the swing moves turns
    with it, its centre at most R further out and its points 2R (its spans' largest radius), so each such end's
    distance from the axis plus 2R reaches too (`_cable_stops`); its line lies between its arcs. With it, each unit's own
    rate (`_unit_rates`: its own box's reach times the turn; a mixed line's held units, the tuple's fifth, 0)."""
    about, span, moving, *extra = decl.swing
    before = (extra or [None])[0]
    frame = port_frame(node, about)
    o, n = frame.origin, frame.n

    def out(c) -> float:
        rel_ = tuple(a - b for a, b in zip(c, o))
        along = sum(a * b for a, b in zip(rel_, n))
        return math.sqrt(max(sum(a * a for a in rel_) - along * along, 0.0))

    reach, rates = 0.0, {}
    for part, moved in zip(moving, before if before else (None,) * len(moving)):
        box = _unit(units, _unit_of(node, part, decl)).box_at(_before(node, moved))
        mine = max(out(c) for c in _corners(box))
        reach = max(reach, mine)
        _unit_rates(node, decl, part, mine * math.radians(span), rates)
    for part in (extra[1] if len(extra) > 1 else ()):  # a mixed sweep's line: units held still along it
        _unit_rates(node, decl, part, 0.0, rates)
    for _, point, arcs in _cable_stops(node, decl):
        reach = max(reach, out(point) + arcs)
    return reach * math.radians(span), rates


FOLLOW_TOL = 0.01  # mm: a follower's position is bisected to this


def follower_up(node: Built, f) -> tuple[tuple, float]:
    """`(rise, stop)`: the direction a follower rises (whichever of ±`along` points up in the built root, gravity
    its -z; G2b Task 9 fix round 1) and its stop as a position along it; a line square to gravity is `bad-gear`."""
    from aicad.kits.mech.spec import GearError

    up = _motion_trsf(node, Shift(tuple(f.vector), frame=f.part.owner)).TranslationPart().Z()
    if abs(up) < 1e-9:
        raise GearError(f"Follower along {f.along!r} lies square to gravity (the built root's -z), so "
                        f"{f.part.path} would never fall back onto {f.rides_on.path}: along is the line it rises "
                        f"and falls on, up or down in the built root", source=f.source)
    sign = 1.0 if up > 0 else -1.0
    return tuple(sign * c for c in f.vector), sign * f.stop


def _followed(node: Built, decl: RigidSweep, moves: dict, units: dict, travels: dict | None, k: int,
              tol: float = FOLLOW_TOL) -> dict:
    """`moves` with each follower (G2b) at its lowest position at or above its stop at which it clears what it rides
    on (moved by `moves`), found by bisection to `tol` (statics asks finer); its carried parts with it. Lowest is
    against gravity, the built root's -z (fix round 1): it rises along whichever of ±`along` points up there, and a
    line square to gravity is refused (`bad-gear`). `travels[name][k]` gets the position, up from where it is built."""
    out = moves.copied() if isinstance(moves, _Moves) else dict(moves)
    for f in decl.followers:
        unit = _unit(units, _unit_of(node, f.part, decl))
        base = _unit_of(node, f.rides_on, decl)
        ub, tb = _unit(units, base), moves.get(rel(node, base.part))
        rise, stop = follower_up(node, f)

        def lift(s: float):
            return _motion_trsf(node, Shift(tuple(s * c for c in rise), frame=f.part.owner))

        def clear(s: float) -> bool:
            return unit.distance(ub, lift(s), tb)[0] > decl.clear.value

        lo = stop
        if not clear(lo):
            hi = lo + 1.0
            while not clear(hi):
                hi = lo + 2 * (hi - lo)
                if hi - lo > 1000:
                    raise ModelError(f"{f.part.path} does not clear {f.rides_on.path} within 1m along its direction: "
                                     f"check Follower(along=)", path=node.part.path, code="bad-check-args",
                                     source=decl.source)
            while hi - lo > tol:
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if clear(mid) else (mid, hi)
            position = hi
        else:
            position = lo
        move = lift(position)
        for p in f.moving:
            out[rel(node, p)] = move
        if travels is not None:
            travels.setdefault(f.part.path, {})[k] = position
    return out


def sweep_samples(node: Built, decl: RigidSweep, skipped: list | None = None, *, prune: bool = False,
                  between: list | None = None, bands: "_Bands | None" = None,
                  travels: dict | None = None, rested: list | None = None, across: list | None = None,
                  meshed: list | None = None, first_failure: bool = False) -> list[Sample]:
    """Every pair's smallest distance at every step of `decl`, step by
    step: the evaluated solids moved rigidly (`TopoDS_Shape.Moved`), never
    rebuilt, each distance between only the faces near the other unit
    (`_Unit.distance`): every sample, each its real distance. With `prune`
    (the check's pass or fail, `_rigid_sweep`, only), a pair with no
    `engaged` bound is not measured at a step where its boxes, each moved by
    its unit's motion, are more than `SWEEP_MARGIN` apart (it cannot touch
    there: G2a final fixes P6, the after-probe's 24-pair stroke that ran out
    of time), and a pair skipped so at every step has its `(a, b)` paths in
    `skipped`. A linkage's pair proved apart along its plane's normal (`_apart_across`) has its paths in `across`
    when given, else in `skipped`.

    A continuous sweep (D1: `decl.between`, a stroke) also refines each pair
    with no `engaged` bound (`_refine`): between its steps when its units
    only translate, and back from a step it touches at to where it first
    touches; that touch is put after the step before it, so the samples run
    in stroke order. With `prune`, a translating pair is left unrefined only
    when every step's box gap is past `SWEEP_MARGIN` and every two
    neighbouring gaps sum past the stroke moved between them (+
    2·`SWEEP_MARGIN`); a pair refined that no step measured has its paths in
    `between` (when given), not `skipped`.

    A rolled body's pair that its re-solver proves clear once over the whole sweep (`FlexibleBody.rests`:
    a drag chain on its tray, or with one of its mounts, which rest a hair apart throughout, which no bisection can
    prove apart) is left out of the steps, its paths in `rested` (when given); one it cannot is swept step by step,
    to name where.

    With `first_failure` (the check's pass or fail, `_sweep_with_bands`, which names only its first failure), the
    steps stop at the first that fails (`_fails`): a clash at the build pose costs one step, not the whole sweep
    (#62). The sweep is then read over the steps up to it alone (its refine too), so the failure it names is the one
    the whole sweep would name first."""
    if not decl.steps or not decl.pairs:
        raise ModelError(f"{decl.label} has no {'steps' if not decl.steps else 'pairs'} to sweep: a check that "
                         f"measures nothing proves nothing", path=node.part.path, code="bad-check-args",
                         source=decl.source)
    groups = [(_unit_of(node, a, decl), _unit_of(node, b, decl)) for a, b in decl.pairs]
    units: dict[int, _Unit] = {}
    bands = _Bands(node, decl) if bands is None else bands  # belts re-solved at every step and probe
    axis = _node_axis(node)
    rates = None  # E1 speed (a): each unit's own rate, by path (`_pair_scale`)
    if decl.swing is not None:  # G2b: a swing's points move at most its reach x its turn
        stroke, rates = _swing_stroke(node, decl, units)
        decl = dataclasses.replace(decl, stroke=stroke)
    if decl.planar is not None:  # the folding chair: each link's points move at most w x reach + s
        stroke, rates = _planar_stroke(node, decl, units)
        decl = dataclasses.replace(decl, stroke=stroke)
    if decl.turning is not None:  # W2: a tied family, each body about its own axis, w x reach + s
        stroke, rates = _turning_stroke(node, decl, units)
        decl = dataclasses.replace(decl, stroke=stroke)
    stepped = None if fresh() else getattr(bands, "stepped", None)
    steps = list(stepped[1]) if stepped is not None and stepped[0] is decl.steps else \
        [(label, _step_moves(node, decl, motions)) for label, motions in decl.steps]
    if decl.followers:  # G2b: each follower solved at each step on what it rides on
        steps = [(label, _followed(node, decl, moves, units, travels, k)) for k, (label, moves) in enumerate(steps)]
    per_step: list[list[Sample]] = [[] for _ in steps]
    continuous = decl.between is not None and decl.stroke > 0 and len(decl.ts) == len(steps)
    turning = {rel(node, unit) for _, motions in decl.steps for unit, motion in motions if _turns(motion)}
    turning |= {rel(node, p) for f in decl.followers for p in f.moving}  # G2b: a follower is checked at its steps only
    moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}
    values: dict = {}  # (id(x), id(y)) -> each step's distance, or its boxes' gap where it was not measured
    touching: dict = {}  # (id(x), id(y)) -> each step: a touch the slack does not part (a clash)
    whole = set()  # pairs proved apart throughout by their boxes alone
    gaps = {}  # (id(x), id(y)) -> each step's distance between the pair's moved boxes (a pair with no bound)
    resting = set()  # a rolled body's pair proved clear at once (a chain and its tray, or a mount)
    readings: dict = {}  # each pair's exact readings by the pose of the one seen from the other (`_reading`)
    for a, b in groups:
        for x, y in _pairs(a, b):
            on = _rests(node, decl, bands, x, y, steps, units)
            if on is not None:
                resting.add((id(x), id(y)))
                if rested is not None:
                    rested.append(on)
    if decl.planar is not None and decl.planar[4:] != (False,):  # the folding chair: a pair side by side along
        # the normal never meets (unless a nested sweep moves a unit off its layer: `planar`'s fifth, False)
        for a, b in groups:
            for x, y in _pairs(a, b):
                if (id(x), id(y)) not in resting and _apart_across(node, decl, units, x, y):
                    resting.add((id(x), id(y)))
                    proved = across if across is not None else skipped
                    if proved is not None:
                        proved.append((x.part.path, y.part.path))
    for i, (a, b) in enumerate(groups):
        if not prune or (i < len(decl.engaged) and decl.engaged[i] is not None):
            continue  # a meshing pair is measured at every step: its distance may be too far (apart)
        for x, y in _pairs(a, b):
            if (id(x), id(y)) in resting:
                continue
            gap = []
            for k, (_, moves) in enumerate(steps):
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("step", k))
                gap.append(_box_gap(ux, uy, tx, ty))
            gaps[(id(x), id(y))] = gap
            if min(gap) <= SWEEP_MARGIN:
                continue
            if continuous and _refines(node, x, y, turning):
                scale = _pair_scale(decl, rates, rel(node, x.part), rel(node, y.part), moving, bands)
                names = [(n, o.part) for n, o in ((rel(node, x.part), y), (rel(node, y.part), x))
                         if n in bands.belts and _is_cable(bands.belts[n])]
                read = [[(_placed_points(bands, n, moves, ("step", k), "motion"),
                          bands.cleared(n, o, moves, ("step", k))) for n, o in names]
                        for k, (_, moves) in enumerate(steps)]

                def bound(k: int) -> float:  # a cable's measured motion, when it outruns its share
                    dt = decl.ts[k + 1] - decl.ts[k]  # the spans the pair reads
                    moved = [_span_moved(a, b, left) for (a, left), (b, _) in zip(read[k], read[k + 1])]
                    most = max((float(v.max()) for m in moved for v in m if len(v)), default=0.0)
                    return max(dt * scale, dt * decl.stroke + MOTION_SAFETY * most)

                if any(gap[k] + gap[k + 1] <= bound(k) + 2 * SWEEP_MARGIN for k in range(len(gap) - 1)):
                    if between is not None:  # never measured at a step: it may meet between two, refined below
                        between.append((x.part.path, y.part.path))
                    continue
            whole.add((id(x), id(y)))
            if skipped is not None:
                skipped.append((x.part.path, y.part.path))
    for k, (label, moves) in enumerate(steps):
        for i, (a, b) in enumerate(groups):
            along = decl.slack_along[i] if i < len(decl.slack_along) else None
            bound = decl.engaged[i] if i < len(decl.engaged) else None
            limit = None if bound is None else bound.value
            for x, y in _pairs(a, b):
                if (id(x), id(y)) in resting:
                    continue
                gap = gaps.get((id(x), id(y)))
                if gap is not None and gap[k] > SWEEP_MARGIN:
                    values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = gap[k]  # a lower bound
                    continue  # its boxes this far apart: it cannot touch at this step
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("step", k))

                def read(k=k, label=label, x=x, y=y, ux=ux, uy=uy, tx=tx, ty=ty, along=along, limit=limit) -> Sample:
                    held: list = []
                    value, pairs = _reading(readings, ux, uy, tx, ty, axis, held)
                    value = 0.0 if value <= _EPS else value
                    slack = value <= decl.clear.value and _parted_by_slack(ux, uy, tx, ty, decl.slack.value,
                                                                           decl.clear.value, axis, along)
                    # only a touch the classifier made (OCCT-045's path) is read again: one the faces' distance
                    # found stands, as the divided faces measure it more finely than the whole solids would
                    recheck = (functools.cache(functools.partial(_second_reading, ux, uy, tx, ty, decl.clear.value))
                               if held and value <= decl.clear.value and not slack else None)
                    values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = value
                    touching.setdefault((id(x), id(y)), [False] * len(steps))[k] = (
                        value <= decl.clear.value and not slack)
                    return Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), slack, limit, recheck)

                far = functools.partial(_far, readings, ux, uy, tx, ty, bands is not None and bool(
                    {rel(node, x.part), rel(node, y.part)} & set(bands.belts)), decl.clear.value)
                if gap is not None and (bound := far()) is not None:
                    # its triangles this far apart: it cannot touch at this step. A lower bound, as its boxes' is;
                    # OCCT is asked only if it may be the sweep's closest reading (`_settle`)
                    values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = bound
                    per_step[k].append(_Later(bound, x.part.path, y.part.path, functools.partial(far, True), read))
                    continue
                per_step[k].append(read())
        if first_failure and k < len(steps) - 1 and fails(decl, groups, per_step[k], values, touching, k):
            n = k + 1  # stopped here: the sweep read over its steps up to this one
            steps, per_step = steps[:n], per_step[:n]
            for got in (values, touching, gaps):
                for key in got:
                    got[key] = got[key][:n]
            if continuous:
                decl = dataclasses.replace(decl, ts=decl.ts[:n])
            break
    bearing(decl, groups, steps, per_step, values, touching, full=len(steps) == len(decl.steps))
    _settle(node, per_step, decl.clear.value, meshed)
    later: dict[int, list[Sample]] = {}  # step k -> the touches found between it and step k + 1
    if continuous:
        for i, (a, b) in enumerate(groups):
            if i < len(decl.engaged) and decl.engaged[i] is not None:
                continue  # a meshing pair keeps its sampled steps (G2a)
            for x, y in _pairs(a, b):
                key = (id(x), id(y))
                if key in whole or key not in values:
                    continue
                scale = refine_scale(node, decl, bands, x, y, steps, lambda: _pair_scale(
                    decl, rates, rel(node, x.part), rel(node, y.part), moving, bands), lambda m: _before(node, m))
                probe = _probe(node, decl, None if rel(node, x.part) in bands else _unit(units, x),
                               None if rel(node, y.part) in bands else _unit(units, y), x, y, axis, bands, units,
                               scale if rates is not None and decl.planar is not None else None, readings)
                found = _refine(decl, probe, values[key], touching.get(key, [False] * len(steps)),
                                _refines(node, x, y, turning), _both_move(node, x, y, moving, bands),
                                _cable_motion(node, decl, bands, x, y, units), _rolled_bound(node, decl, bands, x, y,
                                                                                              units),
                                getattr(probe, "swept", None), scale)
                if found is not None:
                    later.setdefault(found[0], []).append(found[1])
    return [s for k in range(len(steps)) for s in (*per_step[k], *later.get(k, ()))]


def _rests(node: Built, decl: RigidSweep, bands: _Bands, x: Built, y: Built, steps: list,
           units: dict) -> tuple[str, str] | None:
    """`(body path, other path)` when a rolled body's re-solver proves the pair clear once over the whole sweep
    (`FlexibleBody.rests`: a drag chain and its tray, or one of its mounts), else None (swept step by
    step)."""
    for body in _bodies(x.part, y.part):
        found = body.rests(node, decl, bands, x, y, steps, units)
        if found is not None:
            return found
    return None


def _built_at(node: Built, path: str) -> Built | None:
    """The unit below `node` at the full `path` (a sample's names), else None."""
    return next((b for b in _walk(node) if b.part.path == path), None)


def _rest_words(node: Built, a: str, b: str) -> str:
    """How a pass names a rolled body's pair proved clear at once (`rested`), its re-solver's words."""
    return "".join(body.rest_words(node, a, b) for body in _bodies(_by_path(node, a)))


def _resting(node: Built, a: str, b: str):
    """A sample's pair (`a`, `b`: full paths) that rests on purpose (`kernel.flexible_body.Resting`: a drag chain on its
    tray), else None."""
    for body in _bodies(_by_path(node, a), _by_path(node, b)):
        found = body.resting(node, a, b)
        if found is not None:
            return found
    return None


def _rolled_hint(node: Built, decl: RigidSweep, bad) -> str:
    """What a stroke's failure of a rolled body's pair adds (its re-solver's `hint`), else ""."""
    for body in _bodies(_by_path(node, bad.a), _by_path(node, bad.b)):
        found = body.hint(node, decl, bad)
        if found:
            return found
    return ""


_RESOLVED = object()  # `_rigid_of`: a band the sweep re-solves, which moves rigidly with nothing


def _rigid_of(bands: _Bands, moves: dict, key: str):
    """The rigid transform a step's `moves` give the unit at `key` (None: where it is built), for `_same_rigid`; but
    `_RESOLVED` for a band the sweep re-solves (a cable or belt in `bands.belts`), whose None in `moves` says it has
    no transform, not that it stays where it is built (the fix 5-6 re-review's I1: a cable touching a
    still bracket's box was read as moving with it, proved once as built and never swept)."""
    return _RESOLVED if key in bands.belts else moves.get(key)


def _same_rigid(a, b) -> bool:
    """Whether two rigid transforms (None: as built) move alike, within 1e-9 (review of: a chain and its
    tray carried by one slide, or held where built by a box's other slide's identity `Shift(0)`, keep their distance,
    so the chain's sweep measured against its tray as built holds). A re-solved band (`_rigid_of`'s `_RESOLVED`)
    moves alike with nothing, a still bracket included."""
    if a is _RESOLVED or b is _RESOLVED:
        return False
    a, b = a or gp_Trsf(), b or gp_Trsf()
    return all(abs(a.Value(i, j) - b.Value(i, j)) <= 1e-9 for i in (1, 2, 3) for j in (1, 2, 3, 4))


def _both_move(node: Built, x: Built, y: Built, moving: set, bands: _Bands) -> bool:
    """Whether the refinement's bound doubles for the pair: both units move, or one is a re-solved belt's band
    (G2b: its points move no faster than its fastest end or wrap, and the other may move too). By path (A1)."""
    kx, ky = rel(node, x.part), rel(node, y.part)
    return (kx in moving and ky in moving) or kx in bands or ky in bands


def _refines(node: Built, x: Built, y: Built, turning: set) -> bool:
    """Whether the continuous refinement may bisect the pair: neither unit turns at any step."""
    return rel(node, x.part) not in turning and rel(node, y.part) not in turning


def _second_reading(ux: _Unit, uy: _Unit, tx: gp_Trsf | None, ty: gp_Trsf | None, clear: float) -> float | None:
    """A second, independent reading of a pair the sweep read as touching only because its classifier put a
    vertex inside the other (`_Unit.distance`'s `held`; G2a final fixes P3, OCCT-045): the
    whole moved solids' distance by a fresh, single-threaded `BRepExtrema_DistShapeShape` (not the sweep's faces
    near each other, nor its point classifier), and where one's box holds the other's (one may lie inside the
    other, which a distance between faces does not see) their `Common`'s volume. None when OCCT cannot say (the
    first reading then stands)."""
    sx, sy = (u.shape if t is None else u.shape.Moved(TopLoc_Location(t)) for u, t in ((ux, tx), (uy, ty)))
    try:
        dist = BRepExtrema_DistShapeShape(sx, sy)
        if not dist.IsDone():
            return None
        value = dist.Value()
        if value <= clear:
            return value
        bx, by = ux.box_at(tx), uy.box_at(ty)
        if any(not outer.IsOut(inner.CornerMin()) and not outer.IsOut(inner.CornerMax())
               for outer, inner in ((bx, by), (by, bx))):
            common = nd_common(sx, sy)
            if not common.IsDone():
                return None
            if volume(common.Shape()) > _EPS:
                return 0.0
        return value
    except Exception:  # builtin-ok: OCCT could not say; the first reading stands
        return None


def _leaf_keys(node: Built, part, decl: Declaration) -> list[str]:
    """The keys (`rel`) that `part`, moved by a motion or named in `without=`, stands for among `node`'s units
    (`kernel.units.units`): its own first, then for a sub-assembly each unit below it (A1: D1's `Slide(self.cover)`
    of a cover assembly moves the cover's parts, and `reach(without=[self.cover])` leaves them out)."""
    return list(memoised("leaf_keys", node, part, lambda: tuple(_leaf_keys_of(node, part, decl))))


def _leaf_keys_of(node: Built, part, decl: Declaration) -> list[str]:
    from aicad.kernel.units import units

    key = rel(node, part)
    if getattr(part, "kind", None) != "assembly":
        return [key]
    # (W1 feasibility): its sub-assemblies too, so a port one of them owns moves with it
    found = _unit_of(node, part, decl)
    nested = [rel(node, b.part) for b in _walk(found) if b is not found and b.part.kind == "assembly"]
    return [key, *nested, *(rel(node, b.part) for b in units(found).values())]


def _step_moves(node: Built, decl: RigidSweep, motions) -> dict:
    """One step's motions as world transforms, by path below `node` (A1) (`_motion_trsf`; a carried part's in its
    carrier's frame). A sub-assembly's move is its units' too (`_leaf_keys`), but for a unit with a motion of its
    own, the deepest moved sub-assembly's above it (`combine` folds each ancestor's motion into a
    sub-assembly's own, so the deepest is complete; the first listed dropped a nested head's shift in one list order).
    Every unit moved is resolved below `node`, a carried one as well as its carrier: one that is not
    is refused, never keyed by its full path and left where it is built."""
    moves, inherited, rolls, depth, shifts = {}, {}, {}, {}, {}
    for unit, motion in motions:
        if not isinstance(unit, Part):
            raise EncapsulationError(f"{decl.label} moves {getattr(unit, 'path', unit)}, which is not a part below "
                                     f"{node.part.path}", path=node.part.path, source=decl.source)
        frame = _unit_of(node, unit, decl)
        if isinstance(motion, Spin) and motion.carrier is not None:  # a carried part moves as its carrier
            if not isinstance(motion.carrier, Part):
                raise EncapsulationError(f"{decl.label} moves {unit.path} with "
                                         f"{getattr(motion.carrier, 'path', motion.carrier)}, which is not a part "
                                         f"below {node.part.path}", path=node.part.path, source=decl.source)
            frame = _unit_of(node, motion.carrier, decl)
        trsf = _motion_trsf(node, motion, frame, None if fresh() else shifts)
        key, *below = _leaf_keys(node, unit, decl)
        moves[key] = trsf
        rolled = _rolled(node, motion, frame)
        if rolled is not None:
            rolls[key] = rolled
        level = key.count(".")
        for k in below:
            if level >= depth.get(k, -1):
                inherited[k], depth[k] = trsf, level
    out = _Moves({**inherited, **moves})
    out.rolls = rolls
    return out


class _Moves(dict):
    """A step's moves (`_step_moves`): each unit's world transform by path, and `rolls`: each drag
    chain's `(rigid transform or None, its moving end's travel, a world vector)`, which a sweep re-solves the chain
    at (`_Bands.placed`); its transform here moves it rigidly by its bend's (half) motion, for a reader that moves
    units rigidly."""

    rolls: dict = {}

    def copied(self) -> "_Moves":
        out = _Moves(self)
        out.rolls = dict(self.rolls)
        return out


def _rolled(node: Built, motion, frame) -> tuple | None:
    """`(rigid, travel)` of a motion holding a `Roll` (a drag chain's): the transform of its other
    motions (None: none), and its moving end's travel, twice the Rolls' (world vector); None for any other motion."""
    parts = motion.motions if isinstance(motion, Composed) else (motion,)
    rolls = [m for m in parts if isinstance(m, Roll)]
    if not rolls:
        return None
    travel = [0.0, 0.0, 0.0]
    for m in rolls:
        v = _motion_trsf(node, m, frame).TranslationPart()
        travel = [t + 2 * c for t, c in zip(travel, (v.X(), v.Y(), v.Z()))]
    rest = [m for m in parts if not isinstance(m, Roll)]
    rigid = None
    if rest:
        rigid = _motion_trsf(node, Composed(tuple(rest)) if len(rest) > 1 else rest[0], frame)
    return rigid, tuple(travel)


RIDES_GAP = 1.0  # mm: a still part whose box is this close to a moving part's, both as built, may ride on it


def rides_hint(still: Built, movers, label: str) -> str:
    """After-probe P2: `still`, a part that did not move at `label`, whose box as built lies within
    `RIDES_GAP` of one of `movers`' (the parts that did; the nearest): it may sit on that part, left out of a
    Slide's `carried=` (only those move), so `"; tube does not move at carriage at 0mm; if it rides on carriage,
    list it in carried="`; else `""` (a part apart where both are built is an obstacle, not a passenger)."""
    box = _loose_box(still.shape)
    near = [(box.Distance(_loose_box(m.shape)), m) for m in movers if m is not still and m.solids()]
    near = [(d, m) for d, m in near if d <= RIDES_GAP]
    if not near or not still.solids():
        return ""
    mover = min(near, key=lambda x: x[0])[1]
    name = short_name(still.part)
    return f"; {name} does not move at {label}; if it rides on {short_name(mover.part)}, list it in carried="


def _still_and_mover(node: Built, decl: RigidSweep, bad):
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


def _sweep_rides_hint(node: Built, decl: RigidSweep, bad) -> str:
    """A stroke's failure between a moving part and a still one: `rides_hint` for the still one."""
    pair = _still_and_mover(node, decl, bad)
    return "" if pair is None else rides_hint(pair[0], [pair[1]], bad.label)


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


def _as_built_hint(node: Built, decl: RigidSweep, bad) -> str:
    """G2b (the plotter probe's stuck point 7): a stroke that fails where its parts are built, between a moving part
    and a still one, says that parts touching by design go in `rides=`. A step that moves anything (a part that
    touches only there is an obstacle) says nothing."""
    pair = _still_and_mover(node, decl, bad)
    step = next((motions for label, motions in decl.steps if label == bad.label), None)
    if pair is None or step is None or not all(_still_motion(m) for _, m in step):
        return ""
    return f"; they touch as built: if they touch by design, list {short_name(pair[0].part)} in rides="


def _cable_hint(node: Built, bad, solved_at) -> str:
    """(the after-probe's smaller frictions): a failing pair with a cable says what to do with the
    cable (`kernel.cable_checks.contact_fix`: the span nearest the contact to route with a clip, the stop to move),
    the cable solved at the failing pose (`solved_at(cable)`, else as built: a still cable), else ""."""
    from aicad.cables.kernel.measured import contact_fix
    from aicad.cables.kernel.solve import solve_cable

    units = {b.part.path: b for b in _walk(node)}
    for mine, other in ((bad.a, bad.b), (bad.b, bad.a)):
        unit = units.get(mine)
        if unit is not None and _is_cable(unit.part):
            solved = solved_at(unit.part)
            if solved is None:
                try:
                    solved = solve_cable(node, unit.part)
                except AicadError:
                    solved = None
            return "; " + contact_fix(mine, solved, bad.location, other)
    return ""


def _band_solved(bands: "_Bands", node: Built, label: str):
    """`solved_at` for `_cable_hint` from a sweep's bands: the cable as solved at the step or probe named `label`."""
    def find(cable):
        name = rel(node, cable)
        return next((s for (n, key), s in bands._solved.items() if n == name and bands._label(key) == label), None)

    return find


def _by_path(node: Built, path: str):
    """The part of the unit below `node` at the full `path` (a sample's names), else the path itself."""
    return next((b.part for b in _walk(node) if b.part.path == path), path)


# a sweep's clash of two parts its `fix` is not for (`RigidSweep.fix_for`: a train's own advice is for its members)
PLAIN_TOUCH = "move one clear of the other there, or reshape one, so they stay apart over the whole sweep"


def _rolled_units(decl: RigidSweep) -> list:
    """The units a sweep's steps roll (R1: a `Roll` among a unit's motions: a drag chain), once each, in order."""
    out = []
    for _, motions in decl.steps:
        for unit, motion in motions:
            parts = motion.motions if isinstance(motion, Composed) else (motion,)
            if any(isinstance(m, Roll) for m in parts) and unit not in out:
                out.append(unit)
    return out


def _broken(node: Built, decl: RigidSweep, broke: _BandBroken, note: str) -> CheckResult:
    expected = broke.expected or f"{', '.join(short_name(b) for b in decl.belts)} at its built length at every step"
    return _result(node, decl, FAIL, broke.message + note, None, expected, code=broke.code)


def _sweep_with_bands(node: Built, decl: RigidSweep, bands: _Bands) -> CheckResult:
    """The first step at which a pair touches or overlaps fails (located at
    its closest points), or one at which a pair with an `engaged` bound is
    farther apart than it (`apart_code`); else a pass at the closest pair
    of all."""
    skipped: list = []
    between: list = []  # a stroke's pairs measured only between its steps (D1)
    travels: dict = {}  # G2b: each follower's position at each step
    rested: list = []  # a rolled body's pairs proved clear at once (a drag chain and its tray)
    across: list = []  # the folding chair: a linkage's pairs side by side along its plane's normal
    meshed: list = []  # a pair at a step, its boxes within the margin, its triangles past it: not measured
    samples = sweep_samples(node, decl, skipped, prune=True, between=between, bands=bands, travels=travels,
                            rested=rested, across=across, meshed=meshed, first_failure=True)
    expected = f"> {decl.clear} at every step"
    if decl.slack.value > 0:
        expected += f", or touching within a {decl.slack} shift"
    if any(e is not None for e in decl.engaged):
        expected += ", each meshing pair within its engaged bound"
    bad, disputed = None, {}
    for s in samples:
        if s.apart:
            bad = s
            break
        if s.distance <= decl.clear.value and not s.slack:
            second = s.recheck() if s.recheck is not None else None
            if second is not None and second > decl.clear.value:
                disputed[id(s)] = (s, second)  # the first reading was the kernel's error (OCCT-045)
                continue
            bad = s
            break
    said = ""
    if disputed:
        first, second = next(iter(disputed.values()))
        more = f" (and at {len(disputed) - 1} more samples)" if len(disputed) > 1 else ""
        said = (f"; at {first.label} the sweep read {first.a} and {first.b} touching{more}, but the whole solids "
                f"measure {second * mm} apart: OpenCascade's error in the first reading (OCCT-045), taken as apart")
    if bad is not None and bad.apart:
        return _result(node, decl, FAIL, f"at {bad.label}, {bad.a} and {bad.b} are {bad.distance * mm} apart, more "
                       f"than the {bad.limit * mm} a meshing pair may be (its flank gap + 0.25 x module): "
                       f"{decl.apart_fix}{said}", bad.distance * mm, expected, code=decl.apart_code,
                       location=bad.location)
    entered = next(((c, p, depth) for c, p, depth in decl.allow if bad is not None and (
        (_within(bad.a, c) and _within(bad.b, p)) or (_within(bad.b, c) and _within(bad.a, p)))), None)
    if entered is not None:  # R1: a cutter past its allowed depth in its sacrificial part
        c, p, depth = entered
        return _result(node, decl, FAIL, f"at {bad.label}, {short_name(c)} enters {short_name(p)} deeper than the "
                       f"{depth * mm} allowed (turns allow=): raise the cutter (a shorter stickout, Slide range=), or "
                       f"allow it deeper{said}", bad.distance * mm, expected, location=bad.location)
    if bad is not None:
        # a stroke's failure (no code) is a plain failed check, naming the position (D1)
        hint = _rolled_hint(node, decl, bad)
        if not hint:
            hint = _sweep_rides_hint(node, decl, bad) + _as_built_hint(node, decl, bad)
        hint += _cable_hint(node, bad, _band_solved(bands, node, bad.label))
        fix = decl.fix
        if decl.fix_for and not all(any(_within(p, m) for m in decl.fix_for) for p in (bad.a, bad.b)):
            fix = PLAIN_TOUCH  # the orrery probe: a handle on a flange was told to place the train's members
        return _result(node, decl, FAIL, f"at {bad.label}, {bad.a} and {bad.b} touch or overlap: {fix}{hint}"
                       f"{said}",
                       bad.distance * mm, expected, code=decl.code or None, location=bad.location)
    span = f"{len(decl.steps)} steps, {decl.steps[0][0]} to {decl.steps[-1][0]}"
    # G2b: the bands deformed with the stroke; R1: the rolled bodies; the cables a slide here bends
    bent = getattr(decl, "bent", None)
    deformed = [*(decl.belts if bent is None else bent), *_rolled_units(decl)]
    if deformed:
        span += f" ({', '.join(short_name(b) for b in deformed)} re-solved at every step)"
    followed = {f.part.path: short_name(f.part) for f in decl.followers}
    for path, at in travels.items():  # G2b: a follower's travel over the swing
        first, last = at[0], at[len(decl.steps) - 1]
        span += (f"; {followed.get(path, path)} travels {_mm3(last - first)}mm ({decl.steps[0][0]}: "
                 f"{_mm3(first)}mm, {decl.steps[-1][0]}: {_mm3(last)}mm), checked at the steps (a touch "
                 f"there bisected back to where it starts)")
    bisected = f"{len(between)} measured only between the steps (bisected, proved apart)" if between else ""
    rests = "".join(_rest_words(node, c, t) for c, t in rested)
    if across:  # these were counted as skipped by their moved boxes, the wrong reason
        rests += (f"; {len(across)} pairs side by side along the linkage's plane normal, proved apart at once (a "
                  f"planar motion keeps each point's place along it)")
    if not samples and decl.between is None:  # every pair skipped: farther apart than the margin throughout
        return _result(node, decl, PASS, f"clear at {len(decl.steps)} steps: {_all_pairs(len(skipped), across)} more "
                       f"than {SWEEP_MARGIN:g}mm apart (their moved boxes), so none was measured{rests}", None, expected)
    if not samples:  # a stroke: no pair within the margin at a step (D1), its ends named
        tail = f"; {len(skipped)} skipped, {bisected}" if between else ", so none was measured"
        if rested:
            return _result(node, decl, PASS, f"clear at {span}: {len(skipped) + len(between)} more pairs stay more "
                           f"than {SWEEP_MARGIN:g}mm apart at every step (their moved boxes){tail}{rests}", None,
                           expected)
        return _result(node, decl, PASS, f"clear at {span}: {_all_pairs(len(skipped) + len(between), across)} more "
                       f"than {SWEEP_MARGIN:g}mm apart at every step (their moved boxes){tail}{rests}", None, expected)
    total = len(({(s.a, s.b) for s in samples} | set(meshed)) - set(between)) + len(skipped) + len(between) + len(
        across)
    far = (f"; {len(skipped)} of {total} pairs skipped, their moved boxes more than {SWEEP_MARGIN:g}mm apart at "
           f"every step" if skipped else "") + (f"; {bisected}" if between else "")
    # review of: a chain on its tray swept step by step reads its lift, the lift the check gives it, which
    # is no clearance: it is named resting, and the closest reading is the next pair's
    trays = {pair: _resting(node, *pair) for pair in {(s.a, s.b) for s in samples}}
    lying = [s for s in samples if trays[(s.a, s.b)] is not None and id(s) not in disputed
             and s.distance <= trays[(s.a, s.b)].lift + 1e-6]
    for s in lying:
        note = trays[(s.a, s.b)].note
        if note not in rests:
            rests += note
    pool = [s for s in samples if s not in lying]
    if not pool:  # only the chain on its tray came within the margin
        return _result(node, decl, PASS, f"clear at {span}" + far + rests + said, None, expected)

    def reading(s: Sample) -> float:
        d = disputed[id(s)][1] if id(s) in disputed else s.distance
        if trays[(s.a, s.b)] is not None and id(s) not in disputed:
            d = s.distance - trays[(s.a, s.b)].lift  # read lifted off what it rests on: this apart
        return d

    near = min(pool, key=lambda s: disputed[id(s)][1] if id(s) in disputed else s.distance)
    near_d = reading(near)
    # W2 (#66.2): the closest pair not allowed into each other (R1 `allow=`: a cutter's margin to its depth is no gap)
    free = [s for s in pool if _entered(decl, s) is None]
    gap = min(free, key=lambda s: disputed[id(s)][1] if id(s) in disputed else s.distance) if free else None
    closest = None if gap is None else (gap.a, gap.b, reading(gap) * mm, gap.label)
    touching = sum(s.slack for s in samples)
    if touching:
        message = (f"touching within the {decl.slack} slack at {span}: {touching} of {len(samples) + len(meshed)} pair samples "
                   f"touch, each parted by a {decl.slack} shift (the solids' own error), first {near.a} and "
                   f"{near.b} at {near.label}")
    else:
        message = f"clear at {span}; closest {_closest_text(decl, near, near_d)}"
        if trays[(near.a, near.b)] is not None and id(near) not in disputed:
            message += trays[(near.a, near.b)].read
    return _result(node, decl, PASS, message + far + rests + said, near_d * mm, expected,
                   location=None if id(near) in disputed else near.location, closest=closest)


def _all_pairs(n: int, across: list) -> str:
    """`"all 4 pairs stay"`, `"the other pair stays"` (when `across` pairs were proved apart along a linkage's
    normal), ...: the subject of a pass whose pairs were all skipped."""
    other = "other " if across else ""
    return f"the {other or 'one '}pair stays" if n == 1 else f"all {n} {other}pairs stay"


def _entered(decl: RigidSweep, s: Sample) -> tuple | None:
    """The `(cutter, part, depth)` of `decl.allow` (R1) a sample's pair is, else None."""
    return next(((c, p, depth) for c, p, depth in decl.allow if (_within(s.a, c) and _within(s.b, p))
                 or (_within(s.b, c) and _within(s.a, p))), None)


def _closest_text(decl: RigidSweep, near: Sample, d: float) -> str:
    """A pass's closest reading, `"a and b, 2mm at <label>"`; an allowed pair's (R1 `allow=`, measured with the part
    moved `depth` away: its margin to the allowed depth) says how deep the cutter enters, or how far it stays off
    (T11 (a): "closest y.spoil and z.cutter, 1mm" read as clearance with the cutter 1mm into the board)."""
    entered = _entered(decl, near)
    if entered is None:
        return f"{near.a} and {near.b}, {d * mm} at {near.label}"
    c, p, depth = entered
    into = depth - d
    if into > _EPS:
        return (f"{near.a} and {near.b}: {short_name(c)} enters {short_name(p)} {into * mm} of its {depth * mm} "
                f"allowed, at {near.label}")
    return f"{near.a} and {near.b}, {max(-into, 0.0) * mm} at {near.label} (its {depth * mm} allowed into it unused)"
