"""The fab pack's castings (the vise example): for each cast part (`process = "cast"`), the casting the foundry pours
before the machinist's work, `castings/<id>-<part>-as-cast.step` in the part's own axes, and `castings.md`, what each
casting is: its pull direction, the faces machined after casting with the `[cast] allowance` the casting carries
there, and the holes drilled in it.

**The as-cast body** is the part as it stood after its first step (`aicad.kernel.steps.Made.body_after`): each face a
later step takes to size grown by what its steps take off (`[cast] allowance` where `machined()` gives none), and each
hole it drills cast solid. **The pattern** (`castings/<id>-<part>-pattern.step`) is that casting scaled up about the
part's origin by `[cast] shrinkage` (the pattern maker's contraction rule, 1% for grey iron by default): the metal
shrinks as it cools, so the pattern is made that much larger. Its limits, said in `castings.md` and as gaps: a face
OpenCascade can't thicken is not grown, a hole it can't close not filled, and the shrinkage is one figure for the whole part (a foundry varies it by
section and by direction)."""
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Pnt, gp_Trsf

from aicad.fab.gaps import FabGap
from aicad.kernel.steps import Made, said_steps
from aicad.core.graph import walk as _nodes

DIR = "castings"
INDEX = "castings.md"
# the pack's README rows for what `pack` writes
README = (("castings/", "each cast part as the foundry pours it (STEP, its own axes): machined faces grown by the [cast] "
                        "allowance, drilled holes cast solid; and its pattern, scaled up by the [cast] shrinkage"),
          ("castings.md", "each casting's pull direction, machined faces and allowance"))


def as_cast(node, profile) -> tuple:
    """`(shape, grown, filled, skipped)`: `node`'s cast body (the module's docstring), the count of machined faces
    grown, of hole walls filled, and the names of the faces it left as finished."""
    from aicad.kernel.lint_common import _face_names

    names = _face_names(node)
    shape, grown, filled, failed = Made(node, profile).body_after(0, _allowance(profile))
    return shape, grown, filled, sorted({names(f) for f in failed})


def _allowance(profile) -> float:
    return float(profile.settings("cast").allowance.value)


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The cast process's drawing hook (`aicad.process.Process.drawing`): `(notes, covered)`, a cast part's notes on
    its drawing (none for any other part): what is machined, by how much it is cast proud, and that the rest stays as
    cast; and its pattern's contraction. They cover no feature."""
    from aicad.process import process_of

    if node.local_body is None or process_of(node.part, profile).value != "cast":
        return [], set()
    shrink = float(profile.settings("cast").shrinkage)
    return [f"{'; '.join(said_steps(node, profile, _allowance(profile)))}; holes drilled from solid; all other surfaces "
            "as cast",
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
    from aicad.kernel.export import _write, step_bytes
    from aicad.process import process_of, pull_direction_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    files, gaps = [], []
    allowance = _allowance(profile)
    shrink = float(profile.settings("cast").shrinkage)
    lines = ["# Castings", "",
             "Each cast part as the foundry pours it: the part as machined, each machined face grown by its "
             f"allowance (`[cast] allowance`, {allowance:g}mm, unless its step gives one) and each drilled hole "
             "filled, in the part's own axes (`castings/<id>-<part>-as-cast.step`); and its pattern, the casting scaled up about the part's "
             f"origin by the `[cast] shrinkage` ({shrink * 100:g}%, the pattern maker's contraction rule) "
             "(`castings/<id>-<part>-pattern.step`).", ""]
    for row in rows:
        path = members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != "cast":
            continue
        shape, grown, filled, skipped = as_cast(node, profile)
        stem = f"{Path(row.file).stem}-as-cast"
        data = step_bytes([(shape, f"{row.id} {row.designation} as cast")], stem)
        file = out / DIR / f"{stem}.step"
        _write(file, data)
        files.append(file)
        pattern_stem = f"{Path(row.file).stem}-pattern"
        data = step_bytes([(pattern_of(shape, shrink), f"{row.id} {row.designation} pattern")], pattern_stem)
        file = out / DIR / f"{pattern_stem}.step"
        _write(file, data)
        files.append(file)
        pull = pull_direction_of(node.part, profile).value
        lines += [f"## {row.id} {row.designation}", "",
                  f"- material: {row.material}; pull direction {tuple(round(c, 3) + 0.0 for c in pull)} in its own axes",
                  *(f"- {line}" for line in said_steps(node, profile, allowance)),
                  f"- drilled: {filled} bore{'s' if filled != 1 else ''} cast solid",
                  f"- as cast: `{DIR}/{stem}.step`",
                  f"- pattern: `{DIR}/{pattern_stem}.step`, {1 + shrink:g} x the casting", ""]
        if skipped:
            gaps.append(FabGap(path, f"{row.id} as cast: faces OpenCascade could not grow, and holes it could not "
                                     f"fill, are drawn as finished: {', '.join(skipped)}",
                               "grow or fill them by hand on the pattern drawing"))
    return files, "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `castings.md`, None: none written; whether the pack's README lists it; gaps)`."""
    made = [r for r in bom.rows if r.kind == "made"]
    files, text, gaps = write_castings(root, made, bom.members, out, profile)
    return (text if files else None), bool(files), gaps

