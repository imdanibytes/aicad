"""The fab pack's `controller/` (controller settings spec §3): the firmware's settings, written from the settings
`kernel.fab_controller` reads off a passing `controller_ok` record and each homing switch's `trips` record. Pure text:

- `grbl-settings.txt`: `$n=value` lines only, sendable as they are (a trailing comment is not every grbl's syntax);
- `fluidnc-axes.yaml`: FluidNC's `axes:` block, its pins `NO_PIN` (the board's own, not modelled);
- `README.md`: each setting with where it came from, and the commissioning the model cannot do."""
from dataclasses import dataclass, field

from aicad.parts import controller as ct

DIR = "controller"
GRBL_FILE = "grbl-settings.txt"
FLUIDNC_FILE = "fluidnc-axes.yaml"
README_FILE = "README.md"
ORDER = "xyzabc"  # grbl's axis numbers: $100 X, $101 Y, $102 Z, ...


@dataclass(frozen=True)
class AxisSettings:
    """One axis's settings: `letter`, `steps_mm`, `rate` (mm/min), `accel` (mm/s²), `stroke`, `past` and `t` (its
    switch's trip past the travel's end and its tolerance, mm, from the `trips` record), `negative` (it homes toward
    machine negative), `pull_off` (mm), and `why`: each figure's source text by name."""

    letter: str
    steps_mm: float
    rate: float
    accel: float
    stroke: float
    past: float
    t: float
    negative: bool
    pull_off: float
    motor: str = ""
    driver: str = ""
    microsteps: int = 0
    switch: str = ""
    why: dict = field(default_factory=dict, compare=False)

    @property
    def travel(self) -> float:
        """grbl's max travel, from the trip point (`controller.max_travel`)."""
        return ct.max_travel(self.stroke, self.past, self.t)

    @property
    def number(self) -> int:
        return ORDER.index(self.letter)


@dataclass(frozen=True)
class Settings:
    """The machine's settings: its `axes`, the `firmware` row's name, `invert` ($5), `seek` (mm/min), `pull_off` (mm),
    `cycles` (the homing passes, letters) and the `root` path."""

    root: str
    firmware: str
    axes: tuple
    invert: int
    seek: float
    pull_off: float
    cycles: tuple

    def grbl(self) -> list:
        """`[(number, value text, what, from)]`: every setting the pack writes, in grbl's order."""
        mask = ct.mask([a.letter for a in self.axes], lambda k: next(a for a in self.axes if a.letter == k).negative)
        out = [(5, f"{self.invert}", "limit pins invert",
                f"the switches wired {'NC' if self.invert else 'NO'}: grbl reads a pulled-up input low as tripped, "
                f"so an NC switch to ground (high when it trips) needs them inverted"),
               (20, "1", "soft limits", "on: " + (
                   " and ".join(a.letter.upper() for a in self.axes if "seek_only" in a.why.get("seek", ""))
                   + "'s switches are rated for the homing seek alone (trips seek_only), so rapids must never reach "
                     "them" if any("seek_only" in a.why.get("seek", "") for a in self.axes) else
                   "every move is held inside the travel")),
               (21, "1", "hard limits", "on: a switch struck outside homing (a lost step, a jog before homing) "
                                        "stops the machine with an alarm"),
               (22, "1", "homing", "on: soft limits need it, and every axis has a switch"),
               (23, f"{mask}", "homing direction invert mask",
                ", ".join(f"{a.letter.upper()} homes {'-' if a.negative else '+'}" for a in self.axes)
                + " (a set bit homes toward negative)"),
               (25, _f(self.seek), "homing seek, mm/min", "the slowest axis's seek its trips allows"),
               (27, _f(self.pull_off), "homing pull-off, mm", "the trips' pull_off")]
        for base, what, get, why in ((100, "steps/mm", lambda a: a.steps_mm, "steps/mm"),
                                     (110, "max rate, mm/min", lambda a: a.rate, "max rate"),
                                     (120, "acceleration, mm/sec^2", lambda a: a.accel, "accel")):
            out += [(base + a.number, _f(get(a)), f"{a.letter.upper()} {what}", a.why.get(why, ""))
                    for a in self.axes]
        out += [(130 + a.number, _f(a.travel), f"{a.letter.upper()} max travel, mm",
                 f"the {_f(a.stroke)}mm stroke + the switch's earliest trip, {_f(max(a.past - a.t, 0.0))}mm past the "
                 f"travel's end (its trips record, over its tolerance and its mount's): grbl measures the soft range "
                 f"from the trip point, so the far limit lands at or inside the far end of the travel") for a in self.axes]
        return out


def _f(v: float) -> str:
    return f"{v:.3f}"


def grbl_text(settings: Settings) -> str:
    """`grbl-settings.txt`: one `$n=value` line a setting, in grbl's order."""
    return "".join(f"${n}={v}\n" for n, v, _, _ in settings.grbl())


def fluidnc_text(settings: Settings) -> str:
    """`fluidnc-axes.yaml`: FluidNC's `axes:` block. `max_travel_mm` runs from `mpos_mm` (0), the position after
    homing's pull-off, so it is grbl's less the pull-off."""
    cycle = {k: i + 1 for i, group in enumerate(settings.cycles) for k in group}
    lines = [f"# FluidNC axes for {settings.root}, written by aicad from the checked model (controller/README.md).",
             "# Merge into your board's config: the pins are the board's own and are NO_PIN here (GAPS.md).",
             "axes:"]
    for a in settings.axes:
        lines += [f"  {a.letter}:",
                  f"    steps_per_mm: {_f(a.steps_mm)}",
                  f"    max_rate_mm_per_min: {_f(a.rate)}",
                  f"    acceleration_mm_per_sec2: {_f(a.accel)}",
                  f"    max_travel_mm: {_f(max(a.travel - a.pull_off, 0.1))}",
                  "    soft_limits: true",
                  "    homing:",
                  f"      cycle: {cycle.get(a.letter, 0)}",
                  f"      positive_direction: {'false' if a.negative else 'true'}",
                  "      mpos_mm: 0.000",
                  f"      seek_mm_per_min: {_f(settings.seek)}",
                  "    motor0:",
                  f"      {'limit_neg_pin' if a.negative else 'limit_pos_pin'}: NO_PIN",
                  "      hard_limits: true",
                  f"      pulloff_mm: {_f(a.pull_off)}",
                  "      standard_stepper:",
                  "        step_pin: NO_PIN",
                  "        direction_pin: NO_PIN"]
    return "\n".join(lines) + "\n"


def readme_text(settings: Settings, firmware_what: str) -> str:
    """`controller/README.md`: the files, the settings table with each source, and the commissioning steps."""
    nc = settings.invert == 1
    lines = [f"# Controller settings of {settings.root}", "",
             f"Read from the checked model by `controller_ok` for {firmware_what}. Every value is the model's: the "
             f"motor's full steps, the driver's microsteps, the screw's lead or the pulley's pitch, the speed and "
             f"acceleration `drives` checked, the stroke, and where each switch trips (its `trips` record).", "",
             "| file | what it holds |", "|---|---|",
             f"| `{GRBL_FILE}` | grbl's `$` settings, one a line: send them from your sender's console (grbl 1.1, "
             f"Grbl_Esp32 and the MKS DLC32's stock firmware read these numbers) |",
             f"| `{FLUIDNC_FILE}` | the same as FluidNC's `axes:` block, to merge into your board's FluidNC config "
             f"(its pins `NO_PIN`: take them from your board's config) |", "",
             "## The settings", "", "| setting | value | what | from |", "|---|---|---|---|"]
    lines += [f"| `${n}` | {v} | {what} | {_cell(why)} |" for n, v, what, why in settings.grbl()]
    lines += ["", "Not written (left at the firmware's own): `$0` step pulse, `$1` idle delay, `$2` step invert, `$3` "
              "direction invert (see below), `$4` enable invert, `$6` probe invert, `$24` homing feed, `$26` "
              "debounce. The model holds none of them.", "",
              "## Axes", "", "| axis | motor | driver | microsteps | switch | homes |", "|---|---|---|---|---|---|"]
    lines += [f"| {a.letter.upper()} | `{a.motor}` | `{a.driver}` | {a.microsteps} | `{a.switch}` | "
              f"{'-' if a.negative else '+'} |" for a in settings.axes]
    lines += ["", "## Commissioning (what the model cannot set)", "",
              "1. Set each driver's microstep switches to the microsteps above (its pulses a turn: the motor's "
              "full steps times them). The drivers' switch tables are not read (`GAPS.md`).",
              f"2. Send `{GRBL_FILE}`, then `$$` and compare.",
              "3. With the motors unpowered or the axes mid-travel, check the limit inputs: with every switch "
              "released, `?` reports no `Pn:`; press each switch by hand and its letter appears. "
              + ("They are wired NC, so a letter that never clears is a broken wire or `$5` wrong." if nc else
                 "They are wired NO: a broken wire is not caught (grbl's wiring wiki advises NC)."),
              "4. Jog each axis 1mm in + (`$J=G91 X1 F100`) from mid-travel: the tool must move + relative to the "
              "work (on a moving table, the table moves -). Where it moves the other way, set that axis's bit in "
              "`$3` (bit 0 X, 1 Y, 2 Z) or swap one coil pair; the model does not know how the coils are wired.",
              "   In FluidNC, `$5` has no equivalent: a pin is active high unless marked `:low`. "
              + ("An NC switch to ground reads high when it trips, so its pin stays unmarked." if nc else
                 "An NO switch to ground reads low when it trips, so mark its pin `:low`."),
              f"5. Home (`$H`) once at the seek above with a hand on the e-stop, "
              f"{', then '.join(' and '.join(k.upper() for k in g) for g in settings.cycles)}: each axis must move "
              "toward its switch. Then jog to each end: the soft limits stop it inside the travel. grbl's near soft limit is the "
              "switch's trip point itself, so with hard limits on a move to machine 0 can trip the alarm: keep jobs a "
              "millimetre off it.",
              "6. With homing on (`$22=1`), grbl starts in its homing alarm after every power-up, an e-stop that cuts "
              "the board's supply included: home (`$H`) before any move.", ""]
    return "\n".join(lines)


def _cell(text) -> str:
    return " ".join(str(text).replace("|", "\\|").split()) or " "
