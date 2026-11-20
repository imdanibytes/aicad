"""A part's probes (simulation mode, `aicad.sim`): `probe(name, value)` is one named reading that a part's
`probes()` yields. Declared in core, as a check is, so a kit (`flex.probes`) declares readings without importing the
runner; `aicad.sim` reads them over a sweep and still exports both names. Pure Python."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, _symbol, value_text
from aicad.errors import caller_source

__all__ = ["Probe", "probe"]


@dataclass(frozen=True)
class Probe:
    """One reading: its `name`, its `value` (a float in its `unit`; a quantity's own unit, `MPa` for a stress), the
    quantity's `dim` (None for a plain number) and the `source` line that declared it. `path` is the part whose
    `probes()` yielded it (set as it is read)."""

    name: str
    value: float
    unit: str = ""
    dim: str | None = None
    source: str | None = None
    path: str = ""


def probe(name: str, value, *, unit: str | None = None) -> Probe:
    """A probe of a part's `probes()`: a reading named `name`, `value` a Quantity (its unit kept: `3.2*N` reads in N,
    a pressure in MPa; `unit=` one of its override units reads it in that: `unit="bar"`) or a plain number, whose
    `unit=` names it (`unit="%"` for a strain, `""` for a ratio)."""
    source = caller_source()
    if not isinstance(name, str) or not name.strip():
        raise ModelError(f"sim.probe needs a non-empty name, got {value_text(name)}", code="bad-probe", source=source)
    if isinstance(value, Quantity):
        if unit is None:
            number, unit_text, dim = float(value.value), _symbol(value.dim, ascii_=False), value.dim
        else:
            from aicad.settings import _UNIT

            to = _UNIT.get(unit)
            if to is None or to.dim != value.dim:
                known = ", ".join(u for u, q in _UNIT.items() if q.dim == value.dim) or "none"
                raise ModelError(f"sim.probe {name!r}: {value} reads in {_symbol(value.dim)} or, with unit=, one of "
                                 f"its units ({known}); got unit={unit!r}", code="bad-probe", source=source)
            number, unit_text, dim = float(value.value / to.value), unit, value.dim
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        number, unit_text, dim = float(value), unit or "", None
    else:
        raise ModelError(f"sim.probe {name!r} reads a quantity (3.2*N) or a number (with unit=), got "
                         f"{value_text(value)}", code="bad-probe", source=source)
    if not math.isfinite(number):
        raise ModelError(f"sim.probe {name!r} is not a finite number ({number})", code="bad-probe", source=source)
    return Probe(name.strip(), number, unit_text, dim, source)
