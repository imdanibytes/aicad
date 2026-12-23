"""The space a fluid fills in a placed assembly, meshed (`fluid_mesh`), and a part it wets, meshed in the same place
(`wetted`). The space is a chamber (`aicad.kits.fluid.kernel.fluid_checks.Chambers`): everything inside the parts that
the openings lead to. Nobody draws it, so it cannot disagree with the parts.

Its patches are named by what they touch: an opening's name, a part's path (relative to the assembly) where that part
is asked for by itself, and `walls` for every other part."""
from dataclasses import dataclass

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Pnt

from aicad.analysis.facets import AnalysisError
from aicad.analysis.mesh import Mesh
from aicad.kits.flow.layers import layered
from aicad.kits.flow.transfer import attach
from aicad.kits.fluid.kernel.fluid_checks import Chambers
from aicad.kits.fluid.passages import INSET
from aicad.kits.solid import elements as el
from aicad.kits.solid.kernel.mesher import Sizing, mesh_bodies

WALLS = "walls"
NEAR = 1e-3  # mm: a face this near a body lies on it


@dataclass(frozen=True)
class Grid:
    """How finely the fluid is meshed: `size` mm at most away from the parts, `at_parts` on the ones asked for by name,
    and `layers` wedges along every wall, the first `first` mm thick."""

    size: float
    at_parts: float
    first: float
    layers: int = 6

    def finer(self, by: float) -> "Grid":
        """The same grid with every length divided by `by`, its layers as thick together."""
        return Grid(self.size / by, self.at_parts / by, self.first / by, round(self.layers * by ** 0.7))


def _gap(point, shape) -> float:
    d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, point))).Vertex(), shape)
    return d.Value() if d.IsDone() else np.inf


def _named(node, built) -> str:
    return built.part.path[len(node.part.path) + 1:]


def fluid_mesh(node, openings, parts, grid: Grid) -> Mesh:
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
    mesh = Mesh(got.points[used], {"tet4": tets.reshape(corners.shape)},
                {n: np.concatenate(f) for n, f in patches.items()})
    missing = {o.name for o in openings} - set(mesh.patches)
    if missing:
        raise AnalysisError(f"no face of the fluid lies on the opening {', '.join(sorted(missing))}")
    if not grid.layers:
        return mesh
    return layered(mesh, tuple(n for n in mesh.patches if n not in {o.name for o in openings}), first=grid.first,
                   count=grid.layers)


def _opening(node, openings, room, spot) -> str | None:
    from aicad.kernel.evaluate import port_frame

    for o in openings:
        f = port_frame(node, o.port).frame
        away = spot - np.array(f.origin)
        if abs(away @ np.array(f.n) + INSET) < NEAR and np.linalg.norm(away) < o.d.value / 2 + INSET:
            return o.name
    return None


@dataclass(frozen=True, eq=False)
class Wetted:
    """A part in the fluid: its own mesh `solid`, the same as a `Mesh` with its surface as the patch `skin`, the points
    of it that the fluid does not touch (`dry`: where it is held), and its two attachments to the fluid's patch `name`:
    by the patch's `points` (their numbers in `nodes`) and by its `faces`."""

    name: str
    solid: el.Mesh
    mesh: Mesh
    dry: np.ndarray
    nodes: np.ndarray
    points: object
    faces: object


def wetted(node, name: str, fluid: Mesh, size: float) -> Wetted:
    """The part at `name` below `node`, meshed `size` mm fine and attached to the patch of `fluid` of its name."""
    from aicad.analysis.mesh_geometry import face_centres
    from aicad.kits.fluid.kernel.fluid_checks import placed

    shape = next(s for b, s in placed(node, ()) if _named(node, b) == name)
    solid = mesh_bodies([shape], [Sizing(size=size, per_edge=2)])
    mesh = Mesh(solid.points, {"tet10": solid.tets}, {"skin": solid.tris})
    faces = fluid.patches[name]
    nodes = np.unique(faces)
    # the part's points no fluid face covers: a fluid patch's triangles are the part's own surface
    over = attach(solid.points, fluid.points, faces[:, :3], within=np.inf).away
    skin = np.unique(solid.tris)
    dry = skin[over[skin] > NEAR]
    return Wetted(name, solid, mesh, dry, nodes, attach(fluid.points[nodes], solid.points, solid.tris, within=0.05),
                  attach(face_centres(fluid, name), solid.points, solid.tris, within=0.05))
