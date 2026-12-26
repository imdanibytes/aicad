"""The aero kit, `from aicad.kits import aero`: what the air does to things that move through it, by quick sums that need no mesh.

    class Tube(Part):
        def build(self): ...
        def in_air(self):
            return [aero.RoundBody([(0, 0), (90, 20), (600, 20)])]    # a nose, then 40mm across: (along z, radius) in mm

    class Dart(Assembly):
        def build(self): ...
        def checks(self):
            yield aero.flies_straight(nose=(0, 0, -1), speed=20_000 * mm / s, margin=40 * mm)

A part says what of it is in the air by a method `in_air()` that gives a list of `aero.RoundBody` (a round body) and `aero.Vane` (a thin wing), in its
own axes. A check reads them all off the finished design, each where its part stands, and works them out together, so each is in
the others' air. The kit knows nothing of what they are: the `wing` kit describes its wings so, and one part of your own needs no kit.

A part that drives air says so by `aero.Wash` in the same list, as `propeller.Propeller` does, and `aero.kernel.wash_measured` reads what stands
in it off the design.

The propeller kit builds on the same wing sections and lattice (`wing_sections`, `wing_surface`), with its own sums for what turns. For the
drag of a blunt body, or air that breaks away, solve the flow itself: the `flow` kit.

Pure Python: the kernel side is `aicad.kits.aero.kernel`."""
import math
from dataclasses import dataclass

from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.units import mm, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.aero.steady_wind import RoundBody, Vane
from aicad.kits.aero.wash import Wash

FASTEST = 0.3  # of the speed of sound: past it the air is squeezed, which these sums leave out
STEEPEST = 10.0  # deg: past it a short wing's sharp edges shed vortices of their own


def _refused(what: str, line) -> ModelError:
    return ModelError(f"aero.flies_straight{what}", code="bad-check-args", source=line)


@dataclass(frozen=True, eq=False)
class FliesStraight(Declaration):
    """`aero.flies_straight(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.aero.kernel.aero_measured:measure_straight")
    scope = "assembly"
    keyed = False  # it reads `in_air()` of every part below

    nose: tuple = (0.0, 0.0, 1.0)
    speed: float = 0.0
    margin: float = 0.0
    angle: float = 4.0
    altitude: float = 0.0
    celsius: float | None = None

    def default_name(self) -> str:
        return "aero.flies_straight"


def flies_straight(*, nose, speed, margin, angle: float = 4.0, altitude=0 * mm, celsius=None, name: str | None = None,
                   runs_at: str | None = None) -> FliesStraight:
    """This assembly, flying nose first at `speed` and knocked `angle` degrees off its way, is turned back by the air: the air's push acts at least
    `margin` behind its centre of mass, at the worse end of its range. `nose`: the way it flies, in the assembly's own axes. The wind comes from
    four sides in turn, and the worst counts. A rocket is usually given one to two of its own widths."""
    line, where = caller_source(), "aero.flies_straight"
    try:
        way = tuple(float(v) for v in nose)
    except (TypeError, ValueError):
        way = ()
    if len(way) != 3 or not 0 < math.hypot(*way) < math.inf:
        raise _refused(f"(nose=) is the way it flies, in the assembly's axes: (0, 0, 1), got {value_text(nose)}", line)
    fast = require(speed, "speed", f"{where} speed", line).value / 1000
    if not fast > 0:
        raise _refused("(speed=) is over 0", line)
    if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not 0.5 <= angle <= STEEPEST:
        raise _refused(f"(angle=) is from 0.5 to {STEEPEST:g} degrees, got {value_text(angle)}", line)
    if celsius is not None and (isinstance(celsius, bool) or not isinstance(celsius, (int, float)) or not -60 <= celsius <= 60):
        raise _refused(f"(celsius=) is a number from -60 to 60, got {value_text(celsius)}", line)
    high = require(altitude, "length", f"{where} altitude", line).value / 1000
    if not -500 <= high <= 11000:
        raise _refused("(altitude=) is from -500m to 11000m", line)
    return moved(FliesStraight(nose=tuple(v / math.hypot(*way) for v in way), speed=fast,
                               margin=require(margin, "length", f"{where} margin", line).value, angle=float(angle), altitude=high,
                               celsius=celsius, name=name, source=line, function=where), runs_at)


KIT = register(Kit(
    name="aero", module=__name__,
    summary="the air's push on wings, fins and round bodies, read off the finished design: does it fly straight",
    codes=(Code("aero-turns-away", "aero.flies_straight: the air's push acts too far forward to turn it back", analysis_only=False),
           Code("aero-too-fast", "aero.flies_straight: past 0.3 of the speed of sound, where its sums no longer hold", analysis_only=False),
           Code("aero-turned", "aero.flies_straight: a wing stands sideways or backwards to the wind", analysis_only=False),
           Code("aero-nothing", "an aero check found no part that says what of it is in the air", analysis_only=False)),
))

__all__ = ["KIT", "FliesStraight", "RoundBody", "Vane", "Wash", "flies_straight"]
