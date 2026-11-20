"""The sheet kit's settings (open core spec §4.4): `[sheet]` (the PC case), sheet metal cut flat and bent on a press
brake (`aicad.kits.sheet.sheet_rules` gives the sources), an `aicad.settings.Settings` declared by the kit's
`Kit(settings=...)` and read through `Profile.settings("sheet")`: `radius = "1mm"`, a `Flange`'s inside bend radius
when it gives none (else the sheet's thickness), read while a part records; `k_factor = 0.33`, the neutral layer's
place as a share of the thickness (0.2 to 0.5; else DIN 6935's figure from each bend's radius over its thickness);
`sheet_size = ["1250mm", "2500mm"]`, the stock sheet the flat patterns are nested on; `brake_length = "1250mm"`, the
longest bend the press brake makes; round two (spec 2026-10-28): `tooling`, the press brake's punches
(`sheet_rules.PUNCHES`), `brake_force`, its force, and `nest_gap`, the gap nested parts keep apart and from the
sheet's edge.

Light: imports `aicad.settings` and the units alone."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, kN, mm
from aicad.settings import Settings, bad_length, read_number, read_quantity, refused, setting

PUNCHES = ("straight", "gooseneck")  # aicad.kits.sheet.sheet_rules.PUNCH_NAMES (a test keeps them one)


def _bad_radius(value) -> str | None:
    return None if value is None else bad_length(value)


def _bad_k_factor(value) -> str | None:
    """Why a `[sheet] k_factor` is not one: None (DIN 6935's), or a number from 0.2 to 0.5."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0.2 <= value <= 0.5:
        return "expected a number from 0.2 to 0.5, like 0.33 (the neutral layer's place as a share of the thickness)"
    return None


def _bad_sheet_size(value) -> str | None:
    """Why a `[sheet] sheet_size` is not one: two lengths more than 0mm."""
    if not isinstance(value, tuple) or len(value) != 2 or any(bad_length(v) for v in value):
        return "expected two lengths more than 0mm, like [\"1250mm\", \"2500mm\"]"
    return None


def _read_sheet_size(raw, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or len(raw) != 2:
        raise refused(filename, key, "expected two lengths, like [\"1250mm\", \"2500mm\"]")
    return tuple(read_quantity(r, "length", filename, key) for r in raw)


def _bad_force(value) -> str | None:
    """Why a `[sheet] brake_force` is not one: a force more than 0N."""
    if not isinstance(value, Quantity) or value.dim != "force" or not math.isfinite(value.value) or value.value <= 0:
        return "expected a force more than 0N, like \"400kN\""
    return None


def _bad_tooling(value) -> str | None:
    """Why a `[sheet] tooling` is not one: a non-empty tuple of `PUNCHES`."""
    if not isinstance(value, tuple) or not value or any(p not in PUNCHES for p in value):
        return f"expected the punches the shop has, from {', '.join(PUNCHES)}"
    return None


def _read_tooling(raw, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or not raw or any(p not in PUNCHES for p in raw):
        raise refused(filename, key, f"expected a list of the punches the shop has, from {', '.join(PUNCHES)}, like "
                                     f"[\"straight\"]")
    return tuple(dict.fromkeys(raw))


@dataclass(frozen=True)
class SheetSettings(Settings):
    """`[sheet]`: a Flange's default inside radius (None: the sheet's thickness), the K-factor (None: DIN 6935's, by
    each bend's r/t), the stock sheet, the press brake's longest bend, its punches and force, and the nesting gap
    (the module docstring)."""

    section: ClassVar[str] = "sheet"
    help: ClassVar[str] = (
        "sheet metal, read on sheet parts (sheet.Flange, Louvres, Corner, Hem, Jog, the forms, the flat pattern, the bend\n"
        "order, nesting, the sheet lints, aicad help lints);\n"
        "each default typical, on its source in aicad.kits.sheet.sheet_rules: a shop's own figures go here")

    radius: Quantity | None = setting(
        None, '"1mm"', "an example (default: the sheet's thickness): every Flange's inside bend radius unless it\n"
        "gives radius=", unit="length", check=_bad_radius)
    k_factor: float | None = setting(
        None, "0.4", "an example (default: DIN 6935's, (0.65 + 0.5 lg(r/t)) / 2): the neutral layer's place in the\n"
        "thickness, 0.2 to 0.5, which sets each bend's developed length in the flat", read=read_number,
        check=_bad_k_factor)
    sheet_size: tuple = setting(
        (1250 * mm, 2500 * mm), '["1250mm", "2500mm"]', "the stock sheet: sheet-size, and sheet-blank's parts per sheet",
        read=_read_sheet_size, check=_bad_sheet_size)
    brake_length: Quantity = setting(1250 * mm, '"1250mm"', "the press brake's longest bend: sheet-size", unit="length",
                                     check=bad_length)
    tooling: tuple = setting(
        PUNCHES, '["straight", "gooseneck"]',
        "the punches the shop's brake has (aicad.kits.sheet.sheet_rules.PUNCHES): the\n"
        "bend order (sheet-bend-order, the bend table's order and punch columns) tries them in this order",
        read=_read_tooling, check=_bad_tooling)
    brake_force: Quantity = setting(
        400 * kN, '"400kN"', "the brake's force: sheet-brake-force, against each bend's air-bending force",
        unit="force", check=_bad_force)
    nest_gap: Quantity = setting(
        5 * mm, '"5mm"', "the fab pack's nesting: the gap between nested parts and from the sheet's edge", unit="length",
        check=bad_length)


SETTINGS = (SheetSettings,)  # the kit's `settings`
