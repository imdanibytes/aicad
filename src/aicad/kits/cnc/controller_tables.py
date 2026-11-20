"""The fab pack's `controller/` (controller settings spec §3): the firmware's settings, written from the settings
`kernel.fab_controller` reads off a passing `controller_ok` record and each homing switch's `trips` record. Pure text:

- `grbl-settings.txt`: `$n=value` lines only, sendable as they are (a trailing comment is not every grbl's syntax);
- `fluidnc-axes.yaml`: FluidNC's `axes:` block; W5 (spec §5): with the machine's `FluidPins` (read by
  `kernel.fab_controller.fluidnc_pins` from the nets: the board pin each driver's step cable lands on, each switch's
  input), each motor's `step_pin` and `direction_pin`, its limit pin with its modifiers (`limit_modifiers`), the shared
  stepper disable where the board's E is landed, the `i2so:` bus where an `I2SO.n` pin is used, a `probe:` and a `PWM`
  spindle where wired; `NO_PIN` only where nothing is landed, its comment saying why;
- `README.md`: each setting with where it came from, the commissioning (W5: before power a continuity check per net
  and a polarity check per supply output, the drivers' switches, the first power with the motors unplugged, then the
  motors one by one: `Commissioning`, read off the nets) and what the model cannot set.

FluidNC's pin modifiers (`FLUIDNC_PINS`): `:low` makes a pin active low ("off is a high (3.3V) signal, on is a low
(GND) signal"), else it is active high; `:pu` turns on the ESP32's own pull-up, only on a pin that has one (GPIO34 to
39 have none: "does not support :pu attribute"). So a limit switch's pin is `:low` where it reads low when tripped (an
NO contact to GND, or an NC contact to the rail), and `:pu` only where its board does not pull it up itself."""
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.kits.cnc import controller as ct
from aicad.core.wording import md_cell as _cell

DIR = "controller"
GRBL_FILE = "grbl-settings.txt"
FLUIDNC_FILE = "fluidnc-axes.yaml"
README_FILE = "README.md"
ORDER = "xyzabc"  # grbl's axis numbers: $100 X, $101 Y, $102 Z, ...
NO_PIN = "NO_PIN"
FLUIDNC_PINS = Source(
    "bdring/FluidNC: src/Pin.h, src/Pins/GPIOPinDetail.cpp, src/Machine/Axes.cpp, src/Machine/I2SOBus.cpp, "
    "src/Probe.cpp, src/Spindles/PWMSpindle.h and OnOffSpindle.h",
    "Pin.h: \"':low' ... means 'off is a high (3.3V) signal, on is a low (GND) signal'\"; GPIOPinDetail.cpp: 'low' "
    "sets ActiveLow, 'high' is the default (active high), 'pu' sets PullUp only where the pin has the PullUp "
    "capability, else \"does not support :pu attribute\"; Axes.cpp: axes: shared_stepper_disable_pin ('A single pin "
    "wired to multiple motor drivers'); I2SOBus.cpp: i2so: bck_pin, data_pin, ws_pin; Probe.cpp: probe: pin; "
    "PWMSpindle: PWM: pwm_hz (default 5000), output_pin, enable_pin, direction_pin", "maker",
    url="https://github.com/bdring/FluidNC/tree/main/FluidNC/src",
    note="retrieved 2026-10-29 (GitHub raw, main); the wiki's pin_config page (wiki.fluidnc.com/en/config/"
         "pin_config) refused the fetch (robots), so its sources were read instead")
FLUIDNC_STEPPING = Source(
    "bdring/FluidNC: src/Stepping.cpp", "stepping: engine (I2S_STATIC and I2S_STREAM 'drive motors over the I2S-output "
    "(\"I2SO\") shift register bus ... and require a valid i2so: section'), pulse_us (default 4), dir_delay_us ('Delay, "
    "in microseconds, required between a direction change and the next step pulse', default 0, 0 to 10)", "maker",
    url="https://github.com/bdring/FluidNC/blob/main/FluidNC/src/Stepping.cpp", note="retrieved 2026-10-29 (GitHub raw, main)")
ESP32_INPUT_ONLY = Source("Espressif ESP32 datasheet, the IO_MUX table", "GPIO34 to GPIO39 are input only, with no "
                          "internal pull-up or pull-down", "typical",
                          note="not fetched for this note; FluidNC refuses :pu on them (GPIOPinDetail.cpp)")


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
class ControllerSettings:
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


@dataclass(frozen=True)
class AxisPins:
    """One axis's FluidNC pins (W5), each a firmware name with its modifiers, None where nothing is landed: `step`,
    `direction` (the board pins its driver's step cable lands on), `disable` (its driver's ENA, where landed), `limit`
    (its switch's input, `limit_modifiers`'d); `why`, each pin's provenance by name (`step`, `direction`, `limit`,
    `disable`: the nets' nodes, or why it is NO_PIN)."""

    letter: str
    step: str | None = None
    direction: str | None = None
    disable: str | None = None
    limit: str | None = None
    why: dict = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class FluidPins:
    """The machine's FluidNC pins (W5, `kernel.fab_controller.fluidnc_pins`): `axes` `{letter: AxisPins}`,
    `shared_disable` (one ENA every driver's lands on, else None) and `disable_why`, `i2so` (`((key, gpio), ...)`, the
    board's bus, where an `I2SO.n` pin is used) and `i2so_why`, `probe` and `spindle` (its PWM `output_pin`) with
    theirs; `stepping` (`((key, value, why), ...)`, FluidNC's `stepping:` block: its `engine` I2S_STATIC where a step
    or dir pin is an `I2SO.n`, its `dir_delay_us` from the drivers' direction setup where their makers give it), empty:
    no block written."""

    axes: dict
    shared_disable: str | None = None
    disable_why: str = ""
    i2so: tuple = ()
    i2so_why: str = ""
    probe: str | None = None
    probe_why: str = ""
    spindle: str | None = None
    spindle_why: str = ""
    stepping: tuple = ()

    def landed(self) -> list:
        """Every pin written, `[(what, pin)]` (the file's own names, the modifiers dropped)."""
        out = []
        for a in self.axes.values():
            out += [(f"{a.letter} {k}", getattr(a, k)) for k in ("step", "direction", "disable", "limit")
                    if getattr(a, k)]
        out += [(k, v) for k, v in (("shared_disable", self.shared_disable), ("probe", self.probe),
                                    ("spindle", self.spindle)) if v]
        return out


def limit_modifiers(contact: str, common: str, pulled_up: bool) -> tuple:
    """`(modifiers, why)`: FluidNC's suffix for a switch input (`FLUIDNC_PINS`): `contact` the switch's wired contact
    ("nc" or "no"), `common` what its common lands on ("-": GND, "+": the rail), `pulled_up` whether the board pulls the
    input up itself. An NC contact to GND holds the input low until it trips, then the pull-up takes it high: active
    high, no `:low`; an NO contact to GND takes it low when it trips: `:low`; to the rail, the other way. `:pu` where
    the input goes to GND and the board has no pull-up of its own (`:pd` to the rail: the board pulls nothing down)."""
    to_ground = common == "-"
    low = (contact == "no") == to_ground
    mods = (":low" if low else "") + ("" if pulled_up or not to_ground else ":pu") + ("" if to_ground else ":pd")
    trips = ("low" if low else "high")
    held = ("high" if low else "low")
    why = (f"{contact.upper()} contact to {'GND' if to_ground else 'the rail'}"
           f"{', the board pulling it up' if pulled_up else ''}: it reads {held} until the switch trips, {trips} "
           f"when it does, so active {'low (:low)' if low else 'high (no :low)'}"
           + ("" if pulled_up or not to_ground else "; the board has no pull-up of its own: :pu")
           + ("" if to_ground else "; the board pulls nothing down: :pd"))
    return mods, why


@dataclass(frozen=True)
class Commissioning:
    """What the README's commissioning reads of the nets (W5, `kernel.fab_controller.commissioning`): `continuity`
    `((net, from node, to node), ...)` a check per landed node of each net from its source; `polarity` `((supply port,
    volts text, ((pin, load node, cable), ...)), ...)` each supply output's + and - to each load's; `drivers` `((driver,
    what, microsteps, pulses a turn, current text), ...)`; `motors` `((letter, motor, driver, cable), ...)`, the cable
    to unplug at the driver for the first power; `bonding` the nets of protective earth (their check the protective
    bonding test, not a continuity beep); `motor_loads` `((supply port, ((motor lead, cable), ...)), ...)` the supply
    outputs feeding a motor's own lead (a spindle's armature reads about an ohm across + and -: unplugged for the
    short check)."""

    continuity: tuple = ()
    polarity: tuple = ()
    drivers: tuple = ()
    motors: tuple = ()
    bonding: tuple = ()
    motor_loads: tuple = ()


def _f(v: float) -> str:
    return f"{v:.3f}"


def grbl_text(settings: ControllerSettings) -> str:
    """`grbl-settings.txt`: one `$n=value` line a setting, in grbl's order."""
    return "".join(f"${n}={v}\n" for n, v, _, _ in settings.grbl())


def fluidnc_text(settings: ControllerSettings, pins: FluidPins | None = None) -> str:
    """`fluidnc-axes.yaml`: FluidNC's `axes:` block. `max_travel_mm` runs from `mpos_mm` (0), the position after
    homing's pull-off, so it is grbl's less the pull-off. W5: with `pins` (`FluidPins`), the board's pins as landed
    (each with a comment saying from where), the `i2so:` bus, a `probe:` and a `PWM` spindle where wired; without,
    every pin `NO_PIN` (a model whose wiring is not landed to the pin)."""
    cycle = {k: i + 1 for i, group in enumerate(settings.cycles) for k in group}
    if pins is None:
        lines = [f"# FluidNC axes for {settings.root}, written by aicad from the checked model (controller/README.md).",
                 "# Merge into your board's config: the pins are the board's own and are NO_PIN here (GAPS.md)."]
    else:
        lines = [f"# FluidNC config for {settings.root}, written by aicad from the checked model "
                 f"(controller/README.md).",
                 "# Merge into your board's config. The pins are the board's, from the pin each cable lands on "
                 "(wiring.md); NO_PIN only where nothing is landed.",
                 f"# Modifiers: {FLUIDNC_PINS.title}: ':low' active low, else active high; ':pu' the ESP32's pull-up."]
        if pins.i2so:
            lines += ["", f"# {pins.i2so_why}", "i2so:"] + [f"  {k}: {v}" for k, v in pins.i2so]
        if pins.stepping:
            lines += ["", f"# the step engine and timing ({FLUIDNC_STEPPING.title})", "stepping:"]
            for k, v, why in pins.stepping:
                lines += [f"  # {why}", f"  {k}: {v}"]
        lines.append("")
    lines.append("axes:")
    if pins is not None:
        lines += [f"  # {pins.disable_why}", f"  shared_stepper_disable_pin: {pins.shared_disable or NO_PIN}"]
    for a in settings.axes:
        p = pins.axes.get(a.letter) if pins is not None else None
        limit_key = "limit_neg_pin" if a.negative else "limit_pos_pin"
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
                  "    motor0:"]
        if p is not None and p.why.get("limit"):
            lines.append(f"      # limit: {p.why['limit']}")
        lines += [f"      {limit_key}: {(p.limit if p is not None else None) or NO_PIN}",
                  "      hard_limits: true",
                  f"      pulloff_mm: {_f(a.pull_off)}",
                  "      standard_stepper:"]
        for key, name in (("step", "step_pin"), ("direction", "direction_pin"), ("disable", "disable_pin")):
            got = getattr(p, key) if p is not None else None
            if key == "disable" and (p is None or got is None):
                continue  # the shared disable, above, or none
            if p is not None and p.why.get(key):
                lines.append(f"        # {key}: {p.why[key]}")
            lines.append(f"        {name}: {got or NO_PIN}")
    if pins is not None and pins.probe:
        lines += ["", f"# {pins.probe_why}", "probe:", f"  pin: {pins.probe}"]
    if pins is not None and pins.spindle:
        lines += ["", f"# {pins.spindle_why}", "PWM:", "  pwm_hz: 5000", f"  output_pin: {pins.spindle}",
                  "  enable_pin: NO_PIN", "  direction_pin: NO_PIN"]
    return "\n".join(lines) + "\n"


def readme_text(settings: ControllerSettings, firmware_what: str, pins: FluidPins | None = None,
                commissioning: Commissioning | None = None) -> str:
    """`controller/README.md`: the files, the settings table with each source, and the commissioning steps. W5: with
    `pins`, FluidNC's pins and where each comes from; with `commissioning`, the checks before power (continuity per
    net, polarity per supply output), the drivers' switches, the first power with the motors unplugged and the motors
    one by one, before the settings' own steps."""
    nc = settings.invert == 1
    lines = [f"# Controller settings of {settings.root}", "",
             f"Read from the checked model by `controller_ok` for {firmware_what}. Every value is the model's: the "
             f"motor's full steps, the driver's microsteps, the screw's lead or the pulley's pitch, the speed and "
             f"acceleration `drives` checked, the stroke, and where each switch trips (its `trips` record).", "",
             "| file | what it holds |", "|---|---|",
             f"| `{GRBL_FILE}` | grbl's `$` settings, one a line: send them from your sender's console (grbl 1.1, "
             f"Grbl_Esp32 and the MKS DLC32's stock firmware read these numbers) |",
             (f"| `{FLUIDNC_FILE}` | the same as FluidNC's `axes:` block with the board's pins as the cables land "
              f"on them (and its `i2so:`, `probe:` and `PWM` spindle blocks where wired), to merge into your board's "
              f"FluidNC config |" if pins is not None else
              f"| `{FLUIDNC_FILE}` | the same as FluidNC's `axes:` block, to merge into your board's FluidNC config "
              f"(its pins `NO_PIN`: take them from your board's config) |"), "",
             "## The settings", "", "| setting | value | what | from |", "|---|---|---|---|"]
    lines += [f"| `${n}` | {v} | {what} | {_cell(why)} |" for n, v, what, why in settings.grbl()]
    lines += ["", "Not written (left at the firmware's own): `$0` step pulse, `$1` idle delay, `$2` step invert, `$3` "
              "direction invert (see below), `$4` enable invert, `$6` probe invert, `$24` homing feed, `$26` "
              "debounce. The model holds none of them.", "",
              "## Axes", "", "| axis | motor | driver | microsteps | switch | homes |", "|---|---|---|---|---|---|"]
    lines += [f"| {a.letter.upper()} | `{a.motor}` | `{a.driver}` | {a.microsteps} | `{a.switch}` | "
              f"{'-' if a.negative else '+'} |" for a in settings.axes]
    if pins is not None:
        lines += _pins_md(settings, pins)
    if commissioning is not None:
        lines += _commissioning_md(settings, commissioning)
    lines += ["", "## Settings and homing (what the model cannot set)" if commissioning is not None else
              "## Commissioning (what the model cannot set)", "",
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


def _pins_md(settings: ControllerSettings, pins: FluidPins) -> list:
    lines = ["", "## FluidNC's pins", "",
             f"Each from the board pin a cable lands on (`wiring.md`), by the board's firmware names; the modifiers by "
             f"{FLUIDNC_PINS.title} (`:low` active low, else active high; `:pu` the ESP32's own pull-up). "
             f"`NO_PIN` only where nothing is landed.", "",
             "| axis | pin | FluidNC | from |", "|---|---|---|---|"]
    for a in settings.axes:
        p = pins.axes.get(a.letter)
        if p is None:
            continue
        limit = "limit_neg_pin" if a.negative else "limit_pos_pin"
        for key, name in (("step", "step_pin"), ("direction", "direction_pin"), ("limit", limit),
                          ("disable", "disable_pin")):
            got = getattr(p, key)
            if key == "disable" and got is None:
                continue
            lines.append(f"| {a.letter.upper()} | `{name}` | `{got or NO_PIN}` | {_cell(p.why.get(key, ''))} |")
    lines += ["", f"- `shared_stepper_disable_pin`: `{pins.shared_disable or NO_PIN}`: {_cell(pins.disable_why)}"]
    if pins.i2so:
        lines.append(f"- `i2so:` {', '.join(f'{k} `{v}`' for k, v in pins.i2so)}: {_cell(pins.i2so_why)}")
    for k, v, why in pins.stepping:
        lines.append(f"- `stepping: {k}: {v}`: {_cell(why)}")
    lines.append(f"- `probe:` " + (f"`{pins.probe}`: {_cell(pins.probe_why)}" if pins.probe else
                                    f"not written: {_cell(pins.probe_why or 'no probe is wired')}"))
    lines.append(f"- `PWM` spindle: " + (f"`output_pin: {pins.spindle}`: {_cell(pins.spindle_why)}; its `pwm_hz` "
                                         f"left at FluidNC's 5000 and its `speed_map` at FluidNC's default (the "
                                         f"model holds neither): set them to what the spindle's speed input takes"
                                         if pins.spindle else
                                         f"not written: {_cell(pins.spindle_why or 'no spindle output is wired')}"))
    return lines


BONDING = ("The protective earth: check it with the protective bonding test (IEC 60204-1 18.2.2, as its secondary "
           "sources give it: the standard was not read), not a continuity beep: a low-resistance ohmmeter or bonding "
           "tester driving at least 0.2A from the inlet's PE to each point below, each reading a fraction of an ohm "
           "(its conductor's length and section); a beep passes tens of ohms.")


def _commissioning_md(settings: ControllerSettings, c: Commissioning) -> list:
    lines = ["", "## Commissioning", "",
             "Every check below is read from the model's nets (`wiring.md`): a builder's list, not a test the model "
             "ran. Tick each one before the next stage.", "",
             "### 1. Before power: continuity, per net", "",
             "Mains unplugged, every supply off, the board's USB out. With a meter on continuity (a beep, under 1 "
             "ohm), each line below reads end to end; a net that does not is a core on the wrong pin or a loose "
             "terminal.", ""]
    net = None
    for name, a, b in c.continuity:
        if name != net:
            lines += ([""] if net is not None else []) + [f"Net `{name}`:", ""]
            if name in c.bonding:
                lines += [BONDING, ""]
            net = name
        lines.append(f"- [ ] `{a}` to `{b}`")
    lines += ["", "### 2. Before power: polarity, per supply output", "",
              "Still unpowered: each supply output's + reaches each load's + and its - each load's -, and its + "
              "does not reach its - (a short: a reading that stays under a few ohms; a load's capacitors read as a "
              "climbing resistance, not a short).", ""]
    for port, volts, rows in c.polarity:
        lines.append(f"- `{port}` ({volts}):")
        lines += [f"  - [ ] `{pin}` to `{load}` ({cable})" for pin, load, cable in rows]
        motors = dict(c.motor_loads).get(port, ())
        if motors:
            off = " and ".join(f"`{cable}` off `{lead}`" for lead, cable in motors)
            lines.append(f"  - [ ] with {off} (a motor's winding across + and - reads about an ohm, not a short): "
                         f"no continuity from its + to its -; plug it back on after")
        else:
            lines.append(f"  - [ ] no continuity from its + to its -")
    lines += ["", "### 3. The drivers' switches", ""]
    lines += [f"- [ ] `{d}` ({what}): microsteps {m} ({pulses} pulses a turn); current: {cur}"
              for d, what, m, pulses, cur in c.drivers]
    lines += ["", "### 4. First power, the motors unplugged", "",
              "Unplug each motor's cable at its driver's motor block (a driver powered with its motor connected or "
              "disconnected live can be damaged: never plug or unplug a motor with the driver powered):", ""]
    lines += [f"- [ ] {L.upper()}: `{cable}` off `{drv}`" for L, motor, drv, cable in c.motors]
    lines += ["", "Then plug in the mains, switch on (the e-stop released, start pressed) and check, a hand near the "
              "e-stop: each supply output reads its volts at each of its loads (the polarity list above, + to -); "
              "each driver's power LED lights and its fault LED does not; the board boots and answers on its USB "
              "or WiFi. Switch off.", "",
              "### 5. The motors, one by one", ""]
    lines += [f"- [ ] {L.upper()}: power off, plug `{cable}` back on `{drv}`, power on: the motor holds (it resists "
              f"turning by hand); jog it a millimetre each way (step 4 below)"
              for L, motor, drv, cable in c.motors]
    return lines

