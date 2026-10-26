"""The fab pack's castings (the vise example): for each cast part (`process = "cast"`), the casting the foundry pours
before the machinist's work, `castings/<id>-<part>-as-cast.step` in the part's own axes, and `castings.md`, what each
casting is: its pull direction, the faces machined after casting with the `[cast] allowance` the casting carries
there, and the holes drilled in it.

**The as-cast body** (`as_cast`) is the part as modelled, then each machined plane grown outward by the allowance (a
prism of the face along its outward normal, fused) and each drilled hole's bores filled (a solid cylinder over each
`Holes` cylinder's span, fused): the casting is solid where the machinist drills. Its limits, said in `castings.md`
and as gaps: a machined face that is not a plane is not grown (a turned bore cast undersize: none in the example), a
hole's cone (a countersink, a drill point) is not filled, and the pattern's shrinkage allowance (the pattern maker's
contraction rule, about 1% for grey iron) is not applied: the STEP is the casting, not the pattern."""
from pathlib import Path
from types import SimpleNamespace

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

from aicad.fab.gaps import Gap
from aicad.kernel.faces import FaceKey, faces_of, plane_normal
from aicad.kernel.nondestructive import nd_fuse

DIR = "castings"
INDEX = "castings.md"
TINY = 1e-6  # mm: an allowance under this grows nothing (a prism that short is no solid)


def _hole_faces(node) -> set:
    """The faces of `node`'s body its `Holes` features made."""
    from aicad.core.features import Holes

    table = node.local_body.table.faces
    return {key for key, tags in table.items() if any(isinstance(t.feature, Holes) for t in tags)}


def as_cast(node, profile) -> tuple:
    """`(shape, grown, filled, skipped)`: `node`'s cast body (the module's docstring), the count of machined planes
    grown, of hole bores filled, and the names of the machined faces it could not grow (not planes)."""
    from aicad.kernel.cast_lints import machined_test
    from aicad.kernel.lint import _face_names

    shape = node.local_body.shape
    allowance = float(profile.cast_allowance.value)
    is_machined, holes, names = machined_test(node), _hole_faces(node), _face_names(node)
    adds, skipped, grown, filled = [], [], 0, 0
    for face in faces_of(shape):
        key = FaceKey(face)
        surface = BRepAdaptor_Surface(face)
        if key in holes:
            if surface.GetType() == GeomAbs_Cylinder:
                c = surface.Cylinder()
                _, _, v0, v1 = BRepTools.UVBounds_s(face)
                d, o = c.Axis().Direction(), c.Axis().Location()
                start = gp_Pnt(o.X() + v0 * d.X(), o.Y() + v0 * d.Y(), o.Z() + v0 * d.Z())
                adds.append(BRepPrimAPI_MakeCylinder(gp_Ax2(start, d), c.Radius(), v1 - v0).Shape())
                filled += 1
            continue
        if allowance < TINY or not is_machined(face):
            continue
        if surface.GetType() != GeomAbs_Plane:
            skipped.append(names(face))
            continue
        n = plane_normal(face)
        adds.append(BRepPrimAPI_MakePrism(face, gp_Vec(*(allowance * c for c in n))).Shape())
        grown += 1
    for add in adds:
        op = nd_fuse(shape, add)
        if op.IsDone():
            shape = op.Shape()
    return shape, grown, filled, sorted(set(skipped))


def write_castings(root, rows, members, out: Path, profile) -> tuple[list, str, list]:
    """`(files, castings.md's text, gaps)` for each made row whose part is cast: its as-cast STEP in `out/castings/`
    and its section of `castings.md`. `rows` are the BOM's made rows, `members` each row's part paths (its first the
    one drawn)."""
    from aicad.kernel.cast_lints import machined_test
    from aicad.kernel.export import _step, _write
    from aicad.kernel.lint import _face_names
    from aicad.process import process_of, pull_direction_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    files, gaps = [], []
    allowance = float(profile.cast_allowance.value)
    lines = ["# Castings", "",
             "Each cast part as the foundry pours it: the part as machined, each machined face grown by the "
             f"`[cast] allowance` ({allowance:g}mm) and each drilled hole filled, in the part's own axes "
             "(`castings/<id>-<part>-as-cast.step`). The pattern is this casting scaled up by the pattern maker's "
             "contraction rule (about 1% for grey iron): aicad does not apply it (a gap below).", ""]
    for row in rows:
        path = members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != "cast":
            continue
        shape, grown, filled, skipped = as_cast(node, profile)
        stem = f"{Path(row.file).stem}-as-cast"
        data = _step([(SimpleNamespace(part=SimpleNamespace(path=f"{row.id} {row.designation} as cast")),
                       SimpleNamespace(shape=shape))], stem)
        file = out / DIR / f"{stem}.step"
        _write(file, data)
        files.append(file)
        names, is_machined = _face_names(node), machined_test(node)
        machined = sorted({names(f).removeprefix(path + ".") for f in faces_of(node.local_body.shape)
                           if is_machined(f)})
        pull = pull_direction_of(node.part, profile).value
        lines += [f"## {row.id} {row.designation}", "",
                  f"- material: {row.material}; pull direction {tuple(round(c, 3) + 0.0 for c in pull)} in its own axes",
                  f"- machined faces ({len(machined)}), each cast {allowance:g}mm proud: {', '.join(machined) or 'none'}",
                  f"- drilled: {filled} bore{'s' if filled != 1 else ''} cast solid",
                  f"- as cast: `{DIR}/{stem}.step`", ""]
        if skipped:
            gaps.append(Gap(path, f"{row.id} as cast: machined faces that are not planes are cast to size: "
                                  f"{', '.join(skipped)}", "grow them by hand on the pattern drawing, or machine "
                                                            "only planes and holes"))
        gaps.append(Gap(path, f"{row.id} pattern: the shrinkage (contraction) allowance is not applied to "
                              f"{stem}.step", "the pattern maker scales the casting by the foundry's contraction "
                                              "rule for the alloy (about 1% for grey iron)"))
    return files, "\n".join(lines) + "\n", gaps


def _nodes(node):
    yield node
    for child in node.children.values():
        yield from _nodes(child)
