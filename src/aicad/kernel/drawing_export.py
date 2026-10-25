"""Writing drawings (M9 spec §6): each made part's sheet (`kernel.drawing.part_drawing`) as SVG, PDF and PNG files
under a `drawings/` folder, named by BOM id as the fab pack names part files (`<id>-<label>`, the stem of the row's
`file`: `P18-left`, `P19-brackets_l_0`). The `drawing` action, `aicad drawing` and the fab pack's `drawings/` all
write through `write_drawings`. Kernel.

- One part (`part=`, its path full or under the root's name) or every made row, one sheet each from the row's first
  instance (`Bom.members[id][0]`). A part that is no made part is refused with the made parts listed
  (`find_made`). Sections and details are of one part, so they need `part=` when the model has several made parts.
- Before each part, the progress hook (`core.part.on_stage`, stage `drawing`) names it, so a time limit says which
  drawing was running, as a build's stages do.
- `formats`: any of `svg`, `pdf` and `png`; the PDF carries the title `<number> <title>` (`/Title`), the PNG is
  `width` px across (the writer's default size when None). A file that cannot be written is `export-failed`."""
from pathlib import Path

from aicad.drawing.decl import detail_of, refused, section_of
from aicad.errors import AicadError

DIR = "drawings"
FORMATS = ("svg", "pdf", "png")


def check_formats(formats) -> tuple:
    """`formats` (a list, or a string `svg,pdf`) as a tuple in `FORMATS`' order, refused when empty or unknown."""
    given = [f.strip().lower() for f in (formats.split(",") if isinstance(formats, str) else formats) if f.strip()]
    bad = [f for f in given if f not in FORMATS]
    if bad or not given:
        raise refused(f"a drawing's formats are {', '.join(FORMATS)} (any of them), got {', '.join(bad) or 'none'}")
    return tuple(f for f in FORMATS if f in given)


def _write(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError as err:
        raise AicadError(f"{path}: cannot write the drawing ({err.strerror or err})", code="export-failed") from None


def write_drawings(result, profile, folder, *, part=None, formats=FORMATS, views=None, sections=(), details=(),
                   sheet=None, scale=None, width=None, bom=None) -> list[dict]:
    """Write the drawings into `folder` (the module docstring) and return a row per sheet: `{"id", "part",
    "designation", "number", "sheet", "scale", "files" (absolute paths, in `FORMATS`' order), "notes", "png" (the
    PNG's bytes, None when not written)}`. `sections` and `details` are `Section`s and `Detail`s or the action's
    objects (`decl.section_of`, `detail_of`); `bom` is `bom_build(result, profile)` where the caller has it."""
    from aicad.core.part import _stage
    from aicad.drawing.pdf import write_pdf
    from aicad.drawing.png import write_png
    from aicad.drawing.svg import write_svg
    from aicad.kernel.drawing import fields, find_made, part_drawing
    from aicad.kernel.fab_bom import bom_build

    formats = check_formats(formats)
    sections = [s if not isinstance(s, dict) else section_of(s) for s in sections or ()]
    details = [d if not isinstance(d, dict) else detail_of(d) for d in details or ()]
    bom = bom if bom is not None else bom_build(result, profile)
    made = [r for r in bom.rows if r.kind == "made"]
    if part is not None:
        paths = [part]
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
        drawn, notes = part_drawing(result, node.part.path, profile, views=views, sections=sections, details=details,
                                    sheet=sheet, scale=scale, bom=bom)
        given = fields(result, node, row, bom, profile)
        stem = Path(row.file).stem
        files, png = [], None
        for fmt in formats:
            if fmt == "svg":
                data = write_svg(drawn).encode("utf-8")
            elif fmt == "pdf":
                data = write_pdf(drawn, title=f"{given['number']} {given['title']}")
            else:
                data = png = write_png(drawn, width)
            target = (folder / f"{stem}.{fmt}").resolve()
            _write(target, data)
            files.append(str(target))
        out.append({"id": row.id, "part": node.part.path, "designation": row.designation, "number": given["number"],
                    "sheet": drawn.size, "scale": drawn.scale, "files": files, "notes": list(notes), "png": png})
    return out
