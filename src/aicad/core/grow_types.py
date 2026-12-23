"""A grown body's plain data (grown bodies spec): the rules a process lays on it (`GrowRules`, read from the
part's process and settings, `Process.grow`), its brief, its layout and its drawn region. The solving and drawing are
`aicad.grow`'s (the numerics: layout, forms, plane stress) and the kernel's (`aicad.kernel.grow`: the solid and
`grown_ok`). Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace

from aicad.errors import AicadError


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


class GrowError(AicadError, ValueError):
    """A brief no layout can meet: a load outside the space, or one no member inside it can carry (named by its
    point). Also a `ValueError`."""


@dataclass(frozen=True)
class Brief2D:
    """What a planar grown body must do. `space`: the outer loop then hole loops, each a list of (u, v) (closed
    implicitly); `keep`, `avoid`: tuples of loops; `cases`: load cases, each a tuple of ((u, v), (fu, fv));
    `supports`: ((u, v), fixes) with fixes "uv", "u" or "v" (held both ways along those axes) or a signed contact
    "u+", "u-", "v+", "v-", combinable ("u+v", "u-v+"): a face that can only push the body the way its sign names
    (a register, a seat; it never pulls); any other string raises GrowError; `thickness` (mm) the extrusion's; `margin` the safety
    factor on the allowables. `holes`: the holes the brief states (`Grow.hole`), each `((u, v), bore radius,
    ring's outer radius)`: each is also a keep (its ring, in `keep`) and an avoid (its bore, in `avoid`); listed here
    so the form draws them as exact circles and `grown_ok` reads their walls and roundness."""

    space: tuple
    keep: tuple
    avoid: tuple
    cases: tuple
    supports: tuple
    thickness: float
    margin: float = 3.0
    holes: tuple = ()


@dataclass(frozen=True)
class GrownMember:
    """A laid-out member from `a` to `b` (u, v): `forces` per load case (N, tension +), `force` the governing one
    (largest magnitude), `width` its sized width in the plane (mm)."""

    a: tuple
    b: tuple
    force: float
    forces: tuple
    width: float



@dataclass(frozen=True)
class Layout:
    """The members, their total `volume` (mm^3), the `envelope_volume` (the space minus avoid, times the thickness)
    and the worst equilibrium `residual` over the cases (N). `reactions`: per support, in the brief's order, per case,
    the (u, v) reaction the support puts on the body (N; a support sharing its point with another reports their sum;
    a direction it does not fix 0)."""

    members: tuple
    volume: float
    envelope_volume: float
    residual: float
    reactions: tuple = ()


class GrowFormError(AicadError, ValueError):
    """A grown body's form that cannot be drawn: a keep outside the space (`grow-keep`), nothing inside it
    (`grow-empty`), a region in several pieces (`grow-pieces`) or an unknown form (`grow-form`)."""

    code = "grow-form"


@dataclass(frozen=True)
class GrownLoop:
    """One closed loop of segments (see the module's docstring), each ending where the next starts."""

    segments: tuple



@dataclass(frozen=True)
class Region:
    """A drawn region: its outer loops (one piece expected) and its holes' loops."""

    outer: tuple
    holes: tuple


SECTIONS = ("flat", "flanged")


@dataclass(frozen=True)
class Flanged:
    """A flanged section's figures (grown bodies spec §5d): the web's thickness `web` (centred in the body's
    thickness) and the width `rim` (mm, in the plane) of the full-thickness rim along every edge of the outline."""

    web: float
    rim: float
