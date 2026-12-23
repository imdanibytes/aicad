"""Bodies and loads the solid kit's benchmarks share: arrays from OCCT shapes, no design."""
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

from aicad.kernel.faces import solids_of
from aicad.kits.solid import elements as el
from aicad.kits.solid.kernel.mesher import Sizing, mesh_bodies
from aicad.kits.solid.solid_statics import SolidModel


def box(a, b):
    return BRepPrimAPI_MakeBox(gp_Pnt(*map(float, a)), gp_Pnt(*map(float, b))).Solid()


def line(a, b):
    return BRepBuilderAPI_MakeEdge(gp_Pnt(*map(float, a)), gp_Pnt(*map(float, b))).Edge()


def face(*edges):
    wire = BRepBuilderAPI_MakeWire()
    for e in edges:
        wire.Add(e)
    return BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()


def solid(shape):
    (one,) = solids_of(shape)
    return one


def meshed(*shapes, size, points=(), grading=0.3):
    return mesh_bodies(list(shapes), [Sizing(size, points=tuple(points), grading=grading)] * len(shapes))


def model(mesh, held, *, e=210000.0, nu=0.3, density=7.85e-9, meetings=()):
    m = len(mesh.tets)
    return SolidModel(mesh, np.broadcast_to(el.isotropic(e, nu), (m, 6, 6)), np.full(m, density), held, list(meetings))


def on(mesh, where):
    """The triangles whose nodes are all `where` (points (n, 3) -> bool)."""
    return np.flatnonzero(where(mesh.points)[mesh.tris].all(axis=1))


def pulled(mesh, tris, traction):
    """Node forces of a traction on triangles: a vector, or a function of (points, normals)."""
    points, normals, areas = el.surface(mesh, mesh.tris[tris])
    t = traction(points, normals) if callable(traction) else np.broadcast_to(np.asarray(traction, float), points.shape)
    return el.surface_forces(mesh, mesh.tris[tris], t, areas)


def stress_at(mesh, state, point):
    """The averaged stress at the node nearest `point`, which must be a node."""
    far = np.linalg.norm(mesh.points - np.asarray(point, float), axis=1)
    assert far.min() < 1e-6
    return el.at_nodes(mesh, state.stress)[far.argmin()]
