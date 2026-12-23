"""The forge kit's settings: `[forge]`, a closed-die forging's design rules, each typical (`aicad.kits.forge.forge_rules`
gives the sources), read through `Profile.settings("forge")`: `draft = "3deg"`, `fillet = "3mm"` (the least inside-corner
radius), `corner = "1.5mm"` (the least outside one), `min_wall = "3mm"` (a web's or a rib's least thickness), `allowance =
"2mm"` (the machining stock on a machined face) and `pull_direction = [0, 0, 1]`, the way the upper die lifts, in each
part's own axes (a part's class `pull_direction` or `mould` overrides it).

Light: imports `aicad.settings` and the units alone."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, deg, mm
from aicad.settings import Settings, bad_draft, bad_length, bad_length_or_zero, read_direction, setting


@dataclass(frozen=True)
class ForgeSettings(Settings):
    """`[forge]`: the forging lints' least draft, inside and outside corner radii and web, the machining stock on a
    machined face and the pull direction (the module docstring)."""

    section: ClassVar[str] = "forge"
    help: ClassVar[str] = ("closed-die forging, read on forged parts (the forging lints, aicad help lints; the fab pack's\n"
                           "forgings/); each default typical, on its source in aicad.kits.forge.forge_rules: a forge's own\n"
                           "figures go here")

    draft: Quantity = setting(3 * deg, '"3deg"', "forge-draft: a forged wall standing nearer the dies' pull warns (3 to "
                                                 "7deg), 0 to 30deg", unit="angle", check=bad_draft)
    fillet: Quantity = setting(3 * mm, '"3mm"', "forge-inside-corner: a sharp inside corner, or a fillet under this, warns "
                                                "(6mm\nand more beside a rib 25mm high)", unit="length", check=bad_length_or_zero)
    corner: Quantity = setting(1.5 * mm, '"1.5mm"', "forge-outside-corner: a sharp outside corner, or a round under this, "
                                                    "warns", unit="length", check=bad_length_or_zero)
    min_wall: Quantity = setting(3 * mm, '"3mm"', "forge-thin-wall: a web or a rib thinner warns (3 to 6mm)", unit="length",
                                 check=bad_length)
    allowance: Quantity = setting(2 * mm, '"2mm"', "what each face marked Part.machined() is forged proud by, in the fab "
                                                   "pack's as-forged STEP", unit="length", check=bad_length_or_zero)
    pull_direction: tuple = setting((0, 0, 1), "[0, 0, 1]", "the way the upper die lifts, in each part's own axes (a part's\n"
                                                            "class sets its own: pull_direction = (1, 0, 0))",
                                    read=read_direction)


SETTINGS = (ForgeSettings,)  # the kit's `settings`
