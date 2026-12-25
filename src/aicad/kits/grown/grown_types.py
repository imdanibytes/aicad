"""A grown body's plain data (grown bodies spec): its brief, its layout and its drawn region, and what refuses one. The
rules it is laid out under are the core's (`aicad.core.grow_types.GrowRules`, from the part's process). Pure Python:
never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError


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


@dataclass(frozen=True)
class Flanged:
    """A flanged section's figures (grown bodies spec §5d): the web's thickness `web` (centred in the body's
    thickness) and the width `rim` (mm, in the plane) of the full-thickness rim along every edge of the outline."""

    web: float
    rim: float
