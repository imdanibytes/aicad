"""The rigid sweep's engine (`aicad.kernel.measure`): `RigidSweep` (`mech.turns_ok`) moves the evaluated solids rigidly
through its steps, never rebuilding, and fails at the first step where a pair touches or overlaps. This module holds
the samples and their motions, the belts and cables re-solved at each pose (`_Bands`), the swept-distance bounds, the
refinement between samples, the followers and the hints a failure gives."""

import dataclasses
import functools
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.nondestructive import nd_common
from aicad.checks import (FAIL, PASS, CheckResult, Composed, Declaration, Planar, RigidSweep, Roll, Rotate, Shift,
                          Spin, short_name)
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import frame_of, fresh, memoised, rel
from aicad.kernel.mass import nodes as _walk
from aicad.kernel.faces import volume
from aicad.kernel.measure.base import _EPS, _is_cable, _mm3, _result, _unit_of
from aicad.kernel.measure.distance import (_box_gap, _compound, _loose_box, _midpoint, _node_axis, _pairs,
                                           _parted_by_slack, _Pieces, _shift, _Unit, _unit)
from aicad.traits import has


@dataclass(frozen=True)
class Sample:
    """One pair at one step of a `RigidSweep`: its smallest distance (mm)
    and where (world, the midpoint of the closest points). `slack` is True
    when the pair touches but a shift of the sweep's `slack` along the line
    of their origins (or the pair's `slack_along`) parts them
    (`RigidSweep.slack`): not a clash. `limit` is the pair's `engaged`
    bound (mm; None: none): a sample beyond it is apart."""

    label: str
    a: str
    b: str
    distance: float
    location: tuple
    slack: bool = False
    limit: float | None = None
    # a touch's second reading, made only when the sweep would fail on it (`_second_reading`, G2a final fixes P3)
    recheck: Callable | None = field(default=None, compare=False, repr=False)

    @property
    def apart(self) -> bool:
        return self.limit is not None and self.distance > self.limit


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


SWEEP_MARGIN = 1.0  # mm: a pair whose moved boxes stay farther apart than this at every step is not measured
REFINE = 0.1  # mm of stroke: a continuous sweep bisects down to this (D1 Decision 27)


def _turned(was, now) -> float:
    """The angle (deg) between a span's direction as built and at a step (0 for a span under 1e-6mm either time)."""
    if was.length < 1e-6 or now.length < 1e-6:
        return 0.0
    dot = was.direction[0] * now.direction[0] + was.direction[1] * now.direction[1]
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


def _turns(motion) -> bool:
    """Whether a step's motion turns its unit (a gear's spin), not only translates it (a Shift, a Spin with no
    turn: a rack's travel, a nut's lift): the continuous refinement's bound holds for translations only."""
    if isinstance(motion, (Shift, Rotate, Planar)):
        return False  # a swing's bound is its reach times its turn (`_swing_stroke`), a linkage's `_planar_stroke`
    if isinstance(motion, Composed):
        return any(_turns(m) for m in motion.motions)
    if isinstance(motion, Spin):
        return abs(motion.turn) > 1e-12
    return abs(motion[0]) > 1e-12


class _BandBroken(Exception):
    """A re-solved belt that cannot be where a step puts its clamps and wraps (G2b Task 6 fix round 1 I2), or a drag
    chain whose moving end a step takes past its stroke (R1 batch 7): the stroke fails at `label` with `message`
    (and `code`, `bad-belt` for a path that cannot be solved; `expected`, what was expected)."""

    def __init__(self, label: str, message: str, code: str | None = None, expected: str | None = None):
        super().__init__(message)
        self.label, self.message, self.code, self.expected = label, message, code, expected


STROKE_BELT_FIX = "shorten the stroke (Slide range=, turns over=) or move the pulley"


class _Bands:
    """A sweep's re-solved belts (G2b, `RigidSweep.belts`): each belt's band as a `_Unit` at a step's moves,
    solved and swept once per set of moves (`kernel.belts`), in the world, so its transform is None. Memoised by
    (belt path, step key), never by the band's cache key, which every belt shares (`kernel.belts.band_step`); a
    belt's path is its `rel` below the node (A1: `x.belt`, so two placed copies are two belts). Each
    solve is checked (fix round 1 I2): a path that cannot be solved raises `_BandBroken` at the step's label, worded
    for what moved; while no wrap moves (fix round 2 R1: a carriage's stroke, its clamps moving past still pulleys),
    so does an open belt whose length (path and clamps' engagement) ranges, over the steps and probes solved so far
    and as built, more than `drive_data.stroke_limit` (G2b Task 7 fix round 1 I2: T_min·L/EA, the change that moves
    its tension by Gates' minimum running tension; `belt_ok`'s spans rule judges the whole stroke on the same limit).
    A stroke that moves a wrap (a tensioner, a moving idler) changes the belt's length by design, so its length is
    not held.

    A band is also memoised by its wraps' and clamps' moves up to a common translation (G2b Task 9 fix round 1): when
    every owner only translates, and by the same vector as a set of moves already solved, the belt is that solve
    moved, so its solve and its `_Unit` are reused, the translation its transform (`placed`); a turning wrap (a belt
    train's pulley) is solved afresh. Two slides' lines share one store (`shared`): its solves, and the length held
    over all of them, as one stroke's."""

    def __init__(self, node: Built, decl: RigidSweep, shared: dict | None = None, hold: bool = True):
        # `hold` False (G2b Task 10, `reach(at=)`): a pose, not a stroke, so the open length is not held
        self.node, self.decl, self.belts, self.hold = node, decl, {rel(node, b): b for b in decl.belts}, hold
        store = {} if shared is None else shared
        if "chains" not in store:  # R1 batch 7: every drag chain unit below the node, by path: re-solved too
            from aicad.kernel.chains import is_chain
            from aicad.kernel.units import units

            store["chains"] = {k: b for k, b in units(node).items() if is_chain(b.part)}
        self.chains = store["chains"]
        self._chain_shapes = store.setdefault("chain_shapes", {})  # (chain id, place) -> the chain built there
        self._chain_units = store.setdefault("chain_units", {})  # (path, place) -> its _Unit
        self._memo: dict = {}
        self._solved: dict = {}
        self._plans: dict = {}  # W1: each cable's plan, read once as built
        self._holders: dict = {}  # id(cable) -> (cable, what moves its body: `kernel.crossings.holders`)
        self.allowed: dict = {}  # R1 (`_allowed`): (id(x part), id(y part)) -> (side, shift) or None
        self.trayed: dict = {}  # R1 batch 7 (`_trayed`): the same, for a drag chain and its tray
        self.mount_ends: dict = {}  # W1 fix batch 5 (`_mounted`): (id(chain), id(part)) -> `_mount_end`'s
        self._pipes = store.setdefault("pipes", {})  # W3 speed pass: (piece, radius) -> its pipe (`cable_shape`)
        self._piece_units = store.setdefault("piece_units", {})  # id(pipe) -> (pipe, cable, its _Unit)
        self._shapes = store.setdefault("shapes", {})  # (belt path, owners' moves less the first's) -> [its
        # translation, the Solved, its _Unit or None until asked]
        self._seats = store.setdefault("seats", {})  # W1 fix batch 6 (`cleared`): (cable path, id(part)) -> its
        # spans clear reads against that part; cable path -> each span's stops' parts and its ends' motions
        self._built = store.setdefault("built", {})  # belt path -> its open length as built
        self._range = store.setdefault("range", {})  # belt path -> [shortest, longest] open length so far, as built

    def __contains__(self, name) -> bool:
        return name in self.belts or name in self.chains

    def chain_place(self, name: str, moves: dict, key) -> tuple[float, gp_Trsf | None]:
        """The drag chain `name`'s moving end's place at `moves` (mm from mid-stroke: as built, its `place`, plus its
        slide's travel along its runs, `kernel.chains.travel_of`) and its rigid transform (another slide carrying
        it); a place past its stroke raises `_BandBroken` at `key`'s label (R1 batch 7), naming reverse=True where
        the place's other sign fits."""
        from aicad.kernel.chains import outside, travel_of

        built = self.chains[name]
        rolled = getattr(moves, "rolls", {}).get(name)
        if rolled is None:
            return built.part.place.value, moves.get(name)
        rigid, travel = rolled
        q = built.part.place.value + travel_of(built, travel, self.decl)
        why = outside(built.part, q, flips=True)
        if why is not None:
            label = self._label(key)
            raise _BandBroken(label, f"at {label}, {why}", expected=f"{short_name(built.part)}'s moving end within "
                              f"its stroke at every step")
        return q, rigid

    def tray_envelope(self, name: str, q0: float, q1: float) -> _Unit:
        """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1` (R1 batch 7), as one unit that
        holds it: the chain at each end (its lower run longest at one, its upper run's far end at the other) and a box
        from its bend's nearest place to its farthest place's outside, its full height and width (each place's bend
        lies in it, its ring's hole filled: conservative, for its tray alone, under it)."""
        k = (name, "tray", round(q0, 9), round(q1, 9))
        if k not in self._chain_units:
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

            from aicad.kernel.chains import chain_at
            from aicad.kernel.tagged import TaggedShape, TagTable

            built = self.chains[name]
            chain, s = built.part, built.part.spec
            ends = [chain_at(built, q, self._chain_shapes) for q in (q0, q1)]
            b0, b1 = (chain._bend_at(q) for q in (q0, q1))
            r, h, w = s.r.value, s.outer_h.value, s.outer_w.value
            box = BRepPrimAPI_MakeBox(gp_Pnt(b0, -w / 2, 0.0), gp_Pnt(b1 + r + h / 2, w / 2, 2 * r + h)).Shape()
            if built.placement is not None:
                box = box.Moved(TopLoc_Location(built.placement))
            whole = _compound([e.shape for e in ends] + [box])
            self._chain_units[k] = _Unit(Built(chain, TaggedShape(whole, TagTable({}))), divide=False)
        return self._chain_units[k]

    def bracket_envelope(self, name: str, q0: float, q1: float, end: str) -> _Unit:
        """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1`, as its `end` bracket ("fixed" or
        "moving") sees it (W1 Task 9b: a mount there moves with it), placed where the chain is built: one unit of
        `kernel.chains.bracket_boxes`' boxes (each run's places, the bend's, the ring's hole filled)."""
        k = (name, "mount", end, round(q0, 9), round(q1, 9))
        if k not in self._chain_units:
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

            from aicad.kernel.chains import bracket_boxes
            from aicad.kernel.tagged import TaggedShape, TagTable

            built = self.chains[name]
            whole = _compound([BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
                               for lo, hi in bracket_boxes(built.part, q0, q1, end)])
            if built.placement is not None:
                whole = whole.Moved(TopLoc_Location(built.placement))
            self._chain_units[k] = _Unit(Built(built.part, TaggedShape(whole, TagTable({}))), divide=False)
        return self._chain_units[k]

    def chain_unit(self, name: str, q: float) -> _Unit:
        """The drag chain `name` built whole with its moving end at `q`, as a `_Unit` (made once per place)."""
        from aicad.kernel.chains import chain_at

        k = (name, round(q, 9))
        if k not in self._chain_units:
            self._chain_units[k] = _Unit(chain_at(self.chains[name], q, self._chain_shapes), divide=False)
        return self._chain_units[k]

    def _label(self, key) -> str:
        kind, at = key
        return self.decl.steps[at][0] if kind == "step" else self.decl.between(at)[0]

    def solved(self, name: str, moves: dict, key):
        """The belt `name` solved at `moves` (`key` names the step or probe), checked. A cable (W1) solved under its
        plan, read once as built (`kernel.cables.cable_plan`): a span that can't turn is drawn as its chord, for
        cables_ok's turn rule to name; a chain's moving end past its stroke is the chain's own failure."""
        if (name, key) not in self._solved and _is_cable(self.belts[name]):
            from aicad.cables.kernel.solve import cable_plan, solve_cable

            cable = self.belts[name]
            if name not in self._plans:
                self._plans[name] = cable_plan(self.node, cable)
            sig = self._signature(cable, moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            solved = entry[1] if entry is not None else solve_cable(self.node, cable, moves, self._plans[name],
                                                                     self.decl)
            if sig is not None and entry is None:
                self._shapes[(name, sig[0])] = [sig[1], solved, None]
            self._solved[(name, key)] = solved
        if (name, key) not in self._solved:
            from aicad.kernel.belts import solve_belt
            from aicad.kits.mech.belt import BeltError

            belt = self.belts[name]
            moved = self._moved_wraps(belt, moves)
            sig = self._signature(belt, moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            try:
                solved = entry[1] if entry is not None else solve_belt(self.node, belt, moves)
            except BeltError as err:
                where = "the stroke" if self.hold else "the position"
                fix = STROKE_BELT_FIX if self.hold else "choose a position (reach at=) where the belt can run"
                if moved:
                    names = ", ".join(moved)
                    raise _BandBroken(self._label(key), f"at {self._label(key)}, the belt cannot be routed: {where} "
                                      f"moves {names}, a wrap of {belt.path}, where {err.message}; "
                                      f"{'shorten the stroke (Slide range=, turns over=)' if self.hold else 'choose a position (reach at=)'} so "
                                      f"{names} stays where the belt can run round it", err.code) from None
                raise _BandBroken(self._label(key), f"at {self._label(key)}, {err.message}: {where} takes the "
                                  f"belt where it cannot run (a clamp runs into or past its pulley); "
                                  f"{fix}", err.code) from None
            if sig is not None and entry is None:
                self._shapes[(name, sig[0])] = [sig[1], solved, None]
            if self.hold and not belt.closed and not moved:
                self._hold_length(name, belt, solved, key)
            self._solved[(name, key)] = solved
        return self._solved[(name, key)]

    def _hold_length(self, name: str, belt, solved, key) -> None:
        """Fail the stroke (`_BandBroken` at `key`'s label) once `belt`'s open length has ranged, over what is solved
        so far and as built, more than `drive_data.stroke_limit`: its tension would change by more than Gates'
        minimum running tension (G2b Task 7 fix round 1 I2)."""
        from aicad.kernel.belts import open_length, solve_belt
        from aicad.parts.drive_data import stroke_limit

        if name not in self._built:
            self._built[name] = solve_belt(self.node, belt)
            self._range[name] = [open_length(self._built[name])] * 2
        built, now = self._built[name], open_length(solved)
        self._held_ahead(belt, built, solved, key)
        seen = self._range[name]
        seen[0], seen[1] = min(seen[0], now), max(seen[1], now)
        was, spec = open_length(built), belt.spec
        limit = stroke_limit(spec, was * mm).value
        if seen[1] - seen[0] > limit + 1e-12:
            change = seen[1] - seen[0]
            turned = max(_turned(a, b) for a, b in ((built.path.spans[0], solved.path.spans[0]),
                                                     (built.path.spans[-1], solved.path.spans[-1])))
            raise _BandBroken(self._label(key), (
                f"at {self._label(key)}, {belt.path}'s length has changed {round(change, 4):g}mm over the stroke "
                f"({now * mm} of belt where {was * mm} was built), so its tension changes "
                f"{spec.ea.value * change / was:.3g}N (EA·ΔL/L), more than Gates' minimum running tension "
                f"{spec.t_min.value:.3g}N (Table 7; {limit:.3g}mm on this belt): an open belt keeps its length, so a "
                f"clamp's span is not parallel to the stroke, or a clamp has passed its wrap's tangent point (a "
                f"clamp's span here turns {round(turned, 2):g}deg from as built): put the clamp on the line of its pulley's "
                f"tangent, parallel to the slide; or {STROKE_BELT_FIX}"))

    def _held_ahead(self, belt, built, solved, key) -> None:
        """Fail the stroke (`_BandBroken`) once a clamp has run past the point where its span met its wrap as built
        (R1 batch 10 B12): the path solver refuses a clamp onto the tangent point ('too close'), but one a millimetre
        or two past it solves, bent round the clamp's mouth, within the length limit, so a longer stroke passed
        where a shorter one failed. The wraps do not move here, so the built tangent point stays where it was."""
        for i, end in enumerate(solved.ends):
            span = built.path.spans[0] if i == 0 else built.path.spans[-1]
            meet = span.end if i == 0 else span.start  # where the built span met its wrap
            ahead = (meet[0] - end.point[0]) * end.direction[0] + (meet[1] - end.point[1]) * end.direction[1]
            if ahead < -1e-6 and span.length > 1e-6:
                wrap = belt.wraps[0 if i == 0 else -1].spec.label
                clamp = f"{end.port.owner.name}.{end.port.name}"
                label = self._label(key)
                raise _BandBroken(label, (
                    f"at {label}, {belt.path}'s clamp {clamp} has run {round(-ahead, 3):g}mm past the tangent "
                    f"point of its wrap, {wrap} (where its span met the wrap as built), so the belt bends round the "
                    f"clamp's mouth: keep each clamp short of its wrap's tangent point over the stroke; "
                    f"{STROKE_BELT_FIX}"))

    def _moved_wraps(self, belt, moves: dict) -> list[str]:
        """The paths (`rel`, A1) of `belt`'s wraps whose belt frame `moves` carries off its place (a turn about its
        own axis moves none)."""
        from aicad.kernel.belts import wrap_frame

        out = []
        for w in belt.wraps:
            if not any(moves.get(rel(self.node, p)) is not None for p in w.parts):
                continue
            here, there = wrap_frame(self.node, w, None, belt.source)[0], wrap_frame(self.node, w, moves,
                                                                                       belt.source)[0]
            if math.dist(here, there) > 1e-6:
                out.append(rel(self.node, w.part))
        return out

    def first_broken(self, steps: list) -> tuple[int, "_BandBroken"] | None:
        """The first step (`(index, _BandBroken)`) at which a belt cannot be, or a drag chain's moving end is past
        its stroke (R1 batch 7), in stroke order, else None."""
        for k, (_, moves) in enumerate(steps):
            try:
                for name in self.belts:
                    self.solved(name, moves, ("step", k))
                for name in getattr(moves, "rolls", {}):
                    if name in self.chains:
                        self.chain_place(name, moves, ("step", k))
            except _BandBroken as broke:
                return k, broke
        return None

    def _signature(self, belt, moves: dict) -> tuple | None:
        """`(each owner's translation less the first's, the first's)` for the belt's wraps and clamps' owners at
        `moves`, rounded to 1e-9mm; None when one of them turns (only a translation moves a solve rigidly). A cable's
        (W1): what holds its ends and clips, and each chain it rides, its moving bracket one more (the chain's own move
        and its slide's travel, `moves.rolls`); and those of each cable it lies over (`kernel.crossings.holders`)."""
        found = []
        if _is_cable(belt):  # crossings spec §2: and what moves each cable it lies over
            from aicad.cables.kernel.crossings import holders as cable_holders

            if id(belt) not in self._holders:
                self._holders[id(belt)] = (belt, cable_holders(belt))
            holders = self._holders[id(belt)][1]
        else:
            holders = (*belt.wrap_parts, *belt.clamp_owners)
        rolls = getattr(moves, "rolls", {})
        for part in holders:  # R1 batch 9: what holds each clamp, as it moves
            key = rel(self.node, part)
            rolled = rolls.get(key)
            trsf = rolled[0] if rolled is not None else moves.get(key)
            if trsf is None:
                found.append((0.0, 0.0, 0.0))
            elif any(abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12 for i in (1, 2, 3) for j in (1, 2, 3)):
                return None
            else:
                v = trsf.TranslationPart()
                found.append((v.X(), v.Y(), v.Z()))
            if rolled is not None:  # W1: the chain's moving bracket goes with its slide's whole travel
                found.append(tuple(a + b for a, b in zip(found[-1], rolled[1])))
        base = found[0]
        return tuple(round(c - b, 9) for t in found for c, b in zip(t, base)), base

    def shift(self, name: str, moves: dict) -> tuple:
        """How far `moves` puts the belt or cable `name` from the solve `solved` gives it there (W1 review fixes): one
        solved before at the same moves up to a common translation is that solve, unmoved (`placed` moves its unit
        by this); (0, 0, 0) for its own."""
        sig = self._signature(self.belts[name], moves)
        entry = None if sig is None else self._shapes.get((name, sig[0]))
        return (0.0, 0.0, 0.0) if entry is None else tuple(a - b for a, b in zip(sig[1], entry[0]))

    def cleared(self, name: str, part, moves: dict, key) -> frozenset:
        """The indices of the cable `name`'s free spans that cables_ok's clear reads against `part`, a part one of its
        stops sits on (`parts.cable_checks.sits_on`): each span one of whose own two stops sits on it (read less d/2
        at that stop), and each span whose two ends the same motions move as move it (they never move apart: read as
        built, as clear reads a still span against the frame). A sweep leaves those out of the cable's pair with
        `part` (`_pair_units`) and reads the rest (W1 fix batch 6, fix batch 5's concern 1: leaving every stop's parts
        out of the whole cable, a carriage holding the cable's junction ran its skirt through the same cable's span
        along the base, and neither turns nor clear read it). So each span and stop's part is read by one check: the
        router's spindle cable lies along the left upright, its clip's part, from the clip on the base on, and clear
        reads that (lying on a face passes) where a sweep would read it touching. Empty for a belt, and for a part no
        stop of the cable sits on (the whole cable is swept against it, as before). Each span's stops are read off
        the cable's solve at `moves` (`key` names the pose): its spans run between the same stops at every pose (its
        plan is read once, as built); the motions as clear reads them (`kernel.cable_checks._stop_motions`), declared
        in the node's part or below: a stop's part lies below the cable's owner, which a motion declared above moves
        whole, so they move it alike whichever assembly runs the check."""
        belt = self.belts.get(name)
        if belt is None or not _is_cable(belt):
            return frozenset()
        k = (name, id(part))
        if k not in self._seats:
            from aicad.cables.kernel.measured import _motions, _stop_motions

            if name not in self._seats:
                from aicad.cables.ok import sits_on

                frees, on = self.solved(name, moves, key).free, {}
                for f in frees:
                    for kind, what in (f.stop_a, f.stop_b):
                        if kind == "port" and id(what) not in on:
                            on[id(what)] = frozenset(id(p) for p in sits_on(what, self.node.part,
                                                                              lambda p: _motions(self.node, p)))
                sat = tuple(frozenset().union(*(on[id(w)] for kind, w in (f.stop_a, f.stop_b) if kind == "port"))
                            for f in frees)
                ends = [[_stop_motions(self.node, s) for s in (f.stop_a, f.stop_b)] for f in frees]
                rigid = tuple(a if a == b else None for a, b in ends)
                self._seats[name] = (sat, rigid, frozenset().union(*sat))
            sat, rigid, stops = self._seats[name]
            how = _motions(self.node, part) if id(part) in stops else None
            self._seats[k] = frozenset() if how is None else frozenset(
                i for i, ids in enumerate(sat) if id(part) in ids or rigid[i] == how)
        return self._seats[k]

    def placed(self, name: str, moves: dict, key) -> tuple[_Unit, gp_Trsf | None]:
        """The belt `name`'s band at `moves` as `(unit, transform)`: a band solved before at the same moves up to a
        common translation is that unit, moved by it (None: not moved); else its own, in the world. A drag chain
        (R1 batch 7): built whole where its slide puts its moving end, moved by any other slide carrying it."""
        if name in self.chains and name not in self.belts:
            if (name, key) not in self._memo:
                q, rigid = self.chain_place(name, moves, key)
                self._memo[(name, key)] = (self.chain_unit(name, q), rigid)
            return self._memo[(name, key)]
        if (name, key) not in self._memo:
            from aicad.kernel.belts import band_built, band_shape

            def body(belt, solved) -> _Unit:
                if _is_cable(belt):  # W1: its free spans, piece by piece; the in-chain section is never swept
                    from aicad.cables.kernel.solve import PIPE_MEMO, cable_built, cable_shape, drawn
                    from aicad.kernel.tagged import TaggedShape, TagTable

                    shape, tags, pipes = cable_shape(solved, free_only=True, memo=None if fresh() else self._pipes)
                    r = belt.spec.od.value / 2
                    pieces = drawn(solved, free_only=True)  # one per pipe, in its order
                    keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), r) for _, p in pieces]
                    # W3 speed pass: a pipe drawn again (`cable_shape`'s memo) is measured as the unit made of it
                    made = []
                    for p in pipes:
                        hit = None if fresh() else self._piece_units.get(id(p))
                        if hit is None or hit[0] is not p or hit[1] is not belt:
                            hit = (p, belt, _Unit(Built(belt, TaggedShape(p, TagTable({}))), divide=False))
                            self._piece_units[id(p)] = hit
                            while len(self._piece_units) > 2 * PIPE_MEMO:
                                del self._piece_units[next(iter(self._piece_units))]
                        made.append(hit[2])
                    return _Pieces(cable_built(belt, shape, tags), None, keys,
                                   [int(tag[len("span"):]) for tag, _ in pieces], units=made)
                return _Unit(band_built(belt, band_shape(solved)), divide=False)

            solved = self.solved(name, moves, key)
            sig = self._signature(self.belts[name], moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            if entry is None:
                self._memo[(name, key)] = (body(self.belts[name], solved), None)
            else:
                if entry[2] is None:
                    entry[2] = body(self.belts[name], entry[1])
                shift = tuple(a - b for a, b in zip(sig[1], entry[0]))
                trsf = None
                if any(abs(c) > 1e-12 for c in shift):
                    trsf = gp_Trsf()
                    trsf.SetTranslation(gp_Vec(*shift))
                self._memo[(name, key)] = (entry[2], trsf)
        return self._memo[(name, key)]


def _pair_units(units: dict, bands: "_Bands", x: Built, y: Built, moves: dict, key, whole: bool = False):
    """`(ux, uy, tx, ty)` for a pair at a step: a re-solved belt's band at those moves (`_Bands.placed`: its own,
    or one solved before, moved), any other unit as measured, moved by its own transform. A re-solved cable less its
    spans cables_ok's clear reads against the other (`_Bands.cleared`, W1 fix batch 6: a stop's part, against the
    spans it is a stop of and those that never move apart from it), unless `whole` (`_cable_box`, which reads it span
    by span)."""
    out = []
    for b, o in ((x, y), (y, x)):
        k = rel(bands.node, b.part)
        if k in bands:
            u, t = bands.placed(k, moves, key)
            if not whole and isinstance(u, _Pieces):
                u = u.without(bands.cleared(k, o.part, moves, key))
            out += [u, t]
        else:
            out += [_unit(units, b), moves.get(k)]
    ux, tx, uy, ty = out
    tx, ty = _allowed(bands, x, y, tx, ty)
    tx, ty = _trayed(bands, x, y, tx, ty)
    return ux, uy, tx, ty


TRAY_LIFT = 0.01  # mm: a drag chain is swept against its tray lifted this far off it (its lower run rests on it)


def _trayed(bands: "_Bands", x: Built, y: Built, tx, ty):
    """R1 batch 7 (`DragChain(tray=)`): a drag chain's pair with its tray (or one of its parts: a pattern, a
    sub-assembly) is measured with the chain lifted `TRAY_LIFT` off it along its own +z (as built), so its lower run
    resting on it is no collision, and anything deeper (a run sunk into it, its bend or upper run meeting it) is.
    Memoised per pair on `bands`."""
    from aicad.kernel.chains import is_chain, up_from_tray

    memo = getattr(bands, "trayed", None)
    if memo is None:  # a reach pose's stand-in
        return tx, ty
    key = (id(x.part), id(y.part))
    if key not in memo:
        memo[key] = None
        for side, chain, other in (("x", x, y), ("y", y, x)):
            tray = getattr(chain.part, "tray", None) if is_chain(chain.part) else None
            if tray is not None and _within(other.part.path, tray):
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(chain))))
                memo[key] = (side, shift)
                break
    found = memo[key]
    if found is None:
        return tx, ty
    side, shift = found
    if side == "x":
        return (shift if tx is None else shift.Multiplied(tx)), ty
    return tx, (shift if ty is None else shift.Multiplied(ty))


def _within(path: str, part) -> bool:
    """Whether the sweep unit at `path` is `part` or one of its parts: a part pattern's instance (`board[0]`), a
    sub-assembly's part (`bed.left`) (R1 batch 4: `turns(..., allow=)` may name a spoilboard as either)."""
    return path == part.path or path.startswith((part.path + ".", part.path + "["))


def _allowed(bands: "_Bands", x: Built, y: Built, tx, ty):
    """R1 (`turns(..., allow=)`): a cutter's pair with the part it may enter is measured with that part moved `depth`
    along the cutter's tip direction (away from it), so the cutter clashes only past that depth; any other pair as
    given. Memoised per pair on `bands` (one sweep's)."""
    allow = getattr(bands.decl, "allow", ())  # a reach pose's stand-in (`kernel.access`) has none
    if not allow:
        return tx, ty
    memo = bands.allowed
    key = (id(x.part), id(y.part))
    if key not in memo:
        memo[key] = None
        xp, yp = x.part.path, y.part.path
        for cutter, part, depth in allow:
            if _within(xp, cutter) and _within(yp, part):
                side = "y"
            elif _within(yp, cutter) and _within(xp, part):
                side = "x"
            else:
                continue
            n = port_frame(bands.node, cutter.ports["tip"]).n
            shift = gp_Trsf()
            shift.SetTranslation(gp_Vec(*(depth * c for c in n)))
            memo[key] = (side, shift)
    found = memo[key]
    if found is None:
        return tx, ty
    side, shift = found
    if side == "y":
        return tx, (shift if ty is None else shift.Multiplied(ty))
    return (shift if tx is None else shift.Multiplied(tx)), ty


def _probe(node: Built, decl: RigidSweep, ux: _Unit | None, uy: _Unit | None, x: Built, y: Built, axis,
           bands: _Bands | None = None, units: dict | None = None):
    """A continuous sweep's pair at any t in [0, 1] (D1): `t -> (distance, Sample or None)`, the sample when they
    touch (a touch the sweep's `slack` parts is none: the solids' own error). Both units are moved by their own
    world transforms at t (`_step_moves`), as a step's are, so a unit's motion is never compared in another's
    frame (D1 Task 6's frame bug). A re-solved belt's band (G2b, `bands`; its `ux` or `uy` None) is solved at t's
    moves instead. A pair with a follower (G2b) solves the followers at t's moves too, so a touch found at a step is
    bisected back to where they first meet."""
    clear = decl.clear.value
    kx, ky = rel(node, x.part), rel(node, y.part)
    follows = {rel(node, p) for f in decl.followers for p in f.moving}
    lifted = units is not None and (kx in follows or ky in follows)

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
            vx, vy, tx, ty = _pair_units(units, bands, x, y, moves, ("t", t))
        else:
            vx, vy, (tx, ty) = ux, uy, rigid(moves)
        held: list = []
        value, pairs = vx.distance(vy, tx, ty, axis, held)
        value = 0.0 if value <= _EPS else value
        if value > clear or _parted_by_slack(vx, vy, tx, ty, decl.slack.value, clear, axis, None):
            return value, None
        recheck = functools.partial(_second_reading, vx, vy, tx, ty, clear) if held else None
        return value, Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), recheck=recheck)

    # B1 (sweep speed): a straight sweep's rigid pair, neither unit a band nor a follower, may be proved apart over
    # an interval by its faces' boxes swept between the interval's ends (`_swept_gap`), where `_refine` would bisect
    if (decl.straight and not lifted and not fresh() and ux is not None and uy is not None
            and not isinstance(ux, _Pieces) and not isinstance(uy, _Pieces)):
        at.swept = lambda t0, t1, d0, d1: _swept_gap(ux, uy, *rigid(_between(node, decl, bands, t0)[1]),
                                                     *rigid(_between(node, decl, bands, t1)[1]), d0, d1)
    return at


SWEPT_MARGIN = 1e-3  # mm: a swept bound (`_swept_gap`) proves an interval apart only this far past `clear`


def _face_boxes(unit: _Unit) -> tuple | None:
    """`(lo, hi)`, (n, 3) arrays of the corners of a unit's faces' boxes as placed (each holds its face), made once;
    None when it has no faces, or a face with a void box (no box holds it)."""
    if not hasattr(unit, "_face_boxes"):
        boxes = [b for _, b in unit.faces]
        if not boxes or any(b.IsVoid() for b in boxes):  # a void box has no corners (OCCT raises)
            unit._face_boxes = None
        else:
            corners = [(b.CornerMin(), b.CornerMax()) for b in boxes]
            unit._face_boxes = (np.array([[p.X(), p.Y(), p.Z()] for p, _ in corners]),
                                np.array([[q.X(), q.Y(), q.Z()] for _, q in corners]))
    return unit._face_boxes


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
    # the faces of each near the other's whole swept box first (most of a long rail's are far from a carriage): a face
    # left out is farther than `reach` from every face of the other, so the bound is at most `reach`
    near_x = _box_gaps(lx, hx, ly.min(axis=0), hy.max(axis=0))
    near_y = _box_gaps(ly, hy, lx.min(axis=0), hx.max(axis=0))
    reach = max(near_x.min(), near_y.min()) + 1.0
    kx, ky = near_x <= reach, near_y <= reach
    lx, hx, ly, hy = lx[kx], hx[kx], ly[ky], hy[ky]
    best = reach
    for i in range(0, len(lx), 256):  # in blocks: a spoilboard's thousands of faces against a cutter's
        gap = np.maximum(np.maximum(ly[None, :, :] - hx[i:i + 256, None, :], lx[i:i + 256, None, :] - hy[None, :, :]),
                         0.0)
        best = min(best, float(np.sqrt((gap * gap).sum(axis=2)).min()))
    return max(least, best - SWEPT_MARGIN)  # past `clear` (and `_EPS`, which a reading under rounds to 0) by the margin


def _box_gaps(lo, hi, low, high):
    """Each box's (`lo`, `hi`: (n, 3)) distance to the box `low`..`high`."""
    gap = np.maximum(np.maximum(low - hi, lo - high), 0.0)
    return np.sqrt((gap * gap).sum(axis=1))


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
# the poses read, and inside a cell, may move a little past what the poses read show (W1 review fixes)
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
    fractions of it), so a change of a span's shape reads as its points' jump: large, never no bound (fix batch 2)."""
    if a[0] != b[0] or a[1] != b[1]:
        raise ValueError(  # builtin-ok: never in a model: the kernel's own readings, matched
            f"two readings of a cable at different spans or counts: {a[:2]} and {b[:2]}")
    return [np.linalg.norm(q - p, axis=1) for p, q in zip(a[2], b[2])]


def _span_moved(a, b, left=frozenset()) -> list:
    """`_cable_moved` of the spans not in `left` (their indices: W1 fix batch 6, the spans a pair leaves out)."""
    return [m for s, m in zip(a[0], _cable_moved(a, b)) if s not in left]


def _cable_motion(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """`motion(t0, t1)` for `_refine` when `x` or `y` is a re-solved cable (W1 review fixes: soundness 2, Task 3 review
    I1): the farthest any point of its centre line moves between t0 and t1 (`_cable_points`, "motion"), solved as the
    probe solves it, times `MOTION_SAFETY`; None for a pair with no cable. Measured, as a 3D span's half turn swings
    its arc's plane faster than any bound by its ends (a 178deg arc read 2.9 times its swing's (r + 2R)·Δφ), and a
    span that can't turn at one of them jumps to its chord (its points' jump, read: large, so the bisection goes on
    while the pair is near). Only the spans the pair reads (W1 fix batch 6, `_pair_units`: not those clear reads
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
            both: bool = False, motion=None, apart=None, swept=None) -> tuple[int, Sample] | None:
    """A continuous sweep's pair between its steps (D1): its first touch along the stroke, found after step k,
    as `(k, sample)`, else None. Between two steps it is apart at, where their distances (or their boxes' gaps,
    lower bounds) sum to no more than the stroke moved between them, it may meet there: bisect (`translates`
    only: the 1-Lipschitz bound of a translation; `both`, each unit moving, doubles it) until proved apart or
    touching, down to `REFINE` of stroke. Before a step it touches at, bisect from the step before
    (`_first_touch`). A touch found is moved back to where the parts first meet. `motion(t0, t1)` (W1 review
    fixes: a re-solved cable, `_cable_motion`): how far its points move, measured, which the bound takes in place of
    its share when larger (a span changing shape, an arc to its chord, reads as its points' jump: large, so bisected
    while the pair is near). `apart(t0, t1)` (W1 fix batch 5, a drag chain's pair: `_chain_bound`): the least the
    pair's distance can be over [t0, t1], or None: past `clear`, that interval is proved apart without bisecting it."""
    clear = decl.clear.value
    scale = decl.stroke * (2.0 if both else 1.0)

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


def _chain_bound(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """W1 fix batch 5 (item 4: cable-probe b's root turns rebuilt X's chain 10,305 times): for a drag chain's pair
    with a part that is no band, `apart(t0, t1)` for `_refine`: where the part moves with one of the chain's brackets
    at both t0 and t1 (a fixed bracket's with the chain's rigid move, a moving one's with that and its slide's travel
    along the runs, as `_mounted` reads a mount; its motion and the bracket's are both affine in t, so alike at the
    two ends is alike between), its distance to the chain's whole sweep over that interval as the bracket sees it
    (`_Bands.bracket_envelope`'s boxes, which hold the chain at every place: `kernel.chains.bracket_boxes`), a lower
    bound on the pair's distance throughout; else None. A part held near the chain was bisected down to `REFINE`, and
    each reading rebuilt the chain where its place put it; a bracket's boxes prove it apart at once wherever it rides
    clear of them. None for any other pair."""
    from aicad.kernel.chains import runs_along

    follows = {rel(node, p) for f in decl.followers for p in f.moving}  # moved past `_step_moves`: not read here
    for chain, other in ((x, y), (y, x)):
        kc, ko = rel(node, chain.part), rel(node, other.part)
        if kc not in bands.chains or kc in bands.belts or ko in bands or ko in follows or kc in follows:
            continue
        run, at = runs_along(bands.chains[kc]), chain.part.place.value
        unit = _unit(units, other)

        def apart(t0: float, t1: float, kc=kc, ko=ko, run=run, at=at, unit=unit):
            ends, qs = None, []
            for t in (t0, t1):
                moves = _step_moves(node, decl, decl.between(t)[1])
                try:
                    q, rigid = bands.chain_place(kc, moves, ("t", t))
                except _BandBroken:
                    return None
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                moving = shift if rigid is None else rigid.Multiplied(shift)
                mine = _rigid_of(bands, moves, ko)
                found = {end for end, want in (("fixed", rigid), ("moving", moving)) if _same_rigid(want, mine)}
                ends = found if ends is None else ends & found
                qs.append(q)
            least = None
            for end in sorted(ends):
                envelope = bands.bracket_envelope(kc, min(qs), max(qs), end)
                value, _ = envelope.distance(unit, None, None, _node_axis(node))
                least = value if least is None else max(least, value)
            return least

        return apart
    return None


def _planar_frame(node: Built, decl: RigidSweep) -> tuple:
    """`(origin, normal)` of a linkage sweep's plane axis in the world (`RigidSweep.planar`)."""
    origin, normal, frame, _ = decl.planar
    place = frame_of(node, Planar(frame=frame)).placement
    o, n = gp_Pnt(*origin), gp_Dir(*normal)
    if place is not None:
        o, n = o.Transformed(place), n.Transformed(place)
    return (o.X(), o.Y(), o.Z()), (n.X(), n.Y(), n.Z())


def _corners(box) -> list:
    lo, hi = box.CornerMin(), box.CornerMax()
    return [(x, y, z) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y()) for z in (lo.Z(), hi.Z())]


def _planar_stroke(node: Built, decl: RigidSweep, units: dict) -> float:
    """A linkage sweep's bisection bound (the folding chair): for each link, its fastest turn w (rad per unit t)
    times the farthest corner of its units' boxes from the plane's axis, plus s, the fastest its frame moves
    (`mech.Linkage.rates`, which counts the turn's sweep of the frame's own origin); the largest of them."""
    o, n = _planar_frame(node, decl)

    def out(c) -> float:
        rel_ = tuple(a - b for a, b in zip(c, o))
        along = sum(a * b for a, b in zip(rel_, n))
        return math.sqrt(max(sum(a * a for a in rel_) - along * along, 0.0))

    stroke = 0.0
    for parts, w, s in decl.planar[3]:
        reach = 0.0
        for part in parts:
            box = _unit(units, _unit_of(node, part, decl)).box_at(None)
            reach = max([reach] + [out(c) for c in _corners(box)])
        stroke = max(stroke, w * reach + s)
    return stroke


def _apart_across(node: Built, decl: RigidSweep, units: dict, x: Built, y: Built) -> bool:
    """Whether a linkage sweep's pair lie side by side along its plane's normal, their boxes' extents along it more
    than the sweep's clearance apart: a planar motion never changes a point's place along the normal, so they never
    meet (the folding chair's links in their layers, each pin's links beside each other)."""
    _, n = _planar_frame(node, decl)

    def span(b: Built) -> tuple:
        values = [sum(a * c for a, c in zip(corner, n)) for corner in _corners(_unit(units, b).box_at(None))]
        return min(values), max(values)

    (a0, a1), (b0, b1) = span(x), span(y)
    return max(b0 - a1, a0 - b1) > decl.clear.value


def _swing_stroke(node: Built, decl: RigidSweep, units: dict) -> float:
    """A swing's bisection bound (G2b): the farthest corner of its moving parts' boxes from its axis, times its turn
    in radians. A cable re-solved at its steps (W1 fix, soundness review 2): the arc at an end the swing moves turns
    with it, its centre at most R further out and its points 2R (its spans' largest radius), so each such end's
    distance from the axis plus 2R reaches too (`_cable_reach`); its line lies between its arcs."""
    about, span, moving = decl.swing
    frame = port_frame(node, about)
    o, n = frame.origin, frame.n

    def out(c) -> float:
        rel = tuple(a - b for a, b in zip(c, o))
        along = sum(a * b for a, b in zip(rel, n))
        return math.sqrt(max(sum(a * a for a in rel) - along * along, 0.0))

    reach = 0.0
    for part in moving:
        box = _unit(units, _unit_of(node, part, decl)).box_at(None)
        lo, hi = box.CornerMin(), box.CornerMax()
        x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
        for c in ((x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)):
            reach = max(reach, out(c))
    for cable in (b for b in decl.belts if _is_cable(b)):
        reach = max(reach, _cable_reach(node, decl, cable, out))
    return reach * math.radians(span)


def _cable_reach(node: Built, decl: RigidSweep, cable, out) -> float:
    """How far from a swing's axis a cable's points reach (`out`: a point's distance from it): each stop the swing
    moves (its way at a step differs from its way at the first), its distance plus twice the cable's largest span
    radius; 0 when the swing moves none."""
    from aicad.cables.kernel.solve import cable_plan, stop_way

    poses = [_step_moves(node, decl, motions) for _, motions in decl.steps]
    radius = max((r for r, _ in cable_plan(node, cable).radii), default=0.0)
    reach = 0.0
    for port in cable.stops:
        first, *rest = (stop_way(node, port, moves) for moves in poses)
        if any(math.dist(first.point, w.point) > 1e-9 or math.dist(first.direction, w.direction) > 1e-12
               for w in rest):
            reach = max(reach, out(first.point) + 2 * radius)
    return reach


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


def _followed(node: Built, decl: RigidSweep, moves: dict, units: dict, travels: dict | None, k: int) -> dict:
    """`moves` with each follower (G2b) at its lowest position at or above its stop at which it clears what it rides
    on (moved by `moves`), found by bisection to `FOLLOW_TOL`; its carried parts with it. Lowest is against gravity,
    the built root's -z (fix round 1): it rises along whichever of ±`along` points up there, and a line square to
    gravity is refused (`bad-gear`: it would never fall back). `travels[name][k]` gets the position, up from where it
    is built."""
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
            while hi - lo > FOLLOW_TOL:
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
                  travels: dict | None = None, rested: list | None = None, across: list | None = None) -> list[Sample]:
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

    A drag chain's pair with its tray (R1 batch 7, `DragChain(tray=)`), moved alike but for the chain's roll (by no
    other motion, or by one slide carrying both: `_same_rigid`), rests at `TRAY_LIFT` throughout, which no bisection
    can prove apart: it is measured once, against the chain's whole sweep (`_Bands.tray_envelope`), and when clear,
    left out of the steps, its `(chain, tray)` paths in `rested` (when given); one that touches the envelope, or that
    another motion moves apart, is swept step by step, to name where. A chain's pair with one of its mounts (W1 Task
    9b, `DragChain.mounts`: a part jointed to a bracket port) likewise, against the chain's whole sweep from that
    bracket (`_mounted`), its `(chain, mount)` paths in `rested`."""
    if not decl.steps or not decl.pairs:
        raise ModelError(f"{decl.label} has no {'steps' if not decl.steps else 'pairs'} to sweep: a check that "
                         f"measures nothing proves nothing", path=node.part.path, code="bad-check-args",
                         source=decl.source)
    groups = [(_unit_of(node, a, decl), _unit_of(node, b, decl)) for a, b in decl.pairs]
    units: dict[int, _Unit] = {}
    bands = _Bands(node, decl) if bands is None else bands  # G2b: belts re-solved at every step and probe
    axis = _node_axis(node)
    if decl.swing is not None:  # G2b: a swing's points move at most its reach x its turn
        decl = dataclasses.replace(decl, stroke=_swing_stroke(node, decl, units))
    if decl.planar is not None:  # the folding chair: each link's points move at most w x reach + s
        decl = dataclasses.replace(decl, stroke=_planar_stroke(node, decl, units))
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
    resting = set()  # R1 batch 7: a chain and its tray (W1 Task 9b: or a mount), proved clear at once
    for a, b in groups:
        for x, y in _pairs(a, b):
            on = _rests(node, decl, bands, x, y, steps, units) or _mounted(node, decl, bands, x, y, steps, units)
            if on is not None:
                resting.add((id(x), id(y)))
                if rested is not None:
                    rested.append(on)
    if decl.planar is not None:  # the folding chair: a pair side by side along the normal never meets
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
                scale = decl.stroke * (2.0 if _both_move(node, x, y, moving, bands) else 1.0)
                names = [(n, o.part) for n, o in ((rel(node, x.part), y), (rel(node, y.part), x))
                         if n in bands.belts and _is_cable(bands.belts[n])]
                read = [[(_placed_points(bands, n, moves, ("step", k), "motion"),
                          bands.cleared(n, o, moves, ("step", k))) for n, o in names]
                        for k, (_, moves) in enumerate(steps)]

                def bound(k: int) -> float:  # W1 review fixes: a cable's measured motion, when it outruns its share
                    dt = decl.ts[k + 1] - decl.ts[k]  # W1 fix batch 6: the spans the pair reads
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
                held: list = []
                value, pairs = ux.distance(uy, tx, ty, axis, held)
                value = 0.0 if value <= _EPS else value
                slack = value <= decl.clear.value and _parted_by_slack(ux, uy, tx, ty, decl.slack.value,
                                                                       decl.clear.value, axis, along)
                # only a touch the classifier made (OCCT-045's path) is read again: one the faces' distance found
                # stands, as the divided faces measure it more finely than the whole solids would
                recheck = (functools.partial(_second_reading, ux, uy, tx, ty, decl.clear.value)
                           if held and value <= decl.clear.value and not slack else None)
                values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = value
                touching.setdefault((id(x), id(y)), [False] * len(steps))[k] = (
                    value <= decl.clear.value and not slack)
                per_step[k].append(Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), slack, limit,
                                          recheck))
    _bearing(decl, groups, steps, per_step, values, touching)
    later: dict[int, list[Sample]] = {}  # step k -> the touches found between it and step k + 1
    if continuous:
        for i, (a, b) in enumerate(groups):
            if i < len(decl.engaged) and decl.engaged[i] is not None:
                continue  # a meshing pair keeps its sampled steps (G2a)
            for x, y in _pairs(a, b):
                key = (id(x), id(y))
                if key in whole or key not in values:
                    continue
                probe = _probe(node, decl, None if rel(node, x.part) in bands else _unit(units, x),
                               None if rel(node, y.part) in bands else _unit(units, y), x, y, axis, bands, units)
                both = _both_move(node, x, y, moving, bands)
                found = _refine(decl, probe, values[key], touching.get(key, [False] * len(steps)),
                                _refines(node, x, y, turning), both, _cable_motion(node, decl, bands, x, y, units),
                                _chain_bound(node, decl, bands, x, y, units), getattr(probe, "swept", None))
                if found is not None:
                    later.setdefault(found[0], []).append(found[1])
    return [s for k in range(len(steps)) for s in (*per_step[k], *later.get(k, ()))]


BEAR = 1.0  # mm: a `bears` pair this close at its bearing pose bears there (a stop pad modelled clear of its rail)


def _bearing(decl: RigidSweep, groups: list, steps: list, per_step: list, values: dict, touching: dict) -> None:
    """`RigidSweep.bears`' pairs (a linkage's stop and its rail) read as they bear: where one touches (or is within
    `BEAR`) in the run of
    samples from the range's first step, or to its last (its bearing pose), those samples are dropped and their
    distances read as apart, so the continuous refine never bisects into the pose either (the interval next to the
    run included). A touch anywhere else stands."""
    n = len(steps)
    for i, (a, b) in enumerate(groups):
        if i not in decl.bears:
            continue
        for x, y in _pairs(a, b):
            key = (id(x), id(y))
            touch, near = touching.get(key), values.get(key)
            if not touch and not near:
                continue

            def bears(k):  # touching, or a stop modelled a hair clear of what it bears on
                return bool((touch and touch[k]) or (near and near[k] <= BEAR))

            ends = set()
            k = 0
            while k < n and bears(k):
                ends.add(k)
                k += 1
            k = n - 1
            while k >= 0 and bears(k):
                ends.add(k)
                k -= 1
            for k in ends:
                per_step[k] = [s for s in per_step[k] if (s.a, s.b) != (x.part.path, y.part.path)]
                if near:
                    near[k] = math.inf
                if touch:
                    touch[k] = False


def _rests(node: Built, decl: RigidSweep, bands: _Bands, x: Built, y: Built, steps: list,
           units: dict) -> tuple[str, str] | None:
    """`(chain path, tray path)` when `x`, `y` are a drag chain and its tray (R1 batch 7), moved alike at every step
    but for the chain's own slide's roll (`_same_rigid`: a slide carrying both, or none), and the tray clear of the
    chain's whole sweep lifted `TRAY_LIFT` off it (`_Bands.tray_envelope`); else None (swept step by step)."""
    from aicad.kernel.chains import is_chain

    for chain, tray in ((x, y), (y, x)):
        t = getattr(chain.part, "tray", None) if is_chain(chain.part) else None
        if t is None or not _within(tray.part.path, t):
            continue
        kc, kt = rel(node, chain.part), rel(node, tray.part)
        if kc not in bands.chains:
            return None
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = bands.chain_place(kc, moves, ("step", k))
            except _BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            if not _same_rigid(rigid, _rigid_of(bands, moves, kt)):
                return None  # another motion moves one of them apart from the other: swept step by step
            qs.append(q)
        envelope = bands.tray_envelope(kc, min(qs), max(qs))
        lift = gp_Trsf()
        from aicad.kernel.chains import up_from_tray

        lift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(chain))))
        value, _ = envelope.distance(_unit(units, tray), lift, None, _node_axis(node))
        return (chain.part.path, tray.part.path) if value > decl.clear.value else None
    return None


def _mount_of(chain, part) -> str | None:
    """The bracket ("fixed" or "moving") `part` is a mount of when `chain` is a drag chain and the joint graph ties
    `part` to that bracket's port (W1 Task 9b, `DragChain.mounts`), else None."""
    from aicad.kernel.chains import is_chain

    if not is_chain(chain):
        return None
    return next((end for end, p in chain.mounts if p is part), None)


def _touched_end(chain: Built, part: Built) -> str | None:
    """W1 fix batch 5 (cable-probe b: a riser placed by .at() under the moving bracket, 0.01mm from the chain's end,
    cost its sweep 10,350 chain rebuilds): the bracket ("fixed" or "moving") whose box (`kernel.chains.bracket_box`,
    the chain's section at the port, grown `MOUNT_TOUCH`) the placed `part` touches as built, else None."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.kernel.chains import bracket_box

    shape = part.shape
    if shape is None or shape.IsNull():
        return None
    mine = Bnd_Box()
    BRepBndLib.Add_s(shape, mine)
    for end in ("moving", "fixed"):
        lo, hi = bracket_box(chain.part, end)
        box = BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
        if chain.placement is not None:
            box = box.Moved(TopLoc_Location(chain.placement))
        near = Bnd_Box()
        BRepBndLib.Add_s(box, near)
        if mine.IsOut(near):
            continue
        # the box (a solid) second: a part reaching into it reads 0; a box wholly inside one of the part's solids
        # does not (OCCT-052: a compound's solids are not read), so that part is swept as any part
        found = BRepExtrema_DistShapeShape(shape, box)
        if found.IsDone() and (found.InnerSolution() or found.Value() <= _EPS):
            return end
    return None


def _mount_end(chain: Built, part: Built) -> tuple[str, str] | None:
    """`(end, how)` when `part` is a mount of the drag chain `chain` (placed units): jointed to its `end` bracket's
    port (`DragChain.mounts`, how "jointed"), else touching that bracket's box as built (`_touched_end`, how
    "touching"); None for any other pair, and for a cable or belt, which bends and is no mount (W1 fix batch 7, the
    fix 5-6 re-review's I1: a cable touching the fixed bracket's box was proved once as built and never swept, so
    turns passed it 943mm3 into the chain; nothing sits on one either, `parts.cable_checks.jointed`). Either is
    proved once from its bracket only while it moves with it at every step (`_mounted`): a mount the bracket does not
    carry is swept as any part, and so is every cable and belt."""
    from aicad.kernel.chains import is_chain

    if not is_chain(chain.part) or part.part.kind == "assembly" or is_chain(part.part):
        return None
    if has(part.part, "belt") or _is_cable(part.part):
        return None
    end = _mount_of(chain.part, part.part)
    if end is not None:
        return end, "jointed"
    tray = getattr(chain.part, "tray", None)
    if tray is not None and _within(part.part.path, tray):
        return None  # its tray, which it rests on (`_rests`)
    end = _touched_end(chain, part)
    return None if end is None else (end, "touching")


def _built_at(node: Built, path: str) -> Built | None:
    """The unit below `node` at the full `path` (a sample's names), else None."""
    return next((b for b in _walk(node) if b.part.path == path), None)


def _mounted(node: Built, decl: RigidSweep, bands: _Bands, x: Built, y: Built, steps: list,
             units: dict) -> tuple[str, str] | None:
    """`(chain path, mount path)` when `x`, `y` are a drag chain and one of its mounts (W1 Task 9b: a part jointed to
    its bracket port; W1 fix batch 5, `_mount_end`: or touching its bracket's box as built), the mount moved as its
    bracket at every step (a fixed bracket's with the chain's rigid move, a moving one's with that and its slide's
    travel along the runs) and clear of the chain's whole sweep from that bracket (`_Bands.bracket_envelope`):
    proved once, left out of the steps, as a chain's tray is (`_rests`). A riser on its port is 0.01mm from the
    chain's end at every step, which no bisection can prove apart (Decision 30's 223s router; cable-probe b's 10,305
    chain rebuilds, its riser placed by .at()). Else None: swept step by step (a mount that reaches under or over its
    run, or that another motion moves; W1 fix batch 7: a cable or belt, never a mount, and a band the sweep re-solves,
    which `_rigid_of` never moves as its bracket)."""
    from aicad.kernel.chains import runs_along

    for chain, mount in ((x, y), (y, x)):
        key = (id(chain.part), id(mount.part))
        if key not in bands.mount_ends:  # W1 fix batch 5: jointed to a bracket's port, or touching its box
            bands.mount_ends[key] = _mount_end(chain, mount)
        if bands.mount_ends[key] is None:
            continue
        end = bands.mount_ends[key][0]
        kc, km = rel(node, chain.part), rel(node, mount.part)
        if kc not in bands.chains:
            return None
        built = bands.chains[kc]
        run, at = runs_along(built), chain.part.place.value
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = bands.chain_place(kc, moves, ("step", k))
            except _BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            want = rigid
            if end == "moving":  # the moving bracket goes on along the runs as its slide moves it
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                want = shift if rigid is None else rigid.Multiplied(shift)
            if not _same_rigid(want, _rigid_of(bands, moves, km)):
                return None  # the mount is not moved as its bracket: swept step by step
            qs.append(q)
        envelope = bands.bracket_envelope(kc, min(qs), max(qs), end)
        value, _ = envelope.distance(_unit(units, mount), None, None, _node_axis(node))
        return (chain.part.path, mount.part.path) if value > decl.clear.value else None
    return None


def _mount_hint(node: Built, bad) -> str:
    """W1 Task 9b: a failure between a drag chain and one of its mounts says what a mount may be; "" for any other."""
    for c, m in ((bad.a, bad.b), (bad.b, bad.a)):
        chain, mount = _built_at(node, c), _built_at(node, m)
        found = None if chain is None or mount is None else _mount_end(chain, mount)
        if found is not None:
            end, how = found
            why = f"jointed to its {end} bracket" if how == "jointed" else f"touching its {end} bracket as built"
            return (f"; {short_name(mount.part)} is {short_name(chain.part)}'s mount ({why}): a mount stands beyond "
                    f"the bracket's port (the chain stops 0.01mm short of it) and moves with it; one that reaches "
                    f"under or over the chain, or that another motion moves, is swept as any part")
    return ""


def _rest_words(node: Built, chain: str, other: str) -> str:
    """How a pass names a drag chain's pair proved clear at once (`rested`): its tray it rests on (R1 batch 7), or a
    mount (W1 Task 9b) that holds its bracket."""
    c, o = _by_path(node, chain), _by_path(node, other)
    if _on_tray(node, chain, other) is None:
        bc, bo = _built_at(node, chain), _built_at(node, other)
        found = None if bc is None or bo is None else _mount_end(bc, bo)
        if found is not None:
            return (f"; {short_name(o)} holds {short_name(c)}'s {found[0]} bracket, clear of the chain's whole sweep "
                    f"past it (measured once)")
    return f"; {short_name(c)} rests on its tray {short_name(o)}, clear of it but for that (the chain's whole sweep, " \
           f"measured once)"


_RESOLVED = object()  # `_rigid_of`: a band the sweep re-solves, which moves rigidly with nothing


def _rigid_of(bands: _Bands, moves: dict, key: str):
    """The rigid transform a step's `moves` give the unit at `key` (None: where it is built), for `_same_rigid`; but
    `_RESOLVED` for a band the sweep re-solves (a cable or belt in `bands.belts`), whose None in `moves` says it has
    no transform, not that it stays where it is built (W1 fix batch 7, the fix 5-6 re-review's I1: a cable touching a
    still bracket's box was read as moving with it, proved once as built and never swept)."""
    return _RESOLVED if key in bands.belts else moves.get(key)


def _same_rigid(a, b) -> bool:
    """Whether two rigid transforms (None: as built) move alike, within 1e-9 (review of R1 batch 7: a chain and its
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
    # R1 batch 9 (W1 feasibility): its sub-assemblies too, so a port one of them owns moves with it
    found = _unit_of(node, part, decl)
    nested = [rel(node, b.part) for b in _walk(found) if b is not found and b.part.kind == "assembly"]
    return [key, *nested, *(rel(node, b.part) for b in units(found).values())]


def _step_moves(node: Built, decl: RigidSweep, motions) -> dict:
    """One step's motions as world transforms, by path below `node` (A1) (`_motion_trsf`; a carried part's in its
    carrier's frame). A sub-assembly's move is its units' too (`_leaf_keys`), but for a unit with a motion of its
    own, the deepest moved sub-assembly's above it (final review M8: `combine` folds each ancestor's motion into a
    sub-assembly's own, so the deepest is complete; the first listed dropped a nested head's shift in one list order).
    Every unit moved is resolved below `node`, a carried one as well as its carrier (A1 final fixes): one that is not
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
    """A step's moves (`_step_moves`): each unit's world transform by path, and `rolls` (R1 batch 7): each drag
    chain's `(rigid transform or None, its moving end's travel, a world vector)`, which a sweep re-solves the chain
    at (`_Bands.placed`); its transform here moves it rigidly by its bend's (half) motion, for a reader that moves
    units rigidly."""

    rolls: dict = {}

    def copied(self) -> "_Moves":
        out = _Moves(self)
        out.rolls = dict(self.rolls)
        return out


def _rolled(node: Built, motion, frame) -> tuple | None:
    """`(rigid, travel)` of a motion holding a `Roll` (R1 batch 7, a drag chain's): the transform of its other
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
    """After-probe P2 (D1 final fixes): `still`, a part that did not move at `label`, whose box as built lies within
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
    belt or cable the stroke re-solves (`decl.belts`) is no still part (W1 fix batch 6: "cable does not move ...; if it
    rides on carriage, list it in carried=", of a cable the carriage drags)."""
    if decl.between is None:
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
    """W1 fix batch 4 (the after-probe's smaller frictions): a failing pair with a cable says what to do with the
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


def _on_tray(node: Built, a: str, b: str) -> tuple[str, str] | None:
    """`(chain path, tray path)` when a sample's pair (`a`, `b`: full paths) is a drag chain and its tray (or one of
    its parts), else None."""
    from aicad.kernel.chains import is_chain

    for c, t in ((a, b), (b, a)):
        chain = _by_path(node, c)
        tray = getattr(chain, "tray", None) if is_chain(chain) else None
        if tray is not None and _within(t, tray):
            return c, t
    return None


def _tray_hint(node: Built, decl: RigidSweep, bad) -> str:
    """R1 batch 7: a stroke's failure between a drag chain with no tray and a still part, met at the chain's
    underside (within `TRAY_HINT` of it), says that a part its lower run rests on by design is its tray
    (`DragChain(tray=)`), never rides= (the carriage's); "" for any other failure."""
    from aicad.kernel.chains import is_chain

    pair = _still_and_mover(node, decl, bad)
    if pair is None or not is_chain(pair[1].part) or getattr(pair[1].part, "tray", None) is not None:
        return ""
    still, chain = pair
    if chain.to_local(bad.location)[2] > TRAY_HINT:
        return ""
    name = short_name(still.part)
    return (f"; if its lower run rests on {name} by design, give the chain tray=self.{name} (DragChain(..., "
            f"tray=...)): its lower run may touch it, nothing else")


TRAY_HINT = 1.0  # mm: a contact this close to a drag chain's underside may be its lower run on its tray
# a sweep's clash of two parts its `fix` is not for (`RigidSweep.fix_for`: a train's own advice is for its members)
PLAIN_TOUCH = "move one clear of the other there, or reshape one, so they stay apart over the whole sweep"


def _rolled_chains(decl: RigidSweep) -> list:
    """The drag chains a sweep's steps roll (R1 batch 7: a `Roll` among a unit's motions), once each, in order."""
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
    rested: list = []  # R1 batch 7: a drag chain and its tray, proved clear at once
    across: list = []  # the folding chair: a linkage's pairs side by side along its plane's normal
    samples = sweep_samples(node, decl, skipped, prune=True, between=between, bands=bands, travels=travels,
                            rested=rested, across=across)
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
        hint = _tray_hint(node, decl, bad) or _mount_hint(node, bad)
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
    # G2b: the bands deformed with the stroke; R1: the chains; W1 fix batch 3: the cables a slide here bends
    bent = getattr(decl, "bent", None)
    deformed = [*(decl.belts if bent is None else bent), *_rolled_chains(decl)]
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
    if across:  # the chair's review: these were counted as skipped by their moved boxes, the wrong reason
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
    total = len({(s.a, s.b) for s in samples} - set(between)) + len(skipped) + len(between) + len(across)
    far = (f"; {len(skipped)} of {total} pairs skipped, their moved boxes more than {SWEEP_MARGIN:g}mm apart at "
           f"every step" if skipped else "") + (f"; {bisected}" if between else "")
    # review of batch 7: a chain on its tray swept step by step reads TRAY_LIFT, the lift the check gives it, which
    # is no clearance: it is named resting, and the closest reading is the next pair's
    trays = {pair: _on_tray(node, *pair) for pair in {(s.a, s.b) for s in samples}}
    lying = [s for s in samples if trays[(s.a, s.b)] is not None and id(s) not in disputed
             and s.distance <= TRAY_LIFT + 1e-6]
    for s in lying:
        note = (f"; {short_name(_by_path(node, trays[(s.a, s.b)][0]))} rests on its tray "
                f"{short_name(_by_path(node, trays[(s.a, s.b)][1]))}, clear of it but for that (swept step by step)")
        if note not in rests:
            rests += note
    pool = [s for s in samples if s not in lying]
    if not pool:  # only the chain on its tray came within the margin
        return _result(node, decl, PASS, f"clear at {span}" + far + rests + said, None, expected)
    near = min(pool, key=lambda s: disputed[id(s)][1] if id(s) in disputed else s.distance)
    near_d = disputed[id(near)][1] if id(near) in disputed else near.distance
    if trays[(near.a, near.b)] is not None and id(near) not in disputed:
        near_d = near.distance - TRAY_LIFT  # read with the chain lifted off its tray: at least this apart
    touching = sum(s.slack for s in samples)
    if touching:
        message = (f"touching within the {decl.slack} slack at {span}: {touching} of {len(samples)} pair samples "
                   f"touch, each parted by a {decl.slack} shift (the solids' own error), first {near.a} and "
                   f"{near.b} at {near.label}")
    else:
        message = f"clear at {span}; closest {_closest_text(decl, near, near_d)}"
        if trays[(near.a, near.b)] is not None and id(near) not in disputed:
            message += f" (the chain over its tray: read {TRAY_LIFT * mm} lifted off it, less that)"
    return _result(node, decl, PASS, message + far + rests + said, near_d * mm, expected,
                   location=None if id(near) in disputed else near.location)


def _all_pairs(n: int, across: list) -> str:
    """`"all 4 pairs stay"`, `"the other pair stays"` (when `across` pairs were proved apart along a linkage's
    normal), ...: the subject of a pass whose pairs were all skipped."""
    other = "other " if across else ""
    return f"the {other or 'one '}pair stays" if n == 1 else f"all {n} {other}pairs stay"


def _closest_text(decl: RigidSweep, near: Sample, d: float) -> str:
    """A pass's closest reading, `"a and b, 2mm at <label>"`; an allowed pair's (R1 `allow=`, measured with the part
    moved `depth` away: its margin to the allowed depth) says how deep the cutter enters, or how far it stays off
    (batch 7, T11 (a): "closest y.spoil and z.cutter, 1mm" read as clearance with the cutter 1mm into the board)."""
    entered = next(((c, p, depth) for c, p, depth in decl.allow if (_within(near.a, c) and _within(near.b, p))
                    or (_within(near.b, c) and _within(near.a, p))), None)
    if entered is None:
        return f"{near.a} and {near.b}, {d * mm} at {near.label}"
    c, p, depth = entered
    into = depth - d
    if into > _EPS:
        return (f"{near.a} and {near.b}: {short_name(c)} enters {short_name(p)} {into * mm} of its {depth * mm} "
                f"allowed, at {near.label}")
    return f"{near.a} and {near.b}, {max(-into, 0.0) * mm} at {near.label} (its {depth * mm} allowed into it unused)"
