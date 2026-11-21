"""The fab pack's woodwork (the table): for every `wood` part (`process = "wood"`), `wood.md`, `wood/cutlist.csv` and
`wood/boards.svg`.

- **The cut list**: each BOM row of wood parts, its count, its species and how it is sawn (a glue-up's board by
  board when they differ), its finished thickness x width x length (the length along its grain), the boards it is
  glued up from, the rough stock it is dressed from (the thinnest hardwood quarter that dresses to it,
  `aicad.kits.wood.wood_rules.QUARTERS`), its rough width and length with the allowances, and its board feet.
- **The boards to buy**: every part's rough blank (each glued-up board its own, its grain along the board) laid out on
  the boards the yard sells (`[wood] stock`, else `wood_rules.STOCK_WIDTHS` by `STOCK_LENGTHS`) per species and
  quarter (`aicad.kits.wood.wood_layout.lay_out`: first fit decreasing guillotine packing with a saw kerf): each board, what is
  cut from it and where, its board feet and its yield; by species and quarter the boards, their board feet and the
  board feet to buy with `DEFECTS` for knots and checks; and each glue-up's boards, taken in sequence from one board
  where they fit (`matched`). `wood/boards.svg` draws each board's layout to scale, its blanks labelled.
- **Seasonal movement**: each part that moves more than 2mm across its width over the year, and the year it is
  read over (`[wood]`).

The sources of the figures, each with what was read of it, are named at the foot."""
import csv
import io
from pathlib import Path

from aicad.kits.wood import wood_layout
from aicad.kits.wood import wood_rules as rules
from aicad.fab.gaps import FabGap
from aicad.core.graph import walk as _walk
from aicad.core.wording import xml_escape as _xml

DIR = "wood"
INDEX = "wood.md"
README = (("wood/cutlist.csv", "the wood parts' cut list as a table: finished and rough sizes, stock, board feet"),
          ("wood/boards.svg", "the boards to buy, each drawn to scale with the rough blanks cut from it, labelled by "
                              "BOM id"),
          ("wood.md", "the woodwork: the cut list (finished and rough sizes, the stock each is dressed from, glue-ups), "
                      "the boards to buy (each board's layout and yield, the board feet with defects), and each wide "
                      "part's seasonal movement"))
MOVES_SHOWN = 2.0  # mm: a part moving more than this over the year (a wide board, not a leg) is listed
THICKER = 1.5  # a blank may be planed from the offcut of a board up to this many times its quarter (5/4 for 4/4)


def stock_sizes(profile, material, sp, quarter: str) -> tuple:
    """`(sizes, named)`: the boards sold in `quarter` for a part of `material` (species `sp`), as `(length, width)`
    pairs (mm), from `[wood] stock` (each entry of that quarter, its species unnamed or this one: the material's
    name or a material of the same species), else the defaults (`STOCK_WIDTHS` by `STOCK_LENGTHS`); `named` is False
    when `[wood] stock` is set but sells none of them (the defaults are used)."""
    from aicad.process import project_materials

    defaults = tuple((length, width) for width in rules.STOCK_WIDTHS for length in rules.STOCK_LENGTHS)
    stock = profile.settings("wood").stock if profile is not None else None
    if not stock:
        return defaults, True

    def same(name):
        if name is None or name == material:
            return True
        other = rules.species(name, project_materials(profile))
        return sp is not None and other is not None and other.title == sp.title

    sizes = tuple((float(length.value), float(width.value)) for q, width, length, name in stock
                  if q == quarter and same(name))
    return (sizes, True) if sizes else (defaults, False)


def _ranges(indices: list) -> str:
    """`[0, 1, 3]` (from 0) as `1-2, 4`."""
    out, run = [], []
    for i in indices:
        if run and i == run[-1] + 1:
            run.append(i)
        else:
            if run:
                out.append(run)
            run = [i]
    if run:
        out.append(run)
    return ", ".join(f"{r[0] + 1}" if len(r) == 1 else f"{r[0] + 1}-{r[-1] + 1}" for r in out)


def boards_svg(boards: list, title: str) -> str:
    """A plain SVG of the boards to buy (1 unit = 1mm), one under another, each `(n, text, Board)`: its outline, its
    name, size and stock above it, each blank outlined and labelled (its label and rough size), its offcut hatched."""
    m, gap, head = 40.0, 60.0, 50.0
    width = max((b.length for _, _, b in boards), default=1000.0) + 2 * m
    height = m + 50 + sum(head + b.width + gap for _, _, b in boards) + m
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {height:.1f}" width="{width / 10:.1f}mm" '
           f'height="{height / 10:.1f}mm">',
           '<defs><pattern id="hatch" width="30" height="30" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(45)">'
           '<line x1="0" y1="0" x2="0" y2="30" stroke="#c8c8c8" stroke-width="3"/></pattern></defs>',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="{m:.1f}" y="{m + 10:.1f}" font-family="sans-serif" font-size="40">{_xml(title)}</text>']
    y0 = m + 50
    for n, text, b in boards:
        out.append(f'<text x="{m:.1f}" y="{y0 + head - 14:.1f}" font-family="sans-serif" font-size="30">'
                   f'{_xml(f"board {n}: {text}, {b.length:g} x {b.width:g}mm, yield {100 * b.yield_:.0f}%")}</text>')
        top = y0 + head
        out.append(f'<rect x="{m:.1f}" y="{top:.1f}" width="{b.length:.1f}" height="{b.width:.1f}" fill="url(#hatch)" '
                   f'stroke="black" stroke-width="3"/>')
        for c in b.cuts:  # the layout's y across the board from its near edge, drawn down from the board's top
            bl = c.blank
            x, y = m + c.x, top + b.width - c.y - bl.width
            fs = max(10.0, min(40.0, bl.width / 3, bl.length / 8))
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bl.length:.1f}" height="{bl.width:.1f}" '
                       f'fill="#e8cfa0" stroke="black" stroke-width="2"/>')
            cx, cy = x + bl.length / 2, y + bl.width / 2
            out.append(f'<text x="{cx:.1f}" y="{cy - fs * 0.15:.1f}" font-family="sans-serif" font-size="{fs:.1f}" '
                       f'text-anchor="middle">{_xml(bl.label)}</text>')
            out.append(f'<text x="{cx:.1f}" y="{cy + fs * 0.85:.1f}" font-family="sans-serif" '
                       f'font-size="{fs * 0.7:.1f}" text-anchor="middle">{bl.length:.0f} x {bl.width:.0f}</text>')
        y0 = top + b.width + gap
    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_wood(root, bom, tmp: Path, profile) -> tuple[str, list]:
    """`(wood.md text, gaps)`: nothing when `root` has no wood part. Writes `wood/cutlist.csv` and `wood/boards.svg`
    under `tmp`."""
    from aicad.kits.wood.kernel.wood_lints import describe, size_text, what_text
    from aicad.process import process_of

    nodes = [n for n in _walk(root) if n.local_body is not None and n.part.kind != "tool"
             and process_of(n.part, profile).value == "wood"]
    if not nodes:
        return "", []
    root_path = root.part.path

    def short(p) -> str:
        return p.path[len(root_path) + 1:] if p.path.startswith(root_path + ".") else p.path

    groups: dict = {}  # BOM row id (or the part's path) -> [count, node, d]
    for n in nodes:
        r = bom.row_of.get(n.part.path)
        key = r.id if r is not None else n.part.path
        if key in groups:
            groups[key][0] += 1
        else:
            groups[key] = [1, n, describe(n.part, n.local_body.shape, profile)]
    season = rules.season(profile)
    lines = [f"# Woodwork of {root_path}", "",
             "The wood parts' cut list, read from the model: each part's finished size (thickness x width x length, "
             "the length along its grain), the rough stock it is dressed from and its board feet. Rough sizes add "
             f"{rules.LENGTH_ALLOWANCE:g}mm to the length and {rules.WIDTH_ALLOWANCE:g}mm to each board's width "
             f"({rules.ALLOWANCES.title}); joints are cut after dressing, and the tenons are in the lengths.", "",
             "## Cut list", "",
             "| id | part | qty | wood | finished T x W x L (mm) | grain | boards | stock | rough W x L (mm) | bd ft |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    out = io.StringIO()
    table = csv.writer(out)
    table.writerow(["id", "part", "qty", "wood", "sawn", "thickness_mm", "width_mm", "length_mm", "grain", "boards",
                    "stock", "rough_width_mm", "rough_length_mm", "board_feet_each"])
    blanks: dict = {}  # (wood, quarter, material, species) -> [Blank]
    names: dict = {}  # panel -> (its name, its part, its boards)
    gaps = []
    for key, (count, n, d) in groups.items():
        p = n.part
        rid = key if not str(key).startswith(root_path) else ""
        q = d["quarter"]
        stable = d["species"] is not None and d["species"].stable
        rough_w = d["width"] + d["boards"] * rules.WIDTH_ALLOWANCE
        rough_l = d["length"] + rules.LENGTH_ALLOWANCE
        stock = ("sheet" if stable else q[0] if q is not None else "none: laminate")
        feet = d["board_feet"]
        lines.append(f"| {rid} | `{short(p)}` | {count} | {what_text(d)} | {size_text(d).removesuffix('mm')} | "
                     f"{'xyz'[d['grain']]}{'' if d['declared'] else ' (longest)'} | {d['boards']} | {stock} | "
                     f"{rough_w:.0f} x {rough_l:.0f} | {'' if feet is None else f'{feet * count:.2f}'} |")
        table.writerow([rid, short(p), count, d["material"], rules.sawn_text(d["sawn"]), f"{d['thickness']:.2f}",
                        f"{d['width']:.2f}", f"{d['length']:.2f}", "xyz"[d["grain"]], d["boards"], stock,
                        f"{rough_w:.0f}", f"{rough_l:.0f}", "" if feet is None else f"{feet:.3f}"])
        if feet is not None:
            wood = d["species"].title if d["species"] is not None else str(d["material"])
            name = rid or p.name
            for inst in range(count):
                panel = (key, inst) if d["boards"] > 1 else None
                if panel is not None:
                    names[panel] = (f"{name}{'' if count == 1 else f' #{inst + 1}'}", short(p), d["boards"])
                for i, w in enumerate(d["board_widths"]):
                    label = name + ("" if count == 1 or panel is None else f"#{inst + 1}") + \
                        ("" if panel is None else f" {i + 1}/{d['boards']}")
                    blanks.setdefault((wood, q, d["material"], d["species"]), []).append(
                        wood_layout.Blank((rid, short(p)), label, rough_l, w + rules.WIDTH_ALLOWANCE, panel, i))
        if q is None and not stable:
            gaps.append(FabGap(short(p), f"{short(p)}: {d['thickness']:.4g}mm is thicker than {rules.QUARTERS[-1][0]} "
                                      f"dresses to", "laminate it from thinner boards, or name its stock"))
    laid = []  # (wood, quarter, Board), in the order bought: each species' thickest quarter first
    quarter_of: dict = {}  # blank -> its own quarter
    panels = []  # (Layout, the index of its first board in `laid`)
    planed = []  # (wood, quarter, labels) cut from a thicker board's offcuts
    for (wood, q, material, sp), group in sorted(blanks.items(), key=lambda kv: (kv[0][0], -kv[0][1][1])):
        quarter_of.update((b, q) for b in group)
        sizes, named = stock_sizes(profile, material, sp, q[0])
        if not named:
            gaps.append(FabGap("[wood] stock", f"[wood] stock sells no {q[0]} {wood}: its boards are laid out on the "
                                            f"default sizes", f"add {q[0]} {wood} boards to [wood] stock"))
        thicker = [b for w, bq, b in laid if w == wood and q[1] < bq[1] <= THICKER * q[1]]
        before = sum(len(b.cuts) for b in thicker)
        layout = wood_layout.lay_out(group, sizes, rules.KERF, offcuts=thicker)
        if sum(len(b.cuts) for b in thicker) > before:
            labels = sorted({c.blank.label for b in thicker for c in b.cuts if quarter_of[c.blank] == q})
            planed.append((wood, q[0], labels))
        panels.append((layout, len(laid)))
        laid += [(wood, q, b) for b in layout.boards]
        for blank in layout.unplaced:
            sold = ", ".join(f"{a:g} x {b:g}" for a, b in sizes)
            gaps.append(FabGap(blank.key[1], f"{blank.label} ({blank.key[1]}): its rough blank, {blank.length:.0f} x "
                                          f"{blank.width:.0f}mm, is longer or wider than every {q[0]} board sold "
                                          f"({sold}mm)", "glue it up from narrower boards (boards = n on the part), "
                                                         "or name a bigger board in [wood] stock"))
    board_rows, drawn, glue = [], [], []
    totals: dict = {}  # (wood, quarter name) -> [boards, bd ft in the cut list, bd ft of the boards, used, area]
    for n, (wood, q, b) in enumerate(laid, 1):
        bf = rules.board_feet(q[1], b.width, b.length)

        def at(c, q=q):
            own = quarter_of[c.blank]
            return f"{c.blank.label} at {c.x:.0f}, {c.y:.0f}" + ("" if own == q else f" ({own[0]}, planed)")

        where = "; ".join(at(c) for c in sorted(b.cuts, key=lambda c: (c.y, c.x)))
        board_rows.append(f"| {n} | {wood} | {q[0]} | {b.length:g} x {b.width:g} | {where} | {bf:.1f} | "
                          f"{100 * b.yield_:.0f}% |")
        drawn.append((n, f"{wood}, {q[0]}", b))
        t = totals.setdefault((wood, q[0]), [0, 0.0, 0.0, 0.0, 0.0])
        t[0] += 1
        t[1] += sum(rules.board_feet(quarter_of[c.blank][1], c.blank.width, c.blank.length) for c in b.cuts)
        t[2] += bf
        t[3] += b.used
        t[4] += b.area
    for layout, first in panels:
        for panel, where in layout.panels().items():
            label, part, count = names[panel]
            runs: dict = {}
            for i, b in enumerate(where):
                runs.setdefault(b, []).append(i)
            text = "; ".join(f"{_ranges(ix)} from board {first + 1 + b}" if b is not None else
                             f"{_ranges(ix)} unplaced" for b, ix in runs.items())
            glue.append(f"| {label} | `{part}` | {count} | {text} | "
                        f"{'yes' if layout.matched(panel) else 'no: from different boards'} |")
    sold = ("the boards [wood] stock names" if profile.settings("wood").stock else
            f"the boards sold, {', '.join(f'{w:g}' for w in rules.STOCK_WIDTHS)}mm wide by "
            f"{', '.join(f'{x / 1000:g}' for x in rules.STOCK_LENGTHS)}m ({rules.STOCK_SOLD.title}, typical; a "
            f"project names its own in [wood] stock)")
    lines += ["", "## Boards to buy", "",
              "Each part's rough blank (each glued-up board its own, its grain along the board's length) laid out on "
              f"{sold}, per species and thickness: largest first, each in the first free rectangle it fits, the rest "
              f"split by one rip or crosscut with a {rules.KERF:g}mm kerf between; each board the smallest sold that "
              f"holds its blanks. A blank's place is its corner, from the board's end and its edge (mm). Drawn to "
              f"scale in `{DIR}/boards.svg`.", ""]
    if board_rows:
        lines += ["| board | wood | stock | L x W (mm) | cut from it (at x, y) | bd ft | yield |",
                  "|---|---|---|---|---|---|---|", *board_rows, ""]
    lines += [f"The waste is the layout's offcuts plus {rules.DEFECTS:.0%} of the boards' board feet for knots, "
              f"checks and wane ({rules.DEFECT_ALLOWANCE.title}).", "",
              "| wood | stock | boards | bd ft in the cut list | bd ft in the boards | yield | to buy (bd ft) |",
              "|---|---|---|---|---|---|---|"]
    rows = [(wood, quarter, *t) for (wood, quarter), t in totals.items()]
    if len(rows) > 1:
        rows.append(("all", "", *[sum(r[i] for r in rows) for i in range(2, 7)]))
    for wood, quarter, count, feet, bought, used, area in rows:
        lines.append(f"| {wood} | {quarter} | {count} | {feet:.1f} | {bought:.1f} | {100 * used / area:.0f}% | "
                     f"{bought * (1 + rules.DEFECTS):.1f} |")
    for wood, quarter, labels in planed:
        lines += ["", f"The {quarter} {wood} ({', '.join(labels)}) is cut from a thicker board's offcuts and planed to "
                      f"its thickness (at most {THICKER:g} times as thick), as the table above shows."]
    if glue:
        lines += ["", "Glue-ups: each panel's boards, across it in order, taken in sequence from one board where they "
                      "fit, so the grain and colour run on across the panel (`matched`).", "",
                  "| panel | part | boards | from | matched |", "|---|---|---|---|---|", *glue]
    moving = [(short(n.part), d) for _, (_, n, d) in groups.items() if d["moves"] is not None
              and sum(d["moves"]) > MOVES_SHOWN]
    year = profile.settings("wood")
    lines += ["", "## Seasonal movement", "",
              f"Across the grain, over a year of {min(year.rh):g}% to {max(year.rh):g}% relative "
              f"humidity at {year.temperature:g}°C: {season.text()} ([wood] in project.toml; "
              f"{rules.WOOD_HANDBOOK_SHRINK.title.split(' (')[0]}, table 13-5). Fix these so they can move.", ""]
    if moving:
        lines += ["| part | width (mm) | shrinks (mm) | swells (mm) | total (mm) |", "|---|---|---|---|---|"]
        lines += [f"| `{name}` | {d['width']:.0f} | {d['moves'][0]:.2f} | {d['moves'][1]:.2f} | "
                  f"{sum(d['moves']):.2f} |" for name, d in moving]
    else:
        lines.append(f"No part moves more than {MOVES_SHOWN:g}mm.")
    lines += ["", "## Sources", ""]
    for src in (rules.WOOD_HANDBOOK_SHRINK, rules.WOOD_HANDBOOK_EMC, rules.NHLA, rules.ALLOWANCES, rules.STOCK_SOLD,
                rules.SAW_KERF, rules.DEFECT_ALLOWANCE, rules.GLUE_UP):
        lines.append(f"- {src.title}: {src.where}" + (f" ({src.note})" if src.note else ""))
    (tmp / DIR).mkdir(parents=True, exist_ok=True)
    (tmp / DIR / "cutlist.csv").write_text(out.getvalue())
    (tmp / DIR / "boards.svg").write_text(boards_svg(drawn, f"Boards to buy for {root_path}"))
    return "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `wood.md`, None: none written; whether the pack's README lists it; gaps)`."""
    text, gaps = write_wood(root, bom, out, profile)
    return (text or None), bool(text), gaps
