"""The board lints, on each `board` part's body as modelled (`local_body`): a sheet-goods panel (plywood, OSB, MDF, a
cladding sheet) cut from a sheet a merchant sells (`aicad.kits.framing.board_rules`).

A framing kit `SheetPanel` (`aicad.kits.framing.sheet`) is read from what the kit placed: its product (its timber card
spec's, or its `product`), its thickness, its cut size (its `length` along its grain by its `width`: the rectangle it
is cut from), its outline and openings. Any other board part is read from its body: its thickness its smallest extent
in its own axes, its cut size the other two (the longer its length), its product its material.

- `board-stock` (info): the sheet it is cut from, its thickness, its cut size, its cut-outs (a raked or shaped
  outline, openings, a body smaller than its box) and its mass.
- `board-size` (warning): a cut size no sheet sold holds (`sheets_for`: `[board] sheets`, else its product's own
  sheet, else `board_rules.SHEETS`), turned across the sheet only where it may (`SheetPanel.grain`)."""
from aicad.kits.wood import guillotine
from aicad.kits.framing import board_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import volume
from aicad.core.part_fields import optional
from aicad.kernel.lint_common import call_source as _source

CODES = ("board-stock", "board-size")  # the process registry's interface (`aicad.process.Process.lints_module`)


def sheets_for(part, profile) -> tuple:
    """The sheet sizes `part` is nested on and bought as, `(length, width)` mm each: the project's `[board] sheets`,
    else its spec's own sheet (the timber card's plywood and OSB), else `board_rules.SHEETS`."""
    own = profile.settings("board").sheets if profile is not None else None
    if own is not None:
        return guillotine.sizes_of((a.value, b.value) for a, b in own)
    spec = optional(part, "spec")
    sheet = getattr(spec, "sheet", None)
    if sheet is not None:
        return guillotine.sizes_of([(sheet[0].value, sheet[1].value)])
    return guillotine.sizes_of(rules.SHEETS)


def kerf_of(profile) -> float:
    return profile.settings("board").kerf.value if profile is not None else rules.KERF


def describe(part, shape, profile, density: float | None = None) -> dict:
    """What a board part is cut from: `product` (words), `thickness`, `length` and `width` (mm: its cut size, the
    length along its grain), `turns` (whether the cut list may turn it across the sheet), `cutouts` (words, "" for a
    plain rectangle), `openings` (a count), `shaped` (cut to an outline), `area` (m², its face) and `mass` (g, None
    with no density)."""
    from aicad.kits.wood.kernel.wood_lints import extents
    from aicad.kits.framing import SheetPanel
    from aicad.process import material_of

    vol = volume(shape)
    if isinstance(part, SheetPanel):
        t, w, L = part.thickness.value, part.width.value, part.length.value
        product = part.product or (part.spec.label if part.spec is not None else None)
        openings, shaped = len(part.openings), bool(part.outline)
        turns = not part.grain
    else:
        t, w, L = sorted(extents(shape))
        openings, shaped = 0, vol < t * w * L * (1 - 1e-4)
        turns = not optional(part, "grain")
        product = None
    if product is None:
        name = material_of(part, profile).value
        product = f"{t:.4g}mm {name}" if isinstance(name, str) else f"{t:.4g}mm sheet"
    words = []
    if shaped:
        words.append(f"cut to its outline ({len(part.outline)} sides)" if isinstance(part, SheetPanel) and part.outline
                     else "cut to shape")
    if openings:
        words.append(f"{openings} opening{'s' if openings > 1 else ''} cut out")
    return {"product": product, "thickness": t, "length": L, "width": w, "turns": turns, "cutouts": ", ".join(words),
            "openings": openings, "shaped": shaped, "area": vol / t / 1e6,
            "mass": vol * density / 1000 if density else None}


def size_text(d: dict) -> str:
    """`2250 x 1130mm`: the cut size, its length along its grain first."""
    return f"{d['length']:.0f} x {d['width']:.0f}mm"


def _density(part, profile):
    from aicad.process import material_density, material_of

    name = material_of(part, profile).value
    got = material_density(name, profile) if isinstance(name, str) else None
    return got.value if got is not None else None


def _stock(shape, part, names, sources, profile) -> list[Diagnostic]:
    d = describe(part, shape, profile, _density(part, profile))
    cut = f"; {d['cutouts']}" if d["cutouts"] else ""
    weight = f"; {d['mass'] / 1000:.2f}kg" if d["mass"] is not None else ""
    grain = "" if d["turns"] else ", its grain along the sheet's"
    return [Diagnostic(INFO, "board-stock", part.path,
                       f"{part.path}: {d['product']}, cut {size_text(d)}{grain}{cut}{weight} (boards.md)",
                       source=_source(part), measured=size_text(d), expected=d["product"])]


def _size(shape, part, names, sources, profile) -> list[Diagnostic]:
    d = describe(part, shape, profile)
    sizes = sheets_for(part, profile)
    if any(guillotine.fits_sheet(d["length"], d["width"], d["turns"], s) for s in sizes):
        return []
    sold = ", ".join(f"{a:g} x {b:g}" for a, b in sizes)
    how = "" if d["turns"] else " with its grain along the sheet"
    return [Diagnostic(WARNING, "board-size", part.path,
                       f"{part.path}: {size_text(d)} is bigger than every sheet sold ({sold}mm){how}: split it into "
                       f"pieces that meet over a member, or allow('board-size', reason=...) naming the larger sheet "
                       f"([board] sheets)", source=_source(part), measured=size_text(d), expected=f"<= {sold}mm")]


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`."""
    return {"board-stock": _stock, "board-size": _size}[code]


def blank(node, frame, text: str, material: str, profile) -> str:
    """A board's BOM blank (`aicad.process.Process.blank`): the sheet it is cut from and its cut size (boards.md)."""
    d = describe(node.part, node.local_body.shape, profile)
    return f"{size_text(d)}, cut from {d['product']} sheet (boards.md)"
