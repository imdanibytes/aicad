"""A made part's drawing (M9 spec §2-§4; first cut): its views in its shop frame (exact HLR,
`kernel.drawing_views`) with their centre lines and threads, its sections and details, laid out in projection on the
sheet and scale `drawing.sheet` chooses, and the title block's fields. Kernel.

- **Identity** comes only from `kernel.fab_bom.bom_build` (spec Principle 1): a path with no made row is refused
  (`bad-drawing-args`) with the made parts listed; the title is the row's designation and the part's class in words
  (`left (upright)`), the number `<root>-<id>`, and the part field the row's `used_on` (with the count of its
  `members` when several).
- **Views:** `front`, `top`, `right` and `iso` by default (spec §2); the iso has no hidden lines. A plate (Z under a fifth of X and of Y) drops
  `right` unless a hole is drilled along X, which `right` would show end on: the plate's edges are in `front` and
  `top`. There is no turned process yet, so the turned-part rule waits for one.
- **Sections** sit in projection with their parent where that slot is free (`sheet.neighbour`), else in the free
  space; their hatches alternate 45° and 135°. **Details** are drawn at their own scale, in the free space; one
  whose circle holds nothing, or whose scale is not larger than the sheet's, is refused. A `back` view with no side
  view between it and `front` goes in the free space, labelled `Back`.
- **The part's `drawing()`** (M9b, spec §7; `kernel.drawing_dims`) runs first: its sections and details are drawn
  before the given ones, its `Dim`s are measured and drawn on their views (`Sheet.dims` holds their records), and its
  `Note`s are printed left of the title block.
- **The automatic dimensions** (M9b, spec §8; `kernel.drawing_auto`): overall sizes, the holes' ordinates, ids and
  callouts, pockets, fillets and chamfers, the solids' walls and steps (a step inside one sketch too), external
  threads, a turned profile's diameters and shoulders (a fluid kit's gland groove with its ISO 3601 limits), drawn
  before the declared ones (`Sheet.auto` holds their records) unless `drawing()` yields `Auto(False)`; what could not
  be placed, and a fit's gap, go in the notes. Numbers are printed to the process's `places` (wood and timber 1mm,
  sheet 0.1mm, else 0.001mm).
- **Cuts** the part's own features measure nothing of (an assembly's `Cut` of it, a kit's placed tool, a tube's slot
  or vent) are read from the region they remove inside the blank (`kernel.drawing_regions`): a box, a prism, a
  round, or another shape by its box.
- **External threads** are drawn cosmetically (ISO 6410): the thread band is a plain cylinder at its major
  diameter with thin lines at its minor (`drawing_views.cosmetic_body`, `thread_lines`).
- **A process's notes** (`aicad.process.Process.drawing`): every registered process's hook is asked of every part,
  each saying which parts it notes (`aicad.process.drawing_hooks`), and the feature paths those notes give are not
  dimensioned nor asked of by the lint: a gear says how its teeth are cut, a casting what is machined, a welded tube
  (any part with the `tube` trait, whatever its process) its stock, cut length and how each end is cut (a coped end by
  its 1:1 template, which covers its copes and bore), a timber member (a `Member`) its stock, cut length, ends and
  notches.
- **A process's extra view** (`aicad.process.Process.view`): a sheet-metal part is drawn with its flat pattern as
  well, out of projection, its bend lines and notes, overall sizes and bend lines' ordinates
  (`aicad.kits.sheet.kernel.drawing_flat`).
- **The `undimensioned-feature` lint** (M9b, spec §10; `drawing.lint`): each manufacturing feature not located or not
  sized by the placed records is an info on `Sheet.findings`; a declared dimension covers what
  `drawing_auto.declared_covers` says (the holes and instances it names, along its own direction: its `covers`).
- **Refusals** a declaration caused carry `CAUSE` (`"dims"`: a `Dim`'s; `"sections"`: a `Section`'s or `Detail`'s),
  which the fab pack's retry reads (`drawing_export._drawn_leniently`).
- **Fields:** mass from `kernel.mass.mass_and_centre` to 3 significant figures, material and process from the row,
  the general tolerance (`[cnc] tolerance`, for a machined part), the revision from `fab_export._git_sha` of the
  build's project root with `+dirty` for changes under it (never the working directory's: a build with no root says
  so), and `aicad <version>`."""
import math
import subprocess
from contextlib import contextmanager
from dataclasses import replace

from aicad.drawing import sheet as sheets
from aicad.drawing.clip import detail as clip_detail
from aicad.drawing.decl import Auto, Detail, Dim, Note, Section, mm, refused
from aicad.drawing.sheet import BAND, DetailMark, Item
from aicad.drawing.lint import gaps, undimensioned, undimensioned_body
from aicad.errors import AicadError
from aicad.process import drawing_hooks, named, process_of, processes, shop_settings
from aicad.drawing.kernel.drawing_auto import (
    auto_dims,
    body_needs,
    cut_items,
    places_of,
    declared_covers,
    features,
    guests,
    solid_items,
)
from aicad.drawing.kernel.drawing_dims import mark as dim_mark
from aicad.drawing.kernel.drawing_dims import resolve_dims, run_drawing
from aicad.drawing.kernel.drawing_section import section, section_annotations, to_shop
from aicad.drawing.kernel.drawing_views import (
    VIEWS,
    cosmetic_body,
    hole_sites,
    project_views,
    shop_body,
    thread_lines,
    thread_sites,
    view_annotations,
    view_axes,
)
from aicad.step_file import StepFile
from aicad.traits import capable

DEFAULT_VIEWS = ("front", "top", "right", "iso")
PLATE = 5  # a plate's thickness is under 1/PLATE of both its other sides
ISO_LABEL = "Iso"
REPEAT_TOL = 1e-6  # mm: a declared distance repeats an automatic size whose span is its own within this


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
    """Grams to 3 significant figures, the unit picked after rounding: `412 g`, `1.23 kg`, 999.7 g is `1 kg`."""
    g = float(f"{grams:.3g}")
    if g < 1000:
        return f"{g:g} g"
    return f"{float(f'{g / 1000:.3g}'):g} kg"


NO_ROOT = "no project root"


def made_from(result) -> dict:
    """A title block's `revision` (`revision`) and `version`: what the drawing of the build `result` was made from."""
    from aicad.kernel.fab_export import _version

    return {"revision": revision(getattr(result, "root", None)), "version": f"aicad {_version()}"}


def revision(root) -> str:
    """The git sha of the project `root` (`fab_export._git_sha`), `+dirty` when tracked files under it have changes;
    `NO_ROOT` for a build with no root (a model built in memory), never the working directory's."""
    from aicad.kernel.fab_export import _git_sha

    if root is None:
        return NO_ROOT
    sha = _git_sha(root)
    if sha == "not a git checkout":
        return sha
    try:
        got = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no", "--", "."],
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
    from aicad.kernel.mass import mass_and_centre

    root = result.built.part.path
    members = bom.members.get(row.id, [node.part.path])
    used = row.used_on or ", ".join(members)
    part = used if len(members) < 2 else f"{used} (x{len(members)})"
    kind = _words(type(node.part).__name__)
    title = kind if not row.designation else row.designation if kind == row.designation.lower() else \
        f"{row.designation} ({kind})"
    return {
        "title": title,
        "number": f"{root}-{row.id}",
        "part": part,
        "material": row.material,
        "process": row.process,
        "mass": mass_text(mass_and_centre([node], profile)[0]),
        "tolerance": shop_settings(profile).tolerance if processes()[row.process].tolerance else "",
        **made_from(result),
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
    `VIEWS`, default the spec's set), `sections` (`Section`s in the part's own axes and coordinates, turned into its
    shop frame by `drawing_section.to_shop` as `drawing()`'s are; one already turned is kept) and `details`
    (`Detail`s) on `sheet` (A4, A3, A2; else chosen) at `scale` (ISO 5455; else chosen), in first or third angle `projection`, each view keeping `band` mm
    clear round it (M9b's dimensions). `bom`: `bom_build(result, profile)` where the caller has it (it reads the
    model's checks, the slow part on a machine: a pack drawing every made part builds it once)."""
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import shop_frame

    bom = bom if bom is not None else bom_build(result, profile)
    node, parent, row = find_made(result, path, bom)
    frame = shop_frame(node, profile)
    decls = run_drawing(node, frame)  # the part's own drawing() (spec §7): its sections and details join the given
    sections = [x for x in decls if isinstance(x, Section)] + [to_shop(x, frame) for x in sections]
    details = [x for x in decls if isinstance(x, Detail)] + list(details)
    try:  # what a refusal from here to the sheet came from (`CAUSE`), which the fab pack's retry reads
        return _drawing(result, node, parent, row, bom, profile, frame, decls, sections, details, views, sheet, scale,
                        projection, band)
    except AicadError as err:
        if getattr(err, CAUSE, None) is None and err.source is not None and err.source in {
                x.source for x in decls if isinstance(x, Dim)}:
            setattr(err, CAUSE, "dims")
        raise


def solids(node) -> list:
    """`(path, instances)` of each feature of `node`'s part that adds material (a non-cutting `Extrude`, `Box`,
    `Cylinder`, `Revolve`, `Loft` or `Sweep`), in feature order: what `lint.undimensioned_body` asks of."""
    from aicad.core.features import Extrude, Holes, Loft, Revolve, Sweep
    from aicad.core.freeform import Skin

    out = []
    for f in node.part.features:
        if isinstance(f, (Extrude, Revolve, Loft, Sweep, Skin, StepFile)) and not isinstance(f, Holes) and not getattr(f, "cut", False):
            out.append((f.path, getattr(f, "pattern_count", None) or 1))
    return out


def _span(rec) -> tuple | None:
    """A linear record's span along its direction (shop mm) and that direction, signless; None for no linear one."""
    if rec["kind"] not in ("size", "distance") or rec.get("a_pt") is None or rec.get("b_pt") is None:
        return None
    u = rec["direction"]
    n = math.sqrt(sum(c * c for c in u))
    if n < 1e-12:
        return None
    u = tuple(c / n for c in u)
    if max(u, key=abs) < 0:
        u = tuple(-c for c in u)
    a, b = (sum(p * c for p, c in zip(rec[k], u)) for k in ("a_pt", "b_pt"))
    return u, min(a, b), max(a, b)


def _same_span(x, y, tol: float = REPEAT_TOL) -> bool:
    return all(abs(p - q) <= tol for p, q in zip(x[0], y[0])) and abs(x[1] - y[1]) <= tol and abs(x[2] - y[2]) <= tol


def without_repeats(auto: list, auto_marks: dict, dims: list, skip=()) -> tuple[list, dict, dict]:
    """`(auto, auto_marks, covers)`: `auto` and its marks less each automatic linear size a declared distance on the
    same view repeats: the same span along the same direction (shop frame, within `REPEAT_TOL` mm) and
    the same value; the declared one is kept, the marks' refs follow the records left, and `covers` (`{index in dims:
    (...)}`: the declared ones that replace one) is what the dropped records covered, which their declared ones then
    cover for the lint. `skip`: indices of `dims` that replace nothing (one not placed: `part_drawing` draws again)."""
    declared = [(j, sp, r["value"], r.get("view")) for j, r in enumerate(dims) if r["kind"] == "distance" and
                j not in skip and (sp := _span(r)) is not None]
    drop, covers = set(), {}
    for i, r in enumerate(auto):
        sp = _span(r) if r["kind"] == "size" else None
        j = next((j for j, d, v, view in declared if sp is not None and view == r.get("view") and
                  abs(v - r["value"]) <= REPEAT_TOL and _same_span(sp, d)), None)
        if j is not None:
            drop.add(i)
            covers[j] = covers.get(j, ()) + tuple(r.get("covers", ()))
    if not drop:
        return auto, auto_marks, covers
    new = {}
    for i in range(len(auto)):
        if i not in drop:
            new[i] = len(new)
    out = {}
    for view, ms in auto_marks.items():
        kept = []
        for m in ms:
            ref = getattr(m, "ref", ())
            if ref and ref[0] == "auto":
                if ref[1] in drop:
                    continue
                m = replace(m, ref=("auto", new[ref[1]]))
            kept.append(m)
        out[view] = kept
    return [r for i, r in enumerate(auto) if i not in drop], out, covers


CAUSE = "drawing_cause"  # on a refusal: "sections" (a Section's or Detail's), "dims" (a Dim's); absent for others


@contextmanager
def _cause(what: str):
    try:
        yield
    except AicadError as err:
        if getattr(err, CAUSE, None) is None:
            setattr(err, CAUSE, what)
        raise


def _drawing(result, node, parent, row, bom, profile, frame, decls, sections, details, views, sheet, scale,
             projection, band):
    from aicad.hole.kernel.fab_holes import hole_rows

    where = node.part.path
    threads = thread_sites(node, frame)  # its external threads, drawn cosmetic (ISO 6410-1)
    shape = cosmetic_body(shop_body(node, profile, frame), threads)
    sites = hole_sites(node, frame, profile, parent)
    if views:
        names, notes = list(dict.fromkeys(views)), []
        bad = [v for v in names if v not in VIEWS]
        if bad:
            raise refused(f"no view {', '.join(bad)}: the views are {', '.join(VIEWS)}", where)
    else:
        names, notes = default_views(frame, sites)
    with _cause("sections"):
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
    views2d = {n: v.with_prims(view_annotations(sites, n) + thread_lines(threads, n)) for n, v in drawn.items()}
    slot_of = sheets.slots(projection)
    slots = {n: slot_of[n] for n in names if n in slot_of}
    joined = sheets.in_projection(slots)
    unjoined = [n for n in slots if n not in joined]  # `back` with no side view: free, named
    for n in unjoined:
        del slots[n]
        notes.append(f"{n} is out of projection (no view between it and front): it is labelled with its name")
    marks: dict = {n: [] for n in names}
    extra = []  # (key, View2D, slot or None, scale or None)
    with _cause("sections"):  # a Section's or Detail's refusal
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
            if not view.prims:
                raise refused(f"detail {d.label}: its circle of {r:g}mm about ({c[0]:g}, {c[1]:g}) on view {d.view} holds "
                              f"no line of it", where)
            extra.append((d.label, view, None, sheets.scale_value(s)))
            marks[d.label] = []
            marks[d.view].append(DetailMark(d.label, c, r))
    own = processes()[process_of(node.part, profile).value]
    more = named(own.view)(node, profile) if own.view is not None else None  # its process's view (sheet: its flat)
    if isinstance(more, str):  # none to draw, and why
        notes.append(more)
        more = None
    if more is not None:
        extra.append((more[0], more[1], None, None))
        views2d[more[0]], marks[more[0]] = more[1], []
    rows, _ = hole_rows(node, frame, profile, {}, assembly=parent)
    # the processes' notes on it, and the features they give (a welded tube: its templates, never dimensioned): every
    # registered drawing hook, each saying which parts it notes (its process's, a trait's: a tube of any process)
    own_notes, templated = [], set()
    for hook in drawing_hooks():
        got, covered = named(hook)(result.built, node, parent, bom, profile)
        own_notes, templated = [*own_notes, *got], templated | set(covered)
    cuts = cut_items(result, node, frame, parent, templated)  # a tube's copes are its templates', never dimensioned
    bore = node.part.bore if capable(node.part, "stock-bore") else None
    if bore is not None:  # a welded tube's bore is its stock's (its note), never a pocket
        cuts = ([c for c in cuts[0] if c["feature"] != bore.path], [n for n in cuts[1] if bore.path not in n])
    bodies = solid_items(result, node, frame)
    mounts, guest_paths = guests(node, parent)
    with _cause("dims"):
        dims = resolve_dims(result, node, frame, [x for x in decls if isinstance(x, Dim)], names, guest_paths)
    full, full_marks = [], {}
    if all(x.on for x in decls if isinstance(x, Auto)):  # spec §8: before the declared ones, unless Auto(False)
        full, full_marks, auto_notes = auto_dims(result, node, parent, frame, profile, names, rows, cuts, bodies)
        notes += auto_notes
        if more is not None:  # the extra view's own automatic sizes (a flat's overall sizes and bend lines)
            key, _, more_dims = more
            recs, got, more_notes = more_dims(views2d[key], len(full), places_of(node.part, profile))
            full, full_marks, notes = full + recs, {**full_marks, key: got}, notes + more_notes
    feats = features(node, parent, rows, cuts[0])
    others = [x for f in feats if not f.holes for x in f.items if x not in {c["item"] for c in cuts[0]}]
    covers = [declared_covers(rec, rows, cuts[0], mounts, others) for rec in dims]  # the lint's
    if templated:
        feats = [f for f in feats if f.path not in templated]

    def assemble(skip):
        """The sheet with the automatic sizes a declared distance in `dims` (but those in `skip`) repeats left out."""
        auto, auto_marks, inherited = without_repeats(full, full_marks, dims, skip)
        mine = {n: list(ms) for n, ms in marks.items()}
        for n, got in auto_marks.items():
            mine[n].extend(got)
        recs = []
        for j, rec in enumerate(dims):
            got = covers[j] if j not in inherited else tuple(sorted(set(covers[j]) | set(inherited[j])))
            recs.append({**rec, "covers": got})
        for i, rec in enumerate(recs):
            mine[rec["view"]].append(replace(dim_mark(rec), expr=rec["expr"], ref=("dims", i)))
        items = []
        for n in names:
            v = views2d[n]
            label = ISO_LABEL if n == "iso" else n.capitalize() if n in unjoined else ""
            label = f"{label} {v.label}".strip() if v.approximate else label
            items.append(Item(n, v, slots.get(n), None, band, label, tuple(mine[n])))
        for key, v, slot, s in extra:
            items.append(Item(key, v, slot, s, band, v.label, tuple(mine[key])))
        got = sheets.compose(items, fields(result, node, row, bom, profile), projection=projection, sheet=sheet,
                             scale=scale, notes=notes, largest=max(frame.size),
                             dims=recs, auto=auto)
        return got, set(inherited)

    skip: set = set()
    while True:  # a declared distance not placed replaces nothing: draw again with its automatic size kept
        sheet_out, replacing = assemble(skip)
        lost = {j for j in replacing if sheet_out.dims[j]["placed"] == "not placed"}
        if not lost:
            break
        skip |= lost
    k = sheets.scale_value(sheets.parse_scale(sheet_out.scale))
    small = [d for d in details if sheets.scale_value(sheets.parse_scale(d.scale)) <= k + 1e-12]
    if small:  # a Detail's
        err = refused(f"detail {small[0].label}'s scale {sheets.scale_text(sheets.parse_scale(small[0].scale))} is "
                      f"not larger than the sheet's {sheet_out.scale}: a detail enlarges (pass a larger scale, or a "
                      f"smaller sheet scale=)", where)
        setattr(err, CAUSE, "sections")
        raise err
    lint = undimensioned(where, feats, sheet_out.auto, sheet_out.dims)
    lint += undimensioned_body(where, solids(node), sheet_out.dims, node.part._source, sheet_out.auto,
                               body_needs(bodies[0], node))
    sheet_out = sheets.noted(sheet_out, [*own_notes, *(x.text for x in decls if isinstance(x, Note))],
                             gaps(lint, sheet_out.notes, sheet_out.dims))
    return replace(sheet_out, findings=tuple(lint)), list(sheet_out.notes)

