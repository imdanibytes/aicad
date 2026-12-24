"""`aicad help switches`: where a limit switch trips (`mech.trips_ok`) at a machine tool's rapid and its homing seek, and
which of the catalogue's switches pass. Every figure is read from the code or the rows that apply it."""
import textwrap

from aicad.kits.cnc import homing as hm
from aicad.kits.mech import trips as tr
from aicad.kits.devices.device_catalogue import SWITCHES

ROUTER = (100.0, 1000.0)  # the router's X and Y at rapid: 100mm/s at 1000mm/s²
TABLE_ROWS = ("SS-5GL", "D2F-L", "V-156-1C25", "D2HW_LONG_HINGE", "D2HW_ROLLER")
SPREAD = 1.21  # 1.1 x 1.1: IEC 60947-5-2's Sr within 10% of Sn, Su within 10% of Sr (trips.IEC_SPREAD)
HARD_STOP_ROOM = 3.0  # mm: the hard-stop search runs to the latest trip + d + this (kernel.trips.ROOM, pinned by a test)
PRINTED = 0.4  # Omron's general tolerance on the mount of a printed host (trips.OMRON_GENERAL)


def _wrapped(text: str, indent: str) -> list[str]:
    return textwrap.wrap(text, 116, initial_indent=indent, subsequent_indent=indent, break_long_words=False,
                         break_on_hyphens=False)


def head_on_room(row: str, mount: float = 0.0) -> float:
    """The overtravel a head-on lever has left to stop in (mm): 0.9 ot - 2t, t its operating tolerance and the mount's
    (`kernel.trips`: "head-on, it leaves 0.9 ot - 2t of overtravel to stop in, against d")."""
    s = SWITCHES[row]
    return 0.9 * s.ot - 2 * (s.op_tol + mount)


def dog_flat(row: str, d: float, mount: float = 0.0) -> float:
    """The flat a dog needs past the trip (mm): t + d, t the operating tolerance and the mount's."""
    return SWITCHES[row].op_tol + mount + d


def rapid_d() -> float:
    return tr.stopping(*ROUTER)


def seek_d() -> float:
    return tr.stopping(hm.SEEK_SPEED, ROUTER[1])


def seek_verdict(name: str) -> str:
    """Whether a head-on `name` stops in its room at the homing seek (`seek_only=True`), on a slotted mount, a printed one,
    or neither."""
    ds = seek_d()
    slot, printed = head_on_room(name) > ds, head_on_room(name, PRINTED) > ds
    return "either mount" if printed else "slotted only" if slot else "fails"


def table_lines() -> list[str]:
    """The table of what passes at the router's numbers: each lever's head-on room (0.9 ot - 2t, slotted and printed
    mount) against d at rapid and at the homing seek, and the flat a dog needs (t + d)."""
    d, ds = rapid_d(), seek_d()
    out = [f"  d = v²/2a: rapid {ROUTER[0]:g}mm/s at {ROUTER[1]:g}mm/s² is {d:.1f}mm; the homing seek "
           f"({hm.SEEK_SPEED * 60:g}mm/min) is {ds:.3f}mm",
           "  head-on: room = 0.9 ot - 2t is what the lever has left to stop in; it passes where room > d",
           f"  (slotted: adjusted=True, t the row's tolerance; printed: t gains +/-{PRINTED:g}mm)",
           f"  {'row':<17}{'ot':>5}{'md':>5}  {'room slotted':>13}{'room printed':>13}  {'rapid':<7}{'seek only':<14}"
           f"{'dog flat t+d, slotted':>22}{'printed':>9}"]
    for name in TABLE_ROWS:
        s = SWITCHES[name]
        rapid = "passes" if head_on_room(name) > d else "fails"
        out.append(f"  {name:<17}{s.ot:>5g}{s.md:>5g}  {head_on_room(name):>11.2f}mm{head_on_room(name, PRINTED):>11.2f}mm"
                   f"  {rapid:<7}{seek_verdict(name):<14}{dog_flat(name, d):>20.1f}mm{dog_flat(name, d, PRINTED):>7.1f}mm")
    return out


def _sensor_line() -> str:
    s = SWITCHES["LJ12A3-4-Z-BX"]
    k = s.factor("aluminium")
    return (f"{s.name}: sn {s.sn:g}mm, sa {s.sa:g}mm; an aluminium target (k = {k:g}) is sensed within sa x k = "
            f"{s.sa * k:.2f}mm of its face and never touches it; a unit may operate as far out as "
            f"{SPREAD:g} x sn x k = {SPREAD * s.sn * k:.2f}mm")


def switches_text() -> str:
    """`aicad help switches` (no trailing newline)."""
    return "\n".join([
        "mech.trips_ok: where a limit switch trips, at the axis's rapid and at the homing seek",
        "The switch's wiring and its contacts: aicad help electrics; the guide: docs/guide/electrics.md, section 5.",
        "Also found by: homing, endstop, limit switch.",
        "",
        *_wrapped("yield mech.trips_ok(self.switch, self.slide, \"high\", speed=100*mm/s, accel=1000*mm/s**2, "
            "homing=cnc.GRBL): the switch (a LimitSwitch child), the mech.Slide (or a stage's exported travel), the end "
            "(\"low\" or \"high\"), the controller's homing (a cnc.Homing: its seek and pull-off), and "
            "four rules, each measured, none declared (Limit switches and homing.md, \"four inequalities per switch\"). "
            "With s the slide's position toward the end, t the trip tolerance, d = v²/2a the stopping distance at the "
            "fastest speed that can reach the switch:", "  "),
        *_wrapped("1. No false trip inside the travel: the earliest it may operate (the depression, less t) is at or past the "
            "travel's end. 2. Trips in time: the latest trip plus d is at or before the hard stop. 3. Not crushed: from "
            "the trip to where the axis stops the actuator is pressed at most 90% of its least overtravel (Omron), and "
            "a dog's flat holds it at least t + d past the trip; a sensor's target stays within its assured gap "
            "(sa x its material's factor) and never touches its face. 4. The pull-off clears the release band: "
            "pull_off > md, so grbl's and FluidNC's 1.0mm default ($27, pulloff_mm) fails a V-156 (md 1.5mm), and the "
            "message names the $27 to set. And a fifth, off the line: a striker pressing the actuator's envelope deeper "
            "than its contact line accounts for fails \"struck off its line\", naming the part and the move.", "  "),
        *_wrapped("Measured: where the switch operates, by casting the actuator's contact line (its actuator port) against "
            "the strikers at each pose past the end (default the slide's part and carried=; striker= for a still dog "
            "when the switch rides the slide), failing \"not struck\" with how far off the line the striker passes; the "
            "hard stop, by sweeping the slide's moving parts past the end for the first touch of a still part but the "
            "actuator (none within the latest trip plus d plus "
            f"{HARD_STOP_ROOM:g}mm: the axis has room, and the record says so; a contact already there at the "
            "travel's end is swept too, a stop where the stroke drives it deeper, and needs a mech.turns_ok of the same "
            "slide beside the trips to judge it over the travel, else trips fails \"carried contact\", naming the "
            "pair); t, the row's "
            f"operating tolerance plus the mount's, taken along the actuator's line and along the travel: "
            f"+/-{PRINTED:g}mm for a printed host (Omron's general tolerance), ISO 2768-m for a machined one, none "
            "under LimitSwitch(..., adjusted=True), a slotted mount set at assembly, read: its screws through slots "
            "along the travel, each free the round hole's tolerance each way, a post in a slot too, else "
            "adjusted=True fails naming the slot (the pack's build order notes the "
            f"setting); a sensor's trip spread by IEC 60947-5-2: it may operate anywhere from sa x k to {SPREAD:g} x sn x k from its face. "
            "speed= and accel= are the axis's rapid, else the mech.drives_ok on the same slide in the same checks(); "
            "seek_only=True reads grbl's homing seek instead "
            f"({hm.SEEK_SPEED * 60:g}mm/min), and the record says the design then depends on soft limits being on (the "
            "pack's build order notes the controller's settings, and GAPS.md lists them). "
            "turns leaves a switch's actuator to trips, for these strikers on a sweep along this slide; the case "
            "stays swept.", "  "),
        "What passes at the router's numbers:",
        *table_lines(),
        *_wrapped(f"A head-on lever fails at rapid whatever its row (the best, the D2HW long hinge, has "
            f"{head_on_room('D2HW_LONG_HINGE'):.2f}mm of room against d {rapid_d():.1f}mm): it is a homing switch at "
            "seek speed behind soft limits, or a hard limit struck by a dog with a flat of t + d, or a proximity "
            f"sensor. {_sensor_line()}.", "  "),
    ])
