"""The fab pack's tables (F1 spec §3): a hole table's rows and its two writers, CSV for the shop's CAM reader and
Markdown for people. Pure: the kernel reads the build into `HoleRow`s (`kernel.fab_holes`), these only print them."""
import csv
import io
from dataclasses import dataclass, field

HOLE_COLUMNS = ("hole", "feature", "face", "x", "y", "z", "kind", "size", "depth", "seat", "for")
TOLERANCE = "ISO 2768-m"  # the shop's default general tolerance, unless the profile's `[cnc] tolerance` says another


@dataclass(frozen=True)
class HoleRow:
    """One hole of a machined part (spec §3): `hole` its letter and number ("A1"), `feature` its feature's name and
    pattern index ("mount_taps[2]"), `face` the shop-frame normal it is drilled from ("+Z"), `setup` the setup that
    reaches it ("setup 1"), `x`, `y`, `z` its mouth in the shop frame (mm), `kind` (clearance, tapped, counterbore,
    countersink, bore, insert, pilot, plain, ...), `size` its drill or thread, `depth` ("thru", or the drill depth;
    a tap's thread and drill apart), `seat` a counterbore's or countersink's size, `for_` the screw's BOM id or the
    fit it is for."""

    hole: str
    feature: str
    face: str
    setup: str
    x: float
    y: float
    z: float
    kind: str
    size: str
    depth: str
    seat: str
    for_: str
    # M9b: the hole's `measure` path (`plate.cb[0]`; "" where no path names it alone: a clip's mount, one hole of a
    # pattern instance drilled at several offsets) and its `HoleCall`, which the drawing's callouts print
    path: str = field(default="", compare=False)
    call: "HoleCall | None" = field(default=None, compare=False)


@dataclass(frozen=True)
class HoleCall:
    """What a hole is, as structured values (M9b; `kernel.fab_holes` builds it, and both the table's cells and the
    drawing's callouts, `drawing.callouts`, are printed from it): `purpose` (`clearance`, `tapped`, `insert`, `pilot`,
    `bore`, `plain`, ... or a mount's), the table's `kind`, the drill `d` and its `depth` (mm, None through), a tapped
    hole's `thread` ("M4x0.7") and `thread_depth` (None: through), the `seats` from the surface down as `(shape, d,
    length, angle)` (`cyl`, `cone`, `hex`), the bore's `fit` class ("H7") or name, a clearance hole's `clear_fit`
    ("normal"; None: a mount's, which names no fit), the `item` it is for ("M5", an insert's name), a slot's
    `(width, free length, shop axis)` (its overall length is the two summed), the `feature` it is of (the
    `Holes` path, or `<clip path> mount`) and a bore's `nominal` size (its spec's, which a fit is drawn on, a shouldered
    bearing bore's its seat: M9 fix
   ; None for others). `shared`: a split bore's words, "bored with cap bolted on" (`mech.split_bore`, plan
    rev 2 item 10), which its callout carries; None for others. `lean`: a hole off square to the shop axes, how far
    and which way its drill runs, in words ("12° off square toward -X"); "" for a square one."""

    purpose: str
    kind: str
    d: float
    depth: float | None
    thread: str | None = None
    thread_depth: float | None = None
    seats: tuple = ()
    fit: str | None = None
    clear_fit: str | None = None
    item: str = ""
    slot: tuple | None = None
    feature: str = ""
    nominal: float | None = None
    shared: str | None = None
    cast: float | None = None  # a cored hole's diameter as cast, where a later step bores it to `d`
    grades: int | None = None  # a graded bore's (`Part.fit(grades=)`): its callout adds `3 GRADES`
    lean: str = ""


def _mm(v: float) -> str:
    return f"{round(v, 3) + 0.0:.3f}".rstrip("0").rstrip(".") if abs(v) >= 5e-4 else "0"


def _face(row: HoleRow) -> str:
    return f"{row.face} ({row.setup})" if row.setup else row.face


def _cells(row: HoleRow) -> list:
    return [row.hole, row.feature, _face(row), _mm(row.x), _mm(row.y), _mm(row.z), row.kind, row.size, row.depth,
            row.seat, row.for_]


def holes_csv(rows) -> str:
    """`rows` as CSV with columns `HOLE_COLUMNS`: the face cell is the face and its setup ("+Z (setup 1)"), the
    positions in mm to 0.001."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(HOLE_COLUMNS)
    for row in rows:
        writer.writerow(_cells(row))
    return out.getvalue()


def _cell(text: str) -> str:
    return text.replace("|", "\\|") or " "


def holes_md(sections, tolerance: str = TOLERANCE) -> str:
    """The hole tables for people: one section per machined part, `sections` = `[(heading, rows)]` or
    `[(heading, rows, file)]` (the part's file in `fab/parts/`). The head states `tolerance` ("ISO 2768-m unless
    noted"), and each section says what its positions are."""
    lines = ["# Hole tables, machined parts", "",
             f"Positions are each hole's mouth in its part's shop frame, in mm; {tolerance} unless noted. `face` is "
             f"the shop-frame normal the hole is drilled from and the setup that reaches it. Tapped holes give "
             f"their thread and drill depths apart.", ""]
    for section in sections:
        heading, rows = section[0], list(section[1])
        file = section[2] if len(section) > 2 else None
        where = f" (fab/parts/{file})" if file else ""
        lines += [f"## {heading} ({len(rows)} hole{'' if len(rows) == 1 else 's'})", "",
                  f"{heading}: positions are each hole's mouth in the part's shop frame{where}, in mm; "
                  f"{tolerance} unless noted", ""]
        if not rows:
            lines += ["No holes.", ""]
            continue
        lines += ["| " + " | ".join(HOLE_COLUMNS) + " |", "|" + "--|" * len(HOLE_COLUMNS)]
        lines += ["| " + " | ".join(_cell(c) for c in _cells(row)) + " |" for row in rows]
        lines.append("")
    return "\n".join(lines)


# --- the cut list (F1 spec §4) ---------------------------------------------------------------------------

CUT_COLUMNS = ("id", "block", "designation", "length", "end a", "end b", "stock", "note")
CUT_BLOCKS = (("bought", "Bought by length"), ("extrusions", "Extrusions"), ("cables", "Cables: crimp contacts"))


@dataclass(frozen=True)
class CutRow:
    """One row of the cut list. `id` the BOM's C id (empty where the row has none: a contact, an access hole),
    `block` ("bought", "extrusions" or "cables"), `designation` as the BOM gives it, `length` the cut length as text
    (mm, or links for a drag chain), `end_a` and `end_b` each end's machining (a rail's E and its bounds, a ball
    screw's journal, an extrusion's taps or "none"), `stock` what it is cut from, `note` the count ("x 2") and any
    access holes."""

    id: str
    block: str
    designation: str
    length: str
    end_a: str
    end_b: str
    stock: str
    note: str


def _cut_cells(row: CutRow) -> list:
    return [row.id, row.block, row.designation, row.length, row.end_a, row.end_b, row.stock, row.note]


def cuts_tsv(rows, cables_tsv: str) -> str:
    """`rows` as tab-separated lines under `CUT_COLUMNS`, then W1's cables cut list (`cables_tsv`, as it wrote it) after
    a blank line."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(CUT_COLUMNS)
    for row in rows:
        writer.writerow(_cut_cells(row))
    text = out.getvalue()
    if cables_tsv:
        text += "\n" + cables_tsv
    return text


def cuts_md(rows, cables_tsv: str) -> str:
    """The cut list for people: a table per block of `rows`, then the cables' cut list as W1 wrote it, in a code
    block (it is a tab-separated table with its notes)."""
    lines = ["# Cut list", ""]
    for block, title in CUT_BLOCKS:
        mine = [r for r in rows if r.block == block]
        if not mine:
            continue
        lines += [f"## {title}", "", "| " + " | ".join(CUT_COLUMNS[:1] + CUT_COLUMNS[2:]) + " |",
                  "|" + "--|" * (len(CUT_COLUMNS) - 1)]
        lines += ["| " + " | ".join(_cell(c) for c in (_cut_cells(r)[:1] + _cut_cells(r)[2:])) + " |" for r in mine]
        lines.append("")
    if cables_tsv:
        lines += ["## Cables", "", "W1's cut list, as `aicad export --format cables` writes it, with the BOM ids "
                  "added.", "", "```", cables_tsv.rstrip("\n"), "```", ""]
    return "\n".join(lines)
