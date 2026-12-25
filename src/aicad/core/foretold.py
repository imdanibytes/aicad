"""What a check foretells of the real thing: a reading somebody can take on the machine that is made, with what it should
be (`Foretold`). A check that solves for a number a person could measure (a gap, a deflection, a temperature) says so on its
result (`CheckResult.foretells`), and `aicad canary` puts them all on one sheet (`aicad.canary`).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.units import value_text
from aicad.errors import AicadError

# when a reading is taken, in this order: each asks more of the machine than the last, so what is wrong shows while it is
# still cheap and safe
STAGES = {
    "parts": "each part on the bench, before anything goes together",
    "together": "put together, nothing moved or powered",
    "by hand": "moved by hand, no power",
    "loaded": "a known load on it, no power",
    "running": "powered",
}


def granted(inputs) -> tuple:
    """What a check's `inputs` (`aicad.checks.Input`) take for granted, in words, a guess or a stated figure before what was
    worked out from others: the first to look at when a reading is off."""
    return tuple(map(str, sorted((i for i in inputs if i.provenance != "measured"), key=lambda i: i.provenance == "derived")))


@dataclass(frozen=True)
class Foretold:
    """One reading of the real thing: `what` is read and `how`, in words, in `unit`, at a `stage` (`STAGES`). `likely` is what
    the design says it is and `low` and `high` the range it says it is sure of (None: that end is not known; both None: it
    gives no range). `at_least` and `at_most` are what the design needs of it: with neither these nor a range no reading
    could be wrong, and it is refused (`bad-kit`). `parts` are the paths of the parts it rests on (empty: everything below
    the part whose check says it), and `assumes` what the number takes for granted, in words."""

    what: str
    how: str
    unit: str
    stage: str
    likely: float | None = None
    low: float | None = None
    high: float | None = None
    at_least: float | None = None
    at_most: float | None = None
    parts: tuple = ()
    assumes: tuple = ()

    def __post_init__(self):
        if self.stage not in STAGES or all(v is None for v in (self.low, self.high, self.at_least, self.at_most)):
            raise AicadError(f"Foretold({value_text(self.what)}): its stage is one of {', '.join(STAGES)}, and it gives a range (low, high) or "
                             f"what the design needs (at_least, at_most)", code="bad-kit")
