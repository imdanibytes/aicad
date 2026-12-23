"""A shell whose wall is thicker than a rounding on the body: the inside of that corner is sharp.

Inward by more than its radius, a rounding's offset vanishes and the faces beside it meet: the cavity is that of the
body with the rounding taken off. OCCT's offset builds each face's own offset and fails there. So the cavity is made
from the body without those roundings (`BRepAlgoAPI_Defeaturing`), and cut out of the body as it is."""
from collections.abc import Hashable

from OCP.BRepAlgoAPI import BRepAlgoAPI_Defeaturing
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS

from aicad.kernel import explain, surfaces
from aicad.kernel.faces import FaceKey, faces_of, solids_of, sound_solid, volume
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.op_guards import _kernel_errors
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag


def thin_rounds(target: TaggedShape, openings: FaceSet, thickness: float) -> list:
    """The roundings of `target` that bulge tighter than the wall."""
    opened, out = set(openings), []
    for face in faces_of(target.shape):
        if FaceKey(face) in opened or not explain._is_fillet_face(target.table.faces.get(FaceKey(face), ())):
            continue
        convex = surfaces.curvature(face, 5).convex
        if convex is not None and convex[0] <= thickness * (1 + 1e-6):
            out.append(face)
    return out


def shell_past(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable, head: str, rounds: list,
               hollow) -> TaggedShape:
    """`target` hollowed as though `rounds` were not there inside; `hollow(plain, openings)` shells a body."""
    with _kernel_errors(feature, head):
        op = BRepAlgoAPI_Defeaturing()
        op.SetShape(target.shape)
        for face in rounds:
            op.AddFaceToRemove(face)
        op.SetToFillHistory(True)
        op.Build()
        solids = solids_of(op.Shape()) if op.IsDone() else []
        if len(solids) != 1 or not sound_solid(solids[0]) or volume(solids[0]) < volume(target.shape):
            raise KernelOpError(feature, f"{head}: OCCT cannot take the roundings under the wall off the body")
        plain = TaggedShape(solids[0], propagate(target.table, op, solids[0], feature, consumed=map(FaceKey, rounds)),
                            target.frames)
        held = set(plain.table.faces)
        opened = tuple(image for key in openings for image in _after(op, key.face) if image in held)
        walls = hollow(plain, FaceSet(openings.ref, opened, None))
        inside = nd_cut(plain.shape, walls.shape)
        cavity = max(solids_of(inside.Shape()), key=volume, default=None)
        if cavity is None:
            raise KernelOpError(feature, f"{head}: no cavity is left", code="no-effect")
        cut = nd_cut(target.shape, cavity)
        solids = solids_of(cut.Shape())
        if len(solids) != 1 or not sound_solid(solids[0]):
            raise KernelOpError(feature, f"{head}: hollowing leaves {len(solids)} pieces")
        shape = solids[0]
        off = volume(target.shape) - volume(cavity) - volume(shape)
        if abs(off) > 1e-6 * volume(target.shape):
            raise KernelOpError(feature, f"{head}: the cavity is {off:.3g}mm3 off what it took")
        extra: dict = {image: {Tag(feature, "rim")} for key in openings for image in _after(cut, key.face)}
        for key, tags in walls.table.faces.items():  # the inner walls, by the names the shell gave them
            inner = {t for t in tags if t.feature is feature and t.role == "inner"}
            for bound in _after(inside, key.face) if inner else ():
                for image in _after(cut, bound.face):
                    extra.setdefault(image, set()).update(inner)
        table = propagate(target.table, cut, shape, feature, extra, consumed=set(openings))
        bare = sum(not tags for tags in table.faces.values())
        if bare:
            raise KernelOpError(feature, f"{head}: OCCT's history leaves {bare} faces without a name")
    return TaggedShape(shape, table, {**walls.frames, **target.frames})


def _after(op, face) -> list[FaceKey]:
    """What `op` made of `face`: itself, when it left it alone."""
    images = [FaceKey(TopoDS.Face(s)) for s in shapes_of(op.Modified(face)) if s.ShapeType() == TopAbs_FACE]
    return images or [FaceKey(face)]
