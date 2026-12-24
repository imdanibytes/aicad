"""Writing the wiring diagram (W5 spec §5, `aicad.kits.wiring.wiring_drawing`): `aicad drawing --wiring`, the `drawing` action's
`wiring`, and the fab pack's `drawings/wiring.svg` and `.pdf`. Kernel (it reads the build's root and its landings,
`electrics.landing.landings_for`, as `wiring_ok` does).

- Files: `wiring.pdf` (a page a sheet), `wiring.svg` and `.png` for the first sheet and `wiring-<n>.svg`, `.png` for
  the n-th (`drawing_export.write_sheets`); a sheet or format not written now is
  removed, so the folder never holds a stale sheet. No DXF (a diagram is no geometry to cut): `formats` naming none of
  svg, pdf and png is refused (`bad-drawing-args`).
- The title block: `Wiring diagram`, number `<root>-WIR`, the revision (the project's git sha) and the aicad
  version, as the shop drawings'.
- A model with no cable that lands a core has no diagram: refused (`bad-drawing-args`), and the fab pack writes
  none."""
from aicad.drawing.decl import refused
from aicad.drawing.kernel.drawing_export import ASSEMBLY_FORMATS as FORMATS

STEM = "wiring"
PNG_WIDTH = 3200  # px across an A3: its 2.5mm pin text legible


def wiring_diagram(result):
    """The build's `Diagram` (`aicad.kits.wiring.wiring_drawing.diagram`) from its root's landings, its title block filled."""
    from aicad.kits.wiring.wiring_drawing import diagram
    from aicad.drawing.kernel.drawing import made_from
    from aicad.kits.wiring.landing import landings_for

    root = result.built.part
    landed = landings_for(root)
    if not any(ld.landed or ld.unmodelled for ld in landed):
        raise refused("no wiring to draw: no cable below the root lands a core on a pin (a port's pins=, or its "
                      "Power to derive them from; aicad help wiring)")
    return diagram(root, landed, made_from(result))


def write_wiring(result, folder, *, formats=None, width=None, keep_going: bool = False) -> dict | None:
    """Write the wiring diagram into `folder` (the module docstring) and return its row, shaped as
    `drawing_export.write_assembly`'s: `{"id": "WIR", "part", "designation", "number", "sheet", "scale", "sheets",
    "files", "removed", "notes", "png" (the first sheet's PNG bytes, None when not written), "diagnostics"}`. With
    `keep_going` (the fab pack's), a model with no landed wiring writes nothing and returns None."""
    from aicad.drawing.kernel.drawing_export import check_formats, write_sheets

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
    files, removed, png = write_sheets(d.sheets, folder, STEM, formats, title=f"{number} Wiring diagram",
                                       width=width or PNG_WIDTH)
    columns = "; ".join(f"{label}: {', '.join(boxes)}" for label, boxes in d.stages)
    return {"id": "WIR", "part": result.built.part.path, "designation": "wiring diagram", "number": number,
            "sheet": first.size, "scale": "none", "sheets": len(d.sheets), "files": files, "removed": removed,
            "notes": [f"{len(d.dests)} destination labels; columns: {columns}"], "png": png, "diagnostics": []}
