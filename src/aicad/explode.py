"""Exploded-view offsets (X1 spec §2): how far each part of an assembly tree moves, in world mm, so that every part
is pulled off along the straight way its build-order step verified, numbered levels nested through the
sub-assemblies.

The input is plain data, one `ExplodeNode` per assembly (the caller adapts `kernel.build_order.Plan`s and the
`Built` tree): its dotted `path`, its world `rotation` (3x3, rows), its plan's steps in fitting order
(`ExplodeStep`: the child fitted, its `companions`, its `direction`, a unit vector in the assembly's own axes or
None, and its `travel` in mm), whether the plan `passed`, its `children` (by name; default: every name the steps
and `flexible` give) and which of them are `flexible` (cables, belts). `offsets(nodes, factor, depth)` returns
`(offsets, not_exploded)`: a dict of world offset vectors by path, sorted by path, for every node and every child of
one; and a sorted list of `(path, why)` for each child left in place.

**One level.** Read the steps in disassembly order (last fitted first). Step 1, the first fitted, stays put: it is
what everything else came off. The part removed at r moves `t_r · u_r`, and rides with what it stood on: it adds the
travel of every part removed after it (fitted before it, step 1 excepted) whose direction is the same as its own
(every component within 1e-6), so its offset is `u_r · Σ t_s` over those parts and itself. Each such travel is counted
once, so a stack of three along +z, each with travel t, ends at 0, t and 2t. Parts removed along different directions
don't add up: a part slid off sideways doesn't carry what was lifted off its top.

**Companions** (`joint()` alone) move with their step's part, by the same offset.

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
from dataclasses import dataclass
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
    how far (mm, >= 0) it goes to clear what remains."""

    part: str
    companions: tuple = ()
    direction: tuple | None = None
    travel: float = 0.0


@dataclass(frozen=True)
class ExplodeNode:
    """One assembly: its dotted `path`, its world `rotation` (3x3 rows), its plan's `steps` in fitting order,
    whether the plan `passed` (`steps` is ignored when not, and `has_plan=False` means no plan at all), its
    `children` names (empty: those the steps and `flexible` name) and the `flexible` ones (cables, belts)."""

    path: str
    rotation: tuple = IDENTITY
    steps: tuple = ()
    passed: bool = True
    has_plan: bool = True
    children: tuple = ()
    flexible: tuple = ()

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
        steps.append(ExplodeStep(st.part, companions, u, float(st.travel)))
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
    return ExplodeNode(where, rows, tuple(steps), bool(node.passed), bool(node.has_plan), children, flexible)


def _same(a: tuple, b: tuple) -> bool:
    return all(abs(x - y) <= SAME_DIRECTION for x, y in zip(a, b))


def _rotate(r: tuple, v: tuple) -> tuple:
    return tuple(sum(r[i][j] * v[j] for j in range(3)) for i in range(3))


def _add(a: tuple, b: tuple) -> tuple:
    return tuple(x + y for x, y in zip(a, b))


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
    # step 1 and its companions are the base: they stay put, flexible or not, and carry nothing.
    base = {steps[0].part, *steps[0].companions} - flexible
    # what a moving step takes with it: a part "already off" with another (`build_order.try_off` gives it a step of
    # its own, direction None, and lists it as that step's companion) moves as that companion and is not reported.
    moving = [s for s in steps[1:] if s.direction is not None and s.part not in flexible]
    carried = {n for s in moving for n in (s.part, *s.companions)} - flexible
    local, out = {}, []
    for i in range(len(steps) - 1, 0, -1):  # disassembly order: the last fitted comes off first
        s = steps[i]
        if s.part in flexible or s.direction is None:  # nothing to move along, and nothing rides on a cable
            stays = (s.companions if s.part in flexible else (s.part, *s.companions))
            out.extend((n, NO_WAY) for n in stays if n not in flexible and n not in carried and n not in base)
            continue
        u = s.direction
        total = s.travel + sum(b.travel for b in steps[1:i]
                               if b.direction is not None and b.part not in flexible and _same(b.direction, u))
        vec = tuple(c * total for c in u)
        for n in (s.part, *s.companions):
            if n not in flexible and n not in base:
                local.setdefault(n, vec)  # a part named by two moving steps goes with the last fitted
    out.extend((n, FLEXIBLE) for n in names if n in flexible)
    out.extend((n, NO_STEP) for n in names if n not in named and n not in flexible)
    return local, sorted(set(out))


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
