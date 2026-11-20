"""The fab pack's castings (the vise example): for each cast part (`process = "cast"`), the casting the foundry pours
before the machinist's work, `castings/<id>-<part>-as-cast.step` in the part's own axes, and `castings.md`, what each
casting is: its pull direction, the faces machined after casting with the `[cast] allowance` the casting carries
there, and the holes drilled in it.

**The as-cast body** (`as_cast`) is the part as modelled, then each machined plane grown outward by the allowance (a
prism of the face along its outward normal, fused) and each drilled hole's bores filled (a solid cylinder over each
`Holes` cylinder's span, fused): the casting is solid where the machinist drills. **The pattern**
(`castings/<id>-<part>-pattern.step`) is that casting scaled up about the part's origin by `[cast] shrinkage` (the
pattern maker's contraction rule, 1% for grey iron by default): the metal shrinks as it cools, so the pattern is made
that much larger. Its limits, said in `castings.md` and as gaps: a machined face that is not a plane is not grown (a
turned bore cast undersize: none in the example), a hole's cone (a countersink, a drill point) is not filled, and
the shrinkage is one figure for the whole part (a foundry varies it by section and by direction)."""
from pathlib import Path
from types import SimpleNamespace

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Ax2, gp_Pnt, gp_Trsf, gp_Vec

from aicad.fab.gaps import FabGap
from aicad.kernel.faces import FaceKey, faces_of, plane_normal
from aicad.kernel.nondestructive import nd_fuse
from aicad.core.graph import walk as _nodes

DIR = "castings"
INDEX = "castings.md"
# the pack's README rows for what `pack` writes
README = (("castings/", "each cast part as the foundry pours it (STEP, its own axes): machined faces grown by the [cast] "
                        "allowance, drilled holes cast solid; and its pattern, scaled up by the [cast] shrinkage"),
          ("castings.md", "each casting's pull direction, machined faces and allowance"))
TINY = 1e-6  # mm: an allowance under this grows nothing (a prism that short is no solid)


def _hole_faces(node) -> set:
    """The faces of `node`'s body its `Holes` features made."""
    from aicad.core.features import Holes

    table = node.local_body.table.faces
    return {key for key, tags in table.items() if any(isinstance(t.feature, Holes) for t in tags)}


def as_cast(node, profile) -> tuple:
    """`(shape, grown, filled, skipped)`: `node`'s cast body (the module's docstring), the count of machined planes
    grown, of hole bores filled, and the names of the machined faces it could not grow (not planes)."""
    from aicad.kits.cast.kernel.cast_lints import machined_test
    from aicad.kernel.lint_common import _face_names

    shape = node.local_body.shape
    allowance = float(profile.settings("cast").allowance.value)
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


def machined_names(node) -> list[str]:
    """The faces `node`'s part marks machined, named as its drawing's notes and `castings.md` name them: a feature
    whose every face is machined (a slot, a seat) once by the feature, any other face by its own name (`drag.start`),
    in the body's order."""
    from aicad.kits.cast.kernel.cast_lints import machined_test
    from aicad.kernel.lint_common import _face_names

    names, is_machined, path = _face_names(node), machined_test(node), node.part.path
    faces = [(names(f).removeprefix(path + ".").split(" (")[0], is_machined(f)) for f in faces_of(node.local_body.shape)]
    partly = {n.partition(".")[0] for n, m in faces if not m}
    out = []
    for name, machined in faces:
        feature = name.partition(".")[0]
        name = feature if feature not in partly else name  # every face of the feature machined: the feature
        if machined and name not in out:
            out.append(name)
    return out


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The cast process's drawing hook (`aicad.process.Process.drawing`): `(notes, covered)`, a cast part's notes on
    its drawing (none for any other part): what is machined, by how much it is cast proud, and that the rest stays as
    cast; and its pattern's contraction. They cover no feature."""
    from aicad.process import process_of

    if node.local_body is None or process_of(node.part, profile).value != "cast":
        return [], set()
    allowance, shrink = float(profile.settings("cast").allowance.value), float(profile.settings("cast").shrinkage)
    machined = machined_names(node)
    return [f"MACHINED: {', '.join(machined) or 'none'}, each cast {allowance:g}mm proud; holes drilled from solid; "
            "all other surfaces as cast",
            f"CAST: sand cast, pattern {shrink * 100:g}% over size (castings.md); inside corners r >= "
            f"{float(profile.settings('cast').fillet.value):g}mm unless shown"], set()


def pattern_of(shape, shrinkage: float):
    """The pattern for a casting `shape`: it scaled up by `1 + shrinkage` about its own origin."""
    if shrinkage <= 0:
        return shape
    t = gp_Trsf()
    t.SetScale(gp_Pnt(0, 0, 0), 1.0 + shrinkage)
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def write_castings(root, rows, members, out: Path, profile) -> tuple[list, str, list]:
    """`(files, castings.md's text, gaps)` for each made row whose part is cast: its as-cast STEP in `out/castings/`
    and its section of `castings.md`. `rows` are the BOM's made rows, `members` each row's part paths (its first the
    one drawn)."""
    from aicad.kernel.export import _step, _write
    from aicad.process import process_of, pull_direction_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    files, gaps = [], []
    allowance = float(profile.settings("cast").allowance.value)
    shrink = float(profile.settings("cast").shrinkage)
    lines = ["# Castings", "",
             "Each cast part as the foundry pours it: the part as machined, each machined face grown by the "
             f"`[cast] allowance` ({allowance:g}mm) and each drilled hole filled, in the part's own axes "
             "(`castings/<id>-<part>-as-cast.step`); and its pattern, the casting scaled up about the part's "
             f"origin by the `[cast] shrinkage` ({shrink * 100:g}%, the pattern maker's contraction rule) "
             "(`castings/<id>-<part>-pattern.step`).", ""]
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
        pattern_stem = f"{Path(row.file).stem}-pattern"
        data = _step([(SimpleNamespace(part=SimpleNamespace(path=f"{row.id} {row.designation} pattern")),
                       SimpleNamespace(shape=pattern_of(shape, shrink)))], pattern_stem)
        file = out / DIR / f"{pattern_stem}.step"
        _write(file, data)
        files.append(file)
        machined = machined_names(node)
        pull = pull_direction_of(node.part, profile).value
        lines += [f"## {row.id} {row.designation}", "",
                  f"- material: {row.material}; pull direction {tuple(round(c, 3) + 0.0 for c in pull)} in its own axes",
                  f"- machined faces ({len(machined)}), each cast {allowance:g}mm proud: {', '.join(machined) or 'none'}",
                  f"- drilled: {filled} bore{'s' if filled != 1 else ''} cast solid",
                  f"- as cast: `{DIR}/{stem}.step`",
                  f"- pattern: `{DIR}/{pattern_stem}.step`, {1 + shrink:g} x the casting", ""]
        if skipped:
            gaps.append(FabGap(path, f"{row.id} as cast: machined faces that are not planes are cast to size: "
                                  f"{', '.join(skipped)}", "grow them by hand on the pattern drawing, or machine "
                                                            "only planes and holes"))
    return files, "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `castings.md`, None: none written; whether the pack's README lists it; gaps)`."""
    made = [r for r in bom.rows if r.kind == "made"]
    files, text, gaps = write_castings(root, made, bom.members, out, profile)
    return (text if files else None), bool(files), gaps

