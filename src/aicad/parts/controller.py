"""`controller_ok(self)` (controller settings spec, 2026-10-26): a machine's motion controller settings, read from
the model and held to the firmware's limits. For each `<letter>_step` output of its board wired to a
`StepperDriver` whose motor has a `mech.drives`, the check derives the axis's steps/mm (the motor's full steps x the
driver's `microsteps` / the travel a turn: a screw's lead, a belt's pulley), its max rate and acceleration (the speed
and acceleration `drives` checked), its homing (the `mech.trips` on its slide: which end, in machine terms, its
pull-off and seek) and its stroke (the slide's range); the fab pack writes them as the firmware's settings
(`controller/`, `kernel.fab_controller`) with each switch's earliest trip from its `trips` record.

The firmware rows (`FIRMWARES`) are the settings' dialect and the step-rate ceiling each publishes. Measured by
`aicad.kernel.controller`. Pure Python: never imports OCP or `aicad.kernel`.

    yield controller_ok(self)                      # the MKS DLC32's stock firmware, grbl's $ settings
    yield controller_ok(self, firmware="fluidnc")"""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.checks import Declaration, Measured, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Assembly
from aicad.core.units import value_text
from aicad.errors import caller_source

GRBL_README = Source("gnea/grbl README", "'It is able to maintain up to 30kHz of stable, jitter free control pulses'",
                     "maker", url="https://github.com/gnea/grbl/blob/master/README.md", note="retrieved 2026-10-26")
GRBL_ESP32_README = Source("bdring/Grbl_Esp32 README", "Motors: 'Step rates up to 120,000 per/second'", "maker",
                           url="https://github.com/bdring/Grbl_Esp32/blob/main/README.md",
                           note="retrieved 2026-10-26; the MKS DLC32's stock firmware is MKS's fork of it")
GRBL_CONFIG = Source("Grbl v1.1 Configuration (gnea/grbl wiki)", "$0 to $132: $3 direction invert mask, $5 limit pins "
                     "invert, $20 soft limits (needs homing), $21 hard limits, $22 homing, $23 homing direction "
                     "invert mask (a set bit homes toward negative), $24 homing feed, $25 homing seek (mm/min), $26 "
                     "debounce (ms), $27 pull-off (mm), $100 to $102 steps/mm, $110 to $112 max rate (mm/min), $120 to "
                     "$122 acceleration (mm/sec^2), $130 to $132 max travel (mm)", "maker",
                     url="https://github.com/gnea/grbl/wiki/Grbl-v1.1-Configuration",
                     note="the settings' meanings; grbl measures the soft range from the trip point (machine zero "
                          "after homing, the pull-off its first move), limits.c")
MKS_SETTINGS = Source("makerbase-mks/MKS-DLC32-FIRMWARE, Grbl_Esp32/src/SettingsDefinitions.cpp", "the grbl numbers "
                      "kept: $0 Stepper/Pulse, $3 Stepper/DirInvert, $5 Limits/Invert, $20 Limits/Soft, $21 "
                      "Limits/Hard, $22 Homing/Enable, $23 Homing/DirInvert, $24 to $27 Homing/Feed, Seek, Debounce, "
                      "Pulloff, $100+ StepsPerMm, $110+ MaxRate, $120+ Acceleration, $130+ MaxTravel; Limits.cpp: the "
                      "soft range runs max travel from the switch's position (Home/Mpos) away from it", "maker",
                      url="https://github.com/makerbase-mks/MKS-DLC32-FIRMWARE/blob/main/Firmware/Grbl_Esp32/src/"
                          "SettingsDefinitions.cpp", note="retrieved 2026-10-26 (GitHub raw)")
FLUIDNC_KEYS = Source("bdring/FluidNC, src/Machine/Axis.cpp, Homing.h, Motor.cpp", "axes: steps_per_mm, "
                      "max_rate_mm_per_min, acceleration_mm_per_sec2, max_travel_mm, soft_limits; homing: cycle, "
                      "positive_direction, mpos_mm (the position once homing and pull-off complete), feed_mm_per_min, "
                      "seek_mm_per_min, settle_ms; motorN: limit_neg_pin, limit_pos_pin, hard_limits, pulloff_mm",
                      "maker", url="https://github.com/bdring/FluidNC/tree/main/FluidNC/src/Machine",
                      note="retrieved 2026-10-26 (GitHub raw); cycle: 'Z alone on cycle 1, then X/Y together on "
                           "cycle 2' is its stated convention")
FULL_STEPS = Source("a hybrid stepper's 1.8deg full step: 200 a turn", "every catalogue NEMA row is a 1.8deg hybrid "
                    "(NemaSpec.full_steps)", "typical")
ISO_841 = Source("ISO 841 (machine axes)", "a machine axis is the tool's motion relative to the work: where the work "
                 "moves, its axis's positive direction is opposite the table's", "standard",
                 note="the convention grbl's jog and G-code read; not fetched for this note")


@dataclass(frozen=True)
class Firmware:
    """A controller firmware: its `name`, the settings `dialect` the pack writes first ("grbl" `$` numbers or
    "fluidnc" YAML), its step-rate ceiling `max_step_rate` (steps/s a motor; None: not read) and the Sources."""

    name: str
    dialect: str
    max_step_rate: float | None
    rate_source: Source | None
    settings_source: Source
    what: str


FIRMWARES = {
    "grbl": Firmware("grbl", "grbl", 30000.0, GRBL_README, GRBL_CONFIG, "grbl 1.1 on an AVR board"),
    "grbl_esp32": Firmware("grbl_esp32", "grbl", 120000.0, GRBL_ESP32_README, MKS_SETTINGS,
                           "Grbl_Esp32 (the MKS DLC32's stock firmware, MKS's fork)"),
    "fluidnc": Firmware("fluidnc", "fluidnc", None, None, FLUIDNC_KEYS, "FluidNC (the next Grbl_Esp32)"),
}
MARK = "controller firmware"  # the record's first input: how the fab pack finds a controller_ok's record
STEP_PORT = "_step"   # a board's step output: `<letter>_step` (the MKS DLC32's x_step, y_step, z_step)
LIMIT_PORT = "_limit"  # its limit input: `<letter>_limit`
AXIS_COS = math.cos(math.radians(5))  # a slide this close to the letter's world axis is that axis


@dataclass(frozen=True, eq=False)
class ControllerOk(Declaration):
    """`controller_ok(...)`'s declaration: the `machine` (the assembly whose checks() yields it), its `board` (a
    `Board` below it with `<letter>_step` ports) and the `firmware` row's name."""

    measured_by = Measured("aicad.kernel.controller:run_controller")

    machine: object = None
    board: object = None
    firmware: str = "grbl_esp32"
    tool: object = None

    def default_name(self) -> str:
        return f"controller_ok({short_name(self.board)})"

    def depends_on(self, declared: list) -> list:
        """The `drives` and `trips` of its own checks() (those below it are read again as it measures: user code, so
        it is never stored)."""
        from aicad.kits.mech.sizing import Drives
        from aicad.kits.mech.trips import Trips

        return [d for d in declared if isinstance(d, (Drives, Trips))]


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


def step_ports(board) -> list:
    """`(letter, port)` for each `<letter>_step` port of `board`, in the spec's order."""
    return [(name[:-len(STEP_PORT)], port) for name, port in board._ports.items()
            if name.endswith(STEP_PORT) and len(name) == len(STEP_PORT) + 1 and name[0].isalpha()]


def _boards(machine) -> list:
    from aicad.parts.boards import Board

    out, stack = [], [machine]
    while stack:
        part = stack.pop()
        if isinstance(part, Board) and step_ports(part):
            out.append(part)
        stack.extend(reversed(list(getattr(part, "children", {}).values())))
    return out


@declares
def controller_ok(machine, *, board=None, firmware="grbl_esp32", tool=None, name: str | None = None) -> ControllerOk:
    """The machine's controller settings (see the module): yield it from the machine's own checks(),
    `yield controller_ok(self)`. `board` (default: the one `Board` below the machine with `<letter>_step` ports)
    and `firmware`, a row of `FIRMWARES` ("grbl_esp32", the MKS DLC32's stock firmware; "grbl"; "fluidnc"); `tool`
    the part that does the work (a pen, a laser head: the machine axes are its motion relative to the work, ISO 841),
    default the `EndMill`s and `Spindle`s below the machine."""
    from aicad.core.part import export_target
    from aicad.parts.boards import Board

    source = caller_source()
    if not isinstance(machine, Assembly):
        raise _bad(f"controller_ok takes the machine whose controller it sets, controller_ok(self) in its checks(), "
                   f"got {value_text(machine)}", source)
    if firmware not in FIRMWARES:
        raise _bad(f"controller_ok firmware is one of {', '.join(repr(f) for f in FIRMWARES)} (grbl_esp32: the MKS "
                   f"DLC32's stock firmware), got {value_text(firmware)}", source)
    if board is None:
        found = _boards(machine)
        if not found:
            raise _bad(f"controller_ok: {machine.path} has no Board with step outputs (<letter>_step ports, as the "
                       f"MKS DLC32's x_step) below it: give the machine its board (Board(\"mks_dlc32\")) and wire its "
                       f"step outputs to the drivers' control", source)
        if len(found) > 1:
            raise _bad(f"controller_ok: {machine.path} has {len(found)} boards with step outputs "
                       f"({', '.join(b.path for b in found)}): name the one to set, board=self.{found[0].name}",
                       source)
        board = found[0]
    board = export_target(board)
    if not isinstance(board, Board) or not step_ports(board):
        raise _bad(f"controller_ok board is a Board with step outputs (<letter>_step ports) below the machine, got "
                   f"{value_text(board)}", source)
    if tool is not None:
        tool = export_target(tool)
        from aicad.core.part import Part

        if not isinstance(tool, Part):
            raise _bad(f"controller_ok tool is the part that does the work (tool=self.pen), got {value_text(tool)}",
                       source)
    return ControllerOk(machine, board, firmware, tool, name=name, source=source)


# --- the arithmetic the check and the pack share --------------------------------------------------------------------


def steps_per_mm(full_steps: int, microsteps: int, per_turn: float) -> float:
    """Steps a millimetre: `full_steps` a turn x `microsteps` / `per_turn` (mm of travel a motor turn)."""
    return full_steps * microsteps / per_turn


def max_travel(stroke: float, past: float, t: float) -> float:
    """grbl's and Grbl_Esp32's max travel (mm), measured from the switch's trip point: the `stroke` plus the switch's
    earliest trip past the travel's end (`past` less its tolerance `t`, never under 0), so the far soft limit lands at
    or inside the far end of the travel wherever in its band the switch trips."""
    return stroke + max(past - t, 0.0)


def homes_negative(end: str, sign: int) -> bool:
    """Whether an axis homes toward machine negative: its switch at the slide's `end` ("low" or "high"), `sign` +1
    where the slide's + is the machine's + (it carries the tool along the letter's axis), -1 where it is the
    machine's - (it carries the work, or runs against the axis)."""
    return (1 if end == "high" else -1) * sign < 0


def mask(letters: list, which) -> int:
    """grbl's axis mask: bit 0 X, 1 Y, 2 Z, 3 A, 4 B, 5 C, set for each letter `which` keeps."""
    order = "xyzabc"
    return sum(1 << order.index(k) for k in letters if k in order and which(k))


def controller_text() -> str:
    """`aicad help controller`."""
    rows = "\n".join(f"  {f.name:<11} {f.what}; step-rate ceiling "
                     + (f"{f.max_step_rate:,.0f} steps/s ({f.rate_source.title})" if f.max_step_rate else "not read")
                     for f in FIRMWARES.values())
    return "\n".join([
        "The controller's settings (controller_ok)",
        "",
        "  yield controller_ok(self)                    in the machine's own checks()",
        "  yield controller_ok(self, firmware=\"grbl\")   board= names the board where two have step outputs",
        "",
        "For each <letter>_step output of the machine's board (the MKS DLC32's x_step, y_step, z_step) cabled to a",
        "StepperDriver's control, the check follows the driver's motor output to its Nema and reads:",
        "  steps/mm      the motor's full steps (NemaSpec.full_steps, 200) x the driver's microsteps",
        "                (StepperDriver(..., microsteps=8): its switches) / the travel a turn (a screw's lead; a belt's",
        "                pulley, pi x PD)",
        "  max rate      the speed the motor's mech.drives checked (its torque, a screw's critical speed)",
        "  acceleration  that drives' accel",
        "  homing        the mech.trips on the same slide: its end in machine terms (a machine axis is the tool's",
        "                motion relative to the work, ISO 841: a slide carrying the work counts the other way), its",
        "                pull-off, its seek (seek_only: grbl's 500mm/min); its switch cabled to <letter>_limit",
        "  max travel    the slide's stroke plus the switch's earliest trip past the travel's end (its trips record),",
        "                so the far soft limit lands inside the travel (the fab pack composes it)",
        "It fails, naming the fix, where a motor has no drives, a driver no microsteps, an axis no trips or its switch",
        "on another input, the switches are wired both NC and NO ($5 is one bit), a slide does not run along its",
        "letter's axis, or an axis steps faster than the firmware's ceiling.",
        "",
        "Firmware rows:",
        rows,
        "",
        "The fab pack writes controller/: grbl-settings.txt ($ lines, sendable as they are), fluidnc-axes.yaml (the",
        "axes: block, each pin the board pin its cable lands on: NO_PIN only where nothing lands) and README.md (each",
        "setting's source and the commissioning steps: continuity per net and polarity per supply before power, the",
        "drivers' switches, the first power with the motors unplugged, the limit inputs, the motors' directions",
        "($3), the first homing). aicad help fab.",
    ])


__all__ = ["FIRMWARES", "ControllerOk", "Firmware", "controller_ok"]
