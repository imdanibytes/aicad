"""The fab pack's declarations (F1 spec §1.2): records `checks()` may yield beside its checks. A record is not a
`Declaration`: it is never run, cached or printed as a check (the router keeps its check count); the pack reads it
(`kernel.measure.records_of`). Pure Python."""
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.errors import caller_source


@dataclass(frozen=True)
class Record:
    """What `checks()` may yield that is a fact for the pack, not a check; `source` is the caller's line."""

    source: str | None = None


@dataclass(frozen=True)
class Buy(Record):
    """`designation` an item the model draws no body for, `qty` how many, `unit` ("each", "m", "ml"), `why` what it is
    for. Its BOM row reads `source: declared`."""

    designation: str = ""
    qty: float = 1
    unit: str = "each"
    why: str = ""
    spec: str | None = None  # where the item is specified (buy's `source=`: a URL, a datasheet)


def buy(designation: str, qty, *, unit: str = "each", why: str, source: str | None = None) -> Buy:
    """A BOM row for something bought that the model draws no body for (the gas strut, the PSU, a tube of
    threadlocker), in `checks()`: `buy("Mean Well LRS-350-24", 1, why="the 24V supply")`. `qty` is over 0; `why` says
    what it is for; `unit` is "each" unless it is sold by length or volume ("m", "ml"). `source` is where the item is
    specified (a URL or a datasheet), written in the row's note. Its row reads `source: declared`."""
    from aicad.checks import _CHECKING

    line = caller_source()
    if _CHECKING.get() is None:
        raise ModelError("buy(...) goes in checks(): yield it there, as in yield buy(\"PSU\", 1, why=\"what it is for\")",
                         code="bad-check-args", source=line)
    if not isinstance(designation, str) or not designation.strip():
        raise ModelError("buy needs a designation, the item's name: buy(\"PSU\", 1, why=\"what it is for\")",
                         code="bad-check-args", source=line)
    if isinstance(qty, bool) or not isinstance(qty, (int, float)) or not qty > 0:
        raise ModelError(f"buy(\"{designation}\"): the quantity must be a number over 0; fix: buy(\"{designation}\", "
                         f"1, why=\"what it is for\")", code="bad-check-args", source=line)
    if not isinstance(why, str) or not why.strip():
        raise ModelError(f"buy({designation}) says nothing of what it is for; fix: buy(\"{designation}\", {qty:g}, "
                         f"why=\"what it is for\")", code="bad-check-args", source=line)
    return Buy(line, designation.strip(), qty, unit, why.strip(), source)
