"""Small OCCT and built-tree helpers the kernel modules share: one copy each.

Imports OCP and numpy, nothing of aicad's own beyond them."""
import math
from contextlib import contextmanager

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.collections import Array1_double, Array1_int, Array2_double, Array2_gp_Pnt
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.Geom import Geom_BSplineSurface
from OCP.Message import Message
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_WIRE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Dir, gp_Pnt

@contextmanager
def quiet():
    """OCCT's default messenger prints transfer statistics and parse errors to stdout, where a `--json` reply goes:
    take its printers off for the block. A failure is raised by the caller, from the status OCCT returns."""
    messenger = Message.DefaultMessenger_s()
    printers = list(messenger.Printers())
    for p in printers:
        messenger.RemovePrinter(p)
    try:
        yield
    finally:
        for p in printers:
            messenger.AddPrinter(p)


def bnd_box(shape) -> Bnd_Box:
    """The shape's bounding box, loose (OCCT's own, triangulation not used)."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box

def xyz_array(p) -> np.ndarray:
    """A gp_Pnt, gp_Vec, gp_Dir or gp_XYZ as a numpy 3-vector."""
    return np.array((p.X(), p.Y(), p.Z()), float)

def np_unit(v) -> np.ndarray:
    """`v` as a numpy unit vector (a non-zero `v`)."""
    v = np.asarray(v, float)
    return v / float(np.linalg.norm(v))

def wires(shape) -> list:
    """The shape's wires, in explorer order."""
    out = []
    explorer = TopExp_Explorer(shape, TopAbs_WIRE)
    while explorer.More():
        out.append(TopoDS.Wire(explorer.Current()))
        explorer.Next()
    return out

def distance(a, b) -> float:
    """The least distance between two shapes, inf when OCCT cannot say."""
    d = BRepExtrema_DistShapeShape(a, b)
    d.Perform()
    return d.Value() if d.IsDone() else math.inf

def find_node(built, part):
    """The built node of `part` in the tree below `built`, else None."""
    if built.part is part:
        return built
    for child in built.children.values():
        found = find_node(child, part)
        if found is not None:
            return found
    return None

def findings_lint(findings, code: str):
    """A process's `aicad.kernel.lint.body_lints()` entry for `code`: the part's findings of that code
    (`findings(node, profile)`, a process lint module's own, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run

def compound(shapes) -> TopoDS_Compound:
    """The shapes gathered into one compound."""
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out

def edge_faces(shape) -> AncestorMap:
    """Each edge of `shape` mapped to the faces it bounds."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    return ancestors


def moved_xyz(p, trsf) -> tuple:
    """The point `p` moved by `trsf`, as a tuple."""
    q = gp_Pnt(*p).Transformed(trsf)
    return (q.X(), q.Y(), q.Z())


def moved_point(point, direction, trsf):
    """A point and a direction moved by a step's `trsf` (None: as placed)."""
    if trsf is None:
        return tuple(point), tuple(direction)
    p = gp_Pnt(*point).Transformed(trsf)
    d = gp_Dir(*direction).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


def short_path(root, path: str) -> str:
    """`path` below `root`'s part, without its prefix (the root's own path is kept)."""
    r = root.part.path
    return path[len(r) + 1:] if path.startswith(r + ".") else path


def bspline_surface(poles, ku, mu, kv, mv, du: int, dv: int) -> Geom_BSplineSurface:
    """The surface with homogeneous `poles`, knots and multiplicities each way."""
    grid, weights = Array2_gp_Pnt(1, len(poles), 1, len(poles[0])), Array2_double(1, len(poles), 1, len(poles[0]))
    for i, row in enumerate(poles):
        for j, (x, y, z, w) in enumerate(row):
            weights.SetValue(i + 1, j + 1, float(w))
            grid.SetValue(i + 1, j + 1, gp_Pnt(x / w, y / w, z / w))
    held = []
    for knots, times in ((ku, mu), (kv, mv)):
        k, m = Array1_double(1, len(knots)), Array1_int(1, len(knots))
        for i, (at, n) in enumerate(zip(knots, times)):
            k.SetValue(i + 1, float(at))
            m.SetValue(i + 1, int(n))
        held.append((k, m))
    return Geom_BSplineSurface(grid, weights, held[0][0], held[1][0], held[0][1], held[1][1], du, dv, False, False)
