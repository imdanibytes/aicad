"""The slider-crank's closed form (W2, GitHub #88): where a crank's rod and its slider stand at a crank angle, as a
`mech.Linkage` of a crank, a rod pinned to it and a slider on a line (`LinkSlide`) solves them, so a sub-assembly
holding the rod and the slider (an engine's cylinder) places them itself, from the parent's param, before the
parent's linkage exists.

    rod, piston = mech.slider_crank(self.crank_angle, crank=40 * mm, rod=140 * mm, along=(0, 1), throw=180 * deg)
    self.rod.at(0 * mm, rod[0] * mm, rod[1] * mm, turn=rod[2] * deg, axis="+x")

A nested link is placed by its own sub-assembly's build(), and the motion is made later, in the parent's build(),
whose tree is then frozen (`frozen-part`: a sub-assembly's geometry is its params', as the build cache keys it): so
the parent's motion cannot place it, and the sub-assembly reads the pose here instead, the one copy of the closed
form; `linkage-pose` still checks, when the motion is first used, that it stands where the linkage's own solve
(Newton's) puts it.

**The geometry**, in the linkage's plane (its u and v, mm): the crank turns about the plane's origin, anticlockwise
(u toward v) as `at` grows; its pin `crank` out from the origin, at `throw` round from the slider's line at `at` 0.
The slider moves on the line along `along` (a (u, v) direction, as `LinkSlide`'s), `offset` to its left (along the
line's normal, `along` turned +90deg), on the far side of the pin along the line; the rod runs `rod` from the crank
pin (its own origin) to the slider's pin (the slider's own origin). Each pose is `(u, v, turn)`, mm, mm and deg, as
`Linkage.pose` gives it: the rod's turn is 0 where it lies along the line (as built: drawn along `along` from its
own origin), the slider is never turned.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from typing import NamedTuple

from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.linkage import LinkageError


class SliderCrank(NamedTuple):
    """`slider_crank`'s answer: the rod's and the slider's `(u, v, turn)` (mm, mm, deg) in the linkage's plane."""

    rod: tuple
    slider: tuple


def _value(x, dimension: str, what: str, source) -> float:
    """A number (deg or mm) or a quantity of `dimension`, as a float in deg or mm."""
    if isinstance(x, Quantity):
        return require(x, dimension, what, source).value
    if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x):
        return float(x)
    raise LinkageError(f"{what} is a {dimension} (or a number of {'deg' if dimension == 'angle' else 'mm'}), got "
                       f"{value_text(x)}", source=source)


def slider_crank(at, *, crank, rod, along=(0, 1), throw=0 * deg, offset=0 * mm) -> SliderCrank:
    """The rod's and the slider's poses at crank angle `at` (the module docstring): `(rod, slider)`, each `(u, v,
    turn)`. `bad-linkage` for a rod too short to reach the line at every crank angle (`rod` over `crank` plus
    `|offset|`), a crank or rod not over 0, or a zero `along`."""
    source = caller_source()
    a = _value(at, "angle", "slider_crank at", source)
    r = _value(crank, "length", "slider_crank crank", source)
    length = _value(rod, "length", "slider_crank rod", source)
    t0 = _value(throw, "angle", "slider_crank throw", source)
    e = _value(offset, "length", "slider_crank offset", source)
    if not (isinstance(along, (tuple, list)) and len(along) == 2
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in along)):
        raise LinkageError(f"slider_crank along is the slider's line as a (u, v) direction, (0, 1), got "
                           f"{value_text(along)}", source=source)
    size = math.hypot(*along)
    if not size > 0:
        raise LinkageError("slider_crank along is a direction: not (0, 0)", source=source)
    if not r > 0 or not length > 0:
        raise LinkageError(f"slider_crank's crank and rod are over 0, got crank {r:g}mm and rod {length:g}mm",
                           source=source)
    if not length > r + abs(e):
        raise LinkageError(f"slider_crank's rod ({length:g}mm) does not reach the slider's line at every crank angle: "
                           f"make it longer than the crank plus the offset ({r + abs(e):g}mm)", source=source)
    du, dv = (c / size for c in along)
    nu, nv = -dv, du  # the line's normal: `along` turned +90deg
    turn = math.radians(a + t0)
    s, t = r * math.cos(turn), r * math.sin(turn)  # the crank pin along the line and along its normal
    across = e - t
    reach = s + math.sqrt(length ** 2 - across ** 2)  # the slider's pin along the line
    pin = (s * du + t * nu, s * dv + t * nv)
    slid = (reach * du + e * nu, reach * dv + e * nv)
    return SliderCrank((*pin, math.degrees(math.asin(across / length))), (*slid, 0.0))
