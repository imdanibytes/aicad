"""Bodies beside the part's (`aicad.core.multibody`): sheets made, thickened, sewn, used to trim, and bodies combined.
Every face is named from OCCT's history, as everywhere; none is found again by where it lies."""
from collections.abc import Hashable

from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape, BRepOffsetAPI_MakeThickSolid
from OCP.collections import HArray2_gp_Pnt
from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
from OCP.gp import gp_Pnt
from OCP.ShapeFix import ShapeFix_Solid
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS, TopoDS_Shell

from aicad.core.multibody import Combine, Offset, Surface, Thicken, Trim
from aicad.core.graph import ModelError
from aicad.kernel.faces import FaceKey, faces_of, is_planar, shells_of, solids_of, sound_solid, volume_props
from aicad.kernel.frames import face_frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.nondestructive import nd_common, nd_cut, nd_split
from aicad.kernel.op_guards import _kernel_errors, _noise, _note_tool, _require_sound, _shape_or_raise
from aicad.kernel.ops import fuse
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag, TagTable


def apply_bodies(feature, body: TaggedShape | None, others: dict, roles: dict) -> TaggedShape:
    """`body`, the one `feature` acts on (None: none yet), after it; `others` the bodies beside it."""
    if isinstance(feature, Surface):
        return _sheet(feature)
    if isinstance(feature, Offset):
        return _offset(feature, body, others)
    if isinstance(feature, Trim):
        return trim(_need(body, feature), _of(feature.by, others, feature), feature.keep, feature)
    if isinstance(feature, Combine):
        tool = _of(feature.tool, others, feature)
        if feature.how == "add":
            return tool if body is None else fuse(body, tool, feature)
        return combine(_need(body, feature), tool, feature.how, feature)
    if isinstance(feature, Thicken):
        new = thicken(_of(feature.surface, others, feature), feature.t, feature)
    else:
        new = knit([_of(s, others, feature) for s in feature.surfaces], feature.gap, feature)
    _note_tool(feature, None, new.shape, curved=True)
    return new if body is None else fuse(body, new, feature)


def _need(body, feature) -> TaggedShape:
    if body is None:
        raise ModelError(f"{type(feature).__name__} needs an existing body to work on: make it first",
                         path=feature.path, code="needs-body", source=feature._source)
    return body


def _of(maker, others: dict, feature) -> TaggedShape:
    if maker not in others:
        raise ModelError(f"{maker} is not a body apart from the part's: make it .apart(), before {feature}, and use it "
                         "once", path=feature.path, code="needs-body", source=feature._source)
    return others[maker]


def _shell(faces) -> TopoDS_Shell:
    shell, builder = TopoDS_Shell(), BRep_Builder()
    builder.MakeShell(shell)
    for face in faces:
        builder.Add(shell, face)
    return shell


def _named(shape, tags: dict, feature: Hashable, head: str) -> TaggedShape:
    """`shape` with `tags` (`FaceKey` -> its tags), every face named; a flat face alone under its tag gets its frame."""
    faces = {FaceKey(f): frozenset(tags.get(FaceKey(f), ())) for f in faces_of(shape)}
    if not all(faces.values()):
        raise KernelOpError(feature, f"{head}: OCCT's history leaves {sum(not t for t in faces.values())} of its "
                                     f"{len(faces)} faces without a name")
    table = TagTable(faces)
    frames = {t: face_frame(key.face) for key, ts in faces.items() for t in ts
              if table.count(t) == 1 and is_planar(key.face)}
    return TaggedShape(shape, table, frames)


def _sheet(feature: Surface) -> TaggedShape:
    head = "sheet failed"
    grid = feature.grid
    points = HArray2_gp_Pnt(1, len(grid), 1, len(grid[0]))
    for i, row in enumerate(grid, start=1):
        for j, p in enumerate(row, start=1):
            points.SetValue(i, j, gp_Pnt(*p))
    with _kernel_errors(feature, head):
        fit = GeomAPI_PointsToBSplineSurface()
        fit.Interpolate(points)
        face = BRepBuilderAPI_MakeFace(fit.Surface(), 1e-6).Face()
    return _named(_shell([face]), {FaceKey(face): {Tag(feature, "surface")}}, feature, head)


def _offset(feature: Offset, body: TaggedShape | None, others: dict) -> TaggedShape:
    head = "offset failed"
    tag = feature.ref.tag
    held = next((b for b in others.values() if b.table.is_known(tag)), body)
    faces = [key.face for key in resolve(_need(held, feature).table, tag)]
    with _kernel_errors(feature, head):
        op = BRepOffsetAPI_MakeOffsetShape()
        op.PerformBySimple(_shell(faces), feature.d)
        if not op.IsDone():
            raise KernelOpError(feature, f"{head}: OCCT cannot offset {feature.ref} by {feature.d:g}mm")
        shape = op.Shape()
    return _named(shape, {FaceKey(f): {Tag(feature, "surface")} for f in faces_of(shape)}, feature, head)


def thicken(sheet: TaggedShape, t: float, feature) -> TaggedShape:
    head = f"thicken by {t:g}mm failed"
    with _kernel_errors(feature, head):
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidBySimple(sheet.shape, t)
        if not op.IsDone():
            raise KernelOpError(feature, f"{head}: the sheet curves tighter than its thickness, or folds")
        shape = _solid(op.Shape())
        if not sound_solid(shape):
            raise KernelOpError(feature, f"{head}: the result is not one valid solid (the sheet may curve tighter than "
                                         "its thickness)")
        tags: dict = {}
        for key, names in sheet.table.faces.items():
            offsets = {FaceKey(TopoDS.Face(s)) for s in shapes_of(op.Generated(key.face))
                       if s.ShapeType() == TopAbs_FACE}
            for face in faces_of(shape):
                if face.IsSame(key.face):
                    tags.setdefault(FaceKey(face), set()).update(names)
                elif any(face.IsSame(o.face) for o in offsets):
                    tags.setdefault(FaceKey(face), set()).add(Tag(feature, "offset"))
        for face in faces_of(shape):
            tags.setdefault(FaceKey(face), {Tag(feature, "side")})
    return _named(shape, tags, feature, head)


def _solid(shape):
    solids = solids_of(shape)
    fix = ShapeFix_Solid(solids[0] if solids else BRepBuilderAPI_MakeSolid(shells_of(shape)[0]).Solid())
    fix.Perform()
    return fix.Solid()


def knit(sheets: list[TaggedShape], gap: float, feature) -> TaggedShape:
    head = "knit failed"
    with _kernel_errors(feature, head):
        sewing = BRepBuilderAPI_Sewing(gap)
        for sheet in sheets:
            for key in sheet.table.faces:
                sewing.Add(key.face)
        sewing.Perform()
        open_edges = sewing.NbFreeEdges()
        shells = shells_of(sewing.SewedShape())
        if open_edges or len(shells) != 1:
            raise KernelOpError(feature, f"{head}: the sheets do not close: {open_edges} edges are on one sheet only "
                                         f"(within {gap:g}mm), in {len(shells)} pieces")
        shape = _solid(sewing.SewedShape())
        if not sound_solid(shape):
            raise KernelOpError(feature, f"{head}: the sheets close, but not into one valid solid")
        tags: dict = {}
        solid_faces = faces_of(shape)
        for sheet in sheets:
            for key, names in sheet.table.faces.items():
                image = sewing.Modified(key.face)
                image = key.face if image.IsNull() else image
                for face in solid_faces:
                    if face.IsSame(image):
                        tags.setdefault(FaceKey(face), set()).update(names)
    return _named(shape, tags, feature, head)


def trim(body: TaggedShape, sheet: TaggedShape, keep: str, feature) -> TaggedShape:
    """The pieces of `body` below or above `sheet`: a piece lies below when the sheet's face looks out of it."""
    head = "trim failed"
    with _kernel_errors(feature, head):
        op = nd_split(body.shape, sheet.shape)
        pieces = solids_of(op.Shape())
        cut = {}  # the sheet's pieces in the result, and how each lies to the sheet's own side
        for key in sheet.table.faces:
            for image in shapes_of(op.Modified(key.face)):
                face = TopoDS.Face(image)
                cut[FaceKey(face)] = (face, key.face)
        kept = []
        for piece in pieces:
            sides = {_looks_along(f, *cut[FaceKey(f)]) for f in faces_of(piece) if FaceKey(f) in cut}
            if len(sides) != 1:
                raise KernelOpError(feature, f"{head}: the sheet does not go right across the body")
            if sides == {keep == "below"}:
                kept.append(piece)
        if len(pieces) < 2:
            raise KernelOpError(feature, f"{head}: the sheet does not go right across the body, so it has no two sides",
                                code="no-effect")
        if len(kept) != 1:
            raise KernelOpError(feature, f"{head}: {len(kept)} pieces lie {keep} the sheet, and a body is one solid",
                                code="invalid-solid")
        shape = kept[0]
        if not sound_solid(shape):
            raise KernelOpError(feature, f"{head}: the result is not a valid solid")
        table = propagate(body.table.union(sheet.table), op, shape, feature)
        lost = sum(volume_props(p).Mass() for p in pieces) - volume_props(body.shape).Mass()
        if abs(lost) > _noise(volume_props(body.shape).Mass()):
            raise KernelOpError(feature, f"{head}: the pieces are {lost:.3g}mm3 off the body they came from")
    return _named_after(shape, table, {**body.frames, **sheet.frames}, feature, head)


def _looks_along(face, image, original) -> bool:
    """Whether `face`, a piece of the sheet's face `original` as a solid holds it, looks to the sheet's + side: the
    split keeps the surface, so only the orientations differ."""
    return (face.Orientation() == TopAbs_REVERSED) == (original.Orientation() == TopAbs_REVERSED)


def combine(body: TaggedShape, tool: TaggedShape, how: str, feature) -> TaggedShape:
    """`body` less `tool`, or what they share, every face of both under its own name."""
    head = f"combine ({how}) failed"
    with _kernel_errors(feature, head):
        if how == "cut":
            op = nd_cut(body.shape, tool.shape)
            shape = _shape_or_raise(op, feature, head, build=False, kind="cut")
            _require_sound(body.shape, tool.shape, shape, feature, "cut", taken=op.taken(tool.shape))
        else:
            op = nd_common(body.shape, tool.shape)
            if not solids_of(op.Shape()):
                raise KernelOpError(feature, f"{head}: the two bodies share nothing", code="no-effect")
            shape = _shape_or_raise(op, feature, head, build=False)
            whole = volume_props(body.shape).Mass()
            rest = volume_props(nd_cut(body.shape, tool.shape).Shape()).Mass()
            off = volume_props(shape).Mass() + rest - whole
            if abs(off) > _noise(whole):
                raise KernelOpError(feature, f"{head}: what they share and what is left are {off:.3g}mm3 off the body")
        table = propagate(body.table.union(tool.table), op, shape, feature)
    # a cut turns the tool's faces round: their frames look out of the tool, into the body
    frames = tool.frames if how == "common" else {t: f.flipped() for t, f in tool.frames.items()}
    return _named_after(shape, table, {**body.frames, **frames}, feature, head)


def _named_after(shape, table: TagTable, frames: dict, feature, head: str) -> TaggedShape:
    bare = sum(not tags for tags in table.faces.values())
    if bare:
        raise KernelOpError(feature, f"{head}: OCCT's history leaves {bare} faces without a name")
    return TaggedShape(shape, table, frames)
