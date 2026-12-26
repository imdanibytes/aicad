"""What dents and waves take off the load a thin round wall buckles at (`RoundWall.lowest`): the published design factors of NASA
SP-8007 Rev 2, Buckling of Thin-Walled Circular Cylinders (2020, NTRS 20205011530). A real wall is never quite round, and
buckles at a share of what a perfect one would: the thinner it is for its radius, the smaller a share. The factors lie
under the cylinders tested, of metal and of layers; they are no mean of them.

- Pressed along its length: 1 - 0.901 (1 - e^-φ), φ = (r/t)^½ / 16 (its equations 9 and 10, for r/t under 1500).
- With ribs, t is the plain wall's that bends as stiffly for its section (equations 60 and 61). Close, heavy ribs have a
  factor of their own, 0.65; where light ribs end and heavy ones start is not known, so the lower of the two is taken.
- Pressed from outside: 0.5625 (0.75 with close, heavy ribs, not used). Twisted: 0.67.
- Loads that come together add up along a straight line, each at its own share.

Pure Python: `kernel.dented` reads the wall off the mesh."""
from dataclasses import dataclass
from math import exp, sqrt

RIBBED = 0.65  # the most, pressed along its length, of a wall with ribs
OUTSIDE, TWISTED = 0.5625, 0.67
STANDS_OUT = 1.1  # a wall that bends as one this many times thicker than its metal would make has ribs
THINNEST = 1500.0  # r/t: no cylinder thinner was tested


@dataclass(frozen=True)
class RoundWall:
    """A round wall that buckles: its radius `r`, the thickness `t` of the plain wall as stiff, and `metal`, that of its
    metal spread evenly (mm); `along`, `round` and `twist`, the shares of what the load does to buckle it that come of the
    wall being pressed along its length, squeezed round, and sheared (they add up to 1; one below 0 holds it round)."""

    r: float
    t: float
    metal: float
    along: float = 1.0
    round: float = 0.0
    twist: float = 0.0

    @property
    def ribbed(self) -> bool:
        return self.t > STANDS_OUT * self.metal

    @property
    def pressed(self) -> float:
        """The share of a perfect wall's load it is sure of, pressed along its length."""
        got = 1 - 0.901 * (1 - exp(-sqrt(self.r / self.t) / 16))
        return min(got, RIBBED) if self.ribbed else got

    @property
    def lowest(self) -> float:
        """The share of the perfect wall's load it is sure of, loaded as it is."""
        taken = sum(max(share, 0) / factor + min(share, 0) for share, factor in
                    ((self.along, self.pressed), (self.round, OUTSIDE), (self.twist, TWISTED)))
        return min(1 / taken, 1.0) if taken > 0 else 1.0


__all__ = ["THINNEST", "RoundWall"]
