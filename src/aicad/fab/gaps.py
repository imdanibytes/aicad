"""The fab pack's gaps (F1, spec principle 1): a value the pack could not fill, never a blank cell. Each names where
it is, what is missing and what would fill it."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Gap:
    """`where` (a joint "x.left–x.bed", a part's path), `what` is missing ("no stock length fits M5 into a 4mm blind
    tap past a 6mm grip: shortest 12 (bottoms by 2)"), `fill` what would fill it (a deeper tap, `screw_fits(...)`)."""

    where: str
    what: str
    fill: str
