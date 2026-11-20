"""The framing kit's settings (open core spec §4.4), each an `aicad.settings.Settings` declared by the kit's
`Kit(settings=...)`:

- `[timber]` (the shed), `Profile.settings("timber")`: `longest = "4.8m"`, the longest length the timber cut list buys
  (`framing_rules.lay_out`), a length that is easy to carry home; unset (None), any length the timber card sells. A
  piece longer than it is still bought, on the shortest length sold that holds it, and the pack says so.
- `[board]` (sheet goods: the shed's deck, cladding and sheathing), `Profile.settings("board")`: `sheets =
  [["2440mm", "1220mm"], ["2400mm", "1200mm"]]`, the sheet sizes the cut list nests on and buys
  (`aicad.kits.wood.guillotine.nest`; each the length and width, either order, held as `(length, width)` pairs);
  unset (None), each product's own (the timber card's plywood and OSB sheets), else `board_rules.SHEETS`. `kerf =
  "3mm"`, the saw's kerf between pieces on a sheet.

Light: imports `aicad.settings` and the units alone."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, parse_quantity, read_quantity, refused, setting


def _bad_longest(value) -> str | None:
    """Why a `[timber] longest` is not one: a length over 0."""
    if value is None:
        return None
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or value.value <= 0:
        return "expected a length over 0, like \"4.8m\""
    return None


def _read_longest(raw, filename: str, key: str):
    return parse_quantity(raw) if isinstance(raw, str) else raw


def _bad_sheets(value) -> str | None:
    """Why a `[board] sheets` is not one: None, or one or more pairs of lengths over 0."""
    if value is None:
        return None
    if not isinstance(value, tuple) or not value or any(
            not isinstance(s, tuple) or len(s) != 2 or any(bad_length(v) for v in s) for s in value):
        return "expected sheet sizes, each two lengths over 0, like [[\"2440mm\", \"1220mm\"], [\"2400mm\", \"1200mm\"]]"
    return None


def _read_sheets(raw, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or not raw or not all(isinstance(r, list) and len(r) == 2 for r in raw):
        raise refused(filename, key, _bad_sheets(()))
    return tuple(tuple(read_quantity(v, "length", filename, key) for v in r) for r in raw)


def _bad_kerf(value) -> str | None:
    """Why a `[board] kerf` is not one: a length from 0 to 20mm."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            not 0 <= value.value <= 20:
        return "expected a saw kerf from 0mm to 20mm, like \"3mm\""
    return None


@dataclass(frozen=True)
class TimberSettings(Settings):
    """`[timber]`: the longest length the cut list buys (None: any length sold)."""

    section: ClassVar[str] = "timber"
    help: ClassVar[str] = "sawn timber's cut list (the fab pack's timber.md, aicad.kits.framing)"

    longest: Quantity | None = setting(
        None, '"4.8m"',
        "an example (default: any length the timber card sells): the longest length the cut list\n"
        "buys; a piece no shorter length holds is still bought, over it, and timber.md says so", read=_read_longest,
        check=_bad_longest)


@dataclass(frozen=True)
class BoardSettings(Settings):
    """`[board]`: the sheet sizes sold (None: each product's own, else `board_rules.SHEETS`) and the saw's kerf
    (`aicad.kits.framing.board_rules`)."""

    section: ClassVar[str] = "board"
    help: ClassVar[str] = "sheet goods' cut list (plywood, OSB, MDF, cladding: the fab pack's boards.md, aicad.kits.framing.sheet)"

    sheets: tuple | None = setting(
        None, '[["2440mm", "1220mm"], ["2400mm", "1200mm"]]',
        "an example (default: each product's own, the\n"
        "timber card's, else these two): the sheet sizes the pieces are nested on and bought as (board-size)",
        read=_read_sheets, check=_bad_sheets)
    kerf: Quantity = setting(3 * mm, '"3mm"', "the saw's kerf between pieces on a sheet", unit="length", check=_bad_kerf)


SETTINGS = (TimberSettings, BoardSettings)  # the kit's `settings`, in this order
