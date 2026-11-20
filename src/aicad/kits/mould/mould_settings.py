"""The mould kit's settings (open core spec §4.4): `[mould]` (the tire example), a moulded elastomer's rules, each
typical (`aicad.kits.mould.mould_rules` gives the sources), an `aicad.settings.Settings` declared by the kit's
`Kit(settings=...)` and read through `Profile.settings("mould")`: `min_wall = "1mm"`, `draft = "0.5deg"` (the least
draft a rubber part strips with), `fillet = "0.5mm"` (the least inside-corner radius), `pull_direction = [0, 0, 1]`,
the way a two-plate mould opens, in each part's own axes (a part's class `mould = Mould.segmented(...)` or
`Mould.two_plate(...)` overrides it: `aicad.kits.mould.mould`), `shrinkage = 0.025` (the mould's contraction
allowance, a fraction from 0 to 0.05: liquid silicone's 2.5%; ABS's is about 0.005: the fab pack's mould pieces are
cut round the part scaled up by it), `sink = 0.6` (a rib or boss wall thicker than this times the wall it stands on
sinks the face opposite: `mould-sink`) and `shutoff = "3deg"` (the draft of a stepped parting surface's risers, the
shut-offs, in the fab pack's mould pieces).

Light: imports `aicad.settings` and the units alone."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, deg, mm
from aicad.settings import (Settings, bad_draft, bad_length, bad_length_or_zero, bad_shrinkage, read_direction,
                            read_number, setting)


def _bad_sink(value) -> str | None:
    """Why a `[mould] sink` is not one: a ratio over 0, at most 2 (Fabcon's is 0.6)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0 < value <= 2:
        return "expected a ratio more than 0, at most 2, like 0.6 (a rib or boss wall over 0.6 x the wall sinks)"
    return None


@dataclass(frozen=True)
class MouldSettings(Settings):
    """`[mould]`: the moulding lints' least wall, least draft, least inside-corner radius, a two-plate mould's pull
    direction, the shrinkage, the sink ratio and the shut-offs' draft (the module docstring)."""

    section: ClassVar[str] = "mould"
    help: ClassVar[str] = ("moulding (rubber, or plastics injection moulded), read on mould parts (the moulding lints, aicad help lints);\n"
                           "each default typical, on its source in aicad.kits.mould.mould_rules: a moulder's own figures go here")

    min_wall: Quantity = setting(1 * mm, '"1mm"', "mould-thin-wall: a moulded wall thinner warns", unit="length",
                                 check=bad_length)
    draft: Quantity = setting(
        0.5 * deg, '"0.5deg"',
        "mould-draft: a face standing nearer its mould piece's way out warns (2deg in most\n"
        "situations), 0 to 30deg", unit="angle", check=bad_draft)
    fillet: Quantity = setting(
        0.5 * mm, '"0.5mm"', "mould-inside-corner: a sharp inside corner, or a fillet under this, warns",
        unit="length", check=bad_length_or_zero)
    pull_direction: tuple = setting(
        (0, 0, 1), "[0, 0, 1]",
        "the way a two-plate mould opens, in each part's own axes (a part's class sets its\n"
        "own mould, from aicad.kits.mould import Mould, Parting: mould = Mould.segmented(axis=\"+z\", split=290*mm,\n"
        "segments=9) or Mould.two_plate(pull=\"+x\", parting=Parting.stepped(0*mm, steps=[Parting.step(points,\n"
        "at=8*mm)])): a parting surface reads each face by\n"
        "its place against it; self.mould_slide(..., toward=) and self.mould_lifter(..., toward=, angle=) name the side actions)",
        read=read_direction)
    shrinkage: float = setting(
        0.025, "0.025",
        "the cavity is the part scaled up by this (rubber's 2.5%; ABS 0.004 to 0.007): the fab\n"
        "pack's mould/ pieces, a fraction from 0 to 0.05", read=read_number, check=bad_shrinkage)
    sink: float = setting(
        0.6, "0.6", "mould-sink: a rib or boss thicker than this times the wall it stands on sinks the face opposite",
        read=read_number, check=_bad_sink)
    shutoff: Quantity = setting(
        3 * deg, '"3deg"', "the draft of a stepped parting surface's risers in the fab pack's mould pieces",
        unit="angle", check=bad_draft)


SETTINGS = (MouldSettings,)  # the kit's `settings`
