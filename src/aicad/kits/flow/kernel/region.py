"""The space a fluid fills in a placed assembly, meshed (`fluid_mesh`), and a part it wets, meshed in the same place
(`wetted`). Between openings the space is a chamber (`aicad.kits.fluid.kernel.fluid_checks.Chambers`): everything inside the parts that
the openings lead to; in open air (`open_mesh`) it is a box round them. Nobody draws it, so it cannot disagree with the parts.

Its patches are named by what they touch: an opening's name, a part's path (relative to the assembly) where that part
is asked for by itself, and `walls` for every other part."""
from dataclasses import dataclass

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Ax3, gp_Pnt
from OCP.TopLoc import TopLoc_Location

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.analysis.kernel.part_mesh import PartMesh, stands
from aicad.kits.flow.mesh_geometry import moved, sharp_edges
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import bounds_in, solids_of, volume
from aicad.kernel.nondestructive import nd_cut
from aicad.kits.flow.coupled import GROUND, Grid, MeshedPart, Wet
from aicad.kits.flow.layers import layered
from aicad.kits.flow.transfer import attach, attach_faces, bulges, longest
from aicad.kits.fluid.kernel.fluid_checks import Chambers, placed
from aicad.kits.fluid.passages import INSET
from aicad.analysis.kernel.mesher import Sizing, mesh_bodies

WALLS = "walls"
UPWIND, DOWNWIND = "upwind", "downwind"
SUNK = 1e-2  # mm
RIM = 4.0
TURNS = 20.0  # degrees between two faces: more is a sharp edge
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
    bodies = {_named(node, b): s for b, s in room.bodies if any(_named(node, b) == p for p in parts)}
    return _meshed(room.solids[inside.pop()], bodies, tuple(parts), lambda spot: _opening(node, openings, room, spot),
                   tuple(o.name for o in openings), grid)


@dataclass(frozen=True)
class OpenAir:
    """How a box of open air stands round parts, in the assembly's own axes: the wind blows `along` (a unit vector), the ground
    is on the side `ground` (one square to it, or None). It reaches `before`, `behind` and `beside` mm from them."""

    along: tuple
    ground: tuple | None
    before: float
    behind: float
    beside: float

    @property
    def sides(self) -> dict:
        """The box's faces: name -> the way it looks out."""
        along = np.array(self.along, float)
        across = [w * e for e in np.eye(3) if abs(e @ along) < 0.5 for w in (1.0, -1.0)]
        slides = [a for a in across if self.ground is None or a @ np.array(self.ground) < 0.5]
        ground = {} if self.ground is None else {GROUND: np.array(self.ground, float)}
        return {UPWIND: -along, DOWNWIND: along, **ground, **{f"open{i}": a for i, a in enumerate(slides)}}

    def corners(self, low, high) -> tuple:
        """The box round parts that reach from `low` to `high`. Its ground is `SUNK` over their lowest point, so a foot that
        stands on it leaves no gap the height of a rounding error."""
        low, high = np.array(low, float), np.array(high, float)
        for name, way in self.sides.items():
            far = {UPWIND: self.before, DOWNWIND: self.behind, GROUND: -SUNK}.get(name, self.beside)
            low, high = low + far * np.minimum(way, 0), high + far * np.maximum(way, 0)
        return low, high


def _own(node) -> dict:
    """The bodies below `node`, each by its path there, in the node's own axes."""
    back = TopLoc_Location() if node.placement is None else TopLoc_Location(node.placement)
    return {_named(node, b): s.Moved(back.Inverted()) for b, s in placed(node, ())}


def reach(node) -> tuple:
    """`(low, high)` corners of the box round every body below `node`, in the node's own axes."""
    ends = np.array([bounds_in(s, gp_Ax3()) for s in _own(node).values()])
    return ends[:, :3].min(axis=0), ends[:, 3:].max(axis=0)


def open_mesh(node, room: OpenAir, parts, grid: Grid) -> FieldMesh:
    """The open air round everything of `node`, in the box `room`: patches `UPWIND`, `DOWNWIND`, `GROUND` where there is one,
    `open0`..., each of `parts` its own, and `walls` for the others."""
    bodies, (low, high) = _own(node), room.corners(*reach(node))
    box = BRepPrimAPI_MakeBox(gp_Pnt(*map(float, low)), gp_Pnt(*map(float, high))).Shape()
    air = max(solids_of(nd_cut(box, *bodies.values(), parallel=True).Shape()), key=volume)
    planes = {name: (way, (high if way.sum() > 0 else low) @ np.abs(way) * way.sum()) for name, way in room.sides.items()}

    def side(spot) -> str | None:
        return next((n for n, (way, at) in planes.items() if abs(spot @ way - at) < NEAR / 10), None)
    got = _meshed(air, bodies, tuple(parts), side, tuple(n for n in planes if n != GROUND), grid)
    turn, shift = stands(node.placement)
    return FieldMesh(got.points @ turn.T + shift, got.cells, got.patches)


def _finer_at(shape, size: float) -> list:
    """`(place, size)` all through `shape`, and `RIM` times finer along its sharp edges: a flow that leaves one is drawn round
    it in the last cells before it, whose suction is false, and theirs is a large share of a blunt back's when they are wide."""
    got = mesh_bodies([shape], [Sizing(size=2 * size)])
    lines = got.points[sharp_edges(got.points, got.tris[:, :3], got.tri_face, TURNS)]
    each = np.maximum(1, np.ceil(np.linalg.norm(lines[:, 1] - lines[:, 0], axis=1) * RIM / size)).astype(int)
    along = [a + (b - a) * i / n for (a, b), n in zip(lines, each) for i in range(n + 1)]
    return [*((x, size) for x in got.points), *((x, size / RIM) for x in along)]


def _meshed(space, bodies: dict, parts: tuple, end, ends: tuple, grid: Grid) -> FieldMesh:
    """The solid `space` meshed as `grid` says, finer on `bodies` (name -> shape) and their edges, its patches: what `end(a place)` calls the
    face there, else the one of `parts` it lies on, else `walls`; layers along all of them but the flat `ends`."""
    spots = [(*map(float, x), size) for s in bodies.values() for x, size in _finer_at(s, grid.at_parts)]
    got = mesh_bodies([space], [Sizing(size=grid.size, points=tuple(spots))])
    corners, tris = got.tets[:, :4], got.tris[:, :3]
    used, tets = np.unique(corners, return_inverse=True)
    back = np.full(len(got.points), -1)
    back[used] = np.arange(len(used))
    patches: dict = {}
    for face in np.unique(got.tri_face):
        mine = tris[got.tri_face == face]
        name = end(got.points[mine[0]].mean(axis=0))
        on = got.points[got.tris[got.tri_face == face][0][3]]  # an edge's middle, on the true surface
        if name is None:
            name = next((p for p in parts if _gap(on, bodies[p]) < NEAR), WALLS)
        patches.setdefault(name, []).append(back[mine])
    mesh = FieldMesh(got.points[used], {"tet4": tets.reshape(corners.shape)},
                     {n: np.concatenate(f) for n, f in patches.items()})
    missing = set(ends) - set(mesh.patches)
    if missing:
        raise AnalysisError(f"no face of the fluid lies on the opening {', '.join(sorted(missing))}")
    if not grid.layers:
        return mesh
    return layered(mesh, tuple(n for n in mesh.patches if n not in ends), first=grid.first, count=grid.layers)


def _opening(node, openings, room, spot) -> str | None:
    for o in openings:
        f = port_frame(node, o.port).frame
        away = spot - np.array(f.origin)
        if abs(away @ np.array(f.n) + INSET) < NEAR and np.linalg.norm(away) < o.d.value / 2 + INSET:
            return o.name
    return None


def wetted(name: str, fluid: FieldMesh, made: PartMesh) -> tuple:
    """`(MeshedPart, Wet)`: how the patch of `fluid` called `name` meets that part, meshed as `made` in its own axes."""
    solid, mesh = made.el, made.mesh
    turn, shift = made.stands
    fluid = moved(fluid, (fluid.points - shift) @ turn - fluid.points)  # as the part sees it
    faces = fluid.patches[name]
    nodes = np.unique(faces)
    # held: the part's faces no fluid face covers (a fluid patch's triangles are the part's own surface), their edges too
    middles = solid.points[solid.tris[:, :3]].mean(axis=1)
    met = attach(middles, fluid.points, faces[:, :3], within=np.inf)
    off, bend = bulges(solid.points, solid.tris)  # on a round face neither mesh's flat triangles lie on the other's
    allowed = NEAR + off + bend * longest(fluid.points, faces[:, :3])[met.shares.indices] ** 2 / 8
    dry = np.unique(solid.tris[met.away > allowed])
    return MeshedPart(solid, mesh, dry), Wet(mesh, nodes, attach(fluid.points[nodes], solid.points, solid.tris, within=0.05),
                                             attach_faces(fluid, name, solid.points, solid.tris, within=0.05), turn)
