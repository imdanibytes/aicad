"""A made part's drawing (M9 spec §2-§4; first cut, M9a Task 4): its views in its shop frame (exact HLR,
`kernel.drawing_views`) with their centre lines and threads, its sections and details, laid out in projection on the
sheet and scale `drawing.sheet` chooses, and the title block's fields. Kernel.

- **Identity** comes only from `kernel.fab_bom.bom_build` (spec Principle 1): a path with no made row is refused
  (`bad-drawing-args`) with the made parts listed; the title is the row's designation, the number `<root>-<id>`, and
  the instances its `members`.
- **Views:** `front`, `top`, `right` and `iso` by default (spec §2); the iso has no hidden lines. A plate (Z under a fifth of X and of Y) drops
  `right` unless a hole is drilled along X, which `right` would show end on: the plate's edges are in `front` and
  `top`. There is no turned process yet, so the turned-part rule waits for one.
- **Sections** sit in projection with their parent where that slot is free (`sheet.neighbour`), else in the free
  space; their hatches alternate 45° and 135°. **Details** are drawn at their own scale, in the free space.
- **Fields:** mass from `kernel.mass.mass_and_centre` to 3 significant figures, material and process from the row,
  the general tolerance (`Profile.cnc_tolerance`, for a cnc part), the revision from `fab_export._git_sha` with
  `+dirty` for a dirty tree, and `aicad <version>`."""
import subprocess

from aicad.drawing import sheet as sheets
from aicad.drawing.clip import detail as clip_detail
from aicad.drawing.decl import Detail, Section, mm, refused
from aicad.drawing.sheet import BAND, DetailMark, Item
from aicad.kernel.drawing_section import section, section_annotations
from aicad.kernel.drawing_views import (
    VIEWS,
    hole_sites,
    project_views,
    shop_body,
    view_annotations,
    view_axes,
)

DEFAULT_VIEWS = ("front", "top", "right", "iso")
PLATE = 5  # a plate's thickness is under 1/PLATE of both its other sides
ISO_LABEL = "Iso"


def _walk(node, parent=None):
    yield node, parent
    for child in node.children.values():
        yield from _walk(child, node)


def _made_list(bom) -> str:
    return ", ".join(f"{r.id} {bom.members[r.id][0]}" for r in bom.rows if r.kind == "made") or "none"


def find_made(result, path: str, bom):
    """`(node, parent, row)` for the made part at `path` (its full path, or one under the root's name), refused
    with the made parts listed when it is no made part."""
    root = result.built
    full = path if path.split(".")[0] == root.part.path or path == root.part.path else f"{root.part.path}.{path}"
    row = bom.row_of.get(full)
    if row is None or row.kind != "made":
        what = "no part of this model" if not any(n.part.path == full for n, _ in _walk(root)) else \
            ("a bought part" if row is not None and row.kind == "bought" else "not a made part")
        raise refused(f"{path} is {what}: a drawing is of a made part (one with a P row in the BOM); the made parts: "
                      f"{_made_list(bom)}", path)
    node, parent = next((n, p) for n, p in _walk(root) if n.part.path == full)
    return node, parent, row


def mass_text(grams: float) -> str:
    """Grams to 3 significant figures: `412 g`, `1.23 kg`."""
    if grams < 1000:
        return f"{float(f'{grams:.3g}'):g} g"
    return f"{float(f'{grams / 1000:.3g}'):g} kg"


def revision(root) -> str:
    """The git sha (`fab_export._git_sha`), `+dirty` when tracked files have changes."""
    from aicad.kernel.fab_export import _git_sha

    sha = _git_sha(root)
    if sha == "not a git checkout":
        return sha
    try:
        got = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                             capture_output=True, text=True, timeout=10, check=True)
        return sha + ("+dirty" if got.stdout.strip() else "")
    except (OSError, subprocess.SubprocessError):
        return sha


def _words(name: str) -> str:
    out = []
    for i, c in enumerate(name):
        if c.isupper() and i and not name[i - 1].isupper():
            out.append(" ")
        out.append(c.lower())
    return "".join(out)


def fields(result, node, row, bom, profile) -> dict:
    """The title block's fields for `node` (its made `row`), less the sheet's own (scale, size, sheet, projection)."""
    from aicad.kernel.fab_export import _version
    from aicad.kernel.mass import mass_and_centre

    root = result.built.part.path
    members = bom.members.get(row.id, [node.part.path])
    part = node.part.path if len(members) < 2 else f"{node.part.path} (x{len(members)}: {', '.join(members)})"
    return {
        "title": row.designation or _words(type(node.part).__name__),
        "number": f"{root}-{row.id}",
        "part": part,
        "material": row.material,
        "process": row.process,
        "mass": mass_text(mass_and_centre([node], profile)[0]),
        "tolerance": profile.cnc_tolerance if row.process == "cnc" else "",
        "revision": revision(getattr(result, "root", None) or "."),
        "version": f"aicad {_version()}",
    }


def default_views(frame, sites) -> tuple[list, list]:
    """The default view names (spec §2) and the notes on what the plate rule left out."""
    x, y, z = frame.size
    names, notes = list(DEFAULT_VIEWS), []
    if z * PLATE < x and z * PLATE < y and not any(abs(abs(s.axis[0]) - 1) < 1e-6 for s in sites):
        names.remove("right")
        notes.append("right left out: a plate with no hole along X shows nothing there that front does not")
    return names, notes


def part_drawing(result, path: str, profile, *, views=None, sections=(), details=(), sheet=None, scale=None,
                 projection: str = "first", band: float = BAND, bom=None):
    """`(Sheet, notes)`: the drawing of the made part at `path` (the module docstring), with `views` (names of
    `VIEWS`, default the spec's set), `sections` (`Section`s) and `details` (`Detail`s) on `sheet` (A4, A3, A2; else
    chosen) at `scale` (ISO 5455; else chosen), in first or third angle `projection`, each view keeping `band` mm
    clear round it (M9b's dimensions). `bom`: `bom_build(result, profile)` where the caller has it (it reads the
    model's checks, the slow part on a machine: a pack drawing every made part builds it once)."""
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import shop_frame

    bom = bom if bom is not None else bom_build(result, profile)
    node, parent, row = find_made(result, path, bom)
    where = node.part.path
    frame = shop_frame(node, profile)
    shape = shop_body(node, profile, frame)
    sites = hole_sites(node, frame, profile, parent)
    if views:
        names, notes = list(dict.fromkeys(views)), []
        bad = [v for v in names if v not in VIEWS]
        if bad:
            raise refused(f"no view {', '.join(bad)}: the views are {', '.join(VIEWS)}", where)
    else:
        names, notes = default_views(frame, sites)
    labels = [s.label for s in sections] + [d.label for d in details]
    dup = sorted({x for x in labels if labels.count(x) > 1})
    if dup:
        raise refused(f"label {', '.join(dup)} is used twice: each section and detail needs its own letter", where)
    for x in labels:
        if not isinstance(x, str) or not x or x in VIEWS:
            raise refused(f"a section's or detail's label is a letter (A, B, ...), not a view name, got {x!r}", where)
    drawn = project_views(shape, [n for n in names if n != "iso"])
    if "iso" in names:  # a pictorial view draws no hidden lines (ISO 128-30)
        drawn["iso"] = project_views(shape, ["iso"], hidden=False)["iso"]
    drawn = {n: drawn[n] for n in names}
    for v in drawn.values():
        if v.approximate:
            notes.append(f"{v.name}: exact HLR took over the limit, so the view is polygonal and labelled approximate")
    views2d = {n: v.with_prims(view_annotations(sites, n)) for n, v in drawn.items()}
    slot_of = sheets.slots(projection)
    slots = {n: slot_of[n] for n in names if n in slot_of}
    marks: dict = {n: [] for n in names}
    extra = []  # (key, View2D, slot or None, scale or None)
    for i, sec in enumerate(sections):
        if not isinstance(sec, Section):
            raise refused(f"sections= takes Section(...)s, got {sec!r}", where)
        if sec.view not in views2d:
            raise refused(f"section {sec.label}'s view {sec.view} is not drawn (drawn: {', '.join(views2d)})", where)
        sv = section(shape, sec, angle=45.0 if i % 2 == 0 else 135.0, path=where)
        axes = view_axes(sv.direction, sv.up)
        view = sv.view.with_prims(section_annotations(sites, axes, sec.plane, mm(sec.at), sv.direction))
        want = sheets.neighbour(slots[sec.view], sv.seen, projection) if sec.view in slots else None
        taken = set(slots.values()) | {e[2] for e in extra}
        slot = want if want is not None and want not in taken else None
        if want is not None and slot is None:
            notes.append(f"section {sec.label}-{sec.label} is out of projection: its place is taken")
        extra.append((sec.label, view, slot, None))
        views2d[sec.label] = view
        marks[sec.label] = []
        marks[sec.view].append(sv.mark)
    for d in details:
        if not isinstance(d, Detail):
            raise refused(f"details= takes Detail(...)s, got {d!r}", where)
        parent_view = views2d.get(d.view)
        if parent_view is None:
            raise refused(f"detail {d.label}'s view {d.view} is not drawn (drawn: {', '.join(views2d)})", where)
        s = sheets.parse_scale(d.scale)
        c, r = (mm(d.around[0]), mm(d.around[1])), mm(d.radius)
        box = parent_view.box
        if r <= 0:
            raise refused(f"detail {d.label}'s radius is {r:g}mm: it must be over 0", where)
        if box is None or not (box[0] <= c[0] <= box[2] and box[1] <= c[1] <= box[3]):
            span = f"x {box[0]:g} to {box[2]:g}, y {box[1]:g} to {box[3]:g}mm" if box else "empty"
            raise refused(f"detail {d.label}'s centre ({c[0]:g}, {c[1]:g}) is outside view {d.view} ({span})", where)
        view = clip_detail(parent_view, c, r, d.label, sheets.scale_text(s))
        extra.append((d.label, view, None, sheets.scale_value(s)))
        marks[d.label] = []
        marks[d.view].append(DetailMark(d.label, c, r))
    items = []
    for n in names:
        v = views2d[n]
        label = ISO_LABEL if n == "iso" else ""
        label = f"{label} {v.label}".strip() if v.approximate else label
        items.append(Item(n, v, slots.get(n), None, band, label, tuple(marks[n])))
    for key, v, slot, s in extra:
        items.append(Item(key, v, slot, s, band, v.label, tuple(marks[key])))
    sheet_out = sheets.compose(items, fields(result, node, row, bom, profile), projection=projection, sheet=sheet,
                               scale=scale, notes=notes)
    return sheet_out, list(notes)

