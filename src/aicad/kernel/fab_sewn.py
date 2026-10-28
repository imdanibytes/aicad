"""The fab pack's sewn parts (`process = "sewn"`): for every made row whose part is a `sewn.panel`, `sewn.md` and
`sewn/<id>-<part>.svg`.

- `sewn/<stem>.svg`: the panel's cut pattern at 1:1 (the SVG's width and height in mm, its user unit a millimetre,
  so it prints full size): the cut line solid, each fold line dash-dot and each sewing line dashed
  (`aicad.kits.sewn.pattern`), its id, part, fabric and sizes written on it and a 100mm bar to check the print's
  scale.
- `sewn.md`: each row's fabric, quantity, finished and cut size and area, the length of roll it takes, its seams and
  hems (each end's sleeve or hem, the sides' hems) and how each is sewn; and the fabric to buy, by material and roll
  width (the pieces' lengths of roll, laid end to end: no nesting)."""
from pathlib import Path

DIR = "sewn"
INDEX = "sewn.md"
README = (("sewn/", "each sewn panel's cut pattern at 1:1 in mm (SVG: the cut line solid, fold lines dash-dot, sewing "
                    "lines dashed), to print full size or cut by"),
          ("sewn.md", "the sewn panels: each one's fabric, quantity, finished and cut size, roll length, seams and "
                      "hems, and the fabric to buy"))
STYLE = {"cut": 'stroke="#000" stroke-width="0.5"', "fold": 'stroke="#1f5fbf" stroke-width="0.35" '
                                                             'stroke-dasharray="6 2 1 2"',
         "sew": 'stroke="#c0392b" stroke-width="0.35" stroke-dasharray="3 2"'}


def _nodes(node):
    yield node
    for child in node.children.values():
        yield from _nodes(child)


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pattern_svg(part, d: dict, label: str) -> str:
    """The panel's cut pattern (`aicad.kits.sewn.pattern`) as an SVG at 1:1: its viewBox in mm, its size in mm."""
    from aicad.kits.sewn import pattern

    p = pattern(part)
    cl, cw = p["cut"]
    pad = 10.0
    w, h = cl + 2 * pad, cw + 2 * pad + 30  # the notes and the scale bar below the piece
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
           f'viewBox="{-pad:.2f} {-pad:.2f} {w:.2f} {h:.2f}">',
           f"<title>{_esc(label)}</title>", '<g fill="none">']
    for kind, lines in (("cut", p["cut_lines"]), ("fold", p["fold_lines"]), ("sew", p["sew_lines"])):
        for (u0, v0), (u1, v1) in lines:
            out.append(f'<line class="{kind}" x1="{u0:.3f}" y1="{v0:.3f}" x2="{u1:.3f}" y2="{v1:.3f}" '
                       f'{STYLE[kind]}/>')
    out.append("</g>")
    (fl, fw) = p["finished"]
    notes = [label, f"{d['material']} {d['t']:g}mm, cut 1; finished {fl:.1f} x {fw:.1f}mm, cut {cl:.1f} x {cw:.1f}mm",
             "solid: cut; dash-dot: fold; dashed: sew. The 100mm bar checks the print is full size."]
    for i, text in enumerate(notes):
        out.append(f'<text x="0" y="{cw + 8 + 6 * i:.2f}" font-family="sans-serif" font-size="4">{_esc(text)}</text>')
    y = cw + 8 + 6 * len(notes)
    out.append(f'<line class="scale" x1="0" y1="{y:.2f}" x2="100" y2="{y:.2f}" stroke="#000" stroke-width="0.5"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _sewing(d: dict) -> list:
    """How each end and side is sewn, a line each."""
    out = []
    for end, (kind, depth, name, ri) in zip(("one end", "the other end"), d["ends"]):
        if kind == "sleeve":
            out.append(f"{end}: a sleeve round `{name}` (inside Ø{2 * ri:.1f}mm, {depth:.0f}mm of cloth): fold the "
                       f"edge under at the fold line, wrap it round the tube, lay the fold on the sewing line and "
                       f"stitch through")
        else:
            out.append(f"{end}: a double-fold hem {d['hem']:g}mm deep: fold at each fold line, stitch along the "
                       f"sewing line")
    if d["hem"] > 0:
        out.append(f"sides: double-fold hems {d['hem']:g}mm deep, the same")
    return out


def write_sewn(root, bom, out: Path, profile) -> tuple[list, str, list]:
    """`(files, sewn.md's text, gaps)` for each made row whose part is a sewn panel: its pattern in `out/sewn/` and
    its row of `sewn.md`; nothing when there is none."""
    from aicad.fab.gaps import Gap
    from aicad.kernel.export import _write
    from aicad.kernel.sewn_lints import describe, ends_text
    from aicad.process import process_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    rows, files, gaps, buy, sewing = [], [], [], {}, []
    for row in (r for r in bom.rows if r.kind == "made"):
        path = bom.members[row.id][0]
        node = by_path.get(path)
        if node is None or process_of(node.part, profile).value != "sewn":
            continue
        d = describe(node.part, profile)
        if d is None:
            gaps.append(Gap(path, f"{row.id}: process \"sewn\" but not a sewn.panel, so it has no cut pattern",
                            "make it with sewn.panel(...) (aicad help lints: sewn-stock)"))
            continue
        stem = Path(row.file).stem
        file = out / DIR / f"{stem}.svg"
        _write(file, pattern_svg(node.part, d, f"{row.id} {row.designation}").encode())
        files.append(file)
        count = len(bom.members[row.id])
        (fl, fw), (cl, cw) = d["finished"], d["cut"]
        if d["roll_length"] is None:
            gaps.append(Gap(path, f"{row.id}: its cut piece ({cl:.0f} x {cw:.0f}mm) is wider than the "
                                  f"{d['roll']:.0f}mm roll", "narrow it or seam two panels (aicad help lints: "
                                                             "sewn-width)"))
        took = "too wide" if d["roll_length"] is None else f"{d['roll_length']:.0f}"
        rows.append(f"| {row.id} | {row.designation} | {count} | {d['material']} {d['t']:g}mm | {fl:.0f} x {fw:.0f} | "
                    f"{cl:.0f} x {cw:.0f} | {d['area'] / 1e6:.3f} | {took} | {ends_text(d)} | `{DIR}/{stem}.svg` |")
        sewing += [f"### {row.id} {row.designation}", "", *(f"- {line}" for line in _sewing(d)), ""]
        if d["roll_length"] is not None:
            key = (str(d["material"]), d["roll"])
            buy[key] = buy.get(key, 0.0) + d["roll_length"] * count
    if not rows and not gaps:
        return [], "", []
    lines = ["# Sewn parts", "",
             "Each panel cut from a roll of fabric and sewn. `sewn/<id>-<part>.svg` is its cut pattern at 1:1 in mm "
             "(print it full size: the 100mm bar checks the scale): the cut line solid (the seam allowances and hems "
             "inside it), the fold lines dash-dot and the sewing lines dashed. The roll length is what one piece "
             "takes, laid with its longer side along the roll unless the roll is wide enough to take it across.", "",
             "| id | part | qty | fabric | finished L x W (mm) | cut L x W (mm) | cut area (m²) | roll (mm) | seams "
             "and hems | file |",
             "|---|---|---|---|---|---|---|---|---|---|", *rows, "",
             "## Sewing", "", *sewing,
             "## Fabric to buy", "",
             "The pieces' lengths of roll laid end to end, by fabric and roll width ([sewn] roll_width): nest them on "
             "the roll, and add the shop's margin for squaring its cut end.", "",
             "| fabric | roll width (mm) | length (m) |", "|---|---|---|"]
    lines += [f"| {material} | {roll:.0f} | {length / 1000:.2f} |" for (material, roll), length in sorted(buy.items())]
    return files, "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.fab_module`): `(the text of
    `sewn.md`, None: none written; whether the pack's README lists it (a pattern written); gaps)`."""
    files, text, gaps = write_sewn(root, bom, out, profile)
    return (text or None), bool(files), gaps
