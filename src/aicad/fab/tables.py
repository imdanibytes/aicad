"""The fab pack's tables (F1 spec §3): a hole table's rows and its two writers, CSV for the shop's CAM reader and
Markdown for people. Pure: the kernel reads the build into `HoleRow`s (`kernel.fab_holes`), these only print them."""
import csv
import io
from dataclasses import dataclass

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
