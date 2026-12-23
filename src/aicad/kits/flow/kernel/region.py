"""The space a fluid fills in a placed assembly, meshed (`fluid_mesh`), and a part it wets, meshed in the same place
(`wetted`). The space is a chamber (`aicad.kits.fluid.kernel.fluid_checks.Chambers`): everything inside the parts that
the openings lead to. Nobody draws it, so it cannot disagree with the parts.

Its patches are named by what they touch: an opening's name, a part's path (relative to the assembly) where that part
is asked for by itself, and `walls` for every other part."""
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Pnt

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import solids_of
from aicad.kernel.nondestructive import nd_split
from aicad.kits.flow.coupled import MeshedPart, Grid, Wet
from aicad.kits.flow.layers import layered
from aicad.kits.flow.transfer import attach, attach_faces
from aicad.kits.fluid.kernel.fluid_checks import Chambers, placed
from aicad.kits.fluid.passages import INSET
from aicad.kits.solid.kernel.mesher import Sizing, mesh_bodies

WALLS = "walls"
NEAR = 1e-3  # mm: a face this near a body lies on it


def _gap(point, shape) -> float:
    d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, point))).Vertex(), shape)
    return d.Value() if d.IsDone() else np.inf


def _named(node, built) -> str:
    return built.part.path[len(node.part.path) + 1:]


def fluid_mesh(node, openings, parts, grid: Grid) -> FieldMesh:
    """The fluid of `node` between `openings`, `parts` (their paths below `node`) each a patch of its own."""
    room = Chambers(node, openings, ())
    inside = {room.where(p) for p in room.probes.values()}
    if len(inside) != 1 or None in inside or room.outside in inside:
        raise AnalysisError(f"the openings {', '.join(room.probes)} do not lead into one closed space: "
                            f"fluid.passages_ok says where it leaks or is shut", path=node.part.path,
                            code="missing-input")
    space = room.solids[inside.pop()]
    bodies = [(s, b) for b, s in room.bodies if any(_named(node, b) == p for p in parts)]
    # finer near the parts asked for: points on them, each asking for its size
    spots = [tuple(map(float, x)) + (grid.at_parts,) for s, _ in bodies
             for x in mesh_bodies([s], [Sizing(size=2 * grid.at_parts)]).points]
    got = mesh_bodies([space], [Sizing(size=grid.size, points=tuple(spots))])
    corners, tris = got.tets[:, :4], got.tris[:, :3]
    used, tets = np.unique(corners, return_inverse=True)
    back = np.full(len(got.points), -1)
    back[used] = np.arange(len(used))
    patches: dict = {}
    for face in np.unique(got.tri_face):
        mine = tris[got.tri_face == face]
        spot = got.points[mine[0]].mean(axis=0)
        on = got.points[got.tris[got.tri_face == face][0][3]]  # an edge's middle, on the true surface
        name = _opening(node, openings, room, spot)
        if name is None:
            name = next((_named(node, b) for s, b in bodies if _gap(on, s) < NEAR), WALLS)
        patches.setdefault(name, []).append(back[mine])
    mesh = FieldMesh(got.points[used], {"tet4": tets.reshape(corners.shape)},
                {n: np.concatenate(f) for n, f in patches.items()})
    missing = {o.name for o in openings} - set(mesh.patches)
    if missing:
        raise AnalysisError(f"no face of the fluid lies on the opening {', '.join(sorted(missing))}")
    if not grid.layers:
        return mesh
    return layered(mesh, tuple(n for n in mesh.patches if n not in {o.name for o in openings}), first=grid.first,
                   count=grid.layers)


def _opening(node, openings, room, spot) -> str | None:
    for o in openings:
        f = port_frame(node, o.port).frame
        away = spot - np.array(f.origin)
        if abs(away @ np.array(f.n) + INSET) < NEAR and np.linalg.norm(away) < o.d.value / 2 + INSET:
            return o.name
    return None


def _marked(shape, others):
    """`shape` with the edges of `others` drawn on it where they touch it, so a mesh of it has points along the line
    where what holds it ends: a ragged end, not the same on its two sides, tilts a warm part as it grows."""
    touching = [o for o in others if (d := BRepExtrema_DistShapeShape(shape, o)).IsDone() and d.Value() < NEAR]
    if not touching:
        return shape
    solids = solids_of(nd_split(shape, *touching).Shape())
    if len(solids) != 1:
        raise AnalysisError(f"a part and what touches it overlap: cut at their contact it falls into {len(solids)} pieces")
    return solids[0]


def wetted(node, name: str, fluid: FieldMesh, size: float) -> tuple:
    """`(MeshedPart, Wet)`: the part at `name` below `node`, meshed `size` mm fine, and how the patch of `fluid` of its name
    meets it."""
    bodies = {_named(node, b): s for b, s in placed(node, ())}
    shape = _marked(bodies.pop(name), bodies.values())
    solid = mesh_bodies([shape], [Sizing(size=size, per_edge=2)])
    mesh = FieldMesh(solid.points, {"tet10": solid.tets}, {"skin": solid.tris})
    faces = fluid.patches[name]
    nodes = np.unique(faces)
    # held: the part's faces no fluid face covers (a fluid patch's triangles are the part's own surface), their edges too
    middles = solid.points[solid.tris[:, :3]].mean(axis=1)
    dry = np.unique(solid.tris[attach(middles, fluid.points, faces[:, :3], within=np.inf).away > NEAR])
    return MeshedPart(solid, mesh, dry), Wet(mesh, nodes, attach(fluid.points[nodes], solid.points, solid.tris, within=0.05),
                                       attach_faces(fluid, name, solid.points, solid.tris, within=0.05))
