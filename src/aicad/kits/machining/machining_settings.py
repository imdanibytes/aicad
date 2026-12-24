"""The machining kit's settings (open core spec §4.4): `[cnc]` (R2), the CNC shop's, an `aicad.settings.Settings`
declared by the kit's `Kit(settings=...)` and read through `Profile.settings("cnc")`:

- `shop = "send-out"` (the default: a job shop, Hubs' feasible column the CNC lints' error line) or `"self"` (the
  machine cuts its own parts: the recommended column is), a part's own `shop` overriding it (`aicad.process.shop_of`);
- `cutter = "6mm"`, the cutter's diameter the inside-corner lint holds a corner's radius to (1.25 x its radius, Hubs'
  worked example), else unset;
- `tolerance = "ISO 2768-m"` (F1), the general tolerance the fab pack's hole tables head states, passed through as
  written: only the fab pack and the drawings read it (`checked=False`);
- `travel = ["1000mm", "500mm", "600mm"]`, the largest part the shop's mill takes, else Hubs' by the material
  (`cnc_rules.largest_milled`);

and `[turn]`, the lathe's: `swing` and `length`, the largest part it turns (`turn_rules.HUBS_TURNING`).

Light: imports `aicad.settings` and the units alone; the shop's words are `cnc_rules.shop_problem`'s, read on first
use."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, read_lengths, setting


def _bad_cutter(cutter: object) -> str | None:
    if cutter is None or (isinstance(cutter, Quantity) and cutter.dim == "length" and cutter.value > 0):
        return None
    return "cutter is the cutter's diameter, a length > 0, like \"6mm\""


def _bad_tolerance(tolerance: object) -> str | None:
    if isinstance(tolerance, str) and tolerance.strip():
        return None
    return "tolerance is the general tolerance the hole tables state, a string like \"ISO 2768-m\""


def _bad_travel(travel: object) -> str | None:
    if travel is None or (isinstance(travel, tuple) and len(travel) == 3 and not any(map(bad_length, travel))):
        return None
    return "expected three lengths more than 0mm, like [\"1000mm\", \"500mm\", \"600mm\"]"


def _read_travel(raw: object, filename: str, key: str) -> tuple:
    return read_lengths(raw, 3, filename, key)


@dataclass(frozen=True)
class CncSettings(Settings):
    """`[cnc]`: who machines the cnc parts, the cutter, the general tolerance (the module docstring)."""

    section: ClassVar[str] = "cnc"
    help: ClassVar[str] = ("CNC machining, read on cnc parts (the CNC lints, aicad help lints; the fab pack's hole tables\n"
                           "and cam.md)")

    shop: str = setting(
        "send-out", '"send-out"',
        "a job shop: Hubs' feasible column is the CNC lints' error line; or \"self\" (the machine\n"
        "cuts its own parts: the recommended column is). A part's class sets its own: shop = \"self\"",
        check="aicad.kits.machining.cnc_rules:shop_problem")
    cutter: Quantity | None = setting(
        None, '"6mm"',
        "an example (default: none): the cutter's diameter; cnc-inside-corner warns of a corner's\n"
        "radius under 1.25 x its radius", unit="length", check=_bad_cutter)
    travel: tuple | None = setting(
        None, '["1000mm", "500mm", "600mm"]',
        "an example (default: Hubs' largest, by the material: aicad help lints):\n"
        "the largest part the mill takes, any way round: cnc-size",
        read=_read_travel, check=_bad_travel)
    tolerance: str = setting(
        "ISO 2768-m", '"ISO 2768-m"',
        "the general tolerance the fab pack's hole tables and cam.md, and a machined part's\n"
        "drawing, state, passed through as written", check=_bad_tolerance, checked=False)


@dataclass(frozen=True)
class TurnSettings(Settings):
    """`[turn]`: the largest part the shop's lathe turns (the module docstring)."""

    section: ClassVar[str] = "turn"
    help: ClassVar[str] = ("turning, read on turn and gear parts (turn-size, aicad help lints); each default Hubs' largest:\n"
                           "a shop's own figures go here")

    swing: Quantity = setting(431 * mm, '"431mm"', "the largest diameter that turns in the lathe", unit="length",
                              check=bad_length)
    length: Quantity = setting(990 * mm, '"990mm"', "the longest part it turns", unit="length", check=bad_length)


SETTINGS = (CncSettings, TurnSettings)  # the kit's `settings`
