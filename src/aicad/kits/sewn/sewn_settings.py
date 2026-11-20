"""The sewn kit's settings (open core spec §4.4): `[sewn]`, sewn textile, an `aicad.settings.Settings` declared by the
kit's `Kit(settings=...)` and read through `Profile.settings("sewn")`: `roll_width = "1524mm"` (60in, typical), the
width of the fabric roll the panels are cut from: `sewn-width` warns of a panel wider, and `sewn.md` buys the length
of roll each takes.

Light: imports `aicad.settings` and the units alone."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, setting


def _bad_roll(value) -> str | None:
    """Why a `[sewn] roll_width` is not one: a length over 0, at most 10m."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            not 0 < value.value <= 10000:
        return "expected a length over 0 and at most 10m, like \"1524mm\" or \"60in\""
    return None


@dataclass(frozen=True)
class SewnSettings(Settings):
    """`[sewn]`: the fabric roll's width (`aicad.kits.sewn.ROLL_WIDTH`, 60in, typical)."""

    section: ClassVar[str] = "sewn"
    help: ClassVar[str] = ("sewn textile, read on sewn panels (aicad.kits.sewn; the sewn lints, aicad help lints; the fab pack's\n"
                           "sewn.md and sewn/)")

    roll_width: Quantity = setting(
        1524 * mm, '"1524mm"', "the fabric roll's width (60in, typical): sewn-width, and sewn.md's length of roll",
        unit="length", check=_bad_roll)


SETTINGS = (SewnSettings,)  # the kit's `settings`
