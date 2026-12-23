"""Which step made each face of a part's body, and the body as it stood after a step (`aicad.steps.steps_of`).

`Made(node, profile)` reads the finished body once: `Made.steps`, the part's steps; `Made.of(face)`, the later steps that
take the face to size, in order, each with its mark (none: the first step's, as cast); `Made.faces(step)`.

`Made.body_after(k)` works back from the finished body to the one after step `k`: what the later steps drill
is taken out of it, the faces round it closing over (a hole is never filled with a solid of its own: a plug's flat end
stands proud of a curved mouth), and each face they take to size grown by the sum of their allowances. A face is grown
as OpenCascade thickens it, whatever its surface, and what the growth of one face adds in line with another grows with
that one, so two machined faces keep their corner. A bore too small to leave a hole once grown is solid. A hole
OpenCascade can't close (one that breaks an edge of a face round it) and a face it can't thicken are left as finished
and named."""
import math
from functools import cached_property

from OCP.BOPTools import BOPTools_AlgoTools3D
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_MakeVertex
from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Intersection, GeomAbs_Plane
from OCP.IntTools import IntTools_Context
from OCP.gp import gp_Lin, gp_Pnt, gp_Pnt2d, gp_Vec

from aicad.core.features import Holes, _EdgeFeature
from aicad.core.part_joints import allow_covers
from aicad.kernel.cnc_brep import _normal_uv
from aicad.kernel.faces import FaceKey, faces_of, plane_normal, volume
from aicad.kernel.nondestructive import BooleanFailed, nd_close, nd_fuse
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.op_guards import TOOL_NOISE, _require_sound, _shape_or_raise
from aicad.kernel.tagged import KernelOpError
from aicad.process import allowance_of
from aicad.steps import drilled_holes, steps_of

TINY = 1e-6  # mm: an allowance under this grows nothing
ON = 1e-4  # mm: a point this near a face is on it


def covers(targets, tag) -> bool:
    """Whether one of `targets` (`machined()`'s or `cored()`'s) is face `tag`'s: it names the face, or the face is a
    blend (a `Fillet` or `Chamfer`'s `face[a, b]`) between two faces each one names, so a fillet round a core's edges is
    the core's and one between two machined faces is machined, a blend of blends likewise (W4, #47.2)."""
    if any(allow_covers(t, tag) for t in targets):
        return True
    pair = tag.source
    return (isinstance(tag.feature, _EdgeFeature) and isinstance(pair, tuple) and len(pair) == 2
            and all(covers(targets, side) for side in pair))


def _mark(marks, tags):
    """The one of `marks` whose target covers a face of `tags`, for a blend between two of them the last to name a side of
    it; None where they do not cover it."""
    if not any(covers([m.target for m in marks], t) for t in tags):
        return None
    sides = [s for t in tags for s in _sides(t)]
    return next(m for some in (tags, sides) for m in reversed(marks) if any(allow_covers(m.target, t) for t in some))


def _sides(tag) -> list:
    """`tag`, and for a blend the faces it lies between, a blend of blends down to theirs."""
    blend = isinstance(tag.feature, _EdgeFeature) and isinstance(tag.source, tuple)
    return [tag, *(s for side in tag.source for s in _sides(side))] if blend else [tag]


def cored_test(node):
    """`face -> bool`: whether `node`'s part names the face a core's (`Part.cored()`): no draft or way out is read for
    it."""
    targets = [t for t, _, _ in node.part.cored_faces]
    table = node.local_body.table.faces
    return lambda face: bool(targets) and any(covers(targets, tag) for tag in table.get(FaceKey(face), ()))


class Made:
    """The steps of `node`'s part and the faces of its finished body (in its own axes) each makes."""

    def __init__(self, node, profile):
        self.node, self.steps, self.allowance = node, steps_of(node.part, profile), allowance_of(node.part, profile)
        self._table = node.local_body.table.faces
        self._drilled = {id(h) for h in drilled_holes(node.part)}

    def of(self, face) -> tuple:
        """`((step, mark), ...)`: the later steps that take `face` to size, in order (`mark` None: a hole drilled
        there); empty for a face the first step leaves as it is."""
        tags = self._table.get(FaceKey(face), ())
        out, marks = [], []
        for step in self.steps[1:]:
            marks += step.marks
            # a blend between faces two steps make is the second's: only then are both there
            mark = _mark(step.marks, tags) or (None if out else _mark(marks, tags))
            if mark is not None or step.drills and self._is_drilled(tags):
                out.append((step, mark))
        return tuple(out)

    def _is_drilled(self, tags) -> bool:
        """Whether a drilled hole made the face, or it breaks such a hole's edge (a chamfer round its mouth)."""
        return any(isinstance(t.feature, Holes) and id(t.feature) in self._drilled
                   or isinstance(t.feature, _EdgeFeature) and isinstance(t.source, tuple) and self._is_drilled(t.source)
                   for t in tags)

    @cached_property
    def by_face(self) -> dict:
        """`FaceKey -> of(face)`, every face of the body."""
        return {FaceKey(f): self.of(f) for f in faces_of(self.node.local_body.shape)}

    def later(self, face) -> bool:
        """Whether a later step takes `face` to size: it is not the first's."""
        return bool(self.by_face[FaceKey(face)])

    def faces(self, step) -> set:
        """The `FaceKey`s of the faces `step` takes to size."""
        return {key for key, made in self.by_face.items() if any(s is step for s, _ in made)}

    def stock(self, face, k: int = 0) -> float | None:
        """What stands on `face` (mm) after step `k` for the later ones to take off, the first process's own allowance
        where a mark gives none; None for a hole a later step drills from solid."""
        later = [(s, m) for s, m in self.by_face[FaceKey(face)] if self.steps.index(s) > k]
        tags = self._table.get(FaceKey(face), ())
        if later and self._is_drilled(tags):
            return None
        return sum(self.allowance if m.allowance is None else m.allowance for _, m in later)

    def body_after(self, k: int) -> tuple:
        """`(shape, grown, filled, failed)`: the body after step `k` (the module's docstring), how many faces were
        grown and hole walls filled, and the finished body's faces that could not be."""
        whole = self.node.local_body.shape
        shut, takes = [], []
        for face in faces_of(whole):
            stock = self.stock(face, k)
            if stock is None or stock > TINY and _grown_shut(face, stock):
                shut.append(face)
            elif stock > TINY:
                takes.append((face, stock))
        try:
            shape, failed = nd_close(whole, shut) if shut else (whole, [])
        except BooleanFailed:
            shape, failed = whole, list(shut)
        filled = len(shut) - len(failed)
        kept = [f for f in faces_of(whole) if self.stock(f, k) == 0]
        grown = 0
        # the bores first, then the outside: the flat faces then grow with the bores' new mouths in them
        for face, stock in sorted(takes, key=lambda t: BRepAdaptor_Surface(t[0]).GetType() == GeomAbs_Plane):
            # none left in line with it: a neighbour's growth has covered it (a groove's sides, over its floor's)
            try:
                shape = _with_layers(shape, [_layer(f, stock) for f in _in_line(shape, face, kept)])
                grown += 1
            except (BooleanFailed, KernelOpError, *OCCT_ERRORS):
                failed.append(face)
        return shape, grown, filled, failed


def said_steps(node, profile) -> list[str]:
    """Each later step of `node`'s part in words, for its drawing and its fab pack: `MACHINED: drag.start, slot, each cast
    3mm proud`, the faces it takes to size by what stands on each before it. A feature whose every face is alike (a slot,
    a seat) is named once, any other face by its own name, in the body's order."""
    from aicad.kernel.lint_common import _face_names

    made, names, head = Made(node, profile), _face_names(node), node.part.path + "."
    faces = [(f, names(f).removeprefix(head).split(" (")[0]) for f in faces_of(node.local_body.shape)]
    out = []
    for i, step in enumerate(made.steps[1:]):
        how: dict = {}  # name -> (what stands on the face, give or take, whether the first step left it), or None
        for face, name in faces:
            steps, stands = made.of(face), made.stock(face, i)
            mark = next((m for s, m in steps if s is step), None)
            how[name] = None if not stands or mark is None else (stands, mark.varies, steps[0][0] is step)
        alike: dict = {}
        for name, way in how.items():
            alike.setdefault(name.partition(".")[0], set()).add(way)
        said: dict = {}
        for name, way in how.items():
            if way is not None:
                feature = name.partition(".")[0]
                said.setdefault(way, {})[feature if len(alike[feature]) == 1 else name] = None
        ways = [f"{', '.join(found)}, each {made.steps[0].process if first else 'left'} {stands:g}"
                f"{f' ±{varies:g}' if varies else ''}mm proud" for (stands, varies, first), found in said.items()]
        out.append(f"{step.name.upper()}: {'; '.join(ways) or 'holes alone'}")
    return out or ["MACHINED: none"]


def _with_layers(shape, layers: list):
    """`shape` with `layers` joined on. A join that leaves one valid solid larger by just the layers is sound; where they
    meet what is there already, each goes on alone, held to what every modelled join is (`_require_sound`). One the
    body already covers adds nothing."""
    if not layers:
        return shape
    op, size = nd_fuse(shape, *layers), volume(shape)
    if abs(volume(op.Shape()) - size - sum(map(volume, layers))) <= TOOL_NOISE * size:
        return _joined(op)
    for layer in layers:
        op = nd_fuse(shape, layer)
        joined = _joined(op)
        try:
            _require_sound(shape, layer, joined, "stock", "fuse", taken=op.taken(layer))
        except KernelOpError as err:
            if err.code != "no-effect":
                raise
        else:
            shape = joined
    return shape


def _joined(op):
    return _shape_or_raise(op, "stock", "OpenCascade could not add a face's stock", build=False, kind="fuse")


def _layer(face, stock: float):
    """The solid between `face` and its offset `stock` out of the material; `KernelOpError` where OpenCascade makes no
    sound one."""
    s = BRepAdaptor_Surface(face)
    if s.GetType() == GeomAbs_Plane:
        return BRepPrimAPI_MakePrism(face, gp_Vec(*(stock * c for c in plane_normal(face)))).Shape()
    op = BRepOffset_MakeOffset()  # of a copy: it rewrites the face it is given (OCCT-1010)
    op.Initialize(BRepBuilderAPI_Copy(face).Shape(), stock, ON, BRepOffset_Skin, False, False, GeomAbs_Intersection, True, False)
    op.MakeOffsetShape()
    return _shape_or_raise(op, "stock", "OpenCascade could not thicken a face", build=False)


def _grown_shut(face, stock: float) -> bool:
    """Whether `stock` on `face`, a bore's wall, leaves nothing of the bore."""
    s = BRepAdaptor_Surface(face)
    return s.GetType() == GeomAbs_Cylinder and s.Cylinder().Radius() <= stock and _concave(face, s)


def _concave(face, s) -> bool:
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    p, n = _normal_uv(face, (u0 + u1) / 2, (v0 + v1) / 2)
    o = s.Cylinder().Axis().Location()
    return n is not None and sum(a * (b - c) for a, b, c in zip(n, p, (o.X(), o.Y(), o.Z()))) < 0


def _in_line(shape, face, kept: list) -> list:
    """The faces of the body so far on `face`'s own surface that no kept face holds: what is left of `face`, and what
    was added in line with it."""
    out = []
    for f in faces_of(shape):
        p = _inside_point(f)
        if p is None or not _same_surface(f, face):
            continue
        if not any(_same_surface(k, face) and _gap(k, p) < ON for k in kept):
            out.append(f)
    return out


def _same_surface(a, b) -> bool:
    """Whether two faces lie on one plane or cylinder, facing the same way, or on the same surface of any other kind."""
    sa, sb = BRepAdaptor_Surface(a), BRepAdaptor_Surface(b)
    if sa.GetType() != sb.GetType():
        return False
    if sa.GetType() == GeomAbs_Plane:
        na, nb = plane_normal(a), plane_normal(b)
        return sum(x * y for x, y in zip(na, nb)) > 1 - 1e-9 and sb.Plane().Distance(sa.Plane().Location()) < ON
    if sa.GetType() == GeomAbs_Cylinder:
        ca, cb = sa.Cylinder(), sb.Cylinder()
        return abs(ca.Radius() - cb.Radius()) < ON and ca.Axis().IsParallel(cb.Axis(), 1e-9) and \
            _off(ca.Axis(), cb.Axis().Location()) < ON and _concave(a, sa) == _concave(b, sb)
    return a.IsPartner(b) or sa.Surface().Surface() is sb.Surface().Surface()


def _off(axis, p) -> float:
    return gp_Lin(axis).Distance(p)


def _inside_point(face):
    p, uv = gp_Pnt(), gp_Pnt2d()
    return p if BOPTools_AlgoTools3D.PointInFace_s(face, p, uv, IntTools_Context()) == 0 else None


def _gap(face, p) -> float:
    d = BRepExtrema_DistShapeShape(face, BRepBuilderAPI_MakeVertex(p).Vertex())
    return d.Value() if d.IsDone() else math.inf
