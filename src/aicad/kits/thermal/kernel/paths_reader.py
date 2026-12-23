"""The views `thermal.paths` solves (`aicad.kits.thermal.thermal_paths`): a design's heat junctions, with what the bodies at
each hold, and the paths between them."""
from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.core.connect import FlowPort, junctions
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.thing import Thing, things_of
from aicad.kits.thermal.kernel.thermal_reader import capacity
from aicad.kits.thermal.thermal_paths import HeatLink, HeatNode, HeatPath, HeatPaths


def _key(end: FlowPort) -> EntityKey:
    return EntityKey("flow_port", end.path)


def _paths(sub) -> list:
    return [t for t in things_of(sub.top) if isinstance(t, HeatPath)]


def paths_plugin(sub) -> HeatPaths | None:
    return HeatPaths() if _paths(sub) else None


def _passes(path: HeatPath) -> tuple:
    got, within = float(path.passes), float(path.within)
    if not got >= 0 or not 0 <= within < 1:
        raise ModelError(f"{path.path} passes {got:g} W/K, within {within:g} of it: 0 or more, within a share under 1", path=path.path,
                         code="bad-call-args", source=path._source)
    return got, within


def heat_conductances(sub) -> tuple:
    return {EntityKey("thing", p.path): (_passes(p), f"{type(p).__name__} {p.path}'s own")
            for p in _paths(sub)}, {}


def _read(sub) -> tuple:
    """`(nodes, links)`: junctions that share a thing or a part are one, for it is at one temperature all through."""
    if "heat_paths" in sub.kept:
        return sub.kept["heat_paths"]
    found = junctions(sub.top, "heat")
    top = list(range(len(found)))

    def find(i: int) -> int:
        while top[i] != i:
            i = top[i]
        return i
    at, first = {}, {}
    for i, junction in enumerate(found):
        for end in junction.ends:
            at[end] = i
            if not isinstance(end._owner, HeatPath):
                top[find(i)] = find(first.setdefault(end._owner, i))
    groups: dict = {}
    for i, junction in enumerate(found):
        groups.setdefault(find(i), []).extend(junction.ends)
    number = {root: n for n, root in enumerate(groups)}
    built = {b.part: b for b in sub.nodes}
    nodes = {}
    for root, ends in groups.items():
        owners = [o for o in dict.fromkeys(e._owner for e in ends) if not isinstance(o, HeatPath)]
        holds, unknown, keys = 0.0, "", []
        for o in owners:
            if isinstance(o, Part):
                got, key = capacity(built[o], sub.profile), PartKey(o.path)
            else:
                got, key = _own(o), EntityKey("thing", o.path)
            keys.append(key)
            if got is None:
                unknown = unknown or o.path
            else:
                holds += got
        node = HeatNode((*keys, *map(_key, ends)), None if unknown else holds, unknown)
        nodes[_key(ends[0])] = (node, "")
    links = {EntityKey("thing", p.path): (HeatLink(EntityKey("thing", p.path), number[find(at[p.a])], number[find(at[p.b])],
                                                   (_key(p.a), _key(p.b))), "") for p in _paths(sub)}
    # numbered in the order the nodes are listed
    sub.kept["heat_paths"] = nodes, links
    return nodes, links


def _own(thing: Thing) -> float:
    try:
        holds = thing.holds
    except AttributeError:
        return 0.0
    if not holds >= 0:
        raise ModelError(f"{thing.path} holds {holds:g} J/K: 0 or more", path=thing.path, code="bad-call-args",
                         source=thing._source)
    return float(holds)


def heat_nodes(sub) -> tuple:
    return _read(sub)[0], {}


def heat_links(sub) -> tuple:
    return _read(sub)[1], {}
