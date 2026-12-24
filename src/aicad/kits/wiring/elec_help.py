"""`aicad help electrics` (W3 spec §10.5, plan Task 10): the machine's power, one page. Its sections
are the guide's (`docs/guide/electrics.md`, whose runnable examples tests/test_electrics_help.py builds); every number
here is read from the code that applies it (the ampacity tables, the rows), never typed twice.

Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.kits.wiring import ampacity as amp
from aicad.kits.wiring import pull_ups
from aicad.library.catalogue_search import rows
from aicad.kits.wiring.electrics_checks import GRBL_WIRING, JAMECO, MARGIN, MEAN_WELL_70

DRIVERS = rows("stepper_driver")  # the catalogue's drivers (the devices kit's), by name

WIDTH = 116
HEADINGS = (
    "Ports: power= and its three forms",
    "Circuits: sources, loads and what a cable carries",
    "cables_ok's current: every link a cable passes",
    "electrics_ok: five rules, a margin, rated",
    "Advice, not checks",
)


def _p(text: str, indent: str = "", more: str | None = None) -> list[str]:
    """`text` wrapped to the page's width; later lines indented by `more` (default `indent`)."""
    return textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=indent if more is None else more,
                         break_long_words=False, break_on_hyphens=False)


def electrics_text() -> str:
    """`aicad help electrics` (no trailing newline)."""
    share = DRIVERS["DM556"].share
    pull_ups.of()  # the kits' declared pull-ups, loaded
    declared = "; ".join(f"{board}: {p.amps.value * 1000:g}mA, {p.source.title}: {p.source.where}"
                         for board, p in pull_ups.PULL_UPS.items()) or "none declared"
    factors = ", ".join(f"{t}°C {f:g}" for t, f in sorted(amp.AMBIENT_FACTORS.items()))
    vde = ", ".join(f"{s:g}mm² {a:g}A" for s, a in sorted(amp.VDE_GROUP2.items()))
    cores = ", ".join(f"{n}: {f:g}" for n, f in sorted(amp.CORE_FACTORS.items()))
    out = [
        "aicad electrics: the machine's power: a supply, its drivers and controllers, the cables'",
        "current end to end. Where a limit switch trips: aicad help switches. Parts: aicad catalog \"limit switch\",",
        "psu, driver, \"speed controller\", \"terminal block\"; the guide: docs/guide/electrics.md (every example built).",
        "Also found by: homing, endstop, limit switch, power budget, psu, supply, driver, ampacity, terminal block,",
        "volt drop.",
        "",
        HEADINGS[0],
        *_p("A port's electrical role is its power=. Every check reads the port, never a part's class, so a part of your "
            "own has the same checks as the catalogue's. Volts are a unit: 48*V times 10*A is 480*W. aicad "
            "imports: from aicad import A, Power, V, W, mm.", "  "),
        "    self.port(\"dc_out\", frame, hardware=MW_BARRIER, power=Power.out(48*V, 7.3*A, source=\"the maker's sheet\"))",
        "    self.port(\"dc_in\", frame, hardware=BLOCK_508_DEVICE, power=Power.into((20*V, 45*V), feeds=(\"motor\",), "
        f"share={share:g}))",
        "    self.port(\"x_limit\", frame, hardware=JST_XH_HEADER, power=Power.signal(\"in\", volts=3.3*V))",
        *_p("Power.out(volts, amps): a source, a supply's output or a driver's motor terminals (volts=None, "
            "set_by=\"motor\": the motor's own current, within amps, the range's top: a motor wound for more runs at most at "
            "amps, and every check reads it there; peak= the maker's short-term figure). Power.into(volts, ...): a load or a pass-through; volts one value, a (low, high) window, or None "
            "(its source sets them); what it draws is amps=, else watts= over the circuit's volts, else, for a "
            "pass-through, share= of its feeds' currents (one figure, or one per feed: share={\"motor\": 0.67, \"servo\": "
            "1.0}) or their watts over efficiency= x volts, never both; peak= a load's short-term draw over amps (a "
            "servo's stall), reported by supply and not counted; basis= where the draw comes from, \"maker\", "
            "\"standard\", \"typical\" or \"assumed\" (left out: your own, declared; rated lists each not the "
            "maker's); ac=True a mains input, "
            "which has no cable and is \"not checked: mains\". Power.signal(\"in\" or \"out\", form=): a switch's contacts "
            "or a board's input; form one of contact, npn, pnp, two_wire, logic, pwm, analog; volts= an input's "
            "pull-up level, rating=(5*A, 30*V) or ratings=((2*A, 12*V), (1*A, 24*V)) a switch's contacts, supply= a "
            "powered sensor's window or a header's feed, residual= a 2-wire sensor's on-state volts, shared=True an "
            "input that may take two signals.", "  "),
        *_p("source=\"text\" says where the figures come from. The catalogue's PowerSupply, StepperDriver, "
            "SpeedController, LimitSwitch and Board declare theirs from their rows; a Nema's lead draws its winding "
            "current, a Spindle's its power_in at its volts. A refusal is bad-power at your line, naming the field and "
            "an example: 48 for 48*V, a window the wrong way round, amps= with watts=, share= with efficiency=, a share "
            "by feed that does not name each feed once, a share or efficiency outside (0, 1], a peak= under amps=, a "
            "basis not listed, a form or a direction that is not listed, a rating that is not (current, voltage), a power= that "
            "is not a Power. power= on a part or a motion port (an export) is bad-port: give it on the child's own port.",
            "  "),
        "",
        HEADINGS[1],
        *_p("Cables join ports and make circuits. A circuit has one source (a Power.out port, or a signal output) and "
            "the loads it reaches (Power.into, signal inputs); a port two cables share is a junction, but a Socket "
            "port (a terminal block, a header) takes any number of cables and is never one: Cable(..., "
            "terminals=(\"FERRULE_15\", None)) names what each end is crimped with there (None: the socket's mate for a "
            "header, else the ferrule of the core's own section). A circuit with two sources or a loop is refused "
            "when a check reads it (bad-cable), naming the cables or ports; several signal outputs on one input are "
            "one signal circuit (two NC switches in series: the input is shared=True).", "  "),
        *_p("What a load draws, at the circuit's volts: amps=; else watts= over volts; else a pass-through's "
            f"share of its feeds' currents ({share:g}: a chopper driver draws at most 67% of its motor's phase current, "
            "Gecko's ceiling; Leadshine says 50 to 70% for an unregulated supply; a linear regulator's 1.0) or its feeds' "
            "watts over efficiency x volts; a motor on a driver that sets less than its winding draws the driver's "
            "top, through any junctions (its cables, the supply and drives read that one figure); "
            "a signal input its own Power.signal(\"in\", amps=), else its controller's pull-up, which the kit of its "
            f"firmware declares for its board ({declared}), else none: its cables are fit-checked at no current. "
            "A load whose draw no maker publishes (the MKS DLC32 board's) is named and left out of the sum, and rated "
            "lists it: give Power.into(..., amps=). A cable's current is the sum of the loads beyond it from the source, so a daisy "
            "chain carries more near the supply and a star each branch its own. A given Cable(current=10.4*A) wins, the "
            "circuit's own figure stated beside it. A cable with no power anywhere is W1's: current= or a motor's "
            "winding.", "  "),
        "",
        HEADINGS[2],
        *_p("yield from cables_ok(self, ambient=40): ambient is the room's temperature, a plain number in °C (one "
            "machine, one air: an electrics_ok in the same checks() at another ambient fails its rated record naming "
            "both). The "
            "current rule holds the cable's current to four links, each with its rating and source in the record:", "  "),
        *_p(f"1. The conductor: the maker's own table when the row has one (CableSpec.amps, igus' per datasheet), else "
            f"VDE 0298-4 group 2 at 30°C ({vde}; a section between two rows takes the row below), which, like a "
            "stock lead's assumed gauge, is not the cable's maker's, so rated lists the conductor (LAPP's rows). "
            f"Derated by "
            f"Kollmorgen's ambient factors, base 40°C ({factors}; none credited under 30°C, not rated past 60°C), by "
            f"VDE 0298-4 Table 26's factor for the loaded cores (1 up to 4; {cores}), and by {amp.GROUPED_TWO:g} where "
            "another cable that carries current rides the same chain (two are sourced; for more it is applied and "
            "labelled unsourced). Over it fails cable-current, naming the smallest-od catalogue cable that carries it.",
            "    ", "       "),
        *_p("2. Each end's terminal: a housing's rating per contact (JST VH's, PH's and Mini-Fit Jr.'s from their "
            "makers; JST XH's 3A and Micro-Fit 3.0's 5A from distributors' tables and GX16's 5A from sellers', so "
            "rated lists those); a ferrule "
            "or a ring lug has no rating of its own and passes to its socket; Terminal.wire holds the core's section "
            "(FERRULE_05 on a 1.5mm² core is cable-fit, naming FERRULE_15).", "    ", "       "),
        *_p("3. Each end's socket (a port whose hardware is a Socket): its rating (a distributor's, the KF301's, rated "
            "lists), else the device port's own where the maker rates the port and not its block (Power.out amps, "
            "\"the maker's rating of this port\"; with no source= it is your declaration, which rated lists); whether it "
            "takes the terminal and the section; and its poles against the loaded cores that land there (on a DC "
            "circuit a cable lands a pair, 2 of its loaded cores, the rest cut back).", "    ", "       "),
        *_p("4. A junction's mate: both cables are crimped with the port's terminal, and the other's core is stated.",
            "    ", "       "),
        *_p("\"Not rated\" is said, never passed: no table for the section (under 0.14mm², or an unpublished mm2), an "
            "ambient past 60°C, a ferrule at a port naming no socket, a terminal or socket with no rating. A rating not read "
            "from its maker is no better: a conductor rated only from VDE 0298-4's table or an assumed gauge, a "
            "housing or socket rated from a distributor's table or sellers' listings, your own with only source= "
            "text. electrics_ok counts all of these (rated, below), each with a fix its maker rates. A link over its rating passes with the warning cable-current (allow(\"cable-"
            "current\", on=self.lead, reason=...) narrows it to one cable); one that does not fit, a terminal that does "
            "not hold its core, a socket that does not take the terminal or the section, more conductors than poles, "
            "fails with cable-fit, which is not allowable (a crimp that does not hold is not a judgement call). The "
            "fits are read whether or not a current is known; a signal circuit is fit-checked only. The resistance rule "
            "adds the loop's volt drop at that current as an info line with no threshold (\"drop 0.034V at 1.876A, "
            "0.07% of 48V\"): none is sourced.", "  "),
        "",
        HEADINGS[3],
        *_p("yield from electrics_ok(self, ambient=40, margin=None, rated=\"list\"): one record per rule per subject; "
            "ambient is the bay's air in °C (40: an unvented electronics box); where a thermal.network finds "
            "the air round a supply hotter, it is derated at that. A machine with no port with power= is "
            "refused (bad-check-args), naming the parts that declare it.", "  "),
        *_p(f"supply, per source: every load at once (no diversity) against the supply's rating derated at ambient by "
            f"its curve (read by eye, labelled), with margin headroom: {MARGIN:.0%} by default ({JAMECO.title}: "
            f"\"{JAMECO.where}\"), margin=0.3 Mean Well's 70% load ({MEAN_WELL_70.title}), margin=0.1 Jameco's lower "
            "bound; any fraction from 0 up to 0.9. Over: the catalogue supply at the same volts that carries it, or a "
            "second supply. A supply of your own with only a Power.out is held to its stated amps, no derating; rated "
            "lists it (no supply row), as it does a governor's output.", "  "),
        *_p("volts, per load: its circuit's volts inside its window; off it, a supply whose volts are in it, or a "
            "buck converter of your own. fed, per load: a source reaches it (a motor lead on a signal header, a "
            "spindle with no controller, a cable that reaches no source fail). wired, per switch, sensor output and "
            "driver output: it reaches an input and the input fits it: a powered sensor's supply window against the "
            "header's feed (a 6 to 36V LJ12A3 on the DLC32's 5V pin), a 2-wire sensor's residual under half the "
            "input's pull-up (an E2E-X4MD1's 3V against 3.3V), an input taking two signals marked shared=True, a "
            "PWM output not on an analog input; a switch with wiring=\"no\" passes with the warning limit-no "
            f"({GRBL_WIRING.title}: \"Use NC switches\"); a motor whose winding current is over its driver's range "
            "passes with driver-current (the driver runs it at the range's top, at less torque, and every check reads "
            "it there; the message names the winding it asks and a driver rated for it; allow it on= the board or "
            "driver; mech.drives_ok reads that current through the circuit walk, junctions too, its torque in "
            "proportion). rated, once: the links on power circuits nobody rated (a conductor rated only from "
            "VDE's table or an assumed gauge, and a housing or socket rated by anyone but its maker, included), each "
            "source whose derating was not read (a supply row with no curve, or no row at all: a supply of your own, "
            "a governor's output), each power load whose draw is not published and each load counted at a draw not "
            "read from its maker (typical, assumed, a share, your own bare amps=), listed with their fix; passing by "
            "default, failing under rated=\"all\", for a "
            "design held to every link rated. The supply's mains input is \"not checked: mains\".", "  "),
        *_p("aicad export parts/machine.py --format cables writes <root>.power.tsv, read only from electrics_ok's "
            "records: a block per supply it checked (its draw, its rating derated at that check's ambient, and the "
            "margin against the one it was held to and Mean Well's 70%; a load with no published draw \"not counted\" "
            "and the margin \"draw unknown\", never a pass), then its loads with volts, amps and source; a supply no "
            "electrics_ok checks is one line, no ambient assumed. --format fab adds it to the pack, GAPS.md lists all "
            "that rated counts, each fit nobody read and each mains input, and an adjusted switch gets its step in "
            "build-order.md: set it to trip that far past the travel's end, checked with a meter.", "  "),
        "",
        HEADINGS[4],
        *_p(f"Wire NC: a broken NC wire reads as a trip, a failed NO switch lets the machine crash ({GRBL_WIRING.title}); "
            "electrics_ok warns limit-no on a NO. Fuses are advice: Littelfuse asks that a fuse run at no more than 75% "
            "of its rating, so 1.33 x the continuous current; a DC branch needs a DC-rated fuse (its 218 series lists "
            "no DC rating), and a supply's output fuse protects the wire, not the supply. A powered sensor on a board's "
            "5V header: an LJ12A3 (6 to 36V) cannot run from 5V; it needs a 12 or 24V feed of its own, its NPN output "
            "pulling the board's 3.3V node to ground (the DLC32's manual says 5V inputs, its schematic pulls them up "
            "to 3.3V). Mains wiring and electrical safety (the inlet, the fuse, the switch, earth bonding, creepage, an "
            "enclosure's IP rating), VFD and AC spindles, shielding, noise and debounce, the enclosure's heat (ambient= "
            "is given) and short-circuit current are not checked.", "  "),
    ]
    return "\n".join(out)
