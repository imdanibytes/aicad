"""The fab pack's profile-cut parts (`process = "cut"`): for every made row whose part is cut from plate, `cut.md` and
`cut/<id>-<part>.dxf`.

- `cut/<stem>.dxf`: the part's profile at 1:1 in mm, in its plate's plane (the top face's frame, laid at (0, 0)), as
  ASCII DXF R12 (the drawing writer's, `aicad.drawing.dxf`, through `fab_sheet.flat_dxf`): the outline and the holes
  on `VISIBLE`, the profile as drawn (the part's own edge: the shop offsets its path by half the kerf).
- `cut.md`: each row's plate (material, thickness), quantity, profile size, cut length and pierces, and the plate to
  buy by material and thickness (the profiles' area, with no nesting)."""
from pathlib import Path
from aicad.core.graph import walk as _nodes

DIR = "cut"
INDEX = "cut.md"
README = (("cut/", "each profile-cut part's outline and holes at 1:1 in mm, in its plate's plane (DXF, VISIBLE the "
                   "cut), for the laser, waterjet or plasma"),
          ("cut.md", "the profile-cut parts: each one's plate, quantity, size, cut length and pierces, and the plate "
                     "to buy"))


def write_cut(root, bom, out: Path, profile) -> tuple[list, str, list]:
    """`(files, cut.md's text, gaps)` for each made row whose part is profile cut: its DXF in `out/cut/` and its row
    of `cut.md`; nothing when there is none."""
    from aicad.fab.gaps import FabGap
    from aicad.processes.cut.kernel.cut_lints import describe, plate_of
    from aicad.kernel.export import _write
    from aicad.processes.sheet.kernel.fab_sheet import flat_dxf
    from aicad.processes.sheet.kernel.unfold import NotASheet
    from aicad.process import process_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    rows, files, gaps, buy = [], [], [], {}
    for row in (r for r in bom.rows if r.kind == "made"):
        path = bom.members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != "cut":
            continue
        flat = plate_of(node, profile)[0]
        if isinstance(flat, NotASheet) or flat.bends:
            gaps.append(FabGap(path, f"{row.id} profile: it does not lay flat as one plate", "make it a profile (aicad "
                                                                                          "help lints: cut-profile)"))
            continue
        d = describe(node, profile)
        stem = Path(row.file).stem
        file = out / DIR / f"{stem}.dxf"
        _write(file, flat_dxf(flat, stem).encode())
        files.append(file)
        count = len(bom.members[row.id])
        w, h = d["size"]
        rows.append(f"| {row.id} | {row.designation} | {count} | {d['t']:g}mm {d['material']} | {w:.1f} x {h:.1f} | "
                    f"{d['length']:.0f} | {d['pierces']} | `{DIR}/{stem}.dxf` |")
        key = (str(d["material"]), d["t"])
        buy[key] = buy.get(key, 0.0) + d["area"] * count
    if not rows and not gaps:
        return [], "", []
    method = profile.cut_method
    from aicad.processes.cut import cut_rules as rules

    lines = ["# Profile-cut parts", "",
             f"Each part cut as a 2D profile from plate ({method}, kerf {rules.kerf(profile):g}mm: [cut] in "
             f"project.toml). `cut/<id>-<part>.dxf` is its outline and holes at 1:1 in mm, in its plate's plane "
             f"(VISIBLE the cut), drawn as the part's own edge: the shop offsets its path by half the kerf. A pierce "
             f"is each outline and hole the cutter starts on.", "",
             "| id | part | qty | plate | profile W x H (mm) | cut length (mm) | pierces | file |",
             "|---|---|---|---|---|---|---|---|", *rows, "",
             "## Plate to buy", "",
             "The profiles' area by material and thickness, laid on no sheet: nest them, with the kerf and a margin "
             "between, on the shop's stock.", "",
             "| plate | area (cm²) |", "|---|---|"]
    lines += [f"| {t:g}mm {material} | {area / 100:.1f} |" for (material, t), area in sorted(buy.items())]
    return files, "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.fab_module`): `(the text of
    `cut.md`, None: none written; whether the pack's README lists it (a profile written); gaps)`."""
    files, text, gaps = write_cut(root, bom, out, profile)
    return (text or None), bool(files), gaps
