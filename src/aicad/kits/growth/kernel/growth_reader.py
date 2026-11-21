"""The growth kit's kernel side (`aicad.kits.growth`; analysis layer spec §4 row P5, §2.8): its geometry and its
declarations' measurements.

- `growth_attributes(backbone, node, decl, profile)`: the backbone's `growth_tree:<path>@<anchor>` (each unit of
  `node` reached from the anchor through the connection graph, `kernel.connections`: its parent and where its joint to
  it sits), `growth_ports:<path>` (each unit's own ports and their points) and `growth_alpha:<path>` (each unit's α).
- `free_plugin(node, decl, profile, backbone)`: a `growth.free`'s plugin (the kit's `Solver.plugin`): the core solves
  it, composing whatever writes `temperature` by facet name (`aicad.analysis.kernel.compose`).
- `measure_free`, `measure_gap_hot`: `growth.free`'s line (the report) and `growth.gap_hot_ok`'s verdict.

It imports no other kit. Lengths in mm, the model's axes."""
import math

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Vec

from aicad.analysis.entity_keys import PartKey, PortKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.compose import solve
from aicad.analysis.kernel.stored import identity
from aicad.analysis.kernel.subtree import analysis_backbone
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.core.part import Port, port_origin
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.connections import graph
from aicad.kernel.evaluate import port_frame
from aicad.kernel.measure.base import _result
from aicad.kernel.measure.static import FramesMeet, cold_gap
from aicad.kernel.units import unit_of, units, view
from aicad.kits.growth import temperature_writers
from aicad.kits.growth.growth_data import figures
from aicad.materials.core import parse_expansion
from aicad.kits.growth.growth_model import BAND, FREE, Expansion, FreeGrowth, GrowthPart, GrowthPort, hot_gap
from aicad.process import material_of, project_materials
from aicad.kits.wood.kernel.wood_lints import extents
from aicad.kits.wood.wood_rules import grain_axis

GEOMETRIC = ("face", "datum", "frame", "pattern")  # the port kinds with a place (a power or motion port has none)


def _mean(points) -> tuple:
    points = [tuple(float(x) for x in p) for p in points]
    return tuple(sum(p[i] for p in points) / len(points) for i in range(3))


def _entry(link) -> tuple:
    """`(point, how)`: where a joint between two units sits: its screws' middle, a joint()'s anchor, a press fit's
    point, its contacts' middle by area, else its slides' middle (a carriage's place along its rail is its drive's:
    taken as held there)."""
    if link.screws:
        return _mean(s.point for s in link.screws), f"{len(link.screws)} screw(s)"
    if link.jointed is not None:
        return _mean([link.jointed.point]), "a joint()"
    if link.touch is not None:
        return _mean([link.touch.point]), "a press fit"
    if link.contacts:
        area = sum(c.area for c in link.contacts)
        return tuple(sum(c.centre[i] * c.area for c in link.contacts) / area for i in range(3)), "contact"
    return _mean(s.point for s in link.slides), "a slide (held where its drive holds it)"


def _centre(b) -> tuple:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(b.shape, props)
    c = props.CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def _grain(b, exp) -> tuple | None:
    """A wood unit's grain direction in the model's axes (`wood_rules.grain_axis` in its own axes, placed), else None
    (`exp`, its `Expansion`, has no along-grain α)."""
    if exp is None or exp.along is None:
        return None
    try:
        axis = grain_axis(b.part, extents(b.local_body.shape))[0]
        v = gp_Vec(*[1.0 if i == axis else 0.0 for i in range(3)])
        if b.placement is not None:
            v = v.Transformed(b.placement)
        return (v.X(), v.Y(), v.Z())
    except (AicadError, AttributeError, TypeError, ValueError):
        return None


def _anchor(flat, decl) -> tuple:
    """`(unit name, point)`: the unit `decl.anchor` is or holds, and the point held (a port's origin, else the
    unit's centre of volume)."""
    a = decl.anchor
    owner = port_origin(a).owner if isinstance(a, Port) else a
    name = unit_of(flat, owner)
    if name is None or name not in flat.children:
        raise AnalysisError(f"growth.free(anchor={a}): it is no part of {flat.part.path} with a body below it (an "
                            f"assembly: name one of its parts)", path=flat.part.path, source=decl.source,
                            code="missing-input")
    b = flat.children[name]
    if isinstance(a, Port):
        return name, tuple(float(x) for x in port_frame(b, port_origin(a)).frame.origin)
    if b.part is not owner:
        raise AnalysisError(f"growth.free(anchor={a}): an assembly or a part inside one unit; name the part with a "
                            f"body ({b.part.path}) or a port of it", path=flat.part.path, source=decl.source,
                            code="missing-input")
    if not b.solids():
        raise AnalysisError(f"growth.free(anchor={a}): it has no body to hold", path=flat.part.path,
                            source=decl.source, code="missing-input")
    return name, _centre(b)


def anchor_key(decl) -> str:
    return str(decl.anchor) if isinstance(decl.anchor, Port) else decl.anchor.path


def _material_name(part, profile):
    try:
        return material_of(part, profile).value
    except AicadError:  # a material the project does not define reads as unknown
        return None


def _own_expansion(own) -> tuple:
    """A class's `expansion`: `((nominal, low, high), None)`, from α in 1/K (a number, or `(nominal, low, high)`, low
    <= nominal <= high, each as `[materials.<name>] expansion` takes it), else `(None, why)`."""
    try:
        if isinstance(own, tuple) and len(own) == 3:
            got = tuple(parse_expansion(x) for x in own)
            if not got[1] <= got[0] <= got[2]:
                return None, f"(nominal, low, high) with low <= nominal <= high, got {own!r}"
            return got, None
        return (parse_expansion(own),) * 3, None
    except ValueError as err:
        return None, str(err)


def _triple(figure) -> tuple:
    """A banded registry value as `(nominal, low, high)`."""
    return (figure.number, *figure.band)


def expansion(part, profile) -> tuple:
    """`(Expansion, origin)` of `part`'s material, or `(None, why)`: its class's `expansion` (1/K), else the
    project's `[materials.<name>] expansion` (the core's material property), else the registry's (`growth_data`)."""
    name = _material_name(part, profile)
    shown = str(name)
    if hasattr(type(part), "expansion"):
        own = type(part).expansion
        figure, bad = _own_expansion(own)
        if figure is None:
            return None, f"{part.path}: {type(part).__name__}.expansion: {bad}"
        return Expansion(shown, figure, None, f"{type(part).__name__}.expansion = {own}/K (declared)"), "declared"
    given = material_property("expansion", name, profile) if isinstance(name, str) else None
    if given is not None and given[2]:
        return Expansion(shown, (given[0],) * 3, None, given[1]), "declared"
    across, along = figures(name, project_materials(profile))
    if across is not None:
        said = str(across.source) + (f"; along the grain {along.number * 1e6:.3g}e-6/K" if along is not None else "")
        return (Expansion(shown, _triple(across), None if along is None else _triple(along), said),
                across.source.kind)
    named = name not in (None, "None", "default")
    key = f"[materials.{name}] expansion = 23e-6" if named else "a material (material = \"...\")"
    return None, (f"{part.path}: its material {name if named else '(none named)'} has no thermal expansion (α) in "
                  f"aicad: give it in project.toml, {key} (1/K), or expansion = 23e-6 on {type(part).__name__}")


def growth_attributes(backbone, node, decl, profile) -> FreeGrowth:
    """Add `node`'s growth views for `decl` (a `growth.free`) to `backbone` (once each); its plugin."""
    scope = node.part.path
    anchor = anchor_key(decl)

    def tree():
        flat = view(node)
        g = graph(flat)
        root, point = _anchor(flat, decl)
        exps = {n: expansion(b.part, profile)[0] for n, b in g.kids.items()}
        out = {root: GrowthPart(None, point, _grain(g.kids[root], exps[root]), "the anchor")}
        todo = [root]
        while todo:
            nxt = []
            for a in todo:
                for b in sorted(g.neighbours(a)):
                    if b in out:
                        continue
                    point, how = _entry(g.link(a, b))
                    out[b] = GrowthPart(PartKey(g.kids[a].part.path), point, _grain(g.kids[b], exps[b]), how)
                    nxt.append(b)
            todo = sorted(nxt)
        return {PartKey(g.kids[n].part.path): (v, v.via) for n, v in out.items()}, {}

    def ports():
        values = {}
        for b in units(node).values():
            if b.part.kind == "tool":
                continue
            for p in b.part.ports.values():
                if p.via is not None or p.kind not in GEOMETRIC:
                    continue
                key = PortKey(str(p))
                try:
                    values[key] = (GrowthPort(PartKey(b.part.path), tuple(float(x) for x in
                                                                         port_frame(b, p).frame.origin)), "")
                except AicadError as err:
                    values[key] = (None, f"{p}: its place could not be read ({err})")
        return values, {}

    def expansions():
        return {PartKey(b.part.path): expansion(b.part, profile) for b in units(node).values()
                if b.part.kind != "tool"}, {}

    kept: dict = {}

    def once(name, make):
        def read():
            if name not in kept:
                kept[name] = make()
            return kept[name]
        return read

    plugin = FreeGrowth(scope, anchor, decl.t_ref, source=decl.source)
    tree_v, ports_v, exp_v = plugin.views
    # keyed by the scope's identity (its bodies, placements, materials), never read to key; the α by its value
    backbone.provide(tree_v, once(tree_v, tree), lambda: identity(node))
    backbone.provide(ports_v, once(ports_v, ports), lambda: identity(node))
    backbone.provide(exp_v, once(exp_v, expansions))
    return plugin


def free_plugin(node, decl, profile, backbone) -> FreeGrowth:
    """`decl`'s (a `growth.free`) plugin on `node`'s subtree, its views added to `backbone` (the kit's
    `Solver.plugin`). It cannot see the declarations of the same checks(), so a `network=` naming none is refused by
    the growth's own line (`growth_of`), not here: the core's solve for `aicad analyse`'s tables then reads whatever
    else writes `temperature` (a contract gap, spec §4.0c)."""
    return growth_attributes(backbone, node, decl, profile)


def _check_network(node, decl, declared) -> None:
    if decl.network is not None and not temperature_writers(declared, decl.network):
        said = ", ".join(d.label for d in temperature_writers(declared)) or "none"
        raise AnalysisError(f"{decl.label} reads the temperatures of the analysis named {decl.network!r}; "
                            f"{type(node.part).__name__}.checks() has {said} that solves them", path=node.part.path,
                            source=decl.source, code="missing-input")


def growth_of(node, decl, profile, declared=()) -> dict:
    """`decl` (a `growth.free`) solved on `node`'s subtree with what writes `temperature` in `declared` (composed by
    the core, by facet name), else each part's declared `service_temp`: facet -> `FacetValue` (strain, shift,
    temperature among them)."""
    declared = list(declared) or [decl]
    _check_network(node, decl, declared)
    return solve(node, decl, profile, declared)


def _vec(v, digits: int = 3) -> str:
    return "(" + ", ".join(f"{x:.{digits}f}" for x in v) + ")mm"


def _rel(node, key) -> str:
    """`key`'s path below `node`, else its whole path."""
    return key.path.removeprefix(node.part.path + ".")


def _temps_said(temps) -> str:
    if temps.writer == "declared.temperature":
        return "each part's declared service_temp (25°C where none is: a thermal.network in the same checks() solves them)"
    return f"solved by {temps.writer}"


def measure_free(node, decl, call):
    solved = growth_of(node, decl, call.profile, call.declared)
    strain, shift, temps = solved["strain"], solved["shift"], solved["temperature"]
    reached = len(strain.values) + len(strain.missing)
    moved = sorted(shift.values, key=lambda k: -math.dist(shift.values[k], (0, 0, 0)))
    most = ", ".join(f"{_rel(node, k)} {_vec(shift.values[k])}" for k in moved[:3]) or "none"
    msg = (f"{reached} parts from {_rel(node, PartKey(anchor_key(decl)))} at {decl.t_ref:g}°C assembly temperature, "
           f"their temperatures {_temps_said(temps)}; {len(shift.values)} ports shifted, the most: {most}")
    if strain.missing:
        gone = sorted(strain.missing)
        msg += (f"; no strain for {len(gone)}: " + "; ".join(strain.missing[k] for k in gone[:3])
                + (f" (+{len(gone) - 3} more)" if len(gone) > 3 else ""))
    msg += f"; {FREE}"
    return _result(node, decl, PASS, msg, inputs=tuple(strain.assumed))


def _growth_decl(node, decl, call):
    grown = decl.depends_on(call.declared)
    owner = type(node.part).__name__
    if not grown:
        named = f" named {decl.growth!r}" if decl.growth is not None else ""
        raise AnalysisError(f"{decl.label} reads shift[{decl.a}] and shift[{decl.b}]; no growth.free{named} grows "
                            f"them here: add yield growth.free(anchor=self.<frame>) in {owner}.checks()",
                            path=node.part.path, source=decl.source, code="missing-input")
    if len(grown) > 1:
        raise AnalysisError(f"{owner}.checks() declares {len(grown)} growth.free; say which it reads: "
                            f"growth.gap_hot_ok(..., growth=\"{grown[0].label}\") (each named with name=)",
                            path=node.part.path, source=decl.source, code="bad-check-args")
    return grown[0]


def measure_gap_hot(node, decl, call):
    """The cold gap (`cold_gap`'s nearest points, no body rebuilt hot) plus the ends' free growth along its normal,
    against `at_least` across its band."""
    g = _growth_decl(node, decl, call)
    solved = growth_of(node, g, call.profile, call.declared)
    strain, temps = solved["strain"], solved["temperature"]
    try:
        gap = cold_gap(node, decl.a, decl.b, label=decl.label, source=decl.source)
    except FramesMeet:
        raise AnalysisError(f"{decl.a} and {decl.b} are planes that meet: no gap between them",
                            path=node.part.path, source=decl.source, code="not-measurable") from None
    cold, p, q = gap.value, gap.p, gap.q
    if gap.normal is None or cold <= 1e-9:
        raise AnalysisError(f"{decl.a} and {decl.b} touch cold (0mm): a gap of 0 has no normal to grow "
                            f"along; they are a contact, not a clearance", path=node.part.path, source=decl.source,
                            code="not-measurable")
    backbone = analysis_backbone(node, call.profile)
    plugin = growth_attributes(backbone, node, g, call.profile)
    tree_v, _, exp_v = plugin.views
    tree = {k: v for k, (v, _) in backbone.attribute(tree_v).items()}
    exps = {k: v for k, (v, _) in backbone.attribute(exp_v).items() if v is not None}
    flat = view(node)
    keys = []
    for end in (decl.a, decl.b):
        name = unit_of(flat, port_origin(end).owner)
        key = None if name is None else PartKey(flat.children[name].part.path)
        if key is None or key not in tree:
            raise AnalysisError(f"{end}'s part is not joined to the anchor ({anchor_key(g)}) through "
                                f"screws, contacts or joints: no path to grow along", path=node.part.path,
                                source=decl.source, code="missing-input")
        keys.append(key)
    path_parts = set()
    for k in keys:
        while k is not None:
            path_parts.add(k)
            k = tree[k].parent
    gone = sorted(k for k in path_parts if k in strain.missing)
    if gone:
        raise AnalysisError("; ".join(strain.missing[k] for k in gone), path=gone[0].path, source=decl.source,
                            code="missing-input")
    t = {k: float(temps.values[k]) for k in path_parts}
    tb = {k: tuple(float(x) for x in temps.bands.get(k, (t[k], t[k]))) for k in path_parts}
    nominal, low, high = hot_gap(tree, exps, t, tb, g.t_ref, keys[0], p, keys[1], q, cold)
    limit = float(decl.at_least.value)
    inputs = (Input("cold gap", f"{cold:.4f}mm", "measured", f"the model as drawn, {gap.where_a} to {gap.where_b}"),
              Input("limit", f"{limit:g}mm", "declared", "growth.gap_hot_ok(min=)"),
              Input("band", BAND, "derived", "growth.free"), *strain.assumed, *temps.assumed)
    ends = "; ".join(f"{_rel(node, k)} at {t[k]:.1f}°C" for k in dict.fromkeys(keys))
    said = (f"hot {nominal:.3f}mm ({low:.3f} to {high:.3f}) from {cold:.3f}mm cold, its ends grown "
            f"{nominal - cold:+.3f}mm along the gap ({ends}; free expansion from {anchor_key(g)})")
    location = tuple((i + j) / 2 for i, j in zip(p, q))
    if high < limit:
        return _result(node, decl, FAIL, f"{said}: under {limit:g}mm across its band: open the gap cold, hold the "
                       f"parts from nearer the gap (anchor), or keep them cooler", nominal * mm, decl.at_least,
                       code="hot-gap", inputs=inputs, location=location)
    if low >= limit:
        return _result(node, decl, PASS, f"{said}: at least {limit:g}mm across its band", nominal * mm, decl.at_least,
                       inputs=inputs, location=location)
    return _result(node, decl, PASS, f"{said}: its band straddles {limit:g}mm: the assumed figures decide it; narrow "
                   f"them (a measured temperature, expansion = on the part's class) or allow('hot-gap-band', "
                   f"reason=...)", nominal * mm, decl.at_least, warns="hot-gap-band", inputs=inputs, location=location)


__all__ = ["expansion", "free_plugin", "growth_attributes", "growth_of", "measure_free", "measure_gap_hot"]
