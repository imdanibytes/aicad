"""A child's outer face by its outward normal (step-by-step spec §2 A): `part.facing("+z")`, the port an assembly
attaches to without the child declaring one. Of the child's planar faces whose outward normal is the direction (in
its own axes), the outermost along it; `at=` takes the outermost of those under that point (along the normal). Its
frame is the face's nominal frame when it has one (a Box's top: its centre, whatever holes it has), else its
centroid frame, by the face-frame rule (spec §5.2), then placed as the child is."""
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Pnt

from aicad.core.directions import direction_name
from aicad.core.graph import ModelError
from aicad.kernel.faces import centroid, faces_of, is_planar, plane_normal
from aicad.kernel.frames import face_frame

ALIGNED = 1e-6  # the face's normal within this (1 - cosine) of the direction
LEVEL = 1e-6  # mm: faces this close along the direction are equally outermost


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def facing_frame(built, facing) -> "Frame":
    """The frame of `facing` (a `core.part.Facing`) on `built`, the child it names, as `built` stands now."""
    built = _find(built, facing.part)
    body = built.local_body if built.local_body is not None else built.body
    what = f"{facing.part.path}.{facing}"
    if body is None:
        raise ModelError(f"{what}: {facing.part.path} has no body of its own (an assembly); attach to one of its "
                         f"parts' ports, forwarded (self.port(name, self.<child>.<port>))", path=facing.part.path,
                         code="reference-cardinality", source=facing.source)
    n = facing.direction
    found = [(f, _dot(centroid(f), n)) for f in faces_of(body.shape)
             if is_planar(f) and 1 - _dot(plane_normal(f), n) <= ALIGNED]
    if facing.at is not None:
        point = [0.0 if c is None else c for c in facing.at.coords]
        found = [(f, h) for f, h in found if _under(f, point, n, h)]
    if not found:
        under = "" if facing.at is None else f" under {facing.at}"
        raise ModelError(f"{what}: {facing.part.path} has no flat face facing {direction_name(n)}{under}",
                         path=facing.part.path, code="reference-cardinality", source=facing.source)
    top = max(h for _, h in found)
    outer = [f for f, h in found if top - h <= LEVEL]
    if len(outer) > 1:
        centres = "; ".join("(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in centroid(f)) + ")" for f in outer)
        raise ModelError(f"{what}: {len(outer)} faces of {facing.part.path} are outermost facing {direction_name(n)}, "
                         f"centred at {centres}mm in its axes; say which with at=xyz(...) under one of them",
                         path=facing.part.path, code="reference-cardinality", source=facing.source)
    frame = _nominal(body, outer[0]) or face_frame(outer[0])
    return frame if built.placement is None else frame.transformed(built.placement)


def _find(built, part):
    """The node of `part` in `built`'s tree (`built` itself, or the assembly holding it)."""
    if built.part is part:
        return built
    for child in built.children.values():
        if child.part is part:
            return child
    for child in built.children.values():
        found = _find(child, part) if child.children else None
        if found is not None:
            return found
    if built.part is not None and any(c.part is part for c in built.children.values()):
        return built
    raise ModelError(f"{part.path} is not evaluated here", path=part.path, code="reference-cardinality")


def _under(face, point, n, height) -> bool:
    """Whether `point`, moved along `n` onto the plane of `face` (at `height` along n), lies on the face."""
    shift = height - _dot(point, n)
    p = gp_Pnt(*(c + shift * d for c, d in zip(point, n)))
    return BRepClass_FaceClassifier(face, p, 1e-6).State() != TopAbs_OUT


def _nominal(body, face):
    """The nominal frame of the primitive face `face` is a piece of, when it has one and `face` is its only piece
    (holes through it keep it whole), else None."""
    pieces: dict = {}
    for key, tags in body.table.faces.items():
        for t in tags:
            pieces[t] = pieces.get(t, 0) + 1
    for key, tags in body.table.faces.items():
        if key.face.IsSame(face):
            framed = [t for t in tags if t in body.frames]
            if len(framed) == 1 and pieces[framed[0]] == 1:
                return body.frames[framed[0]]
    return None
