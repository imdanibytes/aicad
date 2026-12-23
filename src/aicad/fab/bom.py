"""The fab pack's bill of materials (F1 spec §1): `Row`, their ids and the three formats. Pure Python: the rows are
read from the build by `aicad.kernel.fab_bom`."""
import csv
import io
import json
from dataclasses import asdict, dataclass, replace

PREFIX = {"made": "P", "bought": "B", "fastener": "F", "stock": "C", "reference": "R"}
COLUMNS = ("id", "designation", "qty", "unit", "process", "material", "colour", "stock", "file", "used on", "source",
           "note", "comes with")


@dataclass(frozen=True)
class Row:
    """One BOM row. `kind` is "made", "bought", "fastener", "stock" (a length of stock) or "reference" (a part built around, not supplied); `qty` in `unit` ("each",
    "m", "ml"); `stock` a made part's blank in its shop frame, or a length of stock's uncut length; `file` a made part's
    file under the pack; `used_on` the instances or joints; `source` where the row comes from ("model", the spec's
    source, "declared", "derived: ...", "screw_fits"); `comes_with` the row a part or screw comes with ("B07 SFU1204");
    `frame` a made part's shop frame, `{"rotation": 3x3, "shift": 3}`; `colour` the part's `colour` as given
    (`aicad.colour`), empty where it has none: alike parts of two colours are two rows; `group` "wiring" for the rows
    read from the landings (a bridge's link wire, a twin ferrule: `fab.wiring.sundries`), a section of their own."""

    id: str
    kind: str
    designation: str
    qty: float
    unit: str
    process: str
    material: str
    stock: str
    file: str
    used_on: str
    source: str
    note: str = ""
    comes_with: str | None = None
    frame: dict | None = None
    colour: str = ""
    group: str = ""  # "wiring", the landings' link wires and twin ferrules (`WIRING_GROUP`)


WIRING_GROUP = "wiring"


def key(r: Row) -> tuple:
    """A bought or stock row's key among the BOM's writers: its kind and designation, and its colour where it has one
    (a red and a white brick of one design are two rows)."""
    return (r.kind, r.designation, r.colour) if r.colour else (r.kind, r.designation)


def ids(rows) -> list[Row]:
    """`rows` with ids by kind in the order given: P (made), B (bought), F (fasteners), C (stock by length), R
    (reference parts, not supplied), numbered from 01, two digits and three past 99."""
    count = dict.fromkeys(PREFIX, 0)
    out = []
    for r in rows:
        count[r.kind] += 1
        out.append(replace(r, id=f"{PREFIX[r.kind]}{count[r.kind]:02d}"))
    return out


def _qty(r: Row) -> str:
    return f"{r.qty:g}"


def _cells(r: Row) -> list[str]:
    return [r.id, r.designation, _qty(r), r.unit, r.process, r.material, r.colour, r.stock, r.file, r.used_on, r.source,
            r.note, r.comes_with or ""]


def bom_csv(rows) -> str:
    """Every row, one line each, under `COLUMNS` (CRLF line ends, as the csv module writes)."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow(_cells(r))
    return out.getvalue()


def bom_json(rows, head: dict) -> str:
    """`{"head": head, "rows": [...]}`, keys sorted, two-space indent."""
    def row(r):  # (`group` only where a row has one: a pack with no wiring rows is as before)
        got = asdict(r)
        if not got["group"]:
            del got["group"]
        return got

    return json.dumps({"head": head, "rows": [row(r) for r in rows]}, sort_keys=True, indent=2,
                      ensure_ascii=False) + "\n"


def _cell(text) -> str:
    return " ".join(str(text).replace("|", "\\|").split())


def _table(rows, columns) -> list[str]:
    """A GitHub table of `rows` under `columns`, ((header, getter), ...)."""
    lines = ["| " + " | ".join(h for h, _ in columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    lines += ["| " + " | ".join(_cell(get(r)) for _, get in columns) + " |" for r in rows]
    return lines


def none_in_model(r) -> bool:
    """Whether `r` is a zero fastener row (`"washers: 0, none in the model"`): `bom.csv` keeps it as data; `bom.md`
    and the assembly drawing's table say it in a line instead of a row of nothing."""
    return r.kind == "fastener" and r.qty == 0 and r.source == "model"


def none_line(rows) -> str:
    """The line that says which fasteners the model has none of (`none_in_model`), "" when there is none to say."""
    none = [r.designation.split(":")[0] for r in rows if none_in_model(r)]
    return f"None in the model: {', '.join(none)}." if none else ""


def bom_md(rows, head: dict) -> str:
    """The BOM as Markdown: made parts, bought parts, fasteners, what parts come with, stock by length and `buy`'s
    rows, each a table with its source in the last column; the head line names the build and aicad's version."""
    def col(name, get):
        return name, get

    ident = [col("id", lambda r: r.id), col("designation", lambda r: r.designation)]
    tail = [col("used on", lambda r: r.used_on), col("note", lambda r: r.note), col("source", lambda r: r.source)]
    made = [*ident, col("qty", _qty), col("process", lambda r: r.process), col("material", lambda r: r.material),
            col("stock", lambda r: r.stock), col("file", lambda r: r.file), *tail]
    plain = [*ident, col("qty", _qty), col("unit", lambda r: r.unit), *tail]
    comes = [*ident, col("qty", _qty), col("comes with", lambda r: r.comes_with or ""), col("note", lambda r: r.note),
             col("source", lambda r: r.source)]
    stock = [*ident, col("qty", _qty), col("unit", lambda r: r.unit), col("stock", lambda r: r.stock), *tail]
    wired = [r for r in rows if r.group == WIRING_GROUP]
    free = [r for r in rows if not r.comes_with and r.group != WIRING_GROUP]
    sections = [
        ("Made parts", [r for r in free if r.kind == "made"], made),
        ("Bought parts", [r for r in free if r.kind == "bought" and r.source != "declared"], plain),
        ("Fasteners", [r for r in free if r.kind == "fastener" and not none_in_model(r)], plain),
        ("Comes with", [r for r in rows if r.comes_with], comes),
        ("Stock by length", [r for r in free if r.kind == "stock"], stock),
        ("Bought, not drawn (buy)", [r for r in free if r.kind == "bought" and r.source == "declared"], plain),
    ]
    if any(r.kind == "reference" for r in rows):  # what the design is built around: drawn and checked, not supplied
        sections.append(("Reference parts (not supplied)", [r for r in rows if r.kind == "reference"], plain))
    if wired:  # wiring.md's bridges and twin ferrules, each naming its pins
        sections.append(("Wiring: link wires and twin ferrules (wiring.md)", wired, plain))
    say = [f"build {head.get('sha', 'unknown')}" if head.get("sha") else "",
           f"aicad {head['version']}" if head.get("version") else ""]
    lines = [f"# Bill of materials{' of ' + str(head['root']) if head.get('root') else ''}", "",
             ", ".join(s for s in say if s) + (". " if any(say) else "") + "Every row's source is in its last column.",
             ""]
    for title, found, columns in sections:
        if any(r.colour for r in found):  # a colour column where a row of the table has one
            columns = [*columns[:2], col("colour", lambda r: r.colour), *columns[2:]]
        lines += [f"## {title}", ""]
        lines += _table(found, columns) if found else ["None."]
        if title == "Fasteners" and (none := none_line(free)):
            lines += ["", none]
        lines.append("")
    return "\n".join(lines)
