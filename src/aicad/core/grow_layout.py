"""A grown body's layout (grown bodies spec §4): the least-weight members that carry a brief's loads to its supports
inside its space, sized by the process's rules. Pure Python: never imports OCP or `aicad.kernel`.

Plane coordinates (u, v) in mm, forces in N, stresses in MPa."""
from dataclasses import dataclass

from aicad.core.grow_rules import GrowRules


@dataclass(frozen=True)
class Brief2D:
    """What a planar grown body must do. `space`: the outer loop then hole loops, each a list of (u, v) (closed
    implicitly); `keep`, `avoid`: tuples of loops; `cases`: load cases, each a tuple of ((u, v), (fu, fv));
    `supports`: ((u, v), fixes) with fixes "uv", "u" or "v"; `thickness` (mm) the extrusion's; `margin` the safety
    factor on the allowables."""

    space: tuple
    keep: tuple
    avoid: tuple
    cases: tuple
    supports: tuple
    thickness: float
    margin: float = 3.0


@dataclass(frozen=True)
class Member:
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
    and the worst equilibrium `residual` over the cases (N)."""

    members: tuple
    volume: float
    envelope_volume: float
    residual: float


def layout(brief: Brief2D, rules: GrowRules) -> Layout:
    """The least-weight layout carrying every case of `brief` under `rules` (plan T1)."""
    raise NotImplementedError("grow_layout.layout: plan T1")
