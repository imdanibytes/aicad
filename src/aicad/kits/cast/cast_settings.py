"""The cast kit's settings (open core spec §4.4): `[cast]` (the vise example), a sand casting's design rules, each
typical (`aicad.kits.cast.cast_rules` gives the sources), an `aicad.settings.Settings` declared by the kit's
`Kit(settings=...)` and read through `Profile.settings("cast")`: `min_wall = "4mm"` (grey iron 3 to 6mm), `draft =
"1deg"` (the least draft a pattern draws with), `fillet = "3mm"` (the least inside-corner radius, aicad's choice),
`allowance = "3mm"` (the machining stock on a machined face, 2 to 4mm), `shrinkage = 0.01` (the pattern maker's
contraction allowance, a fraction from 0 to 0.05: the fab pack's pattern STEP is the casting scaled up by it) and
`pull_direction = [0, 0, 1]`, the direction the pattern is drawn from the mould, in each part's own axes (a part's
class `pull_direction` overrides it, as `print_direction` does for FDM: `aicad.process.pull_direction_of`).

Light: imports `aicad.settings` and the units alone."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, deg, is_number, mm
from aicad.settings import (Settings, bad_draft, bad_length, bad_length_or_zero, bad_shrinkage, read_direction,
                            read_number, setting)


def bad_slab(value) -> str | None:
    """Why a `[cast] slab` is not one: a number of wall thicknesses, 1 or more."""
    return None if is_number(value) and value >= 1 else "expected a number of wall thicknesses, 1 or more, like 20.0"


@dataclass(frozen=True)
class CastSettings(Settings):
    """`[cast]`: the casting lints' minimum wall, least draft, least inside-corner radius, the machining stock on a
    machined face, the pattern's shrinkage and the pull direction (the module docstring)."""

    section: ClassVar[str] = "cast"
    help: ClassVar[str] = ("sand casting, read on cast parts (the casting lints, aicad help lints; the fab pack's castings/); each\n"
                           "default typical, on its source in aicad.kits.cast.cast_rules: a foundry's own figures go here")

    min_wall: Quantity = setting(4 * mm, '"4mm"', "cast-thin-wall: a cast wall thinner warns (grey iron 3 to 6mm)",
                                 unit="length", check=bad_length)
    draft: Quantity = setting(
        1 * deg, '"1deg"', "cast-draft: a cast wall standing nearer the pull direction warns (2deg standard), 0 to 30deg",
        unit="angle", check=bad_draft)
    fillet: Quantity = setting(3 * mm, '"3mm"', "cast-inside-corner: a sharp inside corner, or a fillet under this, warns",
                               unit="length", check=bad_length_or_zero)
    corner: Quantity = setting(2 * mm, '"2mm"', "cast-look: a sharp outside edge, or a round under this, is counted",
                               unit="length", check=bad_length_or_zero)
    slab: float = setting(20.0, "20.0", "cast-look: a flat wall clear for more than this many times its thickness is counted",
                          read=read_number, check=bad_slab)
    allowance: Quantity = setting(
        3 * mm, '"3mm"', "what each face marked Part.machined() is cast proud by, in the fab pack's as-cast STEP",
        unit="length", check=bad_length_or_zero)
    shrinkage: float = setting(
        0.01, "0.01",
        "the pattern maker's contraction allowance, 0 to 0.05: the fab pack's pattern STEP is the\n"
        "casting scaled up by it", read=read_number, check=bad_shrinkage)
    pull_direction: tuple = setting(
        (0, 0, 1), "[0, 0, 1]",
        "the way the pattern is drawn from the sand, in each part's own axes (a part's\n"
        "class sets its own: pull_direction = (1, 0, 0))", read=read_direction)


SETTINGS = (CastSettings,)  # the kit's `settings`
