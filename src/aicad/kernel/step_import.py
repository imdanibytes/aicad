"""A STEP file's solid as a tagged body: what a `StepFile` (`aicad.step_file`) applies.

OCCT's reader heals each solid as it transfers it; one still invalid goes through `ShapeFix_Shape` once, and is refused
if that does not mend it. Faces another system split for its own reasons (a cylinder in two halves) are merged, so one
surface is one face, as it is after aicad's own booleans."""
import hashlib
import math
from pathlib import Path

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.ShapeFix import ShapeFix_Shape
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_REVERSED

from aicad.kernel.common import quiet
from aicad.kernel.faces import (
    FaceKey, faces_of, is_planar, is_valid, plane_normal, solids_of, surface_props, volume_props,
)
from aicad.kernel.frames import Frame, face_frame, placement_transform
from aicad.kernel.op_guards import _box, _kernel_errors, _noise
from aicad.kernel.ops import moved
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable
from aicad.step_file import SIDES, StepFile
from aicad.timing import timed

CODE = "bad-step-file"
AT_CENTRE = 0.01  # mm: a point this near a face's centre names it (`aicad query` prints six digits)
ON_FACE = 1e-3  # mm: a point this near a face lies on it
OUTERMOST = 1e-3  # mm: a flat face this near the body's extent is at it
SQUARE = 1e-6  # rad: a face's normal this near an axis looks along it
LISTED = 8  # solids or faces a message lists


def _refuse(feature: StepFile, message: str) -> KernelOpError:
    return KernelOpError(feature, f"{feature.file} {message}", code=CODE)


def _size(shape) -> str:
    x0, y0, z0, x1, y1, z1 = _box(shape, optimal=True)
    return f"{x1 - x0:.4g} x {y1 - y0:.4g} x {z1 - z0:.4g}mm"


def _point_text(p) -> str:
    return "(" + ", ".join(f"{round(c, 4) + 0.0:g}" for c in p) + ")"


def _and_more(items: list[str]) -> str:
    return "; ".join(items[:LISTED]) + (f"; and {len(items) - LISTED} more" if len(items) > LISTED else "")


@timed("step.read")
def _solids(feature: StepFile) -> list:
    """Every solid of the file, in mm, in the file's order."""
    data = Path(feature.full_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != feature.sha256:
        raise _refuse(feature, "changed while the part was building; build again")
    if b"ISO-10303-21" not in data[:1024]:
        raise _refuse(feature, "is not a STEP file (it does not open with ISO-10303-21)")
    with quiet(), _kernel_errors(feature, f"{feature.file} could not be read"):
        reader = STEPControl_Reader()
        if reader.ReadFile(str(feature.full_path)) != IFSelect_RetDone:
            raise _refuse(feature, "could not be read: it is cut short or not valid STEP")
        reader.SetSystemLengthUnit(1.0)  # mm, whatever the file's own unit
        reader.TransferRoots()
        shape = reader.OneShape()
    solids = [] if shape is None or shape.IsNull() else solids_of(shape)
    if not solids:
        what = "only surfaces, no solid" if shape is not None and not shape.IsNull() and faces_of(shape) else "no shape"
        raise _refuse(feature, f"holds {what}: export it again as a solid body")
    return solids


def _picked(feature: StepFile, solids: list):
    """The one shape `solid=` names: a solid, or several joined."""
    listed = _and_more([f"{i}: {_size(s)}" for i, s in enumerate(solids)])
    if not feature.solids:
        if len(solids) > 1:
            raise _refuse(feature, f"holds {len(solids)} solids and a part is one: give solid=0, or a list of touching "
                                   f"ones to join, or write a part for each ({listed})")
        return solids[0]
    missing = [i for i in feature.solids if i >= len(solids)]
    if missing:
        raise _refuse(feature, f"has no solid {missing[0]} ({listed})")
    first, *rest = (solids[i] for i in feature.solids)
    if not rest:
        return first
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(first)
    for solid in rest:
        tools.Append(solid)
    op = BRepAlgoAPI_Fuse()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.Build()
    joined = solids_of(op.Shape()) if op.IsDone() else []
    if len(joined) != 1:
        raise _refuse(feature, f"solids {', '.join(map(str, feature.solids))} do not join into one: they must touch "
                               "over a face; write a part for each")
    return joined[0]


def _sound(feature: StepFile, shape):
    """`shape` as one valid solid the right way out, its split faces merged."""
    if not is_valid(shape) or volume_props(shape).Mass() <= 0:
        fix = ShapeFix_Shape(shape)
        fix.Perform()
        mended = solids_of(fix.Shape())
        if len(mended) != 1 or not is_valid(mended[0]) or volume_props(mended[0]).Mass() <= 0:
            raise _refuse(feature, "holds a solid OpenCascade finds invalid and cannot mend: export it again, with a "
                                   "finer tolerance if the other system offers one")
        shape = mended[0]
    size = volume_props(shape).Mass()
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    unify.Build()
    merged = solids_of(unify.Shape())
    if len(merged) == 1 and is_valid(merged[0]) and abs(volume_props(merged[0]).Mass() - size) <= _noise(size):
        return merged[0]
    return shape


def _centre(face) -> tuple:
    c = surface_props(face).CentreOfMass()
    return c.X(), c.Y(), c.Z()


def _side_faces(shape) -> dict[str, list]:
    """The flat faces at `shape`'s extent along each of `SIDES`."""
    box = _box(shape, optimal=True)
    flat = [(f, plane_normal(f), _centre(f)) for f in faces_of(shape) if is_planar(f)]
    out = {}
    for role, way in SIDES.items():
        axis = next(i for i, c in enumerate(way) if c)
        end = box[axis + 3] if way[axis] > 0 else box[axis]
        out[role] = [f for f, n, c in flat if math.dist(n, way) <= SQUARE and abs(c[axis] - end) <= OUTERMOST]
    return out


def _named_face(feature: StepFile, shape, name: str, point: tuple):
    """The one face whose centre `point` is, else the one it lies on."""
    every = [(f, _centre(f)) for f in faces_of(shape)]
    found = [f for f, c in every if math.dist(c, point) <= AT_CENTRE]
    if not found:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        found = [f for f, _ in every if BRepExtrema_DistShapeShape(vertex, f).Value() <= ON_FACE]
    if len(found) == 1:
        return found[0]
    near = _and_more([_point_text(c) for _, c in sorted(every, key=lambda e: math.dist(e[1], point))][:3])
    why = "is on no face" if not found else f"names {len(found)} faces (an edge, or a shared centre)"
    raise _refuse(feature, f"faces={{{name!r}: ...}}: {_point_text(point)}mm {why}; give a point on one face alone, or "
                           f"its centre as aicad query prints it (nearest centres: {near}mm)")


def _tagged(feature: StepFile, shape) -> TaggedShape:
    tags = {FaceKey(f): {Tag(feature, "faces")} for f in faces_of(shape)}
    roles = [(Tag(feature, role), faces) for role, faces in _side_faces(shape).items()]
    roles += [(Tag(feature, "faces", key=name), [_named_face(feature, shape, name, p)])
              for name, p in feature.points.items()]
    frames = {}
    for tag, faces in roles:
        for face in faces:
            tags[FaceKey(face)].add(tag)
        if len(faces) == 1 and is_planar(faces[0]):
            frames[tag] = face_frame(faces[0])
    return TaggedShape(shape, TagTable({k: frozenset(t) for k, t in tags.items()}), frames)


def _bores(shape) -> int:
    """How many of `shape`'s faces are round holes: a cylinder's inside, all the way round."""
    count = 0
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        inside = (face.Orientation() == TopAbs_REVERSED) == surface.Cylinder().Position().Direct() \
            if surface.GetType() == GeomAbs_Cylinder else False
        count += inside and surface.LastUParameter() - surface.FirstUParameter() > 2 * math.pi - 1e-6
    return count


def step_solid(feature: StepFile, frame: Frame, notes: list | None) -> TaggedShape:
    """The file's solid placed on `frame`, its faces tagged; its `step-file` note in `notes`."""
    solids = _solids(feature)
    with _kernel_errors(feature, f"{feature.file} could not be used"):
        shape = _sound(feature, _picked(feature, solids))
        plain = TaggedShape(shape, TagTable({FaceKey(f): frozenset() for f in faces_of(shape)}))
        shape = moved(plain, placement_transform(frame)).shape
        body = _tagged(feature, shape)
    if notes is not None:
        bores, count = _bores(shape), len(faces_of(shape))
        holes = f", {bores} round hole{'s' if bores != 1 else ''} among them" if bores else ""
        notes.append((feature, "step-file",
                      f"{feature.file}: {_size(shape)}, {count} face{'s' if count != 1 else ''}{holes}. It is shape only: checks "
                      "that measure the body read it; those that read features (hole depth and thread, screw_fits, "
                      "drawing dimensions) see only what this part adds"))
    return body
