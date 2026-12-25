"""Units at any depth (A1 spec §3): a check's parts are found by their path below the checking node, not by a
direct child's name.

- `rel(node, part)` is that path (`x.carriage`, `rods[0]`, `x.rods[1]`): what a sweep's moves, its re-solved belts,
  and reach's bodies are keyed by. For a direct child it is the child's own name, so every check of direct children
  reads as before.
- `resolve(node, part, decl)` is the part's placed subtree. A part the user named (`named`) must be the node's own,
  a direct child, or exported up to a direct child (`core.part.export_gap`); else `encapsulation`, naming the
  exports to add. The units a sweep moves or keeps still are the pure layer's to vouch for (`named=False`).
- `frame_of(node, motion)` is the placed node whose axes a motion is in: its `frame` (a `Shift`'s, a `mech`
  motion's: its part's assembly), else the checking node.
- `units(node)` are the leaf parts below it, by path: what sweeps and reach measure one by one.

Transforms need nothing new: `Built.body` and `Built.placement` are composed to the root."""
import dataclasses

from aicad.check_run import memo as run_memo
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import PartPattern, export_gap
from aicad.core.part_class import export_hint
from aicad.errors import ADDRESSING
from aicad.kernel.evaluate import Built
from aicad import flexible


# a run's memo (W3 speed pass; `CheckRun.memo`): `(what, id(node), id(part)) -> (node, part, value)`, the node and
# part kept so their ids hold for the run; a run's tree never changes. None outside a run: computed each time
# A test hook, never a user's flag: True reads everything afresh, the W3 speed pass's caches bypassed (this memo, and
# `kernel.measure`'s: `fresh()`), so a test can check cached readings against fresh ones
# (`tests/mech/test_fuzz_turns_caches.py`)
_FRESH = False


def fresh() -> bool:
    """Whether the W3 speed pass's caches are bypassed (`_FRESH`, a test hook)."""
    return _FRESH


def memoised(what: str, node, part, make):
    """`make()`, kept for the run by `what`, `node` and `part` (`CheckRun.memo`)."""
    memo = run_memo("memo")
    if memo is None or _FRESH:
        return make()
    key = (what, id(node), id(part))
    hit = memo.get(key)
    if hit is None or hit[0] is not node or hit[1] is not part:
        hit = (node, part, make())
        memo[key] = hit
    return hit[2]


def rel(node: Built, part) -> str:
    """`part`'s path below `node` (`x.carriage`); its full path when it is not below it."""
    memo = run_memo("memo")
    if memo is None or _FRESH:
        return _rel(node, part)
    key = ("rel", id(node), id(part))
    hit = memo.get(key)
    if hit is None or hit[0] is not node or hit[1] is not part:
        hit = memo[key] = (node, part, _rel(node, part))
    return hit[2]


def _rel(node: Built, part) -> str:
    names, p = [], part
    while p is not None and p is not node.part:
        names.append(p.name)
        p = p.owner
    return part.path if p is None or not names else ".".join(reversed(names))


def node_below(node: Built, part) -> Built | None:
    """The placed node of `part` below `node`, by its chain of names; None when it is not below it."""
    node = node.whole or node  # a flat view: by name through the tree as evaluated
    chain, p = [], part
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.owner
    if p is None:
        return None
    b = node
    for q in reversed(chain):
        b = b.children.get(q.name)
        if b is None:
            # defensive: a tree that keys a child other than by its name (none does today: a view's `whole` is the
            # tree as evaluated, `view` of a view too) is searched by identity instead
            return _search(node, part)
    return b


def _search(node: Built, part) -> Built | None:
    """The placed node of `part` anywhere below `node`, by identity."""
    for c in node.children.values():
        if c.part is part:
            return c
        found = _search(c, part)
        if found is not None:
            return found
    return None


def resolve(node: Built, part, decl, *, named: bool = True) -> Built:
    """The placed, evaluated subtree of `part` below `node` (`node` itself for its own part: its own body only). A
    part pattern is a group: a `Built` whose `part` is the pattern and whose children are its instances, keyed by
    `rel`. With `named`, a part below a direct child must be exported up to it (A1 spec §2), else `encapsulation`
    naming each `self.port(...)` to add and where."""
    owner = node.part
    if part is owner:
        return Built(owner, node.body, local_body=node.local_body, placement=node.placement, drilled=node.drilled)
    missing = export_gap(owner, part) if named and part.owner is not owner else []
    if missing:
        raise EncapsulationError(
            f"{part.path} is inside {rel(node, missing[0][0])}, which does not export it: {export_hint(missing)}"
            + ADDRESSING, path=owner.path, source=decl.source)
    if isinstance(part, PartPattern):
        holder = node if part.owner is owner else node_below(node, part.owner)
        found = None if holder is None else {rel(node, i): holder.children.get(i.name) for i in part.instances}
        if found is None or any(b is None for b in found.values()):
            raise EncapsulationError(_not_below(node, part), path=owner.path, source=decl.source)
        return Built(part, None, found)
    built = node_below(node, part)
    if built is None:
        raise EncapsulationError(_not_below(node, part), path=owner.path, source=decl.source)
    return built


def _not_below(node: Built, part) -> str:
    return (f"{part.path} is not a part of {node.part.path}: a check names its own children "
            f"({', '.join(node.children) or 'none'}), their exports, or self" + ADDRESSING)


def frame_of(node: Built, motion) -> Built:
    """The placed node whose axes `motion` (a `Shift`, a `mech` motion) is in: its `frame`, else `node`."""
    frame = getattr(motion, "frame", None)
    if frame is None or frame is node.part:
        return node
    found = memoised("below", node, frame, lambda: node_below(node, frame))
    if found is None:
        raise ModelError(f"{frame.path}'s motion is used from {node.part.path}, which does not hold it",
                         path=node.part.path, code="encapsulation")
    return found


def units(node: Built) -> dict:
    """The units below `node` a check measures one by one, by `rel`: the leaf parts, a sub-assembly replaced by its
    own units, recursively (A1 spec §3: a sweep's and reach's obstacles; a `Tool` is kept, for the caller to leave
    out). A direct child part is its own unit, as before. A sheath is none (sheaths spec §1, `flexible.swept`: its
    members stand for it, read at its bundle's D/2 where they share a span; `cables_ok` reads it itself). Read once a run
    (a build order asks several times a step)."""
    return dict(memoised("units", node, node.part, lambda: _units(node)))


def _units(node: Built) -> dict:
    out = {}

    def walk(b: Built):
        for c in b.children.values():
            if c.part.kind == "assembly":
                walk(c)
            elif not flexible.swept(c.part):
                continue
            else:
                out[rel(node, c.part)] = c

    walk(node)
    return out


def uname(b: Built) -> str:
    """A unit's name in a flat view (`view`: its path below the checking node), else its part's own name."""
    return b.unit or b.part.name


def view(node: Built) -> Built:
    """`node` seen flat (A1 spec §3): its children are its units (`units`), keyed by path and named so (`uname`); its
    own part, body and placement; `whole` the node as evaluated. The structure kernel, written over direct children,
    reads a machine of sub-assemblies through it."""
    store = run_memo("views")  # the run's flat views: id(node) -> (node, view), else made fresh
    if store is not None and id(node) in store:
        return store[id(node)][1]
    kids = {k: dataclasses.replace(b, unit=k) for k, b in units(node).items()}
    out = dataclasses.replace(node, children=kids, whole=node.whole or node)  # a view of a view: the same tree
    if store is not None:
        store[id(node)] = (node, out)
    return out


def unit_of(node: Built, part) -> str | None:
    """The key of `node`'s unit (a flat view's, or a direct child's) that is `part` or holds it, else None."""
    p = part
    while p is not None:
        k = rel(node, p) if p is not node.part else None
        if k is not None and k in node.children:
            return k
        p = p.owner
    return None
