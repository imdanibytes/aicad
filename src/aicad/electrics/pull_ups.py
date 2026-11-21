"""Controllers' input pull-ups (open core spec §4.7, O5 T3): what a signal input draws where its port states no
`amps=` (W3 Decision 13: a signal circuit's cables are fit-checked, not rated, at that current).

The figure is a controller's, never the core's: a signal input's current is

1. its port's own `Power.signal("in", amps=)` (E7), as its board states it; else
2. its controller's pull-up: the first part at the input or at the circuit's source (a board driving a driver's
   step input), else in the model (the machine's controller, which every signal of its own reads: a converter
   between the board and a speed controller), whose `spec` names a board a kit declares one for (`declare`: the
   cnc kit's grbl 5mA on the MKS DLC32); else
3. not found: the load has no figure, its rule says what to give, and its cables are fit-checked at no current.

A kit declares its controllers' pull-ups on import (`declare(board, PullUp(...))`); `of` loads the built-in kits
first (`aicad.kit.kits`), so a model whose kits were never imported reads the same figure.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.part import port_origin
from aicad.core.part_fields import optional
from aicad.core.units import Quantity
from aicad.errors import AicadError

PULL_UPS: dict = {}  # a controller board's spec name -> its inputs' `PullUp`, as a kit declares it (`declare`)


@dataclass(frozen=True)
class PullUp:
    """A controller's input pull-up: `amps` what each input draws, `rule` how a cable's current names it
    (`"signal: 5mA (grbl's pull-up)"`), `source` where the figure comes from."""

    amps: Quantity
    rule: str
    source: Source


def declare(board: str, pull_up: PullUp) -> PullUp:
    """Declare `pull_up` for the controller board named `board` (its `BoardSpec.name`): a kit's, on import. A board
    has one: a second, different one is refused, naming both."""
    found = PULL_UPS.get(board)
    if found is not None and found != pull_up:
        raise AicadError(f"pull-up: board {board} has {found.rule} already; refused {pull_up.rule}")
    PULL_UPS[board] = pull_up
    return pull_up


def _board(part) -> str | None:
    """The controller board `part` is (its `spec`'s name), else None."""
    if part is None or optional(type(part), "spec") is None:  # its class's: never records the part
        return None
    return getattr(optional(part, "spec"), "name", None)


def of(*ports, root=None) -> PullUp | None:
    """The pull-up of the first of `ports`' parts that is a controller a kit declares one for (the input's own, then
    its circuit's source's), else of the first such part below `root` (the model's controller), else None."""
    from aicad.core.graph import walk
    from aicad.kit import kits

    kits()  # the built-in kits declare theirs on import
    parts = [port_origin(p).owner for p in ports if p is not None]
    for part in [*parts, *(walk(root) if root is not None else ())]:
        name = _board(part)
        if name in PULL_UPS:
            return PULL_UPS[name]
    return None


def rules() -> tuple:
    """Every declared pull-up's rule (a cable's current names the one it reads)."""
    return tuple(dict.fromkeys(p.rule for p in PULL_UPS.values()))


__all__ = ["PULL_UPS", "PullUp", "declare", "of", "rules"]
