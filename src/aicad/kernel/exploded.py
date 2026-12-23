"""X1 (spec §2, §3): the `Built` tree and its build orders adapted to `aicad.explode`'s plain nodes, and the bodies
moved by their world offsets, for an exploded render.

- **The nodes** (`explode_nodes`): one `ExplodeNode` per assembly (a `Built` with children) in the subtree, its path
  the dotted chain of child names from the subtree's root (`Built.part.path` for the root: the path a `Plan.node`
  and a check's `path` carry), its `children` every child's name (`Built.children`'s keys, which a `Step.part` and
  its companions name), its `rotation` the rows of its world placement's rotation (a step's way off is in the
  assembly's own axes: `states._local` undoes that placement), its `flexible` children the cables and belts
  (`build_order._is_last`, plus the plan's `last`), its `size` the largest side of its bodies' world bounding box
  (mm). An assembly with a plan in `plans` (by `Plan.node`) has its steps, each with its `supports` (which pick the
  part it rides with) and its `extent` and `passes` (which set how far it is shown moved); one whose `build_order`
  check failed is `passed=False`; one with no plan and one child besides its cables and belts (no default order is
  given one part) has that child as its only step, a base that stays put, unreported; any other is `has_plan=False`.
  A step that rests on nothing fitted before it and passes nothing, but whose box reaches into an earlier step's
  (`_held`: the table's buttons, their tongues in the aprons' grooves, touching neither), is given that step as its
  support: it rides with it and comes off its own way from there, not left a co-base inside a part pulled away.
- **The bodies** (`exploded_bodies`): `Built.bodies()`'s list, each moved (`ops.moved`) by its node's world offset;
  the bodies of a flexible child's subtree are left out where its assembly is exploded, or (`show_flexible`, or
  below `explode_depth`) drawn riding with that assembly. A zero offset leaves the body as it is (the same object).
  Factor 0 is one rule: nothing moves, nothing is hidden (cables and belts drawn), nothing is listed (no
  `not_exploded`, no overlaps, no step units).
  `explode.cleared` first sends a part further along its way off where it would be drawn through another
  (`_crosses`, on the bodies themselves).
- **The overlaps** (`new_overlaps`, `exploded_bodies(overlaps=True)`): the pairs of drawn bodies that overlap in the
  exploded view and did not as built, for what its own way off cannot take clear.
- **The steps** (`step_units`, `steps=True`): each build step's part (with its companions) a `StepUnit`, numbered as
  the fab pack's `build-order.md` numbers it (`number_steps`: one run across the tree, sub-assemblies first; without
  `numbers`, by its index path down the plans, `2.3`); a sub-assembly pulled apart by its own plan is numbered
  through its children and its own step is a legend line (`fitted whole after its own steps`), one below
  `explode_depth` (or with no passing plan) is one unit. A moved unit says its way off in the world's axes and its
  true travel (`off along +z, 16mm`), or, moved only with its sub-assembly, `with <sub-assembly>`; one that stays put
  is a line with no marker (`stays (base)`), so every step number has a line. Cables and belts get none. At factor 0
  there are no units."""
from __future__ import annotations

from dataclasses import dataclass, replace

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.gp import gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.nondestructive import BooleanFailed, shared_volume
from aicad.explode import (
    FLEXIBLE,
    IDENTITY,
    ExplodeNode,
    ExplodeStep,
    _checked,
    _vectors,
    level_offsets,
    cleared,
    offsets,
    rebase,
)
from aicad.kernel.build_order import TAG, _is_last, bought, orders_of
from aicad.kernel.ops import moved


def _rotation(built) -> tuple:
    """The rows of `built`'s world rotation (plain floats; identity when not placed)."""
    t = built.placement
    if t is None:
        return IDENTITY
    return tuple(tuple(float(t.Value(i, j)) + 0.0 for j in (1, 2, 3)) for i in (1, 2, 3))


def _box(b) -> Bnd_Box:
    """The world bounding box of `b`'s own body (`explode_nodes` adds its children's, each body read once)."""
    box = Bnd_Box()
    if b.body is not None:
        BRepBndLib.Add_s(b.body.shape, box, False)  # from the geometry, not a mesh, as `states._box`
    return box


def _size(box: Bnd_Box) -> float | None:
    if box.IsVoid():
        return None
    lo, hi = box.CornerMin(), box.CornerMax()
    return float(max(hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z()))


HELD = 0.1  # mm: how far a step's box must reach into an earlier step's, every way, to be held by it (`_held`)


def _held(steps: tuple, boxes: dict) -> tuple:
    """`steps`, each that rests on nothing fitted before it and passes nothing (a co-base) but whose world box reaches
    more than `HELD` into an earlier step's part's every way given those parts as its `supports` (the table's buttons
    in the aprons' grooves): it rides with what holds it, then comes off its own way."""
    out = []
    for i, s in enumerate(steps):
        own = boxes.get(s.part)
        if i and s.supports == () and not s.passes and s.direction is not None and own is not None and \
                not own.IsVoid():
            held = tuple(e.part for e in steps[:i] if e.part in boxes and _reaches(own, boxes[e.part]))
            if held:
                s = replace(s, supports=held)
        out.append(s)
    return tuple(out)


def _reaches(a: Bnd_Box, b: Bnd_Box) -> bool:
    """Whether boxes `a` and `b` overlap by more than `HELD` along every axis."""
    if b.IsVoid():
        return False
    a0, a1, b0, b1 = (p.Coord() for p in (a.CornerMin(), a.CornerMax(), b.CornerMin(), b.CornerMax()))
    return all(min(a1[k], b1[k]) - max(a0[k], b0[k]) > HELD for k in range(3))


def _failed(result) -> set:
    """The paths whose `build_order` check ran and failed."""
    return {c.path for c in getattr(result, "checks", ()) if c.name.startswith(TAG) and not c.passed}


def _opened(plan) -> set:
    """The sub-assemblies `plan` opened (`build_order.plan_order`), by their names below its assembly: each dotted
    name's heads (`block.cap`: `block`; `head.valves.spring`: `head` and `head.valves`)."""
    out = set()
    for s in () if plan is None else plan.steps:
        for n in (s.part, *s.companions):
            bits = n.split(".")
            out.update(".".join(bits[:i]) for i in range(1, len(bits)))
    return out


def _members(b, opened: set, prefix: str = ""):
    """`(name, Built)` of `b`'s children, each opened one (`opened`) replaced by its own, recursively."""
    for k, c in b.children.items():
        name = f"{prefix}{k}"
        if name in opened:
            yield from _members(c, opened, f"{name}.")
        else:
            yield name, c


def _below_named(b, name: str):
    """The Built at `name` (dotted) below `b`, else None."""
    for k in name.split("."):
        b = b.children.get(k)
        if b is None:
            return None
    return b


def explode_nodes(built, plans=None, result=None) -> tuple[list, dict]:
    """`(nodes, paths)`: the `ExplodeNode`s of `built`'s subtree (the module docstring) and `{id(Built): its explode
    path}` for every node in it. `plans` the `Plan`s (None:
    `orders_of(result)`); `result` also gives the failed `build_order` checks."""
    if plans is None:
        plans = orders_of(result) if result is not None else []
    by_node = {p.node: p for p in plans}
    failed = _failed(result) if result is not None else set()
    nodes, paths = [], {}

    def walk(b, path) -> Bnd_Box:
        """`b`'s subtree's nodes added; its world bounding box returned (a tool's left out, as `Built.bodies`)."""
        paths[id(b)] = path
        box = _box(b)
        if not b.children:
            return box
        plan = by_node.get(b.part.path)
        opened = _opened(plan)
        every = dict(_members(b, opened))  # a sub-assembly the plan opened: its parts are this level's children
        names = tuple(k for k, c in every.items() if bought(c.part))  # not a weld cope's cutter
        soft = {k for k, c in every.items() if _is_last(c.part)} | set(plan.last if plan is not None else ())
        soft &= set(names)
        steps = () if plan is None else tuple(
            ExplodeStep(s.part, tuple(s.companions), None if s.direction is None else tuple(float(c) for c in s.direction),
                        float(s.travel), None if s.supports is None else tuple(s.supports),
                        None if s.extent is None else float(s.extent), s.passes,
                        straight=s.straight)
            for s in plan.steps)
        alone = [k for k in names if k not in soft]
        if plan is None and b.part.path not in failed and len(alone) == 1:  # no order to give one part: its base
            steps = (ExplodeStep(alone[0]),)
        at = len(nodes)
        nodes.append(None)  # its size needs its children's boxes: filled in after them, in this place
        boxes = {}
        for k in opened:  # an opened sub-assembly is no node of its own: its parts move at this level
            inner = _below_named(b, k)
            if inner is not None:
                paths[id(inner)] = f"{path}.{k}"
        for k, c in every.items():
            sub = walk(c, f"{path}.{k}")
            boxes[k] = sub
            if c.part.kind != "tool" and k not in soft and not sub.IsVoid():  # a cable or belt sizes nothing
                box.Add(sub)
        steps = _held(steps, boxes)
        nodes[at] = ExplodeNode(path, _rotation(b), steps, passed=plan is not None or b.part.path not in failed,
                                has_plan=plan is not None or bool(steps) or b.part.path in failed,
                                children=names,
                                flexible=tuple(k for k in names if k in soft), size=_size(box),
                                base=None if plan is None or plan.base not in names else plan.base)
        return box

    walk(built, built.part.path)
    return nodes, paths


def exploded_bodies(built, bodies, factor, depth=None, plans=None, result=None, show_flexible=False, steps=False,
                    overlaps=False, numbers=None, ids=None):
    """`(bodies, not_exploded)`: `bodies` (`(node, TaggedShape)`, of `built`'s subtree) each moved by its world
    offset, and the `(path, why)` of the children left in place (`explode.offsets`). A flexible child of an assembly
    that is exploded (at `depth` or above) is left out with its subtree, unless `show_flexible`: then it is drawn
    with its assembly's offset (`offsets` gives a flexible child its parent's), riding with it but not pulled off
    itself. Below `depth` a flexible child rides with its sub-assembly and is drawn. At factor 0 nothing moves, nothing
    is hidden and no cable or belt is listed (the module docstring's one rule). `steps`: also the `StepUnit`s
    (`step_units`) and, for each body returned, the index of its unit (-1: none), as `(bodies, not_exploded, units,
    body_units)`; a marked unit with no body drawn is dropped, a legend-only one (`marked=False`) kept and owning no
    body (`numbers`, `ids`: `step_units`'). At factor 0 there are no units. `overlaps`: also, last, the pairs of
    drawn bodies that overlap in the exploded view but did not as built and the pairs OCCT could not check,
    `(overlaps, unchecked)` (`new_overlaps`)."""
    nodes, paths = explode_nodes(built, plans, result)
    # the cables and belts of the assemblies pulled apart at their own level: an opened sub-assembly is no level
    levels = {n.path: 1 + sum(n.path.startswith(m.path + ".") for m in nodes) for n in nodes}
    loose = {f"{n.path}.{k}" for n in nodes if depth is None or levels[n.path] <= depth for k in n.flexible}
    hidden = set()  # ids of the Builts in a hidden flexible child's subtree

    def mark(b):
        hidden.add(id(b))
        for c in b.children.values():
            mark(c)

    def find(b):
        if paths[id(b)] in loose:
            mark(b)
            return
        for c in b.children.values():
            find(c)

    if factor != 0 and not show_flexible:
        find(built)
    bodies = [(node, body) for node, body in bodies if id(node) not in hidden]
    if factor != 0:
        shapes = {paths[id(node)]: body.shape for node, body in bodies}
        boxes = {p: box for p, shape in shapes.items() if (box := _bounds(shape)) is not None}
        nodes = cleared(nodes, boxes, lambda p, q, move: _crosses(shapes[p], shapes[q], move), factor, depth)
    world, skipped = offsets(nodes, factor, depth)
    if factor == 0:
        skipped = [(p, why) for p, why in skipped if why != FLEXIBLE]
    out, drawn = [], []
    for node, body in bodies:
        v = world.get(paths[id(node)], (0.0, 0.0, 0.0))
        was = body
        if any(v):
            body = moved(body, _shift(v))
        out.append((node, body))
        drawn.append((paths[id(node)], was, body, v))
    crossed = []
    if overlaps:
        unchecked: list = []
        found = new_overlaps(drawn, unchecked)
        crossed = [(found, tuple(sorted(set(unchecked))))]
    if not steps:
        return (out, skipped, *crossed)
    units = step_units(nodes, world, depth, numbers, ids) if factor != 0 else []
    owner = {m: i for i, u in enumerate(units) if u.marked for m in u.members}

    def unit_of(path: str) -> int:
        while True:
            if path in owner:
                return owner[path]
            if "." not in path:
                return -1
            path = path.rsplit(".", 1)[0]

    found = [unit_of(paths[id(node)]) for node, _ in out]
    keep = sorted((set(found) - {-1}) | {i for i, u in enumerate(units) if not u.marked})
    renum = {old: new for new, old in enumerate(keep)}
    return (out, skipped, [units[i] for i in keep], [renum.get(i, -1) for i in found], *crossed)


OVERLAP = 1.0  # mm³: a common volume over this between two drawn bodies is an overlap
_SLACK = 0.01  # mm: boxes that only touch do not overlap


def _bounds(shape) -> tuple | None:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    if box.IsVoid():
        return None
    a, b = box.CornerMin(), box.CornerMax()
    return (a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z())


def _meet(a, b) -> bool:
    return a is not None and b is not None and all(min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]) > _SLACK
                                                   for i in range(3))


def _meeting(boxes: list) -> list[tuple[int, int]]:
    """M6c §6: the pairs `(i, j)`, `i < j`, of `boxes` (`_bounds`') that `_meet`, in the double loop's order, by
    `kernel.boxes`' sweep. `_meet` is every axis's `min(hi) - max(lo)` over `_SLACK`: a box at most `_SLACK` thick
    along an axis (or void) meets nothing, and for the rest it is each box's low end under the other's high end by
    over `_SLACK`, the sweep's strict test at `tol=-_SLACK` (a float difference and its negation round alike)."""
    from aicad.kernel.boxes import overlapping_pairs

    keep = [i for i, b in enumerate(boxes) if b is not None and all(b[1][k] - b[0][k] > _SLACK for k in range(3))]
    rows = [(*boxes[i][0], *boxes[i][1]) for i in keep]
    return [(keep[i], keep[j]) for i, j in overlapping_pairs(rows, None, -_SLACK, strict=True)] if rows else []


def _common(a, b) -> float | None:
    try:
        return shared_volume(a, b)
    except BooleanFailed:  # a boolean OCCT cannot do says nothing either way: the pair is said not checked
        return None


def _shift(v) -> gp_Trsf:
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(*v))
    return t


def _crosses(a, b, move) -> bool:
    """Whether shape `a` moved by `move` runs through `b` and did not as built (one OCCT cannot say: no)."""
    now = _common(a.Moved(TopLoc_Location(_shift(move))), b)
    return now is not None and now > OVERLAP and (_common(a, b) or 0.0) <= OVERLAP


def new_overlaps(drawn, unchecked: list | None = None) -> tuple:
    """X1: `((path, path), ...)`, sorted: the pairs of drawn bodies (`(path, as built, as drawn, offset)` each) whose
    common volume in the exploded view is over `OVERLAP` mm³ and was not as built, so a part shown through another
    is said, not hidden (what `explode.cleared` could not part).
    Only pairs moved apart from each other are tested (the same offset keeps what was), boxes first. A pair whose
    common volume OCCT cannot compute is added to `unchecked` (when given), never taken as no overlap."""
    boxes = [_bounds(after.shape) for _, _, after, _ in drawn]
    found = set()
    for i, j in _meeting(boxes):
        (p, was, now, v), (q, was2, now2, w) = drawn[i], drawn[j]
        if p == q or v == w or not _meet(boxes[i], boxes[j]):
            continue
        pair = tuple(sorted((p, q)))
        common = _common(now.shape, now2.shape)
        if common is not None and common <= OVERLAP:
            continue
        before = _common(was.shape, was2.shape) if _meet(_bounds(was.shape), _bounds(was2.shape)) else 0.0
        if common is None or before is None:
            if unchecked is not None:
                unchecked.append(pair)
            continue
        if before > OVERLAP:
            continue  # overlapped as built: the plain view shows it already
        found.add(pair)
    return tuple(sorted(found))


@dataclass(frozen=True)
class StepUnit:
    """One numbered build step of an exploded view: `number` (`"3"`, `"2.3"`), `path` its part's, `members` the
    paths whose bodies (and their subtrees') carry its marker (its part and companions), `text` its legend line's
    part and way: `bench.lid (with top)  off along +z, 16mm`; `marked` False for a line with no marker: `base  stays
    (base)`, a sub-assembly fitted whole after its own steps, a part that comes off with another step."""

    number: str
    path: str
    members: tuple
    text: str
    marked: bool = True  # False: a legend line only (a step that stays put, a sub-assembly fitted whole)


def _way_words(u) -> str:
    """A way off in words: an axis (`+z`) when it is one within about 2.6 degrees (a component above 0.999), else
    the unit vector to 2 decimals (`(0.39, 0, 0.92)`), so a slanted way never reads as an axis."""
    i = max(range(3), key=lambda k: abs(u[k]))
    if abs(u[i]) > 0.999:
        return f"{'+' if u[i] > 0 else '-'}{'xyz'[i]}"
    return "(" + ", ".join(f"{round(c, 2) + 0.0:g}" for c in u) + ")"


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def step_units(nodes, world: dict, depth=None, numbers=None, ids=None) -> list:
    """The `StepUnit`s of `nodes` (`explode_nodes`'s) whose parts `world` (`explode.offsets`) moves, in step order
    (the module docstring). `numbers` (`{(assembly path, step index from 1): label}`) numbers them instead, as the fab
    pack's `build-order.md` does (one count across the tree), and a part moved only with a sub-assembly then names
    that sub-assembly's own step (`with y (step 7)`); `ids` (`{part path: BOM id}`) heads a part's legend text with
    its id, as the `.md` does."""
    by_path = {n.path: n for n in nodes}
    owned = {f"{n.path}.{c}" for n in nodes for c in n.child_names()}

    def moving(path: str) -> bool:
        return any(abs(c) > 1e-9 for c in world.get(path, (0.0, 0.0, 0.0)))

    out: list = []

    def walk(node, prefix: tuple, level: int, start: int = 0, fitted: str | None = None) -> int:
        """`node`'s units numbered `prefix + (start + i,)` for its step i (or by `numbers`); returns how many steps it
        numbered. `fitted` the label of the parent's step that fits `node` (with `numbers`)."""
        if not node.has_plan or not node.passed or not node.steps:
            return 0
        soft = set(node.flexible)
        local, _ = level_offsets(node)
        checked = _checked(node)
        _, still = _vectors(checked.steps, soft, checked.size)
        shift = rebase(checked, level_offsets(replace(checked, base=None))[0])
        back = set()  # build_order(base=): step 1 and the co-bases, moved back as the base stays put
        if shift is not None:
            back = still - {i for i, s in enumerate(node.steps) if node.base in (s.part, *s.companions)}
            still = still - back | {i for i, s in enumerate(node.steps) if node.base in (s.part, *s.companions)}
        # step 1's and the co-bases' names stay put: a later step naming one as a companion does not take it
        base = {n for i in still for n in (node.steps[i].part, *node.steps[i].companions)} - soft
        # child -> its step (1-based): the step it is the part of, else the first it is a companion of (step 1's and a
        # no-way step's companions too: they move with their step's part), but the last moving step it comes off with
        at = {}
        for i, s in enumerate(node.steps, 1):
            at.setdefault(s.part, i)
        for i, s in enumerate(node.steps, 1):
            for n in s.companions:
                at.setdefault(n, i)
        for i, s in enumerate(node.steps, 1):
            if s.direction is not None and s.part not in soft:
                for n in (s.part, *s.companions):
                    if n not in base or i - 1 in still:
                        at[n] = i
        for i, s in enumerate(node.steps, 1):
            number = prefix + (start + i,)
            label = numbers.get((node.path, i)) if numbers is not None else None
            shown = label if label is not None else ".".join(map(str, number))
            members, inner, whole = [], 0, []
            for n in (s.part, *s.companions):
                if at.get(n) != i or n in soft or n in members:
                    continue
                path = f"{node.path}.{n}"
                sub = by_path.get(path)
                if (sub is not None and (depth is None or level + 1 <= depth) and sub.has_plan and sub.passed
                        and len(sub.steps) > 1):  # a one-step plan has nothing to number within: one unit
                    # pulled apart by its own plan: numbered through its children, a second sub-assembly fitted in
                    # this step numbered on after the first's
                    inner += walk(sub, number, level + 1, inner, shown)
                    whole.append(path)
                    continue
                members.append(n)
            moved_here = any(abs(c) > 1e-9 for c in local.get(s.part, (0.0, 0.0, 0.0))) and s.direction is not None
            if i - 1 in back:  # it stays where it was fitted: the base is shown moved back from it
                length = sum(c * c for c in shift) ** 0.5
                u = tuple(-sum(node.rotation[r][k] * shift[k] for k in range(3)) / length for r in range(3))
                way = f"along {_way_words(u)}, {_mm(length)} (as {node.base} stays)"
            elif moved_here:
                u = tuple(sum(node.rotation[r][k] * s.direction[k] for k in range(3)) for r in range(3))
                way = f"off along {_way_words(u)}, {_mm(s.travel)}"
            else:
                way = None

            def name(path: str) -> str:
                return f"{ids[path]} {path}" if ids and path in ids else path

            if not members:
                if whole:  # every step has a line: the sub-assembly's own, fitted whole
                    stays = "stays (base)" if i - 1 in still else "stays"
                    rest = f" (with {', '.join(w.rsplit('.', 1)[1] for w in whole[1:])})" if len(whole) > 1 else ""
                    out.append(StepUnit(shown, whole[0], (), f"{name(whole[0])}{rest}  {way or stays}, fitted whole "
                                                             f"after its own steps", marked=False))
                elif s.part not in soft and at.get(s.part) not in (None, i):  # already off with a later step
                    k = at[s.part]
                    later = numbers.get((node.path, k)) if numbers is not None else None
                    later = later or ".".join(map(str, prefix + (start + k,)))
                    part = f"{node.path}.{s.part}"
                    out.append(StepUnit(shown, part, (), f"{name(part)}  comes off with step {later} "
                                                         f"({node.steps[k - 1].part})", marked=False))
                continue
            head = f"{node.path}.{members[0]}"
            text = name(head) + (f" (with {', '.join(members[1:])})" if len(members) > 1 else "")
            paths = tuple(f"{node.path}.{m}" for m in members)
            if not moving(head):  # it stays put: listed, so every step number has a line, with no marker
                why = "base" if i - 1 in still else "no way off" if s.direction is None else "not moved"
                out.append(StepUnit(shown, head, paths, f"{text}  stays ({why})", marked=False))
                continue
            if way is None:
                way = f"with {node.path}" + (f" (step {fitted})" if fitted is not None else "")
            out.append(StepUnit(shown, head, paths, f"{text}  {way}"))
        return len(node.steps)

    for path in sorted(by_path):
        if path not in owned:
            walk(by_path[path], (), 1)
    return out


def number_steps(root, plans, within: str | None = None) -> tuple[dict, str | None]:
    """`(numbers, note)`: `{(assembly path, step index from 1): "n"}` for `step_units`, the steps numbered in one run
    across the tree, sub-assemblies first (post-order of `root`'s tree; None: `plans`' own order), as the fab
    pack's `build-order.md` numbers them, so every `--steps` picture and the pack agree. `root` the model's root
    `Built`, `plans` the build orders.
    `within` the rendered subtree's path (`--part`): when an assembly owed a build order (`fab_export._owed`) has none
    run, the pack's numbers are not known, so the subtree's own steps are numbered from 1 instead and `note` says so
    (else None)."""
    from aicad.kernel.fab_export import _owed, _post

    if root is None:  # `plans` already in the pack's order (`fab_export._plans`)
        ordered, note = list(plans), None
    else:
        post = {n.part.path: i for i, n in enumerate(_post(root))}
        ordered, note = sorted(plans, key=lambda p: post.get(p.node, len(post))), None
    missing = root is not None and set(_owed(root)) - {p.node for p in ordered}
    if missing and within is not None and within != root.part.path:
        ordered = [p for p in ordered if p.node == within or p.node.startswith(within + ".")]
        note = (f"numbered from 1 within {within}: not every assembly had its build order run, so build-order.md's "
                f"numbers are not known")
    out, n = {}, 0
    for plan in ordered:
        for i, _ in enumerate(plan.steps, 1):
            n += 1
            out[(plan.node, i)] = str(n)
    return out, note
