"""The slicing kit's settings: `[slicing]`, the printers a design's parts are sliced for, by the names PrusaSlicer's own profiles give
them, or a configuration exported from it. How a part is printed (layers, walls, infill, the resin's layer) stays in `[fdm]` and
`[sla]`, where the strength checks read it too.

Light: imports `aicad.settings` and the units alone."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, setting


def _bad_name(value: object) -> str | None:
    return None if isinstance(value, str) else f"expected a name in quotes, got {value!r}"


@dataclass(frozen=True)
class SlicingSettings(Settings):
    """`[slicing]`: the printers, their materials and the limits `slicing.prints_ok` holds a sliced part to."""

    section: ClassVar[str] = "slicing"
    help: ClassVar[str] = ("the printers parts are sliced for (aicad help slicing); with none named, a part is still sliced and\n"
                           "checked for a plain printer of [fdm]'s or [sla]'s size, but no file is written for one")

    printer: str = setting("", '"Original Prusa MK4 0.4 nozzle"', "the filament printer,\nas PrusaSlicer's profiles name it, or a "
                           "configuration exported from it, beside project.toml: \"my-printer.ini\"", check=_bad_name)
    print_profile: str = setting("", '"0.20mm QUALITY @MK4 0.4"', "its print profile; without one, the printer's own", check=_bad_name)
    filament: str = setting("", '"Prusament PETG @PG"', "its filament's profile; without one, the printer's own", check=_bad_name)
    resin_printer: str = setting("", '"Original Prusa SL1"', "the resin printer, or a configuration exported for it", check=_bad_name)
    resin_profile: str = setting("", '"0.05 Normal"', "its print profile; without one, the printer's own", check=_bad_name)
    resin: str = setting("", '"Prusa Orange Tough @0.05"', "its resin's profile; without one, the printer's own", check=_bad_name)
    max_bridge: Quantity = setting(10 * mm, '"10mm"', "slicing.prints_ok: how far filament may span between its holds\n(typical; a resin's is "
                                   "[sla] max_bridge)", unit="length", check=bad_length)
    tool: Quantity = setting(2 * mm, '"2mm"', "slicing.prints_ok: the width of the pick or pliers supports are taken off with, held straight\n"
                             "(provisional: aicad's own choice)", unit="length", check=bad_length)


SETTINGS = (SlicingSettings,)  # the kit's `settings`
