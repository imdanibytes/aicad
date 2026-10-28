"""The fab pack's sheet goods (the shed's deck, cladding and roof sheathing): for every assembly with board parts
(`process = "board"`, `aicad.kits.framing.sheet`), `boards.md` and a layout per sheet in `boards/`.

- **The cut list**: each board with its BOM id, its product (the timber card's plywood or OSB, else its material),
  its thickness, its cut size (its length along its grain first), whether the cut list may turn it, its cut-outs
  (a raked or shaped outline, openings) and its mass.
- **The sheets to buy**: each product's pieces nested on the sheets sold (`board_rules.nest`: a guillotine first fit
  decreasing layout with the saw's kerf, `[board] kerf`), each sheet the smallest size sold that holds its pieces,
  with its pieces, the area used and its offcut (its largest free rectangle, and its yield).
- **The layouts**: `boards/<product>-<n>.svg`, each sheet at 1:1 in mm, its pieces drawn and labelled by BOM id and
  size (a piece cut turned says so), its offcut hatched.

The sheets' nails are in `timber.md`'s nail schedule (`framing.nail`). Not given: a sheet's edge sealing, tongue and
groove, a breather membrane or roofing felt: `boards.md` says so."""
import re
from pathlib import Path

from aicad import board_rules as rules

INDEX = "boards.md"
DIR = "boards"
# the pack's README rows for what `pack` writes
README = (("boards.md", "the sheet goods' cut list (product, thickness, cut size, cut-outs) and the sheets to buy, "
                        "nested with a saw kerf, each sheet's offcut and yield"),
          ("boards/", "each sheet's cutting layout, SVG at 1:1 in mm: its pieces by BOM id and size, its offcut "
                      "hatched"))


def _walk(node):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def board_nodes(root, profile) -> list:
    """The built nodes of `root`'s board parts (`process = "board"`, with a body), in tree order."""
    from aicad.process import process_of

    return [n for n in _walk(root) if n.local_body is not None and n.part.kind != "tool"
            and process_of(n.part, profile).value == "board"]


def _short(root, p) -> str:
    rp = root.part.path
    return p.path[len(rp) + 1:] if p.path.startswith(rp + ".") else p.path


def slug(text: str) -> str:
    """`18mm OSB/3` as `18mm-osb-3`: a file name's stem."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "sheet"


def _xml(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def layout_svg(sheet, title: str) -> str:
    """A plain SVG of one nested sheet (1 unit = 1mm, the sheet's length along x, y down from its top edge): its
    outline, each piece outlined and labelled (its key's id and its cut size; "turned" when cut across), its offcut
    (the free rectangles) hatched."""
    L, W = sheet.size
    m = 40.0
    width, height = L + 2 * m, W + 2 * m + 40
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {height:.1f}" width="{width / 10:.1f}mm" '
           f'height="{height / 10:.1f}mm">',
           '<defs><pattern id="hatch" width="40" height="40" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
           '<line x1="0" y1="0" x2="0" y2="40" stroke="#b0b0b0" stroke-width="4"/></pattern></defs>',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="{m:.1f}" y="45" font-family="sans-serif" font-size="36">{_xml(title)}</text>',
           f'<rect x="{m:.1f}" y="{m + 40:.1f}" width="{L:.1f}" height="{W:.1f}" fill="url(#hatch)" stroke="black" '
           f'stroke-width="3"/>']

    def at(x, y, dy):  # the layout's y up from the sheet's bottom edge, drawn down from its top
        return m + x, m + 40 + W - y - dy

    for p in sheet.placed:
        x, y = at(p.x, p.y, p.dy)
        key = p.piece.key
        label = key[0] if isinstance(key, tuple) else str(key)
        size = f"{p.piece.length:.0f} x {p.piece.width:.0f}" + (" turned" if p.turned else "")
        fs = max(12.0, min(60.0, p.dx / 12, p.dy / 3))
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{p.dx:.1f}" height="{p.dy:.1f}" fill="#f3e2bf" '
                   f'stroke="black" stroke-width="2"/>')
        cx, cy = x + p.dx / 2, y + p.dy / 2
        out.append(f'<text x="{cx:.1f}" y="{cy - fs * 0.2:.1f}" font-family="sans-serif" font-size="{fs:.1f}" '
                   f'text-anchor="middle">{_xml(label)}</text>')
        out.append(f'<text x="{cx:.1f}" y="{cy + fs:.1f}" font-family="sans-serif" font-size="{fs * 0.7:.1f}" '
                   f'text-anchor="middle">{_xml(size)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_boards(root, bom, out: Path | None, profile) -> tuple[str, list, list]:
    """`(boards.md text, files written, gaps)`: "" when `root` has no board part. With `out`, each sheet's layout is
    written to `out/boards/`."""
    from aicad.fab.gaps import Gap
    from aicad.kernel.board_lints import _density, describe, kerf_of, sheets_for, size_text
    from aicad.kernel.export import _write

    nodes = board_nodes(root, profile)
    if not nodes:
        return "", [], []
    kerf = kerf_of(profile)
    lines = [f"# Sheet goods of {root.part.path}", "",
             "The sheet goods' cut list and the sheets to buy, read from the checked model (`process = \"board\"`: "
             "`aicad.kits.framing.sheet`, the `timber` card's plywood and OSB). Sizes in mm, each piece's length "
             "along its grain first.", "",
             "## Cut list", "",
             "| id | board | product | cut (mm) | turns | cut-outs | area (m²) | mass (kg) |",
             "|---|---|---|---|---|---|---|---|"]
    groups: dict = {}  # (product, sheets sold) -> [Piece]
    for n in nodes:
        p = n.part
        d = describe(p, n.local_body.shape, profile, _density(p, profile))
        r = bom.row_of.get(p.path) if bom is not None else None
        rid = r.id if r else ""
        mass = f"{d['mass'] / 1000:.2f}" if d["mass"] is not None else ""
        lines.append(f"| {rid} | `{_short(root, p)}` | {d['product']} | {size_text(d)} | "
                     f"{'yes' if d['turns'] else 'no: grain along the sheet'} | {d['cutouts'] or '-'} | "
                     f"{d['area']:.2f} | {mass} |")
        key = (d["product"], sheets_for(p, profile))
        groups.setdefault(key, []).append(rules.Piece((rid or p.name, _short(root, p)), d["length"], d["width"],
                                                      d["turns"]))
    lines += ["", "## Sheets to buy", "",
              f"Each product's pieces nested on the sheets sold ({rules.NEST.title}: largest first, each in the first "
              f"free rectangle it fits, the rest split by one guillotine cut, a {kerf:g}mm kerf between pieces), each "
              f"sheet the smallest size sold that holds its layout (`{DIR}/<product>-<n>.svg`).", "",
              "| product | sheet | size (mm) | pieces | used (m²) | offcut (m²) | yield | largest offcut (mm) | layout |",
              "|---|---|---|---|---|---|---|---|---|"]
    files, gaps, totals = [], [], []
    for (product, sizes), pieces in groups.items():
        sheets, unplaced = rules.nest(pieces, sizes, kerf)
        for p in unplaced:
            sold = ", ".join(f"{a:g} x {b:g}" for a, b in sizes)
            gaps.append(Gap(p.key[1], f"{p.key[0]} {p.key[1]}: {p.length:.0f} x {p.width:.0f}mm is bigger than every "
                                      f"{product} sheet sold ({sold}mm)",
                            "split it into pieces that meet over a member, or give the larger sheet in [board] "
                            "sheets"))
        for i, sheet in enumerate(sheets, 1):
            name = f"{DIR}/{slug(product)}-{i}.svg"
            if out is not None:
                file = out / name
                _write(file, layout_svg(sheet, f"{product}, sheet {i} of {len(sheets)}: "
                                               f"{sheet.size[0]:g} x {sheet.size[1]:g}mm").encode())
                files.append(file)
            ox, oy = sheet.largest_offcut
            ids = ", ".join(f"{p.piece.key[0]}{' (turned)' if p.turned else ''}" for p in sheet.placed)
            lines.append(f"| {product} | {i} | {sheet.size[0]:g} x {sheet.size[1]:g} | {ids} | {sheet.used / 1e6:.2f} | "
                         f"{sheet.offcut / 1e6:.2f} | {100 * sheet.yield_:.0f}% | {ox:.0f} x {oy:.0f} | `{name}` |")
        bought = sum(s.size[0] * s.size[1] for s in sheets)
        totals.append((product, len(sheets), bought, sum(s.used for s in sheets)))
    lines += ["", "| product | sheets | bought (m²) | cut (m²) | yield |", "|---|---|---|---|---|"]
    for product, count, bought, used in totals:
        share = f"{100 * used / bought:.0f}%" if bought else "-"
        lines.append(f"| {product} | {count} | {bought / 1e6:.2f} | {used / 1e6:.2f} | {share} |")
    lines += ["", "The sheets' nails are in `timber.md`'s nail schedule (each `framing.nail` of a sheet: a row along "
                  "each member it lies on, at most 150mm apart on a sheet's edge and 300mm on an intermediate "
                  f"support, {rules.EC5_SHEATHING.title.split(',')[0]}).", "",
              "Not given: the sheets' edge sealing, tongue and groove, a breather membrane, roofing felt, fascias and "
              "trims.", ""]
    return "\n".join(lines), files, gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.fab_module`): `(the text of
    `boards.md`, None: none written; whether the pack's README lists it; gaps)`."""
    text, _, gaps = write_boards(root, bom, out, profile)
    return (text or None), bool(text), gaps
