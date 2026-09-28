"""Placement (spec §3.3): where a sketch, a placed feature or (from Task 7)
a child part is built. Pure Python: this records intent;
`aicad.kernel.evaluate.placement_frame` computes the frame.

- `.on(ref, offset=(u, v), lift=h, turn=a)`: built in `ref`'s frame (one
  planar face by its nominal frame, a datum, a datum pattern's instance or
  an origin), `offset` along its u and v from its origin, raised `lift`
  along its n, then turned `turn` about its n (right-handed:
  counterclockwise as you face the frame from the n side).
- `.at(x, y, z=0*mm, turn=0*deg)`: `.on(<owner>.origin, offset=(x, y),
  lift=z, turn=turn)`. The owner is not known before assignment, so the
  placement records `ref=None`, "the owner's origin", resolved when the
  feature is evaluated.

The placed thing's own (+x, +y, +z) land on the target frame's (u, v, n).
Nothing placed at all sits on the owner's origin, as `.at(0*mm, 0*mm)`."""
from dataclasses import dataclass
from typing import Self

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, deg, mm, require, to_mm
from aicad.errors import AicadError, caller_source


@dataclass(frozen=True)
class Placement:
    """A recorded placement: `ref` as given (a face `Ref`, a `Datum`, a
    `DatumRef`, an `Origin`; None for the owner's origin), `offset` (u, v)
    and `lift` in mm, `turn` in degrees, and the user's line (`source`)."""

    ref: object
    offset: tuple[float, float] = (0.0, 0.0)
    lift: float = 0.0
    turn: float = 0.0
    source: str | None = None


def _offset(offset: object, source: str | None) -> tuple[float, float]:
    if not isinstance(offset, (tuple, list)) or len(offset) != 2:
        raise ModelError(
            f"offset must be (u, v), two lengths like (5*mm, 0*mm), got {offset!r}", code="bad-feature-args",
            source=source,
        )
    return (to_mm(offset[0], "offset u", source), to_mm(offset[1], "offset v", source))


class Placeable:
    """`.on()` and `.at()` for anything placed in a frame. A subclass
    implements `_set_placement(p)`: a feature records it and returns itself;
    a `Sketch`, a value, returns a placed copy."""

    def on(
        self, ref: object, offset: tuple[Quantity, Quantity] = (0 * mm, 0 * mm), lift: Quantity = 0 * mm,
        turn: Quantity = 0 * deg,
    ) -> Self:
        source = caller_source()
        placement = Placement(
            ref, _offset(offset, source), to_mm(lift, "lift", source),
            require(turn, "angle", "turn", source).value, source,
        )
        return self._set_placement(placement)

    def at(self, x: Quantity, y: Quantity, z: Quantity = 0 * mm, turn: Quantity = 0 * deg) -> Self:
        source = caller_source()
        placement = Placement(
            None, (to_mm(x, "at x", source), to_mm(y, "at y", source)), to_mm(z, "at z", source),
            require(turn, "angle", "turn", source).value, source,
        )
        return self._set_placement(placement)

    def _set_placement(self, p: Placement) -> Self:
        raise AicadError(f"{type(self).__name__} does not define _set_placement()")  # an aicad bug
