"""The wood kit's processes (`process = "wood"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
WOOD_LINTS = (
    # the solid-wood lints (`aicad.kits.wood.kernel.wood_lints`, `aicad.kits.wood.wood_rules`)
    LintInfo(
        "wood-stock", "info", ("wood",),
        "the rough stock a wood part is dressed from: its finished thickness, width and length (the length along its "
        "grain), the thinnest hardwood quarter (4/4 to 16/4, NHLA) that dresses to its thickness, the boards it is "
        "glued up from, its board feet, and its seasonal movement across its width ([wood] rh, made)",
        "nothing to fix: what the shop buys (aicad export --format fab writes the cut list as wood.md)",
    ),
    LintInfo(
        "wood-blank", "warning", ("wood",),
        "a wood part no stock gives as one board: thicker than 16/4 dresses to (95mm), or wider than 200mm (a board "
        "that wide is scarce and cups) with boards = 1",
        "glue it up: set boards = n on the part (a top of n boards edge-glued), laminate a thick leg, or allow("
        "'wood-blank', reason=...) naming the stock",
    ),
    LintInfo(
        "wood-mixed", "info", ("wood",),
        "a glue-up whose boards are sawn differently (sawn = a tuple, one per board): each board's sawing and width, "
        "its width's movement (the sum of its boards'), and the step at each glue line over the year between "
        "neighbours whose thicknesses move differently",
        "nothing to fix: plane or sand the top flush after a season, or match the boards' sawings",
    ),
    LintInfo(
        "wood-grain", "warning", ("wood",),
        "a wood part whose declared grain runs across its length (its longest extent 3 times or more its extent "
        "along the grain): short grain, it snaps along the grain",
        "turn its grain along its length (grain = \"x\" for a part long in x), or allow('wood-grain', reason=...) "
        "where it is meant (a plug, a button whose tongue the grain runs through)",
    ),
    LintInfo(
        "wood-cup", "warning", ("wood",),
        "a flatsawn wood part whose boards (each width / boards wide) cup more than 1mm over the [wood] year "
        "(aicad.kits.wood.wood_rules.cup, a typical model: the bark face moves tangentially, the pith face partly radially; "
        "the cup goes as width^2 / thickness), and no wood.movement_ok check names it as its board (nothing holds it "
        "flat)",
        "glue it up from narrower boards (boards = n), saw it quarter or rift (sawn = \"quarter\"), or hold it flat "
        "(breadboard ends, buttons, battens) and check it with wood.movement_ok(part, held_by=[...])",
    ),
)

# solid wood, sawn from rough stock, planed and joined in a woodshop (by hand, a table saw, a router): the stock it is
# dressed from and its grain (`aicad.kits.wood.kernel.wood_lints`, `aicad.kits.wood.wood_rules`); the cut list in the
# fab pack (`aicad.kits.wood.kernel.fab_wood`)
WOOD = Process("wood", "solid wood: sawn from rough stock, planed and joined in a woodshop (hand tools, a table "
                       "saw, a router)", "wood", ("wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup",
                                                "hole-edge"),
               lints_module="aicad.kits.wood.kernel.wood_lints", lint_infos=WOOD_LINTS, part_file="step",
               pack="aicad.kits.wood.kernel.fab_wood",
               colour="#B5835A", scopable=("hole-edge",), blank="aicad.kits.wood.kernel.wood_lints:blank",
               part_check="aicad.kits.wood.wood_rules:check_part", build="aicad.kits.wood.kernel.wood_lints:building", places=0,
               grow="aicad.kits.wood.wood_rules:grow_rules")

PROCESSES = (WOOD,)  # the kit's `processes`, in this order
