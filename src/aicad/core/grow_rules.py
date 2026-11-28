"""The rules a process lays on a grown body (grown bodies spec §5a): what a `Grow` may lay out and how it is drawn, read
from the part's process and settings (`Process.grow`). Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass


@dataclass(frozen=True)
class GrowRules:
    """A process's shape rules for a grown body, in millimetres, degrees and MPa.

    `min_member`: the thinnest member width in the plane; `min_gap`: the narrowest opening; `inside_r`, `outside_r`:
    the least radius at an inside and an outside corner (0 allows sharp); `taper_deg`: the draft on the extruded side
    (0 for none); `directions`: the member angles allowed, in degrees mod 180 to the plane's u axis (None: any),
    matched to 1deg; `hollows`: a closed opening is "free", "cost" (adds `hollow_cost` mm^2 to the objective) or
    "refused" (filled); `sizes`: discrete widths members snap up to (None: any); `tension`, `compression`: the
    allowable stresses before the brief's margin; `modulus` (MPa) the material's Young's modulus, for the compression
    members' buckling check (default 200 GPa, a steel's: a process hook sets its material's)."""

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
