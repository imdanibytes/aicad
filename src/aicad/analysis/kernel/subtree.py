"""The analysis backbone of a subtree (analysis layer spec §2.1, §2.8), one builder for both kinds of tree
(`backbone_of`): an evaluated subtree an analysis solves on (`analysis_backbone`) and the recorded part tree a check's
facet reader falls back on (`backbone_reader.backbone_for`). Its entities are the core's `part`s, each part's own
`port`s and its `cable`s, and every registered kit's kinds (`Kit.entities`, each read from the subtree's `Subtree`);
its attributes `leaf` (the leaf parts: no children, not a tool, each `(True, "")`) and every registered kit's views
(`aicad.analysis.kits.KitView`: the core's `service_temp` and `modulus` among them). Each is read on first use.

`analysis_backbone`'s is kept for the run by the subtree's node (`memo("backbone")`), fresh outside one. It solves
through the run's facet store (`aicad.analysis.kernel.stored`): a view a kit keys by `"identity"` is keyed by the
subtree's identity (never read to make a key), the rest by their values."""
from dataclasses import dataclass, field
from functools import cached_property

from aicad.analysis import kits
from aicad.kit import function, generation
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey, PortKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.stored import identity, run_store
from aicad.check_run import current, memo
from aicad.analysis.givens import givens_on
from aicad.core.connect import FlowPort
from aicad.core.graph import root_of
from aicad.core.thing import Thing, held
from aicad.levels import parse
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
    """What a kit's view reader reads: the subtree's `top` part, the run's `profile`, its `parts` and `cables` (parts),
    the model's `root_part`, and `kept`, a dict a reader keeps what it shares between views in (two views of one
    walk). Then what only an evaluated tree gives: the subtree's `node` (a `Built`), its `nodes` (tools left out) and
    `by_path`, and its `leaves` (`PartKey`s)."""

    top: object
    profile: object
    parts: list
    kept: dict = field(default_factory=dict)

    @property
    def root_part(self):
        return root_of(self.top)

    @cached_property
    def cables(self) -> list:
        return [p for p in self.parts if has(p, "cable")]

    @cached_property
    def node(self):
        """The evaluated `top`: given (`analysis_backbone`), else the check run's, refused where nothing is
        evaluated."""
        found = _evaluated(self.top)
        if found is None:
            raise AnalysisError(f"{self.top.path} is not evaluated here: read it inside a build's checks",
                                path=self.top.path, code="missing-input")
        return found

    @cached_property
    def nodes(self) -> list:
        return [b for b in built_nodes(self.node) if b.part.kind != "tool"]

    @cached_property
    def by_path(self) -> dict:
        return {b.part.path: b for b in self.nodes}

    @cached_property
    def leaves(self) -> set:
        return {PartKey(b.part.path) for b in self.nodes if _is_leaf(b)}

    def root_built(self):
        """The evaluated root of the model in this check run, else the subtree's own node."""
        return _evaluated(self.root_part) or self.node


def _evaluated(part):
    """`part`'s node of this check run's evaluated tree (the run's mass reader indexes every one), else None."""
    run = current()
    return None if run is None or run.mass is None else run.mass.index.get(id(part))


def _kit_entities(kind: str, read: str, sub: Subtree) -> list:
    """A kit's entities of `kind` (`read`, its `"module:function"` of the subtree -> keys), each an `EntityKey` of
    that kind."""
    got = list(function(read)(sub))
    bad = [k for k in got if not isinstance(k, EntityKey) or k.kind != kind]
    if bad:
        raise AnalysisError(f"{read} gave {bad[0]!r} among the {kind!r} entities: EntityKey({kind!r}, path) each",
                            code="bad-analysis")
    return got


@dataclass(frozen=True)
class _WholeDesign:
    """A standing analysis asked for by one that solves a subtree alone: it is of the whole design, so it refuses."""

    name: str
    writes: tuple
    scope: str
    version = 1
    reads = ()
    source = None

    def solve(self, view) -> dict:
        raise AnalysisError(f"{self.name} solves {', '.join(self.writes)} over the whole design, and this analysis is of "
                            f"{self.scope} alone: declare it in the design's own checks()", path=self.scope,
                            code="bad-analysis")


def _standing(sub: Subtree) -> list:
    """The plugins of the registered analyses that need no declaration (`Solver.declaration` None), made for the design
    at the run's level: each kit's own function of the subtree, None where the design has nothing of its kind."""
    run, out = current(), []
    for _, solver in kits.solvers():
        if solver.declaration is not None or run is not None and parse(run.level) < parse(solver.level):
            continue
        plugin = function(solver.plugin)(sub)
        if plugin is not None:
            out.append(plugin if sub.top is sub.root_part else _WholeDesign(plugin.name, plugin.writes, sub.top.path))
    return out


def backbone_of(sub: Subtree, digests=None, store=None) -> Backbone:
    """The backbone read from `sub` (the module's docstring), nothing of it read yet."""
    def entities(kind, read):
        return lambda: _kit_entities(kind, read, sub)

    def view(reader):
        return lambda: function(reader)(sub)

    return Backbone({"part": [PartKey(p.path) for p in sub.parts],
                     "cable": lambda: [CableKey(c.path) for c in sub.cables],
                     "thing": lambda: [EntityKey("thing", t.path) for t in held(sub.top, Thing)],
                     "flow_port": lambda: [EntityKey("flow_port", t.path) for t in held(sub.top, FlowPort)],
                     "port": lambda: [PortKey(str(q)) for p in sub.parts for q in p.ports.values() if q.via is None],
                     **{kind: entities(kind, read) for kind, read in kits.entity_readers().items()}},
                    {"leaf": lambda: ({k: (True, "") for k in sub.leaves}, {}),
                     **{v.name: view(v.reader) for v in kits.views()}}, digests=digests, store=store,
                    givens=lambda case: givens_on(sub.root_part, case), standing=lambda: _standing(sub))


def analysis_backbone(node, profile) -> Backbone:
    """The analysis backbone of `node`'s subtree (an evaluated `Built`), kept for the run while no other kit loads: it
    reads through the views of the kits there are."""
    store = memo("backbone")
    key = ("analysis", id(node), id(profile), generation())
    found = None if store is None else store.get(key)
    if found is not None and found[0] is node:
        return found[1]
    sub = Subtree(node.part, profile, [b.part for b in built_nodes(node) if b.part.kind != "tool"])
    sub.node = node
    backbone = backbone_of(sub, {v.name: lambda: identity(node) for v in kits.views() if v.keyed == "identity"},
                           run_store())
    if store is not None:
        store[key] = (node, backbone)
    return backbone
