"""A motion controller's homing as a limit switch's check reads it (`mech.trips_ok(..., homing=)`, engine spec §2.7):
the speed its homing seek runs at, its pull-off, where they come from, and the words a switch's record uses for the
settings that hold them. `GRBL` is grbl 1.1's defaults (FluidNC's pull-off is the same), the homing a switch is read
against when its check names none. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.units import Quantity, UnitError, mm, require, s
from aicad.errors import caller_source

GRBL_DEFAULTS = Source("grbl 1.1 defaults.h", "DEFAULT_HOMING_SEEK_RATE 500.0 (mm/min), DEFAULT_HOMING_PULLOFF 1.0 "
                       "(mm)", "typical",
                       url="https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/defaults.h",
                       note="Limit switches and homing.md, firmware table; FluidNC's pulloff_mm is 1.0 too (Motor.h)")
# what a seek_only switch leans on, the controller's settings (the fab pack's commissioning note)
GRBL_SETTINGS = Source("Grbl v1.1 Configuration (gnea/grbl wiki)", "$20 soft limits (boolean, needs homing $22 on), "
                       "$130/$131/$132 X/Y/Z max travel (mm), $25 homing seek (mm/min)", "typical",
                       url="https://github.com/gnea/grbl/wiki/Grbl-v1.1-Configuration",
                       note="the settings' meanings as the wiki gives them; not fetched for this note")
SEEK_SPEED = 500 / 60  # mm/s: grbl's DEFAULT_HOMING_SEEK_RATE, 500mm/min
PULL_OFF = 1.0  # mm: grbl's DEFAULT_HOMING_PULLOFF and FluidNC's pulloff_mm


YOURS = Source("your controller's homing settings", "the homing seek speed and pull-off you set on it", "typical",
               note="stated in the model (cnc.Homing(seek=, pull_off=)): read off your controller's configuration")


def _cite(source: Source) -> str:
    """A source's title, and its link where it has one."""
    return f"{source.title}: {source.url}" if source.url else source.title


@dataclass(frozen=True, init=False)
class Homing:
    """A controller's homing, as a limit switch's check reads it: `cnc.Homing(name="Marlin", seek=25*mm/s,
    pull_off=2*mm)`. `seek` its homing seek (a speed), `pull_off` its pull-off (a length); `name` the firmware's name
    in a record's words, `seek_setting` and `pull_off_setting` its own names for them, `soft_limits` the settings that
    keep rapids off a seek_only switch, `pull_off_also` another firmware's name for the pull-off, said beside it;
    `defaults` where the figures come from and `settings` where the settings a seek_only switch leans on are
    documented (both default to `YOURS`: settings you give). Held as mm/s and mm (`seek`, `pull_off`): the check's
    own units."""

    name: str
    seek: float
    pull_off: float
    defaults: Source
    settings: Source
    seek_setting: str
    pull_off_setting: str
    soft_limits: str
    pull_off_also: str

    def __init__(self, name: str = "your controller", *, seek: Quantity, pull_off: Quantity, defaults: Source = YOURS,
                 settings: Source = YOURS, seek_setting: str = "homing seek",
                 pull_off_setting: str = "pull-off",
                 soft_limits: str = "soft limits and homing on, the travel set", pull_off_also: str = ""):
        source = caller_source()
        seek_v = require(seek, "speed", "Homing seek", source).value
        pull_v = require(pull_off, "length", "Homing pull_off", source).value
        if not (seek_v > 0 and pull_v > 0):
            raise UnitError(f"Homing: seek and pull_off are over 0 (seek=25*mm/s, pull_off=2*mm), got "
                            f"seek={seek}, pull_off={pull_off}", source=source)
        for field_name, value in (("name", name), ("seek_setting", seek_setting),
                                  ("pull_off_setting", pull_off_setting), ("soft_limits", soft_limits),
                                  ("pull_off_also", pull_off_also)):
            if not isinstance(value, str):
                raise UnitError(f"Homing {field_name}: words (a str), got {value!r}", source=source)
        for field_name, value in (("defaults", defaults), ("settings", settings)):
            if not isinstance(value, Source):
                raise UnitError(f"Homing {field_name}: a Source (where the figures come from), got {value!r}",
                                source=source)
        for field_name, value in (("name", name), ("seek", seek_v), ("pull_off", pull_v), ("defaults", defaults),
                                  ("settings", settings), ("seek_setting", seek_setting),
                                  ("pull_off_setting", pull_off_setting), ("soft_limits", soft_limits),
                                  ("pull_off_also", pull_off_also)):
            object.__setattr__(self, field_name, value)

    def seek_words(self) -> str:
        """A seek_only switch's speed, said: its seek and where it comes from."""
        return f"{self.name}'s homing seek, {self.seek * 60:g}mm/min ({_cite(self.defaults)})"

    def seek_short(self) -> str:
        """The same, short (the controller's settings)."""
        return f"seek_only, {self.name}'s homing seek ({self.defaults.title})"

    def leans_on(self) -> str:
        """What a seek_only switch's pass leans on: the soft limits and the seek's setting."""
        return (f"the controller's soft limits keeping rapids off it ({self.name}: {self.soft_limits}) and its homing "
                f"seek ({self.seek_setting}) at most that ({_cite(self.settings)})")

    def pull_off_words(self) -> str:
        """`trips(pull_off=)`'s source."""
        return f"trips(pull_off=) ({self.name}'s {self.pull_off_setting}; {self.defaults.title}: {self.pull_off:.1f}mm)"

    def pull_off_fix(self, at: float) -> str:
        """Set the pull-off to `at` mm or more, in the firmware's words."""
        return f"set {self.pull_off_setting} to {at:.1f} or more ({self.name}){self.pull_off_also}"


GRBL = Homing("grbl", seek=SEEK_SPEED * mm / s, pull_off=PULL_OFF * mm, defaults=GRBL_DEFAULTS, settings=GRBL_SETTINGS,
              seek_setting="$25", pull_off_setting="$27", soft_limits="$20=1, homing $22=1, $130 to $132 the travel",
              pull_off_also=" or pulloff_mm (FluidNC)")
