"""The wood kit's settings (open core spec §4.4): `[wood]` (the table), solid wood's seasonal movement
(`aicad.kits.wood.wood_rules` gives the sources), an `aicad.settings.Settings` declared by the kit's `Kit(settings=...)`
and read through `Profile.settings("wood")`: `rh = ["30%", "65%"]`, the indoor relative humidity's range over the year
(a heated home's dry winter to a humid summer, typical), `temperature = 21` (°C), and `made = "8%"`, the moisture
content the wood is worked at (kiln-dried furniture stock): a board shrinks from `made` to the driest season's
equilibrium moisture content and swells to the dampest's. `stock = [{ quarter = "5/4", width = "200mm", length = "3m",
species = "white_oak" }, ...]`, the rough boards the yard sells that the cut list lays the blanks out on
(`aicad.kits.wood.wood_layout`): each a quarter (4/4 to 16/4), a width and a length, and optionally the species (a
material name) it is sold in, else any; unset (None), 150, 200 and 250mm wide by 2.4, 3.0 and 3.6m in every quarter
(`wood_rules.STOCK_SOLD`, typical). Each held as `(quarter, width, length, species or None)`.

Light: imports `aicad.settings` and the units alone; the quarters sold are `wood_rules.QUARTERS`, read on first
use."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity
from aicad.settings import Settings, read_number, read_quantity, refused, setting


def _percent(raw) -> float | None:
    """`"30%"`, `"30 %"` or 30 as 30.0; None for anything else."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str) and raw.strip().endswith("%"):
        try:
            return float(raw.strip()[:-1])
        except ValueError:
            return None
    return None


def _read_rh(raw, filename: str, key: str):
    return tuple(_percent(r) for r in raw) if isinstance(raw, list) else None


def _read_made(raw, filename: str, key: str):
    return _percent(raw)


def _bad_rh(value) -> str | None:
    """Why a `[wood] rh` is not one: two percentages from 0 to 95, the drier first or equal."""
    if not isinstance(value, tuple) or len(value) != 2 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 95
            for v in value) or value[0] > value[1]:
        return "expected two relative humidities from 0% to 95%, the drier first, like [\"30%\", \"65%\"]"
    return None


def _bad_temperature(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not -10 <= value <= 50:
        return "expected a temperature in °C from -10 to 50, like 21"
    return None


def _bad_made(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 4 <= value <= 20:
        return "expected a moisture content from 4% to 20%, like \"8%\" (kiln-dried furniture stock)"
    return None


_STOCK_TEXT = ("expected the boards sold, each a table of quarter (4/4 to 16/4), width and length (lengths over 0, "
               "a width up to 1m, a length up to 12m) and optionally species (a material name), like "
               "[{ quarter = \"5/4\", width = \"200mm\", length = \"3m\" }]")


def _bad_stock(value) -> str | None:
    """Why a `[wood] stock` is not one: None, or one or more `(quarter, width, length, species or None)`."""
    if value is None:
        return None
    from aicad.kits.wood.wood_rules import QUARTERS

    def bad_length(q, most):
        return not isinstance(q, Quantity) or q.dim != "length" or not math.isfinite(q.value) or \
            not 0 < q.value <= most

    if not isinstance(value, tuple) or not value or any(
            not isinstance(b, tuple) or len(b) != 4 or b[0] not in [q[0] for q in QUARTERS]
            or bad_length(b[1], 1000) or bad_length(b[2], 12000)
            or not (b[3] is None or (isinstance(b[3], str) and b[3])) for b in value):
        return _STOCK_TEXT
    return None


def _read_stock(raw, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or not raw or not all(
            isinstance(b, dict) and set(b) <= {"quarter", "width", "length", "species"}
            and {"quarter", "width", "length"} <= set(b) for b in raw):
        raise refused(filename, key, _STOCK_TEXT)
    return tuple((b["quarter"], read_quantity(b["width"], "length", filename, key),
                  read_quantity(b["length"], "length", filename, key), b.get("species"))
                 for b in raw)


@dataclass(frozen=True)
class WoodSettings(Settings):
    """`[wood]`: the indoor humidity's seasonal range (%), the temperature (°C), the moisture content the wood is
    worked at (%) and the boards sold (None: the defaults) (the module docstring)."""

    section: ClassVar[str] = "wood"
    help: ClassVar[str] = (
        "solid wood's year, read on wood parts (wood-stock's movement, wood.seasonal, wood.movement_ok, the fab\n"
        "pack's wood.md); the sorption model and coefficients are in aicad.kits.wood.wood_rules")

    rh: tuple = setting(
        (30.0, 65.0), '["30%", "65%"]',
        "the year's driest and dampest indoor relative humidity: the wood's moisture content\n"
        "swings between their equilibria", read=_read_rh, check=_bad_rh)
    temperature: float = setting(21.0, "21", "degrees C the humidities are read at, -10 to 50", read=read_number,
                                 check=_bad_temperature)
    made: float = setting(
        8.0, '"8%"',
        "the moisture content the wood is worked at: it shrinks from it to the driest, swells to the\n"
        "dampest", read=_read_made, check=_bad_made)
    stock: tuple | None = setting(
        None, '[{ quarter = "5/4", width = "200mm", length = "3m" }]',
        "an example (default: 150, 200 and 250mm\n"
        "wide by 2.4, 3.0 and 3.6m in every quarter): the boards the yard sells, each a quarter, width and length\n"
        "and optionally species; wood.md's boards to buy are laid out on them", read=_read_stock, check=_bad_stock)


SETTINGS = (WoodSettings,)  # the kit's `settings`
