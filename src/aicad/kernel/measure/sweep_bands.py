"""A sweep's flexible bodies (`aicad.flexible`): the belts, cables and members a check lists and every rolled body
below its node, each re-solved at each pose by its own kernel re-solver (`FlexibleBody`), and refused
when one breaks. Split out of `measure.sweep`, which re-exports these names."""
import math

import numpy as np

from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from aicad.checks import RigidSweep
from aicad.core.part import port_origin
from aicad.kernel.common import bnd_box
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.measure.distance import _Pieces, _Unit, _unit
from aicad import flexible
from aicad.mechanism.member import Hoop, bound
from aicad.kernel.units import rel, units


MEMBER_SAFETY = 1.5  # a member's ends' measured moves between steps are taken this many times over (as a cable's,
# `sweep.MOTION_SAFETY`): a step's chord falls short of its arc


def _turned(was, now) -> float:
    """The angle (deg) between a span's direction as built and at a step (0 for a span under 1e-6mm either time)."""
    if was.length < 1e-6 or now.length < 1e-6:
        return 0.0
    dot = was.direction[0] * now.direction[0] + was.direction[1] * now.direction[1]
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


class _BandBroken(Exception):
    """A re-solved belt that cannot be where a step puts its clamps and wraps (G2b Task 6 fix round 1 I2), or a rolled
    body a step takes past its range (a drag chain's moving end past its stroke): the stroke fails at `label` with `message`
    (and `code`, `bad-belt` for a path that cannot be solved; `expected`, what was expected)."""

    def __init__(self, label: str, message: str, code: str | None = None, expected: str | None = None):
        super().__init__(message)
        self.label, self.message, self.code, self.expected = label, message, code, expected


STROKE_BELT_FIX = "shorten the stroke (Slide range=, turns over=) or move the pulley"


def band_scale(bands, decl, kx, ky, moving: set, rates: dict | None = None) -> float:
    """The bisection's bound per unit t for a pair with a band (`sweep._pair_scale`): the sweep's largest,
    doubled when both move or one is a band, as before. A member (E4) its own share instead (`_Bands.member_rate`),
    the other its own: a band's doubled (as before), a moving unit's its rate (E1 `rates`) or the sweep's largest."""
    stroke = decl.stroke
    members = bands.members if isinstance(bands, _Bands) else {}
    if kx not in members and ky not in members:
        return stroke * (2.0 if (kx in moving and ky in moving) or kx in bands or ky in bands else 1.0)
    share = 0.0
    for k in (kx, ky):
        if k in members:
            share += bands.member_rate(k, decl, rates, moving)
        elif k in bands:
            share += 2.0 * stroke
        elif rates is not None and k in rates:
            share += rates[k]
        elif k in moving:
            share += stroke
    return share


def _xyz(p) -> tuple:
    return p.X(), p.Y(), p.Z()


def _corners_of(box) -> tuple:
    return _xyz(box.CornerMin()), _xyz(box.CornerMax())


GOLDEN = 18  # golden-section steps of `_segment_boxes`: the interval left 0.618^18 = 1.7e-4 of the segment (a 150mm
# spring's bound 0.03mm under its least, taken off)


def _segment_box(a, b, lo, hi) -> float:
    """A lower bound on the distance (mm) from the segment `a` to `b` to the box `lo`..`hi` (`_segment_boxes`)."""
    return float(_segment_boxes(a, b, np.array([lo], dtype=float), np.array([hi], dtype=float))[0])


def _segment_boxes(a, b, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """A lower bound on the distance (mm) from the segment `a` to `b` to each box `lo[i]`..`hi[i]` ((n, 3) arrays): a
    point's distance from a box is convex along the segment, so a golden-section search finds its least to within the
    segment's length times the interval left, which is taken off. All the boxes at once."""
    a, d = np.asarray(a, dtype=float), np.asarray(b, dtype=float) - np.asarray(a, dtype=float)

    def at(s: np.ndarray) -> np.ndarray:
        p = a + s[:, None] * d
        return np.sqrt((np.maximum(np.maximum(lo - p, p - hi), 0.0) ** 2).sum(axis=1))

    g, n = (math.sqrt(5) - 1) / 2, len(lo)
    s0, s1 = np.zeros(n), np.ones(n)
    m0, m1 = s1 - g * (s1 - s0), s0 + g * (s1 - s0)
    f0, f1 = at(m0), at(m1)
    for _ in range(GOLDEN):
        left = f0 <= f1  # the least lies in [s0, m1]: m1 the new s1, m0 the new m1
        s1, s0 = np.where(left, m1, s1), np.where(left, s0, m0)
        m0, m1 = np.where(left, s1 - g * (s1 - s0), m1), np.where(left, m0, s0 + g * (s1 - s0))
        f0, f1 = np.where(left, at(m0), f1), np.where(left, f0, at(m1))
    ends = np.minimum(at(np.zeros(n)), at(np.ones(n)))
    return np.minimum(np.minimum(f0, f1), ends) - math.sqrt(float(d @ d)) * (s1 - s0)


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
    over all of them, as one stroke's.

    Each body is re-solved by its kind's re-solver (`aicad.flexible.body`): the belts, cables and members
    `RigidSweep.belts` lists (held), and every rolled body below the node (`rolled`: a drag chain its slide rolls),
    placed where its roll puts it (`place`). `store` is the shared store a re-solver keeps its own memos in, `own` this
    sweep's."""

    def __init__(self, node: Built, decl: RigidSweep, shared: dict | None = None, hold: bool = True):
        # `hold` False (`reach(at=)`): a pose, not a stroke, so the open length is not held
        self.node, self.decl, self.belts, self.hold = node, decl, {rel(node, b): b for b in decl.belts}, hold
        # E4: the members, by their re-solver (`aicad.flexible.MEMBER`), never a trait read here
        self.members = {k: b for k, b in self.belts.items() if flexible.of(b) == flexible.MEMBER}
        store = {} if shared is None else shared
        if "rolled" not in store:  # every rolled body below the node, by path: re-solved too
            store["rolled"] = {k: b for k, b in units(node).items() if flexible.rolled(b.part)}
        self.rolled, self.store, self.own = store["rolled"], store, {}
        self._memo: dict = {}
        self.ends: dict = {}  # (name, key) -> a held body's ends there, as its re-solver records them (a member's)
        self._solid_boxes: dict = {}  # E4 (`far`): id(_Unit) -> (it, its solids' boxes' corners)
        self._solved: dict = {}
        self._plans: dict = {}  # W1: each cable's plan, read once as built
        self._holders: dict = {}  # id(cable) -> (cable, what moves its body: `kernel.crossings.holders`)
        self.allowed: dict = {}  # R1 (`_allowed`): (id(x part), id(y part)) -> (side, shift) or None
        self.lifts: dict = {}  # (`_lift`): the same, for a rolled body and a part it rests on
        self._pipes = store.setdefault("pipes", {})  # W3 speed pass: (piece, radius) -> its pipe (`cable_shape`)
        self._piece_units = store.setdefault("piece_units", {})  # id(pipe) -> (pipe, cable, its _Unit)
        self._whole = store.setdefault("whole", set())  # the ids of the bands carried whole (`whole`)
        self._shapes = store.setdefault("shapes", {})  # (belt path, owners' moves less the first's) -> [its
        # translation, the Solved, its _Unit or None until asked]
        self._built = store.setdefault("built", {})  # belt path -> its open length as built
        self._range = store.setdefault("range", {})  # belt path -> [shortest, longest] open length so far, as built

    def __contains__(self, name) -> bool:
        return name in self.belts or name in self.rolled

    def lifted(self, follows: set) -> set:
        """The members (E4) a port of which is on a unit of `follows` (a follower's moving parts, by path): a sweep's
        probe solves the followers at its t for their pairs, as for the followers' own."""
        return {k for k, m in self.members.items() if any(rel(self.node, port_origin(p).owner) in follows
                                                          for p in m.ends)}


    def place(self, name: str, moves: dict, key) -> tuple[float, gp_Trsf | None]:
        """The rolled body `name`'s place at `moves` and its rigid transform (`FlexibleBody.place`)."""
        return flexible.body(self.rolled[name].part).place(self, name, moves, key)

    def _label(self, key) -> str:
        kind, at = key
        return self.decl.steps[at][0] if kind == "step" else self.decl.between(at)[0]

    def whole(self, unit) -> bool:
        """Whether `unit` is a held body's band as built, carried whole (`placed`): one unit at every pose, as a
        rigid part's is."""
        return id(unit) in self._whole

    def carried(self, name: str, moves: dict) -> gp_Trsf | None:
        """The one transform `moves` gives every holder of the held body `name`, when it turns them all alike (a
        belt and both its pulleys on an arm that swings): the body is then where it is built, moved with them, so it
        is not solved again there (sweep speed, issue #29: its band was solved turned at every step and probe, and
        refused by a plane a rounding off). None for any other moves; holders shifted alike are `_signature`'s."""
        belt = self.belts.get(name)
        body = None if belt is None else flexible.body(belt)
        if body is None or not body.shared:
            return None
        found = [moves.get(rel(self.node, part)) for part in body.holders(self, belt)]
        first = found[0] if found else None
        if first is None or all(abs(first.Value(i, j) - (1.0 if i == j else 0.0)) <= 1e-12
                                for i in (1, 2, 3) for j in (1, 2, 3)):
            return None
        for other in found[1:]:
            if other is None or any(abs(first.Value(i, j) - other.Value(i, j)) > 1e-9
                                    for i in (1, 2, 3) for j in (1, 2, 3, 4)):
                return None
        return first

    def kept(self, name: str, moves: dict) -> bool:
        """Whether `moves` leave the held body `name` as built though they move its holders, by its re-solver
        (`FlexibleBody.kept`: a belt whose pulleys only spin about their own axes, W2 §2.4)."""
        belt = self.belts.get(name)
        body = None if belt is None else flexible.body(belt)
        return body is not None and body.kept(self, belt, moves)

    def solved(self, name: str, moves: dict, key):
        """The held body `name` solved at `moves` (`key` names the step or probe), checked, by its re-solver
        (`FlexibleBody.solve`: a belt's band, `kernel.belts.BeltBody`; a cable's spans under its plan,
        `cables.kernel.solve.CableBody`; a member's state between its ends, `kernel.member_body.MemberBody`). One
        its holders all turn alike (`carried`), or that its moves leave as built (`kept`), is its solve as built."""
        if (name, key) not in self._solved:
            if self.carried(name, moves) is not None or self.kept(name, moves):
                moves = {}
            self._solved[(name, key)] = flexible.body(self.belts[name]).solve(self, name, moves, key)
        return self._solved[(name, key)]

    def first_broken(self, steps: list) -> tuple[int, "_BandBroken"] | None:
        """The first step (`(index, _BandBroken)`) at which a belt cannot be, or a rolled body is past its range, in
        stroke order, else None."""
        for k, (_, moves) in enumerate(steps):
            try:
                for name in self.belts:
                    self.solved(name, moves, ("step", k))
                for name in getattr(moves, "rolls", {}):
                    if name in self.rolled:
                        self.place(name, moves, ("step", k))
            except _BandBroken as broke:
                return k, broke
        return None

    def _signature(self, belt, moves: dict) -> tuple | None:
        """`(each owner's translation less the first's, the first's)` for the belt's wraps and clamps' owners at
        `moves`, rounded to 1e-9mm; None when one of them turns (only a translation moves a solve rigidly). Its
        holders are its re-solver's (`FlexibleBody.holders`). A cable's (W1): what holds its ends and clips, and each chain it
        rides, its moving bracket one more (the chain's own move and its slide's travel, `moves.rolls`); and those of
        each cable it lies over (`kernel.crossings.holders`)."""
        found = []
        holders = flexible.body(belt).holders(self, belt)
        rolls = getattr(moves, "rolls", {})
        for part in holders:  # what holds each clamp, as it moves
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
        """How far `moves` puts the belt or cable `name` from the solve `solved` gives it there: one
        solved before at the same moves up to a common translation is that solve, unmoved (`placed` moves its unit
        by this); (0, 0, 0) for its own."""
        sig = self._signature(self.belts[name], moves)
        entry = None if sig is None else self._shapes.get((name, sig[0]))
        return (0.0, 0.0, 0.0) if entry is None else tuple(a - b for a, b in zip(sig[1], entry[0]))

    def cleared(self, name: str, part, moves: dict, key) -> frozenset:
        """The indices of the held body `name`'s pieces at `moves` (`key` names the pose) a sweep leaves out of its
        pair with `part` (`_pair_units`), by its re-solver (`FlexibleBody.cleared`: a cable's spans cables_ok's clear
        reads against a stop's part, `cables.kernel.solve.CableBody`; a member's items that sit on `part` by design,
        `kernel.member_body.MemberBody`); empty for any other body or part."""
        belt = self.belts.get(name)
        body = None if belt is None else flexible.body(belt)
        return frozenset() if body is None else body.cleared(self, name, part, moves, key)

    def far(self, units: dict, x: Built, y: Built, moves: dict, key) -> float:
        """A lower bound on the distance of a pair of a member and a rigid unit at `moves` (`key` names the pose),
        made of no solid (the lamp's sweep made its springs' solids at every probe): the member's points lie within
        its `reach` of the segment between its ends (`MemberState.reach`), so the segment's distance from the other
        unit's solids' boxes (which hold them, inside too: a coil sunk in a block reads 0; the segment taken back to
        where the unit is placed, as `_pair_units` moves it, so no box is turned and grown) less `reach`; 0 for any
        other pair."""
        kx, ky = rel(self.node, x.part), rel(self.node, y.part)
        for k, ko, other in ((kx, ky, y), (ky, kx, x)):
            if k in self.members and ko not in self:
                state = self.solved(k, moves, key)
                tx, ty = (None, moves.get(ko)) if other is y else (moves.get(ko), None)
                tx, ty = _lift(self, x, y, *_allowed(self, x, y, tx, ty))
                t = ty if other is y else tx
                back = None if t is None else t.Inverted()
                a, b = (e.point if back is None else _xyz(gp_Pnt(*e.point).Transformed(back))
                        for e in self.ends[(k, key)])
                unit = _unit(units, other)
                if id(unit) not in self._solid_boxes:
                    boxes = [_corners_of(box) for box in map(bnd_box, unit.solids) if not box.IsVoid()]
                    self._solid_boxes[id(unit)] = (unit, np.array([lo for lo, _ in boxes], dtype=float).reshape(-1, 3),
                                                  np.array([hi for _, hi in boxes], dtype=float).reshape(-1, 3))
                _, lo, hi = self._solid_boxes[id(unit)]
                if not len(lo):
                    return 0.0
                return max(float(_segment_boxes(a, b, lo, hi).min()) - state.reach, 0.0)
        return 0.0

    def member_rate(self, name: str, decl, rates: dict | None = None, moving: set = frozenset()) -> float:
        """The most any point of the member `name` moves per unit t, read over the steps solved (the pair's boxes
        read them first): each end's speed (its largest move between two steps over their t, `MEMBER_SAFETY` times
        over, as its port may lie off its owner's box and a step's chord falls short of its arc; never under its ends'
        owners' own rates, E1 `rates`, an owner that moves with none the sweep's largest, or with no rates at all the
        sweep's largest) times `member.bound` (the line between its ends turning), plus each end's axis turning (its
        largest turn between steps over t, as much over) times its loop's largest radius (a loop's plane holds its
        pin's axis, turning about its centre, which the line alone places)."""
        steps = [(k, self.ends.get((name, ("step", k)))) for k in range(len(decl.steps))]
        known = [(decl.ts[k], e) for k, e in steps if e is not None] if len(decl.ts) == len(decl.steps) else []
        speed, turn = 0.0, 0.0
        for (t0, e0), (t1, e1) in zip(known, known[1:]):
            dt = max(t1 - t0, 1e-12)
            for a, b in zip(e0, e1):
                speed = max(speed, math.dist(a.point, b.point) / dt)
                cos = max(-1.0, min(1.0, sum(x * y for x, y in zip(a.n, b.n))))
                turn = max(turn, math.acos(cos) / dt)
        states = [s for (n, _), s in self._solved.items() if n == name]
        most = max((bound(s) for s in states), default=4.0)
        loop = max((math.hypot(x.outer, x.thickness / 2) for s in states for x in s.shape if isinstance(x, Hoop)),
                   default=0.0)
        floor = decl.stroke
        if rates is not None:
            owners = [rel(self.node, port_origin(p).owner) for p in self.members[name].ends]
            floor = max((rates[k] if k in rates else (decl.stroke if k in moving else 0.0) for k in owners), default=0.0)
        return max(floor, MEMBER_SAFETY * speed) * most + MEMBER_SAFETY * turn * loop

    def placed(self, name: str, moves: dict, key) -> tuple[_Unit, gp_Trsf | None]:
        """The body `name` at `moves` as `(unit, transform)`, its re-solver's (`FlexibleBody`). A held body's
        solve (`unit`): one solved before at the same moves up to a common translation (`shared`) is that unit, moved
        by it (None: not moved); else its own, in the world. A rolled body: built whole where its roll puts it
        (`unit_at` its `place`), moved by any other slide carrying it."""
        if (name, key) in self._memo:
            return self._memo[(name, key)]
        if name in self.rolled and name not in self.belts:
            q, rigid = self.place(name, moves, key)
            self._memo[(name, key)] = (flexible.body(self.rolled[name].part).unit_at(self, name, q), rigid)
            return self._memo[(name, key)]
        belt = self.belts[name]
        body = flexible.body(belt)
        solved = self.solved(name, moves, key)
        turned = self.carried(name, moves)
        if turned is not None or self.kept(name, moves):  # its band as built, moved with its holders (or not)
            entry = self._shapes.get((name, self._signature(belt, {})[0]))
            if entry is not None:
                if entry[2] is None:
                    entry[2] = body.unit(self, name, entry[1])
                self._whole.add(id(entry[2]))  # one unit for every pose, kept by `_shapes`: worth a mesh
                self._memo[(name, key)] = (entry[2], turned)
                return self._memo[(name, key)]
        if not body.shared:
            self._memo[(name, key)] = (body.unit(self, name, solved), None)
            return self._memo[(name, key)]
        sig = self._signature(belt, moves)
        entry = None if sig is None else self._shapes.get((name, sig[0]))
        if entry is None:
            self._memo[(name, key)] = (body.unit(self, name, solved), None)
        else:
            if entry[2] is None:
                entry[2] = body.unit(self, name, entry[1])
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
    spans cables_ok's clear reads against the other (`_Bands.cleared`,: a stop's part, against the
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
    tx, ty = _lift(bands, x, y, tx, ty)
    return ux, uy, tx, ty


def _lift(bands: "_Bands", x: Built, y: Built, tx, ty):
    """A rolled body's pair with a part it rests on by design (`FlexibleBody.lift`: a drag chain's tray) is
    measured with the body moved by its re-solver's transform (the chain lifted off its tray), so resting there is no
    collision and anything deeper is. Memoised per pair on `bands`."""
    memo = getattr(bands, "lifts", None)
    if memo is None:  # a reach pose's stand-in
        return tx, ty
    key = (id(x.part), id(y.part))
    if key not in memo:
        memo[key] = None
        for side, mine, other in (("x", x, y), ("y", y, x)):
            body = flexible.body(mine.part) if flexible.rolled(mine.part) else None
            shift = None if body is None else body.lift(bands, mine, other)
            if shift is not None:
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
    sub-assembly's part (`bed.left`) (R1: `turns(..., allow=)` may name a spoilboard as either)."""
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
