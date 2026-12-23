"""The fab pack's wire-EDM work: for every made row a wire cuts, as its process or in a later step
(`Part.machined(by="wire")`), a line of `wire.md`: its start holes; and for a part cut from
plate, `wire/<id>-<part>.dxf`, its profile at 1:1 in mm in the plate's plane (`fab_sheet.flat_dxf`), drawn as the part's own
edge: the shop offsets its path by half the kerf. A part that is no plate is cut from its STEP."""
from pathlib import Path

from aicad.core.graph import walk

DIR, INDEX = "wire", "wire.md"
README = (("wire/", "each plate a wire cuts, its profile at 1:1 in mm (DXF)"),
          ("wire.md", "the wire-EDM work: each part's step, start holes and file"))


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (`aicad.process.Process.pack`): `(wire.md's text, None: no such part; whether the pack's
    README lists it; gaps)`."""
    from aicad.kernel.export import _write
    from aicad.kernel.made import Made
    from aicad.kits.cut.kernel.wire_lints import read, said
    from aicad.kits.cut.wire_rules import corner
    from aicad.kits.sheet.kernel.fab_sheet import flat_dxf
    from aicad.kits.sheet.kernel.sheet_lints import flat_of
    from aicad.kits.sheet.kernel.unfold import NotASheet

    s = profile.settings("wire")
    by_path = {}
    for node in walk(root):
        by_path.setdefault(node.part.path, node)
    rows = []
    for row in (r for r in bom.rows if r.kind == "made"):
        node = by_path.get(bom.members[row.id][0])
        if node is None or node.local_body is None:
            continue
        made = Made(node, profile)
        for step in made.steps:
            if step.process != "wire":
                continue
            whole = step is made.steps[0]
            file = f"`{row.file}`"
            flat = flat_of(node, profile) if whole and len(made.steps) == 1 else None
            if flat is not None and not isinstance(flat, NotASheet) and not flat.bends:
                stem = Path(row.file).stem
                _write(out / DIR / f"{stem}.dxf", flat_dxf(flat, stem).encode())
                file = f"`{DIR}/{stem}.dxf`"
            rows.append(f"| {row.id} | {row.designation} | {len(bom.members[row.id])} | {row.material} | "
                        f"{'whole part' if whole else step.name} | {said(read(node, profile, None if whole else made.faces(step))[1], s)} | "
                        f"{file} |")
    if not rows:
        return None, False, []
    lines = ["# Wire EDM", "",
             f"Cut by a {float(s.wire.value):g}mm wire, kerf {2 * corner(s):.3g}mm, inside corners r {corner(s):.3g}mm ([wire] in "
             "project.toml). A profile is drawn as the part's own edge: the shop offsets its path by half the kerf, and "
             "drills each start hole inside the profile before it hardens the blank.", "",
             "| id | part | qty | material | step | work | file |", "|---|---|---|---|---|---|---|", *rows]
    return "\n".join(lines) + "\n", True, []
