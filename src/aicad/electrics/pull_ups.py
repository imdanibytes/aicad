"""Controllers' input pull-ups (open core spec §4.7, O5 T3): what a signal input draws where its port states no
`amps=` (W3 Decision 13: a signal circuit's cables are fit-checked, not rated, at that current).

The figure is a controller's, never the core's: a signal input's current is

1. its port's own `Power.signal("in", amps=)` (E7), as its board states it; else
2. its controller's pull-up: the first part at the input or at the circuit's source (a board driving a driver's
   step input) whose `spec` names a board a kit declares one for (`declare`: the cnc kit's grbl 5mA on the MKS
   DLC32); else, where neither is a controller board (`controllers`: a kit's board spec types), the first such part
   in the model (the machine's controller, which every signal of its own reads: a converter between the board and a
   speed controller). An input on, or driven by, a controller board with none declared has none: never another
   board's (an Arduino's input never reads grbl's 5mA from an MKS DLC32 elsewhere in the model); else
3. not found: the load has no figure, its rule says what to give, and its cables are fit-checked at no current.

A kit declares its controllers' pull-ups and its board spec types on import (`declare(board, PullUp(...))`,
`controllers(BoardSpec)`); `of` loads the built-in kits first (`aicad.kit.kits`), so a model whose kits were never
imported reads the same figure.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.part import port_origin
from aicad.core.part_fields import optional
from aicad.core.units import Quantity
from aicad.errors import AicadError

PULL_UPS: dict = {}  # a controller board's spec name -> its inputs' `PullUp`, as a kit declares it (`declare`)
CONTROLLERS: set = set()  # the spec types of controller boards, as kits declare them (`controllers`)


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


def controllers(*spec_types: type) -> None:
    """Declare `spec_types` the specs of controller boards (a kit's, on import: the cnc kit's `BoardSpec`): an input
    on, or driven by, a part with one reads its own board's declared pull-up or none, never the model's."""
    CONTROLLERS.update(spec_types)


def _controller(part) -> bool:
    """Whether `part` is a controller board (its `spec` one of `CONTROLLERS`)."""
    if part is None or optional(type(part), "spec") is None:
        return False
    return isinstance(optional(part, "spec"), tuple(CONTROLLERS))


def _board(part) -> str | None:
    """The controller board `part` is (its `spec`'s name), else None."""
    if part is None or optional(type(part), "spec") is None:  # its class's: never records the part
        return None
    return getattr(optional(part, "spec"), "name", None)


def of(*ports, root=None) -> PullUp | None:
    """The pull-up of the first of `ports`' parts that is a controller a kit declares one for (the input's own, then
    its circuit's source's); else None where one of them is a controller board (its own: none declared); else that of
    the first such part below `root` (the model's controller), else None."""
    from aicad.core.graph import walk
    from aicad.kit import kits

    kits()  # the built-in kits declare theirs on import
    parts = [port_origin(p).owner for p in ports if p is not None]
    for part in parts:
        if _board(part) in PULL_UPS:
            return PULL_UPS[_board(part)]
    if root is None or any(_controller(p) for p in parts):  # an undeclared board's input: never another board's
        return None
    for part in walk(root):
        if _board(part) in PULL_UPS:
            return PULL_UPS[_board(part)]
    return None


def rules() -> tuple:
    """Every declared pull-up's rule (a cable's current names the one it reads)."""
    return tuple(dict.fromkeys(p.rule for p in PULL_UPS.values()))


__all__ = ["CONTROLLERS", "PULL_UPS", "PullUp", "controllers", "declare", "of", "rules"]
