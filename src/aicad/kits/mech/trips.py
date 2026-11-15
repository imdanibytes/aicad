"""`mech.trips_ok` (W3 spec §6; plan Decisions 22 to 28): where a limit switch trips on its slide, held to the research's
four inequalities (`Limit switches and homing.md`, "The check: four inequalities per switch") at the axis's speed.
The kernel measures it (`aicad.kits.mech.kernel.trips_measured`): the actuator's depression along its contact line at each pose of the
slide past the travel's end, the hard stop by the stroke sweep, the trip tolerance by the switch's host. This module
holds the declaration, its refusals, and the sourced figures the kernel reads (the mount tolerances, the stopping
distance). The controller's homing, its seek and pull-off, is `trips_ok(homing=)`'s (`aicad.kits.cnc.homing.Homing`);
a switch that names none is read against `DEFAULT_HOMING`, grbl's defaults (the CNC kit's, engine spec §2.7). Pure
Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from importlib import import_module

from aicad.cards._core import Source
from aicad.checks import Declaration, Measured, declares, short_name
from aicad.core.part import Part, PartPattern, export_target
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.core.graph import bad_check_args as _bad
from aicad.core.deprecated import moved_names as _moved_names

__all__ = [
    "DEFAULT_HOMING",
    "IEC_REPEAT",
    "IEC_SPREAD",
    "ISO_2768_M",
    "OMRON_GENERAL",
    "OMRON_OT_90",
    "ROLLER_NOTE",
    "SENSOR_NOTE",
    "Trips",
    "default_homing",
    "iso_2768_m",
    "stopping",
    "trips_ok",
]

# the homing a switch is read against when its trips_ok names none: the CNC kit's grbl defaults (module:name)
DEFAULT_HOMING = "aicad.kits.cnc.homing:GRBL"


def default_homing():
    """`DEFAULT_HOMING`, the controller's homing a switch's check reads when it names none."""
    module, name = DEFAULT_HOMING.split(":")
    return getattr(import_module(module), name)


OMRON_GENERAL = Source("Omron SS subminiature basic switches (en-ss)", "general tolerance +/-0.4mm on every "
                       "dimension of the drawing", "maker", url="https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf",
                       note="Limit switches and homing.md: no maker states a mounting-position tolerance; the research "
                            "takes Omron's general +/-0.4 for holes on a printed (or any unmachined) host")
ISO_2768_M = Source("ISO 2768-1 general tolerances, class m (medium), linear dimensions", "0.5 to 3: +/-0.1; over 3 "
                    "to 6: +/-0.1; over 6 to 30: +/-0.2; over 30 to 120: +/-0.3; over 120 to 400: +/-0.5; over 400 to "
                    "1000: +/-0.8; over 1000 to 2000: +/-1.2; over 2000 to 4000: +/-2", "public",
                    url="https://amesweb.info/fits-tolerances/iso-2768-linear-dimensions-tolerances.aspx",
                    note="read 2026-10-23 from AMESWeb's table (the standard itself is sold, not open); the shop "
                         "default F1 states (aicad.fab.tables.TOLERANCE)")
IEC_REPEAT = Source("Pepperl+Fuchs glossary, citing EN/IEC 60947-5-2", "repeat accuracy <= 0.1*Sr, hysteresis <= "
                    "0.2*Sr, 0 < Sa <= 0.81*Sn", "standard", url="https://pepperl-fuchs.com/usa/en/39764.htm",
                    note="a sensor's trip tolerance taken at the standard's repeat bound, 0.1*Sn")
IEC_SPREAD = Source("Pepperl+Fuchs glossary, citing EN/IEC 60947-5-2", "the real switching distance Sr within "
                    "+/-10% of Sn; the usable switching distance Su from 0.9*Sr to 1.1*Sr", "standard",
                    url="https://pepperl-fuchs.com/usa/en/39764.htm",
                    note="Limit switches and homing.md (Sr held within +/-10% of Sn); a unit may so operate as far "
                         "out as 1.1 x 1.1 = 1.21 x Sn (x the target's factor): the earliest a head-on sensor may "
                         "trip. Repeat accuracy (0.1*Sr) is one unit's spread inside that window, not between units")
OMRON_OT_90 = Source("Omron (Aratas) FAQ E20046", "beyond 90% of the overtravel the actuator or switch may be "
                     "damaged", "maker", url="https://www.aratas.com/us-en/faq/switches/FAQE20046")
ROLLER_NOTE = ("the line through the actuator's contact point at its free position, along its stroke (Decision 22): a "
               "roller's radius is not modelled, so on a ramp of angle a its contact moves by at most r(1 - cos a) "
               "(0.12mm for a 4.8mm roller at 30deg); assumed: the actuator's envelope (a box, Decision 19) is the "
               "lever a striker meets at its tip on this line, so a striker deeper in it than the line reads, off the "
               "line across the travel, fails \"struck off its line\"; the lever's depression read within fp behind "
               "its tip, and a line crossing a striker an odd number of times behind that taken as through it")
SENSOR_NOTE = ("the sensor's axis (an inductive sensor's face, +z out of it) or its beam (a slot sensor's, across "
               "its slot); assumed: it trips where the target's edge crosses that line (not where the target covers "
               "some fraction of its face), and a target overlapping its face is read SENSOR_BEHIND (5mm) behind it")
# ISO 2768-1 class m: (over, up to, +/- mm)
_ISO_M = ((0.0, 3.0, 0.1), (3.0, 6.0, 0.1), (6.0, 30.0, 0.2), (30.0, 120.0, 0.3), (120.0, 400.0, 0.5),
          (400.0, 1000.0, 0.8), (1000.0, 2000.0, 1.2), (2000.0, 4000.0, 2.0))


def iso_2768_m(distance: float) -> float:
    """ISO 2768-1 class m's linear tolerance (+/- mm) for a dimension of `distance` mm (`ISO_2768_M`)."""
    for lo, hi, tol in _ISO_M:
        if distance <= hi + 1e-9:
            return tol
    return _ISO_M[-1][2]


def stopping(speed: float, accel: float) -> float:
    """The stopping distance v² / (2a) (mm) at `speed` (mm/s) and `accel` (mm/s²)."""
    return speed * speed / (2 * accel)


@dataclass(frozen=True, eq=False)
class Trips(Declaration):
    """`mech.trips_ok(...)`'s declaration (W3 spec §6): `switch` a `LimitSwitch`, `slide` the `mech.Slide` it ends,
    `end` "low" or "high", `striker` the parts that press it (None: the slide's part and carried), `speed` and
    `accel` (Quantities, or None: the `drives` on the slide, `seek_only` its homing's seek), `pull_off` (mm; None:
    its homing's), `seek_only`, `homing` the controller's homing (`aicad.kits.cnc.homing.Homing`; None: the default,
    `DEFAULT_HOMING`)."""

    measured_by = Measured("aicad.kits.mech.kernel.trips_measured:run_trips")

    switch: object = None
    slide: object = None
    end: str = "high"
    striker: tuple | None = None
    speed: Quantity | None = None
    accel: Quantity | None = None
    pull_off: float | None = None
    seek_only: bool = False
    homing: object = None

    def __post_init__(self):
        if self.homing is None:
            object.__setattr__(self, "homing", default_homing())
        if self.pull_off is None:
            object.__setattr__(self, "pull_off", self.homing.pull_off)

    def default_name(self) -> str:
        return f"trips({short_name(self.switch)})"

    def depends_on(self, declared: list) -> list:
        """The `drives` (its speed and accel, `kernel.trips.speeds`) and the `turns` (the allow= its hard stop sweeps
        with, and the sweeps that judge a contact present at the end) of the same checks()."""
        from aicad.checks import RigidSweep, Swept
        from aicad.kits.mech.sizing import Drives

        return [d for d in declared if isinstance(d, (Drives, RigidSweep, Swept))]


def _quantity(value, dim: str, what: str, example: str, source):
    if value is None:
        return None
    if not isinstance(value, Quantity) or value.dim != dim or not (math.isfinite(value.value) and value.value > 0):
        raise _bad(f"trips {what}: expected a {dim} over 0, {what}={example}, got {value_text(value)}", source)
    return value


@declares
def trips_ok(switch, slide, end, *, striker=None, speed=None, accel=None, pull_off=None, seek_only=False,
             homing=None, name: str | None = None) -> Trips:
    """Where `switch` (a `LimitSwitch` child) trips on `slide` (a `mech.Slide`, or a sub-assembly's exported travel)
    at its `end` ("low" or "high"), held to four rules (W3 spec §6): no false trip inside the travel, trips in time to
    stop before the hard stop (`d` = v²/2a at the axis's speed), not crushed (a lever pressed at most 90% of its least
    overtravel, held past its release point until the axis stops: a dog's flat at least t + d long; a sensor's target
    within its assured gap, never touching its face), and the pull-off clears the release band; and, off the line
   , no striker presses the actuator's envelope deeper than its contact line accounts for. All
    measured: the
    actuator's depression along its contact line (its `actuator` port) at each pose past the end, the hard stop by the
    stroke sweep (the slide's moving parts against every still part but the actuator: the case counts), the trip
    tolerance by the host the switch's screws go into (a printed host Omron's +/-0.4, a machined one ISO 2768-m,
    `LimitSwitch(adjusted=True)` none: set at assembly, where its mount's screws pass slots along the travel free
    that tolerance each way, else it fails naming the slot; counted both along the actuator's line and along the
    travel).
    `striker` the parts that press it (default the slide's part and carried); `speed` and `accel` the axis's rapid,
    else the `drives` declared on the slide in the same checks()
    (`speed=self.x.speed, accel=self.x.accel` for a stage's own); `seek_only=True` the controller's homing seek (the
    design then depends on soft limits: the record's "seek only" input, the fab pack's commissioning note);
    `pull_off` the firmware's (default its homing's: grbl's $27, 1mm; pulloff_mm in FluidNC); `homing` the
    controller's homing, a `Homing` (default grbl's 500mm/min seek and 1mm pull-off, `aicad.kits.cnc.homing.GRBL`).
    `turns` leaves the switch's actuator to this check, on a sweep along this slide and for these strikers alone: a
    striker pressing it is pressed by design, and anything else that reaches it is swept as any pair."""
    source = caller_source()
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide, expand
    from aicad.electrics.devices import LimitSwitch

    switch = export_target(switch)
    if not isinstance(switch, LimitSwitch):
        raise _bad(f"trips switch: expected a LimitSwitch child (self.x_switch = LimitSwitch(\"D2HW_ROLLER\")), got "
                   f"{value_text(switch)}", source)
    slide = motion_of(slide, "trips slide", source)
    if not isinstance(slide, Slide):
        raise _bad(f"trips slide: expected the mech.Slide whose end the switch marks (self.slide, or a stage's "
                   f"exported self.x.travel), got {value_text(slide)}", source)
    if end not in ("low", "high"):
        raise _bad(f"trips end: the slide's end the switch marks, \"low\" or \"high\", got {value_text(end)}", source)
    if striker is not None:
        items = striker if isinstance(striker, (list, tuple)) else (striker,)
        items = tuple(export_target(i) for i in items)
        if not items or not all(isinstance(i, (Part, PartPattern)) for i in items):
            raise _bad(f"trips striker: the parts that press the switch (striker=self.dog, or a list), got "
                       f"{value_text(striker)}", source)
        striker = expand(items, "trips striker", source)
    speed = _quantity(speed, "speed", "speed", "100*mm/s", source)
    accel = _quantity(accel, "acceleration", "accel", "1000*mm/s**2", source)
    default = default_homing()
    homing = default if homing is None else homing
    if not isinstance(homing, type(default)):  # the kit's Homing, read through DEFAULT_HOMING (no import of the kit)
        raise _bad(f"trips homing: the controller's homing, a Homing (cnc.Homing(\"Marlin\", seek=25*mm/s, "
                   f"pull_off=2*mm), or aicad.kits.cnc.homing.GRBL), got "
                   f"{value_text(homing)}", source)
    if pull_off is None:
        pull_off = homing.pull_off * mm
    if not isinstance(pull_off, Quantity) or pull_off.dim != "length" or not pull_off.value > 0:
        raise _bad(f"trips pull_off: the firmware's pull-off, a length over 0 (pull_off=1*mm: grbl's $27), got "
                   f"{value_text(pull_off)}", source)
    if not isinstance(seek_only, bool):
        raise _bad(f"trips seek_only: True (only the homing seek reaches the switch: soft limits keep rapids off it) "
                   f"or False, got {value_text(seek_only)}", source)
    return Trips(switch, slide, end, striker, speed, accel, pull_off.value, seek_only, homing, name=name,
                 source=source)


# grbl's homing figures and sources (engine spec §2.7, E7): the CNC kit's (`aicad.kits.cnc.homing`), read here under
# their old names
__getattr__ = _moved_names(__name__, dict.fromkeys(("GRBL_DEFAULTS", "GRBL_SETTINGS", "SEEK_SPEED", "PULL_OFF"),
                                                   "aicad.kits.cnc.homing"))
