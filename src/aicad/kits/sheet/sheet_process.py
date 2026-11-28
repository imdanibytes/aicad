"""The sheet kit's processes (`process = "sheet"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
SHEET_LINTS = (
    # the sheet-metal lints (`aicad.kits.sheet.kernel.sheet_lints`, `aicad.kits.sheet.sheet_rules`): read off the flat pattern
    LintInfo(
        "sheet-unfold", "warning", ("sheet",),
        "the part's flat pattern (aicad.kits.sheet.kernel.unfold): a body that does not unfold (a face neither a plane nor a "
        "bend on the walked side, two thicknesses, two bends with no flat between), or a flat that overlaps itself "
        "(two flanges laid onto one another)",
        "model the part as one sheet (an Extrude as thick as the sheet, Flange, Holes, cuts), inset a clashing flange "
        "(ends=) or make it a separate part",
    ),
    LintInfo(
        "sheet-size", "warning", ("sheet",),
        "the flat pattern against [sheet] sheet_size (1250 x 2500mm) either way round, and each bend's length against "
        "[sheet] brake_length (1250mm)",
        "split the part, or set the shop's sheet and brake in [sheet]",
    ),
    LintInfo(
        "sheet-bend-radius", "warning", ("sheet",),
        "each bend's inside radius against the material's least (aicad.kits.sheet.sheet_rules.MIN_RADIUS, in thicknesses: steel "
        "1t, aluminium 6061 2.5t; typical)",
        "a larger radius= on the Flange, or allow('sheet-bend-radius', on=..., reason=...) with the shop's tooling",
    ),
    LintInfo(
        "sheet-flange-length", "warning", ("sheet",),
        "a Flange bent up to 90deg standing less than 4t from the outside of the sheet it bends from (a V-die of 8t; "
        "typical)",
        "a longer flange, or allow('sheet-flange-length', on=..., reason=...) with the shop's die",
    ),
    LintInfo(
        "sheet-hole-bend", "warning", ("sheet",),
        "each hole or cut of the flat against each bend's zone: nearer than 2.5t + r it stretches as the sheet bends "
        "(typical)",
        "move it away from the bend, cut it across the bend as a relief, or allow('sheet-hole-bend', on=..., "
        "reason=...)",
    ),
    LintInfo(
        "sheet-hole-edge", "warning", ("sheet",),
        "each hole or cut of the flat against the blank's edge (2t) and its own width (at least t, the least a "
        "punch makes; typical)",
        "move it in from the edge, widen it, or allow('sheet-hole-edge', on=..., reason=...) where it is lasered",
    ),
    LintInfo(
        "sheet-clinch", "warning", ("sheet",),
        "each hole.clinch (a PEM self-clinching nut's or standoff's hole) of the flat: the sheet against the part's "
        "least thickness, the hole's centre against its least distance to the blank's edge and to each bend's zone "
        "(PennEngineering's tables; typical where none was read), and a stainless sheet (it wants the SP hardware)",
        "thicker sheet, a part for thinner sheet (TSO for SO), the hole moved in, or "
        "allow('sheet-clinch', on=..., reason=...) with the maker's figure",
    ),
    LintInfo(
        "sheet-bend-relief", "warning", ("sheet",),
        "a Flange inset from an end of its edge (ends=) with no bend relief there (relief=: at least t wide, r + t "
        "deep; typical)",
        "relief= on the Flange, or allow('sheet-bend-relief', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-louvre", "warning", ("sheet",),
        "each louvre: its height against 5t, its distance from the blank's edge against 3t and from each bend's zone "
        "against 3t + r (typical)",
        "a lower or smaller louvre, moved in, or allow('sheet-louvre', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-corner", "warning", ("sheet",),
        "a Corner's gap between its two legs: under 0.1mm the second leg binds on the first as it is bent, over the "
        "thickness the corner is open (typical)",
        "gap= from 0.1mm to the thickness, or allow('sheet-corner', on=..., reason=...) for a corner welded shut",
    ),
    LintInfo(
        "sheet-hem", "warning", ("sheet",),
        "a Hem's leg against 4t, and an open hem's gap against the thickness (typical)",
        "a longer leg, gap=0 (closed) or gap= the thickness, or allow('sheet-hem', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-form", "warning", ("sheet",),
        "each emboss's height (3t) and its distance from the blank's edge (3t) and a bend (3t + r), and each extruded "
        "hole's flanging ratio, its pre-pierced hole over its collar's mean diameter, against 0.65 (typical)",
        "a lower or smaller form, moved in, or allow('sheet-form', on=..., reason=...) with the shop's tool",
    ),
    LintInfo(
        "sheet-bend-order", "warning", ("sheet",),
        "the bend order on a press brake (aicad.kits.sheet.kernel.bend_order): no order makes every bend with [sheet] tooling's "
        "punches (a straight punch and a gooseneck; typical sizes), each bend air bent with the part laid out in 3D "
        "from its flat, its legs against the punch, the ram, the die and the bed",
        "bend a leg the other way, shorten or move the leg in the way, add a punch to [sheet] tooling, make the part "
        "two parts, or allow('sheet-bend-order', on=..., reason=...) with the shop's tooling",
    ),
    LintInfo(
        "sheet-brake-force", "warning", ("sheet",),
        "each bend's air-bending force (1.33 Rm L t² / V; typical) against [sheet] brake_force (400kN)",
        "split the bend, or set the shop's brake in [sheet] brake_force",
    ),
    LintInfo(
        "sheet-blank", "info", ("sheet",),
        "the flat pattern: its size and area, how many a stock sheet holds (a plain grid), its bends up and down, "
        "its forms, a perforation's open area, the bend order found (its hits, the punches, the largest force), and "
        "the part's mass against its blank's",
        "nothing to fix: what the shop is sent (aicad export --format fab writes the flat as sheet/<part>.dxf)",
    ),
)

# cut flat from one sheet (laser or punch), bent on a press brake, louvres formed
# (`aicad.kits.sheet.kernel.sheet_lints`, `aicad.kits.sheet.sheet_rules`): read off the part's flat pattern
# (`aicad.kits.sheet.kernel.unfold`)
SHEET = Process("sheet", "sheet metal: cut flat (laser or punch), bent on a press brake, louvres formed", "sheet",
                ("sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                 "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank", "sheet-clinch",
                 "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                lints_module="aicad.kits.sheet.kernel.sheet_lints", lint_infos=SHEET_LINTS, part_file="step",
                view="aicad.kits.sheet.kernel.drawing_flat:view",  # its flat pattern on its drawing
                pack="aicad.kits.sheet.kernel.fab_sheet",
                # the flat pattern and the blank read the whole part
                scopable=("sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                          "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-clinch", "sheet-corner",
                          "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                blank="aicad.kits.sheet.kernel.sheet_lints:blank", places=1, grow="aicad.kits.sheet.sheet_rules:grow_rules",
                # its features, each built by `sheet_features.apply` (a Hem and a Jog as the Flange they are)
                features=tuple((f"aicad.kits.sheet.features:{name}", "aicad.kits.sheet.kernel.sheet_features:apply")
                               for name in ("Flange", "Louvres", "Corner", "Embosses", "ExtrudedHoles",
                                            "Perforation")),
                exports=(("flat", "aicad.kits.sheet.kernel.fab_sheet:export_flat"),))  # aicad export --format flat

PROCESSES = (SHEET,)  # the kit's `processes`, in this order
