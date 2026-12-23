"""What is given in a case (`aicad.core.situation`), as the facets it stands for: `givens_on(root, case)` reads the
case's `Given`s and the values the design's things state of themselves (a `Room` whose `temperature` is 21) as facet ->
{entity key: (value, words)}, which the scheduler lays over what the analyses solve (`scheduler.run`).

A subject is an entity of the facet's kinds: a part, a port, a flow port, a thing or a kit's own at the part's path
(`subject_keys`). A value given of an assembly holds of the parts below it, the nearest one named first, but for a facet
that is a sum (`Facet.mapping`): 5W given of a machine is not 5W of each screw.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Mapping

from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey, PortKey
from aicad.analysis.facets import FACETS, AnalysisError, Facet, facet_named
from aicad.core.connect import FlowPort
from aicad.core.graph import Node, root_of, walk
from aicad.core.part import Part, Port, port_origin
from aicad.core.situation import Subject
from aicad.core.thing import Thing, things_of
from aicad.core.units import value_text
from aicad.errors import AicadError
from aicad.traits import has


def holder_of(subject) -> Part:
    """The part whose tree `subject` (a part, a port, a thing, a flow port) is in: itself, or the nearest that holds it."""
    node = subject.owner if isinstance(subject, Port) else subject.part if _kits_own(subject) else subject
    while not isinstance(node, Part):
        node = node._owner
        if node is None:
            raise AnalysisError(f"{subject} is in no part", code="bad-sim")
    return node


def _kits_own(subject) -> bool:
    return not isinstance(subject, (Node, Port)) and isinstance(subject, Subject)


def own_key(subject, spec: Facet) -> EntityKey | None:
    """`subject`'s own entity among `spec`'s kinds, or None where it is of none of them."""
    if _kits_own(subject):
        kinds = {subject.entity[0]: EntityKey(*subject.entity)}
    elif isinstance(subject, Port):
        kinds = {"port": PortKey(str(port_origin(subject)))}  # one an assembly passes on is the part's own
    elif isinstance(subject, FlowPort):
        kinds = {"flow_port": EntityKey("flow_port", subject.path)}
    elif isinstance(subject, Thing):
        kinds = {"thing": EntityKey("thing", subject.path)}
    elif isinstance(subject, Part):
        kinds = {"cable": CableKey(subject.path)} if has(subject, "cable") else {}
        kinds["part"] = PartKey(subject.path)
        for kind in spec.per:  # a kit's kind, at the part's path (an assembly's first mode)
            kinds.setdefault(kind, EntityKey(kind, subject.path))
        for core in ("port", "flow_port", "thing"):
            kinds.pop(core, None)
    else:
        return None
    return next((key for kind, key in kinds.items() if kind in spec.per), None)


def subject_keys(subject, spec: Facet) -> list:
    """The entities `subject` stands for in `spec`: its own, and, for an assembly and a facet that is no sum, those of
    the parts below it."""
    own = own_key(subject, spec)
    if own is None:
        return []
    if own.kind not in ("part", "cable") or spec.mapping == "conservative" or not subject.children:
        return [own]
    return [own, *(k for p in walk(subject) if p is not subject and (k := own_key(p, spec)) is not None)]


def _read(subject, facet: str, value, source: str | None) -> tuple:
    """`(the facet, its value)` of one given, refused as `bad-sim` where it is no such thing."""
    try:
        spec = facet_named(facet)
        if own_key(subject, spec) is None:
            what = subject.path if isinstance(subject, Node) else value_text(subject)
            raise AnalysisError(f"{facet} is of a {' or a '.join(spec.per)}, and {what} is none")
        return spec, spec.value_of(value)
    except AicadError as err:
        raise AnalysisError(f"given {facet}: {err}", source=source, code="bad-sim") from None


def _stated(root) -> list:
    """`(thing, facet, value)` of each value a thing in `root`'s tree states of itself that is a facet of things."""
    names = [name for name, spec in FACETS.items() if "thing" in spec.per]
    return [(t, n, v) for t in things_of(root) for n in names if (v := getattr(t, n, None)) is not None]


def givens_on(root, case) -> Mapping:
    """The module's: facet -> {key: (value, words)} in `case` (a `Case`, None at rest) on `root`'s tree."""
    out: dict = {}
    for thing, name, value in _stated(root):
        spec, read = _read(thing, name, value, thing._source)
        out.setdefault(name, {})[own_key(thing, spec)] = (read, f"{type(thing).__name__} {thing.path}'s own")
    near: dict = {}  # how near the subject that gave each value is: the deepest wins
    for g in () if case is None else case.givens:
        spec, read = _read(g.subject, g.facet, g.value, g.source)
        if root_of(holder_of(g.subject)) is not root:
            raise AnalysisError(f"given {g.facet} of {g.subject}, which is not in {root.path}", source=g.source,
                                code="bad-sim")
        depth = str(g.subject).count(".")
        for key in subject_keys(g.subject, spec):
            if near.get((g.facet, key), -1) <= depth:
                near[g.facet, key] = depth
                out.setdefault(g.facet, {})[key] = (read, f"given in '{case.label}'")
    return out
