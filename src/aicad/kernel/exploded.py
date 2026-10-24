"""X1 (spec §2, §3): the `Built` tree and its build orders adapted to `aicad.explode`'s plain nodes, and the bodies
moved by their world offsets, for an exploded render.

- **The nodes** (`explode_nodes`): one `ExplodeNode` per assembly (a `Built` with children) in the subtree, its path
  the dotted chain of child names from the subtree's root (`Built.part.path` for the root: the path a `Plan.node`
  and a check's `path` carry), its `children` every child's name (`Built.children`'s keys, which a `Step.part` and
  its companions name), its `rotation` the rows of its world placement's rotation (a step's way off is in the
  assembly's own axes: `states._local` undoes that placement), its `flexible` children the cables and belts
  (`build_order._is_last`, plus the plan's `last`). An assembly with a plan in `plans` (by `Plan.node`) has its
  steps; one whose `build_order` check failed is `passed=False`; any other is `has_plan=False`.
- **The bodies** (`exploded_bodies`): `Built.bodies()`'s list, each moved (`ops.moved`) by its node's world offset;
  the bodies of a flexible child's subtree are left out (`hidden`) or kept in place. A zero offset leaves the body
  as it is (the same object: `explode=0` draws the plain picture)."""
from __future__ import annotations

from OCP.gp import gp_Trsf, gp_Vec

from aicad.explode import IDENTITY, ExplodeNode, ExplodeStep, offsets
from aicad.kernel.build_order import TAG, _is_last, orders_of
from aicad.kernel.ops import moved


def _rotation(built) -> tuple:
    """The rows of `built`'s world rotation (plain floats; identity when not placed)."""
    t = built.placement
    if t is None:
        return IDENTITY
    return tuple(tuple(float(t.Value(i, j)) + 0.0 for j in (1, 2, 3)) for i in (1, 2, 3))


def _failed(result) -> set:
    """The paths whose `build_order` check ran and failed."""
    return {c.path for c in getattr(result, "checks", ()) if c.name.startswith(TAG) and not c.passed}


def explode_nodes(built, plans=None, result=None) -> tuple[list, dict, set]:
    """`(nodes, paths, flexible)`: the `ExplodeNode`s of `built`'s subtree (the module docstring), `{id(Built): its
    explode path}` for every node in it, and the explode paths of the flexible children. `plans` the `Plan`s (None:
    `orders_of(result)`); `result` also gives the failed `build_order` checks."""
    if plans is None:
        plans = orders_of(result) if result is not None else []
    by_node = {p.node: p for p in plans}
    failed = _failed(result) if result is not None else set()
    nodes, paths, flexible = [], {}, set()

    def walk(b, path):
        paths[id(b)] = path
        if not b.children:
            return
        names = tuple(b.children)
        plan = by_node.get(b.part.path)
        soft = {k for k, c in b.children.items() if _is_last(c.part)} | set(plan.last if plan is not None else ())
        soft &= set(names)
        flexible.update(f"{path}.{k}" for k in soft)
        steps = () if plan is None else tuple(
            ExplodeStep(s.part, tuple(s.companions), None if s.direction is None else tuple(float(c) for c in s.direction),
                        float(s.travel)) for s in plan.steps)
        nodes.append(ExplodeNode(path, _rotation(b), steps, passed=plan is not None or b.part.path not in failed,
                                 has_plan=plan is not None or b.part.path in failed, children=names,
                                 flexible=tuple(k for k in names if k in soft)))
        for k, c in b.children.items():
            walk(c, f"{path}.{k}")

    walk(built, built.part.path)
    return nodes, paths, flexible


def exploded_bodies(built, bodies, factor, depth=None, plans=None, result=None, show_flexible=False):
    """`(bodies, not_exploded)`: `bodies` (`(node, TaggedShape)`, of `built`'s subtree) each moved by its world
    offset, a flexible child's left out unless `show_flexible` (then drawn in place), and the `(path, why)` of the
    children left in place (`explode.offsets`)."""
    nodes, paths, flexible = explode_nodes(built, plans, result)
    world, skipped = offsets(nodes, factor, depth)
    soft = set()  # ids of the Builts in a flexible child's subtree

    def mark(b):
        soft.add(id(b))
        for c in b.children.values():
            mark(c)

    def find(b):
        if paths[id(b)] in flexible:
            mark(b)
            return
        for c in b.children.values():
            find(c)

    find(built)
    out = []
    for node, body in bodies:
        if id(node) in soft:
            if show_flexible:
                out.append((node, body))
            continue
        v = world.get(paths[id(node)], (0.0, 0.0, 0.0))
        if any(v):
            t = gp_Trsf()
            t.SetTranslation(gp_Vec(*v))
            body = moved(body, t)
        out.append((node, body))
    return out, skipped
