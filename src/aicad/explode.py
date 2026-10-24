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
carries its parent's offset; its own level adds nothing, and nothing rides on it.

**Deterministic.** The result depends on the nodes' contents only, never on the order they are given in (a
mapping's values or any iterable), and the dict and list come sorted by path.

Pure Python: never imports OCP or `aicad.kernel`."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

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


def _same(a: tuple, b: tuple) -> bool:
    return all(abs(x - y) <= SAME_DIRECTION for x, y in zip(a, b))


def _rotate(r: tuple, v: tuple) -> tuple:
    return tuple(sum(r[i][j] * v[j] for j in range(3)) for i in range(3))


def _add(a: tuple, b: tuple) -> tuple:
    return tuple(x + y for x, y in zip(a, b))


def level_offsets(node: ExplodeNode) -> tuple[dict, list]:
    """One level's offsets at factor 1, in `node`'s own axes: `({child name: vector}, [(child name, why)])`; a child
    absent from the dict stays put (step 1, or one in the list)."""
    names = node.child_names()
    if not node.has_plan or not node.passed:
        why = NO_PLAN if not node.has_plan else FAILED
        return {}, [(n, why) for n in names]
    flexible = set(node.flexible)
    local, out, named = {}, [], set()
    # disassembly order: the last fitted comes off first; `below` the (direction, travel) of each part still on,
    # step 1 excepted (it stays put, so it carries nothing).
    steps = node.steps
    for s in steps:
        named.update((s.part, *s.companions))
    for i in range(len(steps) - 1, -1, -1):
        s = steps[i]
        if s.part in flexible:  # its companions can't ride on a cable
            out.extend((n, NO_WAY) for n in s.companions if n not in flexible)
            continue
        if i == 0:
            continue
        if s.direction is None:
            out.extend((n, NO_WAY) for n in (s.part, *s.companions) if n not in flexible)
            continue
        u = tuple(float(c) for c in s.direction)
        t = float(s.travel)
        if len(u) != 3 or not all(math.isfinite(c) for c in u) or not math.isfinite(t) or t < 0:
            raise _bad(f"{node.path}: step {s.part!r} has a bad way off ({s.direction!r}, travel {s.travel!r})")
        total = t + sum(float(b.travel) for b in steps[1:i]
                        if b.direction is not None and b.part not in flexible and _same(tuple(b.direction), u))
        vec = tuple(c * total for c in u)
        for n in (s.part, *s.companions):
            if n not in flexible:
                local[n] = vec
    out.extend((n, FLEXIBLE) for n in names if n in flexible)
    out.extend((n, NO_STEP) for n in names if n not in named and n not in flexible)
    return local, out


def offsets(nodes: Iterable[ExplodeNode] | Mapping[str, ExplodeNode], factor: float = 1.0,
            depth: int | None = None) -> tuple[dict, list]:
    """The world offset of every node and child path (`{path: (x, y, z)}`, sorted by path) and the children left in
    place (`[(path, why)]`, sorted), per the module docstring. `factor` >= 0; `depth` None or >= 1."""
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not math.isfinite(factor) or factor < 0:
        raise _bad(f"explode factor must be a finite number >= 0, not {factor!r}")
    if depth is not None and (isinstance(depth, bool) or not isinstance(depth, int) or depth < 1):
        raise _bad(f"explode depth must be a whole number >= 1, or none for every level; not {depth!r}")
    items = list(nodes.values() if isinstance(nodes, Mapping) else nodes)
    by_path = {}
    for n in items:
        if n.path in by_path:
            raise _bad(f"explode: two assemblies at {n.path!r}")
        by_path[n.path] = n
    owned = {f"{n.path}.{c}" for n in items for c in n.child_names()}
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
