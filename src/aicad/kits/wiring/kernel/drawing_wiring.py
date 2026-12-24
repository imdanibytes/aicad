"""Writing the wiring diagram (W5 spec §5, `aicad.kits.wiring.wiring_drawing`): `aicad drawing --wiring`, the `drawing` action's
`wiring`, and the fab pack's `drawings/wiring.svg` and `.pdf`. Kernel (it reads the build's root and its landings,
`electrics.landing.landings_for`, as `wiring_ok` does).

- Files: `wiring.pdf` (a page a sheet), `wiring.svg` and `.png` for the first sheet and `wiring-<n>.svg`, `.png` for
  the n-th, each written through a temporary file (`drawing_export._write`); a sheet or format not written now is
  removed, so the folder never holds a stale sheet. No DXF (a diagram is no geometry to cut): `formats` naming none of
  svg, pdf and png is refused (`bad-drawing-args`).
- The title block: `Wiring diagram`, number `<root>-WIR`, the revision (the project's git sha) and the aicad
  version, as the shop drawings'.
- A model with no cable that lands a core has no diagram: refused (`bad-drawing-args`), and the fab pack writes
  none."""
import re
from pathlib import Path

from aicad.drawing.decl import refused

STEM = "wiring"
FORMATS = ("svg", "pdf", "png")
PNG_WIDTH = 3200  # px across an A3: its 2.5mm pin text legible


def wiring_diagram(result):
    """The build's `Diagram` (`aicad.kits.wiring.wiring_drawing.diagram`) from its root's landings, its title block filled."""
    from aicad.kits.wiring.wiring_drawing import diagram
    from aicad.drawing.kernel.drawing import revision
    from aicad.kernel.fab_export import _version
    from aicad.kits.wiring.landing import landings_for

    root = result.built.part
    landed = landings_for(root)
    if not any(ld.landed or ld.unmodelled for ld in landed):
        raise refused("no wiring to draw: no cable below the root lands a core on a pin (a port's pins=, or its "
                      "Power to derive them from; aicad help wiring)")
    return diagram(root, landed, {"revision": revision(getattr(result, "root", None)),
                                  "version": f"aicad {_version()}"})


def write_wiring(result, folder, *, formats=None, width=None, keep_going: bool = False) -> dict | None:
    """Write the wiring diagram into `folder` (the module docstring) and return its row, shaped as
    `drawing_export.write_assembly`'s: `{"id": "WIR", "part", "designation", "number", "sheet", "scale", "sheets",
    "files", "removed", "notes", "png" (the first sheet's PNG bytes, None when not written), "diagnostics"}`. With
    `keep_going` (the fab pack's), a model with no landed wiring writes nothing and returns None."""
    from aicad.drawing.pdf import write_pdf
    from aicad.drawing.png import write_png
    from aicad.drawing.svg import write_svg
    from aicad.drawing.kernel.drawing_export import _unlink, _write, check_formats

    formats = FORMATS if formats is None else check_formats(formats)
    if not any(f in FORMATS for f in formats):
        raise refused(f"the wiring diagram is written as {', '.join(FORMATS)}: got {', '.join(formats)} (a DXF holds "
                      f"a part's views for CAM; a diagram is no geometry to cut)")
    from aicad.kits.wiring.landing import landings_for

    if keep_going and not any(ld.landed or ld.unmodelled for ld in landings_for(result.built.part)):
        return None
    d = wiring_diagram(result)
    first = d.sheets[0]
    number = f"{result.built.part.path}-WIR"
    folder = Path(folder)
    files, png = [], None
    for fmt in (f for f in FORMATS if f in formats):
        if fmt == "pdf":
            target = (folder / f"{STEM}.pdf").resolve()
            _write(target, write_pdf(list(d.sheets), title=f"{number} Wiring diagram"))
            files.append(str(target))
            continue
        for i, sh in enumerate(d.sheets):
            data = write_svg(sh).encode("utf-8") if fmt == "svg" else write_png(sh, width or PNG_WIDTH)
            png = data if fmt == "png" and i == 0 else png
            target = (folder / (f"{STEM}.{fmt}" if i == 0 else f"{STEM}-{i + 1}.{fmt}")).resolve()
            _write(target, data)
            files.append(str(target))
    pages = re.compile(rf"{STEM}-(\d+)\.(svg|png)")
    removed = []
    for old in sorted(folder.glob(f"{STEM}*")) if folder.is_dir() else ():
        m = pages.fullmatch(old.name)
        if ((m and (int(m.group(1)) > len(d.sheets) or m.group(2) not in formats)) or
                old.name in {f"{STEM}.{f}" for f in FORMATS if f not in formats}) and _unlink(old):
            removed.append(str(old.resolve()))
    columns = "; ".join(f"{label}: {', '.join(boxes)}" for label, boxes in d.stages)
    return {"id": "WIR", "part": result.built.part.path, "designation": "wiring diagram", "number": number,
            "sheet": first.size, "scale": "none", "sheets": len(d.sheets), "files": files, "removed": removed,
            "notes": [f"{len(d.dests)} destination labels; columns: {columns}"], "png": png, "diagnostics": []}
