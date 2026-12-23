"""One setup of a route as a case (`aicad.core.situation`): the part as it is being cut, not as it runs in service.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass

from aicad.core.situation import Case, given
from aicad.core.units import degC

SHOP = 20 * degC  # a part is cut at the shop's temperature, whatever it runs at


@dataclass(frozen=True, eq=False)
class SetupCase(Case):
    """What the core's case says (the part at `SHOP`), and what belongs to the route: the `contacts` that hold the part
    (`clamping.PressPoint`), each clamp's force in `clamps`, the `cuts` that push on it (`(force, point, tool)`), and
    where there is material by the setup's end, `stands` (points -> bool: a half-cut block has no exact body)."""

    during: str = "making"
    contacts: tuple = ()
    clamps: dict | None = None
    cuts: tuple = ()
    stands: Callable | None = None


def setup_case(setup, part, stage, cuts, stands) -> SetupCase:
    """`setup` of `part` carried out (`stage`) as a case."""
    return SetupCase(setup.name, given(part, temperature=SHOP), setup.source, contacts=tuple(stage.contacts),
                     clamps=stage.clamps, cuts=tuple(cuts), stands=stands)
