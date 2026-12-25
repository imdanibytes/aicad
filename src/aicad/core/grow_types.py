"""The rules a process lays on a body grown in a plane (`GrowRules`): `Process.grow` gives them from the part's process
and settings, whichever kit the process is from, and the grown kit (`aicad.kits.grown`) lays the body out and draws it
under them. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace

SECTIONS = ("flat", "flanged")


@dataclass(frozen=True)
class GrowRules:
    """A process's shape rules for a grown body, in millimetres, degrees and MPa.

    `min_member`: the thinnest member width in the plane; `min_gap`: the narrowest opening; `inside_r`, `outside_r`:
    the least radius at an inside and an outside corner (0 allows sharp); `taper_deg`: the draft on the extruded side
    (0 for none); `directions`: the member angles allowed, in degrees mod 180 to the plane's u axis (None: any),
    matched to 1deg; `hollows`: a closed opening is "free", "cost" or "refused" (filled); under "cost" the form fills
    a closed opening whose area is under `hollow_cost` (mm^2: a core is not worth so small an opening; an interim
    rule, the objective's own cost of a core is a carry-over); `sizes`: discrete widths members snap up to (None:
    any; a member needing more than the largest raises GrowError); `tension`, `compression`: the allowable stresses
    before the brief's margin; `modulus` (MPa) the material's Young's modulus, for the compression members' buckling
    check (default 200 GPa, a steel's: a process hook sets its material's).

    An orthotropic material (wood along its grain, a print across its layers) gives `along`, the direction in the plane
    (degrees mod 180 to the u axis) that `tension`, `compression` and `modulus` hold along, and `across`, the
    `(tension, compression, modulus)` at right angles to it; a member between reads Hankinson's formula (`at`). None
    (the default): the same in every direction.

    `edge_kt`: the stress concentration a free edge may carry, its peak over its mean (`grown_ok`'s plane-stress read,
    spec §5c): 1.3 unless the process sets its own.

    `section`: the body's section where the `Grow` names none (spec §5d): "flat" (the outline swept at the full
    thickness) or "flanged" (a web with rims round it: a casting's or a moulding's whose faces the mould draws)."""

    min_member: float
    min_gap: float
    inside_r: float
    outside_r: float
    taper_deg: float = 0.0
    directions: tuple | None = None
    hollows: str = "free"
    hollow_cost: float = 0.0
    sizes: tuple | None = None
    tension: float = 100.0
    compression: float = 100.0
    modulus: float = 200_000.0
    along: float | None = None
    across: tuple | None = None
    edge_kt: float = 1.3
    section: str = "flat"

    def at(self, angle: float) -> tuple:
        """`(tension, compression, modulus)` of a member at `angle` (degrees to the u axis): the rules' own where
        `along` is None; else Hankinson's formula between them (along `along`) and `across` (at right angles), N = P Q
        / (P sin^2 t + Q cos^2 t), t the member's angle to `along` (the Wood Handbook, FPL-GTR-282 (2021) ch. 5,
        exponent 2; it serves a print's layers as well)."""
        if self.along is None or self.across is None:
            return self.tension, self.compression, self.modulus
        t = math.radians(angle - self.along)
        s2, c2 = math.sin(t) ** 2, math.cos(t) ** 2
        return tuple(p * q / (p * s2 + q * c2) for p, q in zip((self.tension, self.compression, self.modulus),
                                                                self.across))

    def scaled(self, strength: float, stiffness: float) -> "GrowRules":
        """These rules with their allowables x `strength` and their moduli x `stiffness`."""
        by = (strength, strength, stiffness)
        tension, compression, modulus = (a * k for a, k in zip((self.tension, self.compression, self.modulus), by))
        across = None if self.across is None else tuple(a * k for a, k in zip(self.across, by))
        return replace(self, tension=tension, compression=compression, modulus=modulus, across=across)
