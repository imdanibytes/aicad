"""`aicad help wiring` (W5 spec §5, plan Task 9): the machine's wiring to the pin, one page: a port's pins, how a
cable's cores land on them, `wiring_ok`'s rules and their fixes, and what the outputs write from the landing. Its
example is the guide's (`docs/guide/electrics.md`, "Wiring to the pin", built by tests/test_wiring_help.py), and the
figures it prints are read from the code that applies them (the roles, the rules, the LED drop, the DM556T's opto
level), never typed twice.

Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.core.pins import COIL_NETS, ROLES
from aicad.library.catalogue_search import rows
from aicad.kits.wiring.wiring_checks import LED_DROP, RULES

WIDTH = 116
HEADINGS = (
    "Pins: a port's terminals",
    "Landing: cores on pins",
    "wiring_ok: seven rules and their fixes",
    "Outputs: wiring.md, the harness, the diagram, FluidNC, commissioning",
    "An example",
    "Not checked",
)

# The guide's example (docs/guide/electrics.md, "Wiring to the pin"), the same text: tests/test_wiring_help.py
# builds it and holds the guide's block to it.
EXAMPLE = '''"""A driver bay wired to the pin: the guide's bay with its step cable, every core landed by matching."""
from aicad import Assembly, deg, mm
from aicad.kits.cnc import MKS_DLC32, Board
from aicad.kits.devices import LimitSwitch, PowerSupply, StepperDriver
from aicad.kits.mech import Nema
from aicad.kits.wiring import Cable, electrics_ok, wiring_ok


class WiredBay(Assembly):
    ambient = 40  # the bay's air in °C

    def build(self):
        self.psu = PowerSupply("LRS-350-48").at(670 * mm, 75 * mm, 0 * mm, -90 * deg)
        self.driver = StepperDriver("DM556T").at(500 * mm, 300 * mm, 0 * mm)
        self.motor = Nema(23, model="23HS22-2804S").at(540 * mm, 127.3 * mm, 55.5 * mm, 180 * deg)
        self.board = Board(spec=MKS_DLC32).at(250 * mm, -22 * mm, 0 * mm)
        self.psu24 = PowerSupply("LRS-50-24").at(354 * mm, -180 * mm, 0 * mm)
        self.switch = LimitSwitch("D2HW_ROLLER").at(180 * mm, 60 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in))
        self.lead = Cable("CF9_4X05", ends=(self.motor.lead, self.driver.motor))
        self.feed24 = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.board.dc_in))
        self.limit = Cable("CF9_3X014", ends=(self.switch.contacts, self.board.x_limit))
        self.step = Cable("CF9_3X014", ends=(self.board.x_step, self.driver.control))

    def checks(self):
        yield from electrics_ok(self, ambient=self.ambient)
        yield from wiring_ok(self)

__main_part__ = WiredBay
'''

# The same cable declared (a fragment: the guide's second block): what matching lands, written out.
DECLARED = ('self.step = Cable("CF9_3X014", ends=(self.board.x_step, self.driver.control),\n'
            '                  wiring={1: ("S", "PUL+"), 2: ("D", "DIR+"), 3: ("G", ("PUL-", "DIR-"))})')


def _p(text: str, indent: str = "  ", more: str | None = None) -> list[str]:
    return textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=indent if more is None else more,
                         break_long_words=False, break_on_hyphens=False)


def opto():
    """The DM556T's PUL+ level (an `OptoLevel`), as its row declares it."""
    return rows("stepper_driver")["DM556T"].pins()["control"][0].level  # the devices kit's row


def estimate(volts: float) -> float:
    """The DM556T's opto current (mA) at `volts` under its rated volts, as `levels` estimates it."""
    level = opto()
    return level.typical.value * 1000 * (volts - LED_DROP) / (level.volts.value - LED_DROP)


def wiring_text() -> str:
    """`aicad help wiring` (no trailing newline)."""
    level = opto()
    low, high = level.low.value, level.volts.value
    i_min, i_max = (c.value * 1000 for c in level.currents)
    typ = level.typical.value * 1000
    roles = ", ".join(f'"{r}"' for r in ROLES)
    out = [
        "aicad wiring: the machine's wiring to the pin: which core of each cable lands on which terminal, held pin by "
        "pin (W5).",
        "Ports carry pins=, cables land by matching their ends' pins by role, wiring_ok(self) checks every core, net "
        "and level,",
        "and the outputs (wiring.md, the harness, the wiring diagram, FluidNC's pins, the commissioning list) are read "
        "from it.",
        "The guide: docs/guide/electrics.md, \"Wiring to the pin\" (its example built); the power side: aicad help "
        "electrics.",
        "Also found by: pinout, terminal table, wiring diagram, pin, terminal, core, ferrule, bridge, polarity, opto,",
        "FluidNC pins.",
        "",
        HEADINGS[0],
        *_p("A port's terminals are its pins=, in the order the part prints them (pin 1 first), declared once on the "
            "catalogue part with their source: Pin(name, role, *, net=None, level=None, firmware=None, source=None, "
            "open_ok=False). aicad imports: from aicad import Pin, Power, V, A."),
        "    self.port(\"control\", frame, power=Power.signal(\"in\", form=\"logic\"), isolated=True, pins=(",
        "        Pin(\"PUL+\", \"in+\", net=\"step\", level=((4*V, 5*V), (7e-3*A, 16e-3*A), 10e-3*A), source=\"its "
        "manual\"),",
        "        Pin(\"PUL-\", \"in-\", net=\"step\", source=\"its manual\"), ...))",
        *_p(f"name is what is printed on the part (\"PUL+\", \"+V\", \"13\"); role one of {roles}: a DC rail's + and "
            "- (0V, GND), mains L, N and PE, a motor winding's end (coil, its net one of "
            f"{', '.join(COIL_NETS)}), a single-ended signal's out or in (net the signal: step, dir, enable, pwm, "
            "limit, speed; referenced to its part's -), an opto input's in+ and in- (anode and cathode), a switch's "
            "com, no and nc, and unused (nothing may land there). level: an out's high volts (5*V), an in's window "
            "((0*V, 3.3*V)), an in+'s (volts, (i_min, i_max)) or (volts, (i_min, i_max), i_typ), its volts a rated "
            f"high or a high window (the DM556T's {low:g} to {high:g}V, {i_min:g} to {i_max:g}mA, typical {typ:g}mA). "
            "firmware: the controller's own name for the pin (\"gpio.36\", \"I2SO.1\"), which the FluidNC file "
            "writes. open_ok=True: the part works with the pin unconnected, as its source says (the DM556T's ENA+ "
            "and ENA-: \"By default it is left UNCONNECTED (ENABLED)\"), so no cable need land it."),
        *_p("A port's pins agree with its Power, or the port is refused (bad-pin, at your line, naming the field): a "
            "DC port has a + and a -, a Power.signal(\"in\") an in or an in+/in- pair, a contact a com and its no or "
            "nc, a motor output its four coils, an ac=True port an L and an N, a pole (passes=, a switch or fuse) one "
            "L or N, or one + or -; a socket's poles at least the pins; names unique; a forwarded port keeps its "
            "child's pins and gives none of its own. A port with power= and no pins= gets pins derived from its "
            "Power, each named by its role and labelled assumed (wiring_ok's rated lists them): give pins= from the "
            "maker's sheet."),
        *_p("Inside one part every - pin is one node (a board's ground plane), unless its port is isolated=True (a "
            "Mean Well output, an opto input) or common=False (a low-side switched output, whose M- is the "
            "switching MOSFET's drain, not its 0V: the speed controllers' spindle terminals); every PE pin is one node "
            "(its chassis), and a port's pins of one rail one node (an LRS strip's three +V)."),
        "",
        HEADINGS[1],
        *_p("Matched, with no wiring=: each pin at one end pairs with a pin at the other, in this order: 1. same role "
            "and net (+ to +, - to -, L, N, PE, coil A+ to coil A+); 2. a signal: an out net X to an in or in+ of net "
            "X; an in- takes the output part's - on the same port (common cathode: one core, bridged at the input "
            "end onto every such in-: the DLC32's G on the DM556T's PUL- and DIR-); 3. a contact to an input: the "
            "switch's com to the input's -, its nc (or no, by its wiring) to the in. A pair is optional where either "
            "pin is (the board's E on the DM556T's open_ok ENA+), but a pin that needs a rail the other end offers "
            "takes it (a sensor's + on a header's 5V). The pairs take cores in core order (a spec's colours where it "
            "has them; a stock lead's own pins fix which core is which), the same whichever way the cable runs; "
            "cores left over are spares, cut back and insulated at both ends. A 4-core cable on two-pin DC ports "
            "lands one pair, two spare. A mains cord's blue left over beside a landed L is its neutral, "
            "\"unmodelled\" (W4's single line), never a spare."),
        *_p("Refused at the cable's line (bad-wiring, when a check reads it): needed pins left over at both ends, an "
            "opto's in- left over, a pin with two candidates; the message names the pins and a wiring= that lands "
            "them, or a converter where the ends carry different signals (a PWM output on a 0-10V input). Needed "
            "pins left at one end only are a fan-out (an inlet's L on a contactor's one pole): another cable at that "
            "port must land them, and wiring_ok's landed rule holds it."),
        *_p("Declared, where the match is ambiguous or the builder's choice: wiring={core: (pin at end a, pin at end "
            "b)}, keyed by core number or colour (\"BK\"); a tuple lands one core on two pins at that end (a bridge: a "
            "short link at that terminal, or both in one twin ferrule), None leaves that end unlanded; every core "
            "named, or spare=(3, 4) the rest. A declared copy of a matched landing lands the same nets:"),
        *("    " + line for line in DECLARED.splitlines()),
        *_p("Junctions: a port two cables meet at that has no pins, no Power and no Socket (a Terminal housing, the "
            "router's x_join on X's motor plate) carries its terminal's pins, 1 to n: the cable whose far end is pinned "
            "lands first, core i on pin i, and the next cable takes them, so a net runs through. Any other port two "
            "cables share (a supply's strip, a device port with pins) is a shared node: each cable is matched "
            "against its real pins, spread over a strip's positions."),
        "",
        HEADINGS[2],
        *_p(f"yield from wiring_ok(self, rated=\"list\"): one record per rule per subject, the rules {', '.join(RULES)}. "
            "A machine with no cable landing on a pin is refused (bad-check-args). Every failure names its fix:"),
        *_p("landed, per cable: every core lands at both ends or is a spare; every pin a circuit needs has a core "
            "from some cable at its port (a fed load's + and -, an opto's in+ and in-, all four coils, a switch's com "
            "and its wired contact), else it fails naming the pin (open_ok=True offered on a signal pin its sheet lets "
            "stay open, never on a rail); a pin with more conductors than its socket takes (Socket.per_pole; two in "
            "a twin ferrule where its ferrule_max and wire range hold both) fails naming a twin ferrule or a bigger "
            "block; a landing's refusal fails here, bad-wiring.", "    ", "      "),
        *_p("cores, per cable: the cores its landing needs against the cores it has: \"4 cores needed, the cable has "
            "3 (CF9_3X014)\", naming a catalogue cable with more (CF10_4X025C), or open_ok=True on a pin the sheet "
            "lets stay open.", "    ", "      "),
        *_p("polarity, per net: no + with a - (one part's own: \"a short\"; a load on its source's other rail: "
            "\"reversed: land each + on a + and each - on a -\"; a motor: \"the motor turns backwards\"); L only on "
            "L, N on N, PE on PE; no two outputs, no output on a rail; no output of one signal on an input of another "
            "(\"step onto dir: swap cores 1 and 2 of x_step\"); no opto reversed (its in+ on a -, its in- driven: "
            "\"its LED never conducts: swap PUL+ and PUL-\"), no in+ left open unless open_ok; each winding's two "
            "ends on one driver phase (A+ and B+ on one: \"the motor will not turn\"). A winding the other way round "
            "passes with the warning winding-reversed, once a motor (two reversals cancel): swap A+ and A- at one "
            "end, or invert the axis in firmware ($3); allow it with a reason.", "    ", "      "),
        *_p("levels, per signal net with an output and an input: the forms fit (a PWM output on a 0-10V input fails "
            "naming a converter); the output's high inside an in's window; at an opto, its rated volts passes, over "
            "it fails naming the series resistor its source gives (\"2k for +24V\"), else (V - V_rated) / i_typ; "
            "under its high window fails (3.3V on the DM556T's 4 to 5V); inside it the current is estimated, i_typ "
            f"x (V - {LED_DROP:g}V) / (V_rated - {LED_DROP:g}V) (3.3V: {estimate(3.3):.2f}mA), and fails under i_min. "
            "Where a figure is unpublished the net is \"not read\" and rated lists it, never a silent pass.",
            "    ", "      "),
        *_p("reference, per net with a single-ended input: the input's - and the output's - on one net (a return "
            "core, or a common - through the supplies), else \"no return: the signal floats\": land a return core. "
            "Opto inputs are exempt (their in- is the return).", "    ", "      "),
        *_p("firmware, once: every board pin a core lands on, with its firmware name (listed, passing; the FluidNC "
            "file cannot name a pin without one). rated, once: the derived pins, the levels not read, the opto "
            "currents only estimated, the twin ferrules whose fit is not read and the pins whose conductors meet no "
            "Socket: listed and passing; wiring_ok(self, rated=\"all\") fails while any remains.", "    ", "      "),
        "",
        HEADINGS[3],
        *_p("The fab pack (aicad export parts/machine.py --format fab) writes wiring.md wherever a cable lands a "
            "pin: per cable a table of core, colour, from (part, port, pin), to, its terminal (cables_ok's; \"not "
            "read: no cables_ok\" where the build checks no runs; a twin ferrule where a pin holds two "
            "conductors), matched or declared and the rule, its bridges (a link wire, or the core and the link in one "
            "twin ferrule), spares and the optional pins left open with their sheet's words; then per part a "
            "terminal table, each pin with what lands there and where it comes from (drv_x.control PUL+ <- core 1 "
            "of x_step, board.x_step S), as a control panel is wired, a cord's earth core on the pins its pe= "
            "names included. The BOM's wiring rows buy each bridge's link wire (30mm of its cable's core section) "
            "and a twin ferrule for each pin the landed rule says holds two, each row naming its pins. aicad export "
            "--format cables (with cables_ok) writes the same <root>.wiring.md beside the cut list and the WireViz "
            "harness (<root>.harness.yml), each connector with its pin labels and each core to its real pin, "
            "bridges as loops."),
        *_p("aicad drawing parts/machine.py --wiring (MCP drawing wiring=true; the fab pack's drawings/wiring.svg "
            "and .pdf): a block diagram, each part with a landed port a box of its ports and pins, in columns by "
            "stage from the sources, each cable a line labelled with its name, each pin labelled with its "
            "destination (aicad help drawing)."),
        *_p("The controller (aicad help controller): the fab pack's controller/fluidnc-axes.yaml writes each axis's "
            "step and direction pins from the board pin its driver's PUL+ and DIR+ land on, its limit pin with :low "
            "and :pu by NC or NO and the board's own pull-ups, the shared disable where ENA is landed, the i2so bus, "
            "a probe and a PWM spindle where wired, and with I2SO step pins its stepping: engine: I2S_STATIC (and "
            "dir_delay_us from the drivers' direction setup where their makers give it); NO_PIN only where nothing "
            "lands, its comment saying why. Its README's commissioning, read off the nets: before power a "
            "continuity check per net (the protective earth by the bonding test, a low-ohm reading, not a beep) and "
            "a polarity check per supply output (a motor's lead unplugged for the + to - check: its winding reads "
            "about an ohm), the drivers' switches, the first power with the motors unplugged, then each motor."),
        "",
        HEADINGS[4],
        *_p("The guide's driver bay with its step cable (docs/guide/electrics.md): every core lands by matching. "
            "wiring_ok passes: the step cable S on PUL+, D on DIR+ and G on PUL- and DIR- bridged, ENA open; the "
            "limit COM on GND and NC on IO36, its 5V open, one core spare; each feed a DC pair; the motor's BK GN "
            "RD BU (A+ A- B+ B-) on the driver's phases; firmware I2SO.1, I2SO.2 and gpio.36; rated lists the bridged PUL- (the "
            "DM556T's P1 names no Socket)."),
        *(("    " + line).rstrip() for line in EXAMPLE.rstrip("\n").splitlines()),
        "",
        HEADINGS[5],
        *_p("Designed boards and their traces, signal integrity (shielding, noise, ground loops), wire-number "
            "sleeves, crimp tooling, ladder diagrams and any simulation. The mains neutral is W4's single line (a "
            "cord's blue is \"unmodelled\"), a contactor coil's A2 the same. No differential output role (out+/out- on an opto), no brushed or "
            "three-phase motor leads: a stepper's four coils only."),
    ]
    return "\n".join(out)
