"""`slicing.prints_ok` as a declaration. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import declares
from aicad.core.declaration import Declaration, Measured, check_part, short_name
from aicad.core.graph import ModelError, Ref
from aicad.core.part import Port
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source

HOW = ("auto", "tree", "none")


@dataclass(frozen=True, eq=False)
class PrintsOk(Declaration):
    """`slicing.prints_ok(part, ...)`: the function's own words. Never kept: it rests on the program and its profiles."""

    measured_by = Measured("aicad.kits.slicing.kernel.print_checks:measure_prints")
    levels = ("heavy",)
    keyed = False
    reads_world = False
    typical_seconds: ClassVar[float] = 30.0

    part: object = None
    clean: tuple = ()
    supports: str = "auto"
    within: Quantity | None = None

    def default_name(self) -> str:
        return f"slicing.prints_ok({short_name(self.part)})"


@declares()
def prints_ok(part, *, clean=(), supports: str = "auto", within=None, name: str | None = None) -> PrintsOk:
    """`part` (`process = "fdm"` or `"sla"`) is sliced for its printer by PrusaSlicer, and the sliced file, read back, makes it: all of
    it is laid, none of it in mid-air, on the bed; no support touches a face of `clean` (`self.seat.top`, or a face port), and a
    straight tool gets to every support to take it off. `supports`: "auto", the slicer's usual; "tree", branches, which touch less; "none",
    printed without. `within`: the longest it may take to print. The way up is the part's `print_direction`."""
    source, where = caller_source(), "slicing.prints_ok"
    part = check_part(part, where, source)
    clean = tuple(clean) if isinstance(clean, (list, tuple)) else (clean,)
    if not all(isinstance(f, Ref) or isinstance(f, Port) and f.kind == "face" for f in clean):
        raise ModelError(f"{where}(clean=) is faces no support may touch, [self.seat.top], got {value_text(clean)}", code="bad-check-args",
                         source=source)
    if supports not in HOW:
        raise ModelError(f"{where}(supports=) is one of {', '.join(map(repr, HOW))}, got {value_text(supports)}", code="bad-check-args",
                         source=source)
    if within is not None and not require(within, "time", f"{where} within", source).value > 0:
        raise ModelError(f"{where}(within=) is a time over 0: 5 * hour", code="bad-check-args", source=source)
    return PrintsOk(part=part, clean=clean, supports=supports, within=within, name=name, source=source)


__all__ = ["PrintsOk", "prints_ok"]
