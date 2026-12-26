"""The thermal kit's kernel side: the network's geometry and the thermal declarations' measurements (analysis layer
spec §4 row P3, §2.8).

- `scope_attributes(backbone, node, profile)`: the backbone's `thermal_nodes:<path>` (each leaf unit of `node` with
  a body: its surface, its exposed surface, its emissivity band, conductivity and V/A) and `thermal_links:<path>` (each
  pair of units in planar contact: the connection graph's patches, `kernel.connections`, their area and the joint's
  contact conductance band). Heat round two: a cable is split into segments along its length (`_split_cable`), its
  ends linked to the parts its ends land on through its conductors.
- `measure_network`, `measure_temps`: `thermal.network`'s line (the report) and `thermal.temps_ok`'s verdict.
- `network_plugin(node, decl, profile, backbone)`: a network's plugin (the kit's `Solver.plugin`: the core solves it,
  `aicad analyse`, the solve before the checks spread); `network_of` its facets. It imports no other kit: the
  heat it reads is the `heat` facet, by name (the electrics kit's fallback writes it).

Areas from OCCT in mm² (m² for the plugin), lengths in mm (m)."""
import math
from dataclasses import dataclass, replace

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.compose import solve, solved
from aicad.analysis.kernel.stored import identity
from aicad.analysis.kernel.subtree import analysis_backbone, built_nodes
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.core.foretold import Foretold, granted
from aicad.core.part import Part, port_origin
from aicad.core.sources import Source
from aicad.core.thing import Thing
from aicad.errors import AicadError
from aicad.kernel.connections import graph
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import is_planar, plane_normal
from aicad.kernel.members import own_axes
from aicad.kernel.measure.base import check_result
from aicad.kernel.units import units, view
from aicad.kits.thermal import NetworkAnalysis
from aicad.kits.thermal.thermal_data import (
    ThermalFigure,
    contact_conductance,
    joint_family,
    thermal_material,
)
from aicad.kits.thermal.kernel.thermal_bodies import BodyReader
from aicad.kits.thermal.thermal_network import MAX_SEGMENTS, SEGMENT_MM, UNORDERED, Air, Cover, ThermalNetwork
from aicad.kits.thermal.thermal_nodes import AIR_RHO_CP, CONDUCTOR, WIRE, TouchArea, ThermalLink, ThermalNode, shares
from aicad.kits.thermal.thermal_still import ROOM, AirRound, StillSkin, air_round
from aicad.profile import surroundings
from aicad.process import heat_capacity, material_of, project_materials
from aicad.run_context import case_moments
from aicad.traits import has

AMBIENT_BY = "thermal.network(ambient=)"


def _area_volume(shape) -> tuple:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    area = props.Mass()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return float(area), float(abs(props.Mass()))


def _material(part, profile):
    try:
        name = material_of(part, profile).value
    except AicadError:  # a material the project does not define reads as unknown
        name = None
    made = thermal_material(name, project_materials(profile))
    given = material_property("conductivity", name, profile)
    if given is not None and given[2]:  # the project's [materials.<name>] conductivity
        made = replace(made, conductivity=ThermalFigure(given[0], given[0], given[0],
                                                        Source(given[1], "declared in the project", "typical")))
    declared = type(part).emissivity if hasattr(type(part), "emissivity") else None
    if isinstance(declared, (int, float)) and not isinstance(declared, bool) and 0 <= declared <= 1:
        fig = ThermalFigure(float(declared), float(declared), float(declared),
                            Source(f"{type(part).__name__}.emissivity", "declared on the part's class", "typical"))
        made = replace(made, emissivity=fig)
    return made


def capacity(built, profile) -> float | None:
    """What warms `built` by a degree, J/K (`_holds`)."""
    return _holds(built, _area_volume(built.shape)[1] if built.solids() else 0.0, profile)


def _holds(built, volume: float, profile) -> float | None:
    """What warms `built` (a part, or a unit of several, of `volume` mm³) by a degree, J/K: each body's own material; None
    where one gives no specific heat or density."""
    bodies = [x for x in built_nodes(built) if not x.children and x.solids()] or [built]
    out = 0.0
    for x in bodies:
        per = heat_capacity(x.part, profile)
        if per is None:
            return None
        out += per * (volume if x is built else _area_volume(x.shape)[1]) * 1e-9
    return out


def scope_attributes(backbone, node, profile) -> str:
    """Add `node`'s thermal nodes and links to `backbone` (once); its scope's name (`node`'s path)."""
    scope = node.part.path

    def make():
        flat = view(node)
        g = graph(flat)
        kids = units(node)
        mats, raw = {}, {}
        for name, b in kids.items():
            if b.part.kind == "tool" or not b.solids():
                continue
            area, volume = _area_volume(b.shape)
            if area <= 0:
                continue
            raw[name] = (b, area, volume)
            mats[name] = _material(b.part, profile)
        bodies = BodyReader({name: b for name, (b, _, _) in raw.items()})
        contact: dict = {name: 0.0 for name in raw}
        covers: dict = {name: [] for name in raw}  # (its contact's area, mm², the way its skin faces there)
        links = {}
        touches: dict = {}  # a cable's unit name -> [(its contact's centre, area, other unit's name)]
        names = sorted(n for n in g.kids if n in raw)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if g.boxes[a].IsOut(g.boxes[b]):
                    continue
                found = g.link(a, b).contacts
                if not found:
                    continue
                area = sum(c.area for c in found)
                for c in found:
                    for name in (a, b):
                        sense = 1.0 if c.a == name else -1.0
                        covers[name].append((c.area, tuple(sense * float(x) for x in c.normal)))
                contact[a] += area
                contact[b] += area
                for x, y in ((a, b), (b, a)):
                    if has(raw[x][0].part, "cable"):
                        touches.setdefault(x, []).extend((c.centre, c.area, y) for c in found)
                hc = contact_conductance(mats[a], mats[b])
                ka, kb = PartKey(raw[a][0].part.path), PartKey(raw[b][0].part.path)
                _join(links, ka, kb, ThermalLink(area * 1e-6, (hc.nominal, hc.low, hc.high), joint_family(hc),
                                                 tuple(bodies.patch(c, a, b) for c in found)),
                      f"{area:.0f}mm² ({hc.source.title})")
        nodes = {}
        for name, (b, area, volume) in raw.items():
            m = mats[name]
            e = m.emissivity
            exposed = max(area - contact[name], 0.0)
            cable = has(b.part, "cable")
            sees, skin = ((), _lying(4 * volume / area * 1e-3)) if cable else bodies.openings(name)
            whole = sum(x.share for x in skin) or 1.0
            made = ThermalNode(
                area * 1e-6, area * 1e-6, (e.nominal, e.low, e.high),
                None if m.conductivity is None else m.conductivity.nominal, volume / area * 1e-3,
                cable, body=bodies.slabs(name), holds=_holds(b, volume, profile), sees=shares(sees, 1e6 / area),
                skin=tuple(x._replace(share=x.share / whole) for x in skin))
            for held, normal in covers[name]:
                made = made.covered(held * 1e-6, normal)
            nodes[PartKey(b.part.path)] = (replace(made, exposed=exposed * 1e-6), f"{m.name}: {exposed:.0f} of {area:.0f}mm² exposed")
        by_path = {x.part.path: x for x in built_nodes(node)}
        unit_of = {raw[n][0].part.path: n for n in raw}
        splits = {}
        for name, (b, area, volume) in sorted(raw.items()):
            if has(b.part, "cable"):
                split = _split_cable(b, area, volume, touches.get(name, []), raw, by_path, nodes, links)
                if split is not None:
                    splits[split.key] = split
        _relink(splits, links, raw, unit_of)
        return nodes, links

    kept: dict = {}

    def both():
        if not kept:
            kept["v"] = make()
        return kept["v"]

    # P4: keyed by the scope's identity (its bodies, placements, materials and the profile), never read to key
    backbone.provide(f"thermal_nodes:{scope}", lambda: (both()[0], {}), lambda: identity(node))
    backbone.provide(f"thermal_links:{scope}", lambda: (both()[1], {}), lambda: identity(node))
    return scope


def _lying(across: float) -> tuple:
    """A cable's skin, `across` m thick: a cylinder's lying down (assumed: it is routed more level than plumb), its air's way
    half round it."""
    return (StillSkin(1.0, 0, math.pi / 2 * across),)


CU_K = 385.0  # W/(m·K): copper's thermal conductivity (typical, annealed)


def _join(links: dict, a, b, link: ThermalLink, said: str) -> None:
    """Add `link` between `a` and `b`, in parallel with what already joins them: one of its own family there (a short
    cable with both ends on one part) takes its area, one of another family stays a path of its own."""
    key = (a, b, link.family)
    if key in links:
        had, words = links[key]
        link, said = replace(link, area=had.area + link.area, patches=had.patches + link.patches), f"{words}; {said}"
    links[key] = (link, said)


def _ends_of(cable, by_path) -> list:
    """Each end of `cable`: `(its world point, the path of the part it lands on)`, or [] where an end's place is not
    read."""
    out = []
    for port in cable.ends:
        origin = port_origin(port)
        built = by_path.get(origin.owner.path)
        if built is None:
            return []
        try:
            frame = port_frame(built, origin)
        except AicadError:
            return []
        out.append((tuple(float(x) for x in frame.frame.origin), origin.owner.path))
    return out if len(out) == 2 else []


def _unit_of(path: str, unit_of: dict) -> str | None:
    """The unit (the network's node) holding the part at `path`: its own, else the nearest enclosing one's."""
    while path:
        if path in unit_of:
            return unit_of[path]
        path = path.rpartition(".")[0]
    return None


@dataclass(frozen=True)
class _Split:
    """A cable split by `_split_cable`: its key, its segments, its two ends' points `a` and `b`, its contacts by the
    other part's key (`[(segment index, area mm²), ...]`, in its contacts' order), its ends' landings `[(segment
    index, the path landed on)]`, and its conductors' end link and words."""

    key: PartKey
    segs: tuple
    a: tuple
    b: tuple
    patches: dict
    landings: tuple
    g_end: float
    said: str

    def at(self, point) -> int:
        """The segment nearest `point`, by its distance from the cable's two ends (assumed)."""
        da, db = math.dist(point, self.a), math.dist(point, self.b)
        n = len(self.segs)
        return min(n - 1, int(n * da / (da + db))) if da + db > 0 else 0


def _split_cable(b, area, volume, touches, raw, by_path, nodes, links) -> _Split | None:
    """Heat round two: cable `b` (its node already in `nodes`) as segments of at most `SEGMENT_MM` along its length
    (`MAX_SEGMENTS` at most; its length its surface² / (4π·volume), a tube's), each segment its share of the surface
    and of its heat, its exposed surface less the contacts on it (each on the segment nearest it, `_Split.at`);
    neighbours linked by its conductors' axial conductance (copper, `CU_K`, its cores' section). Its contacts and its
    ends' landings are linked by `_relink`, once every cable is split. A cable whose ends are not read or that has no
    core section stays one node, as before (None)."""
    key = PartKey(b.part.path)
    spec = b.part.spec  # a part with the cable trait is a `Cable`: its catalogue spec and its two ends
    mm2 = None if spec.mm2 is None else spec.mm2.value
    cores = spec.cores
    ends = _ends_of(b.part, by_path)
    if not mm2 or not ends or volume <= 0 or key not in nodes:
        return None
    length = area * area / (4 * math.pi * volume)  # mm
    n = max(1, min(MAX_SEGMENTS, math.ceil(length / SEGMENT_MM)))
    base, why = nodes.pop(key)
    g_axial = CU_K * float(mm2) * cores * 1e-6 / (length / n * 1e-3)  # W/K: one segment's conductors, end to end
    (pa, ta), (pb, tb) = ends
    segs = tuple(EntityKey("segment", f"{b.part.path}#{i}") for i in range(n))
    split = _Split(key, segs, pa, pb, {}, ((0, ta), (n - 1, tb)), 2 * g_axial,
                   f"its {cores} x {float(mm2):g}mm² conductors")
    placed = [0.0] * n
    for centre, c_area, other in touches:
        i = split.at(centre)
        placed[i] += c_area
        split.patches.setdefault(PartKey(raw[other][0].part.path), []).append((i, c_area))
    own = base.area / n
    free = [max(own - placed[i] * 1e-6, 0.0) for i in range(n)]
    scale = base.exposed / sum(free) if sum(free) > 0 else 0.0  # a segment's contacts past its surface: the rest's
    for i, sk in enumerate(segs):
        nodes[sk] = (ThermalNode(own, free[i] * scale, base.emissivity, base.conductivity, base.length, base.cable,
                                 of=key, share=1.0 / n), f"{why}; segment {i + 1} of {n} ({length / n:.0f}mm)")
    for i in range(n - 1):
        _join(links, segs[i], segs[i + 1], ThermalLink(g_axial, WIRE, CONDUCTOR),
              f"{split.said}, {length / n:.0f}mm")
    return split


def _relink(splits: dict, links: dict, raw: dict, unit_of: dict) -> None:
    """Every contact of a split cable onto the segments it lies on, area by area (both sides' where both are split
    cables: a contact patch is listed in the same order from each side), and each split cable's ends onto what they
    land on (where that is a split cable, its segment nearest the end): the conductors carry heat into it whether or not
    the jacket touches it too."""
    for key in [k for k in links if k[0] in splits or k[1] in splits]:
        a, c, _ = key
        lk, said = links.pop(key)
        sides = []
        for me, other in ((a, c), (c, a)):
            if me in splits:  # (a link the contacts did not place: on its first segment)
                sides.append([(splits[me].segs[i], v) for i, v in splits[me].patches.get(other, [(0, 1.0)])])
            else:
                sides.append(None)
        if sides[0] is None:
            sides[0] = [(a, v) for _, v in sides[1]]
        if sides[1] is None:
            sides[1] = [(c, v) for _, v in sides[0]]
        total = sum(v for _, v in sides[0]) or 1.0
        merged: dict = {}
        for i, ((x, v), (y, _)) in enumerate(zip(sides[0], sides[1])):
            had, held = merged.get((x, y), (0.0, ()))
            merged[(x, y)] = had + v, held + lk.patches[i:i + 1]
        for pair, (v, held) in merged.items():
            _join(links, *pair, replace(lk, area=lk.area * v / total, patches=held), said)
    for split in splits.values():
        for (i, path), point in zip(split.landings, (split.a, split.b)):
            unit = _unit_of(path, unit_of)
            if unit is None:
                continue
            other = PartKey(raw[unit][0].part.path)
            if other == split.key:
                continue
            onto = other if other not in splits else splits[other].segs[splits[other].at(point)]
            _join(links, split.segs[i], onto, ThermalLink(split.g_end, WIRE, CONDUCTOR, (TouchArea(
                split.g_end, (tuple(x * 1e-3 for x in point),)),)),
                  f"{split.said} into {path.rpartition('.')[2]}, half a segment")


def _air(enc, j: int, node, there: AirRound) -> Air:
    along = None if enc.along is None else tuple(float(x) for x in sum(c * a for c, a in zip(enc.along, own_axes(node))))
    return Air(tuple(p.path for p in enc.inside), tuple(p.path for p in enc.walls), enc.flow / 3600.0,
               _coefficient(enc.convection, there), enc.name or f"{node.part.path}#air{j}", along,
               there.still if enc.convection.still else None, AIR_RHO_CP * there.carries)


def _coefficient(convection, there: AirRound) -> tuple:
    """`(nominal, low, high)`: as stated, for a draught as fast in the air that is there; or what still air's own is times."""
    f = convection.figure
    given = f.nominal, f.low, f.high
    return given if convection.still else tuple(h * by for h, by in zip(given, there.draught))


def _ambient(decl, around) -> tuple:
    """`(how warm it is round the scope, who says so)`: a sim's (or the run's) temperature before the network's own `ambient=`, and that
    before another planet's; a thing's is its own."""
    if isinstance(decl.ambient, Thing):
        return EntityKey("thing", decl.ambient.path), AMBIENT_BY
    if around.temperature is not None or (decl.ambient is None and around.planet is not None):
        if around.celsius is None:
            raise AnalysisError(f"{decl.label}: nothing says how warm it is on {around.where.name}: say its temperature=", source=decl.source,
                                code="bad-surroundings")
        return around.celsius, f"surroundings: {around.said()}"
    return ROOM if decl.ambient is None else decl.ambient, AMBIENT_BY


def _plugin(node, decl) -> ThermalNetwork:
    scope, around = node.part.path, surroundings()
    (ambient, by), there = _ambient(decl, around), air_round(around)
    why = decl.convection.text + (f"; its figures for {around.said()}" if around else "")
    return ThermalNetwork(scope, ambient, _coefficient(decl.convection, there), why, source=decl.source,
                          airs=tuple(_air(e, j, node, there) for j, e in enumerate(decl.enclosures)),
                          still=there.still if decl.convection.still else None, joints=there.joints, ambient_by=by,
                          insulated=tuple(x.path for x in decl.insulated if isinstance(x, Part)),
                          covers=tuple(c for x in decl.insulated if not isinstance(x, Part) for c in _covers(node, x)))


def _covers(node, ref) -> list:
    """The faces `ref` names, each as a `Cover` of the network's node its part is in."""
    held = {b.part.path: b.part.path for b in units(node).values()}
    path = ref.node.path
    unit = _unit_of(path, held)
    if unit is None:
        raise AnalysisError(f"thermal.network(insulated=) names {ref}, a face of no part of {node.part.path}", path=path,
                            code="bad-check-args")
    out = []
    for face in (key.face for key in node.faces(ref)):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        flat = plane_normal(face) if is_planar(face) else None
        at = props.CentreOfMass()
        out.append(Cover(unit, float(props.Mass()) * 1e-6, tuple(x * 1e-3 for x in (at.X(), at.Y(), at.Z())) if flat else None,
                         tuple(float(x) for x in flat) if flat else None))
    return out


def network_plugin(node, decl, profile, backbone) -> ThermalNetwork:
    """`decl`'s (a `thermal.network`) plugin on `node`'s subtree, its scope's views added to `backbone` (the kit's
    `Solver.plugin`: the core solves it, `aicad.analysis.kernel.compose`)."""
    scope_attributes(backbone, node, profile)
    return _plugin(node, decl)


def network_of(node, decl, profile, declared=()) -> dict:
    """`decl` (a `thermal.network`) solved on `node`'s subtree: facet -> `FacetValue` (temperature and heat)."""
    return solve(node, decl, profile, declared)


def _rel(node, key) -> str:
    base = node.part.path + "."
    return key.path[len(base):] if key.path.startswith(base) else key.path


def measure_network(node, decl, call):
    found = solved(node, decl, call)
    temps, heat = found["temperature"], found["heat"]
    parts = {k: t for k, t in temps.values.items() if k.kind == "part"}
    total = sum(heat.values.values())  # every one on a node: the solve refuses a stray
    hot = sorted(parts, key=lambda k: -parts[k])[:3]
    shown = ", ".join(f"{_rel(node, k)} {parts[k]:.1f}°C ({temps.bands[k][0]:.1f} to {temps.bands[k][1]:.1f})"
                      for k in hot)
    biot = next((i for i in temps.assumed if i.name == "not isothermal"), None)
    caveat = f"; not isothermal (Biot over 0.1): {biot.value}" if biot is not None else ""
    coupled = next((i for i in temps.assumed if i.name == "coupled"), None)
    caveat += f"; coupled: {coupled.value}" if coupled is not None else ""
    ambient, covers = (next(i.value for i in temps.assumed if i.name == name) for name in ("ambient", "band"))
    msg = (f"{len(parts)} parts as nodes at {ambient} ambient, {total:.3g}W in all; hottest: {shown}; the "
           f"bands cover {covers}{caveat}")
    twice = analysis_backbone(node, call.profile).attribute("stated_twice")
    if twice:
        said = "; ".join(f"{_rel(node, k)} by {', '.join(lines)}" for k, (lines, _) in sorted(twice.items()))
        return check_result(node, decl, PASS, f"{msg}; heat stated twice, the lines added up: {said}: keep one "
                       f"thermal.source per part, or allow('heat-stated-twice', reason=...)",
                       warns="heat-stated-twice", inputs=tuple(temps.assumed))
    return check_result(node, decl, PASS, msg, inputs=tuple(temps.assumed))


def _network(node, decl, call):
    """The `thermal.network` of the same checks() that `decl` (a `thermal.temps_ok`) reads: the one named by its
    `network=`, else the only one; refused when there is none or several and no name says which."""
    nets = [d for d in call.declared if isinstance(d, NetworkAnalysis)]
    owner = type(node.part).__name__
    if decl.network is not None:
        named = [d for d in nets if d.label == decl.network]
        if not named:
            said = ", ".join(d.label for d in nets) or "none"
            raise AnalysisError(f"{decl.label} reads the thermal.network named {decl.network!r}; {owner}.checks() "
                                f"declares {said}", path=decl.part.path, source=decl.source, code="missing-input")
        return named[0]
    if not nets:
        raise AnalysisError(f"{decl.label} reads temperature[{decl.part.path}]; nothing solves it here: add yield "
                            f"thermal.network(ambient=...) in {owner}.checks()",
                            path=decl.part.path, source=decl.source, code="missing-input")
    if len(nets) > 1:
        raise AnalysisError(f"{decl.label}: {owner}.checks() declares {len(nets)} thermal networks "
                            f"({', '.join(d.label for d in nets)}); say which it reads: thermal.temps_ok(..., "
                            f"network=\"{nets[0].label}\") (each named with name=)",
                            path=decl.part.path, source=decl.source, code="bad-check-args")
    return nets[0]


def _unordered(node, decl, call) -> str:
    """What to say of a `temps_ok`'s part in an enclosure with a flow whose way is not given; "" elsewhere."""
    path = decl.part.path
    for enc in _network(node, decl, call).enclosures:
        if enc.flow and enc.along is None and any(path == p.path or path.startswith(p.path + ".") or
                                                  p.path.startswith(path + ".") for p in (*enc.inside, *enc.walls)):
            return f"; the air inside is one temperature all through{UNORDERED}"
    return ""


def measure_temps(node, decl, call):
    """Every node of `decl.part` (itself, or each part below it) against `below`: too hot when any node's band is all
    at or over it (named: the one whose band's bottom is highest); under it when every node's band is all under it
    (named: the highest top); else a pass that warns `temperature-band` (named: the straddling node with the highest
    top), which `allow('temperature-band', reason=...)` takes."""
    target = decl.part
    temps = solved(node, _network(node, decl, call), call)["temperature"]
    keys = [k for k in temps.values if k.kind == "part" and (k.path == target.path
                                                             or k.path.startswith(target.path + "."))]
    if not keys:
        raise AnalysisError(f"{decl.label}: {target.path} is no node of the network on {node.part.path} (a part with "
                            f"a body below it)", path=target.path, source=decl.source, code="missing-input")
    order = _unordered(node, decl, call)
    inputs = (Input("limit", f"{decl.below:g}°C", "declared", "thermal.temps_ok(below=)"), *temps.assumed)

    def where(k) -> str:
        lo, hi = temps.bands[k]
        return f"{_rel(node, k)} {temps.values[k]:.1f}°C ({lo:.1f} to {hi:.1f})"

    def foretold(k) -> list:
        settled = ", once it has stopped warming" if case_moments.get() is None else ""  # a case in time says when itself
        return [Foretold(decl.label, f"a thermocouple on {k.path}{settled}", "°C", "running",
                         temps.values[k], *temps.bands[k], at_most=decl.below, parts=(k.path,),
                         assumes=granted(temps.assumed))]

    over = [k for k in keys if temps.bands[k][0] >= decl.below]
    if over:
        worst = max(over, key=lambda k: temps.bands[k][0])
        others = f" (and {len(over) - 1} more of its parts)" if len(over) > 1 else ""
        return check_result(node, decl, FAIL, f"over {decl.below:g}°C across its band: {where(worst)}{others}: shed more "
                       f"heat (a larger or anodised surface, a better joint to the frame) or give off less{order}",
                       temps.values[worst], decl.below, code="too-hot", inputs=inputs)
    straddle = [k for k in keys if temps.bands[k][1] >= decl.below]
    if not straddle:
        worst = max(keys, key=lambda k: temps.bands[k][1])
        return check_result(node, decl, PASS, f"under {decl.below:g}°C across its band: {where(worst)}{order}",
                       temps.values[worst], decl.below, inputs=inputs, foretells=foretold(worst))
    worst = max(straddle, key=lambda k: temps.bands[k][1])
    others = f" (and {len(straddle) - 1} more of its parts)" if len(straddle) > 1 else ""
    return check_result(node, decl, PASS, f"its band straddles {decl.below:g}°C: {where(worst)}{others}: the assumed "
                   f"figures decide it; narrow them (thermal.convection(h, low, high) measured, emissivity = on the "
                   f"part's class) or allow('temperature-band', reason=...){order}", temps.values[worst], decl.below,
                   warns="temperature-band", inputs=inputs, foretells=foretold(worst))
