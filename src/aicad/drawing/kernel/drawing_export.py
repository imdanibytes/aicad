"""Writing drawings (M9 spec §6, §12-§14): each made part's sheet (`kernel.drawing.part_drawing`) as SVG, PDF, PNG and
DXF files under a `drawings/` folder, named by BOM id as the fab pack names part files (`<id>-<label>`, the stem of
the row's `file`: `P18-left`, `P19-brackets_l_0`). The `drawing` action, `aicad drawing` and the fab pack's
`drawings/` all write through `write_drawings`. Kernel.

- One part (`part=`, its path full or under the root's name) or every made row, one sheet each from the row's first
  instance (`Bom.members[id][0]`). A part that is no made part is refused with the made parts listed
  (`find_made`); a model with no made part is refused (`bad-drawing-args`: nothing to draw; the fab pack's
  `keep_going` writes none). Sections and details
  are of one part, so they need `part=` when the model has several made parts. Given sections are in the part's own
  axes and coordinates, turned into its shop frame (`drawing_section.to_shop`), as `drawing()`'s are.
- Before each part, the progress hook (`core.part.on_stage`, stage `drawing`) names it, so a time limit says which
  drawing was running, as a build's stages do.
- `formats`: any of `svg`, `pdf`, `png` and `dxf` (spec §13: the views at 1:1 in model mm, `drawing.dxf`); None is
  the profile's `[drawing] formats`, else `default` (`DEFAULT`, svg, pdf and png, for `aicad drawing`; the fab pack's
  is all four, `FORMATS`). The PDF carries the title `<number> <title>` (`/Title`), the PNG is `width` px across (the
  writer's default size when None). Each file is written to a temporary name beside it and renamed over it (a
  reader never sees half a file), and the stem's files of the formats not asked for are removed, so the folder never
  holds a stale sheet beside a new one. A file that cannot be written is `export-failed`.
- **The profile's `[drawing]`** (M9c): `projection` (first or third angle) lays every sheet out and draws its
  symbol; `sheet` is each part drawing's sheet unless `sheet=` names one; `formats` as above.
- **`drawing-tolerance`** (spec §11, `drawing.lint.out_of_tolerance`): each declared dimension measuring outside the
  limits it is drawn with is a warning on the sheet's `findings` and the row's `diagnostics`, after its
  `undimensioned-feature` infos.
- `scale`: an ISO 5455 scale, `"1:2"`, a number, or a decimal string (`"0.5"`, `decl.scale_arg`).
- **`keep_going`** (the fab pack's): a part whose drawing is refused (an `AicadError`) does not stop the others.
  A refusal its declarations caused (its `drawing()` raising, a refused `Dim`, `Section` or `Detail`:
  `kernel.drawing.CAUSE`) draws the sheet again without what caused it (its `Dim`s; its sections and details; all
  of them when `drawing()` raised; its notes and `Auto` kept, the automatic dimensions stay), a note on the sheet
  and in the row's notes saying what was left out; any other refusal is not retried and draws no sheet. Either way
  the row carries `"gap"` (`{"what", "fill"}`) for the pack's `GAPS.md`. A part no sheet can be drawn for has no
  files. An aicad bug still propagates.
- **The assembly drawing** (spec §12, `write_assembly`; `kernel.drawing_assembly`): the root's (or a node's) sheets
  as `assembly.pdf` (a page a sheet), `assembly.svg` and `.png` for the first sheet and `assembly-<n>.svg`, `.png`
  for the n-th (`assembly_<its path under the root>` for a node: `assembly_left.head`); no DXF (it is an approximate
  picture, not geometry to cut): `--format dxf` alone is refused, and a profile's formats naming no assembly format
  fall back to svg, pdf and png.
- **The index** (spec §14, `index_md`): the fab pack's `drawings/drawings.md`, a row a drawing (its id, number,
  title, sheet, scale, files, its `undimensioned-feature` and `drawing-tolerance` counts and notes) and the assembly
  drawing's sheets."""
import os
import re
from dataclasses import replace
from pathlib import Path

from aicad.drawing.decl import (
    Detail,
    Dim,
    Note,
    Section,
    detail_of,
    refused,
    scale_arg,
    section_of,
)
from aicad.errors import AicadError
from aicad.core.wording import and_list as _and

DIR = "drawings"
FORMATS = ("svg", "pdf", "png", "dxf")
DEFAULT = ("svg", "pdf", "png")  # `aicad drawing`'s, the action's and the MCP tool's; the fab pack writes FORMATS
ASSEMBLY = "assembly"
ASSEMBLY_FORMATS = ("svg", "pdf", "png")
INDEX = "drawings.md"
def left_out(left) -> str:
    """The note on a sheet drawn without some of its declarations (`keep_going`): what was left out."""
    return f"Drawn without {' and '.join(left)}: see GAPS.md"


def formats_for(formats, profile, default=DEFAULT) -> tuple:
    """The formats to write: `formats` as given, else the profile's `[drawing] formats`, else `default`; checked
    (`check_formats`)."""
    if formats is None:
        formats = getattr(profile, "drawing_formats", None) or default
    return check_formats(formats)


def check_formats(formats) -> tuple:
    """`formats` (a list, or a string `svg,pdf`) as a tuple in `FORMATS`' order, refused when empty or unknown."""
    given = [f.strip().lower() for f in (formats.split(",") if isinstance(formats, str) else formats) if f.strip()]
    bad = [f for f in given if f not in FORMATS]
    if bad or not given:
        raise refused(f"a drawing's formats are {', '.join(FORMATS)} (any of them), got {', '.join(bad) or 'none'}")
    return tuple(f for f in FORMATS if f in given)


def _write(path: Path, data: bytes) -> None:
    """`data` into `path` through a temporary file beside it, renamed over it."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError as err:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise AicadError(f"{path}: cannot write the drawing ({err.strerror or err})", code="export-failed") from None


def _unlink(old: Path) -> bool:
    """Remove `old`; whether it was there."""
    try:
        there = old.is_file()
        old.unlink(missing_ok=True)
    except OSError as err:
        raise AicadError(f"{old}: cannot remove the stale drawing ({err.strerror or err})",
                         code="export-failed") from None
    return there


def _remove_stale(folder: Path, stem: str, formats: tuple) -> list[str]:
    """The stem's files of the formats not in `formats` removed; their absolute paths (the reply's `removed`)."""
    return [str((folder / f"{stem}.{fmt}").resolve()) for fmt in FORMATS
            if fmt not in formats and _unlink(folder / f"{stem}.{fmt}")]


def _short(result, path: str) -> str:
    root = result.built.part.path
    return path[len(root) + 1:] if path.startswith(root + ".") else path


def _where(result, source: str) -> str:
    """`source` (`file.py:LINE`) relative to the project root where it is under it, so the pack names no machine."""
    root = getattr(result, "root", None)
    for base in ((Path(root), Path(root).resolve()) if root is not None else ()):
        try:
            return str(Path(source).relative_to(base))
        except ValueError:
            pass
    return source


def _drawn_leniently(result, node, profile, opts: dict):
    """`(Sheet, notes, gap)` for `keep_going` (the module docstring); the Sheet None when none could be drawn. Only a
    refusal its declarations caused is retried: its `drawing()` raising (drawn without any of them), a
    `Dim`'s (without its `Dim`s), a `Section`'s or `Detail`'s (without its sections and details); the note names
    what was left out. Any other refusal (the part's views, its sheet) draws no sheet."""
    from aicad.drawing.kernel.drawing import CAUSE, part_drawing
    from aicad.drawing.kernel.drawing_dims import declarations_as, run_drawing
    from aicad.kernel.shop_frame import shop_frame

    path, short = node.part.path, _short(result, node.part.path)
    fill = f"fix it and check with `aicad drawing --part {short}`"
    try:
        decls = run_drawing(node, shop_frame(node, profile))
    except AicadError as err:
        decls, first, given, left = [], err, [], ["its drawing() declarations"]
    else:
        given, first, left = list(decls), None, []
    while True:
        try:
            with declarations_as(path, [*given, Note(left_out(left))] if left else given):
                drawn, notes = part_drawing(result, path, profile, **opts)
            break
        except AicadError as err:
            first = first or err
            cause = getattr(err, CAUSE, None)
            if cause == "dims" and any(isinstance(d, Dim) for d in given):
                given, left = [d for d in given if not isinstance(d, Dim)], left + ["its declared dimensions"]
            elif cause == "sections" and any(isinstance(d, (Section, Detail)) for d in given):
                given = [d for d in given if not isinstance(d, (Section, Detail))]
                left = left + ["its sections and details"]
            else:
                what = _refusal(result, first) + ("" if err is first else f"; then {_refusal(result, err)}")
                return None, [what], {"what": f"{what}; no sheet drawn", "fill": fill}
    if first is None:
        return drawn, notes, None
    note = f"{_refusal(result, first)}; drawn without {' and '.join(left)}"
    return drawn, [*notes, note], {"what": note, "fill": fill}


def _refusal(result, err) -> str:
    return f"drawing refused ({err.code}): {err.message}" + (f" (at {_where(result, err.source)})" if err.source
                                                             else "")


def write_drawings(result, profile, folder, *, part=None, formats=None, views=None, sections=(), details=(),
                   sheet=None, scale=None, width=None, bom=None, keep_going: bool = False,
                   default=DEFAULT) -> list[dict]:
    """Write the drawings into `folder` (the module docstring) and return a row per sheet: `{"id", "part",
    "designation", "number", "sheet", "scale", "files" (absolute paths, in `FORMATS`' order), "notes", "png" (the
    PNG's bytes, None when not written), "diagnostics" (the sheet's `undimensioned-feature` infos, spec §10, as
    `Diagnostic.to_dict()`, then its `drawing-tolerance` warnings, spec §11)}`, and `"gap"` with `keep_going` for a
    part drawn short. `sections` and
    `details` are `Section`s and `Detail`s or the action's objects (`decl.section_of`, `detail_of`); `bom` is
    `bom_build(result, profile)` where the caller has it."""
    from aicad.core.part import _stage
    from aicad.drawing.dxf import write_dxf
    from aicad.drawing.lint import out_of_tolerance
    from aicad.drawing.pdf import write_pdf
    from aicad.drawing.png import write_png
    from aicad.drawing.svg import write_svg
    from aicad.drawing.kernel.drawing import fields, find_made, part_drawing
    from aicad.drawing.kernel.drawing_section import to_shop
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import shop_frame

    formats = formats_for(formats, profile, default)
    sheet = sheet if sheet is not None else getattr(profile, "drawing_sheet", None)
    projection = getattr(profile, "drawing_projection", "first")
    scale = scale_arg(scale)
    sections = [s if not isinstance(s, dict) else section_of(s) for s in sections or ()]
    details = [d if not isinstance(d, dict) else detail_of(d) for d in details or ()]
    bom = bom if bom is not None else bom_build(result, profile)
    made = [r for r in bom.rows if r.kind == "made"]
    if part is not None:
        paths = [part]
    elif not made:
        if keep_going:  # the fab pack of a model with no made part: no drawings, no refusal
            return []
        raise refused("no made parts to draw: a drawing is of a made part (one with a P row in the BOM), and this "
                      "model's parts are all bought, stock or fasteners")
    elif (sections or details) and len(made) > 1:
        raise refused(f"sections and details are of one part: name it (part=, --part); the made parts: "
                      f"{', '.join(f'{r.id} {bom.members[r.id][0]}' for r in made)}")
    else:
        paths = [bom.members[r.id][0] for r in made]
    folder = Path(folder)
    out = []
    for path in paths:
        node, _, row = find_made(result, path, bom)
        _stage("drawing", node.part)
        frame = shop_frame(node, profile) if sections else None
        opts = {"views": views, "sections": [to_shop(s, frame) for s in sections], "details": details,
                "sheet": sheet, "scale": scale, "bom": bom, "projection": projection}
        gap = None
        if keep_going:
            drawn, notes, gap = _drawn_leniently(result, node, profile, opts)
        else:
            try:
                drawn, notes = part_drawing(result, node.part.path, profile, **opts)
            except AicadError as err:
                if err.path is None:  # #67: a refusal names the part it refuses
                    err.path = node.part.path
                if part is not None or len(paths) == 1:
                    raise
                # #67: a whole-model run carries on past a part it cannot draw, which its row says
                drawn, notes = None, [f"{_refusal(result, err)}; no sheet drawn"]
        if drawn is not None:  # spec §11: a declared dimension measuring outside its own limits
            drawn = replace(drawn, findings=tuple(drawn.findings) + tuple(out_of_tolerance(node.part.path,
                                                                                           drawn.dims)))
        given = fields(result, node, row, bom, profile)
        stem = Path(row.file).stem
        files, png = [], None
        for fmt in formats if drawn is not None else ():
            if fmt == "svg":
                data = write_svg(drawn).encode("utf-8")
            elif fmt == "pdf":
                data = write_pdf(drawn, title=f"{given['number']} {given['title']}")
            elif fmt == "dxf":
                data = write_dxf(drawn).encode("utf-8")
            else:
                data = png = write_png(drawn, width)
            target = (folder / f"{stem}.{fmt}").resolve()
            _write(target, data)
            files.append(str(target))
        removed = _remove_stale(folder, stem, formats if drawn is not None else ())
        got = {"id": row.id, "part": node.part.path, "designation": row.designation, "number": given["number"],
               "sheet": drawn.size if drawn is not None else None, "scale": drawn.scale if drawn is not None else None,
               "files": files, "removed": removed, "notes": list(notes), "png": png,
               "diagnostics": [d.to_dict() for d in drawn.findings] if drawn is not None else []}
        if gap is not None:
            got["gap"] = gap
        out.append(got)
    return out


def write_sheets(sheets, folder, stem: str, formats, *, title: str, width=None) -> tuple:
    """A drawing's `sheets` in `folder`, in those of `ASSEMBLY_FORMATS` that `formats` names: `<stem>.pdf` (a page a
    sheet, `title` its title), `<stem>.svg` and `.png` for the first and `<stem>-<n>` for the n-th, the PNG `width` px
    across. The stem's sheets and formats not written now are removed. `(files, removed, png)`: the paths written and
    removed, and the first sheet's PNG bytes (None when not written)."""
    from aicad.drawing.pdf import write_pdf
    from aicad.drawing.png import write_png
    from aicad.drawing.svg import write_svg

    folder = Path(folder)
    files, png = [], None
    for fmt in (f for f in ASSEMBLY_FORMATS if f in formats):
        if fmt == "pdf":
            target = (folder / f"{stem}.pdf").resolve()
            _write(target, write_pdf(list(sheets), title=title))
            files.append(str(target))
            continue
        for i, sh in enumerate(sheets):
            data = write_svg(sh).encode("utf-8") if fmt == "svg" else write_png(sh, width)
            png = data if fmt == "png" and i == 0 else png
            target = (folder / (f"{stem}.{fmt}" if i == 0 else f"{stem}-{i + 1}.{fmt}")).resolve()
            _write(target, data)
            files.append(str(target))
    pages = re.compile(rf"{re.escape(stem)}-(\d+)\.(svg|png)")
    removed = []
    for old in sorted(folder.glob(f"{stem}*")) if folder.is_dir() else ():  # the sheets and formats not written now
        m = pages.fullmatch(old.name)
        if ((m and (int(m.group(1)) > len(sheets) or m.group(2) not in formats)) or
                (old.name in {f"{stem}.{f}" for f in ASSEMBLY_FORMATS if f not in formats})) and _unlink(old):
            removed.append(str(old.resolve()))
    return files, removed, png


def write_assembly(result, profile, folder, *, path=None, formats=None, sheet=None, scale=None, width=None,
                   bom=None, default=DEFAULT) -> dict:
    """Write the assembly drawing of the root, or of the node at `path`, into `folder` (the module docstring) and
    return its row, shaped as `write_drawings`' (`"id"` is `ASM`), with `"sheets"` its count; the formats as there,
    less `dxf`. Given `formats` naming none of `ASSEMBLY_FORMATS` (`--format dxf`) are refused (`bad-drawing-args`);
    the profile's or the default's naming none (the fab pack under `formats = ["dxf"]`) fall back to all three, and
    a note says so."""
    from aicad.drawing.kernel.drawing_assembly import assembly_drawing, find_node, identity
    from aicad.kernel.shop_frame import file_label

    given = formats is not None
    formats = formats_for(formats, profile, default)
    fell_back = []
    if not any(f in ASSEMBLY_FORMATS for f in formats):
        if given:
            raise refused(f"the assembly drawing is written as {', '.join(ASSEMBLY_FORMATS)}: got "
                          f"{', '.join(formats)} (a DXF holds a part's views at 1:1 for CAM, and the assembly "
                          f"drawing is an approximate picture, not geometry to cut)")
        fell_back = [f"the [drawing] formats ({', '.join(formats)}) name no assembly format: written as "
                     f"{', '.join(ASSEMBLY_FORMATS)}"]
        formats = ASSEMBLY_FORMATS
    scale = scale_arg(scale)
    node = find_node(result, path)
    root = node is result.built
    got, notes = assembly_drawing(result, profile, path=None if root else path, bom=bom, sheet=sheet, scale=scale,
                                  projection=getattr(profile, "drawing_projection", "first"))
    stem = ASSEMBLY if root else f"{ASSEMBLY}_{file_label(_short(result, node.part.path))}"
    title, number = identity(result, node)
    files, removed, png = write_sheets(got, folder, stem, formats, title=f"{number} {title}", width=width)
    first = got[0]
    return {"id": "ASM", "part": node.part.path, "designation": title, "number": number, "sheet": first.size,
            "scale": first.scale, "sheets": len(got), "files": files, "removed": removed,
            "notes": [*fell_back, *notes], "png": png,
            "diagnostics": []}


def written_formats(rows) -> tuple:
    """The formats the rows' files were written in, in `FORMATS`' order."""
    got = {Path(f).suffix.lstrip(".") for r in rows for f in r.get("files", ())}
    return tuple(f for f in FORMATS if f in got)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def index_md(root_path: str, drawings: list, assembly: dict | None, assembly_gap: str | None = None) -> str:
    """`drawings/drawings.md` (spec §14): a row per part drawing (`write_drawings`' rows), then the assembly
    drawing's sheets (`write_assembly`'s row, or what stopped it)."""
    def files(row) -> str:
        return ", ".join(f"`{Path(f).name}`" for f in row["files"]) or "none (see GAPS.md)"

    def count(row, code) -> int:
        return sum(1 for f in row.get("diagnostics", ()) if f["code"] == code)

    written = written_formats(drawings)
    sheet_fmts = [f.upper() for f in FORMATS if f in written and f != "dxf"]
    what = []
    if sheet_fmts:
        what.append(f"the {_and(sheet_fmts)} {'is' if len(sheet_fmts) == 1 else 'are'} the sheet")
    if "dxf" in written:
        what.append("the DXF holds its views at 1:1 in model mm, the plan view's origin at the shop origin, as the "
                    "STEP in `parts/` is")
    formats_line = (f"Written as {_and([f.upper() for f in FORMATS if f in written])}: "
                    f"{'; '.join(what)}." if written else "No drawing files were written.")
    lines = [f"# Drawings of {root_path}", "",
             "One drawing per made part (a BOM P row, drawn from its first instance), named like its file in "
             "`parts/`: its views in its shop frame, its dimensions and callouts, the title block (`aicad help "
             f"drawing`). {formats_line} Dimensioned automatically: the overall size, holes, pockets, fillets and "
             "chamfers, a body's walls and steps (each solid's faces by ordinates, a cylinder by its diameter), "
             "external threads; a sheet part adds its flat pattern, a welded tube names its cope templates. "
             "`undimensioned` counts the features the sheet neither locates nor sizes, `body` is 1 where the body "
             "joins solids whose steps neither a `Dim` nor a placed ordinate gives, `tolerance` "
             "counts the dimensions that measure outside their own limits; each is a line in `GAPS.md`.", "",
             "| drawing | number | title | sheet | scale | files | undimensioned | body | tolerance | notes |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for d in drawings:
        lines.append(f"| {d['id']} | `{d['number']}` | {_cell(d['designation'])} | {d['sheet'] or '-'} | "
                     f"{d['scale'] or '-'} | {files(d)} | {count(d, 'undimensioned-feature')} | "
                     f"{count(d, 'undimensioned-body')} | {count(d, 'drawing-tolerance')} | {_cell('; '.join(d['notes'])) or '-'} |")
    if not drawings:
        lines.append("| - | - | no made part | - | - | - | - | - | - | - |")
    lines += ["", "## Assembly", ""]
    if assembly is None:
        lines.append(f"No assembly drawing: {assembly_gap or 'none was drawn'} (a line in `GAPS.md`).")
    else:
        n = assembly["sheets"]
        got = written_formats([assembly])
        pages = [f.upper() for f in ("svg", "png") if f in got]
        how = " ".join((["The PDF has a page a sheet."] if "pdf" in got else []) +
                       ([f"The {' and '.join(pages)} of sheet n {'are' if len(pages) > 1 else 'is'} `assembly-n`."]
                        if pages and n > 1 else []))
        lines.append(f"`{assembly['number']}` {assembly['designation']}: {n} sheet{'s' if n > 1 else ''}, "
                     f"{assembly['sheet']} {assembly['scale']}: the assembly as built in iso (polygonal HLR, "
                     f"approximate), a balloon on each BOM row in view, the BOM table above the title block"
                     f"{', continued on the next sheets' if n > 1 else ''}.{' ' + how if how else ''}")
        lines += ["", f"Files: {files(assembly)}."]
        if assembly["notes"]:
            lines += ["", "Notes:", *(f"- {_cell(x)}" for x in assembly["notes"])]
    return "\n".join(lines) + "\n"
