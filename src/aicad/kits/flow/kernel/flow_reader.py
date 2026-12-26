"""The flow kit's kernel side: its declarations' plugins, with the meshes they read as views of the backbone, and what
their lines say. One mesh of a part serves every solve that reads it (`bodies`), so their fields are on the same points."""
from dataclasses import replace

import numpy as np

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.part_mesh import part_mesh, stands, view
from aicad.analysis.kernel.stored import identity
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.core.directions import DIRECTIONS
from aicad.core.surroundings import AIRY
from aicad.core.units import N, Quantity, mm
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import faces_of
from aicad.kernel.lint_common import face_names
from aicad.kernel.measure.base import placed_bodies, check_result
from aicad.kits.flow import AirAnalysis, FlowAnalysis, WindAnalysis
from aicad.kits.flow.air import flowing
from aicad.kits.flow.case import Fluid
from aicad.kits.flow.coupled import GROUND, RATIO, Bends, FlowPast, FluidSpace, Grid, HeatInside, Wind
from aicad.kits.flow.kernel.region import DOWNWIND, UPWIND, OpenAir, fluid_mesh, open_mesh, reach, wetted
from aicad.kits.flow.mesh_geometry import face_vectors
from aicad.profile import surroundings
from aicad.process import heat_capacity, material_of
from aicad.strength.frame import usable_cores

MOST_CORES = 4  # a flow of these sizes gains nothing from more
ROOM = (6.0, 15.0, 8.0)  # how far open air is meshed before, behind and beside parts, in times their width: they fill 1/290 of it
FACES = 4  # how many faces a drag is laid at the door of
LITTLE = 0.01  # a share of a drag too small to name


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


def _around(declared, part, decl, kinds=AirAnalysis):
    found = [d for d in declared if isinstance(d, kinds) and any(p is part for p in d.around)]
    if len(found) != 1:
        raise AnalysisError(f"{decl.label}: {len(found)} {'flow.past' if kinds is FlowAnalysis else 'flow.past or flow.wind'} of "
                            f"the same checks() go around={part.path}, not one", path=part.path, source=decl.source,
                            code="missing-input")
    return found[0]


SQUEEZED = 0.3  # of the speed of sound: past it a fluid of one density is over 4% out


def _across(node, decl) -> float:
    """How wide the parts of a `flow.wind` stand to it, mm: the side of a square as large as the box round them all."""
    low, high = reach(node)
    return float(np.sqrt(np.prod((high - low)[np.array(DIRECTIONS[decl.along]) == 0])))


def _open_air(node, decl) -> OpenAir:
    width = _across(node, decl)
    return OpenAir(DIRECTIONS[decl.along], None if decl.ground is None else DIRECTIONS[decl.ground],
                   *(width * n for n in ROOM))


def _fluid(node, decl) -> Fluid:
    """What goes past the parts of `decl`: its own `fluid`, or what the design stands in. A sim's temperature is the open wind's, and an inlet's
    where that has none of its own."""
    if decl.fluid is not None:
        return decl.fluid
    around = surroundings()
    warm = decl.temperature
    if warm is None or (isinstance(decl, WindAnalysis) and around.temperature is not None):
        warm = around.celsius if AIRY in around.changes else 20.0
    air, speed = around.air_past(_width(node, decl) / 1000, warm), decl.speed.value / 1000
    if speed > SQUEEZED * air.sound:
        raise AnalysisError(f"{decl.label}: {speed:.3g}m/s is {speed / air.sound:.2f} of the speed of sound there, over {SQUEEZED:g}, where the air "
                            f"is squeezed: this solve takes it as it is", code="too-fast-to-solve", path=node.part.path)
    return flowing(air, around.gas or around.where.name + "'s air" if around else "air")


def _width(node, decl) -> float:
    return _across(node, decl) if isinstance(decl, WindAnalysis) else decl.inlet.d.value


def _grid(node, decl) -> Grid:
    """The mesh of a decl that names none, for the fluid it is solved in."""
    width, open_air = _width(node, decl), isinstance(decl, WindAnalysis)
    return Grid.fitted(width if open_air else width / 8, width / 25, decl.speed.value / 1000, _fluid(node, decl))


def _views(node, decl, backbone) -> tuple:
    """The names of the views `(space, bodies)` that `decl` (a `flow.past`, a `flow.wind`) is solved on, provided once each."""
    names, scope = [_below(node, p) for p in decl.around], _key(node.part)
    grid = decl.grid or _grid(node, decl)
    if isinstance(decl, WindAnalysis):
        room = _open_air(node, decl)
        where = repr(room)
    else:
        room = decl.inlet, decl.outlet
        where = f"{decl.inlet.name}>{decl.outlet.name}"
    words = f"{node.part.path}:{where}:{','.join(sorted(p.path for p in decl.around))}:{grid!r}"
    parts = {_key(p): next(b for b, _ in placed_bodies(node) if b.part is p) for p in decl.around}
    meshes = {k: view(backbone, b, [s for p, s in decl.meshes() if p is b.part], node) for k, b in parts.items()}
    space, bodies = f"flow_space:{words}", f"flow_bodies:{words}"
    kept = {}

    def drawn(grid) -> tuple:
        mesh = (open_mesh if isinstance(room, OpenAir) else fluid_mesh)(node, room, names, grid)
        met = {k: wetted(n, mesh, backbone.attribute(meshes[k])[k][0]) for k, n in zip(parts, names)}
        return {k: b for k, (b, _) in met.items()}, FluidSpace(mesh, {k: w for k, (_, w) in met.items()}, dict(zip(parts, names)),
                                                                grid.first if grid.layers else grid.at_parts)

    def made():
        if not kept:
            bodies, fine = drawn(grid)
            try:
                rough = {"rough": drawn(grid.finer(1 / RATIO))[1]}
            except AnalysisError as e:
                rough = {"why": f"no coarser mesh could be made to compare it with: {e}"}
            kept.update(bodies=bodies, space=replace(fine, **rough))
        return kept

    def digest():
        who = identity(node)
        return None if who is None else f"{words}:{who}:{[backbone.digest(m) for m in meshes.values()]}"
    backbone.provide(space, lambda: ({scope: (made()["space"], "")}, {}), digest)
    backbone.provide(bodies, lambda: ({k: (b, "") for k, b in made()["bodies"].items()}, {}), digest)
    return space, bodies


def _way(node, decl) -> np.ndarray:
    """The unit vector the fluid of `decl` comes in along, in the world."""
    if isinstance(decl, WindAnalysis):
        return stands(node.placement)[0] @ np.array(DIRECTIONS[decl.along])
    return -np.array(port_frame(node, decl.inlet.port).frame.n, float)


def _stream(node, decl, backbone) -> dict:
    return dict(space=_views(node, decl, backbone)[0], scope=_key(node.part), fluid=_fluid(node, decl),
                speed=decl.speed.value / 1000, way=tuple(map(float, _way(node, decl))), turbulent=decl.turbulent,
                turbulence=decl.turbulence, cores=min(MOST_CORES, usable_cores()), source=decl.source)


def _warm(node, decl) -> float:
    return _fluid(node, decl).reference if decl.temperature is None else decl.temperature


def past_plugin(node, decl, profile, backbone) -> FlowPast:
    return FlowPast(**_stream(node, decl, backbone), inlet=decl.inlet.name, outlet=decl.outlet.name, warm=_warm(node, decl),
                    walls=decl.walls, eddies=decl.eddies.value)


def wind_plugin(node, decl, profile, backbone) -> Wind:
    sides = _open_air(node, decl).sides
    return Wind(**_stream(node, decl, backbone), inlet=UPWIND, outlet=DOWNWIND, warm=None, walls=None, eddies=_eddies(node, decl),
                slides=tuple(n for n in sides if n not in (UPWIND, DOWNWIND, GROUND)),
                ground=None if decl.ground is None else decl.speed.value / 1000 * decl.ground_moves)


def _eddies(node, decl) -> float:
    return _across(node, decl) / 30 if decl.eddies is None else decl.eddies.value


def warms_plugin(node, decl, profile, backbone, declared) -> HeatInside:
    past = _around(declared, decl.part, decl, FlowAnalysis)
    return HeatInside(_views(node, past, backbone)[1], (_key(decl.part),), _figure(decl.part, profile, "conductivity"),
                      heat_capacity(decl.part, profile), decl.held, source=decl.source)


def bends_plugin(node, decl, profile, backbone, declared) -> Bends:
    past = _around(declared, decl.part, decl)
    return Bends(_views(node, past, backbone)[1], (_key(decl.part),), decl.modulus, decl.poisson,
                 _figure(decl.part, profile, "expansion"), decl.drawn, source=decl.source)


def _comes_in(node, decl, eddies: float) -> str:
    return f"in at {decl.speed.value / 1000:g}m/s, shaking by {decl.turbulence:.3g} of that in eddies of {eddies:.3g}mm"


def _how_sure(out, parts) -> str:
    """What stands behind the fluid's push on `parts`: how far each is off by on this mesh, or why that is not known."""
    push = out["push"]
    why = next((push.doubts[_key(p)] for p in parts if _key(p) in push.doubts), None)
    if why is not None:
        return f"no error band: {why}"
    return f"the ranges are the mesh's, from a second one {RATIO:g} times coarser, not the turbulence model's"


def _pushed(node, decl, out) -> list:
    """Each part's push in words, with its range."""
    said = []
    for p in decl.around:
        size = np.linalg.norm(out["load"].values[_key(p)].values.sum(axis=0))
        band = out["push"].bands.get(_key(p))
        off = "" if band is None else f" (give or take {np.linalg.norm(np.subtract(band[1], band[0])) / 2:.2g}N)"
        said.append((p, f"{_below(node, p)} takes {size:.3g}N{off}"))
    return said


def _fastest(node, out) -> float:
    return np.linalg.norm(out["air_velocity"].values[_key(node.part)].values, axis=1).max()


def measure_past(node, decl, call):
    out = solved(node, decl, call)
    parts = [f"{said} and {out['heat_in'].values[_key(p)].values.sum():.3g}W" for p, said in _pushed(node, decl, out)]
    said = (f"{_comes_in(node, decl, decl.eddies.value)} and {_warm(node, decl):g}°C, {_fastest(node, out):.3g}m/s at its fastest; "
            f"{'; '.join(parts)}; {_how_sure(out, decl.around)}")
    return check_result(node, decl, PASS, said, inputs=tuple(out["load"].assumed))


def measure_wind(node, decl, call):
    out = solved(node, decl, call)
    said = (f"{_comes_in(node, decl, _eddies(node, decl))}, {_fastest(node, out):.3g}m/s at its fastest; "
            f"{'; '.join(said for _, said in _pushed(node, decl, out))}; {_how_sure(out, decl.around)}")
    return check_result(node, decl, PASS, said, inputs=tuple(out["load"].assumed))


def _by_face(node, stream, part, out, way) -> dict:
    """How hard the fluid holds each of the part's own faces back (N), by the face's name."""
    built = next(b for b, _ in placed_bodies(node) if b.part is part)
    pressure, rub = (out[f].values[_key(part)] for f in ("pressure_on", "rub_on"))
    area = np.linalg.norm(face_vectors(pressure.mesh, pressure.on), axis=1)
    held = area * ((pressure.values + rub.values) @ (stands(built.placement)[0].T @ way))
    faces, name, shares = faces_of(built.local_body.shape), face_names(built), {}
    of = part_mesh(built, [s for p, s in stream.meshes() if p is part], node).el.tri_face
    for i in np.unique(of):
        shares.setdefault(name(faces[i]), []).append(held[of == i].sum())
    return {k: float(sum(v)) for k, v in shares.items()}


def measure_drag(node, decl, call):
    streams = decl.depends_on(call.declared)
    if len(streams) != 1:
        raise AnalysisError(f"{decl.label}: {len(streams)} flow.wind or flow.past of the same checks() go around all of its "
                            f"parts, not one", path=node.part.path, source=decl.source, code="missing-input")
    stream, = streams
    out, way, keys = solved(node, stream, call), _way(node, stream), [_key(p) for p in decl.parts]
    drag, rub = (sum(float(np.dot(out[f].values[k], way)) for k in keys) for f in ("push", "rub"))
    bands = [out["push"].bands[k] for k in keys if k in out["push"].bands]
    off = sum(float(np.abs(way) @ np.subtract(high, low)) / 2 for low, high in bands)
    one = _fluid(node, stream).density * (stream.speed.value / 1000) ** 2 / 2 * 1e-6 * (decl.area.value if decl.area else 1.0)  # N at 1

    def said_as(per: float) -> str:
        return f"{drag / per:.3g}" + (f" ({(drag - off) / per:.3g} to {(drag + off) / per:.3g})" if bands else "")
    shares = [(name.removeprefix(node.part.path + "."), x) for p in decl.parts
              for name, x in _by_face(node, stream, p, out, way).items() if abs(x) > LITTLE * abs(drag)]
    most = ", ".join(f"{name} {x:.3g}N" for name, x in sorted(shares, key=lambda x: -abs(x[1]))[:FACES])
    said = (f"held back by {said_as(1.0)}N{f', a coefficient of {said_as(one)}' if decl.area else ''}, {rub:.2f}N of it rub; "
            f"most by {most}{f'; {_how_sure(out, decl.parts)}' if bands else ''}")
    force = isinstance(decl.at_most, Quantity)
    limit = decl.at_most if force else decl.at_most * one * N
    words = f"{limit / N:.3g}N" if force else f"a coefficient of {decl.at_most:g}"
    inputs = (Input("limit", words, "declared", "flow.drag_ok(at_most=)"), *out["push"].assumed)
    if drag + off > limit / N:
        return check_result(node, decl, FAIL, f"{said}; that may be over {words}: smooth it where it is held back most, or "
                            f"allow more", drag * N, limit, code="too-much-drag", inputs=inputs)
    return check_result(node, decl, PASS, f"{said}; within {words}", drag * N, limit, inputs=inputs)


def measure_warms(node, decl, call):
    t = solved(node, decl, call)["temperature_inside"].values[_key(decl.part)].values
    return check_result(node, decl, PASS, f"{t.min():.1f} to {t.max():.1f}°C through it, {t.mean():.1f}°C on average")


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
        return check_result(node, decl, FAIL, f"{said}, over {limit:g}mm: make it thicker or shorter, keep it cooler, or slow "
                       f"the air", most * mm, decl.at_most, code="bends-too-far", inputs=inputs, location=where)
    return check_result(node, decl, PASS, f"{said}, within {limit:g}mm", most * mm, decl.at_most, inputs=inputs,
                   location=where)
