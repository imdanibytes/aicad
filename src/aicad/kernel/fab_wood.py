"""The fab pack's woodwork (the table): for every `wood` part (`process = "wood"`), `wood.md` and `wood/cutlist.csv`.

- **The cut list**: each BOM row of wood parts, its count, its species and how it is sawn, its finished thickness x
  width x length (the length along its grain), the boards it is glued up from, the rough stock it is dressed from
  (the thinnest hardwood quarter that dresses to it, `aicad.wood_rules.QUARTERS`), its rough width and length with
  the allowances, and its board feet.
- **The lumber to buy**: board feet by species and quarter, plus the waste factor (`WASTE`).
- **Seasonal movement**: each part that moves more than 2mm across its width over the year, and the year it is
  read over (`[wood]`).

The figures that are remembered, not read (the cloud environment blocked the sources), are named at the foot."""
import csv
import io
from pathlib import Path

from aicad import wood_rules as rules
from aicad.fab.gaps import Gap

DIR = "wood"
INDEX = "wood.md"
README = (("wood/cutlist.csv", "the wood parts' cut list as a table: finished and rough sizes, stock, board feet"),
          ("wood.md", "the woodwork: the cut list (finished and rough sizes, the stock each is dressed from, glue-ups), "
                      "the lumber to buy, and each wide part's seasonal movement"))
MOVES_SHOWN = 2.0  # mm: a part moving more than this over the year (a wide board, not a leg) is listed


def _walk(node):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def write_wood(root, bom, tmp: Path, profile) -> tuple[str, list]:
    """`(wood.md text, gaps)`: nothing when `root` has no wood part."""
    from aicad.kernel.wood_lints import describe, size_text, what_text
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
    buy: dict = {}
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
        table.writerow([rid, short(p), count, d["material"], d["sawn"], f"{d['thickness']:.2f}", f"{d['width']:.2f}",
                        f"{d['length']:.2f}", "xyz"[d["grain"]], d["boards"], stock, f"{rough_w:.0f}",
                        f"{rough_l:.0f}", "" if feet is None else f"{feet:.3f}"])
        if feet is not None:
            k = (d["species"].title if d["species"] is not None else str(d["material"]), q[0])
            buy[k] = buy.get(k, 0.0) + feet * count
        if q is None and not stable:
            gaps.append(Gap(short(p), f"{short(p)}: {d['thickness']:.4g}mm is thicker than {rules.QUARTERS[-1][0]} "
                                      f"dresses to", "laminate it from thinner boards, or name its stock"))
    lines += ["", "## Lumber to buy", "",
              f"Board feet by species and thickness, and with {rules.WASTE:.0%} for defects and offcuts "
              f"({rules.ALLOWANCES.title}).", "",
              "| wood | stock | bd ft in the cut list | to buy |", "|---|---|---|---|"]
    for (wood, quarter), feet in sorted(buy.items()):
        lines.append(f"| {wood} | {quarter} | {feet:.1f} | {feet * (1 + rules.WASTE):.1f} |")
    moving = [(short(n.part), d) for _, (_, n, d) in groups.items() if d["moves"] is not None
              and sum(d["moves"]) > MOVES_SHOWN]
    lines += ["", "## Seasonal movement", "",
              f"Across the grain, over a year of {min(profile.wood_rh):g}% to {max(profile.wood_rh):g}% relative "
              f"humidity at {profile.wood_temperature:g}°C: {season.text()} ([wood] in project.toml; "
              f"{rules.WOOD_HANDBOOK_SHRINK.title.split(' (')[0]}, table 4-5). Fix these so they can move.", ""]
    if moving:
        lines += ["| part | width (mm) | shrinks (mm) | swells (mm) | total (mm) |", "|---|---|---|---|---|"]
        lines += [f"| `{name}` | {d['width']:.0f} | {d['moves'][0]:.2f} | {d['moves'][1]:.2f} | "
                  f"{sum(d['moves']):.2f} |" for name, d in moving]
    else:
        lines.append(f"No part moves more than {MOVES_SHOWN:g}mm.")
    lines += ["", "## Sources", ""]
    for src in (rules.WOOD_HANDBOOK_SHRINK, rules.WOOD_HANDBOOK_EMC, rules.NHLA, rules.ALLOWANCES, rules.GLUE_UP):
        lines.append(f"- {src.title}: {src.where}" + (f" ({src.note})" if src.note else ""))
    (tmp / DIR).mkdir(parents=True, exist_ok=True)
    (tmp / DIR / "cutlist.csv").write_text(out.getvalue())
    return "\n".join(lines) + "\n", gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.fab_module`): `(the text of
    `wood.md`, None: none written; whether the pack's README lists it; gaps)`."""
    text, gaps = write_wood(root, bom, out, profile)
    return (text or None), bool(text), gaps
