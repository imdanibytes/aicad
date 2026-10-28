"""The solid-wood lints, on each `wood` part's body as modelled (`local_body`): its own box read as a board, its
grain along its declared `grain` axis or its longest (`aicad.wood_rules`).

- `wood-stock` (info): the board: its species and how it was sawn, its finished thickness, width and length (the
  length along its grain), the thinnest hardwood quarter that dresses to its thickness, the boards it is glued up
  from, its board feet with the cut list's allowances, its seasonal movement across its width and in its thickness,
  and the cup each of its boards takes over the year (`rules.cup`: a flatsawn board's; quartersawn and riftsawn
  none).
- `wood-blank` (warning): no one board gives it: thicker than the thickest quarter dresses to, or wider than the
  widest board (`WIDEST_BOARD`) with `boards = 1`.
- `wood-grain` (warning): its declared grain runs across its length (its longest extent 3 times or more its extent
  along the grain): short grain, it snaps along the grain.
- `wood-cup` (warning): each of its boards cups more than `rules.CUP_LIMIT` (1mm) over the year and nothing holds it
  flat: a `wood.movement` check naming the part as its board (its breadboards, buttons or battens `held_by`) does,
  and the build drops the warning once the checks have declared (`held_flat`).

A part of a material aicad has no movement for (not in `SPECIES`) is named as such in `wood-stock`; an engineered
sheet (plywood, MDF) is read as a sheet: its thickness and outline, no quarter and no movement."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad import wood_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic

CODES = ("wood-stock", "wood-blank", "wood-grain", "wood-cup")  # the process registry's interface (`Process.lints_module`)
SHORT_GRAIN = 3.0  # a part's longest extent over its extent along a declared grain at or above which it is short grain
_AXES = "xyz"


def extents(shape) -> tuple[float, float, float]:
    """The body's own box sizes along x, y and z (mm), from its tight box."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z())


def describe(part, shape, profile) -> dict:
    """The board `part` is, as the lints, the checks and the cut list read it: `material`, `species` (a
    `rules.Species`, or None), `sawn`, `grain` (its own axis index), `declared` (whether `grain` was), `extents`,
    `thickness`, `width`, `length` (mm: across the grain the thinner and the wider, along it), `width_axis`,
    `thickness_axis`, `boards`, `quarter` (`rules.quarter_for`, None for a sheet or a blank no quarter gives),
    `board_feet` (with the allowances; None for a sheet), `moves` and `moves_t` (`(shrink, swell)` of its width and
    of its thickness, mm, or None), and `cup` (mm, the cup of each of its `boards` boards, of width / boards, over the
    year's swing: `rules.cup`; None for a sheet or a wood with no movement data)."""
    from aicad.process import material_of

    material = material_of(part, profile).value
    sp = rules.species(material if isinstance(material, str) else None)
    ext = extents(shape)
    grain, declared = rules.grain_axis(part, ext)
    width_axis, thickness_axis = rules.axes_across(grain, ext)
    sawn, boards = rules.sawn_of(part), rules.boards_of(part)
    d = {"material": material, "species": sp, "sawn": sawn, "grain": grain, "declared": declared, "extents": ext,
         "thickness": ext[thickness_axis], "width": ext[width_axis], "length": ext[grain], "width_axis": width_axis,
         "thickness_axis": thickness_axis, "boards": boards, "quarter": None, "board_feet": None, "moves": None,
         "moves_t": None, "cup": None}
    if sp is not None and sp.stable:
        return d
    d["quarter"] = rules.quarter_for(d["thickness"])
    if d["quarter"] is not None:
        rough_w = d["width"] + boards * rules.WIDTH_ALLOWANCE
        d["board_feet"] = rules.board_feet(d["quarter"][1], rough_w, d["length"] + rules.LENGTH_ALLOWANCE)
    if sp is not None:
        season = rules.season(profile)
        shrink, swell = season.strains(rules.coefficient(sp, sawn, "width"))
        d["moves"] = (d["width"] * shrink, d["width"] * swell)
        shrink, swell = season.strains(rules.coefficient(sp, sawn, "thickness"))
        d["moves_t"] = (d["thickness"] * shrink, d["thickness"] * swell)
        if d["width"] > 0 and d["thickness"] > 0:
            d["cup"] = rules.cup(sp, sawn, d["width"] / boards, d["thickness"], season.swing)
    return d


def size_text(d: dict) -> str:
    """`25 x 900 x 1650mm`: thickness x width x length (along the grain)."""
    return f"{d['thickness']:.4g} x {d['width']:.4g} x {d['length']:.4g}mm"


def what_text(d: dict) -> str:
    """`white oak, quartersawn`, or the material's name for a wood aicad has no movement for."""
    sp = d["species"]
    if sp is None:
        return f"{d['material']} (no movement data: not one of aicad.wood_rules.SPECIES)"
    if sp.stable:
        return sp.title
    return f"{sp.title}, {d['sawn']}sawn"


def stock_text(d: dict) -> str:
    """`from 5/4 (dresses to 27mm), 5 boards glued up, 9.6 bd ft`, or a sheet's / no quarter's words."""
    sp = d["species"]
    if sp is not None and sp.stable:
        return f"cut from {d['thickness']:.3g}mm sheet"
    q = d["quarter"]
    if q is None:
        return f"thicker than {rules.QUARTERS[-1][0]} dresses to ({rules.QUARTERS[-1][2]:.0f}mm): glued up or laminated"
    glued = f", {d['boards']} boards edge-glued" if d["boards"] > 1 else ""
    return f"from {q[0]} (dresses to {q[2]:.0f}mm){glued}, {d['board_feet']:.1f} bd ft"


def moves_text(d: dict, profile) -> str:
    """`its 900mm width moves 4.3mm over the year (shrinks 1.2mm, swells 3.1mm: 6.2% to 12.0% MC, made at 8.0%), its
    25mm thickness 0.54mm; each of its 5 boards (180mm) cups 0.85mm`, or `...; no cup (quartersawn)`."""
    if d["moves"] is None:
        return ""
    shrink, swell = d["moves"]
    text = (f"its {d['width']:.4g}mm width moves {shrink + swell:.2g}mm over the year (shrinks {shrink:.2g}mm, swells "
            f"{swell:.2g}mm: {rules.season(profile).text()})")
    if d["moves_t"] is not None:
        text += f", its {d['thickness']:.4g}mm thickness {sum(d['moves_t']):.2g}mm"
    return text + cup_text(d)


def cup_text(d: dict) -> str:
    """`; each of its 5 boards (180mm) cups 0.85mm over the year`, `; no cup (quartersawn)`, or "" for no data."""
    if d["cup"] is None:
        return ""
    if d["sawn"] != "flat":
        return f"; no cup ({d['sawn']}sawn)"
    each = d["width"] / d["boards"]
    who = "it" if d["boards"] == 1 else f"each of its {d['boards']} boards ({each:.0f}mm)"
    return f"; {who} cups {d['cup']:.2g}mm over the year ({rules.CUPPING.kind} model)"


def _source(part):
    return part.__dict__.get("_call_source") or part._source


def findings(part, shape, profile) -> list[Diagnostic]:
    d = describe(part, shape, profile)
    out = []
    grain = f"grain along {_AXES[d['grain']]}" + ("" if d["declared"] else " (its longest; set grain= to say)")
    moves = moves_text(d, profile)
    out.append(Diagnostic(INFO, "wood-stock", part.path,
                          f"{part.path}: {what_text(d)}, {grain}: {size_text(d)} (thickness x width x length); "
                          f"{stock_text(d)}" + (f"; {moves}" if moves else ""),
                          source=_source(part), measured=size_text(d),
                          expected=None if d["quarter"] is None else d["quarter"][0]))
    sp = d["species"]
    if sp is None or not sp.stable:
        if d["quarter"] is None:
            out.append(Diagnostic(WARNING, "wood-blank", part.path,
                                  f"{part.path} is {d['thickness']:.4g}mm thick: thicker than the thickest stock, "
                                  f"{rules.QUARTERS[-1][0]}, dresses to ({rules.QUARTERS[-1][2]:.0f}mm; "
                                  f"{rules.NHLA.title.split(',')[0]}); laminate it from thinner boards, or make it "
                                  f"thinner", source=_source(part), measured=f"{d['thickness']:.4g}mm",
                                  expected=f"<= {rules.QUARTERS[-1][2]:.0f}mm"))
        each = d["width"] / d["boards"]
        if each > rules.WIDEST_BOARD + 1e-6:
            how = "" if d["boards"] == 1 else f" (each of its {d['boards']} boards {each:.0f}mm)"
            need = int(-(-d["width"] // rules.WIDEST_BOARD))
            out.append(Diagnostic(WARNING, "wood-blank", part.path,
                                  f"{part.path} is {d['width']:.0f}mm wide{how}: wider than one board aicad takes "
                                  f"({rules.WIDEST_BOARD:.0f}mm; {rules.GLUE_UP.title}: wide boards are scarce and "
                                  f"cup); glue it up, boards = {need} or more on the part",
                                  source=_source(part), measured=f"{each:.0f}mm", expected=f"<= {rules.WIDEST_BOARD:.0f}mm"))
    if d["cup"] is not None and d["cup"] > rules.CUP_LIMIT + 1e-9:
        each = d["width"] / d["boards"]
        need = math.ceil(d["boards"] * math.sqrt(d["cup"] / rules.CUP_LIMIT) - 1e-9)  # cup goes as width squared
        how = f"its {each:.0f}mm board" if d["boards"] == 1 else f"each of its {d['boards']} {each:.0f}mm boards"
        out.append(Diagnostic(WARNING, "wood-cup", part.path,
                              f"{part.path}: {how}, {d['thickness']:.3g}mm thick and flatsawn, cups {d['cup']:.2g}mm "
                              f"over the year ({rules.season(profile).text()}; {rules.CUPPING.kind} model: the bark "
                              f"face moves tangentially, the pith face partly radially): over {rules.CUP_LIMIT:g}mm "
                              f"and nothing holds it flat; glue it up from narrower boards (boards = {need}), saw it "
                              f"quarter or rift (sawn = \"quarter\"), or hold it flat (breadboard ends, buttons, "
                              f"battens) and check it with wood.movement({part.name}, held_by=[...])",
                              source=_source(part), measured=f"{d['cup']:.2g}mm",
                              expected=f"<= {rules.CUP_LIMIT:g}mm"))
    if d["declared"]:
        ext = d["extents"]
        longest = max(range(3), key=lambda i: (ext[i], -i))
        if longest != d["grain"] and ext[longest] >= SHORT_GRAIN * ext[d["grain"]] - 1e-9:
            out.append(Diagnostic(WARNING, "wood-grain", part.path,
                                  f"{part.path}'s grain runs along {_AXES[d['grain']]} ({ext[d['grain']]:.4g}mm) but it "
                                  f"is {ext[longest]:.4g}mm long along {_AXES[longest]}: short grain across its length, "
                                  f"it snaps along the grain; grain = \"{_AXES[longest]}\", or allow('wood-grain', "
                                  f"reason=...)", source=_source(part),
                                  measured=f"{ext[longest] / ext[d['grain']]:.2g}x", expected=f"< {SHORT_GRAIN:g}x"))
    return out


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node and profile)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        memo = None if node is None else node.__dict__.get("_wood_findings")
        if memo is not None and memo[0] is profile:
            found = memo[1]
        else:
            found = findings(part, shape, profile)
            if node is not None:
                node.__dict__["_wood_findings"] = (profile, found)
        return [d for d in found if d.code == code]

    return run


def blank(node, frame, text: str, material: str, profile) -> str:
    """A solid-wood part's BOM blank (`aicad.process.Process.blank`): the board it is dressed from (wood.md)."""
    if frame is None:
        return text
    d = describe(node.part, node.local_body.shape, profile)
    return text + f", {what_text(d)}, grain along {d['length']:.4g}, {stock_text(d)} (wood.md)"


def held_flat(diagnostics: list, boards) -> list:
    """`diagnostics` less each `wood-cup` on a part in `boards` (the boards `wood.movement` checks name, declared
    whether run or not: `aicad.kernel.measure.run`'s `flat`): its holders hold it flat."""
    if not boards:
        return diagnostics
    paths = {b.path for b in boards}
    return [d for d in diagnostics if not (d.code == "wood-cup" and d.path in paths)]
