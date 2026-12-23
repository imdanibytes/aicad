"""Extrude up to a face (the drill housing, 2026-10-27): `Extrude(sketch, until=face, offset=...)`.

The mouse's button posts had to end inside a sloping 1.8mm wall; their height was set by hand from rays (its
findings, 1). Here the extrude runs from its sketch plane until it meets the faces `until` names, moved `offset` out
of their material (out along their outward normal; negative: into it): a boss or rib grown to a curved wall's
inside, a raised letter standing `offset` proud of a curved face, a debossed one sunk `-offset` into it.

How (`until_tool`): the sketch is swept along its direction (+n for an add, -n for a cut) past the farthest point of
the faces; the faces (offset with OCCT's simple offset when `offset` is not 0) split that prism
(`nd_split`), and the piece holding the sketch face is the tool. Its faces are tagged from the splitter's
history: `start` the sketch face, `side[key]` each side's piece, `end` the face(s) the target faces left on it (a
curved end has no nominal frame). A section the faces do not stop over its whole area is refused, naming the faces:
the prism's piece then still reaches the far end."""
from collections.abc import Hashable

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepOffset import BRepOffset_MakeSimpleOffset
from OCP.TopoDS import TopoDS, TopoDS_Compound

from aicad.kernel.embedded import clear_of
from aicad.kernel.faces import (
    FaceKey,
    centroid,
    extent_along,
    faces_of,
    solids_of,
    sound_solid,
)
from aicad.kernel.history import shapes_of
from aicad.kernel.nondestructive import BooleanFailed, nd_split
from aicad.kernel.ops import fuse, merge_faces
from aicad.kernel.paste import pasted
from aicad.kernel.sketch import SketchFace
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

MARGIN = 1.0  # mm the prism reaches past the faces' farthest point
FUZZY = 1e-5  # mm: the splitter's fuzzy value, so faces meeting at a seam within it split as one surface


def _compound(shapes):
    comp = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(comp)
    for s in shapes:
        builder.Add(comp, s)
    return comp


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    box.SetGap(FUZZY)
    return box


def _near(shape, faces: list) -> list:
    """The faces whose boxes meet `shape`'s: the others cannot split it (a lettering's glyphs against a rim's many
    faces)."""
    box = _box(shape)
    return [f for f in faces if not box.IsOut(_box(f))]


def offset_faces(faces: list, offset: float, feature: Hashable, head: str) -> list:
    """`faces` moved `offset` mm along their outward normals (OCCT's simple offset of each), or as they are at 0."""
    if not offset:
        return list(faces)
    out = []
    for face in faces:
        op = BRepOffset_MakeSimpleOffset(face, offset)
        op.Perform()
        if not op.IsDone():
            raise KernelOpError(feature, f"{head}: a face could not be offset {offset:g}mm")
        out.extend(faces_of(op.GetResultShape()))
    return out


def reach(sf: SketchFace, faces: list, direction: int) -> float:
    """How far along `direction`·n from the sketch plane the faces' farthest point lies (mm)."""
    n = tuple(direction * c for c in sf.frame.n)
    box = Bnd_Box()
    for f in faces:
        BRepBndLib.Add_s(f, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    o = sf.frame.origin
    return max(sum((c - oc) * nc for c, oc, nc in zip(corner, o, n))
               for corner in ((x, y, z) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y()) for z in (lo.Z(), hi.Z())))


def until_tool(feature: Hashable, prism: TaggedShape, sf: SketchFace, faces: list, offset: float, direction: int,
               length: float, index: int | None, label: str, head: str) -> TaggedShape:
    """The piece of `prism` (the sketch swept `length` along `direction`·n, tagged start / end / side[key]) from the
    sketch to the target `faces` (already offset), tagged from the splitter's history (the module's docstring);
    `label` names the faces in a refusal."""
    try:
        op = nd_split(prism.shape, *_near(prism.shape, faces), fuzzy=FUZZY)
    except BooleanFailed as err:
        raise KernelOpError(feature, f"{head}: the faces could not split the swept sketch") from err
    start_tag = Tag(feature, "start", index=index)
    [start] = [k.face for k, tags in prism.table.faces.items() if start_tag in tags]

    def images(face) -> list:
        mod = [TopoDS.Face(s) for s in shapes_of(op.Modified(face)) if s.ShapeType().name == "TopAbs_FACE"]
        return mod or ([] if op.IsDeleted(face) else [face])

    start_images = {FaceKey(f) for f in images(start)}
    pieces = [s for s in solids_of(op.Shape()) if any(FaceKey(f) in start_images for f in faces_of(s))]
    if len(pieces) != 1:
        raise KernelOpError(feature, f"{head}: {label} crosses the sketch itself, so nothing lies between them")
    piece = pieces[0]
    n = tuple(direction * c for c in sf.frame.n)
    far = extent_along(piece, sf.frame.origin, n)[1]
    if far > length - MARGIN / 2:
        end_key = next((k for k, tags in prism.table.faces.items() if Tag(feature, "end", index=index) in tags), None)
        ends = [] if end_key is None else [f for f in images(end_key.face) if any(FaceKey(f) == FaceKey(g) for g in
                                                                                  faces_of(piece))]
        where = "" if not ends else " at ({:.1f}, {:.1f}, {:.1f})mm".format(*centroid(ends[0]))
        raise KernelOpError(feature, head).explained(
            head, f"{label} does not stop the sketch over its whole section: part of it runs past the faces' edge, "
                  f"or misses them, and reaches the extrude's far end{where}. Move the sketch inside the faces' "
                  "outline, or name more faces")
    if not sound_solid(piece):
        raise KernelOpError(feature, f"{head}: nothing lies between the sketch and {label}")
    roles: dict[FaceKey, Tag] = {}
    for key, tags in prism.table.faces.items():
        for img in images(key.face):
            roles[FaceKey(img)] = next(iter(tags))
    end_tag = Tag(feature, "end", index=index)
    table = {}
    for f in faces_of(piece):
        tag = roles.get(FaceKey(f))
        if tag is None or tag == end_tag:  # a piece of a target face: the end
            tag = end_tag
        table[FaceKey(f)] = frozenset({tag})
    return TaggedShape(piece, TagTable(table))


def joined(body: TaggedShape, tool: TaggedShape, feature: Hashable) -> TaggedShape:
    """`body` with `tool`, an add's from `until_tool`, joined. The two share the faces it ends on exactly; where that
    face is freeform OCCT's union can fail on it, and as nothing is left to find, the tool is pasted on instead."""
    try:
        return fuse(body, tool, feature)
    except KernelOpError as err:
        if err.code != "feature-failed" or not clear_of(tool.shape, body.shape):
            raise
        out = pasted(body, tool, feature)
        if out is None:
            raise
        return merge_faces(out, feature) or out


def needed_length(sf: SketchFace, faces: list, direction: int, feature: Hashable, label: str, head: str) -> float:
    """The prism's length: past the faces' farthest point by `MARGIN`; refused when they lie wholly behind the
    sketch."""
    far = reach(sf, faces, direction)
    if far <= 1e-6:
        side = "under" if direction < 0 else "behind"
        raise KernelOpError(feature, head).explained(
            head, f"{label} lies wholly {side} the sketch plane, on the side the extrude does not go")
    return far + MARGIN

