"""The pottery kit's settings section, `[slipcast]` (open core spec §4.4): an `aicad.settings.Settings` class declared by
the kit's `Kit(settings=...)`, as a kit in `src/aicad/kits` declares one, read with the core's one generic reader and
given by `profile.settings("slipcast")`. Its lint (`slip-wall`) reads `min_wall`; its drawing note, BOM words, slip
and fab-pack file read `shrinkage`. Light: it imports `aicad.settings` and the units alone."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, read_number, setting


def _bad_shrinkage(value) -> str | None:
    """Why `value` is not a clay body's shrinkage: a fraction from 0 to 0.2 (stoneware's is about 0.12)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0 <= value <= 0.2:
        return "expected a fraction from 0 to 0.2, like 0.12 (12%: a stoneware body's)"
    return None


@dataclass(frozen=True)
class SlipcastSettings(Settings):
    """`[slipcast]`: the least wall the slip drains to, and the clay body's shrinkage, drying and firing."""

    section: ClassVar[str] = "slipcast"
    help: ClassVar[str] = "slip casting, read on slipcast parts (the pottery kit's slip-wall, its notes and slip)"

    min_wall: Quantity = setting(
        3 * mm, '"3mm"', "slip-wall: a cast wall under it slumps or cracks as the mould is opened", unit="length",
        check=bad_length)
    shrinkage: float = setting(
        0.12, "0.12", "the clay body's linear shrinkage, drying and firing: the mould's oversize, the slip to mix",
        read=read_number, check=_bad_shrinkage)


SETTINGS = (SlipcastSettings,)  # the kit's `settings`
