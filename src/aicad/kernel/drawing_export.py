"""Writing drawings (M9 spec §6): each made part's sheet (`kernel.drawing.part_drawing`) as SVG, PDF and PNG files
under a `drawings/` folder, named by BOM id as the fab pack names part files (`<id>-<label>`, the stem of the row's
`file`: `P18-left`, `P19-brackets_l_0`). The `drawing` action, `aicad drawing` and the fab pack's `drawings/` all
write through `write_drawings`. Kernel.

- One part (`part=`, its path full or under the root's name) or every made row, one sheet each from the row's first
  instance (`Bom.members[id][0]`). A part that is no made part is refused with the made parts listed
  (`find_made`); a model with no made part is refused (`bad-drawing-args`: nothing to draw; the fab pack's
  `keep_going` writes none). Sections and details
  are of one part, so they need `part=` when the model has several made parts. Given sections are in the part's own
  axes and coordinates, turned into its shop frame (`drawing_section.to_shop`), as `drawing()`'s are.
- Before each part, the progress hook (`core.part.on_stage`, stage `drawing`) names it, so a time limit says which
  drawing was running, as a build's stages do.
- `formats`: any of `svg`, `pdf` and `png`; the PDF carries the title `<number> <title>` (`/Title`), the PNG is
  `width` px across (the writer's default size when None). Each file is written to a temporary name beside it and
  renamed over it (a reader never sees half a file), and the stem's files of the formats not asked for are removed,
  so the folder never holds a stale sheet beside a new one. A file that cannot be written is `export-failed`.
- `scale`: an ISO 5455 scale, `"1:2"`, a number, or a decimal string (`"0.5"`, `decl.scale_arg`).
- **`keep_going`** (the fab pack's): a part whose drawing is refused (an `AicadError`: its `drawing()` raising, a
  refused `Dim`, `Section` or `Detail`) does not stop the others. Its sheet is drawn again with fewer of its
  declarations (without its `Dim`s, then without its sections and details as well, its notes and `Auto` kept; the
  automatic dimensions stay), a note on the sheet saying what was left out; the row carries `"gap"` (`{"what",
  "fill"}`) for the pack's `GAPS.md`. A part no sheet can be drawn for has no files. An aicad bug still
  propagates."""
import os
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

DIR = "drawings"
FORMATS = ("svg", "pdf", "png")
LEFT_OUT = "Declared dimensions left out: see GAPS.md"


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


def _remove_stale(folder: Path, stem: str, formats: tuple) -> None:
    for fmt in FORMATS:
        if fmt not in formats:
            old = folder / f"{stem}.{fmt}"
            try:
                old.unlink(missing_ok=True)
            except OSError as err:
                raise AicadError(f"{old}: cannot remove the stale drawing ({err.strerror or err})",
                                 code="export-failed") from None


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
    """`(Sheet, notes, gap)` for `keep_going` (the module docstring); the Sheet None when none could be drawn."""
    from aicad.kernel.drawing import part_drawing
    from aicad.kernel.drawing_dims import declarations_as, run_drawing
    from aicad.kernel.shop_frame import shop_frame

    path, short = node.part.path, _short(result, node.part.path)
    try:
        decls = run_drawing(node, shop_frame(node, profile))
        failed = None
    except AicadError as err:
        decls, failed = [], err
    if failed is None:
        try:
            with declarations_as(path, decls):
                drawn, notes = part_drawing(result, path, profile, **opts)
            return drawn, notes, None
        except AicadError as err:
            failed = err
    what = f"drawing refused ({failed.code}): {failed.message}" + (f" (at {_where(result, failed.source)})"
                                                                     if failed.source else "")
    fill = f"fix it and check with `aicad drawing --part {short}`"
    kept = [d for d in decls if not isinstance(d, Dim)]
    tries = [(kept, "without its declared dimensions"),
             ([d for d in kept if not isinstance(d, (Section, Detail))],
              "without its declared dimensions, sections and details")]
    if not decls:
        tries = [([], "without its drawing() declarations")]
    for given, left in tries:
        try:
            with declarations_as(path, [*given, Note(LEFT_OUT)]):
                drawn, notes = part_drawing(result, path, profile, **opts)
            note = f"{what}; drawn {left}"
            return drawn, [*notes, note], {"what": note, "fill": fill}
        except AicadError:
            continue
    return None, [what], {"what": f"{what}; no sheet drawn", "fill": fill}


def write_drawings(result, profile, folder, *, part=None, formats=FORMATS, views=None, sections=(), details=(),
                   sheet=None, scale=None, width=None, bom=None, keep_going: bool = False) -> list[dict]:
    """Write the drawings into `folder` (the module docstring) and return a row per sheet: `{"id", "part",
    "designation", "number", "sheet", "scale", "files" (absolute paths, in `FORMATS`' order), "notes", "png" (the
    PNG's bytes, None when not written), "diagnostics" (the sheet's `undimensioned-feature` infos, spec §10, as
    `Diagnostic.to_dict()`)}`, and `"gap"` with `keep_going` for a part drawn short. `sections` and
    `details` are `Section`s and `Detail`s or the action's objects (`decl.section_of`, `detail_of`); `bom` is
    `bom_build(result, profile)` where the caller has it."""
    from aicad.core.part import _stage
    from aicad.drawing.pdf import write_pdf
    from aicad.drawing.png import write_png
    from aicad.drawing.svg import write_svg
    from aicad.kernel.drawing import fields, find_made, part_drawing
    from aicad.kernel.drawing_section import to_shop
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import shop_frame

    formats = check_formats(formats)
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
                "sheet": sheet, "scale": scale, "bom": bom}
        gap = None
        if keep_going:
            drawn, notes, gap = _drawn_leniently(result, node, profile, opts)
        else:
            drawn, notes = part_drawing(result, node.part.path, profile, **opts)
        given = fields(result, node, row, bom, profile)
        stem = Path(row.file).stem
        files, png = [], None
        for fmt in formats if drawn is not None else ():
            if fmt == "svg":
                data = write_svg(drawn).encode("utf-8")
            elif fmt == "pdf":
                data = write_pdf(drawn, title=f"{given['number']} {given['title']}")
            else:
                data = png = write_png(drawn, width)
            target = (folder / f"{stem}.{fmt}").resolve()
            _write(target, data)
            files.append(str(target))
        _remove_stale(folder, stem, formats if drawn is not None else ())
        got = {"id": row.id, "part": node.part.path, "designation": row.designation, "number": given["number"],
               "sheet": drawn.size if drawn is not None else None, "scale": drawn.scale if drawn is not None else None,
               "files": files, "notes": list(notes), "png": png,
               "diagnostics": [d.to_dict() for d in drawn.findings] if drawn is not None else []}
        if gap is not None:
            got["gap"] = gap
        out.append(got)
    return out
