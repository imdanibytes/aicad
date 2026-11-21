"""The solid-wood lints, on each `wood` part's body as modelled (`local_body`): its own box read as a board, its
grain along its declared `grain` axis or its longest (`aicad.kits.wood.wood_rules`).

- `wood-stock` (info): the board: its species and how it was sawn, its finished thickness, width and length (the
  length along its grain), the thinnest hardwood quarter that dresses to its thickness, the boards it is glued up
  from, its board feet with the cut list's allowances, its seasonal movement across its width and in its thickness,
  and the cup each of its boards takes over the year (`rules.cup`: a flatsawn board's; quartersawn and riftsawn
  none).
- `wood-blank` (warning): no one board gives it: thicker than the thickest quarter dresses to, or wider than the
  widest board (`WIDEST_BOARD`) with `boards = 1`.
- `wood-mixed` (info): a glue-up whose boards are sawn differently (`sawn` a tuple): each board's sawing and width,
  its width's movement (the sum of its boards'), and the step at each glue line over the year between neighbours that
  move differently through their thickness (flush when it is made).
- `wood-grain` (warning): its declared grain runs across its length (its longest extent 3 times or more its extent
  along the grain): short grain, it snaps along the grain.
- `wood-cup` (warning): each of its boards cups more than `rules.CUP_LIMIT` (1mm) over the year and nothing holds it
  flat: a `wood.movement_ok` check naming the part as its board (its breadboards, buttons or battens `held_by`) does,
  and the build drops the warning once the checks have declared (`held_flat`).

A part of a material aicad has no movement for (not in `species_names()`) is named as such in `wood-stock`; an engineered
sheet (plywood, MDF) is read as a sheet: its thickness and outline, no quarter and no movement."""
from contextlib import contextmanager
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.kits.wood import wood_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.lint_common import call_source as _source

# the process registry's interface (`Process.lints_module`)
CODES = ("wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup")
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
    `thickness_axis`, `boards`, `board_widths` (each board's finished width, mm), `quarter` (`rules.quarter_for`,
    None for a sheet or a blank no quarter gives), `board_feet` (with the allowances; None for a sheet), `moves` and
    `moves_t` (`(shrink, swell)` of its width and of its thickness, mm, or None; a glue-up of mixed sawings, `sawn` a
    `rules.Sawings`: its width's the sum of its boards'), and `cup` (mm, the worst of its boards' cups, each at its
    own width and sawing, over the
    year's swing: `rules.cup`; None for a sheet or a wood with no movement data)."""
    from aicad.process import material_of, project_materials

    material = material_of(part, profile).value
    sp = rules.species(material if isinstance(material, str) else None, project_materials(profile))
    ext = extents(shape)
    grain, declared = rules.grain_axis(part, ext)
    width_axis, thickness_axis = rules.axes_across(grain, ext)
    sawn, boards = rules.sawn_of(part), rules.boards_of(part)
    widths = rules.board_widths(part, ext[width_axis])
    sawn = rules.with_shares(sawn, widths)
    d = {"material": material, "species": sp, "sawn": sawn, "grain": grain, "declared": declared, "extents": ext,
         "thickness": ext[thickness_axis], "width": ext[width_axis], "length": ext[grain], "width_axis": width_axis,
         "thickness_axis": thickness_axis, "boards": boards, "board_widths": widths, "quarter": None,
         "board_feet": None, "moves": None,
         "moves_t": None, "cup": None, "cup_board": None}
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
            # each board at its own width and sawing (a mixed glue-up: its worst board's)
            each = [sawn] * boards if isinstance(sawn, str) else list(sawn)
            cups = [rules.cup(sp, s, w, d["thickness"], season.swing) for s, w in zip(each, widths)]
            worst = max(range(boards), key=lambda i: cups[i])
            d["cup"], d["cup_board"] = cups[worst], (worst + 1, widths[worst])
    return d


def size_text(d: dict) -> str:
    """`25 x 900 x 1650mm`: thickness x width x length (along the grain)."""
    return f"{d['thickness']:.4g} x {d['width']:.4g} x {d['length']:.4g}mm"


def what_text(d: dict) -> str:
    """`white oak, quartersawn`, or the material's name for a wood aicad has no movement for."""
    sp = d["species"]
    if sp is None:
        return f"{d['material']} (no movement data: not one of aicad.kits.wood.wood_rules.species_names())"
    if sp.stable:
        return sp.title
    if not isinstance(d["sawn"], str):
        return f"{sp.title}, {rules.sawn_text(d['sawn'])}"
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
    if isinstance(d["sawn"], str) and d["sawn"] != "flat":
        return f"; no cup ({d['sawn']}sawn)"
    if not isinstance(d["sawn"], str):
        if d["cup"] <= 0:
            return "; no cup (no board flatsawn)"
        who = "its worst flatsawn board"
    elif max(d["board_widths"]) - min(d["board_widths"]) > 1e-6:
        who = f"its widest board ({d['cup_board'][1]:.0f}mm)"
    else:
        each = d["width"] / d["boards"]
        who = "it" if d["boards"] == 1 else f"each of its {d['boards']} boards ({each:.0f}mm)"
    return f"; {who} cups {d['cup']:.2g}mm over the year ({rules.CUPPING.kind} model)"


def glue_steps(d: dict, profile) -> list:
    """`[(i, step mm)]`: for each glue line of a described glue-up, between board `i` and `i + 1` (from 0), the most
    its faces step apart over the year (flush at `made`) when the two boards' thicknesses move differently; only the
    glue lines that step."""
    sp = d["species"]
    if sp is None or sp.stable or isinstance(d["sawn"], str):
        return []
    season = rules.season(profile)
    strains = [season.strains(rules.coefficient(sp, s, "thickness")) for s in d["sawn"]]
    out = []
    for i in range(len(strains) - 1):
        (a0, a1), (b0, b1) = strains[i], strains[i + 1]
        step = d["thickness"] * max(abs(a0 - b0), abs(a1 - b1))
        if step > 1e-9:
            out.append((i, step))
    return out


def mixed_text(d: dict, profile) -> str:
    """The `wood-mixed` finding's words: each board, its width's movement and the glue lines' steps."""
    sp = d["species"]
    season = rules.season(profile)
    boards = []
    for i, (s, w) in enumerate(zip(d["sawn"], d["board_widths"]), 1):
        shrink, swell = season.strains(rules.coefficient(sp, s, "width"))
        boards.append(f"{i} {s}sawn {w:.0f}mm (moves {w * (shrink + swell):.2g}mm)")
    steps = glue_steps(d, profile)
    step_text = ("; its glue lines step over the year where neighbours move differently through the "
                 f"{d['thickness']:.3g}mm thickness (flush when made): "
                 + ", ".join(f"boards {i + 1}-{i + 2} {step:.2g}mm" for i, step in steps)
                 + " (plane or sand it flush after a season, or match the sawings)") if steps else ""
    moves = sum(d["moves"]) if d["moves"] is not None else 0.0
    return (f"glued up from boards sawn differently: {'; '.join(boards)}; its {d['width']:.4g}mm width moves "
            f"{moves:.2g}mm over the year, the sum of its boards' ({season.text()}){step_text}")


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
    if sp is not None and not sp.stable and not isinstance(d["sawn"], str):
        steps = glue_steps(d, profile)
        out.append(Diagnostic(INFO, "wood-mixed", part.path, f"{part.path} is {mixed_text(d, profile)}",
                              source=_source(part), measured=rules.sawn_text(d["sawn"]),
                              expected=None if not steps else f"steps up to {max(s for _, s in steps):.2g}mm"))
    if sp is None or not sp.stable:
        if d["quarter"] is None:
            out.append(Diagnostic(WARNING, "wood-blank", part.path,
                                  f"{part.path} is {d['thickness']:.4g}mm thick: thicker than the thickest stock, "
                                  f"{rules.QUARTERS[-1][0]}, dresses to ({rules.QUARTERS[-1][2]:.0f}mm; "
                                  f"{rules.NHLA.title.split(',')[0]}); laminate it from thinner boards, or make it "
                                  f"thinner", source=_source(part), measured=f"{d['thickness']:.4g}mm",
                                  expected=f"<= {rules.QUARTERS[-1][2]:.0f}mm"))
        each = max(d["board_widths"])
        if each > rules.WIDEST_BOARD + 1e-6:
            how = "" if d["boards"] == 1 else f" (its widest of {d['boards']} boards {each:.0f}mm)"
            need = int(-(-d["width"] // rules.WIDEST_BOARD))
            out.append(Diagnostic(WARNING, "wood-blank", part.path,
                                  f"{part.path} is {d['width']:.0f}mm wide{how}: wider than one board aicad takes "
                                  f"({rules.WIDEST_BOARD:.0f}mm; {rules.GLUE_UP.title}: wide boards are scarce and "
                                  f"cup); glue it up, boards = {need} or more on the part",
                                  source=_source(part), measured=f"{each:.0f}mm", expected=f"<= {rules.WIDEST_BOARD:.0f}mm"))
    if d["cup"] is not None and d["cup"] > rules.CUP_LIMIT + 1e-9:
        n, each = d["cup_board"]
        narrow = each * math.sqrt(rules.CUP_LIMIT / d["cup"])  # cup goes as width squared
        alike = isinstance(d["sawn"], str) and max(d["board_widths"]) - min(d["board_widths"]) < 1e-6
        if alike:
            need = math.ceil(d["boards"] * math.sqrt(d["cup"] / rules.CUP_LIMIT) - 1e-9)
            how = (f"its {each:.0f}mm board" if d["boards"] == 1
                   else f"each of its {d['boards']} {each:.0f}mm boards")
            fix = f"glue it up from narrower boards (boards = {need})"
        else:
            how = f"its board {n} ({each:.0f}mm wide, of {d['boards']})"
            fix = f"saw board {n} narrower than {narrow:.0f}mm (board_widths=, one more board)"
        out.append(Diagnostic(WARNING, "wood-cup", part.path,
                              f"{part.path}: {how}, {d['thickness']:.3g}mm thick and flatsawn, cups {d['cup']:.2g}mm "
                              f"over the year ({rules.season(profile).text()}; {rules.CUPPING.kind} model: the bark "
                              f"face moves tangentially, the pith face partly radially): over {rules.CUP_LIMIT:g}mm "
                              f"and nothing holds it flat; {fix}, saw it quarter or rift (sawn = \"quarter\"), or hold "
                              f"it flat (breadboard ends, buttons, battens) and check it with wood.movement_ok({part.name}, held_by=[...])",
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
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once a node)."""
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


@contextmanager
def building(cache):
    """The wood process's build hook (`aicad.process.Process.build`): `held_flat`, called after the build's checks."""
    yield held_flat


def held_flat(diagnostics: list, boards) -> list:
    """`diagnostics` less each `wood-cup` on a part in `boards` (the boards `wood.movement_ok` checks name, declared
    whether run or not: `aicad.kernel.measure.run`'s `flat`): its holders hold it flat."""
    if not boards:
        return diagnostics
    paths = {b.path for b in boards}
    return [d for d in diagnostics if not (d.code == "wood-cup" and d.path in paths)]
