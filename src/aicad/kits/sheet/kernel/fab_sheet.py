"""The flat patterns of sheet-metal parts (spec 2026-10-27 §3, §5): each `sheet` part's flat (`aicad.kits.sheet.kernel.unfold`)
as the shop is sent it.

- `<stem>.dxf`: the flat at 1:1 in mm, as ASCII DXF R12 (the drawing writer's, `aicad.drawing.dxf`): the cut outline
  and holes on `VISIBLE`, each bend's centre line on `CENTER` with its note ("UP 90° R1 K0.325", a bend's direction
  seen from the drawn side) on `TEXT`, each louvre's outline and lance line on `THIN` (a forming tool's hit, not
  cut by the laser).
- `<stem>.svg`: the same for people, its bends dashed and their notes beside them.
- a section of `sheet.md` (the fab pack) or `flat.md` (`aicad export --format flat`): thickness, material, K, the
  flat's size and area, the bend table and the louvres.

`aicad export FILE --format flat` writes them for every sheet part (or `--part`'s subtree) under `<out>/flat/`; the
fab pack writes them under `sheet/`, named by BOM id."""
import math
from pathlib import Path

from aicad.drawing.model import Arc, Poly, Seg, Text, View2D
from aicad.errors import AicadError
from aicad.core.graph import walk as _nodes
from aicad.core.wording import xml_escape as _xml

DIR = "sheet"
# the pack's README rows for what `pack` writes
README = (("sheet/", "each sheet-metal part's flat pattern, named like its file: DXF at 1:1 in mm (VISIBLE the cut, "
                     "CENTER the bend lines, TEXT their notes, THIN the louvres to form) and SVG"),
          ("sheet.md", "each flat's thickness, size and area, its bend table (order, direction, angle, radius, K, "
                       "developed length, punch, force) and its forms, and the flats nested on stock sheets "
                       "(sheet/nest-*.dxf)"))
INDEX = "sheet.md"
FLAT_DIR = "flat"


def bend_note(bend) -> str:
    """A bend's note: `UP 90° R1 K0.325`."""
    return f"{'UP' if bend.up else 'DOWN'} {bend.angle:.4g}° R{bend.radius:.3g} K{bend.k:.3g}"


def flat_view(flat, name: str = "flat") -> View2D:
    """`flat` as one drawing view (model mm): the outline, bend lines and notes, louvres."""
    prims = [p for p in flat.edges]
    for bend in flat.bends:
        a, b = bend.line
        prims.append(Seg(a, b, "centre"))
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if angle > 90 or angle <= -90:
            angle -= 180 if angle > 0 else -180
        prims.append(Text(mid, bend_note(bend), 2.5, "middle", round(angle, 6)))
    for form in flat.forms:
        prims.append(Poly(tuple(form.outline), "thin"))
        if form.lance is not None:
            prims.append(Seg(form.lance[0], form.lance[1], "thin"))
    return View2D.of(name, prims, label=f"flat pattern, {flat.thickness:g}mm")


def flat_dxf(flat, name: str = "flat") -> str:
    from aicad.drawing.dxf import write_dxf

    return write_dxf({name: flat_view(flat, name)})


def flat_svg(flat, title: str) -> str:
    """A plain SVG of `flat` (1 unit = 1mm, y up as drawn): the cut black, bends dashed blue with their notes, louvres
    grey."""
    margin = 10.0
    w, h = flat.size
    width, height = w + 2 * margin, h + 2 * margin + 8

    def pt(p):
        return f"{p[0] + margin:.4f},{h - p[1] + margin + 8:.4f}"

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.3f} {height:.3f}" '
           f'width="{width:.3f}mm" height="{height:.3f}mm">',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="{margin:.1f}" y="6" font-family="sans-serif" font-size="4">{_xml(title)}</text>']
    for e in flat.edges:
        out.append(_path(e, pt, 'stroke="black" stroke-width="0.3" fill="none"'))
    for bend in flat.bends:
        a, b = bend.line
        out.append(f'<line x1="{pt(a).split(",")[0]}" y1="{pt(a).split(",")[1]}" x2="{pt(b).split(",")[0]}" '
                   f'y2="{pt(b).split(",")[1]}" stroke="#2060c0" stroke-width="0.25" stroke-dasharray="3 1.5"/>')
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        x, y = (float(c) for c in pt(mid).split(","))
        angle = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if angle > 90 or angle <= -90:
            angle -= 180 if angle > 0 else -180
        out.append(f'<text x="{x:.3f}" y="{y - 1:.3f}" font-family="sans-serif" font-size="2.5" fill="#2060c0" '
                   f'text-anchor="middle" transform="rotate({angle:.3f} {x:.3f} {y:.3f})">{_xml(bend_note(bend))}</text>')
    for form in flat.forms:
        out.append(_path(Poly(tuple(form.outline)), pt, 'stroke="#808080" stroke-width="0.2" fill="#e8e8e8"'))
        if form.lance is not None:
            out.append(_path(Seg(*form.lance), pt, 'stroke="#404040" stroke-width="0.3"'))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _path(p, pt, style: str) -> str:
    if isinstance(p, Seg):
        return f'<path d="M{pt(p.a)} L{pt(p.b)}" {style}/>'
    if isinstance(p, Poly):
        return f'<path d="M{" L".join(pt(q) for q in p.points)}" {style}/>'
    if isinstance(p, Arc):
        if p.full:
            c = pt(p.c).split(",")
            return f'<circle cx="{c[0]}" cy="{c[1]}" r="{p.r:.4f}" {style}/>'
        a, b = p.point(p.a0), p.point(p.a1)
        large = 1 if (p.a1 - p.a0) % 360 > 180 else 0
        return f'<path d="M{pt(a)} A{p.r:.4f},{p.r:.4f} 0 {large} 0 {pt(b)}" {style}/>'
    raise TypeError(p)  # builtin-ok: the kernel's own misuse


def section(flat, title: str, material: str | None, files: list[str], plan=None) -> list[str]:
    """`flat`'s lines in `sheet.md` / `flat.md`: what it is, its bends (in the order `plan` found, with the punch and
    force each takes, when it found one) and its forms."""
    w, h = flat.size
    lines = [f"## {title}", "",
             f"- {flat.thickness:g}mm {material or 'sheet'}; flat {w:.2f} x {h:.2f}mm, {flat.area / 100:.1f}cm² "
             f"cut; files: {', '.join(f'`{f}`' for f in files)}",
             "- the flat is drawn from the side its largest face is on (up: a bend toward you)", ""]
    if flat.bends:
        steps = {id(st.bend): (n, st) for n, st in enumerate(plan.steps, 1)} if plan and plan.steps else {}
        lines += ["| # | order | direction | angle | inside radius | K | developed | bend length | punch | force | "
                  "flange |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, b in enumerate(_ordered(flat.bends), 1):
            n, st = steps.get(id(b), (None, None))
            punch = "-" if st is None else st.punch + (", turned" if st.turned else "")
            force = "-" if st is None or st.punch == "hem" else f"{st.force / 1000:.1f}kN"
            lines.append(f"| {i} | {n or '-'} | {'up' if b.up else 'down'} | {b.angle:.4g}° | {b.radius:.3g}mm | "
                         f"{b.k:.3f} | {b.developed:.3f}mm | {b.length:.1f}mm | {punch} | {force} | "
                         f"{b.flange if b.flange is not None else '-'} |")
        lines.append("")
        if plan is not None and plan.steps is None and plan.readable:
            lines += [f"**No bend order makes every bend with the shop's punches: {plan.reason} "
                      f"(sheet-bend-order).**", ""]
    else:
        lines += ["No bends: a flat part.", ""]
    if flat.forms:
        lines += [f"Forms: {len(flat.forms)}, formed after cutting (THIN layer: each outline, a louvre's lance line):",
                  ""]
        by: dict = {}
        for form in flat.forms:
            by.setdefault(str(form.feature), []).append(form)
        for name, forms in by.items():
            lines.append(f"- {name}: {len(forms)} x {_form_text(forms[0], flat.thickness)}")
        lines.append("")
    if flat.overlap:
        lines += [f"**The flat overlaps itself by {flat.overlap:.3g}mm²: it cannot be cut from one sheet as drawn "
                  f"(sheet-unfold).**", ""]
    return lines


def _form_text(form, t: float) -> str:
    """What one form of a kind is, for `sheet.md`."""
    f = form.feature
    if form.kind == "louvre":
        return f"louvre {f.length:g} x {f.width:g}mm, {f.height:g}mm high"
    if form.kind == "emboss":
        what = f"Ø{f.d:g}mm" if f.d is not None else f"{f.size[0]:g} x {f.size[1]:g}mm"
        return f"emboss {what} at the base, {abs(f.height):g}mm {'out' if f.height > 0 else 'in'}, walls {f.angle:g}deg"
    from aicad.kits.sheet.kernel.sheet_features import collar_sizes

    _, _, d0 = collar_sizes(f, t)
    return f"extruded hole Ø{f.d:g}mm inside, {f.height:g}mm high, pre-pierced Ø{d0:.2f}mm (cut on VISIBLE)"


def _ordered(bends) -> list:
    """The bends as the table lists them: by where their line lies on the flat, left to right, then bottom to top."""
    return sorted(bends, key=lambda b: (round(min(p[0] for p in b.line), 3), round(min(p[1] for p in b.line), 3)))


def sheet_nodes(node, profile):
    """Every node under `node` (itself included) whose part is a sheet part with a body."""
    from aicad.process import process_of

    stack = [node]
    while stack:
        n = stack.pop(0)
        if n.local_body is not None and n.part.kind != "tool" and process_of(n.part, profile).value == "sheet":
            yield n
        stack.extend(n.children.values())


def write_sheets(root, rows, members, out: Path, profile) -> tuple[list, str, list]:
    """`(files, sheet.md's text, gaps)` for each made row whose part is sheet metal: its flat's DXF and SVG in
    `out/sheet/` and its section of `sheet.md`. `rows` are the BOM's made rows, `members` each row's part paths."""
    from aicad.fab.gaps import FabGap
    from aicad.kernel.export import write_file
    from aicad.kits.sheet.kernel.sheet_lints import flat_of, plan_of
    from aicad.kits.sheet.kernel.unfold import NotASheet
    from aicad.process import material_of, process_of

    by_path, nestable = {}, []
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    files, gaps = [], []
    lines = ["# Sheet metal", "",
             "Each sheet part's flat pattern, as the laser or the punch cuts it before the press brake bends it "
             "(`sheet/<id>-<part>.dxf`, 1:1 in mm: VISIBLE the cut, CENTER the bend lines, TEXT their notes, THIN "
             "the louvres to form; `.svg` to look at). Bend allowances from each bend's K-factor ([sheet] k_factor, "
             "else DIN 6935 by r/t).", ""]
    for row in rows:
        path = members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != "sheet":
            continue
        flat = flat_of(node, profile)
        if isinstance(flat, NotASheet):
            gaps.append(FabGap(path, f"{row.id} flat pattern: {flat.message}", "model the part as one sheet (aicad "
                                                                             "help lints: sheet-unfold)"))
            continue
        stem = Path(row.file).stem
        for suffix, text in (("dxf", flat_dxf(flat, stem)), ("svg", flat_svg(flat, f"{row.id} {row.designation}"))):
            file = out / DIR / f"{stem}.{suffix}"
            write_file(file, text.encode())
            files.append(file)
        material = material_of(node.part, profile).value
        lines += section(flat, f"{row.id} {row.designation}", material,
                         [f"{DIR}/{stem}.dxf", f"{DIR}/{stem}.svg"], plan_of(node, profile))
        nestable.append((row, material, flat))
        if flat.overlap:
            gaps.append(FabGap(path, f"{row.id} flat pattern overlaps itself ({flat.overlap:.3g}mm²)",
                            "inset the flange that lies on another (ends=), or make it a separate part"))
    if nestable:
        more, text, short = nested(nestable, out, profile)
        files += more
        lines += text
        gaps += short
    return files, "\n".join(lines) + "\n", gaps


def nested(rows, out: Path, profile) -> tuple[list, list, list]:
    """`(files, sheet.md's ## Nesting lines, gaps)`: each `(row, material, flat)`'s flat, as many as the row's
    quantity, nested on stock sheets of its material and thickness (`aicad.kits.sheet.kernel.nest`): `sheet/nest-<material>-<t>-
    <n>.dxf` for each sheet used."""
    from aicad.drawing.dxf import write_dxf
    from aicad.fab.gaps import FabGap
    from aicad.kernel.export import write_file
    from aicad.kits.sheet.kernel.nest import NestItem, nest, nest_view

    size = tuple(sorted((float(q.value) for q in profile.settings("sheet").sheet_size), reverse=True))
    gap = float(profile.settings("sheet").nest_gap.value)
    groups: dict = {}
    for row, material, flat in rows:
        key = (material or "sheet", round(flat.thickness, 4))
        for k in range(max(1, int(round(row.qty)))):
            groups.setdefault(key, []).append(NestItem(row.id if row.qty <= 1 else f"{row.id}-{k + 1}", flat.polygon,
                                                   [e for e in flat.edges]))
    files, gaps = [], []
    lines = ["## Nesting", "",
             f"Each material and thickness's flats on {size[0]:g} x {size[1]:g}mm stock sheets ([sheet] sheet_size), "
             f"{gap:g}mm apart and from the edge ([sheet] nest_gap): true shapes, turned in quarter turns, placed "
             f"bottom-left, the largest first (`sheet/nest-<material>-<t>-<n>.dxf`: VISIBLE the cut, THIN the sheet, "
             f"TEXT each part's id).", "",
             "| material | thickness | parts | sheets | utilisation | files |", "|---|---|---|---|---|---|"]
    for (material, t), items in sorted(groups.items()):
        got = nest(items, size, gap)
        names = []
        for n, sheet in enumerate(got.sheets, 1):
            name = f"nest-{material}-{t:g}-{n}"
            file = out / DIR / f"{name}.dxf"
            write_file(file, write_dxf({name: nest_view(sheet, name)}).encode())
            files.append(file)
            names.append(f"`{DIR}/{name}.dxf`")
        use = ", ".join(f"{s.utilisation * 100:.0f}%" for s in got.sheets) or "-"
        lines.append(f"| {material} | {t:g}mm | {len(items)} | {len(got.sheets)} | {use} | "
                     f"{', '.join(names) or '-'} |")
        for item in got.unplaced:
            gaps.append(FabGap(item.id, f"{item.id} flat does not fit a {size[0]:g} x {size[1]:g}mm sheet with "
                                     f"{gap:g}mm round it", "split the part, or set a larger [sheet] sheet_size"))
    lines.append("")
    return files, lines, gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `sheet.md`, None: none written; whether the pack's README lists it (a flat written); gaps)`."""
    made = [r for r in bom.rows if r.kind == "made"]
    files, text, gaps = write_sheets(root, made, bom.members, out, profile)
    return (text if files or gaps else None), bool(files), gaps


def export_flat(result, part=None, out_dir=None, profile=None, each: bool = False) -> dict:
    """`aicad export FILE --format flat` (the sheet process's `exports`, `aicad.process.Process.exports`): each sheet
    part's flat under `<out>/flat/` (`<part>.dxf`, `.svg`) and `flat.md`; the reply is export's, `{"format": "flat",
    "files": [...]}`. `each` is refused: it writes one flat per sheet part already."""
    from aicad.kernel.export import write_file, blocked, out_root
    from aicad.kits.sheet.kernel.sheet_lints import flat_of, plan_of
    from aicad.kits.sheet.kernel.unfold import NotASheet
    from aicad.process import material_of

    if each:
        raise AicadError("--format flat writes one flat per sheet part already: drop --each", code="bad-export-args")
    blocked(result)
    profile = profile if profile is not None else result.profile
    node = result.built
    if part is not None:
        node = _find(node, part)
    nodes = list(sheet_nodes(node, profile))
    if not nodes:
        raise AicadError(f"{node.part.path} holds no sheet part (process = \"sheet\"): no flat pattern to write",
                         code="bad-export-args")
    folder = out_root(result, out_dir) / FLAT_DIR
    files, lines, seen = [], ["# Flat patterns", ""], set()
    for n in nodes:
        stem = n.part.path
        if stem in seen:
            continue
        seen.add(stem)
        flat = flat_of(n, profile)
        if isinstance(flat, NotASheet):
            lines += [f"## {stem}", "", f"Does not unfold: {flat.message}", ""]
            continue
        names = []
        for suffix, text in (("dxf", flat_dxf(flat, stem)), ("svg", flat_svg(flat, stem))):
            data = text.encode()
            write_file(folder / f"{stem}.{suffix}", data)
            files.append({"path": str(folder / f"{stem}.{suffix}"), "bytes": len(data), "format": "flat",
                          "part": stem})
            names.append(f"{stem}.{suffix}")
        lines += section(flat, stem, material_of(n.part, profile).value, names, plan_of(n, profile))
    data = ("\n".join(lines) + "\n").encode()
    write_file(folder / "flat.md", data)
    files.append({"path": str(folder / "flat.md"), "bytes": len(data), "format": "flat", "part": node.part.path})
    return {"format": "flat", "files": files}


def _find(node, path: str):
    root = node.part.path
    want = path if path == root or path.startswith(root + ".") else f"{root}.{path}"
    for n in _nodes(node):
        if n.part.path == want:
            return n
    raise AicadError(f"no part {path} under {root}", code="bad-export-args")

