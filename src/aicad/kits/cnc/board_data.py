"""Controller boards, bought in (G2b spec §1; the cnc kit's since open core O5): an Arduino Uno with a CNC shield, the
EiBotBoard, BTT's SKR Mini E3 V3 and the MKS DLC32, each with its sourced outline and holes, and (W3, W5) its
electrical ports and their pins. Every value is a `Sourced` value with its `Source`. A board the table lacks is
`bad-part`, naming the boards it has.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, Bolt
from aicad.core.pins import Pin
from aicad.core.power import Power
from aicad.core.units import A, Quantity, V, mm, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse, _s, pin_source


# --- sources -----------------------------------------------------------------------------------------------------------

ARDUINO = Source("Arduino Uno R3 datasheet (A000066)", "§5.4: 68.58 x 53.34, 4 x Ø3.20 holes", "maker",
                 url="https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf",
                 note="NopSCADlib's ArduinoUno3 agrees; a CNC Shield V3 has the same footprint")
SHIELD = Source("AZ-Delivery CNC Shield V3", "'Size: 68 x 53 x 18mm'", "typical",
                url="https://www.az-delivery.de/en/products/az-delivery-cnc-shield-v3")
EBB = Source("SparkFun EiBotBoard v2.3 board file", "outline 56.896mm square; 4 x Ø3.302 STAND-OFF holes on a "
             "48.26mm square", "maker",
             url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd",
             note="v2.7's PDF keeps the same ratio")
BTT = Source("BTT SKR Mini E3 V3.0 size drawing", "103.75 x 70.25; five holes", "maker",
             url="https://raw.githubusercontent.com/bigtreetech/BIGTREETECH-SKR-mini-E3/master/hardware/"
                 "BTT%20SKR%20MINI%20E3%20V3.0/Hardware/BTT%20E3%20SKR%20MINI%20V3.0_SIZE_20220301.pdf")
MKS = Source("MKS DLC32 V2.0 size drawing", "90 x 70; corner holes 82 x 62 apart", "maker",
             url="https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
                 "MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf")
MKS_HOLES = Source("MKS DLC32 V2.0 size drawing", "corner holes 82 x 62 apart on a 90 x 70 board", "typical",
                   url="https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
                       "MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf",
                   note="assumed: the research reads the holes 'about 4mm in from each edge'; the 82 x 62 spacing is "
                        "the drawing's")
MKS_HEIGHT = Source("MKS DLC32 listing", "'90 x 70 x 20 mm'", "typical", url="https://makerselectronics.com/?p=446077")
BOARD_HOLE = Source("an undimensioned board hole", "Ø3.2 for M3", "typical",
                    note="assumed: the BTT and MKS drawings leave the holes undimensioned (NopSCADlib uses 3.0)")
BOARD_PARTS = Source("a board's components envelope", "its height above the board", "typical",
                     note="assumed: no source gives it; measure your board")
PCB = Source("FR-4 board thickness", "1.6mm", "typical", note="the common thickness; NopSCADlib's boards are 1.6")


# --- boards -----------------------------------------------------------------------------------------------------------


_FACINGS = ("+z", "+x", "-x", "+y", "-y")


@dataclass(frozen=True)
class BoardPort:
    """A board's electrical port (W3 Decision 21): `name` (the port's, `board.ports["x_limit"]`), `at` its connector's
    centre (x, y) from the board's lower-left corner, as `holes` are, `facing` the way a cable leaves it ("+z": a
    header plugged from above; "-x", "+x", "-y", "+y": an edge connector, its port on that edge), `socket` the
    catalogue `Socket`'s name (`aicad catalog socket`) or, where the header takes a housing itself, a `Terminal`'s
    (`HARWIN_254`; None: no catalogue socket matches it, the source says what it
    is), `power` its `Power`, `source` the `Source` its place and its figures come from. Checked at your line."""

    name: str
    at: tuple
    facing: str
    socket: str | None
    power: Power | None
    source: Source
    pins: tuple = ()  # W5: its terminals (aicad.Pin), pin 1 first, each with its source; () derives them

    def __post_init__(self):
        src = caller_source()
        if not (isinstance(self.pins, tuple) and all(isinstance(p, Pin) for p in self.pins)):
            raise PartError(f"BoardPort {self.name}: pins is its terminals, a tuple of aicad Pins in the board's "
                            f"order (pins=(Pin(\"5V\", \"+\"), Pin(\"GND\", \"-\"), Pin(\"IO36\", \"in\", "
                            f"net=\"limit\"))), or () to derive them from its power; got {value_text(self.pins)}",
                            source=src)
        if not (isinstance(self.name, str) and self.name.isidentifier() and not self.name.startswith("_")):
            raise PartError(f"BoardPort name is the port's name, a Python identifier (name=\"x_limit\"), got "
                            f"{value_text(self.name)}", source=src)
        at = self.at
        if not (isinstance(at, tuple) and len(at) == 2 and all(isinstance(v, Quantity) and v.dim == "length"
                                                               and math.isfinite(v.value) for v in at)):
            raise PartError(f"BoardPort {self.name}: at is its connector's centre (x, y) from the board's lower-left "
                            f"corner, two lengths (at=(86.3*mm, 56.6*mm)), got {value_text(at)}", source=src)
        if self.facing not in _FACINGS:
            raise PartError(f"BoardPort {self.name}: facing is the way its cable leaves, one of "
                            f"{', '.join(_FACINGS)} (facing=\"+z\" for a header plugged from above), got "
                            f"{value_text(self.facing)}", source=src)
        if self.socket is not None and not isinstance(self.socket, str):
            raise PartError(f"BoardPort {self.name}: socket is a catalogue Socket's name (socket=\"JST_XH_HEADER\": "
                            f"aicad catalog socket), or a Terminal's where the header takes that housing itself "
                            f"(socket=\"HARWIN_254\": aicad catalog terminal), or None; got {value_text(self.socket)}",
                            source=src)
        if self.power is not None and not isinstance(self.power, Power):
            raise PartError(f"BoardPort {self.name}: power is its aicad Power (Power.signal(\"in\", volts=3.3*V)), "
                            f"or None; got {value_text(self.power)}", source=src)
        if not isinstance(self.source, Source):
            raise PartError(f"BoardPort {self.name}: source is the Source of its place and figures, an "
                            f"aicad.cards.Source (source=Source(\"its pin sheet\", \"J7, 5.0 pitch\", \"maker\")), "
                            f"got {value_text(self.source)}", source=src)


# a Board's own features and ports (aicad.kits.cnc.boards.Board.build): a BoardPort may not take one, nor its frame's
BOARD_OWN = frozenset({"slab", "mounting_holes", "parts", "top_frame", "wells", "mounting", "top", "bottom", "spec"})


def _board_names() -> frozenset:
    """Every name a `Board` holds besides its ports': its own (`BOARD_OWN`), a part's reserved names and methods."""
    from aicad.core.graph import MEASURE_NAMES, PART_ATTRIBUTES
    from aicad.core.part import Part

    return BOARD_OWN | Part._reserved | MEASURE_NAMES | PART_ATTRIBUTES | {"kind", "cuts", "designation", "sku",
                                                                            "own_row", "shop_frame", "supplied_with",
                                                                            "bought_source", "not_checked"}


@dataclass(frozen=True)
class BoardFirmware:
    """W5 (spec §5): what a FluidNC config needs of a board beyond its pins' `firmware` names: `i2so`, its I2S output
    shift register's bus, `(("bck_pin", "gpio.16"), ("data_pin", "gpio.21"), ("ws_pin", "gpio.17"))` (FluidNC's
    `i2so:` block, written where any pin it names is `I2SO.n`), with its `source`; `pulled_up`, the ports whose
    input the board pulls up itself (so FluidNC's `:pu` is not wanted), with `pull_source`."""

    i2so: tuple = ()
    source: object = None
    pulled_up: tuple = ()
    pull_source: object = None


@dataclass(frozen=True, repr=False)
class BoardSpec(_BoughtIn):
    """A controller board: `length` (x) x `width` (y) x `thickness`, `holes` (x, y) from its lower-left corner, each
    `hole_d` for its `screw` (R1; None on a board of your own that names none), and a components envelope `parts_h`
    above it. W3: `ports`, its electrical ports (`BoardPort`s), where its maker publishes them (the MKS DLC32's)."""

    kind: ClassVar[str] = "board"
    aliases: ClassVar[tuple[str, ...]] = ("board", "pcb", "controller", "controller board", "circuit board")

    name: str
    length: Quantity
    width: Quantity
    thickness: Quantity
    hole_d: Quantity
    parts_h: Quantity
    holes: tuple = field(default=(), compare=False)
    own_words: tuple = field(default=(), compare=False)
    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
    source: str = field(default="", compare=False)
    ports: tuple = field(default=(), compare=False)  # W3: its BoardPorts
    fluidnc: BoardFirmware | None = field(default=None, compare=False)  # W5: its i2so bus and own pull-ups

    def __post_init__(self):
        if not (isinstance(self.ports, tuple) and all(isinstance(p, BoardPort) for p in self.ports)):
            raise PartError(f"BoardSpec {self.name}: ports is a tuple of BoardPort(...), got {value_text(self.ports)}",
                            source=caller_source())
        names = [p.name for p in self.ports]
        twice = sorted({n for n in names if names.count(n) > 1} | ({"mounting", "top", "bottom"} & set(names)))
        if twice:
            raise PartError(f"BoardSpec {self.name}: port {twice[0]} is named twice (a Board has mounting, top and "
                            f"bottom of its own): rename it (name=\"{twice[0]}_2\")", source=caller_source())
        # a Board's own names, and the `<name>_at` frame each port is on, are one
        # namespace with its ports: a clash is refused here, at the spec's line, not at build with a namespace error
        taken = _board_names()
        for p in self.ports:
            clash = next((n for n in (p.name, f"{p.name}_at") if n in taken or (n != p.name and n in names)), None)
            if clash is not None:
                raise PartError(f"BoardSpec {self.name}: port {p.name}: a Board names {clash} itself (its "
                                f"{'frame for this port' if clash != p.name else 'own feature, port or attribute'}); "
                                f"rename the port (name=\"{p.name}_in\")", source=caller_source())
        # a port's connector lies on the board: 0 to its length along x, 0 to its width along y
        for p in self.ports:
            x, y = p.at[0].value, p.at[1].value
            if not (-1e-9 <= x <= self.length.value + 1e-9 and -1e-9 <= y <= self.width.value + 1e-9):
                raise PartError(f"BoardSpec {self.name}: port {p.name} at=({x:g}*mm, {y:g}*mm) is off the board "
                                f"(0 to {self.length.value:g} along x, 0 to {self.width.value:g} along y, from its "
                                f"lower-left corner): check at=", source=caller_source())
        # a mounting hole lies wholly on the board, as its ports do (a replace() of length and width alone keeps the
        # holes measured from the old board's corner: the hole-edge lint reads what this leaves)
        r = self.hole_d.value / 2
        for x, y in self.holes:
            x, y = x.value, y.value
            if not (r - 1e-9 <= x <= self.length.value - r + 1e-9 and r - 1e-9 <= y <= self.width.value - r + 1e-9):
                raise PartError(f"BoardSpec {self.name}: its Ø{self.hole_d.value:g}mm hole at ({x:g}*mm, {y:g}*mm) "
                                f"breaks out of the board (0 to {self.length.value:g} along x, 0 to "
                                f"{self.width.value:g} along y, from its lower-left corner): check holes=",
                                source=caller_source())

    @property
    def words(self) -> tuple[str, ...]:
        return self.own_words

    def extra(self) -> dict:
        out = {} if self.screw is None else {"screw": self.screw.name}
        if self.ports:
            out["ports"] = ", ".join(p.name for p in self.ports)
        return out

    @property
    def part(self) -> str:
        return f'Board("{self.name}")'

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes about the board's centre, for `Holes(at=)` (the board's frame: origin at its centre)."""
        return [(Quantity(round(x.value - self.length.value / 2, 9), "length"),
                 Quantity(round(y.value - self.width.value / 2, 9), "length")) for x, y in self.holes]


def _holes(points, source) -> tuple:
    return tuple((sourced(x * mm, source), sourced(y * mm, source)) for x, y in points)


_EBB_IN = 4.318  # the EBB's holes from each edge: (3.81 + 0.508)
ARDUINO_UNO = BoardSpec("arduino_uno", *_s((68.58, 53.34), ARDUINO), sourced(1.6 * mm, PCB),
                        sourced(3.2 * mm, ARDUINO), sourced(18 * mm, SHIELD),
                        holes=_holes(((13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62)), ARDUINO),
                        own_words=("arduino", "uno", "cnc", "shield"), screw=M3)
EBB_SCH = Source("SparkFun EiBotBoard v2.3 schematic (EiBotBoard-v23.sch, Eagle)", "'V+ Motor Power input - center "
                 "positive. 9V to 30V DC'; the trimpot sets the 'max current through motor phases. From 46mA to 1.25A "
                 "per phase. You can push to about 1.5A per phase with lots of cooling because only 2-layer board'; "
                 "REF_RA0 2.58V = 1.35A; 'If all 4 phases at 1.2A, polyfuse will trip'; the 5V regulator IC5 for RC "
                 "servo power, 'only good for 1 or 2 servos worth of power'", "maker",
                 url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.sch",
                 note="retrieved 2026-10-24 (GitHub raw), the text notes read from the Eagle file; v2.3 is the newest "
                      "board file in SparkFun's repository, so a shipping v2.x board's figures may differ")
EBB_BRD = Source("SparkFun EiBotBoard v2.3 board file (EiBotBoard-v23.brd, Eagle)", "the outline -0.508 to 56.388 square "
                 "(so a place here is the file's + 0.508, from the board's lower-left corner); J7 POWER_JACK_SMD at "
                 "(40.64, 3.81) R90, its body from y -1.19 to 13.61, its mouth at the -y edge (silk '9-30VDC', 'IN'); "
                 "JP9 and JP10 MOLEX-1X4 (2.54 pitch), their pads at y 50.8, x 21.59 to 29.21 (M1_OUT1B to M1_OUT2B: "
                 "silk 'MOTOR1') and 38.1 to 45.72 (M2_OUT*: 'MOTOR2'), placed MR0; JP1 1X03_LOCK (2.54 pitch) at x "
                 "8.89, its pads y 49.53 to 54.61 (pin 1 GND, 2 5V_SVO, 3 RB1: silk 'B1'), the servo row JP1 to JP4 "
                 "(B1, B0, B2, B3) along the +y edge and JP5 to JP8 (B4 to B7) down the -x edge; IC5 and IC4 "
                 "'LM317MABDT' (the schematic library's own description: '500 mA Adjustable Output Positive Voltage "
                 "Regulator', ON Semiconductor's LM317M-D)", "maker",
                 url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd",
                 note="retrieved 2026-10-24 (GitHub raw), each element's place and pads read from the file's XML, the "
                      "nets from its signals; a connector's place is its pads' centre (the jack's, its element's)")
EBB_CMD = Source("EiBotBoard command reference (evil-mad/EggBot docs/ebb.html)", "'SC,1,1 Enable only the RC servo "
                 "output (RB1) for pen up/down movement'; its RPx table labels RB1 'B1' on the board", "maker",
                 url="https://raw.githubusercontent.com/evil-mad/EggBot/master/docs/ebb.html",
                 note="retrieved 2026-10-24 (GitHub raw): the pen-lift servo output is RB1, the board file's JP1")
EBB_MOTOR = Source(EBB_BRD.title, "JP9 (MOTOR1) and JP10 (MOTOR2): 4-pin 2.54mm headers along the +y edge", "maker",
                   url=EBB_BRD.url,
                   note="their places read (EBB_BRD); plugged from above (+z), assumed: the file places both MR0 (the "
                        "footprint mirrored, its silk on the bottom) while the top silk labels them MOTOR1 and MOTOR2 "
                        "too, so a through-hole header may be stuffed from either face; HARWIN_254 taken for a 2.54mm "
                        "4-pin header (assumed: the 17HS19 lead's own housing, which a 2.54 header takes)")
EBB_SERVO = Source(EBB_BRD.title, "JP1 (B1, RB1: the pen-lift servo output, EBB_CMD), a 3-pin 2.54mm header at the +y "
                   "edge", "maker", url=EBB_BRD.url,
                   note="its place read (EBB_BRD), on the top side (not mirrored), plugged from above; HARWIN_254 taken "
                        "for a 2.54mm header (assumed)")
EBB_JACK = Source(EBB_BRD.title, "J7, a power jack, at (40.64, 3.81), mouth toward -y", "maker", url=EBB_BRD.url,
                  note="its place read (EBB_BRD); the 9 to 30V window is EBB_SCH's")


EBB_PADS = Source(EBB_BRD.title, "the connectors' pads and their signals: J7 VIN0 (N$6, to the input) and GND (with "
                  "P$4); JP9 pads 1 to 4 M1_OUT1B, M1_OUT1A, M1_OUT2A, M1_OUT2B (JP10 the same, M2_*); JP1 pads 1 GND, "
                  "2 5V_SVO, 3 RB1", "maker", url=EBB_BRD.url,
                  note="retrieved 2026-10-28 (GitHub raw, W5), each element's contactrefs read from the file's "
                       "signals; the coil nets assumed: OUTxA the phase's + end, OUTxB its - end, bridge 1 phase A and "
                       "bridge 2 phase B (the A4983's two H-bridges; a winding's ends swapped only turns it the other "
                       "way). So the 17HS19's 2.54 plug, its pin 1 A+, lands A+ on pad 1, M1_OUT1B: winding A reversed")


def _ebb_pins() -> dict:
    """W5: the EiBotBoard's pins per port, pad 1 first (EBB_PADS; the jack's polarity EBB_SCH's 'center positive')."""
    jack = pin_source(EBB_PADS, "J7's VIN0 the centre pin ('V+ Motor Power input - center positive', EBB_SCH)")
    out = {"dc_in": (Pin("VIN0", "+", source=jack), Pin("GND", "-", source=jack))}
    for i in (1, 2):
        src = pin_source(EBB_PADS, f"JP{8 + i}'s pads, MOTOR{i}; the coil nets assumed (see its note)")
        out[f"motor{i}"] = tuple(Pin(f"M{i}_{pad}", "coil", net=net, source=src)
                                 for pad, net in (("OUT1B", "A-"), ("OUT1A", "A+"), ("OUT2A", "B+"), ("OUT2B", "B-")))
    servo = pin_source(EBB_PADS, "JP1's GND and 5V_SVO: the servo's supply")
    pulse = pin_source(EBB_PADS, "JP1's pad 3, RB1: the pen-lift servo's pulse ('SC,1,1 Enable only the RC servo "
                                 "output (RB1)', EBB_CMD), a PWM output; its high level unpublished")
    out["servo"] = (Pin("GND", "-", source=servo), Pin("5V_SVO", "+", source=servo),
                    Pin("RB1", "out", net="pwm", firmware="RB1", source=pulse))
    return out


def _ebb_ports() -> tuple:
    """The EiBotBoard's ports where its v2.3 board file puts them (EBB_BRD): each place the file's + 0.508 (its outline
    starts at -0.508), from the board's lower-left corner."""
    motor = ("an A4983 chopper driver's motor output: the trimpot sets the phase current from 46mA to 1.25A (the "
             "schematic's note), so a motor wound for more runs at most at 1.25A (EiBotBoard v2.3 schematic)")
    pins = _ebb_pins()
    return tuple(dataclasses.replace(p, pins=pins.get(p.name, ())) for p in (
        BoardPort("dc_in", (41.148 * mm, 4.318 * mm), "-y", None,
                  Power.into((9 * V, 30 * V), feeds=("motor1", "motor2", "servo"),
                             share={"motor1": 0.67, "motor2": 0.67, "servo": 1.0}, basis="assumed",
                             source="EiBotBoard v2.3 schematic: V+ 9V to 30V DC, centre positive; each motor output's "
                                    "share 0.67, assumed: Gecko's ceiling of a chopper driver's draw as a share of "
                                    "its motor's phase current (the A4983s' draw is not published); the servo "
                                    "output's 1.0: IC5 is a linear regulator (an LM317M), which passes its load's "
                                    "current whole"),
                  EBB_JACK),
        BoardPort("motor1", (25.908 * mm, 51.308 * mm), "+z", "HARWIN_254",
                  Power.out(None, 1.25 * A, set_by="motor", source=motor, basis="maker"), EBB_MOTOR),
        BoardPort("motor2", (42.418 * mm, 51.308 * mm), "+z", "HARWIN_254",
                  Power.out(None, 1.25 * A, set_by="motor", source=motor, basis="maker"), EBB_MOTOR),
        BoardPort("servo", (9.398 * mm, 52.578 * mm), "+z", "HARWIN_254",
                  Power.out(5 * V, 0.5 * A, source="IC5, an LM317M (500mA), the board's 5V RC servo regulator "
                            "(EiBotBoard v2.3 board file and schematic); the schematic's note: 'only good for 1 or 2 "
                            "servos worth of power'"), EBB_SERVO),
    ))


EIBOTBOARD = BoardSpec("eibotboard", *_s((56.896, 56.896), EBB), sourced(1.6 * mm, PCB), sourced(3.302 * mm, EBB),
                       sourced(10 * mm, BOARD_PARTS),
                       holes=_holes(((_EBB_IN, _EBB_IN), (56.896 - _EBB_IN, _EBB_IN), (_EBB_IN, 56.896 - _EBB_IN),
                                     (56.896 - _EBB_IN, 56.896 - _EBB_IN)), EBB),
                       own_words=("ebb", "eibotboard", "axidraw"), screw=M3, ports=_ebb_ports())
SKR_MINI_E3_V3 = BoardSpec("skr_mini_e3_v3", *_s((103.75, 70.25), BTT), sourced(1.6 * mm, PCB),
                           sourced(3.2 * mm, BOARD_HOLE), sourced(15 * mm, BOARD_PARTS),
                           holes=_holes(((23.39, 67.03), (85.55, 67.23), (5.53, 32.05), (37.34, 29.41),
                                         (101.22, 2.56)), BTT), own_words=("skr", "btt", "bigtreetech"), screw=M3)

# --- W3 Task 4: the MKS DLC32's electrical ports ------------------------------------------------------------------

_MKS_DIR = ("https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
            "MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20")
MKS_PIN = Source("MKS DLC32 V2.1_003 pin sheet (KiCad PCB plot, rev V2.1_002, 2021-11-20)", "the connectors' places and "
                 "pins: power DC12V/24V (J1); limit headers X-, Y-, Z-, Probe (J9 to J12), each 5V/GND/IO; SPINDLE "
                 "(J7) IO32 and 12/24V; S-TTL-V (J18) IO32, GND, 12/24V; E S D G (enable, step, dir, ground) under "
                 "each driver socket", "maker", url=_MKS_DIR + "PIN.pdf",
                 note="retrieved 2026-10-23 (GitHub raw); positions read off the drawing to scale (rendered at 600dpi, "
                      "each pad's centroid: 23.61px/mm; the corner holes read (3.94, 66.03) and (85.98, 66.03) "
                      "against the drawing's (4, 66), (86, 66)), to about 0.1mm; pitch 2.54 on the headers, 5.0 on J7")
MKS_SCH = Source("MKS DLC32 V2.1_003 schematic (sheets POWER, ENDSTOP, MOSFET, ESP32)", "J1 a DC-007B barrel jack "
                 "through fuse F1 to the +12V rail; J9 to J12 3-pin (+5V, GND, signal), each signal through a series "
                 "resistor to a node pulled up to +3V3 with a capacitor to GND; J7 'EG301-5.0-2P', pin 2 the +12V rail, "
                 "pin 1 switched to GND by MOSFET Q1 from LC-0 (IO32 shifted to 5V by an SN74LVC1T45): a PWM output, "
                 "no 0-10V; J18 pin 3 LC-0 itself (5V PWM); the step and dir signals from a shift register (U3) at "
                 "+5V; J6 and J13 'XH2.54-2P'", "maker", url=_MKS_DIR + "SCH.pdf",
                 note="retrieved 2026-10-23 (GitHub raw), rendered and read by eye; resistor and capacitor values not "
                      "legible; the limit headers' family is not printed")
MKS_README = Source("makerbase MKS-DLC32 README", "input 'DC 12V or 24V'", "maker",
                    url="https://github.com/makerbase-mks/MKS-DLC32",
                    note="the research's read (power.md section 7); the board's own draw is not published")
MKS_HEADER = Source(MKS_SCH.title, "J6 and J13 are XH2.54-2P; the limit headers' and J18's family is not printed",
                    "typical", url=MKS_SCH.url,
                    note="assumed: J9 to J12 and J18 are the board's XH2.54 family (shrouded, 2.54 pitch, as J6 and J13), "
                         "taken as JST_XH_HEADER (2.5mm): an XH2.54 clone takes a JST XH housing")
MKS_J7 = Source(MKS_SCH.title, "J7 EG301-5.0-2P: a 5.0mm 2-pole PCB screw block", "typical", url=MKS_SCH.url,
                note="assumed: EG301 is KF301's form at the same 5.0mm pitch, so KF301_508's figures stand for it (its "
                     "own rating not read); the wire entry toward the board's near (-x) edge, as the silkscreen draws "
                     "the block at that edge")
MKS_JACK = Source(MKS_SCH.title, "J1 DC-007B barrel jack, its mouth at the board's lower edge (-y)", "maker",
                  url=MKS_SCH.url, note="no catalogue socket: a DC-007B takes a 5.5mm barrel plug")
_LIMIT_IN = dict(volts=3.3 * V, supply=5 * V, form="logic")
MKS_LABELS = Source(MKS_PIN.title, "the silkscreen's labels: X-, Y-, Z-, Probe each '5V GND IO36' (IO35, IO34, IO22); "
                    "SPINDLE 'IO32' over '12/24V'; TTL (S-TTL-V, J18) 'IO32 GND 12/24V'; 'E S D G' under each "
                    "driver socket; POWER DC12V/24V (J1)", "maker", url=MKS_PIN.url,
                    note="read 2026-10-28 (W5) off the sheet rendered at 200dpi. J18's pin numbers are the "
                         "schematic's (MKS_SCH: pin 3 LC-0, IO32's 5V PWM), so its pin 1 is 12/24V and pin 2 GND, "
                         "the sheet printing them right to left")
FLUIDNC_DLC32 = Source("FluidNC wiki, MKS DLC32 (a contributed K40 laser config, 2022-12-27, for hardware V2.1)",
                       "i2so: bck gpio.16, data gpio.21, ws gpio.17; shared_stepper_disable_pin I2SO.0; X step I2SO.1 "
                       "dir I2SO.2 limit gpio.36; Y step I2SO.5 dir I2SO.6 limit gpio.35; Z step I2SO.3 dir I2SO.4 "
                       "limit gpio.34; probe gpio.22; spindle PWM output_pin gpio.32", "typical",
                       url="http://wiki.fluidnc.com/en/hardware/3rd-party/MKS_DLC32",
                       note="retrieved 2026-10-28 (W5): a third-party contributed config whose page warns of incorrect "
                            "third-party edits, so typical, not the maker's; the limit and probe pins agree with the "
                            "maker's silkscreen (MKS_LABELS: IO36, IO35, IO34, IO22) and gpio.32 with its schematic's "
                            "IO32; the I2SO numbers are the config's alone (FluidNC's GitHub sources were not "
                            "reached to cross-check)")
MKS_DRIVE = {"x": ("I2SO.1", "I2SO.2"), "y": ("I2SO.5", "I2SO.6"), "z": ("I2SO.3", "I2SO.4")}  # FLUIDNC_DLC32
MKS_LIMIT_IO = {"x_limit": ("IO36", "gpio.36"), "y_limit": ("IO35", "gpio.35"), "z_limit": ("IO34", "gpio.34"),
                "probe": ("IO22", "gpio.22")}


def _mks_pins() -> dict:
    """W5: the MKS DLC32's pins per port, pin 1 first: names and levels its pin sheet's and schematic's (MKS_LABELS,
    MKS_SCH), firmware names FluidNC's contributed config's (FLUIDNC_DLC32, typical). A limit input's level is its
    window (0, 3.3V): the node is pulled up to +3V3 through a series resistor (MKS_SCH, ENDSTOP), so an input that
    reads 0 to 3.3V; the ESP32's own thresholds not read. The step header's 5V: U3 at +5V (MKS_SCH)."""
    fw = f"; its firmware name typical ({FLUIDNC_DLC32.title})"
    out = {}
    for port, (io, gpio) in MKS_LIMIT_IO.items():
        src = pin_source(MKS_LABELS, "5V, GND and the input; its window 0 to 3.3V, the pull-up to +3V3 (MKS_SCH, "
                                     "ENDSTOP)")
        out[port] = (Pin("5V", "+", source=src), Pin("GND", "-", source=src),
                     Pin(io, "in", net="probe" if port == "probe" else "limit", level=(0 * V, 3.3 * V),
                         firmware=gpio, source=src + fw))
    for axis, (step, direction) in MKS_DRIVE.items():
        src = pin_source(MKS_LABELS, "E S D G: enable, step, dir and ground; 5V logic, U3 at +5V (MKS_SCH)")
        out[f"{axis}_step"] = (Pin("E", "out", net="enable", level=5 * V, firmware="I2SO.0", source=src + fw +
                                   ": the shared stepper disable"),
                               Pin("S", "out", net="step", level=5 * V, firmware=step, source=src + fw),
                               Pin("D", "out", net="dir", level=5 * V, firmware=direction, source=src + fw),
                               Pin("G", "-", source=src))
    j7 = pin_source(MKS_SCH, "J7 pin 1 IO32 (the silkscreen's 'IO32': the spindle's return, switched to GND by Q1 from "
                             "IO32, an open-drain PWM output with no level of its own), pin 2 12/24V (the +12V rail)")
    out["spindle"] = (Pin("IO32", "out", net="pwm", firmware="gpio.32", source=j7 + fw),
                      Pin("12/24V", "+", source=j7))
    j18 = pin_source(MKS_LABELS, "J18 pin 1 12/24V, pin 2 GND, pin 3 IO32 (LC-0, IO32's PWM shifted to 5V, MKS_SCH)")
    out["spindle_ttl"] = (Pin("12/24V", "+", source=j18), Pin("GND", "-", source=j18),
                          Pin("IO32", "out", net="pwm", level=5 * V, firmware="gpio.32", source=j18 + fw))
    jack = pin_source(MKS_JACK, "J1's centre pin + (assumed: centre positive, the DC-007B's usual wiring; the "
                                "schematic's pin to F1 not read against the jack's drawing), its sleeve GND")
    out["dc_in"] = (Pin("+", "+", source=jack), Pin("GND", "-", source=jack))
    return out


def _mks_ports() -> tuple:
    lim = "a limit input: 5V on the header, the signal pulled up to 3.3V (MKS DLC32 schematic, ENDSTOP)"
    step = "an external driver's enable, step and dir at 5V logic (MKS DLC32 schematic, U3 at +5V)"
    pins = _mks_pins()
    return tuple(dataclasses.replace(p, pins=pins.get(p.name, ())) for p in (
        BoardPort("dc_in", (20.16 * mm, 4.4 * mm), "-y", "DC_JACK_55_21",
                  Power.into((12 * V, 24 * V), source="MKS DLC32 README: DC 12V or 24V; its draw is not published"),
                  MKS_JACK),
        BoardPort("x_limit", (86.34 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("y_limit", (79.98 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("z_limit", (73.59 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("probe", (67.24 * mm, 56.58 * mm), "+z", "JST_XH_HEADER",
                  Power.signal("in", source="the probe input: as a limit input, with clamp diodes (ENDSTOP)",
                               **_LIMIT_IN), MKS_HEADER),
        BoardPort("spindle", (6.08 * mm, 33.88 * mm), "-x", "KF301_508",
                  Power.signal("out", form="pwm", source="J7: the +12V rail (the board's 12 or 24V input) switched "
                               "low-side by MOSFET Q1 from IO32: PWM only, no 0-10V (MKS DLC32 schematic, MOSFET)"),
                  MKS_J7),
        BoardPort("spindle_ttl", (76.28 * mm, 64.89 * mm), "+z", "JST_XH_HEADER",
                  Power.signal("out", form="pwm", volts=5 * V,
                               source="J18 pin 3: IO32's PWM shifted to 5V (MKS DLC32 schematic, MOSFET)"),
                  MKS_HEADER),
        BoardPort("x_step", (16.14 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
        BoardPort("y_step", (32.24 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
        BoardPort("z_step", (48.33 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
    ))


MKS_DLC32 = BoardSpec("mks_dlc32", *_s((90, 70), MKS), sourced(1.6 * mm, PCB), sourced(3.2 * mm, BOARD_HOLE),
                      sourced(20 * mm, MKS_HEIGHT), holes=_holes(((4, 4), (86, 4), (4, 66), (86, 66)), MKS_HOLES),
                      own_words=("mks", "dlc32", "grbl"), screw=M3, ports=_mks_ports(),
                      fluidnc=BoardFirmware(
                          i2so=(("bck_pin", "gpio.16"), ("data_pin", "gpio.21"), ("ws_pin", "gpio.17")),
                          source=FLUIDNC_DLC32, pulled_up=("x_limit", "y_limit", "z_limit", "probe"),
                          pull_source=MKS_SCH))
BOARDS = {b.name: b for b in (ARDUINO_UNO, EIBOTBOARD, SKR_MINI_E3_V3, MKS_DLC32)}


def board(name: str) -> BoardSpec:
    """A controller board's spec by name (case ignored), as `Board(name)` reads it: `board("mks_dlc32")`."""
    key = name.strip().lower() if isinstance(name, str) else None
    if key not in BOARDS:
        _refuse("Board", name, ", ".join(BOARDS), "Board(spec=BoardSpec(...)) from your board's drawing")
    return BOARDS[key]



ITEMS = [*BOARDS.values()]

__all__ = ["ARDUINO_UNO", "BOARDS", "BoardPort", "BoardSpec", "EIBOTBOARD", "MKS_DLC32", "SKR_MINI_E3_V3", "board"]
