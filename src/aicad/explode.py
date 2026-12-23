"""Exploded-view offsets (X1 spec §2): how far each part of an assembly tree moves, in world mm, so that every part
is pulled off along the straight way its build-order step verified, numbered levels nested through the
sub-assemblies.

The input is plain data, one `ExplodeNode` per assembly (the caller adapts `kernel.build_order.Plan`s and the
`Built` tree): its dotted `path`, its world `rotation` (3x3, rows), its plan's steps in fitting order
(`ExplodeStep`: the child fitted, its `companions`, its `direction`, a unit vector in the assembly's own axes or
None, its `travel` in mm, the `supports` it rests on among the steps fitted before it, its `extent`, its size along
its way off in mm, and the earlier parts it `passes` with the distance that clears each), whether the plan `passed`, its `children` (by name; default: every name the steps and
`flexible` give), which of them are `flexible` (cables, belts), and its `size` (the largest side of its box, mm). `offsets(nodes, factor, depth)` returns
`(offsets, not_exploded)`: a dict of world offset vectors by path, sorted by path, for every node and every child of
one; and a sorted list of `(path, why)` for each child left in place.

**One level.** Step 1, the first fitted, stays put: it is what everything else came off. So does a co-base, a later
step whose `supports` is empty and that passes nothing (it rests on nothing fitted before it: the other feet when one
foot is step 1). Read
in fitting order, the part fitted at r moves `c_r · u_r` from its carrier: of the earlier steps it rides (its
`supports`, whichever way they went unless against its own way, and the parts it `passes` that go its way), the one
furthest along `u_r` (then the furthest), or nothing. It rides with what it stands on, and only that, so a stack of
three along +z (each on the one under it) ends at 0, c and 2c, while feet each on the base alone all sit at one
height, not a staircase; a side plate on a lifted gantry goes up with it, then off sideways, and a part lifted off
the top of one slid off sideways goes sideways with it, then up. A support that went back against the part's own way
is not ridden, and a part neither resting on nor passing over another never adds its offset.
`supports` None (unknown: an older record) rides nothing and still moves. A support no step names (or names only
later, or that does not move: flexible, no way off) adds nothing.

**The shown distance** `c_r` is the true travel cut to what reads: `min(t_r, e_r + gap, max(gap, 0.3 · size))`, with
`gap = max(10mm, 3% of size)`: a part needs to clear itself and a gap, not slide the length of its rail (a carriage's
travel off its rail's end), and no part goes further than about a third of the assembly. `extent` None (unknown)
drops the second term, `size` None drops the third and leaves the gap at 10mm. A part it `passes` (`(name, clear)`:
its swept box meets that part's box, `clear` along its way off takes it past that box as placed) raises `c_r` to
`clear + gap` at least, so a cover is never left around or through the board under it: past the board as placed when
the board stays (or goes another way), past where the board goes when it goes the same way (the cover rides it). The legend and the build-order record keep the true
travel.

**Clear of each other** (`cleared`). The build order proved one thing: a part going straight along its way off meets
none of the parts fitted before it, where they stand, for its `travel`. So a drawn part is clear of an earlier one it
has moved from by that way alone, no further. Any other pair (one carried sideways first, one that comes off in two
moves, past a part held pressed or with the machine in another position (`ExplodeStep.straight` False), a sub-assembly whose own
parts were pulled out towards the next one, a part fitted later that stays put in the way) was never proved, and is
looked at: when the two would be drawn through each other, the later step's part goes on along its way
(`ExplodeStep.push`) until it is past the other.

**Companions** (`joint()` alone) move with their step's part, by the same offset.

**The base.** `build_order(base=)` names the child that stays put (the frame, when a part assembled on the bench goes
on first): every child of that assembly is moved back by the offset the base would have had, so the picture is the
same, seen from the base; a base that would not have moved changes nothing.

**The factor.** Every offset is multiplied by `factor` (>= 0, finite; else `AicadError` `bad-render-args`). At 0
nothing moves; offsets scale linearly with it.

**Nesting.** A sub-assembly is one child at its parent's level and moves whole there. Its own plan's offsets are then
added within it, turned into the world by its world rotation, so a part's world offset is the sum, down its path, of
each level's local offset rotated by that level's assembly: `w(child) = w(node) + R_node · local(child)`. `depth`
(None: every level; 1: the top level only) stops the nesting: an assembly deeper than `depth` moves whole and its
children ride with it, without offsets of their own (and without not-exploded lines: they were not asked for).

**Not moved, and said so:** every child of an assembly with no plan ("no build order") or whose plan failed ("build
order did not pass"); a step whose direction is None, its companions with it ("no way off"); flexible children
("cable or belt", even when a step names them); a child no step names ("no build step"). Such a child still
carries its parent's offset; its own level adds nothing, and nothing rides on it. Step 1's companions are the base
with it, so they stay put unreported even when step 1 is a cable. A part "already off" with another
(`build_order.try_off` gives it its own step, direction None, and lists it as that step's companion) moves as the
companion and is not reported.

**Checked input.** Every node is validated before anything is computed, and a malformed one is `bad-render-args`:
a rotation that is not 3x3 finite numbers, a direction that is not a finite unit vector (within 1e-6), a travel
that is not a finite number >= 0, a step or flexible name missing from an explicit `children`, two nodes at one
path, or a node below another node's path that no node lists as a child.

**Deterministic.** The result depends on the nodes' contents only, never on the order they are given in (a
mapping's values or any iterable), and the dict and list come sorted by path.

Pure Python: never imports OCP or `aicad.kernel`."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from numbers import Integral, Real

from aicad.errors import AicadError

BAD_ARGS_CODE = "bad-render-args"  # as `kernel.render.BAD_ARGS_CODE`; not imported (this module stays pure)
SAME_DIRECTION = 1e-6  # two ways off are the same when every component is within this
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ZERO = (0.0, 0.0, 0.0)

NO_PLAN = "no build order"
FAILED = "build order did not pass"
NO_WAY = "no way off"
FLEXIBLE = "cable or belt"
NO_STEP = "no build step"


@dataclass(frozen=True)
class ExplodeStep:
    """One build step at one level: `part` the child fitted (its name), `companions` the children that come with it,
    `direction` the unit vector it comes off along in the assembly's own axes (None: no verified way off), `travel`
    how far (mm, >= 0) it goes to clear what remains, `supports` the names (parts or companions of earlier steps) it
    rests on and so rides on (`()`: none, a co-base that stays put unless it `passes` something; None: unknown), `extent` its size along its way
    off (mm, >= 0; None: unknown), `passes` `(name, clear)` pairs: the earlier parts its sweep passes and the distance
    (mm) along its way off that clears each as placed (None: unknown), `push` how much further it is shown (mm at
    factor 1) so it isn't drawn through another part (`cleared` sets it), `straight` whether the build order proved
    `travel` clear from its place as built (not in another position, after a first move or past a part held pressed)."""

    part: str
    companions: tuple = ()
    direction: tuple | None = None
    travel: float = 0.0
    supports: tuple | None = None
    extent: float | None = None
    passes: tuple | None = None
    push: float = 0.0
    straight: bool = True


@dataclass(frozen=True)
class ExplodeNode:
    """One assembly: its dotted `path`, its world `rotation` (3x3 rows), its plan's `steps` in fitting order,
    whether the plan `passed` (`steps` is ignored when not, and `has_plan=False` means no plan at all), its
    `children` names (empty: those the steps and `flexible` name), the `flexible` ones (cables, belts), its `size`
    (the largest side of its bounding box, mm; None: unknown, no cap by size) and its `base` (`build_order(base=)`:
    the child that stays put, every other moved by the same amount as it would have; None: step 1)."""

    path: str
    rotation: tuple = IDENTITY
    steps: tuple = ()
    passed: bool = True
    has_plan: bool = True
    children: tuple = ()
    flexible: tuple = ()
    size: float | None = None
    base: str | None = None

    def child_names(self) -> tuple:
        if self.children:
            return tuple(self.children)
        seen = []
        for s in self.steps:
            for name in (s.part, *s.companions):
                if name not in seen:
                    seen.append(name)
        return tuple(seen) + tuple(f for f in self.flexible if f not in seen)


def _bad(message: str) -> AicadError:
    return AicadError(message, code=BAD_ARGS_CODE)


def _real(x) -> bool:
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(float(x))


def _vector(v, what: str) -> tuple:
    if isinstance(v, (str, bytes)) or not isinstance(v, Iterable):
        raise _bad(f"{what} must be three finite numbers, not {v!r}")
    v = tuple(v)
    if len(v) != 3 or not all(_real(c) for c in v):
        raise _bad(f"{what} must be three finite numbers, not {v!r}")
    return tuple(float(c) for c in v)


def _names(names, what: str) -> tuple:
    if isinstance(names, (str, bytes)) or not isinstance(names, Iterable):
        raise _bad(f"{what} must be a tuple of names, not {names!r}")
    names = tuple(names)
    if not all(isinstance(n, str) and n for n in names):
        raise _bad(f"{what} must be a tuple of names, not {names!r}")
    return names


def _passes(passes, what: str) -> tuple | None:
    if passes is None:
        return None
    bad = _bad(f"{what}'s passes must be (name, clear mm) pairs, not {passes!r}")
    if isinstance(passes, (str, bytes)) or not isinstance(passes, Iterable):
        raise bad
    out = []
    for p in passes:
        if isinstance(p, (str, bytes)) or not isinstance(p, Iterable):
            raise bad
        p = tuple(p)
        if len(p) != 2 or not isinstance(p[0], str) or not p[0] or not _real(p[1]):
            raise bad
        out.append((p[0], float(p[1])))
    return tuple(out)


def _checked(node) -> ExplodeNode:
    """`node` validated and normalized (floats, tuples), or `bad-render-args` saying what is wrong."""
    if not isinstance(node, ExplodeNode):
        raise _bad(f"explode: expected an ExplodeNode, not {node!r}")
    if not isinstance(node.path, str) or not node.path:
        raise _bad(f"explode: an assembly's path must be a non-empty string, not {node.path!r}")
    where = node.path
    rot = node.rotation
    if isinstance(rot, (str, bytes)) or not isinstance(rot, Iterable):
        raise _bad(f"{where}: rotation must be 3x3 rows of finite numbers, not {rot!r}")
    rows = tuple(rot)
    if len(rows) != 3:
        raise _bad(f"{where}: rotation must be 3x3 rows of finite numbers, not {rot!r}")
    rows = tuple(_vector(r, f"{where}: a rotation row") for r in rows)
    steps = []
    if isinstance(node.steps, (str, bytes)) or not isinstance(node.steps, Iterable):
        raise _bad(f"{where}: steps must be a tuple of ExplodeSteps, not {node.steps!r}")
    for st in node.steps:
        if not isinstance(st, ExplodeStep) or not isinstance(st.part, str) or not st.part:
            raise _bad(f"{where}: a step must be an ExplodeStep naming its part, not {st!r}")
        what = f"{where}: step {st.part!r}"
        companions = _names(st.companions, f"{what}'s companions")
        u = None
        if st.direction is not None:
            u = _vector(st.direction, f"{what}'s direction")
            if abs(math.sqrt(sum(c * c for c in u)) - 1.0) > SAME_DIRECTION:
                raise _bad(f"{what}'s direction must be a unit vector, not {st.direction!r}")
        if not _real(st.travel) or st.travel < 0:
            raise _bad(f"{what}'s travel must be a finite number >= 0 (mm), not {st.travel!r}")
        supports = None if st.supports is None else _names(st.supports, f"{what}'s supports")
        if st.extent is not None and (not _real(st.extent) or st.extent < 0):
            raise _bad(f"{what}'s extent must be a finite number >= 0 (mm) or None, not {st.extent!r}")
        steps.append(replace(st, companions=companions, direction=u, travel=float(st.travel), supports=supports,
                             extent=None if st.extent is None else float(st.extent), passes=_passes(st.passes, what)))
    children = _names(node.children, f"{where}: children")
    flexible = _names(node.flexible, f"{where}: flexible")
    if children:
        known = set(children)
        for st in steps:
            for n in (st.part, *st.companions):
                if n not in known:
                    raise _bad(f"{where}: step {st.part!r} names {n!r}, which is not one of its children")
        for n in flexible:
            if n not in known:
                raise _bad(f"{where}: flexible {n!r} is not one of its children")
    if node.size is not None and (not _real(node.size) or node.size < 0):
        raise _bad(f"{where}: size must be a finite number >= 0 (mm) or None, not {node.size!r}")
    base = node.base
    if base is not None and (not isinstance(base, str) or base not in (children or {
            n for st in steps for n in (st.part, *st.companions)})):
        raise _bad(f"{where}: base {base!r} is not one of its children")
    return ExplodeNode(where, rows, tuple(steps), bool(node.passed), bool(node.has_plan), children, flexible,
                       None if node.size is None else float(node.size), base)


def _same(a: tuple, b: tuple) -> bool:
    return all(abs(x - y) <= SAME_DIRECTION for x, y in zip(a, b))


def _rotate(r: tuple, v: tuple) -> tuple:
    return tuple(sum(r[i][j] * v[j] for j in range(3)) for i in range(3))


def _dot(a: tuple, b: tuple) -> float:
    return sum(x * y for x, y in zip(a, b))


def _add(a: tuple, b: tuple) -> tuple:
    return tuple(x + y for x, y in zip(a, b))


MIN_GAP = 10.0  # mm: the least gap a moved part is shown clear of what it came off
GAP_SHARE = 0.03  # of the assembly's size: the gap on a large one
MOST_SHARE = 0.3  # of the assembly's size: the furthest one part is shown moved past what it stands on


def gap(size: float | None) -> float:
    """The least distance a moved part is shown clear by (mm): 10mm, or 3% of a large assembly's `size`."""
    return MIN_GAP if size is None else max(MIN_GAP, GAP_SHARE * size)


def shown(travel: float, extent: float | None, size: float | None) -> float:
    """`c_r` before what it passes (the module docstring): its travel, cut to its extent and a gap, and to a third of
    the assembly."""
    gap_ = gap(size)
    c = travel
    if extent is not None:
        c = min(c, extent + gap_)
    if size is not None:
        c = min(c, max(gap_, MOST_SHARE * size))
    return c


def _stays(s: ExplodeStep) -> bool:
    """A co-base: it rests on nothing fitted before it and passes nothing."""
    return s.supports == () and not s.passes


def _vectors(steps: tuple, flexible: set, size: float | None, push=None) -> tuple[dict, set]:
    """`({step index: offset}, still)`: each moving step's offset in the assembly's axes, in fitting order, and the
    steps that stay put (step 1, the co-bases). A step goes its own `c` along its way off from its carrier: of the
    earlier steps it rests on (any way, so long as they don't take it back against its own way) and the ones it
    passes that go its way, the one furthest along its way (then the furthest); a part it passes raises its own `c`
    to clear it (the module docstring). `push(i, vec)`, when given, says how much further than its `vec[i]` step i
    goes, before a later step rides on it; else its own `push` does."""
    vec: dict = {0: ZERO}
    still = {0}

    def named(n) -> list:  # the earlier steps with an offset naming `n`
        return [j for j in vec if n in (steps[j].part, *steps[j].companions)]

    for i, s in enumerate(steps[1:], 1):
        if s.part in flexible or s.direction is None:
            continue
        if _stays(s):
            vec[i] = ZERO
            still.add(i)
            continue
        u = s.direction
        c = shown(s.travel, s.extent, size)
        rides = [j for n in (s.supports or ()) for j in named(n)  # not back against its way (rounding aside)
                 if _dot(vec[j], u) >= -1e-9 * max(1.0, math.sqrt(_dot(vec[j], vec[j])))]
        for n, clear in s.passes or ():  # clear it (past it as placed, or past where it rides to: the same)
            rides += [j for j in named(n) if j not in still and _same(steps[j].direction, u)]
            c = max(c, clear + gap(size))
        carrier = max((vec[j] for j in rides), key=lambda v: (_dot(v, u), _dot(v, v)), default=ZERO)
        vec[i] = _add(carrier, tuple(x * (c + s.push) for x in u))
        if push is not None:
            more = push(i, vec)
            vec[i] = _add(vec[i], tuple(x * more for x in u))
    return vec, still


def rebase(node: ExplodeNode, local: dict) -> tuple | None:
    """The offset its `base` (`build_order(base=)`) would have had, which every child of `node` moves back by, so the
    base stays put; None when it has none or it would not have moved (step 1, a co-base)."""
    if node.base is None:
        return None
    v = local.get(node.base)
    return None if v is None or not any(abs(c) > 1e-9 for c in v) else v


def level_offsets(node: ExplodeNode) -> tuple[dict, list]:
    """One level's offsets at factor 1, in `node`'s own axes: `({child name: vector}, [(child name, why)])`; a child
    absent from the dict stays put (step 1, or one in the list). `node` is validated first (`bad-render-args`)."""
    node = _checked(node)
    names = node.child_names()
    if not node.has_plan or not node.passed:
        why = NO_PLAN if not node.has_plan else FAILED
        return {}, [(n, why) for n in names]
    flexible = set(node.flexible)
    steps = node.steps
    named = {n for s in steps for n in (s.part, *s.companions)}
    if not steps:
        return {}, sorted({(n, FLEXIBLE if n in flexible else NO_STEP) for n in names})
    # each moving step's offset, in fitting order (`vec`); step 1 and each co-base at 0 (`still`)
    vec, still = _vectors(steps, flexible, node.size)
    # step 1, the co-bases and their companions are the base: they stay put, flexible or not, and carry nothing.
    base = {n for i in still for n in (steps[i].part, *steps[i].companions)} - flexible
    # what a moving step takes with it: a part "already off" with another (`build_order.try_off` gives it a step of
    # its own, direction None, and lists it as that step's companion) moves as that companion and is not reported.
    moving = [s for s in steps[1:] if s.direction is not None and s.part not in flexible]
    carried = {n for s in moving for n in (s.part, *s.companions)} - flexible
    local, out = {}, []
    for i in range(len(steps) - 1, 0, -1):  # the last fitted first: a name in two moving steps goes with the last
        s = steps[i]
        if s.part in flexible or s.direction is None:  # nothing to move along, and nothing rides on a cable
            stays = (s.companions if s.part in flexible else (s.part, *s.companions))
            out.extend((n, NO_WAY) for n in stays if n not in flexible and n not in carried and n not in base)
            continue
        for n in (s.part, *s.companions):
            if n not in flexible and n not in base:
                local.setdefault(n, vec[i])
    shift = rebase(node, local)
    if shift is not None:  # the named base stays put: every other child moves back by its offset (left in place too)
        local = {n: v for n in names if n != node.base and n not in flexible
                 for v in [tuple(a - b for a, b in zip(local.get(n, ZERO), shift))] if any(abs(c) > 1e-9 for c in v)}
        out = [(n, why) for n, why in out if why == FLEXIBLE]
    out.extend((n, FLEXIBLE) for n in names if n in flexible)
    out.extend((n, NO_STEP) for n in names if n not in named and n not in flexible)
    return local, sorted(set(out))


def _reach(box: tuple, u: tuple) -> tuple[float, float]:
    """The least and the greatest distance along `u` of a box `(lo, hi)`."""
    lo, hi = box
    ends = [(a * c, b * c) for a, b, c in zip(lo, hi, u)]
    return sum(map(min, ends)), sum(map(max, ends))


def _shifted(box: tuple, v: tuple) -> tuple:
    return _add(box[0], v), _add(box[1], v)


def cleared(nodes: Iterable[ExplodeNode], boxes: Mapping[str, tuple], crosses, factor: float = 1.0,
            depth: int | None = None) -> list[ExplodeNode]:
    """`nodes` with each step's `push` set so that no two parts are drawn through each other at `factor` (over 0;
    the module docstring, "Clear of each other"). `boxes` `{path: (lo, hi)}`, the world box of every body drawn;
    `crosses(p, q, move)` whether the body at p, moved by `move`, runs through the one at q as it stands (asked only
    of a pair whose boxes meet and whose move from each other no build step proved clear)."""
    by_path = {n.path: _checked(n) for n in nodes}
    owned = {f"{n.path}.{c}" for n in by_path.values() for c in n.child_names()}

    def spread(node: ExplodeNode, level: int) -> dict:
        """`{body path: its move within `node`}` in the world's axes, `node`'s own steps pushed clear first."""
        if depth is not None and level > depth:
            return {p: ZERO for p in boxes if p.startswith(node.path + ".")}
        inner = {}  # child name -> the bodies under it, each with its move within the child
        for c in node.child_names():
            path = f"{node.path}.{c}"
            inner[c] = spread(by_path[path], level + 1) if path in by_path else {
                p: ZERO for p in boxes if p == path or p.startswith(path + ".")}
        if node.has_plan and node.passed and node.steps:
            node = by_path[node.path] = _pushed(node, inner, boxes, crosses, factor)
        local, _ = level_offsets(node)
        moves = {}
        for c, bodies in inner.items():
            v = _scaled(node, local.get(c, ZERO), factor)
            moves.update((p, _add(v, w)) for p, w in bodies.items())
        return moves

    for path in sorted(by_path):
        if path not in owned:
            spread(by_path[path], 1)
    return list(by_path.values())


def _scaled(node: ExplodeNode, v: tuple, factor: float) -> tuple:
    """An offset in `node`'s axes at factor 1, in the world's at `factor`."""
    return _rotate(node.rotation, tuple(x * factor for x in v))


def _pushed(node: ExplodeNode, inner: dict, boxes: Mapping[str, tuple], crosses, factor: float) -> ExplodeNode:
    """`node` with its steps' `push` set (`cleared`): each moving step's bodies, in fitting order, against those of
    the steps before it and of every child that stays put."""
    steps, flexible = node.steps, set(node.flexible)
    stay = {n for i, s in enumerate(steps) if i == 0 or _stays(s) for n in (s.part, *s.companions)}
    goes = {n: i for i, s in enumerate(steps) if s.direction is not None and s.part not in flexible
            for n in (s.part, *s.companions) if n not in stay | flexible}  # the last step that moves it, as `level_offsets`
    at = {n: i for i, s in reversed([*enumerate(steps)]) for n in (s.part, *s.companions)}  # the step that fits it
    pushes = [0.0] * len(steps)

    def push(i: int, vec: dict) -> float:
        u = _rotate(node.rotation, steps[i].direction)
        base = _scaled(node, vec[i], factor)
        mine = [(p, _add(base, w)) for n, bodies in inner.items() if goes.get(n) == i for p, w in bodies.items()]
        others = [(q, at.get(n, i) < i, move, _shifted(boxes[q], move)) for n, bodies in inner.items()
                  if n not in flexible and goes.get(n, -1) < i for q, w in bodies.items()
                  for move in [_add(_scaled(node, vec[goes[n]] if n in goes else ZERO, factor), w)]]
        further = 0.0

        def hit():  # how much further takes the first body found drawn through another past it, else None
            for p, w in mine:
                w = _add(w, tuple(c * further for c in u))
                box = _shifted(boxes[p], w)
                for q, before, move, other in others:
                    if any(min(box[1][k], other[1][k]) <= max(box[0][k], other[0][k]) for k in range(3)):
                        continue
                    apart = tuple(a - b for a, b in zip(w, move))
                    along = _dot(apart, u)
                    if before and steps[i].straight and -1e-9 <= along <= steps[i].travel + 1e-6 and all(
                            abs(a - along * c) <= 1e-6 for a, c in zip(apart, u)):
                        continue  # straight along its way off, no further than the build order proved it
                    if crosses(p, q, apart):
                        return _reach(other, u)[1] - _reach(box, u)[0] + gap(node.size)
            return None

        while (more := hit()) is not None:
            further += more
        pushes[i] = further / factor
        return pushes[i]

    _vectors(tuple(replace(s, push=0.0) for s in steps), flexible, node.size, push)
    return replace(node, steps=tuple(replace(s, push=d) for s, d in zip(steps, pushes)))


def offsets(nodes: Iterable[ExplodeNode] | Mapping[str, ExplodeNode], factor: float = 1.0,
            depth: int | None = None) -> tuple[dict, list]:
    """The world offset of every node and child path (`{path: (x, y, z)}`, sorted by path) and the children left in
    place (`[(path, why)]`, sorted), per the module docstring. `factor` >= 0; `depth` None or >= 1."""
    if not _real(factor) or factor < 0:
        raise _bad(f"explode factor must be a finite number >= 0, not {factor!r}")
    factor = float(factor)
    if depth is not None and (isinstance(depth, bool) or not isinstance(depth, Integral) or depth < 1):
        raise _bad(f"explode depth must be a whole number >= 1, or none for every level; not {depth!r}")
    depth = None if depth is None else int(depth)
    items = [_checked(n) for n in (nodes.values() if isinstance(nodes, Mapping) else nodes)]
    by_path = {}
    for n in items:
        if n.path in by_path:
            raise _bad(f"explode: two assemblies at {n.path!r}")
        by_path[n.path] = n
    owned = {f"{n.path}.{c}" for n in items for c in n.child_names()}
    for path in by_path:  # a sub-assembly its parent doesn't list would be silently dropped or made a root
        parents = [p for p in by_path if path.startswith(p + ".")]
        if parents and path not in owned:
            raise _bad(f"explode: assembly {path!r} is below {max(parents, key=len)!r} but no assembly lists it "
                       "as a child")
    world: dict = {}
    skipped: list = []

    def walk(node: ExplodeNode, at: tuple, level: int) -> None:
        world[node.path] = at
        exploding = depth is None or level <= depth
        if exploding:
            local, out = level_offsets(node)
            skipped.extend((f"{node.path}.{c}", why) for c, why in out)
        else:
            local = {}
        for c in node.child_names():
            path = f"{node.path}.{c}"
            v = local.get(c)
            w = at if v is None else _add(at, _rotate(node.rotation, tuple(x * factor for x in v)))
            sub = by_path.get(path)
            if sub is not None:
                walk(sub, w, level + 1)
            else:
                world[path] = w

    for path in sorted(by_path):
        if path not in owned:
            walk(by_path[path], ZERO, 1)
    clean = {p: tuple(0.0 if x == 0 else float(x) for x in world[p]) for p in sorted(world)}
    return clean, sorted(set(skipped))
