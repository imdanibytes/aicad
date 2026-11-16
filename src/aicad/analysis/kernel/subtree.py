"""The analysis backbone of an evaluated subtree (analysis layer spec §2.1, §2.8): its parts and cables as entities,
`leaf` (the leaf parts: no children, not a tool, each `(True, "")`), and every registered kit's views
(`aicad.analysis.kits.KitView`), each a lazy attribute its kit's kernel reader gives from the subtree's `Subtree`.

Kept for the run by the subtree's node (`memo("backbone")`), fresh outside one. It solves through the run's facet
store (`aicad.analysis.kernel.stored`): a view a kit keys by `"identity"` is keyed by the subtree's identity (never
read to make a key), the rest by their values."""
from dataclasses import dataclass, field

from aicad.analysis import kits
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.kernel.backbone_reader import _root as _root_part
from aicad.analysis.kernel.stored import identity, run_store
from aicad.check_run import current, memo
from aicad.traits import has


def built_nodes(node) -> list:
    """`node` and every Built below it, parents first."""
    out, todo = [], [node]
    while todo:
        b = todo.pop(0)
        out.append(b)
        todo.extend(b.children.values())
    return out


def _is_leaf(b) -> bool:
    return not b.children and b.part.kind not in ("tool", "assembly")


@dataclass(eq=False)
class Subtree:
    """What a kit's view reader reads: the subtree's `node` (an evaluated `Built`), the run's `profile`, its `nodes`
    (tools left out) and `by_path`, its `leaves` (`PartKey`s), its `cables` (parts), the model's `root_part`, and
    `kept`, a dict a reader keeps what it shares between views in (two views of one walk)."""

    node: object
    profile: object
    nodes: list
    by_path: dict
    leaves: set
    cables: list
    root_part: object
    kept: dict = field(default_factory=dict)

    def root_built(self):
        """The evaluated root of the model in this check run (the run's mass reader indexes every node), else the
        subtree's own node."""
        run = current()
        if run is None or run.mass is None:
            return self.node
        return run.mass.index.get(id(self.root_part), self.node)


def analysis_backbone(node, profile) -> Backbone:
    """The analysis backbone of `node`'s subtree (an evaluated `Built`), kept for the run."""
    store = memo("backbone")
    key = ("analysis", id(node), id(profile))
    found = None if store is None else store.get(key)
    if found is not None and found[0] is node:
        return found[1]
    nodes = [b for b in built_nodes(node) if b.part.kind != "tool"]
    sub = Subtree(node, profile, nodes, {b.part.path: b for b in nodes},
                  {PartKey(b.part.path) for b in nodes if _is_leaf(b)}, [b.part for b in nodes if has(b.part, "cable")],
                  _root_part(node.part))
    entities = {"part": [PartKey(b.part.path) for b in nodes], "cable": [CableKey(c.path) for c in sub.cables]}

    def reader(view):
        return lambda: kits.function(view.reader)(sub)

    providers = {"leaf": lambda: ({k: (True, "") for k in sub.leaves}, {})}
    digests = {}
    for view in kits.views():
        providers[view.name] = reader(view)
        if view.keyed == "identity":
            digests[view.name] = lambda: identity(node)
    backbone = Backbone(entities, providers, digests=digests, store=run_store())
    if store is not None:
        store[key] = (node, backbone)
    return backbone
