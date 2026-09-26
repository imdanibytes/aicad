"""Carry tags across a kernel operation using OpenCascade's modification history."""
from collections.abc import Hashable, Iterable, Mapping

from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS, TopoDS_Shape

from aicad.kernel.faces import FaceKey, faces_of
from aicad.refs.tags import Tag, TagTable


def propagate(
    table: TagTable,
    history,
    result: TopoDS_Shape,
    feature: Hashable,
    extra: Mapping[FaceKey, Iterable[Tag]] | None = None,
    consumed: Iterable[FaceKey] = (),
) -> TagTable:
    """Map every tagged input face to its image in `result`.

    `history` is any OCCT object with Modified() plus IsDeleted() (algorithm
    builders) or IsRemoved() (BRepTools_History). Unchanged faces keep their
    identity. `extra` adds tags to result faces (e.g. generated fillet faces);
    `consumed` input faces are dropped even if the history maps them forward.
    """
    is_deleted = getattr(history, "IsDeleted", None) or history.IsRemoved
    consumed = set(consumed)
    new: dict[FaceKey, set[Tag]] = {FaceKey(f): set() for f in faces_of(result)}
    for key, tags in table.faces.items():
        if key in consumed or is_deleted(key.face):
            continue
        images = [FaceKey(TopoDS.Face(s)) for s in history.Modified(key.face) if s.ShapeType() == TopAbs_FACE]
        for image in images or [key]:
            if image in new:
                new[image] |= tags
    for key, tags in (extra or {}).items():
        if key in new:
            new[key] |= set(tags)
    return table.advance({k: frozenset(v) for k, v in new.items()}, feature)
