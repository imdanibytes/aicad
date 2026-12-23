"""The flow kit's kernel side: its declarations' plugins, with the meshes they read as views of the backbone, and what
their lines say. One mesh of a part serves every solve that reads it (`bodies`), so their fields are on the same points."""
import numpy as np

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.part_mesh import view
from aicad.analysis.kernel.stored import identity
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.core.units import mm
from aicad.kernel.evaluate import port_frame
from aicad.kernel.measure.base import _placed_bodies, _result
from aicad.kits.flow import FlowAnalysis
from aicad.kits.flow.coupled import Bends, FlowPast, HeatInside, FluidSpace
from aicad.kits.flow.kernel.region import fluid_mesh, wetted
from aicad.materials import value
from aicad.process import material_of, project_materials
from aicad.structure.frame import _cores

MOST_CORES = 4  # a flow of these sizes gains nothing from more


def _key(part) -> PartKey:
    return PartKey(part.path)


def _below(node, part) -> str:
    return part.path[len(node.part.path) + 1:]


def _figure(part, profile, name: str) -> float:
    material = material_of(part, profile).value
    found = material_property(name, material, profile)
    if found is None:
        raise AnalysisError(f"{part.path}: its material {material} has no {name}: give it in project.toml, "
                            f"[materials.{material}] {name}", path=part.path, code="missing-input")
    return float(found[0])


def _capacity(part, profile) -> float | None:
    """What a mm³ of `part` holds, as J/(m³K): None where its material gives no specific heat (only time asks)."""
    material, project = material_of(part, profile).value, project_materials(profile)
    heat, density = (value(material, name, project=project) for name in ("specific_heat", "density"))
    return None if heat is None or density is None else heat.number * density.number * 1000  # density g/cm³


def _past(declared, part, decl):
    found = [d for d in declared if isinstance(d, FlowAnalysis) and any(p is part for p in d.around)]
    if len(found) != 1:
        raise AnalysisError(f"{decl.label}: {len(found)} flow.past of the same checks() go around={part.path}, not one",
                            path=part.path, source=decl.source, code="missing-input")
    return found[0]


def _views(node, decl, backbone) -> tuple:
    """The names of the views `(space, bodies)` that `decl` (a `flow.past`) is solved on, provided once each."""
    grid, scope = decl.grid, _key(node.part)
    words = (f"{node.part.path}:{decl.inlet.name}>{decl.outlet.name}:{','.join(sorted(p.path for p in decl.around))}:"
             f"{grid!r}")
    parts = {_key(p): next(b for b, _ in _placed_bodies(node) if b.part is p) for p in decl.around}
    meshes = {k: view(backbone, b, [s for p, s in decl.meshes() if p is b.part], node) for k, b in parts.items()}
    space, bodies = f"flow_space:{words}", f"flow_bodies:{words}"
    kept = {}

    def made():
        if not kept:
            names = [_below(node, p) for p in decl.around]
            mesh = fluid_mesh(node, (decl.inlet, decl.outlet), names, grid)
            kept["mesh"] = mesh
            kept["met"] = {_key(p): wetted(n, mesh, backbone.attribute(meshes[_key(p)])[_key(p)][0])
                           for p, n in zip(decl.around, names)}
        return kept

    def digest():
        who = identity(node)
        return None if who is None else f"{words}:{who}:{[backbone.digest(m) for m in meshes.values()]}"
    backbone.provide(space, lambda: ({scope: (FluidSpace(made()["mesh"], {k: w for k, (_, w) in made()["met"].items()},
                                                    {_key(p): _below(node, p) for p in decl.around}), "")}, {}), digest)
    backbone.provide(bodies, lambda: ({k: (b, "") for k, (b, _) in made()["met"].items()}, {}), digest)
    return space, bodies


def past_plugin(node, decl, profile, backbone) -> FlowPast:
    inward = port_frame(node, decl.inlet.port).frame.n
    return FlowPast(_views(node, decl, backbone)[0], _key(node.part), decl.fluid, decl.inlet.name, decl.outlet.name,
                    decl.speed.value / 1000, tuple(-float(c) for c in inward), decl.temperature, decl.walls,
                    decl.turbulent, cores=min(MOST_CORES, _cores()), source=decl.source)


def warms_plugin(node, decl, profile, backbone, declared) -> HeatInside:
    past = _past(declared, decl.part, decl)
    return HeatInside(_views(node, past, backbone)[1], (_key(decl.part),), _figure(decl.part, profile, "conductivity"),
                      _capacity(decl.part, profile), decl.held, source=decl.source)


def bends_plugin(node, decl, profile, backbone, declared) -> Bends:
    past = _past(declared, decl.part, decl)
    return Bends(_views(node, past, backbone)[1], (_key(decl.part),), decl.modulus, decl.poisson,
                 _figure(decl.part, profile, "expansion"), decl.drawn, source=decl.source)


def measure_past(node, decl, call):
    out = solved(node, decl, call)
    parts = []
    for p in decl.around:
        push, heat = out["load"].values[_key(p)].values.sum(axis=0), out["heat_in"].values[_key(p)].values.sum()
        parts.append(f"{_below(node, p)} takes {np.linalg.norm(push):.3g}N and {heat:.3g}W")
    speed = np.linalg.norm(out["air_velocity"].values[_key(node.part)].values, axis=1).max()
    said = (f"in at {decl.speed.value / 1000:g}m/s and {decl.temperature:g}°C, {speed:.3g}m/s at its fastest; "
            f"{'; '.join(parts)}; one mesh, not refined: no error band")
    return _result(node, decl, PASS, said, inputs=tuple(out["load"].assumed))


def measure_warms(node, decl, call):
    t = solved(node, decl, call)["temperature_inside"].values[_key(decl.part)].values
    return _result(node, decl, PASS, f"{t.min():.1f} to {t.max():.1f}°C through it, {t.mean():.1f}°C on average")


def measure_bends(node, decl, call):
    out = solved(node, decl, call)
    u = out["movement"].values[_key(decl.part)]
    size = np.linalg.norm(u.values, axis=1)
    i = int(size.argmax())
    most, limit = float(size[i]), decl.at_most.value
    said = f"bends {most:.3g}mm at the most"
    where = tuple(float(x) for x in u.mesh.points[i])
    inputs = (Input("limit", f"{limit:g}mm", "declared", "flow.bends_ok(at_most=)"), *out["movement"].assumed)
    if most > limit:
        return _result(node, decl, FAIL, f"{said}, over {limit:g}mm: make it thicker or shorter, keep it cooler, or slow "
                       f"the air", most * mm, decl.at_most, code="bends-too-far", inputs=inputs, location=where)
    return _result(node, decl, PASS, f"{said}, within {limit:g}mm", most * mm, decl.at_most, inputs=inputs,
                   location=where)
