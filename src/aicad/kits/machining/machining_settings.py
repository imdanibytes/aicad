"""The machining kit's settings (open core spec §4.4): `[cnc]` (R2), the CNC shop's, an `aicad.settings.Settings`
declared by the kit's `Kit(settings=...)` and read through `Profile.settings("cnc")`:

- `shop = "send-out"` (the default: a job shop, Hubs' feasible column the CNC lints' error line) or `"self"` (the
  machine cuts its own parts: the recommended column is), a part's own `shop` overriding it (`aicad.process.shop_of`);
- `cutter = "6mm"`, the cutter's diameter the inside-corner lint holds a corner's radius to (1.25 x its radius, Hubs'
  worked example), else unset;
- `tolerance = "ISO 2768-m"` (F1), the general tolerance the fab pack's hole tables head states, passed through as
  written: only the fab pack and the drawings read it (`checked=False`).

Light: imports `aicad.settings` and the units alone; the shop's words are `cnc_rules.shop_problem`'s, read on first
use."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity
from aicad.settings import Settings, setting


def _bad_cutter(cutter: object) -> str | None:
    if cutter is None or (isinstance(cutter, Quantity) and cutter.dim == "length" and cutter.value > 0):
        return None
    return "cutter is the cutter's diameter, a length > 0, like \"6mm\""


def _bad_tolerance(tolerance: object) -> str | None:
    if isinstance(tolerance, str) and tolerance.strip():
        return None
    return "tolerance is the general tolerance the hole tables state, a string like \"ISO 2768-m\""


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
    tolerance: str = setting(
        "ISO 2768-m", '"ISO 2768-m"',
        "the general tolerance the fab pack's hole tables and cam.md, and a machined part's\n"
        "drawing, state, passed through as written", check=_bad_tolerance, checked=False)


SETTINGS = (CncSettings,)  # the kit's `settings`
